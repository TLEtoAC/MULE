"""Time-respecting flow attribution and within-account predictive controls.

Attribution is fractional, not proof of provenance. Missing funds, unobserved
opening balances and residual retained balances may all remain unmatched.
"""

import numpy as np
import pandas as pd


_COLUMNS = (
    "flow_forwarding", "flow_speed", "flow_continuity", "flow_specificity",
    "flow_conservation", "flow_quality", "dependency_lift",
    "dependency_consistency", "dependency_quality",
)


def _ratio(a, b):
    return np.divide(a, b, out=np.zeros_like(a, dtype=float), where=b > 0)


def _transport(owner, time, credit, debit, clock):
    """Sparse capacity-constrained transport with an outside funding option.

    Each debit considers its nearest preceding credit batches. Each credit is
    also linked to its first subsequent debit, retaining broad fan-in. Repeated
    proportional allocation caps both margins. Ties cannot fund each other.
    """
    n = len(time)
    incoming = np.flatnonzero(credit)
    outgoing = np.flatnonzero(debit)
    result = np.zeros((4, n))
    if not len(incoming) or not len(outgoing):
        return result
    last = incoming.searchsorted(outgoing) - 1
    starts, ends = [], []
    width = 8
    for k in range(width):
        idx = last - k
        a = incoming[idx.clip(min=0)]
        use = (idx >= 0) & (owner[a] == owner[outgoing])
        if not use.any():
            break
        starts.append(a[use])
        ends.append(outgoing[use])
    if not starts:
        return result
    nxt = outgoing.searchsorted(incoming, side="right").clip(max=len(outgoing) - 1)
    b = outgoing[nxt]
    extra = (owner[b] == owner[incoming]) & (last[nxt] - np.arange(len(incoming)) >= width)
    u = np.concatenate(starts + [incoming[extra]])
    v = np.concatenate(ends + [b[extra]])
    speed = 1 / (1 + (time[v] - time[u]) / clock[owner[u]])
    similarity = np.minimum(credit[u], debit[v]) / np.maximum(credit[u], debit[v])
    # The additive affinity permits splits and consolidation. The null weight
    # explicitly leaves room for external funding even with a single candidate.
    affinity = speed * (1 + similarity)
    remaining, demand = credit.copy(), debit.copy()
    mass = np.zeros(len(u))
    for _ in range(5):
        active = affinity * (remaining[u] > 0)
        norm = np.bincount(v, active, minlength=n)
        requested = demand[v] * active / (norm[v] + 0.1)
        total = np.bincount(u, requested, minlength=n)
        accepted = requested * np.minimum(1, _ratio(remaining, total)[u])
        mass += accepted
        remaining = np.maximum(0, remaining - np.bincount(u, accepted, minlength=n))
        # Outside funding is final. Only rejected requests get redistributed.
        demand = np.bincount(v, requested - accepted, minlength=n)
        if not demand.any():
            break
    result[0] = np.bincount(u, mass, minlength=n)
    result[1] = np.bincount(v, mass, minlength=n)
    result[2] = np.bincount(v, mass * speed, minlength=n)
    # Concentration is conditional on the assigned mass. Ambiguous sources
    # should reduce confidence, even when aggregate throughput is high.
    result[3] = np.bincount(v, mass * _ratio(mass, result[1, v]), minlength=n)
    return result


def _controls(owner, time, credit, debit, clock):
    """Estimate extra forward spending after receipts vs matched past anchors.

    Controls use the same owner, comparable preceding cash flows and a fully
    observed follow-up ending before the receipt. This is predictive, not a
    causal effect. An unsupported comparison supplies no dependency evidence.
    """
    n = len(owner)
    start = np.r_[0, 1 + np.flatnonzero(np.diff(owner))]
    end = np.r_[start[1:], n]
    group = np.cumsum(np.r_[True, np.diff(owner) != 0]) - 1
    received = np.flatnonzero(credit)
    scores = np.zeros((3, n))
    if not len(received):
        return scores
    # Per-owner sorted integer/time pairs let searchsorted locate exact bounds
    # across many accounts without any per-account Python loops.
    dtype = [("id", "i8"), ("t", "f8")]
    keys = np.empty(n, dtype=dtype)
    keys["id"], keys["t"] = owner, time
    # Normalize per account before cumulative sums to reduce cancellation
    # across unrelated owners with very different financial scales.
    scale = _ratio(np.add.reduceat(credit + debit, start), end - start)
    credit = _ratio(credit, scale[group])
    debit = _ratio(debit, scale[group])
    inc = np.r_[0., credit.cumsum()]
    out = np.r_[0., debit.cumsum()]
    for factor in (1, 4):
        age = group[received]
        h = factor * clock[owner[received]]
        keep = ((time[received] + h <= time[end[age] - 1]) &
                (time[received] - 3 * h >= time[start[age]]))
        i = received[keep]
        if not len(i):
            continue
        h, age = h[keep], age[keep]
        anchor = np.empty(len(i), dtype=dtype)
        anchor["id"] = owner[i]

        def locate(t, side="left"):
            anchor["t"] = t
            return keys.searchsorted(anchor, side=side)

        old = locate(time[i] - h)
        before_in = inc[i] - inc[old]
        before_out = out[i] - out[old]
        after = out[locate(time[i] + h, "right")] - out[i + 1]
        weights = np.zeros(len(i))
        baseline = np.zeros(len(i))
        for lag in (2, 3, 4, 8, 16):
            t = time[i] - lag * h
            left = locate(t - h)
            mid = locate(t)
            valid = ((t - h >= time[start[age]]) &
                     ((time[mid] != t) | (credit[mid] == 0)))
            if not valid.any():
                continue
            distance = (abs(inc[mid] - inc[left] - before_in) +
                        abs(out[mid] - out[left] - before_out))
            weight = valid / (1 + distance)
            # Exclude contemporaneous transfers and the treated instant.
            right = np.minimum(i, locate(t + h, "right"))
            outcome = out[right] - out[locate(t, "right")]
            baseline += weight * outcome
            weights += weight
        delta = ((after - _ratio(baseline, weights)) /
                 np.maximum(credit[i], 1.))
        reliability = weights / (1 + weights)
        scores[0, i] += reliability * np.clip(delta, -1, 1)
        scores[1, i] += reliability * (delta > 1e-8)
        scores[2, i] += reliability
    return scores


