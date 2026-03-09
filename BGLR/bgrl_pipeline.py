"""
bgrl_pipeline.py — BGRL Mule Chain Detection Pipeline
======================================================
Pipeline:
    bfs_transaction_paths.csv
        → chain graphs
        → BGRL self-supervised training
        → chain embeddings
        → KMeans clustering
        → mule chain identification

Usage:
    python bgrl_pipeline.py
"""

import copy
import os
import random
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import torch.nn.functional as F
import torch.optim as optim
from torch_geometric.data import Data
from torch_geometric.nn import GCNConv
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans

# -------------------------------------------------------
# CONFIGURATION
# -------------------------------------------------------
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_PROJECT_DIR = os.path.dirname(_SCRIPT_DIR)

TRANSACTIONS_CSV = os.path.join(_PROJECT_DIR, "BFS", "bfs_transaction_paths.csv")
OUTPUT_CSV = os.path.join(_SCRIPT_DIR, "bgrl_mule_chains.csv")

HIDDEN_DIM = 64
PROJ_DIM = 32          # predictor projection dimension
EPOCHS = 200
LR = 0.001
EMA_DECAY = 0.99       # exponential moving average for target network
N_CLUSTERS = 2
EDGE_DROP_RATE_1 = 0.3  # augmentation 1: stronger edge drop
EDGE_DROP_RATE_2 = 0.1  # augmentation 2: weaker edge drop
FEAT_MASK_RATE_1 = 0.2  # augmentation 1: stronger feat mask
FEAT_MASK_RATE_2 = 0.05 # augmentation 2: weaker feat mask

SEED = 42
random.seed(SEED)
np.random.seed(SEED)
torch.manual_seed(SEED)


# ═══════════════════════════════════════════════════════
# STAGE 1 — Load & clean data
# ═══════════════════════════════════════════════════════
def load_and_clean(path: str) -> pd.DataFrame:
    """Load bfs_transaction_paths.csv and normalise columns."""
    print("─" * 60)
    print("Stage 1: Loading data …")

    df = pd.read_csv(path)

    # Strip whitespace from column names
    df.columns = df.columns.str.strip()

    # Strip whitespace from string columns
    str_cols = df.select_dtypes(include=["object", "str"]).columns
    for col in str_cols:
        df[col] = df[col].astype(str).str.strip()

    # Convert boolean-string columns → int {0, 1}
    for col in ["src_is_seed_mule", "dst_is_seed_mule"]:
        df[col] = (df[col] == "True").astype(int)

    # Coerce numeric columns that may have empty strings
    df["hours_since_prev_step"] = pd.to_numeric(
        df["hours_since_prev_step"], errors="coerce"
    ).fillna(0.0)

    print(f"  Loaded {len(df):,} rows, {df['chain_id'].nunique():,} chains")
    return df


# ═══════════════════════════════════════════════════════
# STAGE 2 — Node index mapping
# ═══════════════════════════════════════════════════════
def build_node_map(df: pd.DataFrame) -> dict:
    """Map every unique account string to an integer ID."""
    print("─" * 60)
    print("Stage 2: Building node map …")

    accounts = pd.unique(df[["src", "dst"]].values.ravel())
    node_map = {acc: i for i, acc in enumerate(accounts)}

    df["src_id"] = df["src"].map(node_map)
    df["dst_id"] = df["dst"].map(node_map)

    print(f"  {len(node_map):,} unique nodes")
    return node_map


