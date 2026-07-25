"""
network_graph_builder.py — Spiral Network → PyG Graph Converter
================================================================
Converts a Spiral Tracking result entry (one per seed network) into a
PyG Data object compatible with the BGLR GNN in BGLR2/.

Input  : one entry from the results[] list returned by run_spiral_tracking()
         {
           "seed"           : account_id (str),
           "verdict"        : "MULE" / "NON-MULE",
           "network_score"  : float,
           "spiral_details" : [(depth, has_mule, node_checks, density), ...]
                               node_checks = [(account_id, is_mule_flag), ...]
         }
         + markov_df  : the full markov_steady_states DataFrame
         + tx_df      : raw transactions DataFrame (for edge features)

Output : torch_geometric.data.Data object with:
         - x           : [N, NODE_IN_DIM=12]  node features
         - edge_index  : [2, E]               directed edges (spiral parent→child)
         - edge_attr   : [E, EDGE_IN_DIM=5]   edge features
         - graph_feat  : [GRAPH_IN_DIM=7]     network-level scalar features
         - chain_id    : str                  = seed account_id
         - gt_mule_nodes : int               # of ground-truth mule nodes

Node features (12):
    0  hop_depth              — BFS depth in spiral (0=seed)
    1  is_seed_mule           — 1 if this is the seed node
    2  anomaly_score          — Markov anomaly score (0–1)
    3  mule_probability       — Markov logistic regression prob (0–1)
    4  pi_S1                  — Markov steady-state S1
    5  pi_S2                  — Markov steady-state S2
    6  pi_S3                  — Markov steady-state S3
    7  pi_S4                  — Markov steady-state S4
    8  pi_S5                  — Markov steady-state S5
    9  feat_pct_known         — fraction of known counterparties
   10  feat_pattern_repeats   — dormancy-burst cycle count (norm)
   11  is_markov_mule         — binary Markov predicted_mule flag

Edge features (5):
    0  total_amount           — total flow on this edge (0 if unavailable)
    1  tx_count               — number of transactions on this edge
    2  avg_amount             — avg per-tx amount
    3  hours_between          — avg hours between in and out at src node
    4  depth_diff             — depth(dst) - depth(src)  (always 1 in strict BFS)

Graph features (7):
    0  total_nodes            — total nodes in network
    1  max_depth              — maximum spiral depth reached
    2  network_score          — Spiral weighted mule density score
    3  frac_markov_mule       — fraction of nodes flagged by Markov
    4  mean_anomaly           — mean Markov anomaly score across all nodes
    5  seed_mule_prob         — seed node's mule_probability
    6  max_anomaly            — max anomaly score in network
"""

import os
import sys
import numpy as np
import pandas as pd
import torch
from torch_geometric.data import Data
from typing import Dict, List, Tuple, Optional

# ── Dimensions (must match BGLR2 run_pipeline.py) ────────────────────────────
NODE_IN_DIM  = 12
EDGE_IN_DIM  = 5
GRAPH_IN_DIM = 7


# ── Helpers ───────────────────────────────────────────────────────────────────

def _get_markov_row(account_id: str, markov_lookup: Dict[str, dict]) -> dict:
    """Return Markov feature dict for account_id, with safe defaults."""
    return markov_lookup.get(account_id, {
        "anomaly_score"   : 0.0,
        "mule_probability": 0.0,
        "pi_S1": 1.0, "pi_S2": 0.0, "pi_S3": 0.0,
        "pi_S4": 0.0, "pi_S5": 0.0,
        "feat_pct_known"       : 0.0,
        "feat_pattern_repeats" : 0.0,
        "predicted_mule"       : 0,
    })


