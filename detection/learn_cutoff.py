"""Attach a cutoff regressor to a frozen detector using independent labelled histories."""
import argparse
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import torch
from scipy.spatial.distance import cdist
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import precision_recall_curve
from sklearn.model_selection import KFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from detection.thresholds import mixture


def features(snapshot, fitted=None):
    x = np.asarray(snapshot["scores"])
    t, info = mixture(x) if fitted is None else fitted
    return {**snapshot["profile"], **info, "intersection": t if t is not None else snapshot["original"]}


def target(scores, y):
    precision, recall, boundaries = precision_recall_curve(y, scores)
    f2 = 5 * precision * recall / (4 * precision + recall + 1e-12)
    return float(boundaries[np.argmax(f2[:-1])])


def fit(histories, catboost=False):
    """Each row is a population. No account from a validation file trains its regressor."""
    rows, targets = [], []
    for snap, truth in histories:
        y = truth.loc[snap["scores"].index]
        if y.nunique() != 2 or len(y) < 30 or np.ptp(snap["scores"].values) < 1e-8:
            raise ValueError("Each history needs both classes and 30+ owners with varied scores")
        rows.append(features(snap))
        targets.append(target(snap["scores"], y))
    if len(rows) < 6:
        raise ValueError("Provide at least six independent historical populations")
    x = pd.DataFrame(rows)
    candidates = dict(ridge=make_pipeline(StandardScaler(), Ridge(alpha=100)),
                      forest=RandomForestRegressor(n_estimators=100, min_samples_leaf=2, random_state=42))
    if catboost:
        from catboost import CatBoostRegressor
        candidates["catboost"] = CatBoostRegressor(iterations=80, depth=3, verbose=False,
                                                  random_seed=42, allow_writing_files=False, thread_count=1)
    cv = KFold(5, shuffle=True, random_state=42)
    errors = {}
    for name, estimator in candidates.items():
        predicted = cross_val_predict(estimator, x, targets, cv=cv)
        errors[name] = float(np.mean(np.abs(np.clip(predicted, 0, 1) - targets)))
    best = min(errors, key=errors.get)
    scaler = StandardScaler().fit(x)
    reference = scaler.transform(x)
    # Guard against extrapolation using leave-one-population-out nearest distances.
    distances = cdist(reference, reference)
    np.fill_diagonal(distances, np.inf)
    radius = 1.5 * np.quantile(distances.min(axis=1), .95)
    return dict(estimator=candidates[best].fit(x, targets), family=best, cv_mae=errors,
                scaler=scaler, reference=reference, radius=float(radius))


def supported_prediction(snapshot, fitted=None):
    policy = snapshot.get("policy")
    if policy is None:
        raise ValueError("The supplied bundle has no learned cutoff. Run detection.learn_cutoff first")
    x = pd.DataFrame([features(snapshot, fitted)])
    z = policy["scaler"].transform(x)
    distance = float(cdist(z, policy["reference"]).min())
    radius = policy["radius"]
    if distance > radius:
        return snapshot["original"], "population outside historical support", 0.
    value = policy["estimator"].predict(x)[0]
    support = 1 - distance / radius if radius else 1.
    return float(np.clip(value, 0, 1)), None, support


def predict(snapshot):
    cutoff, reason, _ = supported_prediction(snapshot)
    return cutoff, reason


if __name__ == "__main__":
    from detection.cohorts import load_cohorts
    from detection.compare_thresholds import score

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("histories", nargs="+", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--catboost", action="store_true")
    args = parser.parse_args()
    torch.set_num_threads(1)
    bundle = joblib.load(args.model)
    histories = load_cohorts(args.histories)
    policy = fit(((score(e, bundle), y) for e, y in histories.values()), args.catboost)
    with args.output.open("xb") as out:
        joblib.dump({**bundle, "policy": policy}, out)
    print(policy["family"], policy["cv_mae"])
