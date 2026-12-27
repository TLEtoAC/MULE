"""Stage 2 research features. All transfer matches are observational proxies."""
from collections import deque

import numpy as np
import pandas as pd

HOUR = 3600 * 10**9


def matching(incoming, outgoing):
    """Greedy one-to-one matching within 48 hours, most recent breaks ties."""
    pending = []
    pos = 0
    delays, ratios = [], []
    for out in outgoing:
        while pos < len(incoming) and incoming[pos].time < out.time:
            pending.append(incoming[pos])
            pos += 1
        pending = [p for p in pending if out.time.value - p.time.value <= 48*HOUR]
        if not pending:
            continue
        def score(p):
            ratio = min(p.amount, out.amount) / max(p.amount, out.amount, .01)
            delay = (out.time.value - p.time.value) / HOUR
            return ratio - .1 * delay / 48, -delay
        best = max(pending, key=score)
        pending.remove(best)
        delays.append((out.time.value - best.time.value) / HOUR)
        ratios.append(min(best.amount, out.amount) / max(best.amount, out.amount, .01))
    return dict(paired_fraction=len(delays)/max(len(incoming), 1),
                median_delay=np.median(delays) if delays else 0,
                amount_similarity=np.mean(ratios) if ratios else 0)


BLOCKS = {"A1": matching}


def experiment_flows(name, graphs, flow, source, labels):
    if name == "A8":
        return combined(graphs, flow, source, labels)
    if name == "A7":
        from detection.behaviour import split
        return peer_features(graphs, flow, source, split(labels[source])[0])
    if name == "baseline":
        return flow
    result = {}
    for k, graph in graphs.items():
        rows = {a: (motifs(graph, a) if name == "A6" else
                    BLOCKS[name](graph.received[a], graph.sent[a])) for a in flow[k].index}
        values = pd.DataFrame.from_dict(rows, orient="index")
        if name == "A1":
            result[k] = flow[k].assign(**values.to_dict("series"))
        else:
            result[k] = flow[k].join(values)
    return result


def allocate(incoming, outgoing, hours=48):
    """Allocate each amount at most once, allowing partial payments on both sides."""
    pending = deque()
    pos = 0
    for out in outgoing:
        while pos < len(incoming) and incoming[pos].time < out.time:
            receipt = incoming[pos]
            pending.append([receipt, receipt.amount])
            pos += 1
        left = out.amount
        while pending and left > 1e-8:
            receipt, available = pending[0]
            delay = (out.time.value - receipt.time.value) / HOUR
            if delay > hours or available <= 1e-8:
                pending.popleft()
                continue
            amount = min(left, available)
            yield receipt, out, delay, amount
            pending[0][1] -= amount
            left -= amount


def split_merge(incoming, outgoing):
    recipients, sources = {}, {}
    for receipt, out, _, _ in allocate(incoming, outgoing):
        recipients.setdefault(receipt.event, set()).add(out.dst)
        sources.setdefault(out.event, set()).add(receipt.src)
    return dict(split_rate=sum(len(v)>1 for v in recipients.values()) / max(1, len(incoming)),
                merge_rate=sum(len(v)>1 for v in sources.values()) / max(1, len(outgoing)))


BLOCKS["A2"] = split_merge


def windows(incoming, outgoing):
    horizons = (1/12, .5, 1, 6, 24, 48, 168)
    total = sum(e.amount for e in incoming)
    amounts = np.zeros(len(horizons))
    for _, _, delay, amount in allocate(incoming, outgoing, 168):
        amounts[np.searchsorted(horizons, delay):] += amount
    return {f"passed_{round(h*60)}m": value/total if total else 0
            for h, value in zip(horizons, amounts)}


BLOCKS["A3"] = windows


def retention(incoming, outgoing):
    """Use only receipts with 48 hours of subsequent observed account history."""
    end = max((e.time.value for e in incoming + outgoing), default=0)
    eligible = {e.event: e.amount for e in incoming
                if e.amount > 0 and end - e.time.value >= 48*HOUR}
    remaining = eligible.copy()
    for receipt, _, _, amount in allocate(incoming, outgoing):
        if receipt.event in remaining:
            remaining[receipt.event] -= amount
    ratios = [max(0, v)/eligible[k] for k, v in remaining.items()]
    return dict(retained_mean=np.mean(ratios) if ratios else 0,
                retained_sd=np.std(ratios) if ratios else 0,
                near_complete=sum(r <= .05 for r in ratios)/max(1, len(ratios)),
                retention_coverage=len(ratios)/max(1, len(incoming)))


