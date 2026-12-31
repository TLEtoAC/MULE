"""Directional graph, profile coincidence tests and time-respecting review leads.

The statistical null draws distinct profile keys uniformly within each
popularity class, conditional on both accounts' profile sizes. It is a model
of overlap, not a probability that an account committed an offence. It can
misrepresent regular business schedules. Keep it separate from the flow view.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import sparse
from scipy.stats import hypergeom


# Limit posting-list expansion, not account activity or alert prevalence.
_MAX_POSTING = 32
_BLOCK_ENTRIES = 150_000


def _edges(events, accounts):
    """Encode external parties too, without inventing a node for missing IDs."""
    n = len(events)
    labels = pd.concat([pd.Series(accounts), events.src, events.dst], ignore_index=True)
    ids, nodes = pd.factorize(labels.fillna(""), sort=False)
    base = len(accounts)
    u, v = ids[base:base+n], ids[base+n:]
    missing = nodes.get_indexer([""])[0]
    ok = (u != missing) & (v != missing) & (u != v)
    exposure = np.bincount(np.r_[u, v], minlength=len(nodes))
    return u, v, ok, len(nodes), exposure, missing


def _matrix(row, col, shape):
    mat = sparse.csr_matrix((np.ones(len(row)), (row, col)), shape=shape)
    mat.data.fill(1.0)
    return mat


def _overlap(row, key, size):
    """Best pairwise adjusted surprisal per account, using sparse row blocks.

    Correction covers every possible pair in every tested stratum, including
    pairs omitted from the sparse product. Repeated interactions with one key
    are counted only once per account. Singleton keys cannot produce matches.
    """
    best = np.zeros(size)
    eligible = np.zeros(size)
    if len(row) == 0:
        return best, eligible
    col, levels = pd.factorize(key, sort=False)
    incidence = _matrix(row, col, (size, len(levels))).tocsc()
    popularity = np.diff(incidence.indptr)
    keep = (popularity >= 2) & (popularity <= _MAX_POSTING)
    # Exact popularity prevents a two-owner endpoint and a hub from being
    # treated as equally likely. Only tested strata incur multiplicity.
    strata = np.unique(popularity[keep])
    for degree in strata:
        x = incidence[:, popularity == degree].tocsr()
        counts = np.diff(x.indptr)
        eligible += counts
        active = np.flatnonzero(counts)
        m = len(active)
        if x.shape[1] < 2 or m < 2:
            continue
        x = x[active]
        xt = x.T.tocsr()
        counts = counts[active]
        # Six views maximum (directional counterparties and two time scales).
        penalty = np.log(6.0 * len(strata) * m * (m - 1) / 2)
        start = 0
        while start < m:
            end = int(np.searchsorted(x.indptr, x.indptr[start] +
                                       _BLOCK_ENTRIES // degree, side="right") - 1)
            end = max(start + 1, end)
            matches = (x[start:end] @ xt).tocoo()
            left, right = matches.row + start, matches.col
            # Single coincidences provide no independent repetition.
            take = (left < right) & (matches.data >= 2)
            left, right = left[take], right[take]
            if len(left):
                params = np.column_stack((matches.data[take], counts[left],
                                          counts[right])).astype(np.int64)
                unique, inverse = np.unique(params, axis=0, return_inverse=True)
                k, a, b = unique.T
                log_p = hypergeom.logsf(k - 1, x.shape[1], a, b)
                evidence = 1 - np.exp(np.minimum(0., log_p + penalty))
                values = evidence[inverse.ravel()]
                np.maximum.at(best, active[left], values)
                np.maximum.at(best, active[right], values)
            start = end
    return best, eligible


def _coordination(u, v, time, size, ok, missing):
    shared = np.zeros(size)
    sync = np.zeros(size)
    support = np.zeros(size)
    for row, partner in ((u, v), (v, u)):
        score, usable = _overlap(row[ok], partner[ok], size)
        shared = np.maximum(shared, score)
        support += usable
        known = np.isfinite(time) & (row != missing) & (row != partner)
        actor, t = row[known], time[known]
        if not len(t):
            continue
        order = np.lexsort((t, actor))
        gaps = np.diff(t[order])
        gaps = gaps[(np.diff(actor[order]) == 0) & (gaps > 0)]
        if not len(gaps):
            continue
        # Learn the clock from observed cadence. A time key is independent
        # of counterparty ID so disconnected parallel groups are discoverable.
        cadence = np.median(gaps)
        for divisor in (4, 32):
            slots = np.floor((t - t.min()) / (cadence / divisor))
            score, usable = _overlap(actor, slots, size)
            sync = np.maximum(sync, score)
            support += usable / 2
    return shared, sync, support


def _device_links(events, ok, u, size):
    result = np.zeros(size)
    if "device" not in events:
        return result
    values = events.device.to_numpy()[ok]
    known = pd.notna(values) & (pd.Series(values).fillna("").to_numpy() != "")
    code, levels = pd.factorize(values[known])
    x = _matrix(u[known], code, (size, len(levels)))
    owners = np.bincount(x.indices, minlength=len(levels))
    # Private shared devices deserve more review than public infrastructure.
    strength = np.where(owners > 1, 1 / np.sqrt(np.maximum(owners - 1, 1)), 0)
    np.maximum.at(result, np.repeat(np.arange(size), np.diff(x.indptr)), strength[x.indices])
    return result


def analyze(events: pd.DataFrame, accounts: pd.Index) -> pd.DataFrame:
    """Return role evidence for requested accounts only. Zero quality = unknown."""
    all_u, all_v, ok, size, exposure, missing = _edges(events, accounts)
    clock = events.time.to_numpy(dtype=float)
    u, v, t = all_u[ok], all_v[ok], clock[ok]
    adj = _matrix(u, v, (size, size))
    out_degree = np.diff(adj.indptr)
    in_degree = np.bincount(adj.indices, minlength=size)
    reciprocal = np.diff(adj.multiply(adj.T).tocsr().indptr)
    sources = in_degree - reciprocal
    sinks = out_degree - reciprocal
    two_sided = (sources > 0) & (sinks > 0)
    degree = in_degree + out_degree
    distinct_fraction = (sources + sinks) / np.maximum(1, degree)
    directed = adj - adj.multiply(adj.T)
    neighbours = directed + directed.T
    # Weight the neighbouring role by its directional bottleneck. A hub
    # conducting a little activity in both directions is weak evidence.
    bottleneck = two_sided / np.maximum(1, np.minimum(sources, sinks))
    relay_neighbours = (neighbours @ bottleneck) / np.maximum(1, degree)
    valid = np.bincount(np.r_[u, v], minlength=size)
    quality = valid / np.maximum(1, exposure) * (valid / (valid + 2.))
    known = np.isfinite(t)
    first_received = np.full(size, np.inf)
    np.minimum.at(first_received, v[known], t[known])
    later = known & (first_received[u] < t)
    ordered = np.bincount(u[later], minlength=size) / np.maximum(
        1, np.bincount(u, minlength=size))
    shared, sync, support = _coordination(all_u, all_v, clock, size, ok, missing)
    device_rows = (all_u != missing) & (all_u != all_v)
    devices = _device_links(events, device_rows, all_u[device_rows], size)
    support += (devices > 0)
    features = {
        "graph_quality": quality,
        "graph_ordered_bridge": ordered * distinct_fraction * two_sided,
        "graph_collector": np.log1p(sources) * two_sided * distinct_fraction,
        "graph_distributor": np.log1p(sinks) * two_sided * distinct_fraction,
        "graph_relay_neighbours": relay_neighbours,
        "coordination_quality": support / (support + 2),
        "coordination_shared_partners": shared,
        "coordination_synchrony": sync,
        "coordination_device": devices,
    }
    return pd.DataFrame({k: x[:len(accounts)] for k, x in features.items()}, index=accounts)


def propagate(events: pd.DataFrame, scores: pd.Series) -> pd.Series:
    """Bounded review leads only. Sweep upstream and downstream independently.

    Each hop must respect strict time order and beat the existing local
    score. No simultaneous propagation, cyclic reinforcement, or accumulation
    from many weak neighbours. Unscored endpoints dilute strength via degree.
    """
    u, v, ok, size, _, _ = _edges(events, scores.index)
    u, v = u[ok], v[ok]
    t = events.time.to_numpy(dtype=float)[ok]
    known = np.isfinite(t)
    u, v, t = u[known], v[known], t[known]
    leads = np.zeros(size)
    if len(t):
        base = np.zeros(size)
        base[:len(scores)] = scores.fillna(0).clip(0, 1).to_numpy()
        links = _matrix(np.r_[u, v], np.r_[v, u], (size, size))
        degree = np.diff(links.indptr).astype(float)
        weight = 0.72 / (degree[u] * degree[v]) ** 0.25
        for src, dst, clock in ((u, v, t), (v, u, -t)):
            order = np.lexsort((clock, dst))
            # For each edge, find the last strictly earlier arrival to its
            # source. Grouped cumulative maxima then deliver prior evidence.
            arrivals = np.rec.fromarrays([dst[order], clock[order]], names="id,t")
            queries = np.rec.fromarrays([src, clock], names="id,t")
            at = np.searchsorted(arrivals, queries, side="left") - 1
            connected = (at >= 0) & (dst[order[at]] == src)
            previous = base[src]
            for _ in range(3):
                passed = previous * weight
                passed[passed <= base[dst]] = 0.
                np.maximum.at(leads, dst, passed)
                if not np.any(passed):
                    break
                maxima = pd.Series(passed[order]).groupby(dst[order], sort=False).cummax()
                previous = np.where(connected, maxima.to_numpy()[at], 0.)
    return pd.Series(leads[:len(scores)], index=scores.index, name="network_lead")
