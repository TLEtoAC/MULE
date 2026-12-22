"""Compare cutoffs on identical frozen scores. Labels are only used for evaluation."""
import argparse
from pathlib import Path

import joblib
import pandas as pd
import torch

from detection.evaluation import metrics, transactions
from detection.fusion import detect
from detection.thresholds import METHODS, choose


def score(events, bundle):
    snapshot = {}
    detect(events, bundle=bundle, snapshot=snapshot)
    return snapshot


def compare(snapshot, truth, methods=None):
    if truth is None:
        raise ValueError("Benchmarking requires held-out labels")
    scores = snapshot["scores"]
    rows = []
    if methods is None:
        methods = [m for m in METHODS if m not in ("learned", "hybrid") or snapshot.get("policy") is not None]
    for method in methods:
        t, reason = choose(snapshot, method)
        flags = scores >= t
        y = truth.loc[scores.index]
        if y.any():
            stats = metrics(y, scores, flags)
        else:
            stats = dict(accounts=len(y), fp=int(flags.sum()), tn=int((~flags).sum()),
                         fn=0, tp=0, accuracy=float((~flags).mean()))
        rows.append(dict(method=method, cutoff=t, fallback=reason, **stats))
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("inputs", nargs="+", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    torch.set_num_threads(1)
    bundle = joblib.load(args.model)
    rows = []
    for path in args.inputs:
        events, truth = transactions(path)
        rows.extend(dict(dataset=path.name, **r) for r in compare(score(events, bundle), truth))
    pd.DataFrame(rows).to_csv(args.output, index=False)
