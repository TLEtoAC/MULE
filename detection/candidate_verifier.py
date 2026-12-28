"""Account-level BGLR verification of Stage 1 seeds and temporal BFS neighbours.

Run python -m detection.candidate_verifier --output comparison.csv
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from threadpoolctl import threadpool_limits

from detection.behaviour import fit_model, split
from detection.evaluation import metrics
from detection.stage2_study import FILES, evaluate, prepare


def expand(graph, seeds):
    """Retain isolated seeds. External nodes can connect owners but cannot be scored."""
    owners = set(seeds.index)
    candidates = set(seeds.index[seeds])
    for owner in sorted(candidates):
        for path in graph.paths(owner, hours=48, depth=3, budget=256):
            other = path[-1].dst if path[0].src == owner else path[0].src
            if other in owners:
                candidates.add(other)
    return pd.Series(seeds.index.isin(candidates), index=seeds.index)


def constrained_cutoff(y, seeds, candidates, scores):
    """Highest candidate threshold retaining the source seed true-positive count."""
    required = int(y[seeds].sum())
    if not required:
        return 1.
    positives = scores[candidates & y.eq(1)]
    return float(positives.nlargest(required).min())


def train_verifier(parts, graph, flow, y):
    base, transitions, network = parts
    seed, threshold, raw, _ = fit_model(base.loc[y.index], y, True, transitions)
    # Train on all source training owners so negative examples exist even
    # when very few legitimate accounts are reached by source BFS.
    joint = base.join(flow).join(network)
    verifier, _, scores, _ = fit_model(joint.loc[y.index], y, True, transitions)
    seeds = pd.Series(raw >= threshold, index=y.index)
    candidates = expand(graph, seeds)
    cutoff = constrained_cutoff(y, seeds, candidates, pd.Series(scores, index=y.index))
    return seed, threshold, verifier, cutoff


def verify(fitted, parts, graph, flow):
    """No labels required. Reconsider each reached owner, including every seed."""
    seed, threshold, verifier, cutoff = fitted
    base, transitions, network = parts
    x = base.join(transitions)
    result = pd.DataFrame(index=x.index)
    result["stage1"] = seed.predict_proba(x[seed.feature_names_in_])[:, 1]
    result["seed"] = result.stage1 >= threshold
    result["candidate"] = expand(graph, result.seed)
    result["verified_score"] = 0.
    if result.candidate.any():
        joint = x.loc[result.candidate].join(flow).join(network)
        result.loc[result.candidate, "verified_score"] = verifier.predict_proba(
            joint[verifier.feature_names_in_])[:, 1]
    result["accepted"] = result.candidate & (result.verified_score >= cutoff)
    # Exploratory safeguard. Overturn seeds only below one tenth of the
    # source cutoff. New neighbours must clear the original threshold.
    result["guarded"] = result.accepted | (result.seed & (result.verified_score >= cutoff / 10))
    return result


def compare(data):
    graphs, flow, features, labels = data
    for source in FILES:
        train, test = split(labels[source])
        fitted = train_verifier(features[source, source], graphs[source], flow[source],
                                labels[source].loc[train])
        yield from evaluate(source, features, labels, flow, "default")
        for k, y in labels.items():
            cohort, ids = ("within", test) if k == source else (
                ("audit", split(y)[0]) if k in FILES else ("stress", y.index))
            parts = features[source, k]
            if k == source:
                # Exclude in-sample owners as BFS starting points for within-file evaluation.
                parts = tuple(p.loc[ids] for p in parts)
            r = verify(fitted, parts, graphs[k], flow[k]).loc[ids]
            truth = y.loc[ids]
            for method, score, flags, cutoff in (
                ("stage1", r.stage1, r.seed, fitted[1]),
                ("bfs_bglr", r.verified_score, r.accepted, fitted[3]),
                ("guarded", r.verified_score, r.guarded, fitted[3])):
                yield dict(experiment=method, source=source, target=k, cohort=cohort,
                           model=method, cutoff=cutoff,
                           seed_cutoff=cutoff/10 if method == "guarded" else cutoff,
                           brier=((score-truth)**2).mean(),
                           **metrics(truth, score, flags),
                           new_candidates=int((r.candidate & ~r.seed).sum()),
                           recovered=int((~r.seed & flags & truth.eq(1)).sum()),
                           added_fp=int((~r.seed & flags & truth.eq(0)).sum()),
                           lost=int((r.seed & ~flags & truth.eq(1)).sum()),
                           removed_fp=int((r.seed & ~flags & truth.eq(0)).sum()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--uploads", type=Path, default=Path("uploads"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=8800)
    args = parser.parse_args()
    torch.set_num_threads(1)
    with threadpool_limits(1):
        pd.DataFrame(compare(prepare(args.uploads, args.seed))).to_csv(args.output, index=False)
