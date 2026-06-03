"""
graph_builder.py — Directed Transaction Graph Builder
======================================================
Reads the transaction CSV and builds a directed NetworkX graph
for use by the spiral tracker.

Supports two column formats:
  Format 1: sender, receiver, direction, amount, timestamp, label
  Format 2: account_id, counterparty, direction, amount, timestamp, label
"""

import os
import pandas as pd
import networkx as nx

# -------------------------------------------------------
# CONFIGURATION
# -------------------------------------------------------
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRANSACTIONS_CSV = os.path.join(_PROJECT_ROOT, "synthetic_mule_transactions_d2.csv")


def _normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """
    Normalize column names to a common format: src_col, dst_col.

    Supports:
      - sender/receiver format
      - account_id/counterparty format

    For direction == 'out': money flows from account → counterparty (or sender → receiver)
    For direction == 'in':  money flows from counterparty → account (or receiver → sender)
    """
    df = df.copy()

    if "sender" in df.columns and "receiver" in df.columns:
        # Format 1: sender/receiver
        df["_acct"] = df["sender"]
        df["_cpty"] = df["receiver"]
    elif "account_id" in df.columns and "counterparty" in df.columns:
        # Format 2: account_id/counterparty
        df["_acct"] = df["account_id"]
        df["_cpty"] = df["counterparty"]
    else:
        raise KeyError(
            "CSV must have either (sender, receiver) or (account_id, counterparty) columns"
        )

    return df


def load_transactions(path: str = None) -> pd.DataFrame:
    """
    Load and return the transaction DataFrame.

    Parameters
    ----------
    path : str, optional
        Path to the CSV file. Defaults to synthetic_mule_transactions2.csv

    Returns
    -------
    pd.DataFrame
        Transaction dataframe with columns:
        sender, receiver, direction, amount, timestamp, label
    """
    csv_path = path or TRANSACTIONS_CSV

    if not os.path.exists(csv_path):
        raise FileNotFoundError(f"Transaction file not found: '{csv_path}'")

    print(f"  [GraphBuilder] Loading transactions from '{os.path.basename(csv_path)}' ...")
    df = pd.read_csv(csv_path)
    df["timestamp"] = pd.to_datetime(df["timestamp"], format="mixed", dayfirst=True)

    # Normalize columns
    df = _normalize_columns(df)

    print(f"  [GraphBuilder] {len(df):,} transactions loaded")
    print(f"  [GraphBuilder] Unique accounts: {df['_acct'].nunique():,}")
    print(f"  [GraphBuilder] Unique counterparties: {df['_cpty'].nunique():,}")

    return df


def build_directed_graph(df: pd.DataFrame) -> nx.DiGraph:
    """
    Build a directed graph from the transaction DataFrame.

    Edge direction follows money flow:
        direction == 'out' → edge: sender → receiver
        direction == 'in'  → edge: receiver → sender
        (i.e. money always flows from source to destination)

    For the spiral tracker we only care about outgoing flows
    (sender → receiver), since we BFS along the money trail.

    Edge attributes:
        total_amount : float — cumulative amount across all transactions
        tx_count     : int   — number of transactions on this edge
        first_ts     : datetime — earliest transaction timestamp
        last_ts      : datetime — latest transaction timestamp

    Parameters
    ----------
    df : pd.DataFrame
        Transaction dataframe with sender, receiver, direction, amount, timestamp.

    Returns
    -------
    nx.DiGraph
        Directed graph where nodes are account_ids and edges represent
        money flows (sender → receiver).
    """
    import numpy as np

    print("  [GraphBuilder] Building directed graph (account → counterparty) ...")

    # Vectorised src/dst assignment based on direction
    # direction == 'out' → money flows: _acct → _cpty
    # direction == 'in'  → money flows: _cpty → _acct
    is_out = df["direction"] == "out"
    df = df.copy()
    df["src"] = np.where(is_out, df["_acct"], df["_cpty"])
    df["dst"] = np.where(is_out, df["_cpty"], df["_acct"])

    # Aggregate edges: total_amount, tx_count, first_ts, last_ts
    edge_agg = (
        df.groupby(["src", "dst"])
        .agg(
            total_amount=("amount", "sum"),
            tx_count=("amount", "count"),
            first_ts=("timestamp", "min"),
            last_ts=("timestamp", "max"),
        )
        .reset_index()
    )

    # Build graph from aggregated edges (much faster than row-by-row)
    G = nx.DiGraph()
    for _, row in edge_agg.iterrows():
        G.add_edge(
            row["src"], row["dst"],
            total_amount=row["total_amount"],
            tx_count=int(row["tx_count"]),
            first_ts=row["first_ts"],
            last_ts=row["last_ts"],
        )

    print(f"  [GraphBuilder] Graph built: {G.number_of_nodes():,} nodes | {G.number_of_edges():,} edges")
    return G
