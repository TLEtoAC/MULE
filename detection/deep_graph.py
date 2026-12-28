"""Inductive graph experiments on disjoint statement populations, one score per owner."""
import numpy as np
import pandas as pd
import torch
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.preprocessing import StandardScaler
from torch import nn
from torch.nn import functional as F


def _motifs(owner, partner, amount, incoming, hours, size):
    """Count time-respecting incoming→outgoing, split and return motifs."""
    def total(mask):
        return np.bincount(owner, weights=mask, minlength=size)

    volume = total(amount)
    n = total(np.ones(len(owner)))
    relative = amount / np.maximum(.01, (volume / n)[owner])
    columns = [np.log1p(n), total(incoming)/n, total(amount*incoming)/np.maximum(.01, volume),
               total(relative**2)/n, total(relative > 3)/n]
    # For each receipt, consider the next 1–4 debits to any partners.
    out = np.flatnonzero(~incoming)
    if not len(out):
        return np.column_stack(columns + [np.zeros(size)] * 24)
    start = out.searchsorted(np.arange(len(owner)), side="right")
    mass = np.zeros(len(owner))
    for k in range(4):
        j = out[np.minimum(start+k, len(out)-1)]
        gap = hours[j]-hours
        mass += amount[j]
        valid = incoming & (owner[j] == owner) & (start+k < len(out)) & (gap > 0) & (gap <= 72)
        matched = valid & (mass >= .8*amount) & (mass <= 1.1*amount)
        strong = matched & (relative >= 2)
        columns.extend([total(matched), total(matched)/n, total(strong),
                        total(strong & (gap <= 24)), total(matched & (partner == partner[j])),
                        total(matched*relative)])
    return np.column_stack(columns)


