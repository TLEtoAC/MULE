"""Label-free directed GraphSAGE with a bootstrap objective and an EMA teacher."""
from copy import deepcopy

import numpy as np
import pandas as pd
import torch
from torch import nn
from torch.nn import functional as F


class Encoder(nn.Module):
    def __init__(self, width):
        super().__init__()
        self.project = nn.Linear(width, 16)
        self.message = nn.Linear(18, 16)
        self.readout = nn.Linear(48, 8)

    def forward(self, x, src, dst, edge):
        h = F.relu(self.project(x))

        def aggregate(a, b):
            msg = F.relu(self.message(torch.cat([h[a], edge], dim=1)))
            sums = torch.zeros_like(h).index_add_(0, b, msg)
            return sums / torch.bincount(b, minlength=len(h)).clamp(min=1)[:, None]

        return self.readout(torch.cat([h, aggregate(src, dst), aggregate(dst, src)], dim=1))


def inputs(graph, features):
    edges = pd.DataFrame(graph.edges)
    ids = features.index.union(pd.Index(edges.src.unique())).union(pd.Index(edges.dst.unique()))
    # External accounts have no observed history. Mark missingness explicitly.
    x = features.reindex(ids).fillna(0).to_numpy()
    x = np.column_stack([np.log1p(np.maximum(x, 0)), ids.isin(features.index)])
    age = (edges.time.max() - edges.time).dt.total_seconds() / 3600
    attrs = np.log1p(np.column_stack([edges.amount, age]))
    return (ids, torch.tensor(x, dtype=torch.float32),
            torch.tensor(ids.get_indexer(edges.src)), torch.tensor(ids.get_indexer(edges.dst)),
            torch.tensor(attrs, dtype=torch.float32))


def encode(graph, features, state=None, epochs=30):
    ids, x, src, dst, edge = inputs(graph, features)
    with torch.random.fork_rng(devices=[]):
        torch.random.default_generator.manual_seed(42)
        encoder = Encoder(x.shape[1])
        if state is None:
            teacher = deepcopy(encoder).requires_grad_(False)
            predictor = nn.Sequential(nn.Linear(8, 16), nn.ReLU(), nn.Linear(16, 8))
            optimizer = torch.optim.Adam([*encoder.parameters(), *predictor.parameters()], lr=.005)
            for _ in range(epochs):
                # Mask attributes independently while preserving direction and chronology.
                views = [F.dropout(x, p=.15) for _ in range(2)]
                z = predictor(encoder(views[0], src, dst, edge))
                target = teacher(views[1], src, dst, edge)
                loss = 1 - F.cosine_similarity(z, target).mean()
                optimizer.zero_grad()
                loss.backward()
                optimizer.step()
                with torch.no_grad():
                    for t, online in zip(teacher.parameters(), encoder.parameters()):
                        t.lerp_(online, .05)
            state = {k: v.detach().numpy() for k, v in encoder.state_dict().items()}
        else:
            encoder.load_state_dict({k: torch.tensor(v) for k, v in state.items()})
        with torch.no_grad():
            z = encoder(x, src, dst, edge).numpy()
    return pd.DataFrame(z, index=ids, columns=[f"emb_{i}" for i in range(8)]), state


def context(graph, embeddings, accounts):
    """Pool the unique immediate neighbourhood for each account."""
    rows = {}
    for account in accounts:
        neighbours = {e.src for e in graph.received[account]} | {e.dst for e in graph.sent[account]}
        rows[account] = embeddings.loc[sorted(neighbours)].mean().values
    return pd.DataFrame.from_dict(rows, orient="index", columns=embeddings.columns).add_prefix("near_")

