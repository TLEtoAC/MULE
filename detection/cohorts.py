"""Pooled training and leave-one-dataset-out evaluation on independent snapshots."""
import argparse
import json
from itertools import combinations
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import torch

from detection.audit import matrix, variants
from sklearn.metrics import precision_recall_curve
from detection.classifiers import estimator, FAMILIES
from detection.evaluation import metrics, transactions


def load_cohorts(paths):
    if len(paths) < 2:
        raise ValueError("Supply at least two independent files")
    cohorts = {}
    for path in paths:
        name = Path(path).name
        if name in cohorts:
            raise ValueError("Use distinct filenames")
        events, y = transactions(path)
        if y is None or y.nunique() < 2 or y.value_counts().min() < 5:
            raise ValueError(f"{name} needs at least five owners per class")
        cohorts[name] = (events, y)
    audit_sources(cohorts)
    return cohorts


def audit_sources(cohorts):
    fingerprints = {}
    for name, (events, _) in cohorts.items():
        # Ignore IDs to detect renamed copies of the same transactions.
        keys = events[["timestamp", "amount", "direction"]]
        fingerprints[name] = set(pd.util.hash_pandas_object(keys, index=False))
    for a, b in combinations(cohorts, 2):
        e, f = cohorts[a][0], cohorts[b][0]
        common = set(e.account_id).union(e.counterparty) & set(f.account_id).union(f.counterparty)
        if common:
            raise ValueError(f"{a} and {b} share {len(common)} account or partner IDs")
        overlap = len(fingerprints[a] & fingerprints[b])
        if overlap >= .8 * min(len(fingerprints[a]), len(fingerprints[b])):
            raise ValueError(f"{a} and {b} appear to duplicate payment records")


def pooled(cohorts, epochs):
    events = pd.concat([e for e, _ in cohorts.values()], ignore_index=True)
    labels = pd.concat([y for _, y in cohorts.values()])
    x, state = matrix(events.sort_values("timestamp"), epochs=epochs)
    return x, labels, state


def inner_folds(cohorts, epochs, x, y):
    """Rebuild the complete feature pipeline for each inner training partition."""
    if len(cohorts) == 1:
        # Two-file outer evaluations leave only one training population.
        # Estimate classifier quality on account folds with shared transforms.
        from sklearn.model_selection import StratifiedKFold
        for i, j in StratifiedKFold(5, shuffle=True, random_state=42).split(x, y.loc[x.index]):
            yield "accounts", x.iloc[i], x.iloc[j]
        return
    for name, (events, _) in cohorts.items():
        training = {k: v for k, v in cohorts.items() if k != name}
        a, _, fitted = pooled(training, epochs)
        b, _ = matrix(events, fitted)
        yield name, a, b


def compare(cohorts, epochs, families, external=None):
    x, y, (limits, encoder) = pooled(cohorts, epochs)
    y = y.loc[x.index]
    groups = {k: v for k, v in variants(x).items() if k in ("behaviour", "flow", "graph")}
    folds = list(inner_folds(cohorts, epochs, x, y))
    report, models = {}, {}
    for family in families:
        for group, columns in groups.items():
            key = group if family == "logistic" else f"{group}:{family}"
            scores = pd.Series(index=y.index, dtype=float)
            domains = pd.Series(index=y.index, dtype=object)
            for name, a, b in folds:
                learner = estimator(family).fit(a[columns], y.loc[a.index])
                scores.loc[b.index] = learner.predict_proba(b[columns])[:, 1]
                domains.loc[b.index] = name
            precision, recall, thresholds = precision_recall_curve(y, scores)
            f2 = 5 * precision * recall / (4 * precision + recall + 1e-12)
            cutoff = float(thresholds[np.argmax(f2[:-1])])
            quality = {name: metrics(y.loc[idx], scores.loc[idx], scores.loc[idx] >= cutoff)["f2"]
                       for name, idx in domains.groupby(domains).groups.items()}
            report[key] = dict(validation=quality, worst=min(quality.values()),
                               mean=float(np.mean(list(quality.values()))))
            models[key] = (estimator(family).fit(x[columns], y), cutoff, None)
    choice = max(report, key=lambda k: (report[k]["worst"], report[k]["mean"]))
    if external is not None:
        events, target = external
        unseen, _ = matrix(events, (limits, encoder))
        for key, (learner, cutoff, _) in models.items():
            p = learner.predict_proba(unseen[groups[key.split(":")[0]]])[:, 1]
            report[key]["held_out"] = metrics(target.loc[unseen.index], p, p >= cutoff)
    bundle = dict(choice=choice, models=models, limits=limits, encoder=encoder)
    return bundle, report


def experiment(cohorts, epochs=30, families=("logistic", "forest")):
    results = {}
    for name, external in cohorts.items():
        training = {k: v for k, v in cohorts.items() if k != name}
        bundle, report = compare(training, epochs, families, external)
        results[name] = dict(selected=bundle["choice"], evaluation=report)
    return results


def train(cohorts, epochs=30, families=("logistic", "forest")):
    return compare(cohorts, epochs, families)[0]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--all-classifiers", action="store_true")
    args = parser.parse_args()
    families = FAMILIES if args.all_classifiers else FAMILIES[:2]
    torch.set_num_threads(1)
    cohorts = load_cohorts(args.files)
    report = experiment(cohorts, args.epochs, families)
    bundle, scores = compare(cohorts, args.epochs, families)
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "selection.json").write_text(json.dumps(scores, indent=2))
    joblib.dump(bundle, args.output / "detector.joblib")
    (args.output / "validation.json").write_text(json.dumps(report, indent=2))
    print("Selected", bundle["choice"])
