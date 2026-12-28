"""Account-specific evidence for repeated bursts relative to a background process."""
from itertools import combinations
from math import factorial

import numpy as np
import pandas as pd
from scipy.special import expit
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


def _statistics(frame):
    group = frame.groupby("account_id", sort=False)
    owner = group.ngroup().to_numpy()
    ids = group.size().index
    n = len(ids)
    t = frame.timestamp.to_numpy(dtype="datetime64[s]").astype(float) / 86400
    days = (group.timestamp.max()-group.timestamp.min()).dt.total_seconds().to_numpy()/86400
    loga = np.log(frame.amount.to_numpy().clip(min=.01))
    credit = frame.direction.eq("in").to_numpy()
    outgoing = np.flatnonzero(~credit)
    incoming = np.flatnonzero(credit)
    if not len(outgoing) or not len(incoming):
        return ids, np.zeros((n, 18))
    size = np.bincount(owner)
    median = np.log(group.amount.median().clip(lower=.01).to_numpy())
    centered = (loga - median[owner]).clip(-4, 4)
    # Shrink noisy within-owner deviations to a unit log scale for sparse histories.
    spread = np.sqrt((np.bincount(owner, centered**2)+35)/(size+35)).clip(.8, 1.4)
    z = centered / spread[owner]
    count = np.bincount(owner[outgoing], minlength=n)
    pos_count = np.maximum(1, size-count)
    # Smooth intensities to avoid impossible events in sparse accounts.
    log_rate = np.log((count+1)/(days+4))
    log_credit = np.log((pos_count+1)/(days+4))
    evidence = np.zeros((n, 18))
    starts = np.r_[0, np.flatnonzero(np.diff(owner[incoming]))+1]
    rows = owner[incoming[starts]]
    per_credit = np.empty((len(incoming), 3))
    for start in range(0, len(incoming), 30000):
        ix = incoming[start:start+30000]
        who = owner[ix]
        pos = np.searchsorted(outgoing, ix)[:, None] + np.arange(7)
        after = outgoing[np.minimum(len(outgoing)-1, pos)]
        time = t[after]-t[ix, None]
        valid = (owner[after] == who[:, None]) & (time>0) & (time<=3) & (pos<len(outgoing))
        relative = np.exp(loga[after]-loga[ix,None])
        # The background density is in units of the candidate receipt.
        bg = np.log(3) + log_rate[who,None] - .5*z[after]**2 - .919
        bg -= np.log(relative) + np.log(spread[who,None])
        odds = np.zeros(len(ix))
        best = np.zeros(len(ix))
        for m in (1, 2, 3, 4):
            # A split is a point in an (m-1)-dimensional simplex.
            norm = np.log(factorial(m)*factorial(m-1)) - .919
            for subset in combinations(range(7), m):
                idx = np.flatnonzero(valid[:, subset[-1]] & valid[:, subset[0]])
                if not len(idx):
                    continue
                ratio = sum(relative[idx, j] for j in subset)
                log_noise = sum(bg[idx, j] for j in subset)
                # Relative dispersion contracts when many parts contribute to a sum.
                concentration = sum(relative[idx, j]**2 for j in subset)/ratio**2
                sigma = .105*np.sqrt(concentration+.06)
                gap = (np.log(ratio)-np.log(.955)) / sigma
                llr = norm-.5*gap**2 - np.log(sigma) - m*np.log(ratio) - log_noise
                candidate = np.exp(llr.clip(-30, 17))
                odds[idx] += .25*candidate
                best[idx] = np.maximum(best[idx], candidate)
        # Model a large receipt as an upward location shift in log amounts.
        lift = (1.95*z[ix]-1.95**2/2).clip(-9, 8)
        weights = np.exp(lift - log_credit[who]) * odds
        per_credit[start:start+len(ix)] = np.column_stack([
            weights, np.exp(lift)*best, odds*np.exp(.6*lift)])
    # Marginalize over sparse and frequent episode rates. Products allow
    # separate receipts to corroborate the same account-level hypothesis.
    for j, column in enumerate(per_credit.T):
        scaled = column/days[owner[incoming]].clip(min=7) if j == 0 else column/pos_count[owner[incoming]]
        view = evidence[:, 6*j:6*j+6]
        view[rows, 0] = np.maximum.reduceat(np.log1p(scaled), starts)
        for k, rate in enumerate((.5, 2., 4., 6.), 1):
            view[rows, k] = np.add.reduceat(np.log1p(rate*scaled), starts)-rate
        view[rows, 5] = np.add.reduceat(scaled/(scaled+1), starts)
    evidence[count == 0] = 0
    return ids, evidence


def build(events, train, labels):
    ids, x = _statistics(events.sort_values(["account_id", "timestamp"], kind="stable"))
    idx = ids.get_indexer(train)
    if (idx < 0).any():
        raise ValueError("Missing training account")
    y = labels.loc[train]
    model = ExtraTreesClassifier(n_estimators=160, min_samples_leaf=35, random_state=42)
    model.fit(x[idx], y)
    yield "lrburst_likelihood", pd.Series(model.predict_proba(x)[:, 1], index=ids)
    lr = make_pipeline(StandardScaler(), LogisticRegression(C=.25, max_iter=500))
    lr.fit(x[idx], y)
    yield "lrburst_calibrated", pd.Series(lr.predict_proba(x)[:, 1], index=ids)
    yield "lrburst_evidence", pd.Series(expit(x[:, 2]-2), index=ids)