def _build_node_features(
    ordered_nodes: List[str],
    depth_map    : Dict[str, int],
    seed_node    : str,
    markov_lookup: Dict[str, dict],
) -> np.ndarray:
    """
    Build [N, 12] node feature matrix.
    ordered_nodes  : all account IDs in BFS order
    depth_map      : {account_id: spiral_depth}
    """
    N = len(ordered_nodes)
    feats = np.zeros((N, NODE_IN_DIM), dtype=np.float32)

    for i, acct in enumerate(ordered_nodes):
        m = _get_markov_row(acct, markov_lookup)
        feats[i, 0]  = float(depth_map.get(acct, 0))
        feats[i, 1]  = 1.0 if acct == seed_node else 0.0
        feats[i, 2]  = float(m.get("anomaly_score", 0.0))
        feats[i, 3]  = float(m.get("mule_probability", 0.0))
        feats[i, 4]  = float(m.get("pi_S1", 1.0))
        feats[i, 5]  = float(m.get("pi_S2", 0.0))
        feats[i, 6]  = float(m.get("pi_S3", 0.0))
        feats[i, 7]  = float(m.get("pi_S4", 0.0))
        feats[i, 8]  = float(m.get("pi_S5", 0.0))
        feats[i, 9]  = float(m.get("feat_pct_known", 0.0))
        feats[i, 10] = float(m.get("feat_pattern_repeats", 0.0))
        feats[i, 11] = float(m.get("predicted_mule", 0))

    return feats


def _build_edges(
    spiral_details  : list,
    node_index      : Dict[str, int],
    tx_lookup       : Dict[Tuple[str, str], dict],
) -> Tuple[torch.Tensor, torch.Tensor]:
    """
    Build BFS parent→child edges from spiral structure.

    spiral_details = [(depth, has_mule, node_checks, density), ...]
    node_checks    = [(account_id, is_mule_flag), ...]

    We connect each node at depth d to each node at depth d+1 that is
    present in the BFS result. In the BFS spiral structure, depth
    determines the layer — actual parent-child connections aren't stored,
    so we create edges from all depth-d nodes to all depth-(d+1) nodes
    (a bipartite-layer structure). This preserves the depth hierarchy
    that BGLR encodes.

    Edge features fall back to zeros if tx_lookup has no matching entry.
    """
    # Group nodes by depth
    by_depth: Dict[int, List[str]] = {}
    for depth, _, node_checks, _ in spiral_details:
        by_depth[depth] = [acct for acct, _ in node_checks]

    src_list, dst_list, edge_feats = [], [], []
    max_depth = max(by_depth.keys()) if by_depth else 0

    for d in range(max_depth):
        parents  = by_depth.get(d, [])
        children = by_depth.get(d + 1, [])
        for p in parents:
            if p not in node_index:
                continue
            for c in children:
                if c not in node_index:
                    continue
                pi = node_index[p]
                ci = node_index[c]
                src_list.append(pi)
                dst_list.append(ci)

                key = (p, c)
                tx  = tx_lookup.get(key, {})
                edge_feats.append([
                    float(tx.get("total_amount", 0.0)),
                    float(tx.get("tx_count", 1.0)),
                    float(tx.get("avg_amount", 0.0)),
                    float(tx.get("hours_between", 0.0)),
                    1.0,   # depth_diff is always 1 in strict layer-by-layer BFS
                ])

    if not src_list:
        # Single-node network (no edges) — add self-loop so GNN can still run
        edge_index = torch.zeros((2, 1), dtype=torch.long)
        edge_attr  = torch.zeros((1, EDGE_IN_DIM), dtype=torch.float32)
    else:
        edge_index = torch.tensor([src_list, dst_list], dtype=torch.long)
        edge_attr  = torch.tensor(edge_feats, dtype=torch.float32)

    return edge_index, edge_attr