# ═══════════════════════════════════════════════════════
# STAGE 3 — Compute node features
# ═══════════════════════════════════════════════════════
def compute_node_features(df: pd.DataFrame, node_map: dict) -> dict:
    """
    Build an 8-dimensional feature vector per node:
        0  in_degree
        1  out_degree
        2  total_amount
        3  tx_count
        4  avg_amount
        5  anomaly_score
        6  seed_mule_flag
        7  intermediate_mule_count   (relay appearances)
    """
    print("─" * 60)
    print("Stage 3: Computing node features …")

    n_nodes = len(node_map)
    feats = np.zeros((n_nodes, 8), dtype=np.float32)

    # Pre-index for speed
    src_groups = df.groupby("src_id")
    dst_groups = df.groupby("dst_id")

    for node_id in range(n_nodes):
        rows_as_src = src_groups.get_group(node_id) if node_id in src_groups.groups else None
        rows_as_dst = dst_groups.get_group(node_id) if node_id in dst_groups.groups else None

        in_deg = len(rows_as_dst) if rows_as_dst is not None else 0
        out_deg = len(rows_as_src) if rows_as_src is not None else 0

        total_amt = 0.0
        total_tx = 0
        avg_amounts = []
        anomaly_vals = []
        mule_flag = 0
        relay_count = 0

        if rows_as_src is not None:
            total_amt += rows_as_src["total_amount"].sum()
            total_tx += int(rows_as_src["tx_count"].sum())
            avg_amounts.extend(rows_as_src["avg_amount"].tolist())
            anomaly_vals.extend(rows_as_src["src_anomaly"].tolist())
            mule_flag = max(mule_flag, int(rows_as_src["src_is_seed_mule"].max()))
            relay_count += int((rows_as_src["src_role"] == "relay").sum())

        if rows_as_dst is not None:
            total_amt += rows_as_dst["total_amount"].sum()
            total_tx += int(rows_as_dst["tx_count"].sum())
            avg_amounts.extend(rows_as_dst["avg_amount"].tolist())
            anomaly_vals.extend(rows_as_dst["dst_anomaly"].tolist())
            mule_flag = max(mule_flag, int(rows_as_dst["dst_is_seed_mule"].max()))
            relay_count += int((rows_as_dst["dst_role"] == "relay").sum())

        avg_amt = float(np.mean(avg_amounts)) if avg_amounts else 0.0
        anomaly = float(np.mean(anomaly_vals)) if anomaly_vals else 0.0

        feats[node_id] = [
            in_deg,
            out_deg,
            total_amt,
            total_tx,
            avg_amt,
            anomaly,
            mule_flag,
            relay_count,
        ]

    # Normalise features
    scaler = StandardScaler()
    feats = scaler.fit_transform(feats)
    node_features = {i: feats[i] for i in range(n_nodes)}

    print("  Done — 8 features per node (normalised)")
    return node_features


# ═══════════════════════════════════════════════════════
# STAGE 4 — Build per-chain PyG Data objects
# ═══════════════════════════════════════════════════════
def build_chain_graphs(
    df: pd.DataFrame, node_features: dict
) -> list:
    """
    Convert each chain into a PyTorch Geometric Data object.
    Returns list of (chain_id, Data) tuples.
    """
    print("─" * 60)
    print("Stage 4: Building chain graphs …")

    chain_graphs = []

    for cid, group in df.groupby("chain_id"):
        # Collect all unique nodes in this chain
        src_ids = group["src_id"].values
        dst_ids = group["dst_id"].values
        chain_nodes = sorted(set(src_ids) | set(dst_ids))

        # Create local-to-global and global-to-local mappings
        global_to_local = {g: l for l, g in enumerate(chain_nodes)}

        # Build edge_index with LOCAL node indices
        local_src = [global_to_local[s] for s in src_ids]
        local_dst = [global_to_local[d] for d in dst_ids]
        edge_index = torch.tensor([local_src, local_dst], dtype=torch.long)

        # Feature matrix (rows ordered by local index)
        x = torch.tensor(
            np.array([node_features[g] for g in chain_nodes]),
            dtype=torch.float,
        )

        data = Data(x=x, edge_index=edge_index)
        chain_graphs.append((cid, data))

    print(f"  Built {len(chain_graphs):,} chain graphs")
    return chain_graphs


# ═══════════════════════════════════════════════════════
# STAGE 5 — Graph augmentation (asymmetric)
# ═══════════════════════════════════════════════════════
def augment_graph(data: Data, edge_drop_rate: float, feat_mask_rate: float) -> Data:
    """
    Create an augmented view of a graph:
        1. Random edge drop
        2. Random feature masking
    """
    edge_index = data.edge_index.clone()
    x = data.x.clone()

    # Edge drop — keep each edge with probability (1 - edge_drop_rate)
    num_edges = edge_index.shape[1]
    if num_edges > 1:
        keep_mask = torch.rand(num_edges) > edge_drop_rate
        # Guarantee at least one edge survives
        if keep_mask.sum() == 0:
            keep_mask[0] = True
        edge_index = edge_index[:, keep_mask]

    # Feature masking — zero out random feature entries
    feat_mask = torch.rand_like(x) > feat_mask_rate
    x = x * feat_mask.float()

    return Data(x=x, edge_index=edge_index)


