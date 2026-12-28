"""Offline bounds study using the installed D2 Model A and independent populations."""

import contextlib
import importlib.util
import io
import random
from pathlib import Path
from tempfile import TemporaryDirectory

import joblib
import numpy as np
import pandas as pd
import torch
from threadpoolctl import threadpool_limits

from detection.bounded_otsu import bounded_otsu, score, FILES, detect, split, verify
from detection.evaluation import transactions
from detection.routing import route

ROOT = Path(__file__).resolve().parents[1]
RATES = (0, 1, 5, 50, 90, 100)


def sample(seed, percent):
    """Generate independent full histories, then select the requested class mix."""
    spec = importlib.util.spec_from_file_location("generator", ROOT / "dataset gen/datagen3.py")
    generator = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(generator)
    random.seed(seed)
    np.random.seed(seed)
    with TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
        generator.OUT_CSV = str(Path(tmp) / "events.csv")
        generator.OUT_TXT = str(Path(tmp) / "summary.txt")
        generator.main()
        events, labels = transactions(generator.OUT_CSV)
    ids = []
    rng = np.random.default_rng(seed)
    for label, n in [(0, 200 - 2 * percent), (1, 2 * percent)]:
        ids.extend(rng.choice(labels.index[labels == label], n, replace=False))
    return events[events.account_id.isin(ids)].reset_index(drop=True), labels.loc[ids]


def batches(bundle, start, repeats):
    for i in range(repeats):
        for j, rate in enumerate(RATES):
            seed = start + i * len(RATES) + j
            events, y = sample(seed, rate)
            method, _ = route(events, bundle["router"]["specialist"]["bounds"])
            if method != "original_ensemble":
                raise ValueError(f"Unexpected route for {seed}: {method}")
            p, t = score(bundle, events)
            print(seed, rate, t, flush=True)
            yield seed, rate, p.loc[y.index].to_numpy(), y.to_numpy(), t


def optimize(cal, frozen):
    # Keep all six existing transfer cutoffs inside the interval. The grid
    # covers both the unbounded rule and the previously suggested bounds.
    low = np.arange(101) / 200
    high = np.arange(100, 201) / 200
    low = low[low <= min(frozen)]
    high = high[high >= max(frozen)]
    lo, hi = np.meshgrid(low, high)
    fp = np.zeros_like(lo, dtype=int)
    fn = np.zeros_like(hi, dtype=int)
    for _, _, p, y, t in cal:
        cutoff = np.clip(t, lo, hi)
        fp += (y == 0).sum() - np.searchsorted(np.sort(p[y == 0]), cutoff)
        fn += np.searchsorted(np.sort(p[y == 1]), cutoff)
    # Equal batch sizes and counts per rate. Prefer fewer misses, then wider bounds.
    table = pd.DataFrame(dict(lower=lo.ravel(), upper=hi.ravel(), fp=fp.ravel(), fn=fn.ravel()))
    return table.assign(errors=table.fp + table.fn, width=table.upper - table.lower).sort_values(
        ["errors", "fn", "width"], ascending=[True, True, False]
    )


def original_batches():
    cases = {
        k: transactions(ROOT / "uploads" / f"synthetic_mule_transactions_{v}.csv") for k, v in FILES.items()
    }
    for source, (train, truth) in cases.items():
        bundle = detect(train, truth, build_router=True)[0]
        for target, (events, y) in cases.items():
            if source == target:
                continue
            for group, labels in [("mixed", y), ("normal_only", y[y == 0]), ("mule_only", y[y == 1])]:
                batch = events[events.account_id.isin(labels.index)].reset_index(drop=True)
                p, t = score(bundle, batch)
                yield source, target, group, p.loc[labels.index], labels, t


def replay(records, lower, upper):
    rows = []
    for source, target, group, p, y, t in records:
        splits = zip(["audit", "reserved"], split(y)) if group == "mixed" else [(group, y.index)]
        for cohort, ids in splits:
            for method, cut in [
                ("otsu", t),
                ("manual", bounded_otsu(p, 0.35, 0.75)),
                ("optimized", bounded_otsu(p, lower, upper)),
            ]:
                pred = p.loc[ids] >= cut
                truth = y.loc[ids]
                rows.append(
                    dict(
                        source=source,
                        target=target,
                        cohort=cohort,
                        method=method,
                        cutoff=cut,
                        accounts=len(ids),
                        accuracy=(pred == truth).mean(),
                        fp=int((pred & truth.eq(0)).sum()),
                        fn=int((~pred & truth.eq(1)).sum()),
                        changed=int((pred != (p.loc[ids] >= t)).sum()),
                    )
                )
    result = pd.DataFrame(rows)
    verify(result, ROOT / "detection")
    if result[result.cohort.isin(["audit", "reserved"])].changed.any():
        raise ValueError("Original mixed decisions changed")
    return result


def run():
    folder = ROOT / "detection"
    bundle = joblib.load(ROOT / "results/routed.joblib")
    saved = pd.read_csv(folder / "bounded_otsu_results.csv")
    ref = saved[(saved.method == "otsu") & saved.cohort.isin(["audit", "reserved"])]
    grid = optimize(list(batches(bundle, 126000, 3)), ref.cutoff)
    winner = grid.iloc[0]
    print("Locked", winner, flush=True)
    grid.to_csv(folder / "otsu_bounds_grid.csv", index=False)
    rows = []
    for seed, rate, p, y, raw in batches(bundle, 127000, 5):
        for name, t in [
            ("standard", raw),
            ("manual", bounded_otsu(p, 0.35, 0.75)),
            ("optimized", bounded_otsu(p, winner.lower, winner.upper)),
        ]:
            pred = p >= t
            rows.append(
                dict(
                    seed=seed,
                    prevalence_pct=rate,
                    method=name,
                    cutoff=t,
                    accuracy=(pred == y).mean(),
                    fp=int((pred & (y == 0)).sum()),
                    fn=int((~pred & (y == 1)).sum()),
                    tp=int((pred & (y == 1)).sum()),
                )
            )
    result = pd.DataFrame(rows)
    result.to_csv(folder / "otsu_prevalence_results.csv", index=False)
    replay(original_batches(), winner.lower, winner.upper).to_csv(
        folder / "otsu_original_replay.csv", index=False
    )
    print(result.groupby(["prevalence_pct", "method"]).agg(dict(accuracy="mean", fp="sum", fn="sum")))


if __name__ == "__main__":
    torch.set_num_threads(1)
    with threadpool_limits(1):
        run()
