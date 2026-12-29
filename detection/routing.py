"""Build a trusted two-expert bundle. No upload labels are used when routing."""

import argparse
import os
from tempfile import TemporaryDirectory
from pathlib import Path
import joblib
import numpy as np
import torch
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.neighbors import KNeighborsClassifier
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from detection import search_features, specialist
from detection.evaluation import transactions
from detection.stage1 import select_transitions
from detection.thresholds import bounded_otsu


def signature(events):
    owners = events.groupby("account_id")
    return np.array(
        [
            events.counterparty.nunique() / owners.ngroups,
            owners.counterparty.nunique().median(),
            owners.size().median(),
            events.counterparty.isin(owners.groups).mean(),
        ]
    )


def envelope(profiles):
    """Allow modest sampling variation around training-population ranges."""
    padding = np.array([0.2, 3.0, 20.0, 0.002])
    return np.min(profiles, axis=0) - padding, np.max(profiles, axis=0) + padding


def route(events, bounds):
    if events.account_id.nunique() < 30:
        return "legacy", "Too few owners for batch thresholds"
    x = signature(events)
    low, high = bounds
    if np.all((low <= x) & (x <= high)):
        return "experiment_32", "Activity and counterparty structure within specialist training range"
    return "original_ensemble", "Outside specialist training range"


def fit_original(events, y, graph, transitions):
    state = {}
    history = search_features.augment(events, y, {}, export=state)[0]
    keys = select_transitions(transitions, y, maximum=3)
    frame = graph.join(transitions[keys]).loc[y.index].join(history, rsuffix="_new")
    raw = frame.loc[:, ~frame.columns.str.endswith("_llr")]
    forest = ExtraTreesClassifier(n_estimators=96, min_samples_leaf=1, random_state=42, n_jobs=1)
    scaler = StandardScaler().fit(history)
    neighbours = KNeighborsClassifier(n_neighbors=min(5, len(y)))
    state.update(
        keys=keys,
        forest=forest.fit(raw, y),
        scaler=scaler,
        neighbours=neighbours.fit(np.clip(scaler.transform(history), -3, 3), y),
    )
    return state


def predict_original(state, events, graph, transitions, components=None):
    history = search_features.transform(search_features._extract(events), state["reference"]).loc[graph.index]
    frame = graph.join(transitions[state["keys"]]).join(history, rsuffix="_new")
    model = state["forest"]
    forest = model.predict_proba(frame[model.feature_names_in_])[:, 1]
    local = state["neighbours"].predict_proba(np.clip(state["scaler"].transform(history), -3, 3))[:, 1]
    if components is not None:
        components.update(forest_score=forest, neighbour_score=local)
    scores = (20 * local + 80 * forest) / 100
    return scores, bounded_otsu(scores)


def build(source, expert):
    from detection.fusion import detect

    events, labels = transactions(source)
    bundle = detect(events, labels, build_router=True)[0]
    bundle["router"]["specialist"] = expert
    return bundle


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Output exists. Choose a new file to keep the installed bundle intact.")
    torch.set_num_threads(1)
    with threadpool_limits(1):
        result = build(args.source, specialist.train_specialist())
        args.output.parent.mkdir(parents=True, exist_ok=True)
        # Publish a complete artifact without overwriting a concurrently installed bundle.
        with TemporaryDirectory(dir=args.output.parent) as tmp:
            staged = Path(tmp) / "model.joblib"
            joblib.dump(result, staged, compress=3)
            os.link(staged, args.output)
