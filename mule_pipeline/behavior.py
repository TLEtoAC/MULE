"""Account roles, changes of regime and competing explanations.

All support scores are descriptive, not calibrated probabilities. Only supplied
events are used. For point-in-time scoring the caller must truncate history.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.special import betaln


def _ratio(x, y):
    return np.divide(x, y, out=np.zeros_like(y, dtype=float), where=y > 0)


def _best(candidates, default):
    labels = np.asarray(list(candidates), dtype=object)
    values = np.stack(list(candidates.values()))
    score = values.max(axis=0)
    return np.where(score > 0, labels[values.argmax(axis=0)], default), score


def _cadence(pair, incoming, time, owner, n):
    """Count activity supported by repeated, regular same-direction contacts."""
    valid = np.flatnonzero((pair >= 0) & np.isfinite(time))
    if not valid.size:
        return np.zeros(n)
    group = pair[valid] * 2 + incoming[valid]
    order = np.lexsort((time[valid], group))
    ordered = valid[order]
    gap = np.diff(time[ordered])
    keep = (np.diff(group[order]) == 0) & (gap > 0)
    if not keep.any():
        return np.zeros(n)
    # At least two positive intervals are necessary to assess regularity.
    _, first, inv, count = np.unique(group[order][1:][keep], return_index=True,
                                     return_inverse=True, return_counts=True)
    gap = gap[keep]
    mean = np.bincount(inv, gap) / count
    sd = np.sqrt(np.bincount(inv, (gap - mean[inv]) ** 2) / count)
    support = (count - 1) / (1 + _ratio(sd, mean))
    return np.bincount(owner[ordered[1:][keep][first]], support, minlength=n)


def _changes(owner, time, amount, incoming, pair, total):
    """Compare adjacent periods on both the activity clock and wall clock.

    Prefix sums give constant-cost comparisons per account and window. Equal
    timestamps never straddle a boundary. Incomplete windows do not imply a
    change, and sparse comparisons shrink toward zero.
    """
    n = len(total)
    out = {name: np.zeros(n) for name in (
        "temporal_role_shift", "temporal_value_shift", "temporal_new_contacts",
        "temporal_activation", "temporal_change_support", "temporal_quality")}
    valid = np.flatnonzero(np.isfinite(time))
    if not valid.size:
        return out
    ix = valid[np.lexsort((time[valid], owner[valid]))]
    a, t, p, value = owner[ix], time[ix], pair[ix], amount[ix]
    counts = np.bincount(a, minlength=n)
    end = np.cumsum(counts)
    start = end - counts
    active = np.flatnonzero(counts >= 2)
    active = active[t[start[active]] < t[end[active] - 1]]
    if not active.size:
        return out
    lo, hi = start[active], end[active]
    # The first observation of a contact is counted once, even at tied times.
    first = np.zeros(len(ix))
    known = np.flatnonzero(p >= 0)
    first[known[np.unique(p[known], return_index=True)[1]]] = 1
    observed = np.isfinite(value) & (value > 0)
    log_value = np.zeros(len(ix))
    log_value[observed] = np.log(value[observed])

    def prefix(x):
        return np.r_[0., np.cumsum(x, dtype=float)]

    credits, values, coverage, contacts, novelty = map(
        prefix, (incoming[ix], log_value, observed, p >= 0, first))
    boundaries = np.r_[True, (a[1:] != a[:-1]) | (t[1:] != t[:-1])]
    distinct = np.bincount(a, boundaries, minlength=n)
    out["temporal_quality"][active] = (
        _ratio(counts, total) * _ratio(distinct - 1, distinct + 2)
    )[active]
    log_evidence = np.full(len(active), -np.inf)
    comparisons = np.zeros(len(active))

    def marginal(success, trials):
        # Integrated likelihood of an ordered credit/debit sequence under
        # a Bernoulli model with Jeffreys' Beta(1/2, 1/2) prior.
        return betaln(success + .5, trials - success + .5) - np.log(np.pi)

    def compare(left, mid, right, elapsed=False):
        before, after = mid - left, right - mid
        valid_split = (before > 0) & (after > 0)

        def change(series, scale):
            x, y = scale[mid] - scale[left], scale[right] - scale[mid]
            delta = (_ratio(series[right] - series[mid], y)
                     - _ratio(series[mid] - series[left], x))
            support = np.minimum(x, y)
            return delta, support / (support + 2)

        def update(key, score):
            out[key][active] = np.maximum(out[key][active], score)

        support = np.minimum(before, after)
        discount = support / (support + 2)
        old, new = credits[mid] - credits[left], credits[right] - credits[mid]
        shift = _ratio(new, after) - _ratio(old, before)
        update("temporal_role_shift", np.abs(shift) * discount)
        # Compare a change of directional mix against one stationary mix.
        # Average the evidence over candidate windows instead of selecting
        # the largest likelihood ratio after scanning many windows.
        log_bf = (marginal(old, before) + marginal(new, after)
                  - marginal(old + new, before + after))
        np.logaddexp(log_evidence, log_bf, out=log_evidence, where=valid_split)
        comparisons[valid_split] += 1
        delta, weight = change(values, coverage)
        update("temporal_value_shift", np.tanh(np.abs(delta) / 2) * weight)
        delta, weight = change(novelty, contacts)
        update("temporal_new_contacts", delta * weight)
        if elapsed:
            # Remove one standard deviation of equal-rate counting noise so
            # a periodic payment crossing a window edge is not a burst.
            excess = after - before - np.sqrt(after + before)
            update("temporal_activation", np.where(
                valid_split, _ratio(excess, after + before) * discount, 0))

    # Compare whole history, halves and quarters in elapsed time. Use separate
    # unit intervals so a shared searchsorted cannot cross account boundaries.
    normalized = 2. * a + _ratio(t - t[start[a]], t[end[a] - 1] - t[start[a]])
    for segments in (1, 2, 4):
        left = lo
        for part in range(segments):
            mid = np.searchsorted(normalized, 2. * active + (part + .5) / segments)
            right = (hi if part + 1 == segments else
                     np.searchsorted(normalized, 2. * active + (part + 1) / segments))
            compare(left, mid, right, elapsed=True)
            left = right

    # Trailing pairs on the event clock preserve changes late in a long history.
    run_start = np.maximum.accumulate(np.where(boundaries, np.arange(len(t)), 0))
    size = 1
    while size < counts.max():
        compare(run_start[np.maximum(lo, hi - 2 * size)],
                run_start[np.maximum(lo, hi - size)], hi)
        size *= 2
    log_mean_bf = log_evidence - np.log(np.maximum(comparisons, 1))
    out["temporal_change_support"][active] = -np.expm1(-np.maximum(log_mean_bf, 0))
    # Tiny subtraction errors in prefix sums must not create a risk ranking.
    out["temporal_value_shift"] = out["temporal_value_shift"].round(8)
    return out


def analyze(events: pd.DataFrame, accounts: pd.Index) -> pd.DataFrame:
    """Score account activity. Self-transfers are not evidence of intermediation."""
    n = len(accounts)
    src, dst = events.src.to_numpy(), events.dst.to_numpy()
    sent, received = accounts.get_indexer(src), accounts.get_indexer(dst)
    distinct = src != dst
    s = np.flatnonzero((sent >= 0) & (src != "") & distinct)
    r = np.flatnonzero((received >= 0) & (dst != "") & distinct)
    rows = np.r_[s, r]
    owner = np.r_[sent[s], received[r]]
    incoming = np.arange(len(owner)) >= len(s)
    time = events.time.to_numpy(dtype=float)[rows]
    amount = events.amount.to_numpy(dtype=float)[rows]
    amount = np.where(np.isfinite(amount) & (amount > 0), amount, np.nan)
    other = np.r_[dst[s], src[r]]
    known = other != ""

    def count(weights=None):
        return np.bincount(owner, weights, minlength=n).astype(float)

    total, credits, contacts = count(), count(incoming), count(known)
    debits = total - credits
    amount_coverage, contact_coverage = (_ratio(count(np.isfinite(amount)), total),
                                         _ratio(contacts, total))
    # Compress account/contact pairs. Unknown endpoints never share a key.
    cp, keys = pd.factorize(other[known])
    pairs, inverse, freq = np.unique(owner[known] * max(1, len(keys)) + cp,
                                     return_inverse=True, return_counts=True)
    which = pairs // max(1, len(keys))
    pair = np.full(len(owner), -1, dtype=np.int64)
    pair[known] = inverse
    inc = np.bincount(inverse, incoming[known], minlength=len(pairs)).astype(float)
    dec = freq - inc

    def across(weights):
        return np.bincount(which, weights, minlength=n).astype(float)

    def diversity(side):
        # Probability two draws have different counterparties.
        return np.maximum(0, _ratio(across(side) ** 2 - across(side ** 2),
                                    across(side) ** 2))

    sources, destinations = diversity(inc), diversity(dec)
    reciprocal = _ratio(across(2 * np.minimum(inc, dec)), contacts)
    repeat = _ratio(across(freq - 1), contacts)
    open_path = (1 - reciprocal) * np.minimum(
        _ratio(across(inc), credits), _ratio(across(dec), debits))
    in_value = count(np.where(incoming, np.nan_to_num(amount), 0))
    out_value = count(np.where(incoming, 0, np.nan_to_num(amount)))
    turnover = _ratio(2 * np.minimum(in_value, out_value), in_value + out_value)
    balanced = (amount_coverage * turnover
                + (1 - amount_coverage) * _ratio(2 * np.minimum(credits, debits), total))
    conduit = balanced * open_path
    collection = sources * (1 - destinations)
    distribution = destinations * (1 - sources)
    bridge = np.sqrt(sources * destinations) * open_path
    roles = {
        "conduit": conduit * (1 - np.maximum(sources, destinations)),
        "aggregator": collection * conduit,
        "bridge": bridge * balanced,
        "collector": sources * (1 - balanced) * _ratio(credits, total),
        "distributor": distribution * (balanced + (1 - balanced) * _ratio(debits, total)),
        "accumulator": (1 - sources) * (1 - balanced) * _ratio(credits, total),
        "consumer": (1 - destinations) * (1 - balanced) * _ratio(debits, total),
        "reciprocal": reciprocal,
    }
    role, _ = _best(roles, "unknown")
    changes = _changes(owner, time, amount, incoming, pair, total)
    cadence = _ratio(_cadence(pair, incoming, time, owner, n), total)
    stability = 1 - np.maximum.reduce([v for k, v in changes.items()
                                       if k != "temporal_quality"])
    # Alternative hypotheses need positive evidence. Neither absent contacts
    # nor an empty history grant any benign support.
    explanations = {
        "recurring payments": cadence * repeat,
        "mutual exchange": reciprocal * repeat * contact_coverage,
        "routine spending": distribution * repeat * (1 - balanced) * contact_coverage,
        "recurring settlement": collection * cadence * balanced,
    }
    benign_name, support = _best(explanations, "unresolved")
    return pd.DataFrame({
        "role_conduit": conduit,
        "role_collection": collection * contact_coverage,
        "role_distribution": distribution * contact_coverage,
        "role_bridge": bridge,
        "role_turnover": turnover * amount_coverage,
        "role_reciprocity_benign": reciprocal,
        "role_repeat_benign": repeat,
        "role_cadence_benign": cadence,
        "role_quality": total / (total + 2) * (contact_coverage + amount_coverage) / 2,
        **changes,
        "role_name": role,
        "benign_name": benign_name,
        "benign_score": support * stability,
    }, index=accounts)
