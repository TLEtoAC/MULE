"""
spiral_tracker.py — Spiral (BFS Layer) Network Verdict System
==============================================================
For each mule seed node (flagged by Markov), performs a BFS through
the directed transaction graph and groups discovered nodes into
spirals (layers by BFS depth from the seed).

DEFINITIONS:
    Seed node = account flagged as mule by Markov chain
    Spiral 0  = seed itself
    Spiral 1  = all direct receivers of seed
    Spiral 2  = all receivers of spiral 1 nodes
    ...up to max depth 6

VERDICT RULE:
    If ANY spiral has ALL nodes non-mule → network is NON-MULE
    If EVERY spiral has at least one mule  → network is MULE

OUTPUT per seed:
    Spiral 0 [⚑ HAS MULE]  :  X(M)
    Spiral 1 [⚑ HAS MULE]  :  A(C)  B(M)
    Spiral 2 [✓ ALL CLEAN]  :  C(C)  D(C)  E(C)

    Verdict : ✓ NON-MULE NETWORK
    Reason  : At least one spiral exists with all non-mule nodes

Pipeline:
    1. datasetgen.py  →  synthetic_mule_transactions2.csv
    2. markov_2nd.py  →  markov_steady_states.csv
    3. spiral_tracker.py  →  spiral verdict per seed network
"""

import sys
import os
import pandas as pd
from collections import deque

# Add parent directory so we can import sibling modules
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from markov_checker import is_mule, get_seed_mules
from graph_builder import load_transactions, build_directed_graph

# Ground-truth labels from Markov output
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MARKOV_CSV = os.path.join(_PROJECT_ROOT, "markov_steady_states.csv")


# -------------------------------------------------------
# CONFIGURATION
# -------------------------------------------------------
#MAX_BFS_DEPTH = 6  # Maximum spiral depth (layers) from seed

#no need to set max depth, the visited vector will terminate the loop.
# -------------------------------------------------------
# CORE: BFS SPIRAL TRAVERSAL
# -------------------------------------------------------
def bfs_spirals(G, seed_node, visited_global):
    """
    Run BFS from seed_node through the directed graph G,
    grouping discovered nodes into spirals (layers by depth).

    Only follows outgoing edges (sender → receiver) to trace
    money flow downstream.

    Parameters
    ----------
    G : nx.DiGraph
        Directed transaction graph.
    seed_node : str
        The account_id to start BFS from (must be a mule seed).
    visited_global : set
        Global visited set — nodes already covered by previous
        network traversals are skipped to avoid duplicate work.

    Returns
    -------
    dict
        {depth: [list of account_ids at that depth]}
        Spiral 0 = [seed_node]
        Spiral 1 = [direct receivers of seed]
        ...
    set
        All nodes visited during this BFS (to update visited_global).
    """
    spirals = {}
    visited_local = set()
    queue = deque()

    # Spiral 0: seed itself
    queue.append((seed_node, 0))
    visited_local.add(seed_node)

    while queue:
        node, depth = queue.popleft()

        # Record node in its spiral layer
        if depth not in spirals:
            spirals[depth] = []
        spirals[depth].append(node)

        # # Don't expand beyond max depth
        # if depth >= MAX_BFS_DEPTH:
        #     continue

        # Follow outgoing edges (money flows downstream)
        if node in G:
            for neighbor in G.successors(node):
                if neighbor not in visited_local and neighbor not in visited_global:
                    visited_local.add(neighbor)
                    queue.append((neighbor, depth + 1))

    return spirals, visited_local


# -------------------------------------------------------
# CORE: SPIRAL VERDICT
# -------------------------------------------------------
def compute_verdict(spirals):
    """
    Apply the verdict rule to a set of spirals.

    VERDICT RULE:
        If ANY spiral has ALL nodes non-mule → NON-MULE NETWORK
        If EVERY spiral has at least one mule → MULE NETWORK

    Parameters
    ----------
    spirals : dict
        {depth: [(account_id, is_mule_flag), ...]}

    Returns
    -------
    str
        "NON-MULE" or "MULE"
    str
        Reason string explaining the verdict.
    list
        Per-spiral status: [(depth, has_mule, node_details), ...]
    """
    spiral_details = []

    for depth in sorted(spirals.keys()):
        nodes = spirals[depth]
        node_checks = []
        has_mule_in_spiral = False

        for account_id in nodes:
            mule_flag = is_mule(account_id)
            node_checks.append((account_id, mule_flag))
            if mule_flag:
                has_mule_in_spiral = True

        spiral_details.append((depth, has_mule_in_spiral, node_checks))

    # Check verdict rule
    has_all_clean_spiral = any(
        not has_mule for _, has_mule, _ in spiral_details
    )

    if has_all_clean_spiral:
        verdict = "NON-MULE"
        # Find which spiral(s) are all clean
        clean_spirals = [d for d, has_mule, _ in spiral_details if not has_mule]
        reason = (
            f"At least one spiral exists with all non-mule nodes "
            f"(Spiral {', '.join(str(s) for s in clean_spirals)})"
        )
    else:
        verdict = "MULE"
        reason = "Every spiral has at least one mule node"

    return verdict, reason, spiral_details


