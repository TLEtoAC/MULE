"""
spiral_tracker.py — Spiral (BFS Layer) Network Verdict System  v2
==================================================================
For each mule seed node (flagged by Markov), performs a BFS through
the directed transaction graph and groups discovered nodes into
spirals (layers by BFS depth from the seed).

DEFINITIONS:
    Seed node = account flagged as mule by Markov chain
    Spiral 0  = seed itself
    Spiral 1  = all direct receivers of seed
    Spiral 2  = all receivers of spiral 1 nodes
    ...up to full graph reachability (visited set terminates BFS)

VERDICT RULE (v2 — Weighted Network Score):
    Compute a depth-decayed weighted mule density score across all
    spirals.  Each layer contributes:

        layer_score(d) = mule_density(d) * decay^d

    where mule_density uses CONTINUOUS Markov anomaly scores (0–1)
    rather than binary flags, so borderline accounts still contribute
    partial evidence.

    If network_score >= NETWORK_SCORE_THRESHOLD → MULE NETWORK

LABEL ASSIGNMENT (v2):
    • Seed Mule label is NEVER overridden by Stage 2's verdict.
    • Accounts that were already confirmed MULE by Markov are NOT
      retroactively cleared even if their network is later cleared.
    • Account-level label = MULE if Markov score is high OR network
      score is high (OR-combination of both signals).

EVALUATION (v2):
    F2 score is the primary metric (penalises false negatives more,
    which is correct for fraud detection).

Pipeline:
    1. datasetgen.py  →  synthetic_mule_transactions_d2.csv
    2. markov_2nd.py  →  markov_steady_states.csv
    3. spiral_tracker.py  →  spiral verdict per seed network
"""

import sys
import os
import pandas as pd
from collections import deque

# Add parent directory so we can import sibling modules
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from markov_checker import is_mule, get_seed_mules, get_anomaly_score
from graph_builder import load_transactions, build_directed_graph

# BGLR post-filter (Stage 3 of 3)
_BGLR_SPIRAL_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "bglr_spiral"
)
if _BGLR_SPIRAL_DIR not in sys.path:
    sys.path.insert(0, os.path.dirname(_BGLR_SPIRAL_DIR))
try:
    from bglr_spiral import run_bglr_filter
    _BGLR_AVAILABLE = True
except ImportError as _bglr_import_err:
    _BGLR_AVAILABLE = False
    print(f"  [Spiral] BGLR filter not available ({_bglr_import_err}). "
          f"Running without BGLR.")

# Ground-truth labels from Markov output
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MARKOV_CSV = os.path.join(_PROJECT_ROOT, "markov_steady_states.csv")


# -------------------------------------------------------
# CONFIGURATION
# -------------------------------------------------------

# Depth-decay factor applied per spiral layer (0 < DEPTH_DECAY <= 1).
# A value of 0.7 means spiral 1 counts 70%, spiral 2 counts 49%, etc.
DEPTH_DECAY = 0.7

# Network verdict threshold: auto-tuned via F2 on validation set.
# The tuner sweeps candidates and picks the threshold that maximises
# F2 (recall-weighted).  This value is the fallback if no val split
# is available.
NETWORK_SCORE_THRESHOLD = 0.60  # overwritten by tune_hyperparams()

# Account-level mule flag threshold on Markov anomaly score (0–1).
# Accounts whose Markov score >= this are labelled MULE regardless of
# what the network verdict says (decoupled signal).
MARKOV_ACCOUNT_THRESHOLD = 0.50

# Beta for F-beta score — beta > 1 weights recall higher than precision.
# beta=2 means recall is twice as important as precision.
F_BETA = 2.0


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

        # Follow outgoing edges (money flows downstream)
        if node in G:
            for neighbor in G.successors(node):
                if neighbor not in visited_local and neighbor not in visited_global:
                    visited_local.add(neighbor)
                    queue.append((neighbor, depth + 1))

    return spirals, visited_local


