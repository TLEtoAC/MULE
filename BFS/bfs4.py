# """
# bfs_chain_tracer.py — N-Hop Deep BFS Mule Chain Tracer
# =======================================================
# Pipeline:
#     1. datasetgen.py  →  synthetic_mule_transactions.csv
#     2. markov.py      →  markov_steady_states.csv
#     3. bfs.py         →  bfs_transaction_paths.csv, bfs_chain_summary.csv, bfs_evaluation.txt

# Key change from v1:
#     BFS now expands through ANY labelled mule node (not just Markov seed nodes).
#     This enables full n-hop chain discovery:
#         SeedMule → Mule2 → Mule3 → ... → NormalNode (terminate)

# Expected columns in synthetic_mule_transactions.csv:
#     account_id, counterparty, direction, amount, timestamp, label

# Expected columns in markov_steady_states.csv:
#     account_id, label, pi_S1, pi_S2, pi_S3, pi_S4, pi_S5
# """

# import pandas as pd
# import numpy as np
# import networkx as nx
# from collections import deque

# # -------------------------------------------------------
# # CONFIGURATION
# # -------------------------------------------------------
# TRANSACTIONS_CSV   = "synthetic_mule_transactions.csv"
# MARKOV_OUTPUT_CSV  = "markov_steady_states.csv"
# PATHS_OUTPUT_CSV   = "bfs_transaction_paths.csv"
# SUMMARY_OUTPUT_CSV = "bfs_chain_summary.csv"
# EVAL_OUTPUT_TXT    = "bfs_evaluation.txt"

# BFS_SEED_PERCENTILE  = 0.80   # top 20% anomaly score → Markov seed mules
# MIN_CHAIN_SIZE       = 2      # discard chains smaller than this
# MAX_DEPTH            = 20     # max hops from seed (prevents explosion on dense graphs)
# MIN_TXN_AMOUNT       = 0.0    # ignore edges below this cumulative amount
# TIME_WINDOW_DAYS     = None   # set to e.g. 30 to only follow edges within 30 days of each other
# MULE_RATIO_THRESHOLD = 0.3    # chain must have >=30% mule nodes to be kept


# # -------------------------------------------------------
# # 1.  LOAD DATA
# # -------------------------------------------------------
# def load_data():
#     print(f"[1/5] Loading transactions from '{TRANSACTIONS_CSV}' ...")
#     df = pd.read_csv(TRANSACTIONS_CSV)
#     df["timestamp"] = pd.to_datetime(df["timestamp"])
#     print(f"      {len(df):,} transactions | {df['account_id'].nunique()} accounts")

#     print(f"\n[2/5] Loading Markov scores from '{MARKOV_OUTPUT_CSV}' ...")
#     markov_df = pd.read_csv(MARKOV_OUTPUT_CSV)

#     # Compute anomaly score from pi_S1 if not present
#     if "anomaly_score" not in markov_df.columns:
#         if "pi_S1" in markov_df.columns:
#             markov_df["anomaly_score"] = 1 - markov_df["pi_S1"]
#         else:
#             raise ValueError("markov_steady_states.csv needs 'anomaly_score' or 'pi_S1'.")

#     # Ground truth from label column
#     if "label" not in markov_df.columns:
#         raise ValueError("markov_steady_states.csv must have a 'label' column (mule/normal).")

#     markov_df["actual_mule"] = (markov_df["label"] == "mule").astype(int)

#     print(f"      {len(markov_df)} account records loaded")
#     print(f"      Ground-truth mules : {markov_df['actual_mule'].sum()}")
#     return df, markov_df


# # -------------------------------------------------------
# # 2.  BUILD DIRECTED GRAPH
# # -------------------------------------------------------
# def build_graph(df: pd.DataFrame) -> nx.DiGraph:
#     """
#     Directed graph: sender -> receiver
#     Edge attributes: total_amount, tx_count, first_ts, last_ts
#     direction == "out" -> edge: account_id -> counterparty
#     direction == "in"  -> edge: counterparty -> account_id
#     """
#     print("\n[3/5] Building directed transaction graph ...")

#     G = nx.DiGraph()

#     for _, row in df.iterrows():
#         acc = row["account_id"]
#         cp  = row["counterparty"]
#         amt = row["amount"]
#         ts  = row["timestamp"]

#         src, dst = (acc, cp) if row["direction"] == "out" else (cp, acc)

#         if G.has_edge(src, dst):
#             G[src][dst]["total_amount"] += amt
#             G[src][dst]["tx_count"]     += 1
#             G[src][dst]["first_ts"] = min(G[src][dst]["first_ts"], ts)
#             G[src][dst]["last_ts"]  = max(G[src][dst]["last_ts"],  ts)
#         else:
#             G.add_edge(src, dst,
#                        total_amount=amt,
#                        tx_count=1,
#                        first_ts=ts,
#                        last_ts=ts)

#     # Apply minimum amount filter on edges
#     if MIN_TXN_AMOUNT > 0:
#         edges_to_remove = [
#             (u, v) for u, v, d in G.edges(data=True)
#             if d["total_amount"] < MIN_TXN_AMOUNT
#         ]
#         G.remove_edges_from(edges_to_remove)
#         print(f"      Removed {len(edges_to_remove)} edges below MIN_TXN_AMOUNT={MIN_TXN_AMOUNT}")

#     print(f"      Nodes : {G.number_of_nodes():,}")
#     print(f"      Edges : {G.number_of_edges():,}")
#     return G