# -------------------------------------------------------
# DISPLAY: FORMATTED OUTPUT
# -------------------------------------------------------
def print_network_result(seed_node, verdict, reason, spiral_details, network_idx):
    """Pretty-print the spiral analysis for one seed network."""

    print()
    print(f"{'═' * 70}")
    print(f"  NETWORK #{network_idx}  │  Seed: {seed_node}")
    print(f"{'═' * 70}")

    total_nodes = 0
    total_mules = 0

    for depth, has_mule, node_checks in spiral_details:
        total_nodes += len(node_checks)
        mule_count = sum(1 for _, m in node_checks if m)
        total_mules += mule_count

        # Status tag
        if has_mule:
            status = "⚑ HAS MULE"
        else:
            status = "✓ ALL CLEAN"

        # Node list with M/C labels
        node_strs = []
        for acc_id, mule_flag in node_checks:
            tag = "M" if mule_flag else "C"
            node_strs.append(f"{acc_id}({tag})")

        nodes_display = "  ".join(node_strs)

        # Truncate if too many nodes in a spiral
        if len(node_strs) > 15:
            shown = "  ".join(node_strs[:12])
            nodes_display = f"{shown}  ... (+{len(node_strs) - 12} more)"

        print(f"  Spiral {depth} [{status}]  :  {nodes_display}")

    print()

    # Verdict
    if verdict == "NON-MULE":
        print(f"  Verdict : ✓ NON-MULE NETWORK")
    else:
        print(f"  Verdict : ⚑ MULE NETWORK")

    print(f"  Reason  : {reason}")
    print(f"  Nodes   : {total_nodes} total ({total_mules} mule, {total_nodes - total_mules} clean)")
    print(f"{'═' * 70}")

    return verdict


# -------------------------------------------------------
# EVALUATION: ACCURACY VERIFICATION
# -------------------------------------------------------
def load_ground_truth() -> dict:
    """
    Load ground-truth labels from the actual transactions CSV.

    Returns
    -------
    dict
        {account_id: True (mule) / False (normal)}
    """
    import graph_builder
    tx_csv = getattr(graph_builder, 'TRANSACTIONS_CSV', None)
    if tx_csv is None or not os.path.exists(tx_csv):
        tx_csv = os.path.join(_PROJECT_ROOT, "synthetic_mule_transactions_d2.csv")
        
    df = pd.read_csv(tx_csv)
    
    if df['label'].dtype == object:
        mule_mask = (df['label'] == 'mule')
    else:
        mule_mask = (df['label'] == 1)
        
    df['is_mule'] = mule_mask
    # Group by account_id and check if any transaction was flagged
    gt_series = df.groupby('account_id')['is_mule'].any()
    gt = gt_series.to_dict()
    return gt


