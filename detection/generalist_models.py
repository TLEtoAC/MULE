"""Source-only classifiers for cross-population mule detection.

Each prediction batch represents a single statement population. The router uses
its unlabelled history distribution, so splitting a batch can change its scores.
"""
import numpy as np
from sklearn.ensemble import ExtraTreesClassifier


def _forest(trees=128, **kwargs):
    return ExtraTreesClassifier(n_estimators=trees, random_state=42, n_jobs=1, **kwargs)


def _positive(model, x):
    if len(model.classes_) == 1:
        return np.full(len(x), float(model.classes_[0]))
    return model.predict_proba(x)[:, 1]


def _table(train, columns, weights=None, export=None, key=None):
    model = _forest().fit(train[columns], train.label, sample_weight=weights)
    if export is not None:
        export[key] = model
    return lambda frame: _positive(model, frame[columns])


def _router(train, columns, pooled):
    # Measure each quantile shift in units of pooled source standard deviation.
    scale = train[columns].std(ddof=0).to_numpy()
    scale = np.where(scale < 1e-8, 1., scale)

    def profile(frame):
        return np.quantile(frame[columns].to_numpy(), [.1, .5, .9], axis=0) / scale

    profiles, specialists = [], []
    for _, group in train.groupby("population"):
        if group.label.nunique() < 2:
            continue
        profiles.append(profile(group))
        specialists.append(_forest(64).fit(group[columns], group.label))

    def predict(frame):
        if not specialists or frame.empty:
            return pooled(frame) if len(frame) else np.empty(0)
        distance = np.mean(np.abs(np.asarray(profiles) - profile(frame)), axis=(1, 2))
        nearest = np.argsort(distance, kind="stable")[:3]
        votes = [_positive(specialists[i], frame[columns]) for i in nearest]
        local = np.average(votes, axis=0, weights=1 / (.01 + distance[nearest]))
        return .75 * local + .25 * pooled(frame)

    return predict


def _domain(train, columns):
    # Equal total influence per population and per observed class within it.
    groups = train.groupby("population").label
    mass = train.groupby(["population", "label"]).label.transform("size")
    weights = 1 / (groups.transform("nunique") * mass)
    return _table(train, columns, weights.to_numpy())


_BAG = [f"bag_{i}_{j}" for i in range(8) for j in range(5)]


def _episodes(frame):
    values = frame[_BAG].to_numpy(dtype=float).reshape(len(frame), 8, 5)
    return values, np.any(values != 0, axis=2)


def _mil(train, relay, export=None):
    """Alternate positive instance assignment and episode classifier fitting."""
    bags, valid = _episodes(train)
    positive = train.label.to_numpy() == 1
    pos = np.flatnonzero(positive & valid.any(axis=1))
    neg, episode = np.nonzero(~positive[:, None] & valid)
    if not len(pos) or not len(neg):
        return relay
    # Give each negative owner unit weight across all its observed episodes.
    weights = np.r_[np.ones(len(pos)), 1 / valid.sum(axis=1)[neg]]
    labels = np.r_[np.ones(len(pos)), np.zeros(len(neg))]
    # Start with the most similar and complete pass-through in each positive bag.
    risk = bags[pos, :, 0]
    for step in range(3):
        chosen = np.argmax(np.where(valid[pos], risk, -np.inf), axis=1)
        instances = np.vstack([bags[pos, chosen], bags[neg, episode]])
        model = _forest(64, min_samples_leaf=5).fit(instances, labels, sample_weight=weights)
        if step < 2:
            risk = _positive(model, bags[pos].reshape(-1, 5)).reshape(-1, 8)

    if export is not None:
        export["09_episode_mil"] = model

    def predict(frame):
        values, observed = _episodes(frame)
        base = relay(frame)
        result = base.copy()
        if observed.any():
            scores = np.zeros(observed.shape)
            scores[observed] = _positive(model, values[observed])
            active = observed.any(axis=1)
            result[active] = .75 * base[active] + .25 * scores.max(axis=1)[active]
        return result

    return predict


def _hard_negatives(train, columns):
    # Out-of-bag scores exclude every tree that fitted the scored owner.
    probe = _forest(bootstrap=True, oob_score=True).fit(train[columns], train.label)
    if len(probe.classes_) == 1:
        return lambda frame: _positive(probe, frame[columns])
    risk = probe.oob_decision_function_[:, 1]
    weights = np.where(train.label.to_numpy() == 0, 1 + 4 * risk, 1.)
    return _table(train, columns, weights)


def build(train, cal):
    """Yield independent predictors in study order. Calibration stays with the runner."""
    history = [c for c in train if c.startswith("history_")]
    peers = [c for c in train if c.startswith("peer_")]
    flow = [c for c in train if c.startswith("relay_")]
    pooled = _table(train, history)
    yield "01_pooled", pooled
    yield "02_router", _router(train, history, pooled)
    yield "03_domain", _domain(train, history + peers)
    relay = _table(train, history + flow)
    yield "04_relay", relay
    yield "05_mil", _mil(train, relay)
    yield "06_hard_negatives", _hard_negatives(train, history + flow)
