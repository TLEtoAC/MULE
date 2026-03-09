"""
bfs_chain_tracer.py — Bidirectional BFS Mule Chain Tracer
==========================================================
Pipeline:
    1. datasetgen.py  →  synthetic_mule_transactions.csv
    2. markov.py      →  markov_steady_states.csv
    3. bfs.py -  bfs_transaction_paths.csv, bfs_chain_summary.csv, bfs_evaluation.txt

Expected columns in synthetic_mule_transactions.csv:
    account_id    — account making or receiving the transaction
    counterparty  — the other party (C0001 to C5000)
    direction     — "in" or "out"
    amount        — transaction amount
    timestamp     — datetime string
    label         — "mule" or "normal"

Expected columns in markov_steady_states.csv:
    account_id    — account identifier
    label         — "mule" or "normal"
    pi_S1 to pi_S5 — steady-state probabilities per Markov state
    anomaly_score — 1 - pi_S1 (added by markov.py or recomputed here)

Outputs:
    bfs_transaction_paths.csv  — every edge in every chain, time-ordered,
                                 showing actual step-by-step money flow
    bfs_chain_summary.csv      — one row per chain with aggregate stats
    bfs_evaluation.txt         — precision / recall / F1 report
"""

import pandas as pd
import numpy as np
import networkx as nx
from collections import deque

# -------------------------------------------------------
# CONFIGURATION
# -------------------------------------------------------
TRANSACTIONS_CSV   = "synthetic_mule_transactions.csv"
MARKOV_OUTPUT_CSV  = "markov_steady_states.csv"
PATHS_OUTPUT_CSV   = "bfs_transaction_paths.csv"
SUMMARY_OUTPUT_CSV = "bfs_chain_summary.csv"
EVAL_OUTPUT_TXT    = "bfs_evaluation.txt"

BFS_SEED_PERCENTILE = 0.80   # top 20% anomaly score becomes mule seeds
MIN_CHAIN_SIZE      = 2      # discard chains smaller than this


# -------------------------------------------------------
# 1.  LOAD DATA
# -------------------------------------------------------
def load_data():
    print(f"[1/5] Loading transactions from '{TRANSACTIONS_CSV}' ...")
    df = pd.read_csv(TRANSACTIONS_CSV)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    print(f"      {len(df):,} transactions | {df['account_id'].nunique()} accounts")

    print(f"\n[2/5] Loading Markov scores from '{MARKOV_OUTPUT_CSV}' ...")
    markov_df = pd.read_csv(MARKOV_OUTPUT_CSV)

    if "anomaly_score" not in markov_df.columns:
        if "pi_S1" in markov_df.columns:
            markov_df["anomaly_score"] = 1 - markov_df["pi_S1"]
        else:
            raise ValueError("markov_steady_states.csv needs 'anomaly_score' or 'pi_S1'.")

    if "actual_mule" not in markov_df.columns:
        if "label" in markov_df.columns:
            markov_df["actual_mule"] = (markov_df["label"] == "mule").astype(int)
        else:
            markov_df["actual_mule"] = 0

    print(f"      {len(markov_df)} account records loaded")
    return df, markov_df


# -------------------------------------------------------
# 2.  BUILD DIRECTED GRAPH
#     Each edge stores full transaction detail so paths
#     can be reconstructed with timestamps and amounts.
# -------------------------------------------------------
def build_graph(df: pd.DataFrame) -> nx.DiGraph:
    """
    Directed graph: sender -> receiver

    Edge attributes stored per (src, dst) pair:
        total_amount  — cumulative amount sent src->dst
        tx_count      — number of individual transactions
        first_ts      — earliest transaction timestamp
        last_ts       — latest transaction timestamp

    direction == "out"  ->  edge: account_id -> counterparty
    direction == "in"   ->  edge: counterparty -> account_id
    """
    print("\n[3/5] Building directed transaction graph ...")

    G = nx.DiGraph()

    for _, row in df.iterrows():
        acc = row["account_id"]
        cp  = row["counterparty"]
        amt = row["amount"]
        ts  = row["timestamp"]

        src, dst = (acc, cp) if row["direction"] == "out" else (cp, acc)

        if G.has_edge(src, dst):
            G[src][dst]["total_amount"] += amt
            G[src][dst]["tx_count"]     += 1
            G[src][dst]["first_ts"] = min(G[src][dst]["first_ts"], ts)
            G[src][dst]["last_ts"]  = max(G[src][dst]["last_ts"],  ts)
        else:
            G.add_edge(src, dst,
                       total_amount=amt,
                       tx_count=1,
                       first_ts=ts,
                       last_ts=ts)

    print(f"      Nodes : {G.number_of_nodes():,}")
    print(f"      Edges : {G.number_of_edges():,}")
    return G


