"""Adaptive triage and optional supervised or positive-unlabelled ranking."""
import numpy as np
import pandas as pd
from scipy.special import expit
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import precision_recall_curve

from .learning import FAMILIES


def combine(features, evidence):
    quality = features[[k + "_quality" for k in FAMILIES]].copy()
    quality.columns = list(FAMILIES)
    quality = quality.clip(0, 1)
    # Repeated views of one event must not count as independent corroboration.
    raw = evidence[list(FAMILIES)]
    correlation = raw.where(quality > 0).corr(method="spearman", min_periods=8)
    redundant = correlation.clip(lower=0).fillna(0).to_numpy() ** 2
    np.fill_diagonal(redundant, 0.)
    support = raw * np.sqrt(quality)
    # A widespread economic role is weak evidence. Discount its background
    # level on the odds scale, retaining a finite score for typical cases.
    # Pool over all owners so rare, well-observed roles retain their strength.
    background = support.median().clip(lower=.25, upper=.98)
    inflation = (3*background/(1-background)) ** (len(raw)/(len(raw)+20))
    support = support / (support + (1-support)*inflation)
    votes = support.to_numpy()
    weights = votes / (1 + votes @ redundant)
    weights /= np.maximum(weights.sum(axis=1, keepdims=True), 1.e-8)
    pooled = (votes * weights).sum(axis=1)
    strongest = support.max(axis=1)
    base = (strongest + pooled) / 2
    # Outliers and poor reconstructions may amplify evidence, never create it.
    surprise = evidence[["anomaly", "masked"]].mean(axis=1)
    base += surprise * strongest * (1-base)
    # Recurring reciprocal exchange can look like perfect pass-through.
    # Retain more evidence when money also reaches distinct recipients.
    corroboration = np.maximum(support.graph, support.temporal)
    base *= 1 - features.benign_score * (1 - corroboration**2)
    result = support.add_prefix("support_")
    result["confidence"] = quality.mean(axis=1)
    result["alternative"] = features.benign_score
    result["unusual"] = surprise
    result["base_score"] = base.clip(0, 1)
    return result


def fit_review_model(history, *, positive_only=False, seed=17, min_precision=0., max_fpr=1.):
    """Fit on prior scored snapshots only. Use the latest period for threshold selection.

    Required columns: period (UTC date), account_id, outcome (0, 1, or missing),
    and the columns saved in fusion.csv. Never assume missing outcomes are clean.
    """
    if not (0 <= min_precision <= 1 and 0 <= max_fpr <= 1):
        raise ValueError("Invalid performance constraints")
    x = history.reset_index(drop=True).copy()
    x["period"] = pd.to_datetime(x.period, utc=True, errors="raise")
    if x.period.isna().any() or x.duplicated(["account_id", "period"]).any():
        raise ValueError("Require unique dated account snapshots")
    columns = ["support_"+k for k in FAMILIES] + ["confidence", "alternative", "unusual", "base_score"]
    valid = x.period == x.period.max()
    train = ~valid & ~x.account_id.isin(x.loc[valid, "account_id"])
    labels = pd.to_numeric(x.outcome.replace("", np.nan), errors="raise")
    if not labels.dropna().isin([0, 1]).all():
        raise ValueError("outcome must be 0, 1 or missing")
    train &= labels.notna() if not positive_only else (labels.isna() | labels.eq(1))
    target = labels.eq(1).astype(int)
    if target[train].nunique() < 2:
        raise ValueError("Need earlier independent training accounts of both classes")
    rng = np.random.default_rng(seed)
    coef = []
    for _ in range(12 if positive_only else 1):
        rows = x.index[train]
        if positive_only:
            known = x.index[train & target.eq(1)]
            pool = x.index[train & labels.isna()]
            rows = np.r_[known, rng.choice(pool, min(len(pool), 5*len(known)), replace=False)]
        learner = LogisticRegression(class_weight="balanced" if positive_only else None)
        learner.fit(x.loc[rows, columns], target.loc[rows])
        coef.append([float(learner.intercept_[0]), *learner.coef_[0].tolist()])
    model = dict(version=1, columns=columns, coefficients=coef,
                 mode="PU" if positive_only else "supervised",
                 through=x.period.max().isoformat())
    valid &= labels.notna() & x.confidence.gt(0)
    if target[valid].nunique() != 2:
        raise ValueError("Latest period needs confirmed positives and negatives for validation")
    scores = predict(x.loc[valid], model)
    y = target[valid].to_numpy()
    p, r, thresholds = precision_recall_curve(y, scores)
    p, r = p[:-1], r[:-1]
    negatives = np.sort(scores[y==0])
    fpr = 1 - np.searchsorted(negatives, thresholds) / len(negatives)
    feasible = (p >= min_precision) & (fpr <= max_fpr) & (r > 0)
    if not feasible.any():
        raise ValueError("No nonempty validation decision satisfies the requested constraints")
    f2 = 5*p*r / np.maximum(4*p+r, 1e-12)
    best = np.argmax(np.where(feasible, f2, -1))
    model["threshold"] = float(thresholds[best])
    return model


