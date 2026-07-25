"""
Stage 1 — Feature Extraction
Converts raw BFS chain CSVs into node/edge feature tensors for the GNN.
"""

import pandas as pd
import numpy as np
import torch
from torch_geometric.data import Data, Dataset
from sklearn.preprocessing import StandardScaler, LabelEncoder
from typing import Tuple, Dict, List
import os
import pickle


# ─── Column definitions ────────────────────────────────────────────────────────

TX_COLS = [
    "chain_id", "step", "src", "dst",
    "src_role", "dst_role",
    "src_hop_depth", "dst_hop_depth",
    "src_is_seed_mule", "dst_is_seed_mule",
    "src_gt_label", "dst_gt_label",
    "src_anomaly", "dst_anomaly",
    "total_amount", "tx_count", "avg_amount",
    "first_tx_time", "last_tx_time",
    "hours_since_prev_step",
]

SUMMARY_COLS = [
    "chain_id", "total_nodes", "max_hop_depth",
    "internal_nodes", "external_nodes", "seed_mule_nodes", "gt_mule_nodes",
    "mule_ratio", "flow_edges", "total_flow_amount", "total_tx_count",
    "chain_start_time", "chain_end_time", "time_span_hours", "dominant_flow",
]

# Node features derived per-node (aggregated from edge rows)
NODE_FEAT_COLS = [
    "hop_depth", "is_seed_mule", "anomaly",
    "out_total_amount", "out_tx_count", "out_avg_amount",
    "in_total_amount",  "in_tx_count",  "in_avg_amount",
    "out_degree", "in_degree",
    "avg_hours_since_prev",
]

# Edge features per directed edge
EDGE_FEAT_COLS = [
    "total_amount", "tx_count", "avg_amount",
    "hours_since_prev_step", "step_norm",
]

# Chain-level (graph-level) features appended for cluster scoring
GRAPH_FEAT_COLS = [
    "total_nodes", "max_hop_depth", "mule_ratio",
    "flow_edges", "total_flow_amount", "total_tx_count",
    "time_span_hours",
]


# ─── Helpers ───────────────────────────────────────────────────────────────────

def _parse_timestamps(df: pd.DataFrame) -> pd.DataFrame:
    for col in ["first_tx_time", "last_tx_time"]:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors="coerce")
    return df


def _encode_roles(df: pd.DataFrame) -> pd.DataFrame:
    for col in ["src_role", "dst_role"]:
        le = LabelEncoder()
        df[col] = le.fit_transform(df[col].fillna("unknown").astype(str))
    return df


def _build_node_features(group: pd.DataFrame) -> Tuple[Dict[str, int], np.ndarray]:
    """
    Aggregate edge rows into per-node feature vectors.
    Returns node_index (account → int) and feature matrix [N, NODE_FEAT_DIM].
    """
    nodes = pd.unique(pd.concat([group["src"], group["dst"]]))
    node_index = {n: i for i, n in enumerate(nodes)}

    N = len(nodes)
    feats = np.zeros((N, len(NODE_FEAT_COLS)), dtype=np.float32)

    # Populate per-node stats from outgoing edges
    for _, row in group.iterrows():
        si = node_index[row["src"]]
        di = node_index[row["dst"]]

        # src node
        feats[si, 0] = row["src_hop_depth"]
        feats[si, 1] = float(row["src_is_seed_mule"])
        feats[si, 2] = float(row["src_anomaly"])
        feats[si, 3] += row["total_amount"]          # out_total_amount
        feats[si, 4] += row["tx_count"]               # out_tx_count
        feats[si, 5] = row["avg_amount"]              # out_avg_amount (last seen)
        feats[si, 10] += 1                            # out_degree
        feats[si, 11] += row.get("hours_since_prev_step", 0)  # accumulate for avg

        # dst node (incoming)
        feats[di, 0] = max(feats[di, 0], row["dst_hop_depth"])
        feats[di, 1] = float(row["dst_is_seed_mule"])
        feats[di, 2] = float(row["dst_anomaly"])
        feats[di, 6] += row["total_amount"]           # in_total_amount
        feats[di, 7] += row["tx_count"]               # in_tx_count
        feats[di, 8] = row["avg_amount"]              # in_avg_amount
        feats[di, 9] += 1                             # in_degree

    # avg_hours_since_prev: divide accumulated hours by out_degree
    out_deg = feats[:, 10].copy()
    safe_deg = np.where(out_deg > 0, out_deg, 1)
    feats[:, 11] = feats[:, 11] / safe_deg

    return node_index, feats


def _build_edge_features(group: pd.DataFrame, node_index: Dict[str, int],
                          max_step: float) -> Tuple[torch.Tensor, torch.Tensor]:
    """
    Returns edge_index [2, E] and edge_attr [E, EDGE_FEAT_DIM].
    """
    src_list, dst_list, edge_feats = [], [], []
    for _, row in group.iterrows():
        src_list.append(node_index[row["src"]])
        dst_list.append(node_index[row["dst"]])
        edge_feats.append([
            row["total_amount"],
            float(row["tx_count"]),
            row["avg_amount"],
            float(row.get("hours_since_prev_step", 0)),
            row["step"] / max(max_step, 1),
        ])

    edge_index = torch.tensor([src_list, dst_list], dtype=torch.long)
    edge_attr  = torch.tensor(edge_feats, dtype=torch.float32)
    return edge_index, edge_attr


