"""Summaries of actual directed payments for the investigation workspace."""
from collections import defaultdict

import pandas as pd

import json


def portfolio(payments, verdict):
    owners = set(verdict.account_id)
    flagged = set(verdict.loc[verdict.bglr_pred, "account_id"])

    def group(owner):
        if owner in flagged:
            return "Flagged"
        return "Unflagged" if owner in owners else "External"

    days = defaultdict(lambda: [0., 0., 0., 0])
    hours = defaultdict(lambda: [0., 0])
    routes = defaultdict(lambda: [0., 0])
    for t in payments:
        # External receipts, payments within the owner population, external payments.
        category = 0 if t.src not in owners else 1 if t.dst in owners else 2
        buckets = [routes[group(t.src), group(t.dst)]]
        if pd.notna(t.time):
            day = days[t.time.date().isoformat()]
            day[category] += t.amount if pd.notna(t.amount) else 0.
            day[3] += 1
            buckets.append(hours[t.time.hour, t.time.weekday()])
        for bucket in buckets:
            bucket[0] += t.amount if pd.notna(t.amount) else 0.
            bucket[1] += 1
    return dict(days=[[d, *row] for d, row in sorted(days.items())],
                hours=[[*k, *v] for k, v in hours.items()],
                routes=[[*k, *v] for k, v in routes.items()])


def workspace_data(directory, filename):
    results = directory / "results"
    report = json.loads((results / "metrics.json").read_text(encoding="utf-8"))
    verdict = pd.read_csv(results / "account_verdicts.csv", dtype={"account_id": str},
                          keep_default_na=False)
    events = pd.read_parquet(results / "payments.parquet")
    times = events.time.dropna()
    return dict(filename=filename, report=report, payments=len(events),
                start=str(times.min()) if len(times) else "Unknown",
                end=str(times.max()) if len(times) else "Unknown",
                volume=float(events.amount.sum()),
                flows=portfolio(events.itertuples(index=False), verdict),
                accounts=json.loads(verdict.to_json(orient="records")))


def account_evidence(directory, account):
    rows = pd.read_parquet(directory / "results/payments.parquet",
                           filters=[[("src", "=", account)], [("dst", "=", account)]])
    if rows.empty:
        return None
    paths = pd.read_csv(directory / "bfs_transaction_paths.csv", dtype={"src": str, "dst": str},
                        keep_default_na=False)
    related = paths.loc[paths.src.eq(account) | paths.dst.eq(account), "chain_id"].unique()
    examples = []
    for chain, group in paths[paths.chain_id.isin(related[:12])].groupby("chain_id"):
        examples.append(dict(id=int(chain), steps=group.sort_values("step")[
            ["first_tx_time", "src", "dst", "total_amount"]].values.tolist()))
    return dict(payments=[[str(t.time) if pd.notna(t.time) else None, t.src, t.dst,
                           t.amount if pd.notna(t.amount) else None] for t in rows.itertuples()],
                paths=examples, pathCount=len(related))