def predict(frame, model):
    if model.get("version") != 1:
        raise ValueError("Expected a MANTA review model in JSON format")
    x = frame[model["columns"]].to_numpy(dtype=float)
    coef = np.asarray(model["coefficients"], dtype=float)
    if coef.ndim != 2 or not len(coef) or not np.isfinite(coef).all():
        raise ValueError("Invalid review model")
    return expit(x @ coef[:, 1:].T + coef[:, 0]).mean(axis=1)


def decide(features, evidence, fusion, leads, threshold=None, model=None, budget=None):
    observed = fusion.confidence.gt(0)
    score = fusion.base_score.copy()
    if model is not None:
        score = pd.Series(predict(fusion, model), index=features.index)
        if threshold is None:
            threshold = model["threshold"]
    score = score.where(observed, 0.)
    if threshold is None:
        # Unsupervised operating prior. No fixed alert rate or probability claim.
        values = score[observed]
        if len(values):
            bounded = values.clip(1.e-6, 1-1.e-6)
            log_odds = np.log(bounded/(1-bounded))
            center = log_odds.median()
            spread = (log_odds-center).abs().median()
            # A broad distribution should still admit strong independent leads.
            margin = np.clip(3*1.4826*spread, .5, 3.)
            # Gradually trust empirical dispersion. One observed owner cannot
            # provide their own reference population.
            trust = (len(values)-1)/(len(values)+15)
            threshold = .52 + trust*max(0., float(expit(center + margin))-.52)
        else:
            threshold = .52
    if not 0 <= threshold <= 1 or (budget is not None and budget < 0):
        raise ValueError("Threshold must be in [0,1] and budget nonnegative")
    flag = observed & score.ge(threshold) & score.gt(0)
    rank = score.rank(method="first", ascending=False).astype(int)
    if budget is not None:
        flag &= rank.le(budget)
    unusual = fusion.unusual.ge(.75)
    label = np.select(
        [~observed, flag & score.ge((1+threshold)/2), flag, score.ge(.7*threshold),
         leads.gt(.2), unusual],
        ["insufficient visibility", "critical review", "high risk", "emerging risk",
         "network lead", "unusual"], default="low observed risk")
    votes = fusion.filter(like="support_")
    top = votes.idxmax(axis=1).str.removeprefix("support_").where(votes.max(axis=1)>0, "none")
    return pd.DataFrame(dict(review_rank=rank, risk_score=score, threshold=threshold,
        bglr_pred=flag, decision=label, confidence=fusion.confidence, network_lead=leads,
        primary_evidence=top, role=features.role_name, alternative=features.benign_name,
        alternative_support=features.benign_score, unusual=unusual), index=features.index)
