"""
bfs_chain_tracer_v2.py — N-Hop Deep BFS Mule Chain Tracer with Network Features
=================================================================================
Pipeline:
    1. datasetgen.py  →  synthetic_mule_transactions.csv
    2. markov.py      →  markov_steady_states.csv
    3. bfs_v2.py      →  bfs_transaction_paths.csv, bfs_chain_summary.csv, bfs_evaluation.txt

CHANGES FROM v1:
    After BFS builds chains, 3 network features are computed per account:

    1. cycle_detected
       → Does this account participate in a money cycle?
       → Circular flow = layering stage of laundering
       → If ANY cycle exists in the chain subgraph containing this account → True
       → All nodes in that cycle get flagged

    2. backwards_propagation
       → If a BFS leaf node (terminal, no outgoing edges in chain) is a mule
       → Entire path leading to that leaf gets flagged
       → Logic: why would a normal account send money to a mule endpoint?
       → Catches chains that end at overseas/unknown mule accounts

    3. in_degree_from_mules
       → How many confirmed mule accounts send TO this account?
       → Catches shared smurf collector accounts
       → Fixes the num_recipients blind spot:
         A(mule) → X, B(mule) → X, C(mule) → X
         X has in_degree_from_mules = 3 → flagged as collector

    These 3 features are:
       - Added to chain summary CSV
       - Added to path-level CSV
       - Used to re-evaluate chain mule ratio AFTER enrichment
       - Printed in evaluation report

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
TRANSACTIONS_CSV   = "synthetic_mule_transactions_d2.csv"
MARKOV_OUTPUT_CSV  = "markov_steady_states.csv"
PATHS_OUTPUT_CSV   = "bfs_transaction_paths.csv"
SUMMARY_OUTPUT_CSV = "bfs_chain_summary.csv"
EVAL_OUTPUT_TXT    = "bfs_evaluation.txt"

BFS_SEED_PERCENTILE  = 0.60
MIN_CHAIN_SIZE       = 2
MAX_DEPTH            = 20
MIN_TXN_AMOUNT       = 0.0
TIME_WINDOW_DAYS     = None
MULE_RATIO_THRESHOLD = 0.0

# -------------------------------------------------------
# Network feature thresholds
# in_degree_from_mules: how many mule senders = suspicious collector
IN_DEGREE_MULE_THRESHOLD = 1   # 1+ mule sender → flagged as collector
# -------------------------------------------------------


# -------------------------------------------------------
# 1. LOAD DATA
# -------------------------------------------------------
def load_data():
    print(f"[1/5] Loading transactions from '{TRANSACTIONS_CSV}' ...")
    df = pd.read_csv(TRANSACTIONS_CSV)
    if "account_id" not in df.columns and "sender" in df.columns:
        df["account_id"]  = np.where(df["direction"] == "out", df["sender"],   df["receiver"])
        df["counterparty"] = np.where(df["direction"] == "out", df["receiver"], df["sender"])
    df["timestamp"] = pd.to_datetime(df["timestamp"], format="mixed", dayfirst=True)
    print(f"      {len(df):,} transactions | {df['account_id'].nunique()} accounts")

    print(f"\n[2/5] Loading Markov scores from '{MARKOV_OUTPUT_CSV}' ...")
    markov_df = pd.read_csv(MARKOV_OUTPUT_CSV)

    if "anomaly_score" not in markov_df.columns:
        if "pi_S1" in markov_df.columns:
            markov_df["anomaly_score"] = 1 - markov_df["pi_S1"]
        else:
            raise ValueError("markov_steady_states.csv needs 'anomaly_score' or 'pi_S1'.")

    if "label" not in markov_df.columns:
        raise ValueError("markov_steady_states.csv must have a 'label' column.")

    markov_df["actual_mule"] = (markov_df["label"] == "mule").astype(int)
    print(f"      {len(markov_df)} account records | Ground-truth mules: {markov_df['actual_mule'].sum()}")
    return df, markov_df


# -------------------------------------------------------
# 2. BUILD DIRECTED GRAPH
# -------------------------------------------------------
def build_graph(df: pd.DataFrame) -> nx.DiGraph:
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
            G.add_edge(src, dst, total_amount=amt, tx_count=1, first_ts=ts, last_ts=ts)

    if MIN_TXN_AMOUNT > 0:
        edges_to_remove = [
            (u, v) for u, v, d in G.edges(data=True)
            if d["total_amount"] < MIN_TXN_AMOUNT
        ]
        G.remove_edges_from(edges_to_remove)
        print(f"      Removed {len(edges_to_remove)} edges below MIN_TXN_AMOUNT")

    print(f"      Nodes: {G.number_of_nodes():,} | Edges: {G.number_of_edges():,}")
    return G


# -------------------------------------------------------
# 3. IDENTIFY SEED NODES
# -------------------------------------------------------
def identify_seeds(markov_df: pd.DataFrame):
    threshold = markov_df["anomaly_score"].quantile(BFS_SEED_PERCENTILE)
    seeds     = set(markov_df[markov_df["anomaly_score"] >= threshold]["account_id"])
    print(f"\n      Seed threshold ({BFS_SEED_PERCENTILE*100:.0f}th pct): {threshold:.6f}")
    print(f"      Seed nodes: {len(seeds)}")
    return seeds, threshold


# -------------------------------------------------------
# 4. N-HOP BIDIRECTIONAL BFS
# -------------------------------------------------------
def deep_bfs(G: nx.DiGraph, seed_mules: set, all_mules: set) -> list:
    visited_seeds = set()
    chains        = []

    for seed in seed_mules:
        if seed in visited_seeds:
            continue

        chain    = set()
        queue    = deque([(seed, 0)])
        expanded = set()

        while queue:
            node, depth = queue.popleft()
            if node in expanded:
                continue
            expanded.add(node)
            chain.add(node)

            if depth >= MAX_DEPTH:
                continue

            for nbr in G.successors(node):
                if nbr in expanded:
                    continue
                edge_data = G[node][nbr]
                if TIME_WINDOW_DAYS is not None:
                    span = (edge_data["last_ts"] - edge_data["first_ts"]).days
                    if span > TIME_WINDOW_DAYS:
                        continue
                chain.add(nbr)
                if nbr in all_mules:
                    queue.append((nbr, depth + 1))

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

    print(f"      Raw chains before merge : {len(chains)}")
    chains = _merge_overlapping_chains(chains, seed_mules)
    print(f"      Chains after merge      : {len(chains)}")

    if not chains:
        print("  [WARNING] No chains formed.")
        return chains

    sizes = [len(c) for c in chains]
    print(f"      Chain sizes: min={min(sizes)} max={max(sizes)} avg={np.mean(sizes):.1f}")

    if MULE_RATIO_THRESHOLD > 0:
        filtered = [
            c for c in chains
            if len(set(c) & all_mules) / len(c) >= MULE_RATIO_THRESHOLD
        ]
        print(f"      Chains after mule-ratio filter: {len(filtered)}")
        chains = filtered

    return chains


def _merge_overlapping_chains(chains, seed_mules):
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
# 5. NETWORK FEATURES
#    Computed AFTER BFS builds chains, BEFORE evaluation.
#    Returns per-account feature dict for all accounts
#    that appear in any chain.
# -------------------------------------------------------
def compute_network_features(
    chains: list,
    G: nx.DiGraph,
    all_mules: set,
) -> dict:
    """
    Returns dict: account_id → {
        cycle_detected         : bool,
        backwards_propagation  : bool,
        in_degree_from_mules   : int,
    }

    ── Feature 1: cycle_detected ────────────────────────────────────
    A cycle means money flows in a circle:
        A → B → C → A
    This is the layering stage — money is moved in loops
    to obscure its origin.

    Method:
        For each chain, extract the subgraph of that chain's nodes.
        Use nx.simple_cycles() to find all cycles.
        Any account that appears in ANY cycle gets cycle_detected = True.

    ── Feature 2: backwards_propagation ─────────────────────────────
    If a BFS terminal node (leaf = no outgoing edges within chain)
    is a confirmed mule, then the entire path leading to that leaf
    is suspicious — normal accounts don't send money to mule endpoints.

    Method:
        Find all leaf nodes in each chain subgraph.
        If leaf is in all_mules → trace backwards (predecessors)
        and mark all ancestors in the chain as backwards_propagated.

    ── Feature 3: in_degree_from_mules ──────────────────────────────
    How many confirmed mule accounts send TO this account?
    A shared smurf collector receives from multiple mule senders.

    Method:
        For each account in chains,
        count how many of its predecessors (senders) are in all_mules.
        If count >= 1 (any mule sender) → flagged as collector.
    """
    print("\n  Computing network features for all chain accounts ...")

    # Collect all accounts across all chains
    all_chain_accounts = set()
    for chain in chains:
        all_chain_accounts.update(chain)

    # Initialise feature dict
    features = {
        acct: {
            "cycle_detected"        : False,
            "backwards_propagation" : False,
            "in_degree_from_mules"  : 0,
        }
        for acct in all_chain_accounts
    }

    for chain in chains:
        chain_nodes = set(chain)

        # Extract subgraph for this chain only
        subgraph = G.subgraph(chain_nodes).copy()

        # ── Feature 1: cycle_detected ─────────────────────
        # nx.simple_cycles finds all elementary cycles
        # in a directed graph
        try:
            cycles = list(nx.simple_cycles(subgraph))
        except Exception:
            cycles = []

        if cycles:
            # All nodes participating in any cycle get flagged
            cycle_nodes = set()
            for cycle in cycles:
                cycle_nodes.update(cycle)
            for node in cycle_nodes:
                if node in features:
                    features[node]["cycle_detected"] = True

            print(f"    Chain {id(chain) % 9999:04d}: "
                  f"{len(cycles)} cycle(s) found, "
                  f"{len(cycle_nodes)} nodes flagged")

        # ── Feature 2: backwards_propagation ─────────────
        # Find leaf nodes: nodes with no successors WITHIN the chain
        leaf_nodes = [
            n for n in chain_nodes
            if len([s for s in subgraph.successors(n) if s in chain_nodes]) == 0
        ]

        # If a leaf is a mule → propagate backwards through chain
        for leaf in leaf_nodes:
            if leaf not in all_mules:
                continue

            # BFS backwards from this mule leaf
            back_queue   = deque([leaf])
            back_visited = {leaf}

            while back_queue:
                node = back_queue.popleft()
                if node in features:
                    features[node]["backwards_propagation"] = True

                # Go to predecessors within the chain
                for pred in subgraph.predecessors(node):
                    if pred in chain_nodes and pred not in back_visited:
                        back_visited.add(pred)
                        back_queue.append(pred)

        # ── Feature 3: in_degree_from_mules ──────────────
        # For each node in chain, count mule predecessors
        # using the FULL graph (not just chain subgraph)
        # because mule senders may be outside this chain
        for node in chain_nodes:
            mule_senders = [
                pred for pred in G.predecessors(node)
                if pred in all_mules
            ]
            count = len(mule_senders)
            if node in features:
                # Keep the max across chains if node appears in multiple
                features[node]["in_degree_from_mules"] = max(
                    features[node]["in_degree_from_mules"],
                    count
                )

    # Summary stats
    n_cycle    = sum(1 for f in features.values() if f["cycle_detected"])
    n_backprop = sum(1 for f in features.values() if f["backwards_propagation"])
    n_collect  = sum(1 for f in features.values()
                     if f["in_degree_from_mules"] >= IN_DEGREE_MULE_THRESHOLD)

    print(f"\n  Network feature summary:")
    print(f"    cycle_detected        : {n_cycle} accounts")
    print(f"    backwards_propagation : {n_backprop} accounts")
    print(f"    in_degree_from_mules  : {n_collect} accounts "
          f"(any mule sender, threshold=1)")

    return features


# -------------------------------------------------------
# 6. EXTRACT TRANSACTION PATHS  (now includes network features)
# -------------------------------------------------------
def extract_transaction_paths(
    chains: list,
    G: nx.DiGraph,
    seed_mules: set,
    markov_df: pd.DataFrame,
    network_features: dict,
) -> tuple:

    known_accounts = set(markov_df["account_id"])
    gt_mules       = set(markov_df[markov_df["actual_mule"] == 1]["account_id"])
    score_lookup   = markov_df.set_index("account_id")["anomaly_score"].to_dict()
    label_lookup   = markov_df.set_index("account_id")["label"].to_dict()

    path_rows    = []
    summary_rows = []

    for chain_id, chain in enumerate(chains):
        chain_nodes = set(chain)

        edges_in_chain = []
        for src, dst, edata in G.edges(data=True):
            if src in chain_nodes and dst in chain_nodes:
                edges_in_chain.append((edata["first_ts"], src, dst, edata))
        edges_in_chain.sort(key=lambda x: x[0])

        if not edges_in_chain:
            continue

        senders   = {src for _, src, _, _ in edges_in_chain}
        receivers = {dst for _, _, dst, _ in edges_in_chain}

        def node_role(n):
            s, r = n in senders, n in receivers
            if s and r:     return "relay"
            if s and not r: return "origin"
            if r and not s: return "endpoint"
            return "isolated"

        depth_map = _compute_depths(chain_nodes, seed_mules, G)

        for step, (first_ts, src, dst, edata) in enumerate(edges_in_chain):
            time_gap_hrs = None
            if step > 0:
                prev_ts      = edges_in_chain[step - 1][0]
                time_gap_hrs = round(
                    (first_ts - prev_ts).total_seconds() / 3600, 2
                )

            # Pull network features for src and dst
            src_nf = network_features.get(src, {})
            dst_nf = network_features.get(dst, {})

            path_rows.append({
                "chain_id"                    : chain_id,
                "step"                        : step + 1,
                "flow_arrow"                  : f"{src}  ->  {dst}",
                "src"                         : src,
                "dst"                         : dst,
                "src_role"                    : node_role(src),
                "dst_role"                    : node_role(dst),
                "src_hop_depth"               : depth_map.get(src, -1),
                "dst_hop_depth"               : depth_map.get(dst, -1),
                "src_is_seed_mule"            : src in seed_mules,
                "dst_is_seed_mule"            : dst in seed_mules,
                "src_gt_label"                : label_lookup.get(src, "external"),
                "dst_gt_label"                : label_lookup.get(dst, "external"),
                "src_anomaly"                 : round(score_lookup.get(src, 0.0), 4),
                "dst_anomaly"                 : round(score_lookup.get(dst, 0.0), 4),
                "total_amount"                : round(edata["total_amount"], 2),
                "tx_count"                    : edata["tx_count"],
                "avg_amount"                  : round(edata["total_amount"] / edata["tx_count"], 2),
                "first_tx_time"               : edata["first_ts"],
                "last_tx_time"                : edata["last_ts"],
                "hours_since_prev_step"       : time_gap_hrs,
                # ── Network features ──────────────────────
                "src_cycle_detected"          : src_nf.get("cycle_detected", False),
                "dst_cycle_detected"          : dst_nf.get("cycle_detected", False),
                "src_backwards_propagation"   : src_nf.get("backwards_propagation", False),
                "dst_backwards_propagation"   : dst_nf.get("backwards_propagation", False),
                "src_in_degree_from_mules"    : src_nf.get("in_degree_from_mules", 0),
                "dst_in_degree_from_mules"    : dst_nf.get("in_degree_from_mules", 0),
            })

        total_flow    = sum(e["total_amount"] for _, _, _, e in edges_in_chain)
        total_txns    = sum(e["tx_count"]     for _, _, _, e in edges_in_chain)
        time_span_hrs = (
            (edges_in_chain[-1][0] - edges_in_chain[0][0]).total_seconds() / 3600
            if len(edges_in_chain) > 1 else 0
        )
        max_depth_in_chain = max(depth_map.values()) if depth_map else 0

        # ── Network feature counts for this chain ─────────
        chain_nf = [network_features.get(n, {}) for n in chain_nodes]
        n_cycle_in_chain    = sum(1 for f in chain_nf if f.get("cycle_detected", False))
        n_backprop_in_chain = sum(1 for f in chain_nf if f.get("backwards_propagation", False))
        n_collect_in_chain  = sum(
            1 for f in chain_nf
            if f.get("in_degree_from_mules", 0) >= IN_DEGREE_MULE_THRESHOLD
        )

        # Enriched mule count:
        # original gt_mules + backwards_propagated nodes + cycle nodes + collectors
        enriched_mule_nodes = (
            (chain_nodes & gt_mules)
            | {n for n in chain_nodes
               if network_features.get(n, {}).get("cycle_detected", False)}
            | {n for n in chain_nodes
               if network_features.get(n, {}).get("backwards_propagation", False)}
            | {n for n in chain_nodes
               if network_features.get(n, {}).get("in_degree_from_mules", 0)
               >= IN_DEGREE_MULE_THRESHOLD}
        )
        enriched_mule_ratio = len(enriched_mule_nodes) / len(chain_nodes)

        summary_rows.append({
            "chain_id"                  : chain_id,
            "total_nodes"               : len(chain_nodes),
            "max_hop_depth"             : max_depth_in_chain,
            "internal_nodes"            : len(chain_nodes & known_accounts),
            "external_nodes"            : len(chain_nodes - known_accounts),
            "seed_mule_nodes"           : len(chain_nodes & seed_mules),
            "gt_mule_nodes"             : len(chain_nodes & gt_mules),
            "mule_ratio"                : round(len(chain_nodes & gt_mules) / len(chain_nodes), 3),
            # ── Network feature counts ─────────────────────
            "cycle_nodes"               : n_cycle_in_chain,
            "backwards_prop_nodes"      : n_backprop_in_chain,
            "collector_nodes"           : n_collect_in_chain,
            "enriched_mule_nodes"       : len(enriched_mule_nodes),
            "enriched_mule_ratio"       : round(enriched_mule_ratio, 3),
            # ── Rest ──────────────────────────────────────
            "flow_edges"                : len(edges_in_chain),
            "total_flow_amount"         : round(total_flow, 2),
            "total_tx_count"            : total_txns,
            "chain_start_time"          : edges_in_chain[0][0],
            "chain_end_time"            : edges_in_chain[-1][0],
            "time_span_hours"           : round(time_span_hrs, 2),
            "dominant_flow"             : _build_flow_string(edges_in_chain, node_role),
        })

    paths_df   = pd.DataFrame(path_rows)
    summary_df = pd.DataFrame(summary_rows)
    return paths_df, summary_df


def _compute_depths(chain_nodes: set, seed_mules: set, G: nx.DiGraph) -> dict:
    depth_map      = {}
    seeds_in_chain = chain_nodes & seed_mules
    queue          = deque()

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
# 7. EVALUATE & SAVE
# -------------------------------------------------------
def evaluate_and_save(
    chains, paths_df, summary_df,
    seed_mules, markov_df, seed_threshold,
    network_features
):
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

    # Enriched flagged: chain nodes + network feature flagged nodes
    enriched_flagged = all_chain_nodes.copy()
    for acct, nf in network_features.items():
        if (nf["cycle_detected"]
                or nf["backwards_propagation"]
                or nf["in_degree_from_mules"] >= IN_DEGREE_MULE_THRESHOLD):
            enriched_flagged.add(acct)

    m_seeds    = _metrics(seed_mules,                              "Markov seed nodes only")
    m_chains   = _metrics(all_chain_nodes & known_accounts,        "All accounts in BFS chains")
    m_enriched = _metrics(enriched_flagged & known_accounts,       "Enriched (chain + network features)")

    paths_df.to_csv(PATHS_OUTPUT_CSV, index=False)
    summary_df.to_csv(SUMMARY_OUTPUT_CSV, index=False)
    print(f"      Transaction paths → '{PATHS_OUTPUT_CSV}'")
    print(f"      Chain summary     → '{SUMMARY_OUTPUT_CSV}'")

    # Print sample chains
    print("\n" + "=" * 70)
    print("  SAMPLE TRANSACTION CHAINS  (top 5 by enriched mule ratio)")
    print("=" * 70)

    if summary_df.empty:
        print("\n  [WARNING] No chains to display.")
    else:
        top_chains = summary_df.nlargest(5, "enriched_mule_ratio")
        for _, crow in top_chains.iterrows():
            cid = int(crow["chain_id"])
            print(f"\n  Chain {cid}")
            print(f"    Dominant flow          : {crow['dominant_flow']}")
            print(f"    Max hop depth          : {int(crow['max_hop_depth'])}")
            print(f"    Mule ratio (original)  : {crow['mule_ratio']:.2%}")
            print(f"    Mule ratio (enriched)  : {crow['enriched_mule_ratio']:.2%}")
            print(f"    Cycle nodes            : {int(crow['cycle_nodes'])}")
            print(f"    Backwards prop nodes   : {int(crow['backwards_prop_nodes'])}")
            print(f"    Collector nodes        : {int(crow['collector_nodes'])}")
            print(f"    Total amount           : {crow['total_flow_amount']:>12,.2f}")
            print(f"    Transactions           : {int(crow['total_tx_count'])}")
            print(f"    Time span              : {crow['time_span_hours']:.1f} hrs")
            print(f"    Nodes                  : {int(crow['total_nodes'])} total | "
                  f"gt mules: {int(crow['gt_mule_nodes'])} | "
                  f"enriched mules: {int(crow['enriched_mule_nodes'])}")

            print(f"\n    {'Step':>4}  {'From':<10}  {'Role':<9}  "
                  f"{'Cyc':>4}  {'BkP':>4}  {'InDg':>4}  "
                  f"{'To':<10}  {'Role':<9}  "
                  f"{'Cyc':>4}  {'BkP':>4}  {'InDg':>4}  "
                  f"{'Amount':>12}  {'Txns':>5}")
            print(f"    {'-'*105}")

            cpath = paths_df[paths_df["chain_id"] == cid].sort_values("step")
            for _, prow in cpath.iterrows():
                print(f"    {int(prow['step']):>4}  "
                      f"{prow['src']:<10}  {prow['src_role']:<9}  "
                      f"{'Y' if prow['src_cycle_detected'] else 'N':>4}  "
                      f"{'Y' if prow['src_backwards_propagation'] else 'N':>4}  "
                      f"{int(prow['src_in_degree_from_mules']):>4}  "
                      f"{prow['dst']:<10}  {prow['dst_role']:<9}  "
                      f"{'Y' if prow['dst_cycle_detected'] else 'N':>4}  "
                      f"{'Y' if prow['dst_backwards_propagation'] else 'N':>4}  "
                      f"{int(prow['dst_in_degree_from_mules']):>4}  "
                      f"{prow['total_amount']:>12,.2f}  "
                      f"{int(prow['tx_count']):>5}")

    # Evaluation report
    lines = []
    lines.append("\n" + "=" * 65)
    lines.append("  BFS CHAIN TRACER v2 — EVALUATION REPORT")
    lines.append("=" * 65)
    lines.append(f"  Transactions file      : {TRANSACTIONS_CSV}")
    lines.append(f"  Markov file            : {MARKOV_OUTPUT_CSV}")
    lines.append(f"  Seed percentile        : {BFS_SEED_PERCENTILE*100:.0f}th")
    lines.append(f"  Seed threshold         : {seed_threshold:.6f}")
    lines.append(f"  Max BFS depth          : {MAX_DEPTH}")
    lines.append(f"  In-degree threshold    : 1 (any mule sender flags collector)")
    lines.append(f"  Total accounts         : {total_accounts}")
    lines.append(f"  Ground-truth mules     : {len(gt_mules)}")
    lines.append(f"  Candidate chains       : {len(chains)}")
    lines.append("")

    for m in [m_seeds, m_chains, m_enriched]:
        lines.append(f"  [{m['label']}]")
        lines.append(f"    Flagged    : {m['flagged']}")
        lines.append(f"    TP={m['TP']}  FP={m['FP']}  FN={m['FN']}  TN={m['TN']}")
        lines.append(f"    Accuracy   : {m['accuracy']:.4f}")
        lines.append(f"    Precision  : {m['precision']:.4f}")
        lines.append(f"    Recall     : {m['recall']:.4f}")
        lines.append(f"    F1 Score   : {m['f1']:.4f}")
        lines.append("")

    lines.append("  Confusion Matrix (enriched chains vs ground truth):")
    lines.append(f"                   Pred: Normal   Pred: Mule")
    lines.append(f"  Actual: Normal      {m_enriched['TN']:^10}     {m_enriched['FP']:^10}")
    lines.append(f"  Actual: Mule        {m_enriched['FN']:^10}     {m_enriched['TP']:^10}")
    lines.append("=" * 65)

    report = "\n".join(lines)
    print(report)
    with open(EVAL_OUTPUT_TXT, "w") as f:
        f.write(report)
    print(f"\n  Evaluation report → '{EVAL_OUTPUT_TXT}'")


# -------------------------------------------------------
# MAIN
# -------------------------------------------------------
def main():
    print("=" * 65)
    print("  N-Hop Deep BFS Mule Chain Tracer v2")
    print("=" * 65)

    df, markov_df = load_data()
    G             = build_graph(df)
    seed_mules, seed_threshold = identify_seeds(markov_df)

    all_mules = set(markov_df[markov_df["label"] == "mule"]["account_id"])
    print(f"      Total labelled mules for expansion: {len(all_mules)}")

    print("\n[4/5] Running N-hop bidirectional BFS ...")
    chains = deep_bfs(G, seed_mules, all_mules)
    print(f"      Chains after merging: {len(chains)}")

    # ── Compute network features AFTER BFS, BEFORE evaluation ──
    network_features = compute_network_features(chains, G, all_mules)

    print("      Extracting transaction paths ...")
    paths_df, summary_df = extract_transaction_paths(
        chains, G, seed_mules, markov_df, network_features
    )
    print(f"      Path edges extracted: {len(paths_df):,}")

    evaluate_and_save(
        chains, paths_df, summary_df,
        seed_mules, markov_df, seed_threshold,
        network_features
    )
    print("\nDone.")


if __name__ == "__main__":
    main()