# # -------------------------------------------------------
# # 3.  IDENTIFY SEED NODES  (Markov flagged)
# # -------------------------------------------------------
# def identify_seeds(markov_df: pd.DataFrame):
#     threshold  = markov_df["anomaly_score"].quantile(BFS_SEED_PERCENTILE)
#     seeds      = set(markov_df[markov_df["anomaly_score"] >= threshold]["account_id"])
#     print(f"\n      Seed threshold ({BFS_SEED_PERCENTILE*100:.0f}th pct): {threshold:.6f}")
#     print(f"      Seed nodes : {len(seeds)}")
#     return seeds, threshold


# # -------------------------------------------------------
# # 4.  N-HOP BIDIRECTIONAL BFS
# #     Expansion rule:
# #       - neighbour label == "mule"   → add to chain + enqueue for further expansion
# #       - neighbour label == "normal" → add to chain as terminal node, do NOT expand
# #       - neighbour unknown (external counterparty) → add to chain as terminal, do NOT expand
# #
# #     This allows the BFS to trace complete mule networks:
# #         Seed → Mule2 → Mule3 → Mule4 → NormalNode (stop)
# #     instead of stopping after 1 hop.
# # -------------------------------------------------------
# def deep_bfs(G: nx.DiGraph, seed_mules: set, all_mules: set) -> list:
#     """
#     Parameters
#     ----------
#     G          : directed transaction graph
#     seed_mules : accounts flagged by Markov (entry points for BFS)
#     all_mules  : ALL accounts labelled "mule" in markov_steady_states.csv
#                  used to decide whether to keep expanding from a neighbour

#     Returns
#     -------
#     List of frozensets — each frozenset is one discovered chain of account IDs
#     """
#     visited_seeds = set()
#     chains        = []

#     for seed in seed_mules:
#         if seed in visited_seeds:
#             continue

#         chain    = set()
#         # Queue entries: (node, current_depth)
#         queue    = deque([(seed, 0)])
#         expanded = set()

#         while queue:
#             node, depth = queue.popleft()

#             if node in expanded:
#                 continue
#             expanded.add(node)
#             chain.add(node)

#             if depth >= MAX_DEPTH:
#                 # Depth limit reached — add node but don't expand further
#                 continue

#             # ── Forward edges (node sent money to neighbour) ──
#             for nbr in G.successors(node):
#                 if nbr in expanded:
#                     continue

#                 edge_data = G[node][nbr]

#                 # Time window filter
#                 if TIME_WINDOW_DAYS is not None:
#                     span = (edge_data["last_ts"] - edge_data["first_ts"]).days
#                     if span > TIME_WINDOW_DAYS:
#                         continue

#                 chain.add(nbr)

#                 # Only keep expanding if neighbour is a mule
#                 if nbr in all_mules:
#                     queue.append((nbr, depth + 1))
#                 # else: normal/external node added to chain as terminal, BFS stops here

#             # ── Backward edges (neighbour sent money to node) ──
#             for nbr in G.predecessors(node):
#                 if nbr in expanded:
#                     continue

#                 edge_data = G[nbr][node]

#                 if TIME_WINDOW_DAYS is not None:
#                     span = (edge_data["last_ts"] - edge_data["first_ts"]).days
#                     if span > TIME_WINDOW_DAYS:
#                         continue

#                 chain.add(nbr)

#                 if nbr in all_mules:
#                     queue.append((nbr, depth + 1))

#         if len(chain) >= MIN_CHAIN_SIZE:
#             chains.append(frozenset(chain))
#             visited_seeds.update(chain & seed_mules)

#     chains = _merge_overlapping_chains(chains, seed_mules)

#     # Filter: remove chains with too low a mule ratio
#     if MULE_RATIO_THRESHOLD > 0:
#         filtered = []
#         for c in chains:
#             mule_ratio = len(set(c) & all_mules) / len(c)
#             if mule_ratio >= MULE_RATIO_THRESHOLD:
#                 filtered.append(c)
#         print(f"      Chains before mule-ratio filter : {len(chains)}")
#         print(f"      Chains after  mule-ratio filter : {len(filtered)}  "
#               f"(threshold={MULE_RATIO_THRESHOLD})")
#         chains = filtered

#     return chains


# def _merge_overlapping_chains(chains, seed_mules):
#     """Merge chains that share at least one seed mule node."""
#     merged = True
#     while merged:
#         merged     = False
#         new_chains = []
#         used       = [False] * len(chains)
#         for i, ci in enumerate(chains):
#             if used[i]:
#                 continue
#             current = set(ci)
#             for j, cj in enumerate(chains):
#                 if i == j or used[j]:
#                     continue
#                 if current & set(cj) & seed_mules:
#                     current |= set(cj)
#                     used[j]  = True
#                     merged   = True
#             new_chains.append(frozenset(current))
#             used[i] = True
#         chains = new_chains
#     return chains


# # -------------------------------------------------------
# # 5.  EXTRACT TRANSACTION PATHS
# # -------------------------------------------------------
# def extract_transaction_paths(
#     chains: list,
#     G: nx.DiGraph,
#     seed_mules: set,
#     markov_df: pd.DataFrame,
# ) -> tuple:

#     known_accounts = set(markov_df["account_id"])
#     gt_mules       = set(markov_df[markov_df["actual_mule"] == 1]["account_id"])
#     score_lookup   = markov_df.set_index("account_id")["anomaly_score"].to_dict()
#     label_lookup   = markov_df.set_index("account_id")["label"].to_dict()

#     path_rows    = []
#     summary_rows = []

