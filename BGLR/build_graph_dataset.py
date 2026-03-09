#!/usr/bin/env python3
"""
build_graph_dataset.py
=======================
Reads  synthetic_mule_transactions.csv
  → splits into fixed-size temporal transaction blocks
  → converts each block into a PyG Data graph
  → extracts candidate mule chains via BFS
  → saves  graph_dataset.pt  +  candidate_chains.csv

Usage:
    python build_graph_dataset.py [--block-size 50] [--input synthetic_mule_transactions.csv]
"""

import argparse
import os
from collections import defaultdict, deque
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from torch_geometric.data import Data

# ---------------------------------------------------------------------------
# 1.  Helpers
# ---------------------------------------------------------------------------

def build_edges(chunk: pd.DataFrame):
    """Return (src_names, dst_names) lists based on direction column."""
    srcs, dsts = [], []
    for _, row in chunk.iterrows():
        if row["direction"] == "in":
            srcs.append(row["counterparty"])
            dsts.append(row["account_id"])
        else:  # "out"
            srcs.append(row["account_id"])
            dsts.append(row["counterparty"])
    return srcs, dsts


def compute_node_features(chunk: pd.DataFrame, node_to_idx: dict):
    """
    For every node in *node_to_idx* compute a 6-dim feature vector:
        [in_degree, out_degree, total_in_amount,
         total_out_amount, transaction_count, avg_transaction_amount]
    Returns a float tensor of shape [num_nodes, 6].
    """
    num_nodes = len(node_to_idx)
    feats = np.zeros((num_nodes, 6), dtype=np.float32)

    for _, row in chunk.iterrows():
        amt = row["amount"]
        if row["direction"] == "in":
            src = row["counterparty"]
            dst = row["account_id"]
        else:
            src = row["account_id"]
            dst = row["counterparty"]

        si, di = node_to_idx[src], node_to_idx[dst]

        # out_degree for src
        feats[si, 1] += 1
        feats[si, 3] += amt       # total_out_amount
        feats[si, 4] += 1         # transaction_count (src side)

        # in_degree for dst
        feats[di, 0] += 1
        feats[di, 2] += amt       # total_in_amount
        feats[di, 4] += 1         # transaction_count (dst side)

    # avg_transaction_amount  (avoid /0)
    feats[:, 5] = np.where(
        feats[:, 4] > 0,
        (feats[:, 2] + feats[:, 3]) / feats[:, 4],
        0.0,
    )

    return torch.tensor(feats, dtype=torch.float)


def chunk_to_graph(chunk: pd.DataFrame, graph_id: int):
    """
    Convert a DataFrame chunk into a PyG Data object.

    Returns
    -------
    data : torch_geometric.data.Data
        .x           – node feature matrix  [N, 6]
        .edge_index  – directed edges       [2, E]
        .y           – graph label           (1 = contains mule, 0 = normal)
        .graph_id    – integer id
        .node_names  – list[str] in index order
    """
    # --- edges ---------------------------------------------------------
    srcs, dsts = build_edges(chunk)

    # --- node mapping --------------------------------------------------
    all_nodes = sorted(set(srcs) | set(dsts))
    node_to_idx = {n: i for i, n in enumerate(all_nodes)}

    src_idx = [node_to_idx[s] for s in srcs]
    dst_idx = [node_to_idx[d] for d in dsts]
    edge_index = torch.tensor([src_idx, dst_idx], dtype=torch.long)

    # --- node features -------------------------------------------------
    x = compute_node_features(chunk, node_to_idx)

    # --- graph-level label ---------------------------------------------
    has_mule = int((chunk["label"] == "mule").any())

    data = Data(x=x, edge_index=edge_index)
    data.y = torch.tensor([has_mule], dtype=torch.long)
    data.graph_id = graph_id
    data.node_names = all_nodes          # same order as feature rows

    return data


# ---------------------------------------------------------------------------
# 2.  Candidate chain extraction  (BFS on directed graph)
# ---------------------------------------------------------------------------

