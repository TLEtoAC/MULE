"""Sequential Stage 2 benchmark. Target labels are reserved for evaluation.

Run with --seed 8800 and 9800, retaining only the fresh cohort on the second run.
The matched row uses fixed A8 decisions. Compare matched_fp and matched_tp
across rows for the retrospective, per-transfer baseline recall diagnostic.
"""
import argparse
from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import torch
from sklearn.model_selection import StratifiedKFold
from threadpoolctl import threadpool_limits

from detection.behaviour import fit_model, split
from detection.cluster_calibration import ClusterCalibration
from detection.evaluation import metrics
from detection.fusion import fit_candidates
from detection.learn_cutoff import target
from detection.stage2 import experiment_flows
from detection.stage2_study import FILES, prepare
from detection.thresholds import choose


def matched_errors(y, p, required):
    """Retrospective minimum alerts needed to catch at least the specified positives."""
    if required == 0:
        return 0, 0
    threshold = np.sort(p[y == 1])[-required]
    flagged = p >= threshold
    return int(flagged[y == 0].sum()), int(flagged[y == 1].sum())


def calibrated(profiles, y, raw, test_profiles, predictions):
    folds = StratifiedKFold(min(5, int(y.value_counts().min())), shuffle=True, random_state=42)
    adjusted = np.empty_like(raw)
    for train, valid in folds.split(profiles, y):
        mapper = ClusterCalibration("kmeans").fit(profiles.iloc[train], raw[train], y.iloc[train])
        adjusted[valid] = mapper.predict(profiles.iloc[valid], raw[valid])
    mapper = ClusterCalibration("kmeans").fit(profiles, raw, y)
    return target(adjusted, y), {k: mapper.predict(test_profiles[k], p) for k, p in predictions.items()}


def interactions(base, flow):
    """Cross-stage products for speed, amount conservation and partner diversity."""
    return flow.assign(
        rapid_balance=base.forward_1h * flow.balance,
        repeated_pass=base.in_to_out * flow.paired_fraction,
        similar_pass=base.similar_forward * flow.amount_similarity,
        rapid_distribution=base.forward_6h * np.log1p(flow.fan_out),
        collection=base.incoming_share * np.log1p(flow.fan_in))


def reliability(graph, owners):
    # Half of maximum flow weight at five observed payments on the thinner side.
    n = np.array([min(len(graph.received[a]), len(graph.sent[a])) for a in owners])
    return n / (n + 5.)


def separate(source, features, flows, graphs, y, weighted):
    behaviour = {k: parts[0] for k, parts in features.items()}
    bm, _, bo, _ = fit_model(behaviour[source].loc[y.index], y, True, features[source][1])
    fm, _, fo, _ = fit_model(flows[source].loc[y.index], y, True)

    def blend(k, ids, b, f):
        w = .5 * reliability(graphs[k], ids) if weighted else .5
        return (1-w)*b + w*f

    cutoff = target(blend(source, y.index, bo, fo), y)
    scores = {}
    for k, base in behaviour.items():
        x = base.join(features[k][1])[bm.feature_names_in_]
        scores[k] = blend(k, x.index, bm.predict_proba(x)[:, 1],
                          fm.predict_proba(flows[k].loc[x.index])[:, 1])
    return "weighted" if weighted else "mean", cutoff, scores


def study(data):
    graphs, original, features, labels = data
    references = {}

    @lru_cache(None)
    def block(name, source):
        return experiment_flows(name, graphs, original, source, labels)

    @lru_cache(None)
    def fit(source, variant):
        train, _ = split(labels[source])
        y = labels[source].loc[train]
        parts = {k: features[source, k] for k in labels}
        flows = block("baseline" if variant == "baseline" else "A8", source)
        if variant == "focused":
            blocks = [block(name, source) for name in ("A4", "A6", "A7")]
            flows = {k: original[k].join([b[k].drop(columns=original[k].columns) for b in blocks])
                     for k in labels}
        if variant in ("separate", "weighted"):
            return separate(source, parts, flows, graphs, y, variant == "weighted")

        def tables(k):
            base, _, network = parts[k]
            flow = interactions(base, flows[k]) if variant == "interactions" else flows[k]
            joint = base.join(flow)
            return dict(behaviour=base, flow=joint, graph=joint.join(network))

        source_tables = tables(source)
        extra = parts[source][1]
        choice, models, _ = fit_candidates(source_tables, y, None, extra)
        model, cutoff, _ = models[choice]
        predictions = {}
        for k in labels:
            x = tables(k)[choice].join(parts[k][1])[model.feature_names_in_]
            predictions[k] = model.predict_proba(x)[:, 1]
        if variant == "clusters":
            _, _, raw, _ = fit_model(source_tables[choice].loc[train], y, True, extra)
            profiles = {k: parts[k][0].iloc[:, :42] for k in labels}
            cutoff, predictions = calibrated(profiles[source].loc[train], y, raw, profiles, predictions)
        return choice, cutoff, predictions

    for name in ("baseline", "gmm", "clusters", "focused", "matched", "separate",
                 "interactions", "weighted"):
        rows = []
        for source in FILES:
            choice, fixed, predictions = fit(source, "A8" if name in ("gmm", "matched") else name)
            for k, y in labels.items():
                group, ids = ("within", split(y)[1]) if k == source else (
                    ("audit", split(y)[0]) if k in FILES else ("stress", y.index))
                scores = pd.Series(predictions[k], index=features[source, k][0].index)
                p = scores.loc[ids].to_numpy()
                truth = y.loc[ids].to_numpy()
                cutoff, fallback = fixed, None
                if name == "gmm":
                    cutoff, fallback = choose(dict(scores=scores if k != source else p, original=fixed), "gmm")
                stats = metrics(truth, p, p >= cutoff)
                if name == "baseline":
                    references[source, k] = stats["tp"]
                fp, tp = matched_errors(truth, p, references[source, k])
                rows.append(dict(experiment=name, source=source, target=k, cohort=group,
                                 model=choice, cutoff=cutoff, fallback=fallback,
                                 matched_fp=fp, matched_tp=tp, brier=np.mean((p-truth)**2), **stats))
        yield pd.DataFrame(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--uploads", type=Path, default=Path("uploads"))
    parser.add_argument("--cache", type=Path, help="Trusted cache from stage2_study for identical inputs")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=8800)
    args = parser.parse_args()
    torch.set_num_threads(1)
    with threadpool_limits(1):
        data = joblib.load(args.cache) if args.cache else prepare(args.uploads, args.seed)
        for frame in study(data):
            first = frame.experiment.iloc[0] == "baseline"
            frame["seed"] = [str(args.seed + int(k)) if k.isdigit() else "" for k in frame.target]
            if args.seed == 9800:
                frame.loc[frame.cohort == "stress", "cohort"] = "fresh"
            frame.to_csv(args.output, mode="w" if first else "a", header=first, index=False)
            print(frame.experiment.iloc[0], frame.groupby("cohort").agg(dict(
                accuracy="mean", recall="mean", f2="mean", brier="mean", fp="sum", fn="sum",
                matched_fp="sum")), flush=True)