def analyze(events: pd.DataFrame, accounts: pd.Index) -> pd.DataFrame:
    """Return unit-scaled evidence and quality, preserving requested account order."""
    blank = pd.DataFrame(0., index=accounts, columns=_COLUMNS)
    src, dst = events["src"].to_numpy(), events["dst"].to_numpy()
    value = events["amount"].to_numpy(dtype=float, na_value=np.nan)
    time = events["time"].to_numpy(dtype=float, na_value=np.nan)
    keep = (src != dst) & np.isfinite(time) & np.isfinite(value) & (value > 0)
    if not keep.any() or not len(accounts):
        return blank
    names = np.concatenate([src[keep], dst[keep]])
    code, labels = pd.factorize(names)
    m, count = keep.sum(), len(labels)
    valid = np.flatnonzero(names != "")
    stamps = time[keep]
    idx = valid[np.lexsort((stamps[valid % m], code[valid]))]
    ids, ts = code[idx], stamps[idx % m]
    # Aggregate tied events into an unordered batch per account.
    first = np.r_[True, (np.diff(ids) != 0) | (np.diff(ts) != 0)]
    owner, ts = ids[first], ts[first]
    batch = np.cumsum(first) - 1
    pos = np.full(2 * m, -1)
    pos[idx] = batch
    amount = value[keep]
    amount = amount / amount.max()
    credit = np.bincount(pos[m:][dst[keep] != ""], amount[dst[keep] != ""], minlength=len(ts))
    debit = np.bincount(pos[:m][src[keep] != ""], amount[src[keep] != ""], minlength=len(ts))
    gaps = np.diff(ts)
    same = np.diff(owner) == 0
    if not same.any():
        return blank
    median = np.median(gaps[same])
    clock = np.full(count, median, dtype=float)
    local = pd.Series(gaps[same]).groupby(owner[1:][same]).median()
    clock[local.index] = local.to_numpy()

    totals = np.zeros((7, len(ts)))
    # Bound sparse workspace, keeping each account in a single block.
    left = 0
    while left < len(ts):
        right = owner.searchsorted(owner[min(left + 32767, len(ts) - 1)], side="right")
        block = slice(left, right)
        args = owner[block], ts[block], credit[block], debit[block], clock
        totals[:4, block] = _transport(*args)
        totals[4:, block] = _controls(*args)
        left = right
    forwarded, funded, quick, certain, lift, wins, weight = totals

    def aggregate(x):
        return np.bincount(owner, x, minlength=count)

    # Fractionally compose adjacent hops via their common transaction. Each
    # leg must have strict temporal support, including external intermediaries.
    linked = (pos[:m] >= 0) & (pos[m:] >= 0)
    a, b = pos[:m][linked], pos[m:][linked]
    path = amount[linked] * _ratio(funded, debit)[a] * _ratio(forwarded, credit)[b]
    upstream = np.bincount(owner[b], path, minlength=count)
    downstream = np.bincount(owner[a], path, minlength=count)
    mass = aggregate(forwarded)
    incoming, outgoing = aggregate(credit), aggregate(debit)
    support = np.minimum(aggregate(credit > 0), aggregate(debit > 0))
    specificity = _ratio(aggregate(certain), mass)
    evidence = aggregate(weight)
    all_counts = pd.Series(np.concatenate([src[src != dst], dst[src != dst]])).value_counts()
    coverage = _ratio(np.bincount(code, minlength=count), all_counts.reindex(labels).to_numpy())
    quality = coverage * support / (support + 2) * (.5 + .5 * specificity) * (mass > 0)
    features = np.column_stack([
        _ratio(mass, incoming), _ratio(aggregate(quick), mass),
        _ratio(np.maximum(upstream, downstream), mass), specificity,
        _ratio(2 * mass, incoming + outgoing), quality,
        _ratio(aggregate(lift), evidence), _ratio(aggregate(wins), evidence),
        coverage * evidence / (evidence + 3),
    ])
    return pd.DataFrame(features.clip(0, 1), index=labels, columns=_COLUMNS).reindex(
        accounts, fill_value=0.
    )
