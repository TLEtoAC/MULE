"""Offline comparison for Model A only. Run python -m detection.bounded_otsu."""

from pathlib import Path

import numpy as np
import pandas as pd
import torch
from threadpoolctl import threadpool_limits

from detection.behaviour import behaviour, split
from detection.encoder import context, encode
from detection.evaluation import transactions
from detection.fusion import detect
from detection.routing import predict_original
from detection.stage1 import core_features
from detection.stage1_study import FILES
from detection.temporal import TemporalGraph
from detection.thresholds import bounded_otsu, choose


def score(bundle, events):
    # Keep Model A fixed even when filtering owners changes the routing signature.
    base, limits = behaviour(events, limits=bundle["limits"])
    graph = TemporalGraph(events)
    z, _ = encode(graph, base, bundle["encoder"])
    network = z.loc[base.index].join(context(graph, z, base.index))
    core, extra = core_features(events, base, limits, bundle["core"])
    joint = core.join(graph.features(base.index)).join(network)
    p, integrated = predict_original(bundle["router"]["original"], events, joint, extra)
    # Reconstruct the unbounded control independently from the production decision.
    cutoff, _ = choose(dict(scores=p, original=0.5), "otsu")
    if integrated != bounded_otsu(p):
        raise AssertionError("Model A did not use its bounded cutoff")
    return pd.Series(p, index=joint.index), cutoff


def compare(source, target, group, p, cutoff, labels):
    bounded = bounded_otsu(p, 0.35, 0.75)
    scores = p.loc[labels.index]
    original = scores >= cutoff
    for method, t in [("otsu", cutoff), ("bounded", bounded)]:
        pred = scores >= t
        yield dict(
            source=source,
            target=target,
            cohort=group,
            method=method,
            cutoff=t,
            accounts=len(labels),
            accuracy=(pred == labels).mean(),
            fp=int((pred & labels.eq(0)).sum()),
            fn=int((~pred & labels.eq(1)).sum()),
            changed=int((pred != original).sum()),
        )


def study(directory):
    cases = {k: transactions(directory / f"synthetic_mule_transactions_{v}.csv") for k, v in FILES.items()}
    for source, (train, truth) in cases.items():
        bundle = detect(train, truth, build_router=True)[0]
        for target, (events, y) in cases.items():
            if target == source:
                continue
            p, t = score(bundle, events)
            for name, ids in zip(["audit", "reserved"], split(y)):
                yield from compare(source, target, name, p, t, y.loc[ids])
            # Labels construct stress batches only. Rebuild graph and features before scoring.
            for label, name in enumerate(["normal_only", "mule_only"]):
                subset = y[y == label]
                batch = events[events.account_id.isin(subset.index)].reset_index(drop=True)
                p, t = score(bundle, batch)
                yield from compare(source, target, name, p, t, subset)


def verify(rows, folder):
    keys = ["source", "target"]
    for group, file in [("audit", "accuracy_results"), ("reserved", "accuracy_validation")]:
        saved = pd.read_csv(folder / f"{file}.csv")
        ref = saved[(saved.recipe == "all/vote_k5_leaf1_w20/otsu") & (saved.cohort == group)]
        actual = rows[(rows.method == "otsu") & (rows.cohort == group)]
        cols = ["cutoff", "accounts", "accuracy", "fp", "fn"]
        pd.testing.assert_frame_equal(
            ref.set_index(keys)[cols].sort_index(), actual.set_index(keys)[cols].sort_index()
        )


if __name__ == "__main__":
    torch.set_num_threads(1)
    folder = Path(__file__).parent
    with threadpool_limits(1):
        rows = pd.DataFrame(study(folder.parent / "uploads"))
    verify(rows, folder)
    rows.to_csv(folder / "bounded_otsu_results.csv", index=False)
    print(
        rows.groupby(["cohort", "method"]).agg(
            dict(accuracy="mean", accounts="sum", fp="sum", fn="sum", changed="sum")
        )
    )