def _build_graph_features(summary_row: pd.Series) -> np.ndarray:
    return np.array([
        summary_row.get("total_nodes", 0),
        summary_row.get("max_hop_depth", 0),
        summary_row.get("mule_ratio", 0),
        summary_row.get("flow_edges", 0),
        summary_row.get("total_flow_amount", 0),
        summary_row.get("total_tx_count", 0),
        summary_row.get("time_span_hours", 0),
    ], dtype=np.float32)


# ─── Main builder ─────────────────────────────────────────────────────────────

class ChainFeatureBuilder:
    """Converts BFS CSVs into a list of PyG Data objects ready for BGLR."""

    def __init__(self):
        self.node_scaler  = StandardScaler()
        self.edge_scaler  = StandardScaler()
        self.graph_scaler = StandardScaler()
        self._fitted = False

    def build(
        self,
        tx_path: str,
        summary_path: str,
        fit_scalers: bool = True,
    ) -> List[Data]:
        tx_df  = pd.read_csv(tx_path)
        sum_df = pd.read_csv(summary_path)

        tx_df  = _parse_timestamps(tx_df)
        tx_df  = _encode_roles(tx_df)
        tx_df["src_is_seed_mule"] = tx_df["src_is_seed_mule"].fillna(0).astype(float)
        tx_df["dst_is_seed_mule"] = tx_df["dst_is_seed_mule"].fillna(0).astype(float)
        tx_df["src_anomaly"]      = tx_df["src_anomaly"].fillna(0).astype(float)
        tx_df["dst_anomaly"]      = tx_df["dst_anomaly"].fillna(0).astype(float)
        tx_df["hours_since_prev_step"] = tx_df["hours_since_prev_step"].fillna(0)
        tx_df[["total_amount", "avg_amount"]] = tx_df[["total_amount", "avg_amount"]].fillna(0)

        sum_df = sum_df.set_index("chain_id")

        # Collect raw arrays for scaler fitting
        all_node_feats, all_edge_feats, all_graph_feats = [], [], []
        graphs = []

        for chain_id, group in tx_df.groupby("chain_id"):
            group = group.reset_index(drop=True)
            max_step = group["step"].max()

            node_index, node_feats = _build_node_features(group)
            edge_index, edge_attr  = _build_edge_features(group, node_index, max_step)

            summary_row  = sum_df.loc[chain_id] if chain_id in sum_df.index else pd.Series()
            graph_feats  = _build_graph_features(summary_row)
            gt_mule_nodes = int(summary_row.get("gt_mule_nodes", 0))

            # Average Markov anomaly across all src/dst nodes in the chain.
            # Used by Stage 5 as a fallback score for HDBSCAN noise-cluster chains.
            anomaly_vals = pd.concat([
                group["src_anomaly"].fillna(0),
                group["dst_anomaly"].fillna(0),
            ])
            avg_anomaly = float(anomaly_vals.mean()) if len(anomaly_vals) > 0 else 0.0

            # Markov seed density = Markov-flagged seeds / total nodes
            seed_mule_nodes = float(summary_row.get("seed_mule_nodes", 0))
            total_nodes     = float(summary_row.get("total_nodes", 1))
            seed_density    = seed_mule_nodes / max(total_nodes, 1)

            all_node_feats.append(node_feats)
            all_edge_feats.append(edge_attr.numpy())
            all_graph_feats.append(graph_feats)

            graphs.append(dict(
                chain_id=chain_id,
                node_feats=node_feats,
                edge_index=edge_index,
                edge_attr=edge_attr,
                graph_feats=graph_feats,
                gt_mule_nodes=gt_mule_nodes,
                avg_anomaly=avg_anomaly,
                seed_density=seed_density,
            ))

        if fit_scalers:
            self.node_scaler.fit(np.vstack(all_node_feats))
            self.edge_scaler.fit(np.vstack(all_edge_feats))
            self.graph_scaler.fit(np.vstack(all_graph_feats))
            self._fitted = True

        # Apply scalers and return Data objects
        data_list = []
        for g in graphs:
            x      = torch.tensor(
                self.node_scaler.transform(g["node_feats"]), dtype=torch.float32)
            ea     = torch.tensor(
                self.edge_scaler.transform(g["edge_attr"].numpy()), dtype=torch.float32)
            gf     = torch.tensor(
                self.graph_scaler.transform(g["graph_feats"].reshape(1, -1)),
                dtype=torch.float32).squeeze(0)

            data = Data(
                x=x,
                edge_index=g["edge_index"],
                edge_attr=ea,
                graph_feat=gf,
                chain_id=g["chain_id"],
                gt_mule_nodes=g["gt_mule_nodes"],
                avg_anomaly=torch.tensor(g["avg_anomaly"],  dtype=torch.float32),
                seed_density=torch.tensor(g["seed_density"], dtype=torch.float32),
            )
            data_list.append(data)

        return data_list

    def save_scalers(self, path: str):
        with open(path, "wb") as f:
            pickle.dump({
                "node": self.node_scaler,
                "edge": self.edge_scaler,
                "graph": self.graph_scaler,
            }, f)

    def load_scalers(self, path: str):
        with open(path, "rb") as f:
            scalers = pickle.load(f)
        self.node_scaler  = scalers["node"]
        self.edge_scaler  = scalers["edge"]
        self.graph_scaler = scalers["graph"]
        self._fitted = True


# ─── Quick test ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import sys
    if len(sys.argv) < 3:
        print("Usage: python stage1_feature_extraction.py <tx_csv> <summary_csv>")
        sys.exit(0)

    builder = ChainFeatureBuilder()
    data_list = builder.build(sys.argv[1], sys.argv[2])
    print(f"Built {len(data_list)} chain graphs")
    print("Sample graph:", data_list[0])
    builder.save_scalers("scalers.pkl")