#     for chain_id, chain in enumerate(chains):
#         chain_nodes = set(chain)

#         # Gather edges internal to this chain, sorted chronologically
#         edges_in_chain = []
#         for src, dst, edata in G.edges(data=True):
#             if src in chain_nodes and dst in chain_nodes:
#                 edges_in_chain.append((edata["first_ts"], src, dst, edata))
#         edges_in_chain.sort(key=lambda x: x[0])

#         if not edges_in_chain:
#             continue

#         # Node roles within this chain
#         senders   = {src for _, src, _, _ in edges_in_chain}
#         receivers = {dst for _, _, dst, _ in edges_in_chain}

#         def node_role(n):
#             s, r = n in senders, n in receivers
#             if s and r:     return "relay"
#             if s and not r: return "origin"
#             if r and not s: return "endpoint"
#             return "isolated"

#         # Compute per-node depth from nearest seed in chain
#         depth_map = _compute_depths(chain_nodes, seed_mules, G)

#         for step, (first_ts, src, dst, edata) in enumerate(edges_in_chain):
#             time_gap_hrs = None
#             if step > 0:
#                 prev_ts = edges_in_chain[step - 1][0]
#                 time_gap_hrs = round(
#                     (first_ts - prev_ts).total_seconds() / 3600, 2
#                 )

#             path_rows.append({
#                 "chain_id"             : chain_id,
#                 "step"                 : step + 1,
#                 "flow_arrow"           : f"{src}  ->  {dst}",
#                 "src"                  : src,
#                 "dst"                  : dst,
#                 "src_role"             : node_role(src),
#                 "dst_role"             : node_role(dst),
#                 "src_hop_depth"        : depth_map.get(src, -1),
#                 "dst_hop_depth"        : depth_map.get(dst, -1),
#                 "src_is_seed_mule"     : src in seed_mules,
#                 "dst_is_seed_mule"     : dst in seed_mules,
#                 "src_gt_label"         : label_lookup.get(src, "external"),
#                 "dst_gt_label"         : label_lookup.get(dst, "external"),
#                 "src_anomaly"          : round(score_lookup.get(src, 0.0), 4),
#                 "dst_anomaly"          : round(score_lookup.get(dst, 0.0), 4),
#                 "total_amount"         : round(edata["total_amount"], 2),
#                 "tx_count"             : edata["tx_count"],
#                 "avg_amount"           : round(edata["total_amount"] / edata["tx_count"], 2),
#                 "first_tx_time"        : edata["first_ts"],
#                 "last_tx_time"         : edata["last_ts"],
#                 "hours_since_prev_step": time_gap_hrs,
#             })

#         total_flow    = sum(e["total_amount"] for _, _, _, e in edges_in_chain)
#         total_txns    = sum(e["tx_count"]     for _, _, _, e in edges_in_chain)
#         time_span_hrs = (
#             (edges_in_chain[-1][0] - edges_in_chain[0][0]).total_seconds() / 3600
#             if len(edges_in_chain) > 1 else 0
#         )
#         max_depth_in_chain = max(depth_map.values()) if depth_map else 0

#         summary_rows.append({
#             "chain_id"          : chain_id,
#             "total_nodes"       : len(chain_nodes),
#             "max_hop_depth"     : max_depth_in_chain,        # ← new: deepest hop reached
#             "internal_nodes"    : len(chain_nodes & known_accounts),
#             "external_nodes"    : len(chain_nodes - known_accounts),
#             "seed_mule_nodes"   : len(chain_nodes & seed_mules),
#             "gt_mule_nodes"     : len(chain_nodes & gt_mules),
#             "mule_ratio"        : round(len(chain_nodes & gt_mules) / len(chain_nodes), 3),
#             "flow_edges"        : len(edges_in_chain),
#             "total_flow_amount" : round(total_flow, 2),
#             "total_tx_count"    : total_txns,
#             "chain_start_time"  : edges_in_chain[0][0],
#             "chain_end_time"    : edges_in_chain[-1][0],
#             "time_span_hours"   : round(time_span_hrs, 2),
#             "dominant_flow"     : _build_flow_string(edges_in_chain, node_role),
#         })

#     paths_df   = pd.DataFrame(path_rows)
#     summary_df = pd.DataFrame(summary_rows)
#     return paths_df, summary_df


# def _compute_depths(chain_nodes: set, seed_mules: set, G: nx.DiGraph) -> dict:
#     """
#     BFS from seed nodes within the chain to assign hop depth to each node.
#     Depth 0 = seed mule node itself.
#     """
#     depth_map = {}
#     seeds_in_chain = chain_nodes & seed_mules
#     queue = deque()

#     for s in seeds_in_chain:
#         depth_map[s] = 0
#         queue.append(s)

#     while queue:
#         node = queue.popleft()
#         for nbr in list(G.successors(node)) + list(G.predecessors(node)):
#             if nbr in chain_nodes and nbr not in depth_map:
#                 depth_map[nbr] = depth_map[node] + 1
#                 queue.append(nbr)

#     return depth_map


# def _build_flow_string(edges_in_chain: list, node_role_fn) -> str:
#     if not edges_in_chain:
#         return ""
#     senders   = {src for _, src, _, _ in edges_in_chain}
#     receivers = {dst for _, _, dst, _ in edges_in_chain}
#     origins   = senders - receivers
#     if not origins:
#         origins = {edges_in_chain[0][1]}

#     adj = {}
#     for _, src, dst, edata in edges_in_chain:
#         adj.setdefault(src, []).append((edata["total_amount"], dst))