def _prepare(events):
    table = events.sort_values(["account_id", "timestamp"], kind="stable")
    owner, owners = pd.factorize(table.account_id)
    partner, partners = pd.factorize(table.counterparty)
    amount = table.amount.to_numpy(dtype=float)
    incoming = table.direction.eq("in").to_numpy()
    hours = table.timestamp.to_numpy(dtype="datetime64[s]").astype(float)/3600
    size = len(owners)
    x = _motifs(owner, partner, amount, incoming, hours, size)
    # Weekly snapshots use the same absolute origin across all populations.
    week = (hours // 168).astype(np.int64)
    link = pd.DataFrame(dict(a=owner, b=partner, side=incoming, week=week, amount=amount))
    links = link.drop_duplicates(["a", "b", "side"])
    p = link.groupby("b", sort=False).agg(count=("amount", "size"), send=("side", "mean"),
                                         degree=("a", "nunique"), volume=("amount", "sum"))
    cp = np.log1p(p.reindex(range(len(partners))).to_numpy())
    # Compress duplicate transfers between identical endpoints within a time bin.
    snapshots = []
    for _, block in link.groupby("week", sort=True):
        edge = block.groupby(["a", "b"], sort=False).agg(
            volume=("amount", "sum"), count=("amount", "size"), fraction=("side", "mean"))
        a, b = edge.index.codes
        attrs = np.column_stack([np.log1p(edge.volume)/10, np.log1p(edge["count"]), edge.fraction])
        snapshots.append((torch.tensor(edge.index.levels[0].to_numpy()[a], dtype=torch.long),
                          torch.tensor(b, dtype=torch.long), len(edge.index.levels[1]),
                          torch.tensor(attrs, dtype=torch.float32)))
    return owners, x, cp, tuple(torch.tensor(links[c].to_numpy(), dtype=torch.long)
                                for c in ["a", "b", "side"]), snapshots


def _mean(messages, target, size):
    sums = messages.new_zeros(size, messages.shape[1]).index_add_(0, target, messages)
    return sums / torch.bincount(target, minlength=size).clamp_min(1)[:, None]


class _Network(nn.Module):
    def __init__(self, kind, width):
        super().__init__()
        self.kind = kind
        self.owner = nn.Linear(width, 16)
        self.partner = nn.Linear(4, 16)
        if kind == "gat":
            self.attention = nn.Linear(32, 1, bias=False)
        elif kind == "heterogeneous":
            self.to_partner = nn.ModuleList([nn.Linear(16, 16) for _ in range(2)])
            self.to_owner = nn.ModuleList([nn.Linear(16, 16) for _ in range(2)])
        elif kind == "temporal":
            self.message = nn.Linear(19, 16)
            self.update = nn.GRUCell(19, 16)
        self.output = nn.Sequential(nn.Linear(32, 16), nn.ReLU(), nn.Linear(16, 1))

    def forward(self, x, cp, links, snapshots):
        h = self.owner(x).relu()
        a, b, side = links
        if self.kind == "temporal":
            # Start from zero memory. Messages use only current events and earlier memory.
            state = torch.zeros_like(h)
            for src, dst, n_nodes, attrs in snapshots:
                outgoing = self.message(torch.cat([state[src], attrs], 1)).relu()
                context = _mean(outgoing, dst, n_nodes)
                received = _mean(torch.cat([context[dst], attrs], 1), src, len(h))
                active = received[:, -2:].sum(dim=1) > 0
                state = torch.where(active[:, None], self.update(received, state), state)
            msg = state
        elif self.kind == "heterogeneous":
            # Direction-specific owner→partner and partner→owner transformations.
            relations = [(a[side == i], b[side == i]) for i in range(2)]
            peer = self.partner(cp) + sum(
                _mean(layer(h)[s], d, len(cp)) for layer, (s, d) in zip(self.to_partner, relations))
            msg = sum(_mean(layer(peer.relu())[d], s, len(h))
                      for layer, (s, d) in zip(self.to_owner, relations))
        else:
            peer = (self.partner(cp) + _mean(h[a], b, len(cp))).relu()
            if self.kind == "gat":
                logits = F.leaky_relu(self.attention(torch.cat([h[a], peer[b]], 1)), .2)
                mass = logits.clamp(-15, 15).exp()
                msg = _mean(mass*peer[b], a, len(h)) / _mean(mass, a, len(h))
            else:
                msg = _mean(peer[b], a, len(h))
        return self.output(torch.cat([h, msg], 1)).flatten()


def tensors(data, owner_scale, peer_scale):
    _, values, partners, links, snapshots = data
    return (torch.tensor(owner_scale.transform(values), dtype=torch.float32).clamp(-5, 5),
            torch.tensor(peer_scale.transform(partners), dtype=torch.float32).clamp(-5, 5),
            links, snapshots)


def build(events, train, labels, export=None):
    """Fit on complete training populations. Every counterparty must be population-local."""
    fit = _prepare(events[events.account_id.isin(train)])
    full = _prepare(events)
    owners, x, cp, _, _ = fit
    if len(owners) != len(train) or not owners.isin(train).all():
        raise ValueError("Each training owner must have transactions")
    y = torch.tensor(labels.loc[owners].to_numpy(), dtype=torch.float32)
    if not 0 < y.sum() < len(y):
        raise ValueError("Graph training requires both classes")
    owner_scale, peer_scale = StandardScaler().fit(x), StandardScaler().fit(cp)

    training, inference = tensors(fit, owner_scale, peer_scale), tensors(full, owner_scale, peer_scale)
    for number, kind in enumerate(["sage", "gat", "temporal", "heterogeneous"], 12):
        with torch.random.fork_rng(devices=[]):
            torch.random.default_generator.manual_seed(42)
            model = _Network(kind, x.shape[1])
            optimizer = torch.optim.AdamW(model.parameters(), lr=.015)
            for _ in range(24):
                logits = model(*training)
                loss = F.binary_cross_entropy_with_logits(logits, y, pos_weight=(len(y)-y.sum())/y.sum())
                optimizer.zero_grad()
                loss.backward()
                optimizer.step()
            with torch.no_grad():
                p = model(*inference).sigmoid().numpy()
        if export is not None:
            export[f"{number}_{kind}"] = model.eval()
            export["graph_scalers"] = owner_scale, peer_scale
        yield f"{number}_{kind}", pd.Series(p, index=full[0])
    forest = ExtraTreesClassifier(n_estimators=128, min_samples_leaf=3, random_state=42)
    forest.fit(x, y.numpy())
    if export is not None:
        export["16_temporal_motifs"] = forest
    yield "16_temporal_motifs", pd.Series(forest.predict_proba(full[1])[:, 1], index=full[0])
