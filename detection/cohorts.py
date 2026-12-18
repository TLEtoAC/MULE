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
from detection.calibration import calibrate, select_cutoff, reliability, probability
from detection.classifiers import estimator, FAMILIES
from detection.evaluation import metrics, transactions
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


def account_reference(cohorts, epochs, external=None):
    """Reproduce Phase 9 logistic selection using account folds within the pool."""
    x, y, (limits, encoder) = pooled(cohorts, epochs)
    test = None
    if external is not None:
        events, test = external
        unseen, _ = matrix(events, (limits, encoder))
        x = pd.concat([x, unseen])
    tables = {k: x[v] for k, v in variants(x).items() if k in ("behaviour", "flow", "graph")}
    choice, models, report = fit_candidates(tables, y, test)
    return dict(choice=choice, models=models, limits=limits, encoder=encoder), report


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


def compare(cohorts, epochs, families, external=None, apply_calibration=False):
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
            cutoff, quality, local = select_cutoff(y, scores, domains)
            calibration = calibrate(y, scores)
            report[key] = dict(validation=quality, worst=min(quality.values()),
                               raw_cutoff=cutoff, local_raw_cutoffs=local,
                               calibrated_cutoff=float(probability([cutoff], calibration)[0]),
                               mean=float(np.mean(list(quality.values()))))
            models[key] = (estimator(family).fit(x[columns], y), cutoff, calibration)
    choice = max(report, key=lambda k: (report[k]["worst"], report[k]["mean"]))
    if external is not None:
        events, target = external
        unseen, _ = matrix(events, (limits, encoder))
        for key, (learner, cutoff, calibration) in models.items():
            p = learner.predict_proba(unseen[groups[key.split(":")[0]]])[:, 1]
            report[key]["held_out"] = metrics(target.loc[unseen.index], p, p >= cutoff)
            report[key]["reliability"] = reliability(target.loc[unseen.index], p, calibration)
    if not apply_calibration:
        models = {key: (model, threshold, None)
                  for key, (model, threshold, _) in models.items()}
    bundle = dict(choice=choice, models=models, limits=limits, encoder=encoder,
                  calibration_requested=apply_calibration)
    return bundle, report


def experiment(cohorts, epochs=30, families=("logistic", "forest"), reference=False):
    results = {}
    for name, external in cohorts.items():
        training = {k: v for k, v in cohorts.items() if k != name}
        if reference:
            bundle, report = account_reference(training, epochs, external)
        else:
            bundle, report = compare(training, epochs, families, external)
        results[name] = dict(selected=bundle["choice"], evaluation=report)
    return results


def train(cohorts, epochs=30, families=("logistic", "forest"), apply_calibration=False):
    return compare(cohorts, epochs, families, apply_calibration=apply_calibration)[0]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--all-classifiers", action="store_true")
    parser.add_argument("--calibrate", action="store_true",
                        help="Enable the sigmoid transform in the exported bundle")
    parser.add_argument("--account-reference", action="store_true",
                        help="Replay the Phase 9 pooled logistic baseline")
    args = parser.parse_args()
    if args.account_reference and (args.calibrate or args.all_classifiers):
        parser.error("The account reference uses its original classifier and calibration")
    if args.epochs < 1:
        parser.error("--epochs must be positive")
    families = FAMILIES if args.all_classifiers else FAMILIES[:2]
    torch.set_num_threads(1)
    cohorts = load_cohorts(args.files)
    report = experiment(cohorts, args.epochs, families, args.account_reference)
    if args.account_reference:
        bundle, scores = account_reference(cohorts, args.epochs)
    else:
        bundle, scores = compare(cohorts, args.epochs, families, apply_calibration=args.calibrate)
    choice = bundle["choice"]
    summary = dict(model=choice, calibrated=bundle["models"][choice][2] is not None,
                   validation=scores[choice])
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "selected.json").write_text(json.dumps(summary, indent=2))
    (args.output / "selection.json").write_text(json.dumps(scores, indent=2))
    joblib.dump(bundle, args.output / "detector.joblib")
    (args.output / "validation.json").write_text(json.dumps(report, indent=2))
    print("Selected", bundle["choice"])
