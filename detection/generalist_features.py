"""Account histories, candidate forwarding episodes and temporal payment neighbourhoods."""
import numpy as np
import pandas as pd

from detection.scenarios import generate
from detection.search_features import _history


def episodes(frame):
    """Compare receipts with consecutive outgoing sums over the next 72 hours."""
    incoming = frame.direction.eq("in").to_numpy()
    amounts = frame.amount.to_numpy()
    times = frame.timestamp.to_numpy(dtype="datetime64[s]").astype(float) / 3600
    debit_t, debit_a = times[~incoming], amounts[~incoming]
    typical = max(.01, np.median(amounts))
    rows = []
    for i in np.flatnonzero(incoming):
        start = debit_t.searchsorted(times[i], side="right")
        end = min(start + 8, debit_t.searchsorted(times[i]+72, side="right"))
        if end == start:
            continue
        ratios = debit_a[start:end].cumsum() / max(.01, amounts[i])
        sim = np.minimum(ratios, 1/np.maximum(.001, ratios))
        best = sim.argmax()
        rows.append((sim[best], np.log1p(amounts[i]/typical), ratios[best],
                     best+1, debit_t[start+best]-times[i]))
    bag = np.zeros((8, 5))
    top = sorted(rows, key=lambda r: -r[1])[:8]
    if top:
        bag[:len(top)] = top
    features = {f"bag_{i}_{j}": bag[i, j] for i, j in np.ndindex(bag.shape)}
    for window in (12, 36, 72):
        hits = [r for r in rows if r[4] <= window and r[0] >= .8]
        features.update({
            f"relay_count_{window}": len(hits),
            f"relay_large_{window}": sum(r[1] > 1.5 for r in hits),
            f"relay_split_{window}": sum(r[3] > 1 for r in hits),
            f"relay_peak_{window}": max((r[1] for r in hits), default=0),
            f"relay_share_{window}": len(hits)/max(1, incoming.sum()),
        })
    return features


def features(events):
    events = events.sort_values("timestamp", kind="stable")
    rows = {}
    for owner, frame in events.groupby("account_id"):
        hist, pairs, triples = _history(frame)
        for name, values in (("pair", pairs), ("triple", triples)):
            hist.update({f"{name}_{i}": v/max(1, values.sum()) for i, v in enumerate(values)})
        hist["activity"] = len(frame)
        rows[owner] = {**{"history_"+k: v for k, v in hist.items()}, **episodes(frame)}
    x = pd.DataFrame.from_dict(rows, orient="index")
    # Account -> counterparty -> account message passing in fixed time windows.
    edges = events[["account_id", "counterparty", "timestamp"]].copy()
    edges["signal"] = edges.account_id.map(x.relay_large_72)
    for days in (1, 7):
        edges["bin"] = edges.timestamp.dt.floor(f"{days}D")
        links = edges.drop_duplicates(["account_id", "counterparty", "bin"]).copy()
        groups = links.groupby(["counterparty", "bin"]).signal
        links["degree"] = groups.transform("size") - 1
        links["neighbour"] = (groups.transform("sum")-links.signal)/links.degree.clip(lower=1)
        stats = links.groupby("account_id")[["degree", "neighbour"]].agg(["mean", "max"])
        stats.columns = [f"graph_{days}_{k}_{a}" for k, a in stats.columns]
        x = x.join(stats)
    peers = pd.qcut(x.history_activity, 4, duplicates="drop")
    cols = x.filter(regex="^(history|relay)_")
    return x.join(cols.groupby(peers, observed=True).rank(pct=True).fillna(.5).add_prefix("peer_"))


def population(seed, i):
    events = generate(250, [.02, .10, .20][i % 3], seed, [60, 120][i % 2])
    x = features(events.drop(columns="label"))
    return x.assign(population=seed, label=events.groupby("account_id").label.first())


def batch(start, size):
    return pd.concat([population(start+i, i) for i in range(size)])