def evaluate_accuracy(results, ground_truth):
    """
    Evaluate the spiral verdict system against ground-truth labels.

    NETWORK-WISE EVALUATION:
        For each network, compute the actual mule concentration from
        ground-truth labels. A network is "actually MULE" if >50% of
        its nodes are real mules. Compare against the spiral verdict.

    Also includes:
        - Markov is_mule() accuracy (the underlying classifier)
        - Per-network detail table
        - Per-spiral ground-truth breakdown

    Parameters
    ----------
    results : list
        Output from run_spiral_tracking().
    ground_truth : dict
        {account_id: True/False} from load_ground_truth().
    """
    print()
    print("=" * 70)
    print("  ACCURACY VERIFICATION (vs Ground-Truth Labels)")
    print("=" * 70)

    # ──────────────────────────────────────────────────────
    # 1. MARKOV is_mule() vs Ground Truth (per-account)
    # ──────────────────────────────────────────────────────
    markov_tp = markov_fp = markov_fn = markov_tn = 0

    for acct, actual_mule in ground_truth.items():
        predicted_mule = is_mule(acct)
        if predicted_mule and actual_mule:
            markov_tp += 1
        elif predicted_mule and not actual_mule:
            markov_fp += 1
        elif not predicted_mule and actual_mule:
            markov_fn += 1
        else:
            markov_tn += 1

    total = markov_tp + markov_fp + markov_fn + markov_tn
    markov_acc = (markov_tp + markov_tn) / total if total else 0
    markov_prec = markov_tp / (markov_tp + markov_fp) if (markov_tp + markov_fp) else 0
    markov_rec = markov_tp / (markov_tp + markov_fn) if (markov_tp + markov_fn) else 0
    markov_f1 = (2 * markov_prec * markov_rec / (markov_prec + markov_rec)
                 if (markov_prec + markov_rec) else 0)

    print(f"\n  ┌─────────────────────────────────────────────────────────────┐")
    print(f"  │  1. MARKOV is_mule() vs Ground Truth (per-account)        │")
    print(f"  ├─────────────────────────────────────────────────────────────┤")
    print(f"  │  Total accounts  : {total:>6}                                │")
    print(f"  │  TP (mule→mule)  : {markov_tp:>6}     FP (normal→mule) : {markov_fp:>6}  │")
    print(f"  │  FN (mule→clean) : {markov_fn:>6}     TN (normal→clean): {markov_tn:>6}  │")
    print(f"  │                                                           │")
    print(f"  │  Accuracy        : {markov_acc:.4f}                              │")
    print(f"  │  Precision       : {markov_prec:.4f}                              │")
    print(f"  │  Recall          : {markov_rec:.4f}                              │")
    print(f"  │  F1 Score        : {markov_f1:.4f}                              │")
    print(f"  └─────────────────────────────────────────────────────────────┘")

    print(f"\n  Confusion Matrix (Markov):")
    print(f"  {'':>20} Pred: Normal   Pred: Mule")
    print(f"  {'Actual: Normal':>20}   {markov_tn:^10}     {markov_fp:^10}")
    print(f"  {'Actual: Mule':>20}   {markov_fn:^10}     {markov_tp:^10}")

    # ──────────────────────────────────────────────────────
    # 2. NETWORK-WISE EVALUATION
    #    For each network:
    #      - Compute actual mule % from ground-truth labels
    #      - Network is "actually MULE" if >50% of nodes are real mules
    #      - Compare spiral verdict vs this ground truth
    # ──────────────────────────────────────────────────────
    MULE_RATIO_THRESHOLD = 0.50  # >50% actual mules → truly a MULE network

    net_tp = net_fp = net_fn = net_tn = 0
    network_details = []

    for r in results:
        # Collect all nodes in this network
        all_nodes = []
        for _, _, node_checks in r["spiral_details"]:
            for acct, _ in node_checks:
                all_nodes.append(acct)

        total_nodes = len(all_nodes)
        actual_mules = sum(1 for acc in all_nodes if ground_truth.get(acc, False))
        actual_clean = total_nodes - actual_mules
        mule_ratio = actual_mules / total_nodes if total_nodes else 0

        # Ground truth for this network
        actually_mule_network = mule_ratio > MULE_RATIO_THRESHOLD

        # Spiral verdict
        verdict_is_mule = (r["verdict"] == "MULE")

        # Confusion matrix
        if verdict_is_mule and actually_mule_network:
            net_tp += 1
            match = "✓ TP"
        elif verdict_is_mule and not actually_mule_network:
            net_fp += 1
            match = "✗ FP"
        elif not verdict_is_mule and actually_mule_network:
            net_fn += 1
            match = "✗ FN"
        else:
            net_tn += 1
            match = "✓ TN"

        network_details.append({
            "idx": r["network_idx"],
            "seed": r["seed"],
            "verdict": r["verdict"],
            "total_nodes": total_nodes,
            "actual_mules": actual_mules,
            "mule_ratio": mule_ratio,
            "actually_mule": actually_mule_network,
            "match": match,
        })

    total_nets = net_tp + net_fp + net_fn + net_tn
    net_acc = (net_tp + net_tn) / total_nets if total_nets else 0
    net_prec = net_tp / (net_tp + net_fp) if (net_tp + net_fp) else 0
    net_rec = net_tp / (net_tp + net_fn) if (net_tp + net_fn) else 0
    net_f1 = (2 * net_prec * net_rec / (net_prec + net_rec)
              if (net_prec + net_rec) else 0)

    print(f"\n  ┌─────────────────────────────────────────────────────────────┐")
    print(f"  │  2. SPIRAL VERDICT vs Ground Truth (per-network)           │")
    print(f"  │     Network is 'actually MULE' if >{MULE_RATIO_THRESHOLD*100:.0f}% nodes are mules │")
    print(f"  ├─────────────────────────────────────────────────────────────┤")
    print(f"  │  Total networks  : {total_nets:>6}                                │")
    print(f"  │  TP (MULE→MULE)  : {net_tp:>6}     FP (CLEAN→MULE)  : {net_fp:>6}  │")
    print(f"  │  FN (MULE→CLEAN) : {net_fn:>6}     TN (CLEAN→CLEAN) : {net_tn:>6}  │")
    print(f"  │                                                           │")
    print(f"  │  Accuracy        : {net_acc:.4f}                              │")
    print(f"  │  Precision       : {net_prec:.4f}                              │")
    print(f"  │  Recall          : {net_rec:.4f}                              │")
    print(f"  │  F1 Score        : {net_f1:.4f}                              │")
    print(f"  └─────────────────────────────────────────────────────────────┘")

    print(f"\n  Confusion Matrix (Network-wise):")
    print(f"  {'':>22} Verdict: CLEAN  Verdict: MULE")
    print(f"  {'Actually: CLEAN':>22}   {net_tn:^12}    {net_fp:^12}")
    print(f"  {'Actually: MULE':>22}   {net_fn:^12}    {net_tp:^12}")

    # ──────────────────────────────────────────────────────
    # 3. SPIRAL VERDICT vs Ground Truth (per-account)
    # ──────────────────────────────────────────────────────
    acc_tp = acc_fp = acc_fn = acc_tn = 0
    classified_accounts = set()
    
    for r in results:
        verdict_is_mule = (r["verdict"] == "MULE")
        for _, _, node_checks in r["spiral_details"]:
            for acct, _ in node_checks:
                if acct in classified_accounts:
                    continue
                classified_accounts.add(acct)
                
                actual_mule = ground_truth.get(acct, False)
                if verdict_is_mule and actual_mule:
                    acc_tp += 1
                elif verdict_is_mule and not actual_mule:
                    acc_fp += 1
                elif not verdict_is_mule and actual_mule:
                    acc_fn += 1
                else:
                    acc_tn += 1

    # Include accounts not covered by any network (implicitly NORMAL)
    for acct, actual_mule in ground_truth.items():
        if acct not in classified_accounts:
            if actual_mule:
                acc_fn += 1  # Missed mule
            else:
                acc_tn += 1  # Correctly ignored normal

    total_acc = acc_tp + acc_fp + acc_fn + acc_tn
    spiral_acc = (acc_tp + acc_tn) / total_acc if total_acc else 0
    spiral_prec = acc_tp / (acc_tp + acc_fp) if (acc_tp + acc_fp) else 0
    spiral_rec = acc_tp / (acc_tp + acc_fn) if (acc_tp + acc_fn) else 0
    spiral_f1 = (2 * spiral_prec * spiral_rec / (spiral_prec + spiral_rec)
                 if (spiral_prec + spiral_rec) else 0)

    print(f"\n  ┌─────────────────────────────────────────────────────────────┐")
    print(f"  │  3. SPIRAL VERDICT vs Ground Truth (per-account)           │")
    print(f"  ├─────────────────────────────────────────────────────────────┤")
    print(f"  │  Total accounts  : {total_acc:>6}                                │")
    print(f"  │  TP (MULE→MULE)  : {acc_tp:>6}     FP (CLEAN→MULE)  : {acc_fp:>6}  │")
    print(f"  │  FN (MULE→CLEAN) : {acc_fn:>6}     TN (CLEAN→CLEAN) : {acc_tn:>6}  │")
    print(f"  │                                                           │")
    print(f"  │  Accuracy        : {spiral_acc:.4f}                              │")
    print(f"  │  Precision       : {spiral_prec:.4f}                              │")
    print(f"  │  Recall          : {spiral_rec:.4f}                              │")
    print(f"  │  F1 Score        : {spiral_f1:.4f}                              │")
    print(f"  └─────────────────────────────────────────────────────────────┘")
    
    print(f"\n  Confusion Matrix (Spiral Account-wise):")
    print(f"  {'':>20} Pred: Normal   Pred: Mule")
    print(f"  {'Actual: Normal':>20}   {acc_tn:^10}     {acc_fp:^10}")
    print(f"  {'Actual: Mule':>20}   {acc_fn:^10}     {acc_tp:^10}")

    print()
    print("=" * 70)

    # ──────────────────────────────────────────────────────
    # 5. OVERALL SUMMARY AT END (To avoid scrolling)
    # ──────────────────────────────────────────────────────
    print(f"\n  ┌─────────────────────────────────────────────────────────────┐")
    print(f"  │  5. OVERALL ACCURACY SUMMARY                                │")
    print(f"  ├─────────────────────────────────────────────────────────────┤")
    print(f"  │  Markov Account Accuracy : {markov_acc:.4f}                              │")
    print(f"  │  Spiral Network Accuracy : {net_acc:.4f}                              │")
    print(f"  │  Spiral Account Accuracy : {spiral_acc:.4f}                              │")
    print(f"  └─────────────────────────────────────────────────────────────┘")
    print()