# -------------------------------------------------------
# 3.  IDENTIFY SEED NODES
# -------------------------------------------------------
def identify_seeds(markov_df: pd.DataFrame):
    threshold = markov_df["anomaly_score"].quantile(BFS_SEED_PERCENTILE)
    seeds = set(markov_df[markov_df["anomaly_score"] >= threshold]["account_id"])
    print(f"\n      Threshold ({BFS_SEED_PERCENTILE*100:.0f}th pct): {threshold:.6f}")
    print(f"      Seed nodes: {len(seeds)}")
    return seeds, threshold


# -------------------------------------------------------
# 4.  BIDIRECTIONAL BFS
# -------------------------------------------------------
def bidirectional_bfs(G: nx.DiGraph, seed_mules: set) -> list:
    """
    For each unvisited seed mule node, expand BFS in both directions:
      - Forward  (successors):   who did this node send money TO?
      - Backward (predecessors): who sent money TO this node?

    Only seed mule neighbours trigger further expansion.
    Normal neighbours are collected into the chain but do not propagate BFS.

    Returns list of frozensets — each frozenset is one chain of account IDs.
    """
    visited_seeds = set()
    chains        = []

    for seed in seed_mules:
        if seed in visited_seeds:
            continue

        chain    = set()
        queue    = deque([seed])
        expanded = set()

        while queue:
            node = queue.popleft()
            if node in expanded:
                continue
            expanded.add(node)
            chain.add(node)

            for nbr in G.successors(node):
                chain.add(nbr)
                if nbr in seed_mules and nbr not in expanded:
                    queue.append(nbr)

            for nbr in G.predecessors(node):
                chain.add(nbr)
                if nbr in seed_mules and nbr not in expanded:
                    queue.append(nbr)

        if len(chain) >= MIN_CHAIN_SIZE:
            chains.append(frozenset(chain))
            visited_seeds.update(chain & seed_mules)

    return _merge_overlapping_chains(chains, seed_mules)


def _merge_overlapping_chains(chains, seed_mules):
    """Merge chains that share at least one seed mule node."""
    merged = True
    while merged:
        merged     = False
        new_chains = []
        used       = [False] * len(chains)
        for i, ci in enumerate(chains):
            if used[i]:
                continue
            current = set(ci)
            for j, cj in enumerate(chains):
                if i == j or used[j]:
                    continue
                if current & set(cj) & seed_mules:
                    current |= set(cj)
                    used[j]  = True
                    merged   = True
            new_chains.append(frozenset(current))
            used[i] = True
        chains = new_chains
    return chains