def _build_graph_features(
    all_nodes      : List[str],
    seed_node      : str,
    network_score  : float,
    markov_lookup  : Dict[str, dict],
    max_depth      : int,
) -> np.ndarray:
    """Build [7,] graph-level feature vector."""
    anomaly_scores = [
        float(_get_markov_row(a, markov_lookup).get("anomaly_score", 0.0))
        for a in all_nodes
    ]
    markov_mule_flags = [
        float(_get_markov_row(a, markov_lookup).get("predicted_mule", 0))
        for a in all_nodes
    ]
    seed_prob = float(
        _get_markov_row(seed_node, markov_lookup).get("mule_probability", 0.0)
    )

    n = len(all_nodes) if all_nodes else 1
    return np.array([
        float(n),                                          # 0 total_nodes
        float(max_depth),                                  # 1 max_depth
        float(network_score),                              # 2 network_score
        float(sum(markov_mule_flags)) / n,                 # 3 frac_markov_mule
        float(np.mean(anomaly_scores)) if anomaly_scores else 0.0,  # 4 mean_anomaly
        seed_prob,                                         # 5 seed_mule_prob
        float(max(anomaly_scores)) if anomaly_scores else 0.0,      # 6 max_anomaly
    ], dtype=np.float32)


# ── Public API ────────────────────────────────────────────────────────────────

def build_tx_lookup(tx_df: Optional[pd.DataFrame]) -> Dict[Tuple[str, str], dict]:
    """
    Pre-compute a (sender, receiver) → aggregated features lookup from
    the raw transactions DataFrame. Used to enrich edge features.

    Falls back to empty dict if tx_df is None.
    """
    if tx_df is None or tx_df.empty:
        return {}

    # Identify sender/receiver columns
    sender_col   = "sender"   if "sender"   in tx_df.columns else "account_id"
    receiver_col = "receiver" if "receiver" in tx_df.columns else None
    if receiver_col is None or receiver_col not in tx_df.columns:
        return {}

    lookup = {}
    for (src, dst), grp in tx_df.groupby([sender_col, receiver_col]):
        total_amt = float(grp["amount"].sum()) if "amount" in grp.columns else 0.0
        tx_count  = len(grp)
        avg_amt   = total_amt / tx_count if tx_count else 0.0

        # Hours between first inflow and first outflow at src node
        hours_between = 0.0
        if "timestamp" in grp.columns and "direction" in grp.columns:
            in_times  = grp[grp["direction"] == "in"]["timestamp"]
            out_times = grp[grp["direction"] == "out"]["timestamp"]
            if len(in_times) > 0 and len(out_times) > 0:
                try:
                    delay = (
                        pd.to_datetime(out_times.min()) -
                        pd.to_datetime(in_times.min())
                    ).total_seconds() / 3600
                    hours_between = max(float(delay), 0.0)
                except Exception:
                    pass

        lookup[(src, dst)] = {
            "total_amount" : total_amt,
            "tx_count"     : tx_count,
            "avg_amount"   : avg_amt,
            "hours_between": hours_between,
        }

    return lookup


def build_markov_lookup(markov_df: pd.DataFrame) -> Dict[str, dict]:
    """
    Pre-compute an account_id → Markov feature dict lookup.
    """
    lookup = {}
    for _, row in markov_df.iterrows():
        acct = str(row["account_id"])
        lookup[acct] = {
            "anomaly_score"       : float(row.get("anomaly_score", 0.0)),
            "mule_probability"    : float(row.get("mule_probability",
                                          row.get("anomaly_score", 0.0))),
            "pi_S1"               : float(row.get("pi_S1", 1.0)),
            "pi_S2"               : float(row.get("pi_S2", 0.0)),
            "pi_S3"               : float(row.get("pi_S3", 0.0)),
            "pi_S4"               : float(row.get("pi_S4", 0.0)),
            "pi_S5"               : float(row.get("pi_S5", 0.0)),
            "feat_pct_known"      : float(row.get("feat_pct_known", 0.0)),
            "feat_pattern_repeats": float(row.get("feat_pattern_repeats", 0.0)),
            "predicted_mule"      : int(row.get("predicted_mule", 0)),
            "split"               : str(row.get("split", "train")),
        }
    return lookup


