"""Diagnostic experiments. Never use outer test scores to select a model."""
import argparse
import json

import pandas as pd
import torch
from sklearn.inspection import permutation_importance
from sklearn.model_selection import GroupShuffleSplit

from detection.behaviour import behaviour, fit_model, split
from detection.encoder import context, encode
from detection.evaluation import metrics, transactions
from detection.temporal import TemporalGraph


def network_split(events, labels):
    """Keep entire connected components, including external IDs, on one side."""
    parent = {}

    def root(a):
        parent.setdefault(a, a)
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for a, b in zip(events.account_id, events.counterparty):
        parent[root(a)] = root(b)
    groups = [root(a) for a in labels.index]
    if len(set(groups)) < 2:
        raise ValueError("Only one connected network")
    search = GroupShuffleSplit(200, test_size=.3, random_state=42)
    candidates = []
    for i, j in search.split(labels, groups=groups):
        a, b = labels.iloc[i], labels.iloc[j]
        if a.nunique() == b.nunique() == 2 and a.value_counts().min() >= 2:
            cost = abs(len(j)/len(labels) - .3) + abs(a.mean() - b.mean())
            candidates.append((cost, a.index, b.index))
    if not candidates:
        raise ValueError("No network split with both classes in each partition")
    return min(candidates, key=lambda row: row[0])[1:]


def matrix(events, fitted=None, epochs=30, adaptive=True):
    """Build a snapshot independently. Reuse training thresholds and encoder on test."""
    limits, state = fitted or (None, None)
    x, limits = behaviour(events, events.account_id.unique(), limits, adaptive=adaptive)
    graph = TemporalGraph(events)
    z, state = encode(graph, x, state, epochs)
    full = x.join(graph.features(x.index)).join(z).join(context(graph, z, x.index))
    return full, (limits, state)


def variants(x):
    weekly = x.columns[:21]
    daily = x.columns[21:42]
    flow = x.columns[42:50]
    graph = x.columns[50:]
    return dict(weekly=weekly, daily=daily, behaviour=weekly.append(daily),
                financial=flow, embeddings=graph, flow=x.columns[:50],
                behaviour_graph=x.columns[:42].append(graph), graph=x.columns)


def audit(events, labels, mode, epochs=30, adaptive=False):
    if mode == "future":
        cutoff = events.timestamp.quantile(.7)
        first = events[events.timestamp < cutoff]
        later = events[events.timestamp >= cutoff]
    else:
        i, j = network_split(events, labels) if mode == "network" else split(labels)
        first = events[events.account_id.isin(i)]
        later = events[events.account_id.isin(j)]
    train, fitted = matrix(first, epochs=epochs, adaptive=adaptive)
    test, _ = matrix(later, fitted)
    y, target = labels.loc[train.index], labels.loc[test.index]
    if min(y.nunique(), target.nunique()) < 2 or y.value_counts().min() < 2:
        raise ValueError("Insufficient classes in audit partitions")
    results = {}
    for name, cols in variants(train).items():
        model, cutoff = fit_model(train[cols], y)
        p = model.predict_proba(test[cols])[:, 1]
        results[name] = metrics(target, p, p >= cutoff)
    # Importance is diagnostic only. A drop in average precision indicates dependence.
    importance = permutation_importance(model, test, target, scoring="average_precision",
                                        n_repeats=5, random_state=42)
    drops = pd.Series(importance.importances_mean, index=test.columns)
    return dict(mode=mode, train=len(y), test=len(target),
                shared_owners=len(train.index.intersection(test.index)), results=results,
                importance=drops.sort_values(ascending=False).to_dict())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv")
    parser.add_argument("--mode", choices=["account", "network", "future"], default="account")
    parser.add_argument("--adaptive", action="store_true")
    args = parser.parse_args()
    torch.set_num_threads(1)
    print(json.dumps(audit(*transactions(args.csv), args.mode, adaptive=args.adaptive), indent=2))
