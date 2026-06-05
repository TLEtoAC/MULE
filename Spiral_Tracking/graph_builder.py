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
TRANSACTIONS_CSV = os.path.join(_PROJECT_ROOT, "synthetic_mule_transactions2.csv")


def _normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """
    Normalize column names to a common format: src_col, dst_col.
    Supports:
      - sender/receiver format
      - account_id/counterparty format
      - AccountID/CounterpartyAccount format
    """
    df = df.copy()

    # Find account and counterparty columns
    if "sender" in df.columns and "receiver" in df.columns:
        df["_acct"] = df["sender"]
        df["_cpty"] = df["receiver"]
    elif "account_id" in df.columns and "counterparty" in df.columns:
        df["_acct"] = df["account_id"]
        df["_cpty"] = df["counterparty"]
    elif "AccountID" in df.columns and "CounterpartyAccount" in df.columns:
        df["_acct"] = df["AccountID"]
        df["_cpty"] = df["CounterpartyAccount"]
    else:
        # Fallback search by lowercase matching
        acct_col = None
        for col in df.columns:
            if col.lower() in ["sender", "account_id", "accountid"]:
                acct_col = col
                break
        cpty_col = None
        for col in df.columns:
            if col.lower() in ["receiver", "counterparty", "counterpartyaccount"]:
                cpty_col = col
                break
        if acct_col and cpty_col:
            df["_acct"] = df[acct_col]
            df["_cpty"] = df[cpty_col]
        else:
            raise KeyError(
                "CSV must have either (sender, receiver), (account_id, counterparty), or (AccountID, CounterpartyAccount) columns"
            )

    # Ensure direction or TxnType exists and normalize to 'out'/'in'
    if "direction" not in df.columns:
        # Check case-insensitive
        dir_col = None
        for col in df.columns:
            if col.lower() == "direction":
                dir_col = col
                break
        if dir_col:
            df["direction"] = df[dir_col]
        elif "TxnType" in df.columns:
            df["direction"] = df["TxnType"].apply(lambda x: "out" if str(x).lower() in ["debit", "out", "outflow"] else "in")
        else:
            df["direction"] = "out"
    
    df["direction"] = df["direction"].apply(lambda x: "out" if str(x).lower() in ["debit", "out", "outflow"] else "in")

    # Normalize timestamp
    ts_col = None
    for col in ["timestamp", "transaction_timestamp", "time", "date"]:
        if col in df.columns:
            ts_col = col
            break
        # Case insensitive check
        for c in df.columns:
            if c.lower() == col:
                ts_col = c
                break
    if ts_col:
        df["timestamp"] = pd.to_datetime(df[ts_col], format="mixed", dayfirst=True, errors="coerce")
    else:
        df["timestamp"] = pd.to_datetime("now")

    # Normalize amount
    amt_col = None
    for col in ["amount", "Amount", "amt", "Amt"]:
        if col in df.columns:
            amt_col = col
            break
    if amt_col:
        df["amount"] = pd.to_numeric(df[amt_col], errors="coerce").fillna(0.0)
    else:
        df["amount"] = 0.0

    # Extract dynamically flagged mules from df
    df["_is_mule_label"] = False
    label_col = None
    for col in ["Label", "label", "IsMule", "is_mule", "RiskCategory", "riskcategory", "Risk_Category", "risk_category"]:
        if col in df.columns:
            label_col = col
            break
    if label_col:
        df["_is_mule_label"] = df[label_col].apply(
            lambda x: str(x).strip().lower() in ["1", "1.0", "mule", "unsafe", "true", "high", "critical", "high risk"]
        )

    # Extract dynamic scores
    df["_aml_score"] = 0.0
    score_col = None
    for col in ["AML_RiskScore", "aml_risk_score", "anomaly_score", "AnomalyScore"]:
        if col in df.columns:
            score_col = col
            break
    if score_col:
        df["_aml_score"] = pd.to_numeric(df[score_col], errors="coerce").fillna(0.0)

    return df


def load_transactions(path: str = None) -> pd.DataFrame:
    """
    Load and return the transaction DataFrame.
    """
    csv_path = path or TRANSACTIONS_CSV
    
    # Check if a custom upload is present (size > 10 bytes)
    is_custom_upload = False
    if not path and os.path.exists(TRANSACTIONS_CSV):
        is_custom_upload = os.path.getsize(TRANSACTIONS_CSV) > 10

    frames = []

    # If path or is_custom_upload, load ONLY the custom file.
    # Otherwise, load from all Engineered datasets.
    if path or is_custom_upload:
        if not os.path.exists(csv_path):
            raise FileNotFoundError(f"Transaction file not found: '{csv_path}'")
        print(f"  [GraphBuilder] Loading transactions from custom file '{os.path.basename(csv_path)}' ...")
        try:
            custom_df = pd.read_csv(csv_path)
            custom_df = _normalize_columns(custom_df)
            frames.append(custom_df)
        except Exception as ex:
            print(f"    [GraphBuilder] [ERROR] Could not load custom file: {ex}")
    else:
        engineered_dir = os.path.join(_PROJECT_ROOT, "Data", "Engineered")
        if os.path.exists(engineered_dir):
            print(f"  [GraphBuilder] Loading transactions dynamically from engineered bank files in '{engineered_dir}' ...")
            for filename in os.listdir(engineered_dir):
                if filename.endswith(".csv") and "_Engineered" in filename:
                    p = os.path.join(engineered_dir, filename)
                    try:
                        # Limit to 5k rows per bank to prevent MemoryError on the current machine
                        df_bank = pd.read_csv(p, low_memory=False, nrows=5000)
                        df_bank = _normalize_columns(df_bank)
                        frames.append(df_bank)
                    except Exception as ex:
                        print(f"    [GraphBuilder] [WARN] Could not load {filename}: {ex}")

    if frames:
        df = pd.concat(frames, ignore_index=True)
    else:
        print(f"  [GraphBuilder] No data found. Falling back to empty dataframe.")
        df = pd.DataFrame()

    print(f"  [GraphBuilder] {len(df):,} transactions loaded")
    if not df.empty:
        print(f"  [GraphBuilder] Unique accounts: {df['_acct'].nunique():,}")
        print(f"  [GraphBuilder] Unique counterparties: {df['_cpty'].nunique():,}")

        # Extract dynamically flagged mules from df
        dynamic_mules = set()
        mule_rows = df[df["_is_mule_label"] == True]
        if not mule_rows.empty:
            dynamic_mules.update(mule_rows["_acct"].dropna().unique())

        # Extract dynamic scores
        dynamic_scores = {}
        max_scores = df.groupby("_acct")["_aml_score"].max()
        if not max_scores.empty:
            val_max = max_scores.max()
            divisor = 100.0 if val_max > 1.0 else 1.0
            for acc, val in max_scores.items():
                dynamic_scores[acc] = float(val) / divisor

        # Register in markov_checker
        try:
            import markov_checker
            markov_checker.register_dynamic_mules(dynamic_mules)
            markov_checker.register_dynamic_scores(dynamic_scores)
        except Exception as ex:
            print(f"    [GraphBuilder] [WARN] Could not register dynamic data: {ex}")
    else:
        print(f"  [GraphBuilder] Unique accounts: 0")
        print(f"  [GraphBuilder] Unique counterparties: 0")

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

    print("  [GraphBuilder] Building directed graph (account -> counterparty) ...")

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
