"""Daily and weekly Markov features and account-disjoint model evaluation."""
from itertools import groupby

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import precision_recall_curve
from sklearn.model_selection import StratifiedKFold, train_test_split, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from MARKOV.markov_2nd import compute_steady_state
from detection.adaptive import fit_peers, adaptive_limits
from detection.evaluation import metrics, transactions


def split(labels):
    if labels is None or labels.nunique() != 2 or labels.value_counts().min() < 5:
        raise ValueError("Training needs at least five labelled accounts per class")
    return train_test_split(labels.index, test_size=1 - .70, random_state=42, stratify=labels)


def aggregate(events, freq):
    data = events.assign(period=events.timestamp.dt.to_period(freq),
                         incoming=events.amount.where(events.direction == "in", 0),
                         outgoing=events.amount.where(events.direction == "out", 0))
    return data.groupby(["account_id", "period"]).agg(
        incoming=("incoming", "sum"), outgoing=("outgoing", "sum"),
        count=("amount", "size"))


def sequence_features(x, limits):
    incoming, outgoing, count = x.T
    states = np.select([count == 0, incoming > limits[0], outgoing > limits[1],
                        count > limits[2]], [4, 1, 2, 3], default=0)
    pairs = states[:-1] * 5 + states[1:]
    counts = np.bincount(pairs, minlength=25).reshape(5, 5)
    # One pseudo-observation per row limits extreme estimates on short histories.
    p = (counts + .2) / (counts.sum(axis=1, keepdims=True) + 1)
    pi = compute_steady_state(p)
    result = {f"pi_S{i+1}": v for i, v in enumerate(pi)}
    for i, j in [(4, 1), (1, 2), (2, 4), (1, 3), (3, 4), (0, 0), (4, 4)]:
        result[f"p{i+1}{j+1}"] = p[i, j]
    result["entropy"] = -pi @ (p * np.log(p)).sum(axis=1)
    result["longest_idle"] = max((len(list(g)) for s, g in groupby(states) if s == 4), default=0)
    result["cycles"] = np.sum((states[:-3] == 4) & (states[1:-2] == 1)
                              & (states[2:-1] == 2) & (states[3:] == 4))
    result["both"] = ((incoming > 0) & (outgoing > 0)).mean()
    result["active_fraction"] = (count > 0).mean()
    result["periods"] = len(states)
    # Compare each active period with earlier active periods only.
    active = np.log1p(x[count > 0])
    prior = np.cumsum(active, axis=0)[:-1] / np.arange(1, len(active))[:, None]
    for name, value in zip(("in", "out", "velocity"),
                           (active[1:] - prior).max(axis=0, initial=0)):
        result[name + "_surge"] = value
    return result


def behaviour(events, train=None, limits=None, adaptive=True):
    fitted = {} if limits is None else limits.copy()
    tables = []
    for freq, prefix in [("W", ""), ("D", "daily_")]:
        periods = aggregate(events, freq)
        if freq not in fitted:
            fitted[freq] = periods.loc[periods.index.get_level_values(0).isin(train)].quantile(.85).values
        groups = {}
        for account, group in periods.groupby(level=0):
            g = group.droplevel(0)
            # Exclude periods before the first observation of this account.
            calendar = pd.period_range(g.index.min(), g.index.max(), freq=freq)
            groups[account] = g.reindex(calendar, fill_value=0).values
        windows = (7, 30, 90) if freq == "D" else (1, 4, 13)
        key = freq + "_peers"
        if limits is None and adaptive:
            fitted[key] = fit_peers((groups[a] for a in pd.unique(np.asarray(train))), windows)
        rows = {}
        for account, x in groups.items():
            cutoff = fitted[freq]
            if key in fitted:
                cutoff = adaptive_limits(x, cutoff, fitted[key], windows)
            rows[account] = sequence_features(x, cutoff)
        tables.append(pd.DataFrame.from_dict(rows, orient="index").add_prefix(prefix))
    return pd.concat(tables, axis=1).rename_axis("account_id"), fitted


def fit_model(x, y, details=False, transitions=None):
    estimator = make_pipeline(StandardScaler(), LogisticRegression(C=.2, max_iter=1000))
    cv = StratifiedKFold(min(5, int(y.value_counts().min())), shuffle=True, random_state=42)
    if transitions is None:
        oof = cross_val_predict(estimator, x, y, cv=cv, method="predict_proba")[:, 1]
    else:
        from detection.stage1 import select_transitions

        # Each validation fold must be unseen when ranking the extra TPM cells.
        oof = np.empty(len(y))
        for fit, valid in cv.split(x, y):
            keys = select_transitions(transitions, y.iloc[fit], maximum=3)
            fold = x.join(transitions[keys])
            estimator.fit(fold.iloc[fit], y.iloc[fit])
            oof[valid] = estimator.predict_proba(fold.iloc[valid])[:, 1]
        x = x.join(transitions[select_transitions(transitions, y, maximum=3)])
    precision, recall, thresholds = precision_recall_curve(y, oof)
    f2 = 5 * precision * recall / (4 * precision + recall + 1e-12)
    fitted = estimator.fit(x, y), float(thresholds[np.argmax(f2[:-1])])
    if details:
        return (*fitted, oof, float(f2[:-1].max()))
    return fitted


def evaluate(features, labels, train, test):
    model, cutoff = fit_model(features.loc[train], labels.loc[train])
    scores = model.predict_proba(features.loc[test])[:, 1]
    return metrics(labels.loc[test], scores, scores >= cutoff)


if __name__ == "__main__":
    import sys
    events, labels = transactions(sys.argv[1])
    train, test = split(labels)
    features, _ = behaviour(events, train)
    print(evaluate(features, labels, train, test))
