"""Detect unusually coherent outgoing bursts relative to each owner's ordinary traffic."""
from itertools import combinations
from math import factorial

import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesClassifier


def _windows(owner, times, amount, incoming, days, n):
    # Time and amounts are expressed in days and multiples of the owner's median.
    debit = np.flatnonzero(~incoming)
    credit = np.flatnonzero(incoming)
    rate = (np.bincount(owner[debit], minlength=n) + 1) / (days + 3)
    signal = np.zeros((n, 15))
    if not len(debit) or not len(credit):
        return signal
    for start in range(0, len(credit), 40000):
        ix = credit[start:start+40000]
        who, value = owner[ix], amount[ix]
        pos = np.searchsorted(debit, ix)[:, None] + np.arange(6)
        dest = debit[np.minimum(pos, len(debit)-1)]
        delay = times[dest] - times[ix, None]
        valid = (pos < len(debit)) & (owner[dest] == who[:, None]) & (delay > 0) & (delay <= 3)
        out = amount[dest]
        # Under the null, outgoing amounts are lognormal and arrivals are Poisson.
        # Compare that intensity with a burst splitting most of a single receipt.
        log_out = np.log(out)
        background = np.log(rate[who, None]*3) - .5*log_out**2 - log_out - .919
        odds = np.zeros(len(ix))
        for m in range(1, 5):
            for subset in combinations(range(6), m):
                rows = np.flatnonzero(valid[:, subset[-1]] & valid[:, subset[0]])
                if not len(rows):
                    continue
                total = sum(out[rows, j] for j in subset)
                noise = sum(background[rows, j] for j in subset)
                # Smooth value conservation and uniform conditional split fractions.
                gap = np.log(total/value[rows]) - np.log(.96)
                log_density = (-.5*(gap/.13)**2 - np.log(.13) - .919 - m*np.log(total)
                               + np.log(factorial(m)*factorial(m-1)))
                odds[rows] += .25*np.exp(np.clip(log_density-noise, -40, 20))
        size = np.log(value)
        burst = np.log1p(odds)
        evidence = np.log1p(odds * np.exp(np.clip(1.8*size-1.62, -20, 15)))
        count = valid.sum(axis=1)
        pressure = count / np.sqrt(1+3*rate[who])
        ratio = (valid*out).sum(1)/value
        match = np.exp(-np.abs(np.log(np.maximum(.001, ratio)))*2)*np.log1p(value)
        for k, score in enumerate([burst, evidence, match, pressure, evidence*pressure]):
            np.maximum.at(signal[:, k], who, score)
            np.add.at(signal[:, 5+k], who, score**2)
        for k, level in enumerate([1, 2, 3, 4, 5]):
            np.add.at(signal[:, 10+k], who, evidence > level)
    return signal


def transform(events):
    frame = events.sort_values(["account_id", "timestamp"], kind="stable")
    groups = frame.groupby("account_id", sort=False)
    ids = groups.size().index
    owner = groups.ngroup().to_numpy()
    incoming = frame.direction.eq("in").to_numpy()
    times = frame.timestamp.to_numpy(dtype="datetime64[s]").astype(float)/86400
    amount = (frame.amount.clip(lower=.01) / groups.amount.transform("median").clip(lower=.01)).to_numpy()
    days = (groups.timestamp.max()-groups.timestamp.min()).dt.total_seconds().to_numpy()/86400
    x = _windows(owner, times, amount, incoming, days, len(ids))
    return ids, x


def build(events, train, labels, export=None):
    ids, x = transform(events)
    idx = ids.get_indexer(train)
    if (idx < 0).any():
        raise ValueError("Missing training owner")
    model = ExtraTreesClassifier(n_estimators=180, min_samples_leaf=18, random_state=42)
    model.fit(x[idx], labels.loc[train])
    if export is not None:
        export["28_burst"] = model
    yield "28_burst", pd.Series(model.predict_proba(x)[:, 1], index=ids)