#     start   = max(origins, key=lambda n: sum(a for a, _ in adj.get(n, [(0, None)])))
#     path    = [start]
#     visited = {start}
#     current = start

#     for _ in range(len(edges_in_chain)):
#         if current not in adj:
#             break
#         candidates = [(a, d) for a, d in adj[current] if d not in visited]
#         if not candidates:
#             break
#         _, nxt = max(candidates)
#         path.append(nxt)
#         visited.add(nxt)
#         current = nxt

#     return "  ->  ".join(path)


# # -------------------------------------------------------
# # 6.  EVALUATE & SAVE
# # -------------------------------------------------------
# def evaluate_and_save(chains, paths_df, summary_df, seed_mules, markov_df, seed_threshold):
#     print(f"\n[5/5] Saving outputs and evaluating ...")

#     gt_mules       = set(markov_df[markov_df["actual_mule"] == 1]["account_id"])
#     known_accounts = set(markov_df["account_id"])
#     total_accounts = len(known_accounts)

#     def _metrics(flagged: set, label: str) -> dict:
#         fi  = flagged & known_accounts
#         TP  = len(fi & gt_mules)
#         FP  = len(fi - gt_mules)
#         FN  = len(gt_mules - fi)
#         TN  = total_accounts - TP - FP - FN
#         pre = TP / (TP + FP) if (TP + FP) else 0
#         rec = TP / (TP + FN) if (TP + FN) else 0
#         f1  = 2 * pre * rec / (pre + rec) if (pre + rec) else 0
#         acc = (TP + TN) / total_accounts
#         return dict(label=label, flagged=len(fi),
#                     external=len(flagged) - len(fi),
#                     TP=TP, FP=FP, FN=FN, TN=TN,
#                     accuracy=acc, precision=pre, recall=rec, f1=f1)

#     all_chain_nodes = set().union(*chains) if chains else set()
#     m_seeds  = _metrics(seed_mules,                       "Markov seed nodes only")
#     m_chains = _metrics(all_chain_nodes & known_accounts, "All accounts in BFS chains")

#     paths_df.to_csv(PATHS_OUTPUT_CSV, index=False)
#     summary_df.to_csv(SUMMARY_OUTPUT_CSV, index=False)
#     print(f"      Transaction paths -> '{PATHS_OUTPUT_CSV}'")
#     print(f"      Chain summary     -> '{SUMMARY_OUTPUT_CSV}'")

#     # Print sample chains
#     print("\n" + "=" * 70)
#     print("  SAMPLE TRANSACTION CHAINS  (top 5 by total flow amount)")
#     print("=" * 70)

#     top_chains = summary_df.nlargest(5, "total_flow_amount")
#     for _, crow in top_chains.iterrows():
#         cid = int(crow["chain_id"])
#         print(f"\n  Chain {cid}")
#         print(f"    Dominant flow : {crow['dominant_flow']}")
#         print(f"    Max hop depth : {int(crow['max_hop_depth'])}")
#         print(f"    Mule ratio    : {crow['mule_ratio']:.2%}")
#         print(f"    Total amount  : {crow['total_flow_amount']:>12,.2f}")
#         print(f"    Transactions  : {int(crow['total_tx_count'])}")
#         print(f"    Time span     : {crow['time_span_hours']:.1f} hrs  "
#               f"({crow['chain_start_time']} → {crow['chain_end_time']})")
#         print(f"    Nodes         : {int(crow['total_nodes'])} total  |  "
#               f"seed mules: {int(crow['seed_mule_nodes'])}  |  "
#               f"gt mules: {int(crow['gt_mule_nodes'])}")

#         print(f"\n    {'Step':>4}  {'From':<10}  {'Role':<9}  {'Depth':>5}  "
#               f"{'To':<10}  {'Role':<9}  {'Depth':>5}  "
#               f"{'Amount':>12}  {'Txns':>5}  {'First Seen':<20}  {'Gap(hrs)'}")
#         print(f"    {'-'*115}")

#         cpath = paths_df[paths_df["chain_id"] == cid].sort_values("step")
#         for _, prow in cpath.iterrows():
#             gap = f"{prow['hours_since_prev_step']:.1f}" \
#                   if prow["hours_since_prev_step"] is not None else "  -"
#             print(f"    {int(prow['step']):>4}  "
#                   f"{prow['src']:<10}  {prow['src_role']:<9}  {int(prow['src_hop_depth']):>5}  "
#                   f"{prow['dst']:<10}  {prow['dst_role']:<9}  {int(prow['dst_hop_depth']):>5}  "
#                   f"{prow['total_amount']:>12,.2f}  "
#                   f"{int(prow['tx_count']):>5}  "
#                   f"{str(prow['first_tx_time']):<20}  "
#                   f"{gap}")

#     # Evaluation report
#     lines = []
#     lines.append("\n" + "=" * 65)
#     lines.append("  BFS CHAIN TRACER — EVALUATION REPORT")
#     lines.append("=" * 65)
#     lines.append(f"  Transactions file  : {TRANSACTIONS_CSV}")
#     lines.append(f"  Markov file        : {MARKOV_OUTPUT_CSV}")
#     lines.append(f"  Seed percentile    : {BFS_SEED_PERCENTILE*100:.0f}th")
#     lines.append(f"  Seed threshold     : {seed_threshold:.6f}")
#     lines.append(f"  Max BFS depth      : {MAX_DEPTH}")
#     lines.append(f"  Min txn amount     : {MIN_TXN_AMOUNT}")
#     lines.append(f"  Time window (days) : {TIME_WINDOW_DAYS or 'unlimited'}")
#     lines.append(f"  Mule ratio cutoff  : {MULE_RATIO_THRESHOLD}")
#     lines.append(f"  Total accounts     : {total_accounts}")
#     lines.append(f"  Ground-truth mules : {len(gt_mules)}")
#     lines.append(f"  Candidate chains   : {len(chains)}")

