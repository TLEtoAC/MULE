"""Bank-side AML alerts: model score, statement typologies and network patterns in one ranked list.

An alert is a lead for a trained reviewer. RBI's KYC Directions separate a *suspicious* transaction
from a *highly suspicious* account, and ask for debit holds only on a high degree of suspicion. The
tiers follow that: only ``high`` alerts, where the model and a named pattern agree, are marked as
candidates for a hold review. Nothing here places a hold.
"""
from bisect import bisect_right

import pandas as pd

from detection.typologies import TYPES, classify

DEFAULTS = dict(link_hours=48, keep_share=0.8, min_amount=10_000, min_chain=3,
                cycle_days=7, max_cycle=5, cycle_budget=2_000, min_flagged_partners=2)
NETWORK_TYPES = {
    "layering": ("Layering chain", "Similar amounts pass through several accounts within hours."),
    "circular_flow": ("Circular flow", "Money returns to the account through other accounts."),
    "flagged_partners": ("Linked to flagged accounts", "Pays or is paid by several flagged accounts."),
}
TIERS = ("high", "medium", "watch")


def _next(graph, edge, hours, s):
    """Later payments out of the receiver that carry on most of this payment."""
    edges = graph.sent.get(edge.dst, ())
    start = bisect_right(edges, edge.time, key=lambda e: e.time)
    end = edge.time + pd.Timedelta(hours=hours)
    for later in edges[start:]:
        if later.time > end:
            break
        if s["keep_share"] * edge.amount <= later.amount <= edge.amount:
            yield later


def _layering(graph, s):
    """Longest forwarding chain through each account. Work backwards, then forwards, in time."""
    edges = [e for e in graph.edges if e.amount >= s["min_amount"] and e.src != e.dst]
    links = {e.event: [n for n in _next(graph, e, s["link_hours"], s) if n.dst != n.src] for e in edges}
    after, before = {}, {e.event: 1 for e in edges}
    for e in reversed(edges):
        after[e.event] = 1 + max((after.get(n.event, 0) for n in links[e.event]), default=0)
    for e in edges:
        for n in links[e.event]:
            before[n.event] = max(before.get(n.event, 1), before[e.event] + 1)
    longest = {}
    for e in edges:
        # Only relays count: the receiver must have sent the money on.
        if links[e.event]:
            length = before[e.event] + after[e.event] - 1
            longest[e.dst] = max(longest.get(e.dst, 0), length)
    return {a: f"Passes money on within a chain of {n} similar transfers, each within {s['link_hours']} h"
            for a, n in longest.items() if n >= s["min_chain"]}


def _circular(graph, accounts, s):
    found = {}
    for account in accounts:
        budget = s["cycle_budget"]
        stack = [(e, 1, e.time) for e in graph.sent.get(account, ()) if e.amount >= s["min_amount"]]
        while stack and budget:
            edge, hops, began = stack.pop()
            budget -= 1
            if edge.dst == account:
                # A direct refund (A to B to A) is ordinary. Require another account in between.
                if hops >= 3:
                    found[account] = f"₹{edge.amount:,.0f} came back after passing through {hops - 1} other accounts"
                    break
                continue
            if hops < s["max_cycle"]:
                stack += [(n, hops + 1, began) for n in _next(graph, edge, 24 * s["cycle_days"], s)
                          if n.time <= began + pd.Timedelta(days=s["cycle_days"])]
    return found


def _partners(graph, accounts, flagged, s):
    found = {}
    for account in accounts:
        others = ({e.src for e in graph.received.get(account, ())}
                  | {e.dst for e in graph.sent.get(account, ())}) - {account}
        count = len(others & flagged)
        if count >= s["min_flagged_partners"]:
            found[account] = f"Transacts with {count} accounts flagged by the model"
    return found


def network_patterns(graph, accounts, flagged, settings=None):
    s = {**DEFAULTS, **(settings or {})}
    return {"layering": _layering(graph, s), "circular_flow": _circular(graph, accounts, s),
            "flagged_partners": _partners(graph, accounts, flagged, s)}


def tier(flagged, patterns):
    if flagged and patterns:
        return "high"
    if flagged or len(patterns) >= 2:
        return "medium"
    return "watch" if patterns else None


def alerts(events, graph, verdict, typologies=None, settings=None):
    """Ranked alerts, one per statement owner. ``verdict`` needs bglr_pred and risk_score by account."""
    accounts = list(verdict.index)
    flagged = set(verdict.index[verdict.bglr_pred.astype(bool)])
    typologies = classify(events) if typologies is None else typologies
    network = network_patterns(graph, accounts, flagged, settings)
    flows = events.pivot_table(index="account_id", columns="direction", values="amount",
                               aggfunc="sum", fill_value=0).reindex(columns=["in", "out"], fill_value=0)
    last = events.groupby("account_id").timestamp.max()
    rows = []
    for account in accounts:
        known = account in typologies.index
        patterns = list(typologies.at[account, "typologies"]) if known else []
        reasons = list(typologies.at[account, "evidence"]) if known else []
        for key, found in network.items():
            if account in found:
                patterns.append(key)
                reasons.append(f"{NETWORK_TYPES[key][0]}: {found[account]}")
        level = tier(account in flagged, patterns)
        if not level:
            continue
        rows.append(dict(account_id=account, tier=level, risk_score=float(verdict.at[account, "risk_score"]),
                         model_flag=account in flagged, patterns=patterns, reasons=reasons,
                         inflow=float(flows["in"].get(account, 0)), outflow=float(flows["out"].get(account, 0)),
                         last_activity=str(last.get(account, "")), hold_review=level == "high"))
    rows.sort(key=lambda r: (TIERS.index(r["tier"]), -r["risk_score"], -len(r["patterns"]), r["account_id"]))
    return rows


def labels():
    return {k: dict(label=a, description=b) for k, (a, b) in {**TYPES, **NETWORK_TYPES}.items()}