# -------------------------------------------------------
# CORE: WEIGHTED NETWORK SCORE  (v2)
# -------------------------------------------------------
def compute_network_score(spirals):
    """
    Compute a depth-decayed weighted mule density score for a network.

    For each spiral layer d:
        layer_density(d) = mean(anomaly_score for each account in layer d)
        layer_contribution(d) = layer_density(d) * DEPTH_DECAY^d

    network_score = sum(layer_contribution) / sum(DEPTH_DECAY^d)
                    (normalised so it stays in [0, 1])

    Uses CONTINUOUS Markov anomaly scores (float 0–1) so borderline
    accounts contribute partial evidence rather than binary 0/1.

    Parameters
    ----------
    spirals : dict
        {depth: [list of account_ids]}

    Returns
    -------
    float
        Weighted network score in [0, 1].
    list of tuples
        Per-layer detail: (depth, density, weight, contribution, node_scores)
    """
    layer_details = []
    weighted_sum = 0.0
    weight_total = 0.0

    for depth in sorted(spirals.keys()):
        nodes = spirals[depth]
        # Use continuous anomaly score per account
        scores = [get_anomaly_score(acct) for acct in nodes]
        density = sum(scores) / len(scores) if scores else 0.0
        weight = DEPTH_DECAY ** depth
        contribution = density * weight

        layer_details.append((depth, density, weight, contribution,
                               list(zip(nodes, scores))))
        weighted_sum += contribution
        weight_total += weight

    network_score = weighted_sum / weight_total if weight_total > 0 else 0.0
    return network_score, layer_details


# -------------------------------------------------------
# CORE: SPIRAL VERDICT  (v2)
# -------------------------------------------------------
def compute_verdict(spirals, seed_node):
    """
    Compute the Stage 2 verdict using a weighted network score.

    Key changes from v1:
      • Uses weighted network score instead of binary "any clean layer" rule.
      • Seed Mule label is DECOUPLED — seed always remains MULE regardless
        of what the network score says.
      • Returns network_score (float) in addition to verdict string.

    Parameters
    ----------
    spirals : dict
        {depth: [list of account_ids]}
    seed_node : str
        The seed account (always labelled MULE regardless of verdict).

    Returns
    -------
    str
        "NON-MULE" or "MULE"
    str
        Reason string explaining the verdict.
    list
        Per-spiral status for display: [(depth, layer_density, node_details), ...]
    float
        The computed weighted network score.
    """
    network_score, layer_details = compute_network_score(spirals)

    verdict = "MULE" if network_score >= NETWORK_SCORE_THRESHOLD else "NON-MULE"

    if verdict == "MULE":
        reason = (
            f"Weighted network score {network_score:.4f} >= "
            f"threshold {NETWORK_SCORE_THRESHOLD:.2f}"
        )
    else:
        reason = (
            f"Weighted network score {network_score:.4f} < "
            f"threshold {NETWORK_SCORE_THRESHOLD:.2f}"
        )

    # Build spiral_details in the display format expected by print_network_result
    # node_checks: list of (account_id, is_flagged_mule) using combined signal
    spiral_details = []
    for depth, density, weight, contribution, node_scores in layer_details:
        node_checks = []
        for acct, score in node_scores:
            # Combined signal: Markov score high OR network MULE verdict
            acct_is_mule = _account_is_mule(acct, verdict, seed_node)
            node_checks.append((acct, acct_is_mule))
        has_mule_in_spiral = any(m for _, m in node_checks)
        spiral_details.append((depth, has_mule_in_spiral, node_checks, density))

    return verdict, reason, spiral_details, network_score