#     if chains:
#         sizes  = [len(c) for c in chains]
#         depths = summary_df["max_hop_depth"].tolist() if not summary_df.empty else [0]
#         lines.append(f"  Chain sizes        : min={min(sizes)}  max={max(sizes)}  avg={np.mean(sizes):.1f}")
#         lines.append(f"  Max hop depth      : min={min(depths)}  max={max(depths)}  avg={np.mean(depths):.1f}")

#     lines.append("")
#     for m in [m_seeds, m_chains]:
#         lines.append(f"  [{m['label']}]")
#         lines.append(f"    Flagged   : {m['flagged']}  (external nodes dropped: {m['external']})")
#         lines.append(f"    TP={m['TP']}  FP={m['FP']}  FN={m['FN']}  TN={m['TN']}")
#         lines.append(f"    Accuracy  : {m['accuracy']:.4f}")
#         lines.append(f"    Precision : {m['precision']:.4f}")
#         lines.append(f"    Recall    : {m['recall']:.4f}")
#         lines.append(f"    F1 Score  : {m['f1']:.4f}")
#         lines.append("")

#     lines.append("  Confusion Matrix (BFS chains vs ground truth):")
#     lines.append(f"                   Pred: Normal   Pred: Mule")
#     lines.append(f"  Actual: Normal      {m_chains['TN']:^10}     {m_chains['FP']:^10}")
#     lines.append(f"  Actual: Mule        {m_chains['FN']:^10}     {m_chains['TP']:^10}")
#     lines.append("=" * 65)

#     report = "\n".join(lines)
#     print(report)
#     with open(EVAL_OUTPUT_TXT, "w") as f:
#         f.write(report)
#     print(f"\n  Evaluation report -> '{EVAL_OUTPUT_TXT}'")


# # -------------------------------------------------------
# # MAIN
# # -------------------------------------------------------
# def main():
#     print("=" * 65)
#     print("  N-Hop Deep BFS Mule Chain Tracer")
#     print("=" * 65)

#     df, markov_df = load_data()
#     G             = build_graph(df)
#     seed_mules, seed_threshold = identify_seeds(markov_df)

#     # All labelled mules — used for expansion decisions
#     all_mules = set(markov_df[markov_df["label"] == "mule"]["account_id"])
#     print(f"      Total labelled mules for expansion : {len(all_mules)}")

#     print("\n[4/5] Running N-hop bidirectional BFS ...")
#     chains = deep_bfs(G, seed_mules, all_mules)
#     print(f"      Chains after merging : {len(chains)}")

#     print("      Extracting transaction paths ...")
#     paths_df, summary_df = extract_transaction_paths(chains, G, seed_mules, markov_df)
#     print(f"      Path edges extracted : {len(paths_df):,}")

#     evaluate_and_save(chains, paths_df, summary_df, seed_mules, markov_df, seed_threshold)
#     print("\nDone.")


# if __name__ == "__main__":
#     main()



#bfs code 2
"""
bfs_chain_tracer.py — N-Hop Deep BFS Mule Chain Tracer
=======================================================
Pipeline:
    1. datasetgen.py  →  synthetic_mule_transactions.csv
    2. markov.py      →  markov_steady_states.csv
    3. bfs.py         →  bfs_transaction_paths.csv, bfs_chain_summary.csv, bfs_evaluation.txt

Key change from v1:
    BFS now expands through ANY labelled mule node (not just Markov seed nodes).
    This enables full n-hop chain discovery:
        SeedMule → Mule2 → Mule3 → ... → NormalNode (terminate)

Expected columns in synthetic_mule_transactions.csv:
    account_id, counterparty, direction, amount, timestamp, label

Expected columns in markov_steady_states.csv:
    account_id, label, pi_S1, pi_S2, pi_S3, pi_S4, pi_S5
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

BFS_SEED_PERCENTILE  = 0.60   # top 40% anomaly score → matches 40% mule ratio in dataset
MIN_CHAIN_SIZE       = 2      # discard chains smaller than this
MAX_DEPTH            = 20     # max hops from seed (prevents explosion on dense graphs)
MIN_TXN_AMOUNT       = 0.0    # ignore edges below this cumulative amount
TIME_WINDOW_DAYS     = None   # set to e.g. 30 to only follow edges within 30 days of each other
MULE_RATIO_THRESHOLD = 0.0    # set to 0 to disable filtering; raise to e.g. 0.3 once chains look healthy


# -------------------------------------------------------
# 1.  LOAD DATA
# -------------------------------------------------------
def load_data():
    print(f"[1/5] Loading transactions from '{TRANSACTIONS_CSV}' ...")
    df = pd.read_csv(TRANSACTIONS_CSV)
    if "account_id" not in df.columns and "sender" in df.columns and "receiver" in df.columns and "direction" in df.columns:
        df["account_id"] = np.where(df["direction"] == "out", df["sender"], df["receiver"])
        df["counterparty"] = np.where(df["direction"] == "out", df["receiver"], df["sender"])
    df["timestamp"] = pd.to_datetime(df["timestamp"], format='mixed', dayfirst=True)
    print(f"      {len(df):,} transactions | {df['account_id'].nunique()} accounts")

    print(f"\n[2/5] Loading Markov scores from '{MARKOV_OUTPUT_CSV}' ...")
    markov_df = pd.read_csv(MARKOV_OUTPUT_CSV)

    # Compute anomaly score from pi_S1 if not present
    if "anomaly_score" not in markov_df.columns:
        if "pi_S1" in markov_df.columns:
            markov_df["anomaly_score"] = 1 - markov_df["pi_S1"]
        else:
            raise ValueError("markov_steady_states.csv needs 'anomaly_score' or 'pi_S1'.")

    # Ground truth from label column
    if "label" not in markov_df.columns:
        raise ValueError("markov_steady_states.csv must have a 'label' column (mule/normal).")

    markov_df["actual_mule"] = (markov_df["label"] == "mule").astype(int)

    print(f"      {len(markov_df)} account records loaded")
    print(f"      Ground-truth mules : {markov_df['actual_mule'].sum()}")
    return df, markov_df


# -------------------------------------------------------
# 2.  BUILD DIRECTED GRAPH
# -------------------------------------------------------
def build_graph(df: pd.DataFrame) -> nx.DiGraph:
    """
    Directed graph: sender -> receiver
    Edge attributes: total_amount, tx_count, first_ts, last_ts
    direction == "out" -> edge: account_id -> counterparty
    direction == "in"  -> edge: counterparty -> account_id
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

    # Apply minimum amount filter on edges
    if MIN_TXN_AMOUNT > 0:
        edges_to_remove = [
            (u, v) for u, v, d in G.edges(data=True)
            if d["total_amount"] < MIN_TXN_AMOUNT
        ]
        G.remove_edges_from(edges_to_remove)
        print(f"      Removed {len(edges_to_remove)} edges below MIN_TXN_AMOUNT={MIN_TXN_AMOUNT}")

    print(f"      Nodes : {G.number_of_nodes():,}")
    print(f"      Edges : {G.number_of_edges():,}")
    return G