# ═══════════════════════════════════════════════════════
# STAGE 6 — GCN Encoder + Predictor (proper BGRL)
# ═══════════════════════════════════════════════════════
class GCNEncoder(nn.Module):
    """2-layer GCN encoder producing a graph-level embedding."""

    def __init__(self, in_dim: int, hidden_dim: int):
        super().__init__()
        self.conv1 = GCNConv(in_dim, hidden_dim)
        self.conv2 = GCNConv(hidden_dim, hidden_dim)
        self.ln1 = nn.LayerNorm(hidden_dim)
        self.ln2 = nn.LayerNorm(hidden_dim)

    def forward(self, x, edge_index):
        x = self.conv1(x, edge_index)
        x = self.ln1(x)
        x = F.relu(x)
        x = self.conv2(x, edge_index)
        x = self.ln2(x)
        # Graph-level embedding = mean-pool over node embeddings
        g = x.mean(dim=0)
        return g


class Predictor(nn.Module):
    """
    MLP predictor head — maps online embeddings to the target space.
    This asymmetry between online and target networks is what
    prevents representation collapse in BGRL.
    """

    def __init__(self, hidden_dim: int, proj_dim: int):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(hidden_dim, proj_dim),
            nn.LayerNorm(proj_dim),
            nn.ReLU(),
            nn.Linear(proj_dim, hidden_dim),
        )

    def forward(self, x):
        return self.net(x)


def bgrl_loss(p_online: torch.Tensor, z_target: torch.Tensor) -> torch.Tensor:
    """
    BGRL loss: negative cosine similarity between predicted
    online embedding and stop-gradient target embedding.
    """
    return 2.0 - 2.0 * F.cosine_similarity(p_online, z_target.detach(), dim=0)


@torch.no_grad()
def update_target_network(online: nn.Module, target: nn.Module, decay: float):
    """Exponential moving average update of target parameters."""
    for p_online, p_target in zip(online.parameters(), target.parameters()):
        p_target.data.mul_(decay).add_(p_online.data, alpha=1.0 - decay)


# ═══════════════════════════════════════════════════════
# STAGE 7 — BGRL Training
# ═══════════════════════════════════════════════════════
def train_bgrl(
    chain_graphs: list, in_dim: int
) -> GCNEncoder:
    """
    Proper BGRL training with:
    - Online encoder + predictor
    - Target encoder (EMA of online)
    - Asymmetric augmentations
    - Symmetrised loss
    """
    print("─" * 60)
    print("Stage 7: BGRL Training …")

    # Online network
    online_encoder = GCNEncoder(in_dim=in_dim, hidden_dim=HIDDEN_DIM)
    predictor = Predictor(hidden_dim=HIDDEN_DIM, proj_dim=PROJ_DIM)

    # Target network — copy of online, updated via EMA
    target_encoder = copy.deepcopy(online_encoder)
    for param in target_encoder.parameters():
        param.requires_grad = False

    # Optimizer covers both online encoder and predictor
    optimizer = optim.Adam(
        list(online_encoder.parameters()) + list(predictor.parameters()),
        lr=LR,
    )

    for epoch in range(EPOCHS):
        online_encoder.train()
        predictor.train()
        total_loss = 0.0

        for _cid, g in chain_graphs:
            # Asymmetric augmentations
            g1 = augment_graph(g, EDGE_DROP_RATE_1, FEAT_MASK_RATE_1)
            g2 = augment_graph(g, EDGE_DROP_RATE_2, FEAT_MASK_RATE_2)

            # Online branch: encode view1, predict into target space
            z1_online = online_encoder(g1.x, g1.edge_index)
            p1 = predictor(z1_online)

            # Target branch: encode view2 (no grad)
            with torch.no_grad():
                z2_target = target_encoder(g2.x, g2.edge_index)

            # Symmetrise — swap views
            z2_online = online_encoder(g2.x, g2.edge_index)
            p2 = predictor(z2_online)

            with torch.no_grad():
                z1_target = target_encoder(g1.x, g1.edge_index)

            # Symmetrised BGRL loss
            loss = (bgrl_loss(p1, z2_target) + bgrl_loss(p2, z1_target)) * 0.5

            optimizer.zero_grad()
            loss.backward()
            optimizer.step()

            # EMA update of target network
            update_target_network(online_encoder, target_encoder, EMA_DECAY)

            total_loss += loss.item()

        if epoch % 20 == 0 or epoch == EPOCHS - 1:
            print(f"  Epoch {epoch:>3d}/{EPOCHS}  loss = {total_loss:.4f}")

    print("  Training complete")
    return online_encoder