# -------------------------------------------------------
# 5.  EXTRACT TRANSACTION PATHS
#     This is the key step that converts node clusters
#     into actual money-flow trails with timestamps.
# -------------------------------------------------------
def extract_transaction_paths(
    chains: list,
    G: nx.DiGraph,
    seed_mules: set,
    markov_df: pd.DataFrame,
) -> tuple:
    """
    For every chain:
      1. Collect all graph edges where BOTH src and dst belong to the chain.
      2. Sort those edges by first transaction timestamp — this gives
         chronological money flow order.
      3. Assign each node a role based on its position in the flow:
            origin   — sends money but never receives within this chain
                       (upstream: criminal or external sender)
            relay    — both receives and sends within this chain
                       (the mule: money passes through)
            endpoint — receives money but never sends within this chain
                       (downstream: final recipient)
      4. Build a dominant flow string showing the main money path.

    The result is two DataFrames:
      paths_df   — one row per edge, showing each hop in the money trail
      summary_df — one row per chain with totals and the dominant path string
    """
    known_accounts = set(markov_df["account_id"])
    gt_mules       = set(markov_df[markov_df["actual_mule"] == 1]["account_id"])
    score_lookup   = markov_df.set_index("account_id")["anomaly_score"].to_dict()
    label_lookup   = (markov_df.set_index("account_id")["label"].to_dict()
                      if "label" in markov_df.columns else {})

    path_rows    = []
    summary_rows = []

    for chain_id, chain in enumerate(chains):
        chain_nodes = set(chain)

        # Gather edges internal to this chain, sorted chronologically
        edges_in_chain = []
        for src, dst, edata in G.edges(data=True):
            if src in chain_nodes and dst in chain_nodes:
                edges_in_chain.append((edata["first_ts"], src, dst, edata))
        edges_in_chain.sort(key=lambda x: x[0])

        if not edges_in_chain:
            continue

        # Determine role of each node in the flow
        senders   = {src for _, src, _, _ in edges_in_chain}
        receivers = {dst for _, _, dst, _ in edges_in_chain}

        def node_role(n):
            s = n in senders
            r = n in receivers
            if s and r:   return "relay"     # money passes through
            if s and not r: return "origin"  # money enters chain here
            if r and not s: return "endpoint"# money exits chain here
            return "isolated"

        # Build path rows — one per edge, in time order
        for step, (first_ts, src, dst, edata) in enumerate(edges_in_chain):
            time_gap_hrs = None
            if step > 0:
                prev_ts = edges_in_chain[step - 1][0]
                time_gap_hrs = round(
                    (first_ts - prev_ts).total_seconds() / 3600, 2
                )

            path_rows.append({
                "chain_id"        : chain_id,
                "step"            : step + 1,
                "flow_arrow"      : f"{src}  ->  {dst}",
                "src"             : src,
                "dst"             : dst,
                "src_role"        : node_role(src),
                "dst_role"        : node_role(dst),
                "src_is_seed_mule": src in seed_mules,
                "dst_is_seed_mule": dst in seed_mules,
                "src_gt_label"    : label_lookup.get(src, "external"),
                "dst_gt_label"    : label_lookup.get(dst, "external"),
                "src_anomaly"     : round(score_lookup.get(src, 0.0), 4),
                "dst_anomaly"     : round(score_lookup.get(dst, 0.0), 4),
                "total_amount"    : round(edata["total_amount"], 2),
                "tx_count"        : edata["tx_count"],
                "avg_amount"      : round(edata["total_amount"] / edata["tx_count"], 2),
                "first_tx_time"   : edata["first_ts"],
                "last_tx_time"    : edata["last_ts"],
                "hours_since_prev_step": time_gap_hrs,
            })

        # Chain-level summary
        total_flow    = sum(e["total_amount"] for _, _, _, e in edges_in_chain)
        total_txns    = sum(e["tx_count"]     for _, _, _, e in edges_in_chain)
        time_span_hrs = (
            (edges_in_chain[-1][0] - edges_in_chain[0][0]).total_seconds() / 3600
            if len(edges_in_chain) > 1 else 0
        )

        summary_rows.append({
            "chain_id"          : chain_id,
            "total_nodes"       : len(chain_nodes),
            "internal_nodes"    : len(chain_nodes & known_accounts),
            "external_nodes"    : len(chain_nodes - known_accounts),
            "seed_mule_nodes"   : len(chain_nodes & seed_mules),
            "gt_mule_nodes"     : len(chain_nodes & gt_mules),
            "flow_edges"        : len(edges_in_chain),
            "total_flow_amount" : round(total_flow, 2),
            "total_tx_count"    : total_txns,
            "chain_start_time"  : edges_in_chain[0][0],
            "chain_end_time"    : edges_in_chain[-1][0],
            "time_span_hours"   : round(time_span_hrs, 2),
            "dominant_flow"     : _build_flow_string(edges_in_chain, node_role),
        })

    paths_df   = pd.DataFrame(path_rows)
    summary_df = pd.DataFrame(summary_rows)
    return paths_df, summary_df


