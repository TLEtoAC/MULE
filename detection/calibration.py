"""Select a shared cutoff by worst validation F2 and calibrate without test labels."""
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss


def logit(scores):
    p = np.clip(np.asarray(scores), 1e-7, 1 - 1e-7)
    return np.log(p / (1 - p)).reshape(-1, 1)


def calibrate(y, scores):
    model = LogisticRegression().fit(logit(scores), y)
    return model if model.coef_[0, 0] > 0 else None


def probability(scores, model):
    if model is None:
        return np.asarray(scores)
    return model.predict_proba(logit(scores))[:, 1]


def select_cutoff(y, scores, domains):
    """Evaluate unique score thresholds with sorted per-domain prefix counts."""
    cutoffs = np.unique(scores)
    curves = {}
    individual = {}
    for name, idx in domains.groupby(domains).groups.items():
        s = scores.loc[idx].to_numpy()
        target = y.loc[idx].to_numpy()
        order = np.argsort(s)
        start = np.searchsorted(s[order], cutoffs)
        hits = target.sum() - np.r_[0, target[order].cumsum()][start]
        curves[name] = 5 * hits / (4 * target.sum() + len(s) - start)
        individual[name] = float(cutoffs[np.argmax(curves[name])])
    matrix = np.stack(list(curves.values()))
    # Maximise worst F2, then mean F2, then prefer fewer alerts.
    best = np.lexsort((cutoffs, matrix.mean(axis=0), matrix.min(axis=0)))[-1]
    return float(cutoffs[best]), {k: float(v[best]) for k, v in curves.items()}, individual


def reliability(y, scores, model):
    p = probability(scores, model)
    return dict(brier_raw=float(brier_score_loss(y, scores)),
                brier_calibrated=float(brier_score_loss(y, p)),
                mean_risk=float(p.mean()), prevalence=float(np.mean(y)),
                risk_quantiles=np.quantile(p, [.1, .5, .9]).tolist())
