"""Directed transaction events, time-respecting paths and account features."""
from bisect import bisect_left, bisect_right
from collections import defaultdict, deque
from typing import NamedTuple

import numpy as np
import pandas as pd


class Transfer(NamedTuple):
    time: pd.Timestamp
    src: str
    dst: str
    amount: float
    event: int


def transfers(events):
    outgoing = events.direction.eq("out")
    frame = pd.DataFrame(dict(time=events.timestamp,
                              src=events.account_id.where(outgoing, events.counterparty),
                              dst=events.counterparty.where(outgoing, events.account_id),
                              amount=events.amount, side=events.direction))
    # Pair opposite statement entries one-to-one. Preserve repeated same-side events.
    keys = ["time", "src", "dst", "amount"]
    frame["occurrence"] = frame.groupby(keys + ["side"]).cumcount()
    unique = frame.drop_duplicates(keys + ["occurrence"]).sort_values("time", kind="stable")
    return [Transfer(*row, i) for i, row in enumerate(unique[keys].itertuples(index=False, name=None))]


class TemporalGraph:
    def __init__(self, events):
        self.edges = transfers(events)
        self.sent = defaultdict(list)
        self.received = defaultdict(list)
        for edge in self.edges:
            self.sent[edge.src].append(edge)
            self.received[edge.dst].append(edge)

    def paths(self, account, hours=48, depth=3, budget=256):
        """Trace upstream and downstream independently. Budget bounds work per side."""
        window = pd.Timedelta(hours=hours)
        for forward, index in [(True, self.sent), (False, self.received)]:
            queue = deque([(account, (), {account})])
            remaining = budget
            while queue and remaining:
                node, path, visited = queue.popleft()
                edges = index[node]
                lo, hi = 0, len(edges)
                if path:
                    start, end = path[0].time, path[-1].time
                    lower, upper = (end, start + window) if forward else (end - window, start)
                    lo = bisect_left(edges, lower, key=lambda e: e.time)
                    hi = bisect_right(edges, upper, key=lambda e: e.time)
                for edge in edges[max(lo, hi - remaining):hi][::-1]:
                    remaining -= 1
                    other = edge.dst if forward else edge.src
                    if other in visited:
                        continue
                    chain = path + (edge,) if forward else (edge,) + path
                    yield chain
                    if len(chain) < depth:
                        queue.append((other, chain, visited | {other}))

    def features(self, accounts):
        rows = {}
        for account in accounts:
            incoming, outgoing = self.received[account], self.sent[account]
            senders, receivers = {e.src for e in incoming}, {e.dst for e in outgoing}
            a, b = sum(e.amount for e in incoming), sum(e.amount for e in outgoing)
            delays, similarity = [], []
            # FIFO pairing provides a reproducible proxy, never reusing a payment.
            pending = deque(incoming)
            for edge in outgoing:
                while pending and edge.time - pending[0].time > pd.Timedelta(hours=48):
                    pending.popleft()
                if pending and pending[0].time <= edge.time:
                    first = pending.popleft()
                    delays.append((edge.time - first.time).total_seconds() / 3600)
                    similarity.append(min(first.amount, edge.amount) / max(first.amount, edge.amount, .01))
            rows[account] = dict(
                fan_in=len(senders), fan_out=len(receivers),
                reciprocity=len(senders & receivers) / max(len(senders | receivers), 1),
                balance=min(a, b) / max(a, b, .01),
                paired_fraction=len(delays) / max(len(incoming), 1),
                median_delay=np.median(delays) if delays else 0,
                amount_similarity=np.mean(similarity) if similarity else 0,
                max_depth=max((len(path) for path in self.paths(account)), default=0))
        return pd.DataFrame.from_dict(rows, orient="index").rename_axis("account_id")