def network_to_graph(
    result        : dict,
    markov_lookup : Dict[str, dict],
    tx_lookup     : Dict[Tuple[str, str], dict],
    ground_truth  : Optional[Dict[str, bool]] = None,
) -> Data:
    """
    Convert one spiral tracking result entry into a PyG Data object.

    Parameters
    ----------
    result        : one entry from run_spiral_tracking() results[]
    markov_lookup : pre-built lookup from build_markov_lookup()
    tx_lookup     : pre-built lookup from build_tx_lookup()
    ground_truth  : {account_id: True/False}  — used to count gt_mule_nodes

    Returns
    -------
    torch_geometric.data.Data
    """
    seed           = result["seed"]
    spiral_details = result["spiral_details"]
    network_score  = result["network_score"]

    # ── Collect all nodes, build depth map ──────────────────────────────────
    depth_map   : Dict[str, int] = {}
    ordered_nodes: List[str]     = []
    seen = set()

    for depth, _, node_checks, _ in spiral_details:
        for acct, _ in node_checks:
            if acct not in seen:
                ordered_nodes.append(acct)
                depth_map[acct] = depth
                seen.add(acct)

    if not ordered_nodes:
        # Degenerate: seed only
        ordered_nodes = [seed]
        depth_map[seed] = 0

    node_index = {acct: i for i, acct in enumerate(ordered_nodes)}
    max_depth  = max(depth_map.values()) if depth_map else 0

    # ── Ground-truth mule count ──────────────────────────────────────────────
    gt_mule_nodes = 0
    if ground_truth:
        gt_mule_nodes = sum(
            1 for a in ordered_nodes if ground_truth.get(a, False)
        )

    # ── Node features ────────────────────────────────────────────────────────
    node_feats = _build_node_features(
        ordered_nodes, depth_map, seed, markov_lookup
    )

    # ── Edges ────────────────────────────────────────────────────────────────
    edge_index, edge_attr = _build_edges(spiral_details, node_index, tx_lookup)

    # ── Graph features ───────────────────────────────────────────────────────
    graph_feat = _build_graph_features(
        ordered_nodes, seed, network_score, markov_lookup, max_depth
    )

    # ── Assemble PyG Data ────────────────────────────────────────────────────
    data = Data(
        x           = torch.tensor(node_feats, dtype=torch.float32),
        edge_index  = edge_index,
        edge_attr   = edge_attr,
        graph_feat  = torch.tensor(graph_feat, dtype=torch.float32),
        chain_id    = seed,
        gt_mule_nodes = gt_mule_nodes,
    )
    return data


def build_data_list(
    results      : list,
    markov_df    : pd.DataFrame,
    tx_df        : Optional[pd.DataFrame],
    ground_truth : Optional[Dict[str, bool]] = None,
    mule_only    : bool = True,
) -> Tuple[list, list]:
    """
    Convert a full results list from spiral_tracker into PyG Data objects.

    Parameters
    ----------
    results      : run_spiral_tracking() output
    markov_df    : markov_steady_states DataFrame
    tx_df        : raw transactions DataFrame (optional, for richer edges)
    ground_truth : {account_id: bool} (optional)
    mule_only    : if True, only convert MULE-verdicted networks (default)

    Returns
    -------
    (data_list, included_result_indices)
        data_list   : List[Data]
        indices     : which result indices were converted (for back-mapping)
    """
    markov_lookup = build_markov_lookup(markov_df)
    tx_lookup     = build_tx_lookup(tx_df)

    data_list = []
    indices   = []

    for i, r in enumerate(results):
        if mule_only and r["verdict"] != "MULE":
            continue
        g = network_to_graph(r, markov_lookup, tx_lookup, ground_truth)
        data_list.append(g)
        indices.append(i)

    return data_list, indices
