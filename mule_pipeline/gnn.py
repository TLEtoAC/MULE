"""Optional CPU GraphSAGE forecaster. All fits and scores are chronological.

The first block supplies graph context for the second block's link prediction
task. Once fitted, encode the first two blocks and forecast the last block.
No edges within the last block can update an embedding or the fitted model.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from threadpoolctl import threadpool_limits


def _split(events):
    time = events.time.to_numpy(dtype=float)
    valid = (np.isfinite(time) & events.src.notna() & events.dst.notna()
             & events.src.ne("") & events.dst.ne("") & events.src.ne(events.dst))
    rows = events.loc[valid, ["src", "dst", "time"]].sort_values(
        ["time", "src", "dst"], kind="stable")
    # Split on distinct timestamps so simultaneous transfers stay together.
    ticks = rows.time.unique()
    if len(ticks) < 3:
        return None
    left = ticks[len(ticks) // 2]
    right = ticks[max(len(ticks) // 2 + 1, 4 * len(ticks) // 5)]
    return (rows[rows.time < left], rows[(rows.time >= left) & (rows.time < right)],
            rows[rows.time >= right])


def _context(rows):
    """Single-layer GraphSAGE inputs: self, weighted in- and out-neighbour means."""
    nodes = pd.Index(pd.unique(pd.concat([rows.src, rows.dst], ignore_index=True)))
    i, j = nodes.get_indexer(rows.src), nodes.get_indexer(rows.dst)
    n = len(nodes)
    t = rows.time.to_numpy(dtype=float)
    age = (t.max() - t) / max(float(np.ptp(t)), np.finfo(float).tiny)
    adj = csr_matrix((np.ones(len(i)), (i, j)), shape=(n, n))
    inc = adj.T.tocsr()
    sent = np.bincount(i, minlength=n)
    received = np.bincount(j, minlength=n)
    features = [sent, received, np.diff(adj.indptr), np.diff(inc.indptr)]
    counts = np.log1p(np.column_stack(features))
    counts /= np.maximum(1., np.quantile(counts, .95, axis=0))
    self_view = np.column_stack([
        counts.clip(0, 3), sent / (sent + received),
        np.bincount(i, weights=age, minlength=n) / np.maximum(1, sent),
        np.bincount(j, weights=age, minlength=n) / np.maximum(1, received),
    ])
    weighted = csr_matrix((np.exp(-3 * age), (i, j)), shape=(n, n))

    def aggregate(matrix):
        return matrix @ self_view / np.maximum(1e-9, matrix.sum(axis=1).A1[:, None])

    view = np.column_stack([self_view, aggregate(weighted), aggregate(weighted.T)])
    return nodes, adj, view.astype(np.float32)


def _known(rows, nodes):
    src, dst = nodes.get_indexer(rows.src), nodes.get_indexer(rows.dst)
    keep = (src >= 0) & (dst >= 0)
    return src[keep], dst[keep]


def _training_pairs(rows, nodes, rng):
    src, dst = _known(rows, nodes)
    if not len(src):
        return None
    appeared = csr_matrix((np.ones(len(src), dtype=bool), (src, dst)),
                          shape=(len(nodes), len(nodes)))
    # Corrupt one endpoint using empirical source/destination frequencies.
    # Reject actual links in this training block, never consult the holdout.
    ix = rng.choice(len(src), min(len(src), 8192), replace=False)
    a, b = src[ix], dst[ix]
    swap_src = rng.random(len(ix)) < .5
    x, y = a.copy(), b.copy()
    pending = np.ones(len(ix), dtype=bool)
    for _ in range(6):
        at = np.flatnonzero(pending)
        if not len(at):
            break
        other = rng.integers(len(src), size=len(at))
        x[at] = np.where(swap_src[at], src[other], a[at])
        y[at] = np.where(swap_src[at], b[at], dst[other])
        pending[at] = (x[at] == y[at]) | appeared[x[at], y[at]].A1
    good = ~pending
    if not good.any():
        return None
    return np.r_[a[good], x[good]], np.r_[b[good], y[good]]


def _pair_features(adj, i, j):
    return np.log1p(np.column_stack([adj[i, j].A1, adj[j, i].A1])).astype(np.float32)


@threadpool_limits.wrap(limits=1)
def analyze(events: pd.DataFrame, accounts: pd.Index, seed=17) -> pd.DataFrame:
    """Forecast link surprise, not guilt. Abstain on cold starts or no negatives."""
    try:
        import torch
        from torch import nn
    except ImportError as exc:
        raise ImportError("The optional link prediction engine requires torch.") from exc

    result = pd.DataFrame(0., index=accounts, columns=["link_surprise", "link_quality"])
    blocks = _split(events)
    if blocks is None:
        return result
    history, train, holdout = blocks
    nodes, graph, view = _context(history)
    rng = np.random.default_rng(seed)
    pairs = _training_pairs(train, nodes, rng)
    if pairs is None:
        return result

    class LinkModel(nn.Module):
        def __init__(self):
            super().__init__()
            # Preaggregating fixed node inputs avoids densifying the adjacency.
            self.encoder = nn.Sequential(nn.Linear(view.shape[1], 24), nn.ReLU(),
                                         nn.Linear(24, 12), nn.Tanh())
            self.decoder = nn.Sequential(nn.Linear(38, 20), nn.ReLU(), nn.Linear(20, 1))

        def forward(self, a, b, edge):
            source, target = self.encoder(a), self.encoder(b)
            return self.decoder(torch.cat([source, target, source * target, edge], 1)).ravel()

    i, j = pairs
    train_size = len(i) // 2
    tensors = [torch.from_numpy(x) for x in (view[i], view[j], _pair_features(graph, i, j))]
    labels = torch.from_numpy((np.arange(len(i)) < train_size).astype(np.float32))
    with torch.random.fork_rng(devices=[]), torch.device("cpu"):
        torch.default_generator.manual_seed(int(seed))
        model = LinkModel()
        # Eager Adam avoids compiler cache writes in read-only deployments.
        moments = [(p, torch.zeros_like(p), torch.zeros_like(p)) for p in model.parameters()]
        step = 0
        for _ in range(12):
            for batch in np.array_split(rng.permutation(len(i)), (len(i) + 511) // 512):
                model.zero_grad(set_to_none=True)
                logit = model(*(x[batch] for x in tensors))
                loss = nn.functional.binary_cross_entropy_with_logits(logit, labels[batch])
                loss.backward()
                step += 1
                with torch.no_grad():
                    for p, mean, var in moments:
                        mean.lerp_(p.grad, .1)
                        var.mul_(.999).addcmul_(p.grad, p.grad, value=.001)
                        scale = (var / (1 - .999**step)).sqrt().add_(1e-8)
                        p.addcdiv_(mean, scale, value=-.01 / (1 - .9**step))

        model.eval()
        nodes, graph, view = _context(pd.concat([history, train], ignore_index=True))
        src, dst = _known(holdout, nodes)
        if not len(src):
            return result
        totals = np.zeros(len(nodes))
        with torch.inference_mode():
            for start in range(0, len(src), 8192):
                s, d = src[start:start+8192], dst[start:start+8192]
                logit = model(torch.from_numpy(view[s]), torch.from_numpy(view[d]),
                              torch.from_numpy(_pair_features(graph, s, d)))
                surprise = torch.sigmoid(-logit).numpy()
                np.add.at(totals, s, surprise)
                np.add.at(totals, d, surprise)

    count = np.bincount(np.r_[src, dst], minlength=len(nodes))
    seen = pd.concat([holdout.src, holdout.dst]).value_counts().reindex(nodes, fill_value=0)
    quality = count / (seen.to_numpy() + 2.) * train_size / (train_size + 32.)
    scored = pd.DataFrame({"link_surprise": totals / np.maximum(1, count),
                           "link_quality": quality}, index=nodes)
    return scored.reindex(accounts, fill_value=0.)
