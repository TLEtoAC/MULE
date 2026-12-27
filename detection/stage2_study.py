"""Run one isolated Stage 2 comparison. Use only trusted local cache files."""
import argparse
from pathlib import Path

import joblib
import pandas as pd
import torch
from threadpoolctl import threadpool_limits

from detection.behaviour import behaviour, split
from detection.encoder import encode, context
from detection.evaluation import metrics, transactions
from detection.fusion import fit_candidates
from detection.stage1 import core_features
from detection.stage1_study import FILES
from detection.temporal import TemporalGraph
from detection.threshold_study import sample


def prepare(directory, seed=8800):
    cases = {k: transactions(directory / f"synthetic_mule_transactions_{v}.csv")
             for k, v in FILES.items()}
    for i in range(6):
        cases[str(i)] = sample(seed+i, 250, [.02, .1, .2][i % 3], [60, 120][i % 2])
    graphs = {k: TemporalGraph(e) for k, (e, _) in cases.items()}
    flow = {k: graphs[k].features(y.index) for k, (_, y) in cases.items()}
    features = {}
    for source in FILES:
        events, labels = cases[source]
        train, _ = split(labels)
        original, limits = behaviour(events, train, adaptive=False)
        _, state = encode(TemporalGraph(events[events.account_id.isin(train)]), original.loc[train])
        settings = dict(entropy="both", duration="relative")
        for k in [source] + [key for key in cases if key != source]:
            e, _ = cases[k]
            base = original if k == source else behaviour(e, limits=limits)[0]
            z, _ = encode(graphs[k], base, state)
            network = z.loc[base.index].join(context(graphs[k], z, base.index))
            enriched, extra = core_features(e, base, limits, settings, train if k == source else None)
            features[source, k] = enriched, extra, network
    return graphs, flow, features, {k: y for k, (_, y) in cases.items()}


def evaluate(source, features, labels, flows, experiment):
    train, test = split(labels[source])

    def tables(k):
        base, _, network = features[source, k]
        joint = base.join(flows[k])
        return dict(behaviour=base, flow=joint, graph=joint.join(network))

    choice, models, _ = fit_candidates(tables(source), labels[source].loc[train], None,
                                       features[source, source][1])
    model, cutoff, _ = models[choice]
    for k, y in labels.items():
        group, ids = ("within", test) if k == source else (
            ("audit", split(y)[0]) if k in FILES else ("stress", y.index))
        x = tables(k)[choice].join(features[source, k][1]).loc[ids, model.feature_names_in_]
        p = model.predict_proba(x)[:, 1]
        actual = y.loc[ids]
        yield dict(experiment=experiment, source=source, target=k, cohort=group, model=choice,
                   cutoff=cutoff, brier=((p-actual)**2).mean(), **metrics(actual, p, p >= cutoff))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment")
    parser.add_argument("--uploads", type=Path, default=Path("uploads"))
    parser.add_argument("--cache", type=Path, help="Trusted local cache, delete when inputs change")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    torch.set_num_threads(1)
    with threadpool_limits(1):
        if args.cache and args.cache.exists():
            data = joblib.load(args.cache)
        else:
            data = prepare(args.uploads)
            if args.cache:
                joblib.dump(data, args.cache)
        from detection.stage2 import experiment_flows
        graphs, flow, features, labels = data
        rows = []
        for source in FILES:
            flows = experiment_flows(args.experiment, graphs, flow, source, labels)
            rows.extend(evaluate(source, features, labels, flows, args.experiment))
        result = pd.DataFrame(rows)
        result.to_csv(args.output, index=False)
        print(result.groupby("cohort").agg(dict(accuracy="mean", f2="mean", recall="mean",
                                                  brier="mean", fp="sum", fn="sum")))
        print(result.groupby("source").model.first())