# ═══════════════════════════════════════════════════════
# STAGE 8 — Generate chain embeddings
# ═══════════════════════════════════════════════════════
def generate_embeddings(
    encoder: GCNEncoder, chain_graphs: list
) -> tuple:
    """Produce a 64-dim embedding for each chain."""
    print("─" * 60)
    print("Stage 8: Generating chain embeddings …")

    encoder.eval()
    chain_ids = []
    embeddings = []

    with torch.no_grad():
        for cid, g in chain_graphs:
            z = encoder(g.x, g.edge_index)
            embeddings.append(z.numpy())
            chain_ids.append(cid)

    embeddings = np.vstack(embeddings)
    print(f"  Embeddings shape: {embeddings.shape}")
    return chain_ids, embeddings


# ═══════════════════════════════════════════════════════
# STAGE 9 — Cluster chains
# ═══════════════════════════════════════════════════════
def cluster_chains(
    chain_ids: list, embeddings: np.ndarray
) -> np.ndarray:
    """KMeans clustering of chain embeddings."""
    print("─" * 60)
    print("Stage 9: Clustering chains …")

    kmeans = KMeans(n_clusters=N_CLUSTERS, random_state=SEED, n_init=10)
    labels = kmeans.fit_predict(embeddings)

    for c in range(N_CLUSTERS):
        count = int((labels == c).sum())
        print(f"  Cluster {c}: {count:,} chains")

    return labels


# ═══════════════════════════════════════════════════════
# STAGE 10 — Identify mule cluster & save results
# ═══════════════════════════════════════════════════════
def identify_mule_cluster(
    df: pd.DataFrame,
    chain_ids: list,
    labels: np.ndarray,
) -> pd.DataFrame:
    """
    Determine which cluster is the 'mule cluster' based on
    seed-mule density, then output the final mule chains.
    """
    print("─" * 60)
    print("Stage 10: Identifying mule cluster …")

    # Build chain_id → cluster lookup
    chain_cluster = dict(zip(chain_ids, labels))

    # Compute mule density per cluster
    cluster_scores = {}
    for cluster in range(N_CLUSTERS):
        cluster_chain_ids = [cid for cid, lbl in zip(chain_ids, labels) if lbl == cluster]

        mule_total = 0
        for cid in cluster_chain_ids:
            grp = df[df["chain_id"] == cid]
            mule_total += grp["src_is_seed_mule"].sum() + grp["dst_is_seed_mule"].sum()

        cluster_scores[cluster] = mule_total
        print(f"  Cluster {cluster}: mule score = {mule_total}")

    mule_cluster = max(cluster_scores, key=cluster_scores.get)
    print(f"  → Mule cluster = {mule_cluster}")

    # Build result dataframe
    results = pd.DataFrame(
        {
            "chain_id": chain_ids,
            "cluster": labels,
            "is_mule_chain": [int(lbl == mule_cluster) for lbl in labels],
        }
    )

    mule_chains = results[results["is_mule_chain"] == 1]
    print(f"  Mule chains: {len(mule_chains):,}  |  Non-mule: {len(results) - len(mule_chains):,}")

    return results


# ═══════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════
def main():
    print("═" * 60)
    print("  BGRL Mule Chain Detection Pipeline")
    print("═" * 60)

    # --- Stage 1 ---
    df = load_and_clean(TRANSACTIONS_CSV)

    # --- Stage 2 ---
    node_map = build_node_map(df)

    # --- Stage 3 ---
    node_features = compute_node_features(df, node_map)

    # --- Stage 4 ---
    chain_graphs = build_chain_graphs(df, node_features)

    # --- Stage 5-6: augmentation + encoder defined inline ---

    # --- Stage 7 ---
    in_dim = 8  # number of node features
    encoder = train_bgrl(chain_graphs, in_dim)

    # --- Stage 8 ---
    chain_ids, embeddings = generate_embeddings(encoder, chain_graphs)

    # --- Stage 9 ---
    labels = cluster_chains(chain_ids, embeddings)

    # --- Stage 10 ---
    results = identify_mule_cluster(df, chain_ids, labels)

    # Save
    results.to_csv(OUTPUT_CSV, index=False)
    print("─" * 60)
    print(f"  Results saved to {OUTPUT_CSV}")
    print("═" * 60)


if __name__ == "__main__":
    main()
