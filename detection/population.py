"""Label-free summaries for one statement snapshot and one frozen classifier."""
import numpy as np
import pandas as pd


def profile(events, behaviour, flow, raw):
    scores = pd.Series(raw, dtype=float)
    amount = events.amount
    gaps = events.groupby("account_id").timestamp.diff().dt.total_seconds()
    hist = np.histogram(scores, bins=20, range=(0, 1))[0] / len(scores)
    mass = hist[hist > 0]
    values = dict(
        owners=len(scores), entries_per_owner=len(events) / len(scores),
        span_days=(events.timestamp.max() - events.timestamp.min()).total_seconds() / 86400,
        median_amount=amount.median(), amount_iqr=amount.quantile(.75) - amount.quantile(.25),
        amount_skew=amount.skew(), median_gap_seconds=gaps.median() if gaps.notna().any() else 0,
        multihop=(flow.max_depth >= 2).mean(),
        score_mean=scores.mean(), score_sd=scores.std(ddof=0),
        score_skew=scores.skew(), score_kurtosis=scores.kurt(),
        score_entropy=-np.dot(mass, np.log(mass)))
    for q in (.1, .25, .5, .75, .9, .95, .99):
        values[f"score_p{int(q*100)}"] = scores.quantile(q)
    for prefix in ("daily_", ""):
        values[prefix + "single_period"] = (behaviour[prefix + "periods"] == 1).mean()
        pi = behaviour[[prefix + f"pi_S{i}" for i in range(1, 6)]]
        values[prefix + "uniform"] = np.isclose(pi, .2).all(axis=1).mean()
    for frame in (behaviour, flow):
        for key, col in frame.items():
            values[key + "_mean"] = col.mean()
            values[key + "_sd"] = col.std(ddof=0)
    # Moments and gaps may be undefined for short histories.
    return {k: float(v) if np.isfinite(v) else 0. for k, v in values.items()}