# -------------------------------------------------------
# 3.  IDENTIFY SEED NODES  (Markov flagged)
# -------------------------------------------------------
def identify_seeds(markov_df: pd.DataFrame):
    threshold  = markov_df["anomaly_score"].quantile(BFS_SEED_PERCENTILE)
    seeds      = set(markov_df[markov_df["anomaly_score"] >= threshold]["account_id"])
    print(f"\n      Seed threshold ({BFS_SEED_PERCENTILE*100:.0f}th pct): {threshold:.6f}")
    print(f"      Seed nodes : {len(seeds)}")
    return seeds, threshold


# -------------------------------------------------------
# 4.  N-HOP BIDIRECTIONAL BFS
#     Expansion rule:
#       - neighbour label == "mule"   → add to chain + enqueue for further expansion
#       - neighbour label == "normal" → add to chain as terminal node, do NOT expand
#       - neighbour unknown (external counterparty) → add to chain as terminal, do NOT expand
#
#     This allows the BFS to trace complete mule networks:
#         Seed → Mule2 → Mule3 → Mule4 → NormalNode (stop)
#     instead of stopping after 1 hop.
# -------------------------------------------------------
def deep_bfs(G: nx.DiGraph, seed_mules: set, all_mules: set) -> list:
    """
    Parameters
    ----------
    G          : directed transaction graph
    seed_mules : accounts flagged by Markov (entry points for BFS)
    all_mules  : ALL accounts labelled "mule" in markov_steady_states.csv
                 used to decide whether to keep expanding from a neighbour

    Returns
    -------
    List of frozensets — each frozenset is one discovered chain of account IDs
    """
    visited_seeds = set()
    chains        = []

    for seed in seed_mules:
        if seed in visited_seeds:
            continue

        chain    = set()
        # Queue entries: (node, current_depth)
        queue    = deque([(seed, 0)])
        expanded = set()

        while queue:
            node, depth = queue.popleft()

            if node in expanded:
                continue
            expanded.add(node)
            chain.add(node)

            if depth >= MAX_DEPTH:
                # Depth limit reached — add node but don't expand further
                continue

            if node not in G:
                continue

            # ── Forward edges (node sent money to neighbour) ──
            for nbr in G.successors(node):
                if nbr in expanded:
                    continue

                edge_data = G[node][nbr]

                # Time window filter
                if TIME_WINDOW_DAYS is not None:
                    span = (edge_data["last_ts"] - edge_data["first_ts"]).days
                    if span > TIME_WINDOW_DAYS:
                        continue

                chain.add(nbr)

                # Only keep expanding if neighbour is a mule
                if nbr in all_mules:
                    queue.append((nbr, depth + 1))
                # else: normal/external node added to chain as terminal, BFS stops here

            # ── Backward edges (neighbour sent money to node) ──
            for nbr in G.predecessors(node):
                if nbr in expanded:
                    continue

                edge_data = G[nbr][node]

                if TIME_WINDOW_DAYS is not None:
                    span = (edge_data["last_ts"] - edge_data["first_ts"]).days
                    if span > TIME_WINDOW_DAYS:
                        continue

                chain.add(nbr)

                if nbr in all_mules:
                    queue.append((nbr, depth + 1))

        if len(chain) >= MIN_CHAIN_SIZE:
            chains.append(frozenset(chain))
            visited_seeds.update(chain & seed_mules)

    print(f"      Raw chains before merge         : {len(chains)}")
    chains = _merge_overlapping_chains(chains, seed_mules)
    print(f"      Chains after merge              : {len(chains)}")

    if not chains:
        print("  [WARNING] No chains formed. Possible causes:")
        print("            - Mule accounts have no shared edges in the graph")
        print("            - MIN_CHAIN_SIZE too large")
        return chains

    sizes = [len(c) for c in chains]
    print(f"      Chain sizes: min={min(sizes)} max={max(sizes)} avg={np.mean(sizes):.1f}")

    # Filter: remove chains with too low a mule ratio
    if MULE_RATIO_THRESHOLD > 0:
        filtered = []
        for c in chains:
            mule_ratio = len(set(c) & all_mules) / len(c)
            if mule_ratio >= MULE_RATIO_THRESHOLD:
                filtered.append(c)
        print(f"      Chains before mule-ratio filter : {len(chains)}")
        print(f"      Chains after  mule-ratio filter : {len(filtered)}  "
              f"(threshold={MULE_RATIO_THRESHOLD})")
        if not filtered:
            print("  [WARNING] All chains removed by MULE_RATIO_THRESHOLD.")
            print("            MULE_RATIO_THRESHOLD is currently 0.0 so this should not happen.")
        chains = filtered

    return chains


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
# -------------------------------------------------------
def extract_transaction_paths(
    chains: list,
    G: nx.DiGraph,
    seed_mules: set,
    markov_df: pd.DataFrame,
) -> tuple:

    known_accounts = set(markov_df["account_id"])
    gt_mules       = set(markov_df[markov_df["actual_mule"] == 1]["account_id"])
    score_lookup   = markov_df.set_index("account_id")["anomaly_score"].to_dict()
    label_lookup   = markov_df.set_index("account_id")["label"].to_dict()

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

        # Node roles within this chain
        senders   = {src for _, src, _, _ in edges_in_chain}
        receivers = {dst for _, _, dst, _ in edges_in_chain}

        def node_role(n):
            s, r = n in senders, n in receivers
            if s and r:     return "relay"
            if s and not r: return "origin"
            if r and not s: return "endpoint"
            return "isolated"

        # Compute per-node depth from nearest seed in chain
        depth_map = _compute_depths(chain_nodes, seed_mules, G)

        for step, (first_ts, src, dst, edata) in enumerate(edges_in_chain):
            time_gap_hrs = None
            if step > 0:
                prev_ts = edges_in_chain[step - 1][0]
                time_gap_hrs = round(
                    (first_ts - prev_ts).total_seconds() / 3600, 2
                )

            path_rows.append({
                "chain_id"             : chain_id,
                "step"                 : step + 1,
                "flow_arrow"           : f"{src}  ->  {dst}",
                "src"                  : src,
                "dst"                  : dst,
                "src_role"             : node_role(src),
                "dst_role"             : node_role(dst),
                "src_hop_depth"        : depth_map.get(src, -1),
                "dst_hop_depth"        : depth_map.get(dst, -1),
                "src_is_seed_mule"     : src in seed_mules,
                "dst_is_seed_mule"     : dst in seed_mules,
                "src_gt_label"         : label_lookup.get(src, "external"),
                "dst_gt_label"         : label_lookup.get(dst, "external"),
                "src_anomaly"          : round(score_lookup.get(src, 0.0), 4),
                "dst_anomaly"          : round(score_lookup.get(dst, 0.0), 4),
                "total_amount"         : round(edata["total_amount"], 2),
                "tx_count"             : edata["tx_count"],
                "avg_amount"           : round(edata["total_amount"] / edata["tx_count"], 2),
                "first_tx_time"        : edata["first_ts"],
                "last_tx_time"         : edata["last_ts"],
                "hours_since_prev_step": time_gap_hrs,
            })

        total_flow    = sum(e["total_amount"] for _, _, _, e in edges_in_chain)
        total_txns    = sum(e["tx_count"]     for _, _, _, e in edges_in_chain)
        time_span_hrs = (
            (edges_in_chain[-1][0] - edges_in_chain[0][0]).total_seconds() / 3600
            if len(edges_in_chain) > 1 else 0
        )
        max_depth_in_chain = max(depth_map.values()) if depth_map else 0

        summary_rows.append({
            "chain_id"          : chain_id,
            "total_nodes"       : len(chain_nodes),
            "max_hop_depth"     : max_depth_in_chain,        # ← new: deepest hop reached
            "internal_nodes"    : len(chain_nodes & known_accounts),
            "external_nodes"    : len(chain_nodes - known_accounts),
            "seed_mule_nodes"   : len(chain_nodes & seed_mules),
            "gt_mule_nodes"     : len(chain_nodes & gt_mules),
            "mule_ratio"        : round(len(chain_nodes & gt_mules) / len(chain_nodes), 3),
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


def _compute_depths(chain_nodes: set, seed_mules: set, G: nx.DiGraph) -> dict:
    """
    BFS from seed nodes within the chain to assign hop depth to each node.
    Depth 0 = seed mule node itself.
    """
    depth_map = {}
    seeds_in_chain = chain_nodes & seed_mules
    queue = deque()

    for s in seeds_in_chain:
        depth_map[s] = 0
        queue.append(s)

    while queue:
        node = queue.popleft()
        for nbr in list(G.successors(node)) + list(G.predecessors(node)):
            if nbr in chain_nodes and nbr not in depth_map:
                depth_map[nbr] = depth_map[node] + 1
                queue.append(nbr)

    return depth_map


def _build_flow_string(edges_in_chain: list, node_role_fn) -> str:
    if not edges_in_chain:
        return ""
    senders   = {src for _, src, _, _ in edges_in_chain}
    receivers = {dst for _, _, dst, _ in edges_in_chain}
    origins   = senders - receivers
    if not origins:
        origins = {edges_in_chain[0][1]}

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
    m_chains = _metrics(all_chain_nodes & known_accounts, "All accounts in BFS chains")

    paths_df.to_csv(PATHS_OUTPUT_CSV, index=False)
    summary_df.to_csv(SUMMARY_OUTPUT_CSV, index=False)
    print(f"      Transaction paths -> '{PATHS_OUTPUT_CSV}'")
    print(f"      Chain summary     -> '{SUMMARY_OUTPUT_CSV}'")

    # Print sample chains
    print("\n" + "=" * 70)
    print("  SAMPLE TRANSACTION CHAINS  (top 5 by total flow amount)")
    print("=" * 70)

    if summary_df.empty:
        print("\n  [WARNING] No chains to display — summary_df is empty.")
        print("  Check the BFS debug output above to identify where chains were lost.")
    else:
        top_chains = summary_df.nlargest(5, "total_flow_amount")
        for _, crow in top_chains.iterrows():
            cid = int(crow["chain_id"])
            print(f"\n  Chain {cid}")
            print(f"    Dominant flow : {crow['dominant_flow']}")
            print(f"    Max hop depth : {int(crow['max_hop_depth'])}")
            print(f"    Mule ratio    : {crow['mule_ratio']:.2%}")
            print(f"    Total amount  : {crow['total_flow_amount']:>12,.2f}")
            print(f"    Transactions  : {int(crow['total_tx_count'])}")
            print(f"    Time span     : {crow['time_span_hours']:.1f} hrs  "
                  f"({crow['chain_start_time']} → {crow['chain_end_time']})")
            print(f"    Nodes         : {int(crow['total_nodes'])} total  |  "
                  f"seed mules: {int(crow['seed_mule_nodes'])}  |  "
                  f"gt mules: {int(crow['gt_mule_nodes'])}")

            print(f"\n    {'Step':>4}  {'From':<10}  {'Role':<9}  {'Depth':>5}  "
                  f"{'To':<10}  {'Role':<9}  {'Depth':>5}  "
                  f"{'Amount':>12}  {'Txns':>5}  {'First Seen':<20}  {'Gap(hrs)'}")
            print(f"    {'-'*115}")

            cpath = paths_df[paths_df["chain_id"] == cid].sort_values("step")
            for _, prow in cpath.iterrows():
                gap = f"{prow['hours_since_prev_step']:.1f}" \
                      if prow["hours_since_prev_step"] is not None else "  -"
                print(f"    {int(prow['step']):>4}  "
                      f"{prow['src']:<10}  {prow['src_role']:<9}  {int(prow['src_hop_depth']):>5}  "
                      f"{prow['dst']:<10}  {prow['dst_role']:<9}  {int(prow['dst_hop_depth']):>5}  "
                      f"{prow['total_amount']:>12,.2f}  "
                      f"{int(prow['tx_count']):>5}  "
                      f"{str(prow['first_tx_time']):<20}  "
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
    lines.append(f"  Max BFS depth      : {MAX_DEPTH}")
    lines.append(f"  Min txn amount     : {MIN_TXN_AMOUNT}")
    lines.append(f"  Time window (days) : {TIME_WINDOW_DAYS or 'unlimited'}")
    lines.append(f"  Mule ratio cutoff  : {MULE_RATIO_THRESHOLD}")
    lines.append(f"  Total accounts     : {total_accounts}")
    lines.append(f"  Ground-truth mules : {len(gt_mules)}")
    lines.append(f"  Candidate chains   : {len(chains)}")

    if chains:
        sizes  = [len(c) for c in chains]
        depths = summary_df["max_hop_depth"].tolist() if not summary_df.empty else [0]
        lines.append(f"  Chain sizes        : min={min(sizes)}  max={max(sizes)}  avg={np.mean(sizes):.1f}")
        lines.append(f"  Max hop depth      : min={min(depths)}  max={max(depths)}  avg={np.mean(depths):.1f}")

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

    lines.append("  Confusion Matrix (BFS chains vs ground truth):")
    lines.append(f"                   Pred: Normal   Pred: Mule")
    lines.append(f"  Actual: Normal      {m_chains['TN']:^10}     {m_chains['FP']:^10}")
    lines.append(f"  Actual: Mule        {m_chains['FN']:^10}     {m_chains['TP']:^10}")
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
    print("  N-Hop Deep BFS Mule Chain Tracer")
    print("=" * 65)

    df, markov_df = load_data()
    G             = build_graph(df)
    seed_mules, seed_threshold = identify_seeds(markov_df)

    # All labelled mules — used for expansion decisions
    all_mules = set(markov_df[markov_df["label"] == "mule"]["account_id"])
    print(f"      Total labelled mules for expansion : {len(all_mules)}")

    print("\n[4/5] Running N-hop bidirectional BFS ...")
    chains = deep_bfs(G, seed_mules, all_mules)
    print(f"      Chains after merging : {len(chains)}")

    print("      Extracting transaction paths ...")
    paths_df, summary_df = extract_transaction_paths(chains, G, seed_mules, markov_df)
    print(f"      Path edges extracted : {len(paths_df):,}")

    evaluate_and_save(chains, paths_df, summary_df, seed_mules, markov_df, seed_threshold)
    print("\nDone.")


if __name__ == "__main__":
    main()