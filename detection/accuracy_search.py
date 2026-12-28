"""Transfer search. Select on audit labels, evaluate only frozen recipes on reserved labels."""
import argparse
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import torch
from threadpoolctl import threadpool_limits

from detection.behaviour import split
from detection.evaluation import transactions
from detection.fusion import fit_candidates
from detection import search_models
from detection.stage1 import select_transitions
from detection.stage2_study import FILES, prepare, sample
from detection.thresholds import choose
from detection.temporal import transfers


ROUNDS = {
    "candidates": ["core", "new", "flow", "all"],
    "refinements": ["core", "new", "flow", "all"],
    "final_refinements": ["core", "new", "flow", "all"],
    "tight_refinements": ["new", "all"],
    "cross_refinements": ["all"],
    "vote_refinements": ["all"],
}


def read_events(directory, validation):
    cases = {k: transactions(directory / f"synthetic_mule_transactions_{v}.csv")[0]
             for k, v in FILES.items()}
    if validation:
        for i in range(6):
            cases[str(i)] = sample(18800+i, 250, [.02, .1, .2][i % 3], [60, 120][i % 2])[0]
    return cases


def scores(data, events, source, families, stage):
    _, flow, parts, labels = data
    train, _ = split(labels[source])
    y = labels[source].loc[train]
    targets = {k: e for k, e in events.items() if k != source}
    tables = {}
    for k in events:
        base, _, network = parts[source, k]
        joint = base.join(flow[k])
        tables[k] = dict(behaviour=base, flow=joint, graph=joint.join(network))
    extra = parts[source, source][1]
    keys = select_transitions(extra, y, maximum=3)
    core = {k: tables[k]["graph"].join(parts[source, k][1][keys]) for k in events}
    if "core" in families and stage == "candidates":
        choice, models, _ = fit_candidates(tables[source], y, None, extra)
        model, t, _ = models[choice]
        yield "default", t, {k: model.predict_proba(core[k].loc[labels[k].index, model.feature_names_in_])[:, 1]
                             for k in targets}
    if set(families) - {"core"}:
        from detection.search_features import augment
        e = events[source]
        a, b = augment(e[e.account_id.isin(train)], y, targets)
        new = {source: a, **b}
    for family in families:
        def frame(k, ids):
            if family == "core":
                return core[k].loc[ids]
            block = new[k].loc[ids]
            if family == "new":
                return block
            if family == "flow":
                return block.join(flow[k].loc[ids], rsuffix="_flow")
            if family == "all":
                return core[k].loc[ids].join(block, rsuffix="_new")
            raise ValueError(family)
        x = frame(source, train)
        test = {k: frame(k, labels[k].index) for k in targets}
        for name, p in getattr(search_models, stage)(x, y, test):
            yield family + "/" + name, .5, p


def measure(y, p, t):
    pred = p >= t
    fp = int((pred & (y == 0)).sum())
    fn = int((~pred & (y == 1)).sum())
    return dict(accuracy=float(np.mean(pred == y)), recall=float(pred[y == 1].mean()),
                fp=fp, fn=fn, accounts=len(y), brier=float(np.mean((p-y)**2)), cutoff=t)


def evaluate(data, events, families, validation=False, recipes=None, stage="candidates"):
    labels = data[-1]
    for key, frame in events.items():
        owners = pd.Index(frame.account_id.unique())
        if (not owners.sort_values().equals(labels[key].index.sort_values())
                or transfers(frame) != data[0][key].edges):
            raise ValueError(f"Cache input mismatch for {key}")
    for source in FILES:
        print(source, flush=True)
        for model, fixed, predictions in scores(data, events, source, families, stage):
            for k, p in predictions.items():
                ids = split(labels[k])[int(validation)] if k in FILES else labels[k].index
                idx = labels[k].index.get_indexer(ids)
                y = labels[k].loc[ids].to_numpy()
                for rule in (["fixed"] if model == "default" else ["fixed", "gmm", "otsu"]):
                    name = model + "/" + rule
                    if recipes and name not in recipes:
                        continue
                    t, _ = choose(dict(scores=p, original=fixed), rule)
                    yield dict(recipe=name, source=source, target=k,
                               cohort="synthetic" if k not in FILES else "reserved" if validation else "audit",
                               **measure(y, p[idx], t))


def leaderboard(rows):
    """Rank by macro accuracy only after checking all six directed transfers."""
    expected = {(a, b) for a in FILES for b in FILES if a != b}
    groups = rows.groupby(["round", "recipe"])
    for key, subset in groups:
        if (len(subset) != len(expected) or set(zip(subset.source, subset.target)) != expected
                or not subset.cohort.eq("audit").all() or subset.accuracy.isna().any()):
            raise ValueError(f"Invalid development transfers for {key}")
    return groups.agg(dict(accuracy="mean", recall="mean", fp="sum", fn="sum",
                           brier="mean")).reset_index().sort_values(
        ["accuracy", "recipe"], ascending=[False, True])


def run_study(data, events, output):
    results = []
    for number, (stage, families) in enumerate(ROUNDS.items(), 1):
        rows = pd.DataFrame(evaluate(data, events, families, stage=stage))
        rows["round"] = number
        results.append(rows)
    detail = pd.concat(results, ignore_index=True)
    ranked = leaderboard(detail)
    detail.to_csv(output, index=False)
    ranked.to_csv(output.with_name(output.stem + "_ranking.csv"), index=False)
    print(ranked.head(10))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--uploads", type=Path, default=Path("uploads"))
    ap.add_argument("--cache", type=Path, help="Trusted stage2_study.prepare cache matching the inputs")
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--families", nargs="+", default=["core", "new", "flow", "all"])
    ap.add_argument("--stage", default="candidates", choices=[*ROUNDS, "study"])
    ap.add_argument("--validate", nargs="+", help="Frozen recipes to test alongside the default")
    args = ap.parse_args()
    if args.stage == "study" and args.validate:
        ap.error("Use a single stage for frozen validation")
    torch.set_num_threads(1)
    with threadpool_limits(1):
        data = joblib.load(args.cache) if args.cache else prepare(args.uploads, 18800)
        events = read_events(args.uploads, bool(args.validate))
        if args.stage == "study":
            run_study(data, events, args.output)
            raise SystemExit(0)
        recipes = args.validate + ["default/fixed"] if args.validate else None
        df = pd.DataFrame(evaluate(data, events, args.families, bool(args.validate), recipes, args.stage))
        if args.validate and "default/fixed" not in set(df.recipe):
            baseline = evaluate(data, events, ["core"], True, ["default/fixed"])
            df = pd.concat([pd.DataFrame(baseline), df], ignore_index=True)
        if recipes and set(recipes) != set(df.recipe):
            raise ValueError("Requested recipe unavailable for this stage and feature set")
        df.to_csv(args.output, index=False)
        print(df.groupby(["cohort", "recipe"]).agg(dict(accuracy="mean", recall="mean",
            fp="sum", fn="sum")).sort_values("accuracy", ascending=False).head(15))
