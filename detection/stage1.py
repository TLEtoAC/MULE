"""Optional Stage 1 feature experiments. Input is the validated chronological ledger."""
import numpy as np
import pandas as pd


def event_features(events):
    """Adjacent transfers on one statement. No matching across counterparties."""
    rows = {}
    for owner, group in events.groupby("account_id"):
        incoming = group.direction.eq("in").to_numpy()
        gaps = group.timestamp.diff().dt.total_seconds().to_numpy()[1:] / 3600
        forward = incoming[:-1] & ~incoming[1:] & (gaps > 0)
        values = group.amount.to_numpy()
        low = np.minimum(values[:-1], values[1:])
        high = np.maximum(values[:-1], values[1:])
        denominator = max(1, incoming.sum())
        rows[owner] = dict(
            incoming_share=incoming.mean(),
            in_to_out=forward.sum() / max(1, incoming[:-1].sum()),
            **{f"forward_{h}h": (forward & (gaps <= h)).sum() / denominator
               for h in (1, 6, 24)},
            similar_forward=(forward & (gaps <= 24) & (low > .8 * high)).sum() / denominator,
            log_entries=np.log1p(len(group)),
        )
    return pd.DataFrame.from_dict(rows, orient="index").rename_axis("account_id")


def paths(events, frequency, limits):
    from detection.behaviour import aggregate

    for owner, frame in aggregate(events, frequency).groupby(level=0):
        group = frame.droplevel(0)
        calendar = pd.period_range(group.index.min(), group.index.max(), freq=frequency)
        x = group.reindex(calendar, fill_value=0).to_numpy()
        yield owner, x, limits[frequency]


def counts(states, size):
    pairs = states[:-1] * size + states[1:]
    return np.bincount(pairs, minlength=size**2).reshape(size, size)


def remaining_tpm(x, limits):
    a, b, n = x.T
    states = np.select([n == 0, a > limits[0], b > limits[1], n > limits[2]],
                       [4, 1, 2, 3], default=0)
    matrix = counts(states, 5)
    p = (matrix + .2) / (matrix.sum(axis=1, keepdims=True) + 1)
    existing = {"52", "23", "35", "24", "45", "11", "55"}
    return {f"p{i+1}{j+1}": p[i, j] for i, j in np.ndindex(p.shape)
            if f"{i+1}{j+1}" not in existing}


def select_transitions(frame, y, maximum=12):
    """Rank additional cells by absolute point-biserial correlation on training owners."""
    train = frame.loc[y.index]
    scores = train.loc[:, train.nunique() > 1].corrwith(y).abs().dropna()
    return scores.sort_values(ascending=False, kind="stable").head(maximum).index.tolist()


def expanded_states(x, limits):
    """Zero-based S1..S9. Preserve S5 for idle, S6..S9 for overlapping signals."""
    mask = (x > limits) @ np.array([1, 2, 4])
    return np.where(x[:, 2] == 0, 4, np.array([0, 1, 2, 5, 3, 6, 7, 8])[mask])


def population_prior(sequences):
    total = sum((counts(seq, 9) for seq in sequences), np.zeros((9, 9)))
    return (total + 1/9) / (total.sum(axis=1, keepdims=True) + 1)


def expanded_features(states, prior, strength=5):
    matrix = counts(states, 9)
    p = (matrix + strength * prior) / (matrix.sum(axis=1, keepdims=True) + strength)
    # Solve the stationary system with the last equation replaced by normalization.
    system = p.T - np.eye(9)
    system[-1] = 1
    pi = np.linalg.solve(system, np.r_[np.zeros(8), 1])
    return {**{f"nine_pi_{i+1}": v for i, v in enumerate(pi)},
            **{f"nine_p{i+1}{j+1}": p[i, j] for i, j in np.ndindex(p.shape)}}
