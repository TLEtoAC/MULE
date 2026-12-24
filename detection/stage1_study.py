"""Reproduce one source of the Stage 1 comparison without target-label tuning."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import log_loss
from threadpoolctl import threadpool_limits

from detection import stage1, semimarkov, entropy
from detection.behaviour import split
from detection.cluster_calibration import METHODS
from detection.evaluation import metrics, transactions
from detection.learn_cutoff import fit as fit_policy
from detection.population import profile
from detection.temporal import TemporalGraph
from detection.threshold_study import population, sample
from detection.thresholds import choose

FILES = dict(D2="d2", Small="small_ts_matched", Matched="ts_matched")


def prepare(src, directory, durations=False, combinations=False, entropies=False):
    experiments = semimarkov.EXPERIMENTS if combinations else semimarkov.ORIGINAL

    def read(key):
        return transactions(directory / f"synthetic_mule_transactions_{FILES[key]}.csv")

    events, y = read(src)
    train, _ = split(y)
    parts, settings = stage1.blocks(events, train)

    def case(e, labels, x=None):
        training = x is not None
        x = x if x is not None else stage1.blocks(e, settings=settings)[0]
        if entropies:
            x = (x[:3], entropy.features(x))
        elif durations:
            data = semimarkov.matrices(e, settings["limits"])
            frames = semimarkov.matrix_frames(data)
            extras = {name: semimarkov.features(name, frames, data, e, settings,
                                                train if training else None)
                      for name in experiments}
            x = (x[:3], extras)
        return x, labels, TemporalGraph(e).features(labels.index), e

    cases = {src: case(events, y, parts)}
    cases.update({k: case(*read(k)) for k in FILES if k != src})
    for i in range(6):
        cases[str(i)] = case(*sample(3900+i, 250, [.02, .1, .2][i%3], [60, 120][i%2]))
    if combinations or entropies:
        for i in range(6):
            cases[f"fresh{i}"] = case(*sample(7800+i, 250, [.02, .1, .2][i%3], [60, 120][i%2]))
    return cases, [case(*population(i)) for i in range(36)]


def augmented_study(src, cases, histories):
    _, extras_by_variant = cases[src][0]
    for variant in ("baseline", *extras_by_variant):
        def augment(case):
            (x, extras), labels, flow, e = case
            if variant != "baseline":
                x = [x[0], x[1].join(extras[variant]), x[2]]
            return x, labels, flow, e

        variants = [(2, None, 2), (5, "kmeans", 2)]
        for row in study(src, {k: augment(v) for k, v in cases.items()},
                         [augment(h) for h in histories], variants):
            yield dict(experiment=variant, **row)


def study(src, cases, histories, variants=None):
    parts, y, _, _ = cases[src]
    train, test = split(y)
    if variants is None:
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
                group = "fresh" if name.startswith("fresh") else "stress"
                ids = labels.index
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
    parser.add_argument("--durations", action="store_true", help="Compare eight five-state experiments")
    parser.add_argument("--combinations", action="store_true", help="Include duration combinations and fresh seeds")
    parser.add_argument("--entropy", action="store_true", help="Compare six entropy variants and fresh seeds")
    args = parser.parse_args()
    if args.entropy and (args.durations or args.combinations):
        parser.error("Run entropy and duration studies separately")
    args.durations = args.durations or args.combinations
    benchmark = augmented_study if args.durations or args.entropy else study
    with threadpool_limits(limits=1):
        inputs = prepare(args.source, args.uploads, args.durations, args.combinations, args.entropy)
        pd.DataFrame(benchmark(args.source, *inputs)).to_csv(
            args.output, index=False, float_format="%.10g")
