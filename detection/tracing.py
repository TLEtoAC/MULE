"""Follow reported fraud payments forward to the accounts where the money was last seen.

Rule used: money received from the fraud is treated as the first money to leave an account. That
matches how mules forward funds and never counts a rupee twice, but it is one convention among
several. Statements carry no balances, so ``remaining`` is the most that could still be there. The
bank must check the live balance before acting.
"""
from collections import defaultdict


def payments(graph, account):
    """Payments sent by the victim, newest first, for the reviewer to pick from."""
    return [dict(event=e.event, time=str(e.time), to=e.dst, amount=e.amount)
            for e in reversed(graph.sent.get(account, ()))]


def trace(graph, victim, chosen, known=()):
    """``chosen`` holds event ids of fraud payments sent by ``victim``. ``known`` are this bank's accounts."""
    chosen, known = set(chosen), set(known)
    sent = {e.event for e in graph.sent.get(victim, ())}
    if not chosen or not chosen <= sent:
        raise ValueError("Choose at least one payment sent by the victim's account")
    held, received, hop = defaultdict(float), defaultdict(float), {}
    first, last_out, moves = {}, {}, []
    lost = returned = 0.0
    for e in graph.edges:
        if e.src == e.dst:
            continue
        if e.event in chosen:
            moved, level = e.amount, 1
            lost += moved
        elif held.get(e.src, 0) > 0.005:
            moved, level = min(held[e.src], e.amount), hop[e.src] + 1
            held[e.src] -= moved
            last_out[e.src] = e.time
        else:
            continue
        moves.append(dict(event=e.event, time=str(e.time), src=e.src, dst=e.dst,
                          amount=e.amount, traced=round(moved, 2), hop=level))
        if e.dst == victim:
            returned += moved
            continue
        held[e.dst] += moved
        received[e.dst] += moved
        hop[e.dst] = min(level, hop.get(e.dst, level))
        first.setdefault(e.dst, e.time)
    accounts = [dict(account_id=a, internal=a in known, hop=hop[a], received=round(received[a], 2),
                     remaining=round(held[a], 2), first_received=str(first[a]),
                     last_sent=str(last_out[a]) if a in last_out else None,
                     action=("none" if held[a] <= 0.005 else "review_hold" if a in known else "refer_bank"))
                for a in received]
    # Largest amounts first, then the most recent arrivals: these are the easiest to lose.
    accounts.sort(key=lambda r: r["first_received"], reverse=True)
    accounts.sort(key=lambda r: -r["remaining"])
    inside = sum(a["remaining"] for a in accounts if a["internal"])
    outside = sum(a["remaining"] for a in accounts if not a["internal"])
    return dict(victim=victim, lost=round(lost, 2), returned=round(returned, 2),
                in_bank=round(inside, 2), other_banks=round(outside, 2), accounts=accounts, moves=moves)
