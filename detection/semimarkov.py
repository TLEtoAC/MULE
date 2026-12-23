"""Five-state holding times. Rows use the same state precedence as Phase 2."""
import numpy as np
import pandas as pd

from detection.stage1 import counts, paths


def runs(states):
    changes = np.flatnonzero(np.diff(states)) + 1
    lengths = np.diff(np.r_[0, changes])
    exits = (states[changes - 1], states[changes])
    total = np.zeros((5, 5))
    n = np.zeros((5, 5), dtype=int)
    np.add.at(total, exits, lengths)
    np.add.at(n, exits, 1)
    return total / np.maximum(n, 1), n, lengths, exits[0], len(states)-lengths.sum()


def matrices(events, limits):
    result = {}
    for freq, prefix in (("D", "daily"), ("W", "weekly")):
        items = {}
        for owner, x, lim in paths(events, freq, limits):
            a, b, n = x.T
            states = np.select([n == 0, a > lim[0], b > lim[1], n > lim[2]],
                               [4, 1, 2, 3], default=0)
            c = counts(states, 5)
            p = (c + .2) / (c.sum(axis=1, keepdims=True) + 1)
            d, support, lengths, origins, age = runs(states)
            items[owner] = (p, d, support, lengths, origins, age, states[-1])
        result[prefix] = items
    return result


def matrix_frames(data):
    frames = {}
    for k, name in enumerate(("transition", "duration", "support")):
        tables = []
        for prefix, items in data.items():
            columns = [f"{prefix}_{name}_{i+1}_{j+1}" for i, j in np.ndindex(5, 5)]
            tables.append(pd.DataFrame([v[k].ravel() for v in items.values()],
                                       index=list(items), columns=columns))
        frames[name] = pd.concat(tables, axis=1).rename_axis("account_id")
    return frames


def both(frames):
    return frames["duration"]


def daily(frames):
    return both(frames).filter(regex="^daily_")


def supported(frames):
    return both(frames).join(np.log1p(frames["support"]))


def prior(frames, train):
    """Pooled duration per exit, falling back to the origin then the calendar mean."""
    d = both(frames).loc[train].to_numpy().reshape(-1, 2, 5, 5)
    n = frames["support"].loc[train].to_numpy().reshape(d.shape)
    total = (d*n).sum(axis=0)
    count = n.sum(axis=0)
    def mean(t, c, fallback):
        return np.where(c > 0, t / np.maximum(c, 1), fallback)
    calendar = mean(total.sum((1, 2)), count.sum((1, 2)), 1.)
    origin = mean(total.sum(2), count.sum(2), calendar[:, None])
    return mean(total, count, origin[:, :, None]).ravel()


def bayesian(frames, reference, strength=5):
    n = frames["support"].to_numpy()
    return (both(frames)*n + strength*reference) / (n + strength)


def relative(frames, reference):
    return np.log(bayesian(frames, reference) / reference)


def frequent(frames, train, limit=6):
    """Keep well-covered exit types per calendar without consulting labels."""
    observed = both(frames).loc[train].gt(0).sum()
    return [key for freq in ("daily", "weekly")
            for key in observed[observed > 0].filter(like=freq).nlargest(limit).index]


def distributions(data):
    """Pool completed runs by state across all destinations."""
    rows = {}
    for prefix, items in data.items():
        for owner, (_, _, _, lengths, origins, _, _) in items.items():
            row = rows.setdefault(owner, {})
            for i in range(5):
                values = lengths[origins == i]
                stats = (np.median(values), values.std(), values.max(), (values == 1).mean(),
                         (values <= 3).mean()) if len(values) else (0.,)*5
                for name, value in zip(("median", "sd", "max", "one", "within3"), stats):
                    row[f"{prefix}_run_{i+1}_{name}"] = value
    return pd.DataFrame.from_dict(rows, orient="index")


def censored(data, events, end):
    """Assume continuous observation through the stated snapshot endpoint."""
    last = events.groupby("account_id").timestamp.max()
    end = pd.Timestamp(end)
    if end < last.max():
        raise ValueError("Observation end precedes a transaction")
    rows = {}
    for prefix, items in data.items():
        freq = "D" if prefix == "daily" else "W"
        gap = end.to_period(freq).ordinal - last.dt.to_period(freq).astype("int64")
        for owner, (_, _, _, _, _, age, state) in items.items():
            row = rows.setdefault(owner, {})
            idle = gap.at[owner]
            row[f"{prefix}_trailing_idle"] = idle
            row[f"{prefix}_last_active_run"] = age
            row[f"{prefix}_active_censored"] = int(idle == 0)
            for i in range(5):
                row[f"{prefix}_open_{i+1}"] = (idle if i == 4 else 0) if idle else (
                    age if i == state else 0)
    return pd.DataFrame.from_dict(rows, orient="index")


ORIGINAL = ("both", "daily", "support", "bayesian", "relative", "selected",
               "distributions", "censored")


# The existing relative variant already combines smoothing and normalization.
# (selection limit per calendar, pseudo-exit count, normalize, calendar, add support)
COMBINATIONS = {
    "normalized": (None, 0, True, None, False),
    "selected-normalized": (6, 0, True, None, False),
    "selected-bayesian": (6, 5, False, None, False),
    "combined": (6, 5, True, None, False),
    "combined-daily": (6, 5, True, "daily", False),
    "combined-weekly": (6, 5, True, "weekly", False),
    "combined-weak": (6, 1, True, None, False),
    "combined-strong": (6, 20, True, None, False),
    "combined-top3": (3, 5, True, None, False),
    "combined-top9": (9, 5, True, None, False),
    "combined-support": (6, 5, True, None, True),
}
EXPERIMENTS = (*ORIGINAL, *COMBINATIONS)


def combination(name, frames, settings, train):
    limit, strength, normalize, calendar, support = COMBINATIONS[name]
    if train is not None:
        settings["duration_prior"] = prior(frames, train)
    reference = settings["duration_prior"]
    if strength:
        values = bayesian(frames, reference, strength)
    else:
        # Impute no observed exit at the reference, giving zero log deviation.
        values = both(frames)
        values = values.where(values.gt(0), pd.Series(reference, index=values.columns), axis=1)
    if normalize:
        values = np.log(values / reference)
    if limit:
        key = f"duration_keys_{limit}"
        if train is not None:
            settings[key] = frequent(frames, train, limit)
        values = values[settings[key]]
    if calendar:
        values = values.filter(regex=f"^{calendar}_")
    if support:
        keys = values.columns.str.replace("_duration_", "_support_", regex=False)
        values = values.join(np.log1p(frames["support"][keys]))
    return values


def features(name, frames, data, events, settings, train=None, end=None):
    if name in COMBINATIONS:
        return combination(name, frames, settings, train)
    if name == "both":
        return both(frames)
    if name == "daily":
        return daily(frames)
    if name == "support":
        return supported(frames)
    if name in ("bayesian", "relative"):
        if train is not None:
            settings["duration_prior"] = prior(frames, train)
        fn = bayesian if name == "bayesian" else relative
        return fn(frames, settings["duration_prior"])
    if name == "selected":
        if train is not None:
            settings["duration_keys"] = frequent(frames, train)
        return both(frames)[settings["duration_keys"]]
    if name == "distributions":
        return distributions(data)
    if name == "censored":
        return censored(data, events, events.timestamp.max() if end is None else end)
    raise ValueError("Unknown semi-Markov experiment")
