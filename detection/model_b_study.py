"""Isolated threshold study for the frozen Experiment 32 specialist."""

from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import torch
from threadpoolctl import threadpool_limits

from detection.scenarios import generate
from detection.specialist import CUTOFF, predict
from detection.thresholds import choose

ROOT = Path(__file__).resolve().parents[1]
RATES = (0, 1, 5, 10, 20, 50, 90, 100)
POLICIES = ("B1_fixed", "B2_otsu", "B3_bounded", "B4_optimized", "B5_blend", "B6_asymmetric", "B7_confidence")


def population(seed, rate, days):
    # Generate one extra opposite-class owner at the endpoints, then omit it.
    if rate in (0, 100):
        frame = generate(201, (1 if rate == 0 else 200) / 201, seed, days)
        return frame[frame.label.eq(rate // 100)]
    return generate(200, rate / 100, seed, days)


def batches():
    for split, start, count in [("calibration", 151000, 6), ("fresh", 152000, 10)]:
        for i in range(count):
            for j, rate in enumerate(RATES):
                seed = start + i * len(RATES) + j
                yield split, seed, population(seed, rate, [60, 120][i % 2])
    for i in range(60):
        yield "benchmark", 95000 + i, generate(250, [0.02, 0.1, 0.2][i % 3], 95000 + i, [60, 120][i % 2])


def collect():
    state = joblib.load(ROOT / "results/routed.joblib")["router"]["specialist"]
    records = []
    for split, seed, frame in batches():
        p = predict(state, frame.drop(columns="label"))
        y = frame.groupby("account_id").label.first().loc[p.index]
        records.append((split, seed, p.to_numpy(), y.to_numpy()))
        if len(records) % 10 == 0:
            print("Scored", len(records), flush=True)
    return records


def cutoff(policy, scores, bounds=None):
    if policy not in POLICIES:
        raise ValueError(policy)
    p = np.asarray(scores, dtype=float)
    if p.ndim != 1 or not p.size or not np.isfinite(p).all() or np.any((p < 0) | (p > 1)):
        raise ValueError("Expected a vector of scores in [0,1]")
    if policy == "B1_fixed":
        return CUTOFF
    raw, fallback = choose(dict(scores=p, original=CUTOFF), "otsu")
    if fallback:
        return CUTOFF
    if policy == "B2_otsu":
        return raw
    if policy == "B4_optimized":
        lo, hi = bounds
        if not 0 <= lo <= CUTOFF <= hi <= 1:
            raise ValueError("Bounds must contain the Model B cutoff")
        return float(np.clip(raw, lo, hi))
    if policy == "B5_blend":
        return 0.5 * (raw + CUTOFF)
    if policy == "B6_asymmetric":
        # Limit increases more strongly to protect recall.
        return float(np.clip(raw, CUTOFF - 0.06, CUTOFF + 0.015))
    limited = float(np.clip(raw, 0.15, 0.35))
    if policy == "B3_bounded":
        return limited
    # Weight by variance explained by the split and support for both groups.
    mask = p >= raw
    q = mask.mean()
    if q == 0 or q == 1:
        return CUTOFF
    explained = q * (1 - q) * (p[mask].mean() - p[~mask].mean()) ** 2 / p.var()
    confidence = np.clip(explained * 4 * q * (1 - q), 0, 1)
    return float(CUTOFF + confidence * (limited - CUTOFF))


def calibrate(records):
    lo, hi = np.meshgrid(np.r_[np.arange(47) / 200, CUTOFF], np.r_[CUTOFF, np.arange(47, 201) / 200])
    fp = np.zeros(lo.shape, dtype=int)
    fn = np.zeros_like(fp)
    n = 0
    for split, _, p, y in records:
        if split != "calibration":
            continue
        t = np.clip(cutoff("B2_otsu", p), lo, hi)
        fp += (y == 0).sum() - np.searchsorted(np.sort(p[y == 0]), t)
        fn += np.searchsorted(np.sort(p[y == 1]), t)
        n += len(y)
    if n == 0:
        raise ValueError("Calibration data required")
    grid = pd.DataFrame(dict(lower=lo.ravel(), upper=hi.ravel(), fp=fp.ravel(), fn=fn.ravel()))
    return grid.assign(errors=grid.fp + grid.fn, width=grid.upper - grid.lower).sort_values(
        ["errors", "fn", "width"], ascending=[True, True, False]
    )


def evaluate(records):
    bounds = None
    for policy in POLICIES:
        if policy == "B4_optimized":
            grid = calibrate(records)
            bounds = tuple(grid.iloc[0][["lower", "upper"]])
            print("Locked calibration bounds", bounds)
        print(policy, flush=True)
        for split, seed, p, y in records:
            if split == "calibration":
                continue
            t = cutoff(policy, p, bounds)
            flagged = p >= t
            tp = int(np.sum(flagged & (y == 1)))
            fp = int(np.sum(flagged & (y == 0)))
            fn = int(y.sum() - tp)
            tn = len(y) - tp - fp - fn
            recall = tp / (tp + fn) if tp + fn else np.nan
            specificity = tn / (tn + fp) if tn + fp else np.nan
            yield dict(
                policy=policy,
                split=split,
                seed=seed,
                prevalence=round(100 * y.mean()),
                cutoff=t,
                accuracy=(tp + tn) / len(y),
                recall=recall,
                balanced=(recall + specificity) / 2,
                tp=tp,
                fp=fp,
                tn=tn,
                fn=fn,
                changed=int((flagged != (p >= CUTOFF)).sum()),
            )


def report(records, folder):
    result = pd.DataFrame(evaluate(records))
    ref = pd.read_csv(ROOT / "detection/final_results.csv")
    expected = ref[ref.model == "32_vote75"].set_index("population")
    actual = result[(result.split == "benchmark") & (result.policy == "B1_fixed")].set_index("seed")
    cols = ["tp", "fp", "tn", "fn"]
    pd.testing.assert_frame_equal(actual[cols].sort_index(), expected[cols].sort_index(), check_names=False)
    result.to_csv(folder / "model_b_threshold_results.csv", index=False)
    calibrate(records).head(20).to_csv(folder / "model_b_threshold_bounds.csv", index=False)
    print(
        result.groupby(["split", "policy"])
        .agg(dict(accuracy="mean", recall="mean", balanced="mean", fp="sum", fn="sum", changed="sum"))
        .to_string()
    )
    print(
        result[result.split == "fresh"]
        .pivot_table(index="prevalence", columns="policy", values="accuracy")
        .to_string()
    )


if __name__ == "__main__":
    torch.set_num_threads(1)
    with threadpool_limits(1):
        report(collect(), ROOT / "detection")
