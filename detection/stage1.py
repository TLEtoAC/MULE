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


def duration_matrix(states):
    """Mean observed run length before each exit i→j. Zero denotes no observed exit."""
    changes = np.flatnonzero(np.diff(states)) + 1
    lengths = np.diff(np.r_[0, changes])
    exits = (states[changes - 1], states[changes])
    total = np.zeros((9, 9))
    support = np.zeros_like(total)
    np.add.at(total, exits, lengths)
    np.add.at(support, exits, 1)
    return total / np.maximum(support, 1)


def blocks(events, train=None, settings=None):
    """Build cumulative feature blocks and keep duration matrices separately addressable."""
    from detection.behaviour import behaviour

    if settings is None:
        base, limits = behaviour(events, train, adaptive=False)
        settings = dict(limits=limits, priors={})
    else:
        limits = settings["limits"]
        base, _ = behaviour(events, limits=limits)
    groups = [[], [], []]
    for freq, prefix in [("W", "weekly_"), ("D", "daily_")]:
        samples = list(paths(events, freq, limits))
        sequences = {a: expanded_states(x, lim) for a, x, lim in samples}
        if train is not None:
            settings["priors"][freq] = population_prior(sequences[a] for a in train)
        prior = settings["priors"][freq]
        extra = {a: remaining_tpm(x, lim) for a, x, lim in samples}
        expanded = {a: expanded_features(seq, prior) for a, seq in sequences.items()}
        durations = {a: duration_matrix(seq).ravel() for a, seq in sequences.items()}
        for group, values in zip(groups, [extra, expanded, durations]):
            table = pd.DataFrame.from_dict(values, orient="index")
            if values is durations:
                table.columns = [f"duration_{i+1}_{j+1}" for i, j in np.ndindex(9, 9)]
            group.append(table.add_prefix(prefix))
    extra, expanded, duration = [pd.concat(parts, axis=1) for parts in groups]
    differences = pd.DataFrame({
        f"gap_pi_{i}": (expanded[f"weekly_nine_pi_{i}"] -
                        expanded[f"daily_nine_pi_{i}"]).abs() for i in range(1, 10)})
    return [base, event_features(events), extra, expanded, duration.join(differences)], settings


def design(parts, phase, labels=None, selected=None):
    if phase not in range(6):
        raise ValueError("Stage 1 phase must be between 0 and 5")
    pieces = list(parts[:min(phase+1, 5)])
    if phase >= 2:
        if selected is None:
            selected = select_transitions(parts[2], labels)
        pieces[2] = parts[2][selected]
    return pd.concat(pieces, axis=1), selected


def limit_extremes(z):
    # Rare nine-state transitions can have nearly zero source variance.
    return np.clip(z, -5, 5)


def fit(parts, y, phase, method="blend", feature_phase=4):
    """Fit only on source owners. Select regularization using out-of-fold Brier loss."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import StratifiedKFold
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler, FunctionTransformer
    from detection.cluster_calibration import ClusterCalibration
    from detection.learn_cutoff import target

    def classifier(c):
        steps = [StandardScaler()]
        if depth >= 3:
            steps.append(FunctionTransformer(limit_extremes))
        return make_pipeline(*steps, LogisticRegression(C=c, max_iter=1000))

    depth = feature_phase if phase == 5 else phase
    if depth not in range(5):
        raise ValueError("Feature phase must be between 0 and 4")

    cv = StratifiedKFold(min(5, int(y.value_counts().min())), shuffle=True, random_state=42)
    folds = list(cv.split(y.index, y))
    candidates = [.2, .02, .002] if phase == 5 else [.2]
    predictions = {c: np.empty(len(y)) for c in candidates}
    for train, valid in folds:
        labels = y.iloc[train]
        x, _ = design(parts, depth, labels)
        for c in candidates:
            fitted = classifier(c).fit(x.loc[labels.index], labels)
            predictions[c][valid] = fitted.predict_proba(x.loc[y.index[valid]])[:, 1]
    c = min(candidates, key=lambda v: np.mean((predictions[v] - y)**2))
    scores = predictions[c]
    calibration = None
    if phase == 5:
        # Cross-fit the calibration layer before choosing a decision cutoff.
        base = parts[0].loc[y.index]
        adjusted = np.empty_like(scores)
        for train, valid in folds:
            mapping = ClusterCalibration(method).fit(base.iloc[train], scores[train], y.iloc[train])
            adjusted[valid] = mapping.predict(base.iloc[valid], scores[valid])
        calibration = ClusterCalibration(method).fit(base, scores, y)
        scores = adjusted
    x, selected = design(parts, depth, y)
    model = classifier(c).fit(x.loc[y.index], y)
    return dict(phase=phase, depth=depth, selected=selected, classifier=model, mapping=calibration,
                cutoff=target(scores, y), c=c)


def predict(parts, fitted):
    x, _ = design(parts, fitted["depth"], selected=fitted["selected"])
    raw = fitted["classifier"].predict_proba(x)[:, 1]
    mapping = fitted["mapping"]
    return x, raw, raw if mapping is None else mapping.predict(parts[0], raw)


def core_features(events, base, limits, settings, train=None, matrix_output=None):
    """Enrich default classifier inputs while retaining the original encoder schema."""
    from detection import entropy, semimarkov

    data = semimarkov.matrices(events, limits)
    frames = semimarkov.matrix_frames(data)
    # Recover the other five-state cells directly from the same two TPMs.
    remaining = {}
    for key, column in frames["transition"].items():
        calendar, _, i, j = key.split("_")
        cell = f"p{i}{j}"
        if cell not in base:
            remaining[f"{calendar}_{cell}"] = column
    transitions = pd.DataFrame(remaining)
    events_block = event_features(events)
    uncertainty = entropy.features([base, events_block, transitions])[settings["entropy"]]
    durations = semimarkov.features(settings["duration"], frames, data, events, settings, train)
    if matrix_output is not None:
        matrix_output.update(frames, features=durations)
    return base.join(events_block).join(uncertainty).join(durations), transitions
