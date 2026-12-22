"""Reproduce one source of the Stage 1 comparison without target-label tuning."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import log_loss
from threadpoolctl import threadpool_limits

from detection import stage1
from detection.behaviour import split
from detection.cluster_calibration import METHODS
from detection.evaluation import metrics, transactions
from detection.learn_cutoff import fit as fit_policy
from detection.population import profile
from detection.temporal import TemporalGraph
from detection.threshold_study import population, sample
from detection.thresholds import choose

FILES = dict(D2="d2", Small="small_ts_matched", Matched="ts_matched")


def prepare(src, directory):
    def read(key):
        return transactions(directory / f"synthetic_mule_transactions_{FILES[key]}.csv")

    events, y = read(src)
    train, _ = split(y)
    parts, settings = stage1.blocks(events, train)

    def case(e, labels, x=None):
        x = x if x is not None else stage1.blocks(e, settings=settings)[0]
        return x, labels, TemporalGraph(e).features(labels.index), e

    cases = {k: case(*read(k)) for k in FILES if k != src}
    cases[src] = case(events, y, parts)
    for i in range(6):
        cases[str(i)] = case(*sample(3900+i, 250, [.02, .1, .2][i%3], [60, 120][i%2]))
    return cases, [case(*population(i)) for i in range(36)]


def study(src, cases, histories):
    parts, y, _, _ = cases[src]
    train, test = split(y)
    variants = [(i, None, i) for i in range(5)]
    variants.extend((5, m, d) for d in (1, 2, 4) for m in METHODS)
    for phase, method, depth in variants:
        fitted = stage1.fit(parts, y.loc[train], phase, method, depth)

        def snapshot(case):
            x, truth, flow, events = case
            _, _, p = stage1.predict(x, fitted)
            return dict(scores=pd.Series(p, index=x[0].index), original=fitted["cutoff"],
                        profile=profile(events, x[0], flow, p)), truth

        policy = fit_policy(snapshot(h) for h in histories)
        for name, case in cases.items():
            snap, labels = snapshot(case)
            snap["policy"] = policy
            if name == src:
                group, ids = "within", test
            elif name in FILES:
                group, ids = "audit", split(labels)[0]
            else:
                group, ids = "stress", labels.index
            p = snap["scores"].loc[ids]
            actual = labels.loc[ids]
            rank_cut = np.sort(p[actual == 1])[-int(np.ceil(actual.sum()*.9))]
            for rule in (["fixed"] if group == "within" else ["fixed", "gmm", "hybrid"]):
                cutoff, reason = choose(snap, rule)
                yield dict(source=src, target=name, cohort=group, phase=phase, depth=depth,
                           calibration=method or "raw", C=fitted["c"], rule=rule,
                           cutoff=cutoff, fallback=reason, brier=np.mean((p-actual)**2),
                           log_loss=log_loss(actual, p), fp90=((p >= rank_cut) & (actual == 0)).sum(),
                           **metrics(actual, p, p >= cutoff))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", choices=FILES)
    parser.add_argument("--uploads", type=Path, default=Path("uploads"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        pd.DataFrame(study(args.source, *prepare(args.source, args.uploads))).to_csv(
            args.output, index=False, float_format="%.10g")
