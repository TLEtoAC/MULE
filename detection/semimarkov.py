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


def frequent(frames, train):
    """Keep six well-covered exit types per calendar without consulting labels."""
    observed = both(frames).loc[train].gt(0).sum()
    return [key for freq in ("daily", "weekly")
            for key in observed[observed > 0].filter(like=freq).nlargest(6).index]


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
