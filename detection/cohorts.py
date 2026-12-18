"""Pooled training and leave-one-dataset-out evaluation on independent snapshots."""
import argparse
import json
from itertools import combinations
from pathlib import Path

import joblib
import pandas as pd
import torch

from detection.audit import matrix, variants
from detection.evaluation import transactions
from detection.fusion import fit_candidates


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


def experiment(cohorts, epochs=30):
    results = {}
    for name, (events, test) in cohorts.items():
        training = {k: v for k, v in cohorts.items() if k != name}
        x, y, fitted = pooled(training, epochs)
        unseen, _ = matrix(events, fitted)
        both = pd.concat([x, unseen])
        tables = {k: both[v] for k, v in variants(both).items()
                  if k in ("behaviour", "flow", "graph")}
        choice, _, report = fit_candidates(tables, y, test)
        results[name] = dict(selected=choice, evaluation=report)
    return results


def train(cohorts, epochs=30):
    x, y, (limits, encoder) = pooled(cohorts, epochs)
    tables = {k: x[v] for k, v in variants(x).items() if k in ("behaviour", "flow", "graph")}
    choice, models, _ = fit_candidates(tables, y, None)
    return dict(choice=choice, models=models, limits=limits, encoder=encoder)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--epochs", type=int, default=30)
    args = parser.parse_args()
    torch.set_num_threads(1)
    cohorts = load_cohorts(args.files)
    report = experiment(cohorts, args.epochs)
    bundle = train(cohorts, args.epochs)
    args.output.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, args.output / "detector.joblib")
    (args.output / "validation.json").write_text(json.dumps(report, indent=2))
    print("Selected", bundle["choice"])