def _build_flow_string(edges_in_chain: list, node_role_fn) -> str:
    """
    Build a human-readable string of the dominant money path.
    Starts from origin node(s) and follows the highest-amount
    outgoing edge at each step.
    Example output:  C1234  ->  A750  ->  A812  ->  C5678
    """
    if not edges_in_chain:
        return ""

    senders   = {src for _, src, _, _ in edges_in_chain}
    receivers = {dst for _, _, dst, _ in edges_in_chain}
    origins   = senders - receivers
    if not origins:
        origins = {edges_in_chain[0][1]}

    # Adjacency: node -> list of (amount, neighbour)
    adj = {}
    for _, src, dst, edata in edges_in_chain:
        adj.setdefault(src, []).append((edata["total_amount"], dst))

    start   = max(origins, key=lambda n: sum(a for a, _ in adj.get(n, [(0, None)])))
    path    = [start]
    visited = {start}
    current = start

    for _ in range(len(edges_in_chain)):
        if current not in adj:
            break
        candidates = [(a, d) for a, d in adj[current] if d not in visited]
        if not candidates:
            break
        _, nxt = max(candidates)
        path.append(nxt)
        visited.add(nxt)
        current = nxt

    return "  ->  ".join(path)


# -------------------------------------------------------
# 6.  EVALUATE & SAVE
# -------------------------------------------------------
def evaluate_and_save(chains, paths_df, summary_df, seed_mules, markov_df, seed_threshold):
    print(f"\n[5/5] Saving outputs and evaluating ...")

    gt_mules       = set(markov_df[markov_df["actual_mule"] == 1]["account_id"])
    known_accounts = set(markov_df["account_id"])
    total_accounts = len(known_accounts)

    def _metrics(flagged: set, label: str) -> dict:
        fi  = flagged & known_accounts
        TP  = len(fi & gt_mules)
        FP  = len(fi - gt_mules)
        FN  = len(gt_mules - fi)
        TN  = total_accounts - TP - FP - FN
        pre = TP / (TP + FP) if (TP + FP) else 0
        rec = TP / (TP + FN) if (TP + FN) else 0
        f1  = 2 * pre * rec / (pre + rec) if (pre + rec) else 0
        acc = (TP + TN) / total_accounts
        return dict(label=label, flagged=len(fi),
                    external=len(flagged) - len(fi),
                    TP=TP, FP=FP, FN=FN, TN=TN,
                    accuracy=acc, precision=pre, recall=rec, f1=f1)

    all_chain_nodes = set().union(*chains) if chains else set()
    m_seeds  = _metrics(seed_mules,                       "Markov seed nodes only")
    m_chains = _metrics(all_chain_nodes & known_accounts, "Internal accounts in BFS chains")

    # Save CSVs
    paths_df.to_csv(PATHS_OUTPUT_CSV, index=False)
    summary_df.to_csv(SUMMARY_OUTPUT_CSV, index=False)
    print(f"      Transaction paths -> '{PATHS_OUTPUT_CSV}'")
    print(f"      Chain summary     -> '{SUMMARY_OUTPUT_CSV}'")

    # Print sample chains
    print("\n" + "=" * 70)
    print("  SAMPLE TRANSACTION CHAINS  (top 5 by total flow amount)")
    print("=" * 70)

    top_chains = summary_df.nlargest(5, "total_flow_amount")
    for _, crow in top_chains.iterrows():
        cid = int(crow["chain_id"])
        print(f"\n  Chain {cid}")
        print(f"    Dominant flow : {crow['dominant_flow']}")
        print(f"    Total amount  : {crow['total_flow_amount']:>12,.2f}")
        print(f"    Transactions  : {int(crow['total_tx_count'])}")
        print(f"    Time span     : {crow['time_span_hours']:.1f} hrs  "
              f"({crow['chain_start_time']} to {crow['chain_end_time']})")
        print(f"    Nodes         : {int(crow['total_nodes'])} total  |  "
              f"seed mules: {int(crow['seed_mule_nodes'])}  |  "
              f"gt mules: {int(crow['gt_mule_nodes'])}")
        print(f"    Step-by-step money flow:")
        print(f"    {'Step':>4}  {'From':<10}  {'Role':<9}  "
              f"{'To':<10}  {'Role':<9}  "
              f"{'Amount':>12}  {'Txns':>5}  {'First Seen':<18}  {'Gap(hrs)'}")
        print(f"    {'-'*100}")

        cpath = paths_df[paths_df["chain_id"] == cid].sort_values("step")
        for _, prow in cpath.iterrows():
            gap = f"{prow['hours_since_prev_step']:.1f}" \
                  if prow["hours_since_prev_step"] is not None else "  -"
            print(f"    {int(prow['step']):>4}  "
                  f"{prow['src']:<10}  {prow['src_role']:<9}  "
                  f"{prow['dst']:<10}  {prow['dst_role']:<9}  "
                  f"{prow['total_amount']:>12,.2f}  "
                  f"{int(prow['tx_count']):>5}  "
                  f"{str(prow['first_tx_time']):<18}  "
                  f"{gap}")

    # Evaluation report
    lines = []
    lines.append("\n" + "=" * 65)
    lines.append("  BFS CHAIN TRACER — EVALUATION REPORT")
    lines.append("=" * 65)
    lines.append(f"  Transactions file  : {TRANSACTIONS_CSV}")
    lines.append(f"  Markov file        : {MARKOV_OUTPUT_CSV}")
    lines.append(f"  Seed percentile    : {BFS_SEED_PERCENTILE*100:.0f}th")
    lines.append(f"  Seed threshold     : {seed_threshold:.6f}")
    lines.append(f"  Total accounts     : {total_accounts}")
    lines.append(f"  Ground-truth mules : {len(gt_mules)}")
    lines.append(f"  Candidate chains   : {len(chains)}")

    if chains:
        sizes = [len(c) for c in chains]
        lines.append(f"  Chain sizes        : min={min(sizes)}  max={max(sizes)}  avg={np.mean(sizes):.1f}")

    lines.append("")
    for m in [m_seeds, m_chains]:
        lines.append(f"  [{m['label']}]")
        lines.append(f"    Flagged   : {m['flagged']}  (external nodes dropped: {m['external']})")
        lines.append(f"    TP={m['TP']}  FP={m['FP']}  FN={m['FN']}  TN={m['TN']}")
        lines.append(f"    Accuracy  : {m['accuracy']:.4f}")
        lines.append(f"    Precision : {m['precision']:.4f}")
        lines.append(f"    Recall    : {m['recall']:.4f}")
        lines.append(f"    F1 Score  : {m['f1']:.4f}")
        lines.append("")

    lines.append("  Confusion Matrix (Markov seeds vs ground truth):")
    lines.append(f"                   Pred: Normal   Pred: Mule")
    lines.append(f"  Actual: Normal      {m_seeds['TN']:^10}     {m_seeds['FP']:^10}")
    lines.append(f"  Actual: Mule        {m_seeds['FN']:^10}     {m_seeds['TP']:^10}")
    lines.append("=" * 65)

    report = "\n".join(lines)
    print(report)
    with open(EVAL_OUTPUT_TXT, "w") as f:
        f.write(report)
    print(f"\n  Evaluation report -> '{EVAL_OUTPUT_TXT}'")


# -------------------------------------------------------
# MAIN
# -------------------------------------------------------
def main():
    print("=" * 65)
    print("  Bidirectional BFS Mule Chain Tracer")
    print("=" * 65)

    df, markov_df = load_data()
    G             = build_graph(df)
    seed_mules, seed_threshold = identify_seeds(markov_df)

    print("\n[4/5] Running bidirectional BFS ...")
    chains = bidirectional_bfs(G, seed_mules)
    print(f"      Chains after merging : {len(chains)}")

    print("      Extracting transaction paths ...")
    paths_df, summary_df = extract_transaction_paths(chains, G, seed_mules, markov_df)
    print(f"      Path edges extracted : {len(paths_df):,}")

    evaluate_and_save(chains, paths_df, summary_df, seed_mules, markov_df, seed_threshold)

    print("\nDone.")


if __name__ == "__main__":
    main()