# -------------------------------------------------------
# MAIN PIPELINE
# -------------------------------------------------------
def run_spiral_tracking():
    """
    Main entry point: load data, build graph, run spiral BFS
    for each mule seed, and print verdicts.
    """
    print("=" * 70)
    print("  SPIRAL (BFS Layer) NETWORK VERDICT SYSTEM")
    print("=" * 70)

    # ── Step 1: Load Markov seed mules ──
    print("\n[1/5] Loading Markov mule classifications ...")
    seed_mules = get_seed_mules()
    print(f"       {len(seed_mules)} seed mules identified")

    # ── Step 2: Load transactions & build graph ──
    print("\n[2/5] Loading transactions & building directed graph ...")
    df = load_transactions()
    G = build_directed_graph(df)

    # ── Step 3: Run BFS spiral traversal for each seed ──
    print(f"\n[3/5] Running BFS spiral traversal ...")
    visited_global = set()
    results = []
    network_idx = 0

    # Sort seeds for deterministic output
    sorted_seeds = sorted(seed_mules)

    skipped = 0
    for seed in sorted_seeds:
        # Skip seeds already covered by a previous network traversal
        if seed in visited_global:
            skipped += 1
            continue

        # Run BFS from this seed
        spirals, visited_local = bfs_spirals(G, seed, visited_global)

        # Update global visited set
        visited_global.update(visited_local)

        # Compute verdict
        verdict, reason, spiral_details = compute_verdict(spirals)

        network_idx += 1
        results.append({
            "network_idx": network_idx,
            "seed": seed,
            "verdict": verdict,
            "reason": reason,
            "spiral_details": spiral_details,
            "total_nodes": sum(len(nc) for _, _, nc in spiral_details),
        })

    print(f"       Networks analysed: {network_idx}")
    print(f"       Seeds skipped (already covered): {skipped}")

    # ── Step 4: Print results ──
    print(f"\n[4/5] Spiral analysis results:")

    mule_networks = 0
    clean_networks = 0

    for r in results:
        if r["verdict"] == "MULE":
            mule_networks += 1
        else:
            clean_networks += 1

    # ── Summary ──
    print()
    print("=" * 70)
    print("  SUMMARY")
    print("=" * 70)
    print(f"  Total networks analysed : {len(results)}")
    print(f"  ⚑ MULE networks        : {mule_networks}")
    print(f"  ✓ NON-MULE networks     : {clean_networks}")
    print(f"  Seeds skipped           : {skipped}")
    total_nodes = sum(r["total_nodes"] for r in results)
    print(f"  Total nodes covered     : {total_nodes}")
    print("=" * 70)

    # ── Step 5: Accuracy verification ──
    print(f"\n[5/5] Evaluating accuracy against ground-truth labels ...")
    ground_truth = load_ground_truth()
    evaluate_accuracy(results, ground_truth)

    return results


# -------------------------------------------------------
# ENTRY POINT
# -------------------------------------------------------
if __name__ == "__main__":
    run_spiral_tracking()