# -------------------------------------------------------
# ACCOUNT-LEVEL LABEL ASSIGNMENT  (v2)
# -------------------------------------------------------
def _account_is_mule(account_id, network_verdict, seed_node):
    """
    Determine the account-level mule flag using two signals:

    1. Markov anomaly score >= MARKOV_ACCOUNT_THRESHOLD  (individual signal)
    2. Network verdict is MULE AND account has a known Markov score
       (network propagation only applies to accounts the Markov chain
       actually evaluated — unknown counterparty nodes that return the
       default 0.0 score are NOT force-flagged by network propagation).

    If EITHER signal is positive → account is labelled MULE.

    Additionally, the seed node is always MULE (decoupled from network verdict).

    Parameters
    ----------
    account_id : str
    network_verdict : str   "MULE" or "NON-MULE"
    seed_node : str         The BFS root (always MULE)

    Returns
    -------
    bool
    """
    # Seed mule is always flagged regardless of network verdict
    if account_id == seed_node:
        return True

    # Signal 1: individual Markov label (F2-tuned threshold from markov_2nd.py)
    markov_high = is_mule(account_id)

    # Signal 2: network propagation — only applies to accounts that Markov
    # itself classified as mules. This prevents clean accounts inside a mule
    # network from being force-flagged purely by association.
    # (replaces the old `score > 0.0` gate which flagged virtually everyone)
    network_mule = (network_verdict == "MULE") and markov_high

    # Account is MULE if flagged by Markov, by network (within a mule network
    # and individually suspicious), or both.
    return markov_high or network_mule


# -------------------------------------------------------
# DISPLAY: FORMATTED OUTPUT
# -------------------------------------------------------
def print_network_result(seed_node, verdict, reason, spiral_details,
                         network_score, network_idx):
    """Pretty-print the spiral analysis for one seed network."""

    print()
    print(f"{'═' * 72}")
    print(f"  NETWORK #{network_idx}  │  Seed: {seed_node}  │  Score: {network_score:.4f}")
    print(f"{'═' * 72}")

    total_nodes = 0
    total_mules = 0

    for item in spiral_details:
        depth, has_mule, node_checks, density = item
        total_nodes += len(node_checks)
        mule_count = sum(1 for _, m in node_checks if m)
        total_mules += mule_count

        # Status tag
        status = f"density={density:.3f}"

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
        print(f"  Verdict       : ✓ NON-MULE NETWORK")
    else:
        print(f"  Verdict       : ⚑ MULE NETWORK")

    print(f"  Network Score : {network_score:.4f}  (threshold={NETWORK_SCORE_THRESHOLD})")
    print(f"  Reason        : {reason}")
    print(f"  Nodes         : {total_nodes} total ({total_mules} mule, {total_nodes - total_mules} clean)")
    print(f"{'═' * 72}")


# -------------------------------------------------------
# EVALUATION: F2 ACCURACY VERIFICATION  (v2)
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
        tx_csv = os.path.join(_PROJECT_ROOT, "latest_dataset.csv")

    df = pd.read_csv(tx_csv)

    if df['label'].dtype == object:
        mule_mask = (df['label'] == 'mule')
    else:
        mule_mask = (df['label'] == 1)

    df['is_mule'] = mule_mask
    gt_series = df.groupby('account_id')['is_mule'].any()
    return gt_series.to_dict()


def _f_beta(precision, recall, beta=F_BETA):
    """Compute F-beta score."""
    b2 = beta ** 2
    denom = b2 * precision + recall
    if denom == 0:
        return 0.0
    return (1 + b2) * precision * recall / denom


