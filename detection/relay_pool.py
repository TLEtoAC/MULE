"""Single-layer probability and rank pooling on population-disjoint meta rows."""
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, ndtri


def _ranks(values, fit):
    """Gaussian mid-ranks against a fixed empirical training distribution."""
    ranked = np.empty_like(values)
    for col, scores in enumerate(values.T):
        ref = np.sort(scores[fit])
        lower = np.searchsorted(ref, scores, side="left")
        upper = np.searchsorted(ref, scores, side="right")
        ranked[:, col] = ndtri((lower + upper + 1) / (2 * (len(ref) + 1)))
    return ranked


def _pool(features, fit, truth, penalty, pairwise):
    """Fit nonnegative ridge-regularized evidence weights."""
    origin = features[fit].mean(axis=0)
    spread = features[fit].std(axis=0)
    values = np.clip((features-origin) / np.maximum(spread, 1e-6), -5, 5)
    x = values[fit]
    if pairwise:
        # Sample positive-minus-negative differences for a pairwise ranking loss.
        rng = np.random.default_rng(19)
        a = rng.choice(np.flatnonzero(truth == 1), size=12000)
        b = rng.choice(np.flatnonzero(truth == 0), size=12000)
        margin = x[a] - x[b]
        bounds = [(0, None)] * x.shape[1]
    else:
        values = np.column_stack([values, np.ones(len(values))])
        margin = values[fit] * (2 * truth - 1)[:, None]
        bounds = [(0, None)] * x.shape[1] + [(None, None)]
    ridge = np.full(len(bounds), penalty)
    if not pairwise:
        ridge[-1] = 0

    def loss(w):
        z = margin @ w
        value = np.logaddexp(0, -z).mean() + .5 * (ridge * w) @ w
        grad = ridge*w - (expit(-z) @ margin) / len(z)
        return value, grad

    result = minimize(loss, np.zeros(len(bounds)), method="L-BFGS-B",
                      jac=True, bounds=bounds)
    if not result.success:
        raise RuntimeError(result.message)
    return expit(values @ result.x)


def build(p, meta, y):
    """Yield 12 un-nested score pools. No dev or target rows set the rank scale."""
    fit = p.index.get_indexer(meta)
    if np.any(fit < 0) or not meta.is_unique:
        raise ValueError("Expected unique meta owners present in scores")
    truth = y.loc[meta].to_numpy(dtype=float)
    if set(truth) != {0., 1.}:
        raise ValueError("Both classes required in meta labels")
    likelihood = [c for c in p if c.startswith("lrburst_")]
    core = ["28_burst", "all_finance", "16_temporal_motifs", "20_curriculum"]
    extra = ["14_temporal", "21_iterative_hard", "12_sage", "09_episode_mil",
             "22_multi_generator", "05_tcn"]
    for scope, columns in [("core", core), ("wide", core + extra)]:
        raw = p[columns + likelihood].to_numpy(dtype=float)
        ranks = _ranks(raw, fit)
        for view, values in [("score", raw), ("rank", ranks),
                             ("both", np.column_stack([raw, ranks]))]:
            for mode, penalty in [("ridge", .005), ("pair", .05)]:
                scores = _pool(values, fit, truth, penalty, mode == "pair")
                yield f"pool_{scope}_{view}_{mode}", pd.Series(scores, index=p.index)
