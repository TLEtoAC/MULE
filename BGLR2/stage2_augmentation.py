"""
Stage 2 — Graph Augmentation
Creates perturbed views (g2) of each chain graph (g1) for contrastive training.
Four augmentation strategies mirroring BGRL / GraphCL conventions.
"""

import torch
import random
import numpy as np
from torch_geometric.data import Data
from torch_geometric.utils import dropout_adj
from typing import Tuple


# ─── Individual augmentations ─────────────────────────────────────────────────

def drop_nodes(data: Data, drop_rate: float = 0.20) -> Data:
    """
    Randomly remove a fraction of nodes and all their incident edges.
    Preserves seed-mule nodes (is_seed_mule col = index 1) to avoid
    accidentally removing anchors.
    """
    N = data.x.size(0)
    keep_mask = torch.ones(N, dtype=torch.bool)

    for i in range(N):
        is_seed = data.x[i, 1].item() > 0.5   # col 1 = is_seed_mule (scaled ≈ 1)
        if not is_seed and random.random() < drop_rate:
            keep_mask[i] = False

    keep_idx = keep_mask.nonzero(as_tuple=True)[0]
    if keep_idx.numel() == 0:
        return data  # safety: don't drop everything

    # Remap node indices
    old2new = torch.full((N,), -1, dtype=torch.long)
    old2new[keep_idx] = torch.arange(keep_idx.numel())

    # Filter edges where both endpoints survive
    src, dst = data.edge_index
    edge_mask = keep_mask[src] & keep_mask[dst]
    new_src   = old2new[src[edge_mask]]
    new_dst   = old2new[dst[edge_mask]]

    return Data(
        x=data.x[keep_idx],
        edge_index=torch.stack([new_src, new_dst]),
        edge_attr=data.edge_attr[edge_mask] if data.edge_attr is not None else None,
        graph_feat=data.graph_feat,
        chain_id=data.chain_id,
        gt_mule_nodes=data.gt_mule_nodes,
    )


def drop_edges(data: Data, drop_rate: float = 0.25) -> Data:
    """Randomly mask out a fraction of edges (edge dropout)."""
    edge_index, edge_attr = dropout_adj(
        data.edge_index,
        edge_attr=data.edge_attr,
        p=drop_rate,
        force_undirected=False,
        num_nodes=data.x.size(0),
    )
    return Data(
        x=data.x,
        edge_index=edge_index,
        edge_attr=edge_attr,
        graph_feat=data.graph_feat,
        chain_id=data.chain_id,
        gt_mule_nodes=data.gt_mule_nodes,
    )


def mask_node_features(data: Data, mask_rate: float = 0.20) -> Data:
    """
    Zero out a random subset of feature dimensions for each node.
    Simulates missing transaction attributes.
    """
    x = data.x.clone()
    F = x.size(1)
    mask = torch.rand_like(x) < mask_rate
    x[mask] = 0.0
    return Data(
        x=x,
        edge_index=data.edge_index,
        edge_attr=data.edge_attr,
        graph_feat=data.graph_feat,
        chain_id=data.chain_id,
        gt_mule_nodes=data.gt_mule_nodes,
    )


def perturb_edge_features(data: Data, noise_std: float = 0.10) -> Data:
    """
    Add Gaussian noise to edge amount / timing features.
    Simulates minor variations in transaction amounts.
    """
    if data.edge_attr is None:
        return data
    ea = data.edge_attr.clone()
    ea += torch.randn_like(ea) * noise_std
    return Data(
        x=data.x,
        edge_index=data.edge_index,
        edge_attr=ea,
        graph_feat=data.graph_feat,
        chain_id=data.chain_id,
        gt_mule_nodes=data.gt_mule_nodes,
    )


# ─── Augmentation config ──────────────────────────────────────────────────────

AUGMENTATIONS = [drop_nodes, drop_edges, mask_node_features, perturb_edge_features]


# ─── View pair generator ──────────────────────────────────────────────────────

class GraphAugmentor:
    """
    Given a chain graph g1, produces a perturbed view g2.
    Randomly selects and composes two augmentations per view
    (same strategy as SimCLR / BGRL).
    """

    def __init__(
        self,
        node_drop_rate: float = 0.20,
        edge_drop_rate: float = 0.25,
        feat_mask_rate: float = 0.20,
        edge_noise_std: float = 0.10,
        num_augmentations: int = 2,
    ):
        self.params = dict(
            drop_rate=node_drop_rate,     # drop_nodes kwarg
        )
        self.edge_drop_rate = edge_drop_rate
        self.feat_mask_rate = feat_mask_rate
        self.edge_noise_std = edge_noise_std
        self.num_augmentations = num_augmentations

    def _apply(self, data: Data, aug_fn) -> Data:
        if aug_fn == drop_nodes:
            return drop_nodes(data, self.params["drop_rate"])
        elif aug_fn == drop_edges:
            return drop_edges(data, self.edge_drop_rate)
        elif aug_fn == mask_node_features:
            return mask_node_features(data, self.feat_mask_rate)
        elif aug_fn == perturb_edge_features:
            return perturb_edge_features(data, self.edge_noise_std)
        return data

    def augment(self, g1: Data) -> Tuple[Data, Data]:
        """Return (g1_view, g2_view) — two independently augmented views."""
        chosen1 = random.sample(AUGMENTATIONS, k=self.num_augmentations)
        chosen2 = random.sample(AUGMENTATIONS, k=self.num_augmentations)

        v1 = g1
        for fn in chosen1:
            v1 = self._apply(v1, fn)

        v2 = g1
        for fn in chosen2:
            v2 = self._apply(v2, fn)

        return v1, v2


# ─── Quick test ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    # Synthetic tiny graph
    g = Data(
        x=torch.randn(8, 12),
        edge_index=torch.tensor([[0,1,2,3,4,5,6],[1,2,3,4,5,6,7]]),
        edge_attr=torch.randn(7, 5),
        graph_feat=torch.randn(7),
        chain_id="test_001",
        gt_mule_nodes=2,
    )
    aug = GraphAugmentor()
    v1, v2 = aug.augment(g)
    print("Original nodes:", g.x.size(0),  " | edges:", g.edge_index.size(1))
    print("View 1 nodes:  ", v1.x.size(0), " | edges:", v1.edge_index.size(1))
    print("View 2 nodes:  ", v2.x.size(0), " | edges:", v2.edge_index.size(1))
