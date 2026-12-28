"""Single-model multiscale temporal kernels applied directly to transaction events."""
import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesClassifier


def _transform(events):
    frame = events.sort_values(["account_id", "timestamp"], kind="stable")
    groups = frame.groupby("account_id", sort=False)
    ids = groups.size().index
    owner = groups.ngroup().to_numpy()
    amount = frame.amount.to_numpy().clip(min=.01)
    relative = amount/groups.amount.transform("median").to_numpy().clip(min=.01)
    inc = frame.direction.eq("in").to_numpy()
    i = np.flatnonzero(inc)
    origin = groups.timestamp.transform("min")
    seconds = (frame.timestamp-origin).dt.total_seconds().to_numpy().astype(np.int64)
    # Separate timelines by a gap wider than any temporal filter.
    seconds += owner * (seconds.max()+8*86400)
    centers = seconds[i]
    owner_i = owner[i]
    n = len(ids)
    pooled = []

    def pool(values):
        peak = np.zeros(n)
        np.maximum.at(peak, owner_i, values)
        pooled.extend([peak, np.bincount(owner_i, values**2, minlength=n)])

    # Prefix integrals allow rectangular convolutions on irregular timestamps.
    def integral(v):
        return np.r_[0., np.cumsum(v)]
    debit = integral(~inc)
    value = integral(np.where(inc, 0, relative))
    magnitude = np.log1p(relative[i])
    left = np.searchsorted(seconds, centers, side="left")
    right = np.searchsorted(seconds, centers, side="right")
    for hour in [12, 24, 48, 72, 96, 168]:
        begin = np.searchsorted(seconds, centers-hour*3600)
        end = np.searchsorted(seconds, centers+hour*3600, side="right")
        before, after = debit[left]-debit[begin], debit[end]-debit[right]
        backward = value[left]-value[begin]
        forward = value[end]-value[right]
        # Rectified Haar responses compare activity before and after each credit.
        surge = (after-before).clip(min=0) / np.sqrt(after+before+1)
        flow = ((forward-backward)/(forward+backward+1)).clip(min=0)
        ratio = forward/relative[i]
        distance = np.log(np.maximum(.001, ratio))
        close = magnitude*np.exp(-.5*(distance/.14)**2)
        broad = magnitude*np.exp(-.5*(distance/.50)**2)
        for channel in (surge, flow*magnitude, close, broad, close*surge,
                        close*np.log1p(after), broad*flow, magnitude*(after>0)):
            pool(channel)
    return ids, np.column_stack(pooled)


def build(events, train, labels):
    ids, x = _transform(events)
    idx = ids.get_indexer(train)
    if not train.is_unique or (idx < 0).any():
        raise ValueError("Training owners must be present exactly once")
    model = ExtraTreesClassifier(n_estimators=160, min_samples_leaf=8, random_state=42)
    model.fit(x[idx], labels.loc[train])
    yield "direct_multiscale", pd.Series(model.predict_proba(x)[:, 1], index=ids)


def save(folder):
    train = pd.read_pickle(folder / "train.pkl")
    events = pd.concat([pd.read_pickle(folder/f"{split}_events.pkl")
                        for split in ("train", "meta", "cal", "dev", "hidden")],
                       ignore_index=True)
    scores = pd.DataFrame(dict(build(events, train.index, train.label)))
    if not scores.index.is_unique or not scores.direct_multiscale.between(0, 1).all():
        raise ValueError("Invalid account scores")
    scores.to_pickle(folder/"direct.pkl")
    return len(scores)