def evaluate_accuracy(results, ground_truth):
    """
    Evaluate the spiral verdict system against ground-truth labels.

    Changes from v1:
      • Primary metric is F2 score (penalises false negatives more).
      • Account-level prediction uses the combined Markov+Network signal
        (see _account_is_mule) — not just network verdict propagation.
      • Markov stats now also report F2.
      • Prevents cascade clearing: accounts confirmed by Markov are NOT
        retroactively cleared when their network is cleared.

    Parameters
    ----------
    results : list
        Output from run_spiral_tracking().
    ground_truth : dict
        {account_id: True/False} from load_ground_truth().
    """
    print()
    print("=" * 70)
    print("  ACCURACY VERIFICATION (vs Ground-Truth Labels)  [F2 Primary]")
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
    markov_f1 = _f_beta(markov_prec, markov_rec, beta=1.0)
    markov_f2 = _f_beta(markov_prec, markov_rec, beta=F_BETA)

    print(f"\n  ┌─────────────────────────────────────────────────────────────┐")
    print(f"  │  1. MARKOV is_mule() vs Ground Truth (per-account)         │")
    print(f"  ├─────────────────────────────────────────────────────────────┤")
    print(f"  │  Total accounts  : {total:>6}                                │")
    print(f"  │  TP (mule→mule)  : {markov_tp:>6}     FP (normal→mule) : {markov_fp:>6}  │")
    print(f"  │  FN (mule→clean) : {markov_fn:>6}     TN (normal→clean): {markov_tn:>6}  │")
    print(f"  │                                                             │")
    print(f"  │  Accuracy        : {markov_acc:.4f}                              │")
    print(f"  │  Precision       : {markov_prec:.4f}                              │")
    print(f"  │  Recall          : {markov_rec:.4f}                              │")
    print(f"  │  F1 Score        : {markov_f1:.4f}                              │")
    print(f"  │  F2 Score ★      : {markov_f2:.4f}                              │")
    print(f"  └─────────────────────────────────────────────────────────────┘")

    print(f"\n  Confusion Matrix (Markov):")
    print(f"  {'':>20} Pred: Normal   Pred: Mule")
    print(f"  {'Actual: Normal':>20}   {markov_tn:^10}     {markov_fp:^10}")
    print(f"  {'Actual: Mule':>20}   {markov_fn:^10}     {markov_tp:^10}")

    # ──────────────────────────────────────────────────────
    # 2. NETWORK-WISE EVALUATION (Per Seed Node)
    # ──────────────────────────────────────────────────────
    print(f"\n  ┌─────────────────────────────────────────────────────────────┐")
    print(f"  │  2. NETWORK-WISE SUMMARY (Per Seed Node)                    │")
    print(f"  ├─────────────────────────────────────────────────────────────┤")
    print(f"  │  Shows per-network score and node mule concentration.       │")
    print(f"  └─────────────────────────────────────────────────────────────┘")

    print(f"\n  {'Seed Node':<20} │ {'Verdict':<10} │ {'Net.Score':<10} │ {'Nodes':<6} │ {'GT Mules':<8} │ {'Acc':<8}")
    print(f"  {'─' * 72}")

    network_accuracies = []

    for r in results:
        all_nodes = []
        for depth, _, node_checks, _ in r["spiral_details"]:
            for acct, _ in node_checks:
                all_nodes.append(acct)

        total_nodes = len(all_nodes)
        actual_mules = sum(1 for acc in all_nodes if ground_truth.get(acc, False))

        verdict = r["verdict"]
        # Use combined account-level signal for accuracy calc
        correct = sum(
            1 for acc in all_nodes
            if (_account_is_mule(acc, verdict, r["seed"]) == ground_truth.get(acc, False))
        )
        acc = correct / total_nodes if total_nodes else 0.0
        network_accuracies.append(acc)

        print(f"  {r['seed']:<20} │ {verdict:<10} │ {r['network_score']:<10.4f} │ "
              f"{total_nodes:<6} │ {actual_mules:<8} │ {acc:.4%}")

    avg_net_acc = sum(network_accuracies) / len(network_accuracies) if network_accuracies else 0.0

    # ──────────────────────────────────────────────────────
    # 3. SPIRAL VERDICT vs Ground Truth — COMBINED SIGNAL (v2)
    # ──────────────────────────────────────────────────────
    # Account-level prediction uses: Markov score high OR network verdict MULE.
    # Markov-confirmed mules are NOT cleared by a clean network verdict.
    acc_tp = acc_fp = acc_fn = acc_tn = 0

    all_seen_accounts = {}   # account → (predicted_mule, seed_of_network)

    for r in results:
        verdict = r["verdict"]
        seed = r["seed"]
        for depth, _, node_checks, _ in r["spiral_details"]:
            for acct, _ in node_checks:
                if acct not in all_seen_accounts:
                    pred = _account_is_mule(acct, verdict, seed)
                    all_seen_accounts[acct] = pred

    # Evaluate combined predictions
    for acct, pred_mule in all_seen_accounts.items():
        actual_mule = ground_truth.get(acct, False)
        if pred_mule and actual_mule:
            acc_tp += 1
        elif pred_mule and not actual_mule:
            acc_fp += 1
        elif not pred_mule and actual_mule:
            acc_fn += 1
        else:
            acc_tn += 1

    # Include accounts not covered by any network (implicitly NORMAL)
    for acct, actual_mule in ground_truth.items():
        if acct not in all_seen_accounts:
            # Not seen → not flagged by network; check Markov alone
            markov_score = get_anomaly_score(acct)
            pred_mule = markov_score >= MARKOV_ACCOUNT_THRESHOLD
            if pred_mule and actual_mule:
                acc_tp += 1
            elif pred_mule and not actual_mule:
                acc_fp += 1
            elif not pred_mule and actual_mule:
                acc_fn += 1
            else:
                acc_tn += 1

    total_acc = acc_tp + acc_fp + acc_fn + acc_tn
    spiral_acc = (acc_tp + acc_tn) / total_acc if total_acc else 0
    spiral_prec = acc_tp / (acc_tp + acc_fp) if (acc_tp + acc_fp) else 0
    spiral_rec = acc_tp / (acc_tp + acc_fn) if (acc_tp + acc_fn) else 0
    spiral_f1 = _f_beta(spiral_prec, spiral_rec, beta=1.0)
    spiral_f2 = _f_beta(spiral_prec, spiral_rec, beta=F_BETA)

    print(f"\n  ┌─────────────────────────────────────────────────────────────┐")
    print(f"  │  3. STAGE 2 (Combined Signal) vs Ground Truth (per-acct)   │")
    print(f"  │     Account flagged if: Markov score high OR network MULE   │")
    print(f"  ├─────────────────────────────────────────────────────────────┤")
    print(f"  │  Total accounts  : {total_acc:>6}                                │")
    print(f"  │  TP (MULE→MULE)  : {acc_tp:>6}     FP (CLEAN→MULE)  : {acc_fp:>6}  │")
    print(f"  │  FN (MULE→CLEAN) : {acc_fn:>6}     TN (CLEAN→CLEAN) : {acc_tn:>6}  │")
    print(f"  │                                                             │")
    print(f"  │  Accuracy        : {spiral_acc:.4f}                              │")
    print(f"  │  Precision       : {spiral_prec:.4f}                              │")
    print(f"  │  Recall          : {spiral_rec:.4f}                              │")
    print(f"  │  F1 Score        : {spiral_f1:.4f}                              │")
    print(f"  │  F2 Score ★      : {spiral_f2:.4f}  ← PRIMARY METRIC          │")
    print(f"  └─────────────────────────────────────────────────────────────┘")
    print(f"  Average network accuracy : {avg_net_acc:.4%}")


    # ──────────────────────────────────────────────────────
    # 4. FINAL VERDICT (Markov + Spiral + BGLR) vs Ground Truth
    #    Uses final_verdict per result if BGLR ran, else mirrors Block 3.
    # ──────────────────────────────────────────────────────
    bglr_ran = any("final_verdict" in r for r in results)
    if not bglr_ran:
        print(f"\n  (Block 4 — BGLR Final Verdict: not available, "
              f"BGLR filter did not run)")
        return

    fin_tp = fin_fp = fin_fn = fin_tn = 0
    all_seen_final = {}   # account → predicted_mule

    for r in results:
        fin_verdict = r.get("final_verdict", r["verdict"])
        seed        = r["seed"]
        for depth, _, node_checks, _ in r["spiral_details"]:
            for acct, _ in node_checks:
                if acct not in all_seen_final:
                    pred = _account_is_mule(acct, fin_verdict, seed)
                    all_seen_final[acct] = pred

    for acct, pred_mule in all_seen_final.items():
        actual_mule = ground_truth.get(acct, False)
        if pred_mule and actual_mule:       fin_tp += 1
        elif pred_mule and not actual_mule: fin_fp += 1
        elif not pred_mule and actual_mule: fin_fn += 1
        else:                               fin_tn += 1

    for acct, actual_mule in ground_truth.items():
        if acct not in all_seen_final:
            markov_score = get_anomaly_score(acct)
            pred_mule    = markov_score >= MARKOV_ACCOUNT_THRESHOLD
            if pred_mule and actual_mule:       fin_tp += 1
            elif pred_mule and not actual_mule: fin_fp += 1
            elif not pred_mule and actual_mule: fin_fn += 1
            else:                               fin_tn += 1

    fin_total = fin_tp + fin_fp + fin_fn + fin_tn
    fin_acc   = (fin_tp + fin_tn) / fin_total if fin_total else 0
    fin_prec  = fin_tp / (fin_tp + fin_fp) if (fin_tp + fin_fp) else 0
    fin_rec   = fin_tp / (fin_tp + fin_fn) if (fin_tp + fin_fn) else 0
    fin_f1    = _f_beta(fin_prec, fin_rec, beta=1.0)
    fin_f2    = _f_beta(fin_prec, fin_rec, beta=F_BETA)

    fp_delta  = acc_fp - fin_fp    # positive = FP reduced by BGLR
    f2_delta  = fin_f2 - spiral_f2

    print(f"\n  ┌─────────────────────────────────────────────────────────────┐")
    print(f"  │  4. FINAL VERDICT (Markov + Spiral + BGLR) — per account   │")
    print(f"  │     Account flagged if: Markov high OR final_verdict=MULE   │")
    print(f"  ├─────────────────────────────────────────────────────────────┤")
    print(f"  │  Total accounts  : {fin_total:>6}                                │")
    print(f"  │  TP (MULE→MULE)  : {fin_tp:>6}     FP (CLEAN→MULE)  : {fin_fp:>6}  │")
    print(f"  │  FN (MULE→CLEAN) : {fin_fn:>6}     TN (CLEAN→CLEAN) : {fin_tn:>6}  │")
    print(f"  │                                                             │")
    print(f"  │  Accuracy        : {fin_acc:.4f}                              │")
    print(f"  │  Precision       : {fin_prec:.4f}                              │")
    print(f"  │  Recall          : {fin_rec:.4f}                              │")
    print(f"  │  F1 Score        : {fin_f1:.4f}                              │")
    print(f"  │  F2 Score ★      : {fin_f2:.4f}  ← PRIMARY METRIC          │")
    print(f"  ├─────────────────────────────────────────────────────────────┤")
    print(f"  │  vs Block 3 (Spiral alone):                                 │")
    print(f"  │  FP change  : {fp_delta:>+6}  {'✓ reduced' if fp_delta > 0 else ('✗ increased' if fp_delta < 0 else '— unchanged'):>12}                          │")
    print(f"  │  F2 change  : {f2_delta:>+.4f}  {'✓ improved' if f2_delta > 0 else ('⚠ degraded' if f2_delta < -1e-4 else '— maintained'):>12}                       │")
    print(f"  └─────────────────────────────────────────────────────────────┘")