BLOCKS["A4"] = retention


def concentration(incoming, outgoing):
    result = {}
    for direction, entries, attr in (("in", incoming, "src"), ("out", outgoing, "dst")):
        partners = {}
        for edge in entries:
            pair = partners.setdefault(getattr(edge, attr), [0, 0.])
            pair[0] += 1
            pair[1] += edge.amount
        for i, kind in enumerate(("count", "amount")):
            weights = np.array([pair[i] for pair in partners.values() if pair[i] > 0])
            p = weights/weights.sum() if weights.size else weights
            result[f"{direction}_{kind}_entropy"] = -np.dot(p, np.log(p))
            result[f"{direction}_{kind}_top"] = p.max(initial=0)
        result[f"{direction}_repeat"] = (len(entries)-len(partners))/max(len(entries), 1)
    return result


BLOCKS["A5"] = concentration


def motifs(graph, owner):
    """Local collection, forwarding and returns plus bounded two/three-hop chains."""
    from bisect import bisect_right

    incoming, outgoing = graph.received[owner], graph.sent[owner]
    passes = returns = 0
    for receipt, out, _, _ in allocate(incoming, outgoing):
        if receipt.src == out.dst:
            returns += 1
        else:
            passes += 1
    chains = cycles = 0
    for path in graph.paths(owner):
        if path[0].src != owner or len(path) < 2:
            continue
        if any(a.time >= b.time for a, b in zip(path, path[1:])):
            continue
        chains += 1
        if len(path) == 2:
            edges = graph.sent[path[-1].dst]
            start = bisect_right(edges, path[-1].time, key=lambda e: e.time)
            for edge in edges[start:start+256]:
                if edge.time.value - path[0].time.value > 48*HOUR:
                    break
                if edge.dst == owner:
                    cycles += 1
                    break
    return dict(two_sided_passes=np.log1p(passes), rapid_returns=np.log1p(returns),
                timed_chains=np.log1p(chains), closed_triangles=np.log1p(cycles))


def peer_features(graphs, flow, source, train):
    """Fit activity groups and reference distributions on source owners only."""
    from sklearn.cluster import KMeans
    from sklearn.preprocessing import StandardScaler

    def activity(graph, owner):
        entries = graph.received[owner] + graph.sent[owner]
        return [len(entries), len({e.time.date() for e in entries}),
                sum(e.amount for e in entries), np.median([e.amount for e in entries]),
                len(graph.received[owner])/max(1, len(entries))]

    profiles = {k: pd.DataFrame([activity(g, a) for a in flow[k].index], index=flow[k].index)
                for k, g in graphs.items()}
    x = np.log1p(profiles[source].loc[train])
    scaler = StandardScaler().fit(x)
    model = KMeans(n_clusters=min(4, len(x.drop_duplicates())), random_state=42, n_init=10)
    model.fit(scaler.transform(x))
    ref = flow[source].loc[train]
    groups = ref.groupby(model.labels_)
    means = groups.mean()
    spread = groups.std().fillna(0).clip(lower=ref.std().fillna(0)*.1, axis=1).replace(0, 1)
    result = {}
    for k, table in flow.items():
        ids = model.predict(scaler.transform(np.log1p(profiles[k])))
        z = (table - means.loc[ids].to_numpy()) / spread.loc[ids].to_numpy()
        result[k] = table.join(z.clip(-5, 5).add_prefix("peer_"))
    return result


def nonredundant(table, original, threshold=.9):
    """Keep baseline inputs first, then reject constant or near-duplicate additions."""
    corr = table.corr().abs()
    keep = list(original)
    for key in table:
        if key not in keep and table[key].nunique() > 1 and not (corr.loc[key, keep] >= threshold).any():
            keep.append(key)
    return keep


def combined(graphs, flow, source, labels):
    from detection.behaviour import split

    combined_flow = {k: v.copy() for k, v in flow.items()}
    for name in ("A1", "A2", "A3", "A4", "A5", "A6", "A7"):
        for k, table in experiment_flows(name, graphs, flow, source, labels).items():
            if name == "A1":
                added = table[["paired_fraction", "median_delay", "amount_similarity"]].add_prefix("matched_")
            else:
                added = table.drop(columns=flow[k].columns)
            combined_flow[k] = combined_flow[k].join(added)
    train, _ = split(labels[source])
    keep = nonredundant(combined_flow[source].loc[train], flow[source].columns)
    return {k: table[keep] for k, table in combined_flow.items()}