def extract_candidate_chains(data: Data, chunk: pd.DataFrame):
    """
    For a mule-flagged graph, start BFS from every mule-labelled node and
    walk forward along directed edges to collect candidate chain paths.

    Returns a list of dicts:
        [{"graph_id": int, "chain_nodes": str, "chain_length": int}, ...]
    """
    # Build adjacency (directed: src → dst)
    adj = defaultdict(set)
    ei = data.edge_index
    for k in range(ei.size(1)):
        adj[ei[0, k].item()].add(ei[1, k].item())

    # Identify mule-labelled nodes in this chunk
    node_names = data.node_names
    idx_to_name = {i: n for i, n in enumerate(node_names)}
    name_to_idx = {n: i for i, n in enumerate(node_names)}

    # Collect all account_ids that appear with label == "mule"
    mule_accounts = set(
        chunk.loc[chunk["label"] == "mule", "account_id"].unique()
    )
    mule_indices = [
        name_to_idx[n] for n in mule_accounts if n in name_to_idx
    ]

    chains = []
    for start in mule_indices:
        # BFS forward
        visited = []
        queue = deque([start])
        seen = {start}
        while queue:
            node = queue.popleft()
            visited.append(idx_to_name[node])
            for nb in adj.get(node, []):
                if nb not in seen:
                    seen.add(nb)
                    queue.append(nb)
        if len(visited) >= 2:
            chains.append(
                {
                    "graph_id": data.graph_id,
                    "chain_nodes": " → ".join(visited),
                    "chain_length": len(visited),
                }
            )
    return chains


# ---------------------------------------------------------------------------
# 3.  Main pipeline
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Build graph dataset for BGRL")
    parser.add_argument(
        "--input",
        default="synthetic_mule_transactions.csv",
        help="Path to the transaction CSV",
    )
    parser.add_argument(
        "--block-size",
        type=int,
        default=50,
        help="Number of transactions per graph block (default: 50)",
    )
    parser.add_argument(
        "--output-dir",
        default=".",
        help="Directory to write outputs (default: current dir)",
    )
    args = parser.parse_args()

    # ── 1. Load & sort ────────────────────────────────────────────────
    print(f"[1/6] Loading {args.input} ...")
    df = pd.read_csv(args.input)
    df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")
    df = df.dropna(subset=["timestamp"])
    # Work around pandas sorting bug — sort via numpy on raw int64 values
    sort_order = np.argsort(df["timestamp"].values.astype("int64"))
    df = df.iloc[sort_order].reset_index(drop=True)
    print(f"       {len(df):,} transactions loaded & sorted by timestamp.")

    # ── 2. Split into blocks ──────────────────────────────────────────
    size = args.block_size
    chunks = [df.iloc[i : i + size] for i in range(0, len(df), size)]
    print(f"[2/6] Split into {len(chunks):,} blocks of up to {size} transactions.")

    # ── 3-5. Convert chunks → graphs ─────────────────────────────────
    print("[3/6] Building graph objects ...")
    dataset = []
    mule_count = 0
    for gid, chunk in enumerate(chunks):
        g = chunk_to_graph(chunk, graph_id=gid)
        dataset.append(g)
        mule_count += g.y.item()
        if (gid + 1) % 2000 == 0:
            print(f"       ... processed {gid + 1:,} / {len(chunks):,} blocks")

    print(f"       Done.  Mule-flagged graphs: {mule_count:,} / {len(dataset):,}")

    # ── 6. Candidate chain extraction ─────────────────────────────────
    print("[4/6] Extracting candidate chains from mule-flagged graphs ...")
    all_chains = []
    for g, chunk in zip(dataset, chunks):
        if g.y.item() == 1:
            all_chains.extend(extract_candidate_chains(g, chunk))
    print(f"       Found {len(all_chains):,} candidate chains.")

    # ── 7. Save outputs ───────────────────────────────────────────────
    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)

    graph_path = out / "graph_dataset.pt"
    chain_path = out / "candidate_chains.csv"

    print(f"[5/6] Saving graph dataset → {graph_path}")
    torch.save(dataset, str(graph_path))

    print(f"[6/6] Saving candidate chains → {chain_path}")
    chain_df = pd.DataFrame(all_chains)
    chain_df.to_csv(str(chain_path), index=False)

    # ── Summary ───────────────────────────────────────────────────────
    print("\n" + "=" * 60)
    print("  SUMMARY")
    print("=" * 60)
    print(f"  Total graphs          : {len(dataset):,}")
    print(f"  Mule-flagged graphs   : {mule_count:,}")
    print(f"  Normal graphs         : {len(dataset) - mule_count:,}")
    print(f"  Candidate chains      : {len(all_chains):,}")
    if len(all_chains) > 0:
        avg_len = np.mean([c["chain_length"] for c in all_chains])
        print(f"  Avg chain length      : {avg_len:.1f}")
    print(f"  Saved graph_dataset   : {graph_path}  ({graph_path.stat().st_size / 1e6:.1f} MB)")
    print(f"  Saved candidate_chains: {chain_path}")
    print("=" * 60)


if __name__ == "__main__":
    main()