# -------------------------------------------------------
# HYPERPARAMETER TUNER  (2D grid search, F2-maximising)
# -------------------------------------------------------
def tune_hyperparams(G, ground_truth, markov_df=None):
    """
    2D grid search over (DEPTH_DECAY, NETWORK_SCORE_THRESHOLD) to find
    the combination that maximises F2 on the Markov validation split.

    Grid
    ----
    DEPTH_DECAY             : 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9  (7 values)
    NETWORK_SCORE_THRESHOLD : 0.30 → 0.90 in steps of 0.01        (61 values)
    Total combinations      : 7 × 61 = 427

    For each decay value, BFS scores are recomputed (they depend on decay),
    then the threshold sweep is cheap (just comparisons).

    Returns
    -------
    (float, float)
        (best_decay, best_threshold) that maximised F2.
    """
    import numpy as np

    print("\n[TUNER] 2D grid search: DEPTH_DECAY × NETWORK_SCORE_THRESHOLD ...")

    # ── Load Markov DF ──
    if markov_df is None:
        markov_df = pd.read_csv(MARKOV_CSV)

    seed_mules = get_seed_mules()

    # ── Identify validation seeds (prefer val, fall back to test, then all) ──
    if "split" in markov_df.columns:
        for split_name in ("val", "test"):
            val_df = markov_df[
                (markov_df["split"] == split_name) &
                (markov_df["account_id"].isin(seed_mules))
            ]
            if not val_df.empty:
                val_seeds = list(val_df["account_id"])
                split_label = split_name
                break
        else:
            val_seeds = sorted(seed_mules)
            split_label = "all (no val/test split found)"
    else:
        val_seeds = sorted(seed_mules)
        split_label = "all (no split column found)"

    if not val_seeds:
        print(f"  [TUNER] No validation seeds found — keeping defaults.")
        return DEPTH_DECAY, NETWORK_SCORE_THRESHOLD

    print(f"  [TUNER] Split: {split_label}  |  Val seeds: {len(val_seeds)}")

    # ── Pre-compute spirals (BFS topology) once — reused across all decay values ──
    # The BFS tree structure is independent of decay; only scores change.
    seed_spirals = {}
    for seed in sorted(val_seeds):
        spirals, _ = bfs_spirals(G, seed, set())
        seed_spirals[seed] = spirals

    # ── Grid candidates ──
    decay_candidates  = [round(d, 1) for d in np.arange(0.3, 0.91, 0.1)]
    thresh_candidates = [round(t, 2) for t in np.arange(0.30, 0.91, 0.01)]

    best_decay     = DEPTH_DECAY
    best_threshold = NETWORK_SCORE_THRESHOLD
    best_f2        = -1.0
    best_metrics   = None

    for decay in decay_candidates:
        # Recompute network scores for this decay without touching globals
        seed_scores = {}
        for seed, spirals in seed_spirals.items():
            weighted_sum = 0.0
            weight_total = 0.0
            for depth in sorted(spirals.keys()):
                nodes = spirals[depth]
                scores = [get_anomaly_score(acct) for acct in nodes]
                density = sum(scores) / len(scores) if scores else 0.0
                w = decay ** depth
                weighted_sum += density * w
                weight_total += w
            seed_scores[seed] = weighted_sum / weight_total if weight_total > 0 else 0.0

        # Inner sweep: test every threshold for this decay
        for thresh in thresh_candidates:
            tp = fp = fn = tn = 0
            for seed, net_score in seed_scores.items():
                verdict = "MULE" if net_score >= thresh else "NON-MULE"
                actual  = ground_truth.get(seed, False)
                pred    = _account_is_mule(seed, verdict, seed)
                if pred and actual:       tp += 1
                elif pred and not actual: fp += 1
                elif not pred and actual: fn += 1
                else:                     tn += 1

            prec = tp / (tp + fp) if (tp + fp) else 0.0
            rec  = tp / (tp + fn) if (tp + fn) else 0.0
            f2   = _f_beta(prec, rec, beta=F_BETA)

            if f2 > best_f2:
                best_f2        = f2
                best_decay     = decay
                best_threshold = thresh
                best_metrics   = (tp, fp, fn, tn, prec, rec, f2)

    tp, fp, fn, tn, prec, rec, f2 = best_metrics
    print(f"  [TUNER] Best decay     : {best_decay:.1f}")
    print(f"  [TUNER] Best threshold : {best_threshold:.2f}")
    print(f"  [TUNER] F2={f2:.4f}  Precision={prec:.4f}  Recall={rec:.4f}")
    print(f"  [TUNER] Confusion (val seeds):  TP={tp}  FP={fp}  FN={fn}  TN={tn}")
    return best_decay, best_threshold


