"""Summaries of actual directed payments for the investigation workspace."""
from collections import defaultdict

import pandas as pd

from detection.temporal import transfers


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
        day = days[t.time.date().isoformat()]
        # External receipts, payments within the owner population, external payments.
        category = 0 if t.src not in owners else 1 if t.dst in owners else 2
        day[category] += t.amount
        day[3] += 1
        for bucket in (hours[t.time.hour, t.time.weekday()], routes[group(t.src), group(t.dst)]):
            bucket[0] += t.amount
            bucket[1] += 1
    return dict(days=[[d, *row] for d, row in sorted(days.items())],
                hours=[[*k, *v] for k, v in hours.items()],
                routes=[[*k, *v] for k, v in routes.items()])


def account_evidence(events, directory, account):
    rows = events[events.account_id.eq(account) | events.counterparty.eq(account)]
    if rows.empty:
        return None
    payments = transfers(rows)
    paths = pd.read_csv(directory / "bfs_transaction_paths.csv", dtype={"src": str, "dst": str},
                        keep_default_na=False)
    related = paths.loc[paths.src.eq(account) | paths.dst.eq(account), "chain_id"].unique()
    examples = []
    for chain, group in paths[paths.chain_id.isin(related[:12])].groupby("chain_id"):
        examples.append(dict(id=int(chain), steps=group.sort_values("step")[
            ["first_tx_time", "src", "dst", "total_amount"]].values.tolist()))
    return dict(payments=[[str(t.time), t.src, t.dst, t.amount] for t in payments],
                paths=examples, pathCount=len(related))
