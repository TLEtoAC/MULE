"""Bounded chronological examples for investigation, not attribution of funds."""

import numpy as np
import pandas as pd


_COLUMNS = ["chain_id", "step", "first_tx_time", "src", "dst", "total_amount"]


def _neighbors(tx, before):
    """For each transfer, find at most one adjoining event in one direction."""
    endpoint, other = ("src", "dst") if before else ("dst", "src")
    left = tx[["time", endpoint]].rename(columns={endpoint: "account"})
    right = tx[["time", other]].rename(columns={other: "account"})
    right["event"] = tx.index
    joined = pd.merge_asof(
        left, right, on="time", by="account", allow_exact_matches=False,
        direction="backward" if before else "forward",
    )
    return joined["event"].fillna(-1).to_numpy(dtype=np.int64)


def trace(events: pd.DataFrame, accounts: pd.Index, *, event_ids=False) -> pd.DataFrame:
    """Show one representative receipt and onward payment per review account.

    Each debit competes using its nearest strictly preceding receipt. Favor
    similar amounts and short delays, then earliest completion. Extend at most
    one step each way. Values are the observed transfer amounts, never inferred
    shares. Equal timestamps are unordered. Exact duplicate chains appear once.
    """
    columns = _COLUMNS + (["event_id"] if event_ids else [])
    empty = pd.DataFrame(columns=columns)
    if events.empty or not len(accounts):
        return empty
    valid = (
        events["src"].notna() & events["dst"].notna()
        & events["src"].ne("") & events["dst"].ne("")
        & events["src"].ne(events["dst"])
        & np.isfinite(events["amount"]) & (events["amount"] > 0)
    )
    tx = events.loc[valid, ["time", "src", "dst", "amount"]].copy()
    tx["event_id"] = np.flatnonzero(valid)
    tx["time"] = pd.to_datetime(tx["time"], unit="s", utc=True, errors="coerce")
    tx = tx.dropna(subset=["time"]).sort_values(
        ["time", "src", "dst", "amount"], ignore_index=True,
    )
    if len(tx) < 2:
        return empty
    prev = _neighbors(tx, before=True)
    end = np.flatnonzero((prev >= 0) & tx["src"].isin(accounts).to_numpy())
    if not len(end):
        return empty
    start = prev[end]
    values = tx["amount"].to_numpy(dtype=float)
    stamps = tx["time"].to_numpy(dtype="datetime64[ns]").astype(float)
    lag = stamps[end] - stamps[start]
    similarity = np.minimum(values[start], values[end]) / np.maximum(values[start], values[end])
    fit = similarity / (1 + lag / max(1., np.median(lag)))
    ranked = end[np.argsort(-fit, kind="stable")]
    selected = ranked[~tx["src"].iloc[ranked].duplicated().to_numpy()]
    nxt = _neighbors(tx, before=False)
    src, dst = tx["src"].to_numpy(), tx["dst"].to_numpy()
    seen, rows = set(), []
    for j in selected:
        i = prev[j]
        chain = tuple(k for k in (prev[i], i, j, nxt[j]) if k >= 0)
        if chain in seen:
            continue
        seen.add(chain)
        for step, k in enumerate(chain, 1):
            rows.append((len(seen), step, tx.at[k, "time"].isoformat(),
                         src[k], dst[k], values[k]) +
                        ((int(tx.at[k, "event_id"]),) if event_ids else ()))
    return pd.DataFrame.from_records(rows, columns=columns)