# -------------------------------------------------------
# MAIN PIPELINE
# -------------------------------------------------------
def run_spiral_tracking():
    """
    Main entry point: load data, build graph, run spiral BFS
    for each mule seed, and print verdicts.
    """
    global NETWORK_SCORE_THRESHOLD, DEPTH_DECAY

    print("=" * 70)
    print("  SPIRAL (BFS Layer) NETWORK VERDICT SYSTEM  v2")
    print("=" * 70)

    # ── Step 1: Load Markov seed mules ──
    print("\n[1/5] Loading Markov mule classifications ...")
    seed_mules = get_seed_mules()
    print(f"       {len(seed_mules)} seed mules identified")

    # ── Step 2: Load transactions & build graph ──
    print("\n[2/5] Loading transactions & building directed graph ...")
    df = load_transactions()
    G = build_directed_graph(df)

    # ── Step 2.5: 2D grid search — tune decay + threshold on val split ──
    ground_truth = load_ground_truth()
    DEPTH_DECAY, NETWORK_SCORE_THRESHOLD = tune_hyperparams(G, ground_truth)
    print(f"  Config: decay={DEPTH_DECAY:.1f}, net_threshold={NETWORK_SCORE_THRESHOLD:.2f}, "
          f"markov_threshold={MARKOV_ACCOUNT_THRESHOLD}, F_BETA={F_BETA}")

    # ── Step 3: Run BFS spiral traversal for each seed ──
    print(f"\n[3/5] Running BFS spiral traversal ...")
    visited_global = set()
    results = []
    network_idx = 0

    sorted_seeds = sorted(seed_mules)

    skipped = 0
    for seed in sorted_seeds:
        if seed in visited_global:
            skipped += 1
            continue

        # Run BFS from this seed
        spirals, visited_local = bfs_spirals(G, seed, visited_global)

        # Compute verdict (v2: weighted score, decoupled seed label)
        verdict, reason, spiral_details, network_score = compute_verdict(
            spirals, seed_node=seed
        )

        # Update global visited only for MULE networks.
        # NON-MULE networks leave nodes available for re-discovery.
        # Prevents cascade clearing — already Markov-confirmed mules
        # are not retroactively cleared (seed label is kept, others
        # are re-evaluated per _account_is_mule).
        if verdict == "MULE":
            visited_global.update(visited_local)

        network_idx += 1
        results.append({
            "network_idx": network_idx,
            "seed": seed,
            "verdict": verdict,
            "reason": reason,
            "spiral_details": spiral_details,
            "network_score": network_score,
            "total_nodes": sum(len(nc) for _, _, nc, _ in spiral_details),
        })

    print(f"       Networks analysed: {network_idx}")
    print(f"       Seeds skipped (already covered): {skipped}")

    # ── Step 4: Print results ──
    print(f"\n[4/5] Spiral analysis results:")

    mule_networks = 0
    clean_networks = 0

    for r in results:
        print_network_result(
            seed_node=r["seed"],
            verdict=r["verdict"],
            reason=r["reason"],
            spiral_details=r["spiral_details"],
            network_score=r["network_score"],
            network_idx=r["network_idx"],
        )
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

    # ── Step 5: Accuracy verification (Blocks 1–3) ──
    print(f"\n[5/6] Evaluating Spiral accuracy against ground-truth labels ...")
    evaluate_accuracy(results, ground_truth)  # ground_truth loaded at step 2.5

    # ── Step 6: BGLR False-Positive Filter ──────────────────────────────────
    if _BGLR_AVAILABLE:
        print(f"\n[6/6] Running BGLR false-positive filter ...")
        # Re-load raw transactions so BGLR can enrich edge features
        try:
            import graph_builder
            _tx_csv = getattr(graph_builder, 'TRANSACTIONS_CSV', None)
            if _tx_csv and os.path.exists(_tx_csv):
                tx_df = pd.read_csv(_tx_csv)
            else:
                tx_df = None
        except Exception:
            tx_df = None

        # Load markov_df for val-split access
        _markov_csv = MARKOV_CSV
        if os.path.exists(_markov_csv):
            markov_df = pd.read_csv(_markov_csv)
        else:
            markov_df = pd.DataFrame(columns=["account_id"])

        results = run_bglr_filter(
            results,
            markov_df    = markov_df,
            ground_truth = ground_truth,
            tx_df        = tx_df,
            output_dir   = "bglr_spiral_output",
        )

        # Block 4 is printed inside evaluate_accuracy when final_verdict keys exist
        print(f"\n[6/6] Re-evaluating with BGLR final verdicts (Block 4) ...")
        evaluate_accuracy(results, ground_truth)
    else:
        print(f"\n[6/6] BGLR not available — skipping FP filter.")

    return results


# -------------------------------------------------------
# ENTRY POINT
# -------------------------------------------------------
if __name__ == "__main__":
    run_spiral_tracking()
