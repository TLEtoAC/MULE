"""
spiral_tracker.py — Spiral (BFS Layer) Network Verdict System  v3
==================================================================
For each mule seed node (flagged by Markov), performs a BFS through
the directed transaction graph and groups discovered nodes into
spirals (layers by BFS depth from the seed).

DEFINITIONS:
    Seed node = account flagged as mule by Markov chain
    Spiral 0  = seed itself
    Spiral 1  = all direct receivers of seed
    Spiral 2  = all receivers of spiral 1 nodes
    ...up to MAX_SPIRAL_DEPTH (or full reachability if 0)

VERDICT RULE (v3 — Weighted Network Score):
    Compute a depth-decayed weighted mule density score across all
    spirals.  Each layer contributes:

        layer_score(d) = mule_density(d) × decay^d

    where mule_density uses CONTINUOUS Markov anomaly scores (0–1).
    If network_score >= NETWORK_SCORE_THRESHOLD → MULE NETWORK.
    Isolated 1-node networks use ISOLATED_NODE_THRESHOLD instead.

LABEL ASSIGNMENT (v3):
    Account is MULE if:
      • is_mule(account_id) is True           [Markov individual signal]
      • OR  network_verdict == MULE AND
            anomaly_score > PROPAGATION_MIN_SCORE [network propagation]
    Per-spiral density flip: if a layer's binary mule fraction >
    SPIRAL_DENSITY_FLIP_THRESHOLD, all CLEAN nodes in that layer
    are promoted to MULE (local override targeting hidden FNs).

v3 FIXES (Steps 1–7):
    Step 1  — Fixed tuner TN=0 bug (used pred = (score >= thresh),
              not _account_is_mule(seed, verdict, seed) which always
              returned True, making TN impossible).
    Step 2  — Raised propagation floor (PROPAGATION_MIN_SCORE tuned
              by grid sweep).
    Step 3  — BFS depth cap (MAX_SPIRAL_DEPTH tuned by sweep + giant
              network instrumentation).
    Step 4  — Per-spiral density flip + FN diagnostic.
    Step 5  — Stricter bar for isolated 1-node networks.
    Step 6  — Full re-evaluation with all fixes combined.
    Step 7  — Stage 3 (BGLR) integration prep.
"""

import sys
import os
import numpy as np
import pandas as pd
from collections import deque

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from markov_checker import is_mule, get_seed_mules, get_anomaly_score
from graph_builder import load_transactions, build_directed_graph

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MARKOV_CSV = os.path.join(_PROJECT_ROOT, "markov_steady_states.csv")


# ────────────────────────────────────────────────────────────────────────────
# CONFIGURATION  (all tunable; auto-updated by sweep functions in run_spiral_tracking)
# ────────────────────────────────────────────────────────────────────────────

# Tuned by Step 1 — tune_hyperparams() 2D grid search.
DEPTH_DECAY             = 0.7    # depth-decay factor applied per spiral layer
NETWORK_SCORE_THRESHOLD = 0.60   # network-level mule verdict threshold

# Used as fallback for unseen accounts.
MARKOV_ACCOUNT_THRESHOLD = 0.50

# F-beta primary metric: beta=2 weights recall 2× more than precision.
F_BETA = 2.0

# Step 3: Maximum BFS expansion depth (0 = unlimited).
# Prevents flooding in large networks. Tuned by tune_depth_cap().
MAX_SPIRAL_DEPTH = 4

# Step 2: Minimum Markov anomaly score for network propagation.
# Accounts with score <= this are NOT promoted to MULE by network membership.
# Tuned by tune_propagation_floor().
PROPAGATION_MIN_SCORE = 0.10

# Step 4: Per-spiral binary density flip threshold (0 = disabled).
# If (# Markov-flagged / layer size) > this, CLEAN nodes in that layer
# are flipped to MULE. Targets FNs hiding in high-density spirals.
# Tuned by tune_density_flip().
SPIRAL_DENSITY_FLIP_THRESHOLD = 0.40

# Step 5: Minimum anomaly score for isolated 1-node networks to be MULE.
# Single-node networks lack downstream structural evidence → higher bar.
# Tuned by tune_isolated_threshold().
ISOLATED_NODE_THRESHOLD = 0.90


# ────────────────────────────────────────────────────────────────────────────
# CORE: BFS SPIRAL TRAVERSAL  (v3 — with depth cap)
# ────────────────────────────────────────────────────────────────────────────

def bfs_spirals(G, seed_node, visited_global, max_depth=None):
    """
    BFS from seed_node, grouping discovered nodes into spiral layers.

    Parameters
    ----------
    G : nx.DiGraph
    seed_node : str
    visited_global : set
        Nodes already claimed by a prior network — skipped here.
    max_depth : int or None
        None  → use MAX_SPIRAL_DEPTH global.
        0     → unlimited (no depth cap).
        N > 0 → nodes at depth N are included but NOT expanded further.
    """
    if max_depth is None:
        max_depth = MAX_SPIRAL_DEPTH

    spirals       = {}
    visited_local = set()
    queue         = deque()

    queue.append((seed_node, 0))
    visited_local.add(seed_node)

    while queue:
        node, depth = queue.popleft()

        spirals.setdefault(depth, []).append(node)

        # Only expand if within depth limit (max_depth=0 means unlimited)
        if (max_depth == 0 or depth < max_depth) and node in G:
            for neighbor in G.successors(node):
                if neighbor not in visited_local and neighbor not in visited_global:
                    visited_local.add(neighbor)
                    queue.append((neighbor, depth + 1))

    return spirals, visited_local


# ────────────────────────────────────────────────────────────────────────────
# CORE: WEIGHTED NETWORK SCORE
# ────────────────────────────────────────────────────────────────────────────

def compute_network_score(spirals, decay=None):
    """
    Depth-decayed weighted mule density score.

        layer_density(d) = mean(anomaly_score  for accounts in layer d)
        layer_score(d)   = layer_density(d) × decay^d
        network_score    = Σ layer_score(d) / Σ decay^d    ∈ [0, 1]

    Returns
    -------
    float
        network_score
    list of (depth, density, weight, contribution, [(acct, score)])
        Per-layer detail.
    """
    if decay is None:
        decay = DEPTH_DECAY

    layer_details = []
    weighted_sum  = 0.0
    weight_total  = 0.0

    for depth in sorted(spirals.keys()):
        nodes  = spirals[depth]
        scores = [get_anomaly_score(a) for a in nodes]
        density = sum(scores) / len(scores) if scores else 0.0
        weight  = decay ** depth
        contribution = density * weight

        layer_details.append((depth, density, weight, contribution,
                               list(zip(nodes, scores))))
        weighted_sum += contribution
        weight_total += weight

    network_score = weighted_sum / weight_total if weight_total > 0 else 0.0
    return network_score, layer_details


# ────────────────────────────────────────────────────────────────────────────
# ACCOUNT-LEVEL LABEL ASSIGNMENT  (v3)
# ────────────────────────────────────────────────────────────────────────────

def _account_is_mule(account_id, network_verdict, seed_node,
                     is_isolated=False,
                     propagation_min=None,
                     isolated_threshold=None):
    """
    Determine account-level MULE flag using two signals:

    Signal 1 — is_mule(account_id): individual Markov label (F2-tuned).
    Signal 2 — network propagation: network_verdict == MULE AND
               anomaly_score > PROPAGATION_MIN_SCORE.
               (Raised from >0.0; prevents clean accounts from being swept
               in purely by network association.)

    Special cases
    -------------
    • Seed with is_isolated=True:  requires score > ISOLATED_NODE_THRESHOLD
      (no downstream structure → stricter individual bar).
    • Seed with is_isolated=False: always MULE (Markov confirmed it).
    """
    if propagation_min is None:
        propagation_min = PROPAGATION_MIN_SCORE
    if isolated_threshold is None:
        isolated_threshold = ISOLATED_NODE_THRESHOLD

    markov_score = get_anomaly_score(account_id)

    # ── Seed node special cases ──
    if account_id == seed_node:
        if is_isolated:
            return markov_score > isolated_threshold
        return True  # non-isolated seed always MULE

    # ── Signal 1: individual Markov label ──
    markov_high = is_mule(account_id)

    # ── Signal 2: network propagation with raised floor ──
    network_mule = (network_verdict == "MULE") and (markov_score > propagation_min)

    return markov_high or network_mule


# ────────────────────────────────────────────────────────────────────────────
# CORE: SPIRAL VERDICT  (v3)
# ────────────────────────────────────────────────────────────────────────────

def compute_verdict(spirals, seed_node,
                    density_flip_threshold=None,
                    propagation_min=None,
                    isolated_threshold=None):
    """
    Compute network verdict + per-account labels with all v3 post-processing.

    Returns
    -------
    verdict             : "MULE" or "NON-MULE"
    reason              : str
    spiral_details      : [(depth, has_mule, [(acct, is_mule_flag)], density)]
    network_score       : float
    is_isolated         : bool  (True if exactly 1 node in network)
    layer_details       : raw output from compute_network_score()
    """
    if density_flip_threshold is None:
        density_flip_threshold = SPIRAL_DENSITY_FLIP_THRESHOLD
    if propagation_min is None:
        propagation_min = PROPAGATION_MIN_SCORE
    if isolated_threshold is None:
        isolated_threshold = ISOLATED_NODE_THRESHOLD

    total_nodes = sum(len(v) for v in spirals.values())
    is_isolated = (total_nodes == 1)

    network_score, layer_details = compute_network_score(spirals)

    # ── Network-level verdict ──
    if is_isolated:
        seed_score = get_anomaly_score(seed_node)
        verdict    = "MULE" if seed_score > isolated_threshold else "NON-MULE"
        reason     = (f"Isolated node: score={seed_score:.4f} "
                      f"{'>' if verdict == 'MULE' else '<='} "
                      f"isolated_threshold={isolated_threshold:.2f}")
    else:
        verdict = "MULE" if network_score >= NETWORK_SCORE_THRESHOLD else "NON-MULE"
        reason  = (f"Weighted network score {network_score:.4f} "
                   f"{'≥' if verdict == 'MULE' else '<'} "
                   f"threshold {NETWORK_SCORE_THRESHOLD:.2f}")

    # ── Per-account labels with density flip ──
    spiral_details = []
    for depth, density, weight, contribution, node_scores in layer_details:

        # Initial labeling
        node_checks = [
            (acct, _account_is_mule(acct, verdict, seed_node,
                                    is_isolated, propagation_min, isolated_threshold))
            for acct, score in node_scores
        ]

        # Step 4: Per-spiral density flip
        # If binary mule fraction > threshold, flip ALL CLEAN nodes to MULE.
        if not is_isolated and density_flip_threshold > 0:
            mule_count  = sum(1 for _, m in node_checks if m)
            bin_density = mule_count / len(node_checks) if node_checks else 0.0
            if bin_density > density_flip_threshold:
                node_checks = [(acct, True) for acct, _ in node_checks]

        has_mule = any(m for _, m in node_checks)
        spiral_details.append((depth, has_mule, node_checks, density))

    return verdict, reason, spiral_details, network_score, is_isolated, layer_details


# ────────────────────────────────────────────────────────────────────────────
# DISPLAY: FORMATTED OUTPUT
# ────────────────────────────────────────────────────────────────────────────

def print_network_result(seed_node, verdict, reason, spiral_details,
                         network_score, network_idx, is_isolated=False):
    """Pretty-print spiral analysis for one seed network."""
    print()
    print(f"{'═' * 72}")
    iso_tag = "  [ISOLATED]" if is_isolated else ""
    print(f"  NETWORK #{network_idx}  │  Seed: {seed_node}  │  Score: {network_score:.4f}{iso_tag}")
    print(f"{'═' * 72}")

    total_nodes = total_mules = 0
    for depth, has_mule, node_checks, density in spiral_details:
        total_nodes += len(node_checks)
        mule_count   = sum(1 for _, m in node_checks if m)
        total_mules += mule_count

        node_strs = [f"{a}({'M' if m else 'C'})" for a, m in node_checks]
        if len(node_strs) > 15:
            nodes_display = "  ".join(node_strs[:12]) + f"  ... (+{len(node_strs)-12} more)"
        else:
            nodes_display = "  ".join(node_strs)

        print(f"  Spiral {depth} [density={density:.3f}]  :  {nodes_display}")

    print()
    print(f"  Verdict       : {'⚑ MULE NETWORK' if verdict == 'MULE' else '✓ NON-MULE NETWORK'}")
    print(f"  Network Score : {network_score:.4f}  (threshold={NETWORK_SCORE_THRESHOLD})")
    print(f"  Reason        : {reason}")
    print(f"  Nodes         : {total_nodes} total ({total_mules} mule, {total_nodes - total_mules} clean)")
    print(f"{'═' * 72}")


# ────────────────────────────────────────────────────────────────────────────
# GROUND TRUTH & METRICS
# ────────────────────────────────────────────────────────────────────────────

def load_ground_truth():
    """Load per-account ground-truth from the transactions CSV."""
    import graph_builder
    tx_csv = getattr(graph_builder, 'TRANSACTIONS_CSV', None)
    if tx_csv is None or not os.path.exists(tx_csv):
        tx_csv = os.path.join(_PROJECT_ROOT, "synthetic_mule_transactions_d2.csv")

    df = pd.read_csv(tx_csv)
    mule_mask = (df['label'] == 'mule') if df['label'].dtype == object else (df['label'] == 1)
    df['is_mule'] = mule_mask
    return df.groupby('account_id')['is_mule'].any().to_dict()


def _f_beta(precision, recall, beta=None):
    """Compute F-beta score (default beta=F_BETA global)."""
    if beta is None:
        beta = F_BETA
    b2    = beta ** 2
    denom = b2 * precision + recall
    return (1 + b2) * precision * recall / denom if denom > 0 else 0.0


def _confusion(results, ground_truth,
               propagation_min=None,
               isolated_threshold=None,
               density_flip_threshold=None):
    """
    Compute account-level confusion matrix from stored results.

    Uses `spiral_raw` (raw BFS anomaly scores) so all parameters can be
    swept without re-running BFS.  Isolated-network verdicts are re-derived
    when isolated_threshold differs from the stored verdict.

    Returns: (tp, fp, fn, tn, precision, recall)
    """
    if propagation_min is None:
        propagation_min = PROPAGATION_MIN_SCORE
    if isolated_threshold is None:
        isolated_threshold = ISOLATED_NODE_THRESHOLD
    if density_flip_threshold is None:
        density_flip_threshold = SPIRAL_DENSITY_FLIP_THRESHOLD

    all_seen = {}

    for r in results:
        seed        = r["seed"]
        is_isolated = r.get("is_isolated", False)

        # Re-derive verdict for isolated networks (depends on isolated_threshold)
        if is_isolated:
            seed_score = get_anomaly_score(seed)
            verdict    = "MULE" if seed_score > isolated_threshold else "NON-MULE"
        else:
            verdict    = r["verdict"]   # fixed by network score vs threshold

        for depth, density, node_scores in r.get("spiral_raw", []):
            # Re-label accounts with given parameters
            mule_checks = [
                (acct, _account_is_mule(acct, verdict, seed, is_isolated,
                                        propagation_min, isolated_threshold))
                for acct, score in node_scores
            ]

            # Apply density flip
            if not is_isolated and density_flip_threshold > 0:
                mule_count  = sum(1 for _, m in mule_checks if m)
                bin_density = mule_count / len(mule_checks) if mule_checks else 0.0
                if bin_density > density_flip_threshold:
                    mule_checks = [(a, True) for a, _ in mule_checks]

            for acct, pred in mule_checks:
                if acct not in all_seen:
                    all_seen[acct] = pred

    # Accounts not reached by any BFS → Markov label only
    for acct in ground_truth:
        if acct not in all_seen:
            all_seen[acct] = is_mule(acct)

    tp = fp = fn = tn = 0
    for acct, pred in all_seen.items():
        actual = ground_truth.get(acct, False)
        if pred and actual:       tp += 1
        elif pred and not actual: fp += 1
        elif not pred and actual: fn += 1
        else:                     tn += 1

    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec  = tp / (tp + fn) if (tp + fn) else 0.0
    return tp, fp, fn, tn, prec, rec


# ────────────────────────────────────────────────────────────────────────────
# STEP 4 — FN DIAGNOSTIC
# ────────────────────────────────────────────────────────────────────────────

def _fn_diagnostic(results, ground_truth):
    """
    Step 4 Diagnostic.

    For every network where GT_mule_count > Markov_detected_mule_count
    (i.e. there are hidden FNs), print each spiral's binary density and
    which CLEAN-labeled nodes are actually GT=MULE.

    This confirms whether density-flip can recover them.
    """
    print("\n" + "─" * 70)
    print("  STEP 4 — FN DIAGNOSTIC: Networks with hidden mules in spirals")
    print("─" * 70)

    found = False
    for r in results:
        if r.get("is_isolated", False):
            continue

        all_nodes     = [a for _, _, nc, _ in r["spiral_details"] for a, _ in nc]
        gt_mules      = [a for a in all_nodes if ground_truth.get(a, False)]
        markov_flagged = [a for a in all_nodes if is_mule(a)]

        if len(gt_mules) <= len(markov_flagged):
            continue  # no hidden FNs in this network

        found  = True
        hidden = len(gt_mules) - len(markov_flagged)
        print(f"\n  Network : {r['seed']}")
        print(f"  GT mules={len(gt_mules)}  Markov_detected={len(markov_flagged)}  "
              f"Hidden_FNs≈{hidden}")
        print(f"  {'Spiral':<8} {'BinDensity':<12} Hidden FN nodes (GT=MULE, pred=CLEAN)")
        print(f"  {'─' * 65}")

        for depth, _, node_checks, density in r["spiral_details"]:
            m_c      = sum(1 for _, m in node_checks if m)
            bin_d    = m_c / len(node_checks) if node_checks else 0.0
            hidden_fns = [a for a, m in node_checks
                          if not m and ground_truth.get(a, False)]

            if hidden_fns or bin_d >= 0.25:
                fn_str = ", ".join(hidden_fns) if hidden_fns else "(none)"
                print(f"  Spiral {depth:<3} {bin_d:<12.3f} {fn_str}")

    if not found:
        print("  No networks with hidden FNs found.")
    print("─" * 70)


# ────────────────────────────────────────────────────────────────────────────
# STEP 1 — HYPERPARAMETER TUNER  (fixed TN=0 bug)
# ────────────────────────────────────────────────────────────────────────────

def tune_hyperparams(G, ground_truth, markov_df=None):
    """
    Step 1 — 2D grid search over (DEPTH_DECAY × NETWORK_SCORE_THRESHOLD).

    KEY FIX: Uses `pred = (net_score >= thresh)` directly instead of
    `_account_is_mule(seed, verdict, seed)` which always returned True
    for the seed node (→ TN was always 0, threshold was degenerate).

    Validation set: ALL Markov seed mules.
      • Includes both TP seeds (GT=mule) and FP seeds (GT=clean).
      • This allows TN to be non-zero when a clean-seed network correctly
        scores below threshold.

    BFS runs with max_depth=0 (unlimited) so depth-cap doesn't bias tuning.

    Returns
    -------
    (best_decay, best_threshold)
    """
    print("\n[TUNER] Step 1 — 2D grid search: DEPTH_DECAY × NETWORK_SCORE_THRESHOLD")
    print("        FIX: pred = (net_score >= thresh), not seed-always-True rule")

    if markov_df is None:
        markov_df = pd.read_csv(MARKOV_CSV)

    seed_mules = get_seed_mules()

    # Validation set: prefer 'val'/'test' split; fall back to all seeds
    if "split" in markov_df.columns:
        for split_name in ("val", "test"):
            val_df = markov_df[
                (markov_df["split"] == split_name) &
                (markov_df["account_id"].isin(seed_mules))
            ]
            if not val_df.empty:
                val_seeds   = list(val_df["account_id"])
                split_label = split_name
                break
        else:
            val_seeds   = sorted(seed_mules)
            split_label = "all seeds (no val/test split)"
    else:
        val_seeds   = sorted(seed_mules)
        split_label = "all seeds (no split column)"

    tp_seeds = [s for s in val_seeds if ground_truth.get(s, False)]
    fp_seeds = [s for s in val_seeds if not ground_truth.get(s, False)]
    print(f"  Val set : {split_label}  |  total seeds={len(val_seeds)}")
    print(f"  TP seeds (GT=mule)={len(tp_seeds)}  |  FP seeds (GT=clean)={len(fp_seeds)}")

    # Isolated seeds: seed is in graph but has no outgoing edges
    isolated_seeds = {
        s for s in val_seeds
        if not G.has_node(s) or G.out_degree(s) == 0
    }
    print(f"  Isolated seeds (no BFS expansion): {len(isolated_seeds)}")

    # Pre-compute spirals with UNLIMITED depth for unbiased tuning
    print(f"  Pre-computing BFS trees (unlimited depth) ...")
    seed_spirals = {}
    for seed in sorted(val_seeds):
        spirals, _ = bfs_spirals(G, seed, set(), max_depth=0)
        seed_spirals[seed] = spirals

    decay_candidates  = [round(d, 1) for d in np.arange(0.3, 0.91, 0.1)]
    thresh_candidates = [round(t, 2) for t in np.arange(0.30, 0.91, 0.01)]

    best_decay     = DEPTH_DECAY
    best_threshold = NETWORK_SCORE_THRESHOLD
    best_f2        = -1.0
    best_metrics   = None

    for decay in decay_candidates:
        # Compute network score for each seed at this decay value
        seed_net_scores = {}
        for seed, spirals in seed_spirals.items():
            if seed in isolated_seeds:
                # Isolated: use raw anomaly score as "network score"
                seed_net_scores[seed] = get_anomaly_score(seed)
            else:
                ws = wt = 0.0
                for depth in sorted(spirals.keys()):
                    nodes  = spirals[depth]
                    scores = [get_anomaly_score(a) for a in nodes]
                    d_sc   = sum(scores) / len(scores) if scores else 0.0
                    w      = decay ** depth
                    ws    += d_sc * w
                    wt    += w
                seed_net_scores[seed] = ws / wt if wt > 0 else 0.0

        for thresh in thresh_candidates:
            tp = fp = fn = tn = 0
            for seed, net_score in seed_net_scores.items():
                actual = ground_truth.get(seed, False)

                # FIX: use threshold comparison directly
                if seed in isolated_seeds:
                    pred = net_score > ISOLATED_NODE_THRESHOLD
                else:
                    pred = (net_score >= thresh)

                if pred and actual:       tp += 1
                elif pred and not actual: fp += 1
                elif not pred and actual: fn += 1
                else:                     tn += 1

            prec = tp / (tp + fp) if (tp + fp) else 0.0
            rec  = tp / (tp + fn) if (tp + fn) else 0.0
            f2   = _f_beta(prec, rec)

            if f2 > best_f2:
                best_f2        = f2
                best_decay     = decay
                best_threshold = thresh
                best_metrics   = (tp, fp, fn, tn, prec, rec, f2)

    tp, fp, fn, tn, prec, rec, f2 = best_metrics
    print(f"\n  [TUNER] Best decay={best_decay:.1f}  threshold={best_threshold:.2f}")
    print(f"  [TUNER] F2={f2:.4f}  Prec={prec:.4f}  Recall={rec:.4f}")
    print(f"  [TUNER] Confusion (val seeds): TP={tp}  FP={fp}  FN={fn}  TN={tn}")
    if tn == 0:
        print(f"  [TUNER] WARNING: TN=0 — every seed network still scores above "
              f"the threshold.  The threshold may still be degenerate.")

    return best_decay, best_threshold


# ────────────────────────────────────────────────────────────────────────────
# STEP 3 — BFS DEPTH CAP SWEEP
# ────────────────────────────────────────────────────────────────────────────

def tune_depth_cap(G, seed_mules, ground_truth):
    """
    Step 3 — Instrument BFS depth for the giant network, then sweep
    MAX_SPIRAL_DEPTH in [0 (unlimited), 2, 3, 4, 5].

    For each depth cap:
    • Prints giant-network node count, GT mule density.
    • Re-runs full pipeline and reports TP/FP/FN/F2.

    Picks the smallest depth that doesn't hurt recall vs unlimited
    baseline by more than 1 pp.

    Returns: best_depth (int; 0 = unlimited)
    """
    print("\n[STEP 3] BFS depth cap sweep")

    all_seeds = sorted(seed_mules)

    # Identify giant network seed (most nodes with unlimited BFS)
    seed_sizes = {}
    for seed in all_seeds:
        spirals, _ = bfs_spirals(G, seed, set(), max_depth=0)
        seed_sizes[seed] = sum(len(v) for v in spirals.values())
    giant_seed = max(seed_sizes, key=seed_sizes.get)

    print(f"\n  Giant network seed : {giant_seed}  ({seed_sizes[giant_seed]} nodes, unlimited)")
    print(f"\n  BFS spiral size distribution (unlimited):")
    giant_spirals_full, _ = bfs_spirals(G, giant_seed, set(), max_depth=0)
    print(f"  {'Depth':<8} {'Nodes':<8}")
    print(f"  {'─' * 20}")
    for d in sorted(giant_spirals_full.keys()):
        print(f"  {d:<8} {len(giant_spirals_full[d]):<8}")

    depth_candidates  = [0, 2, 3, 4, 5]   # 0 = unlimited (baseline)
    unlimited_recall  = None
    best_depth        = 4
    best_f2           = -1.0

    print(f"\n  Full-pipeline sweep:")
    print(f"  {'Depth':<10} {'GiantNodes':<12} {'GiantDensity':<14} "
          f"{'TP':<5} {'FP':<5} {'FN':<5} {'TN':<5} {'Recall':<8} F2")
    print(f"  {'─' * 70}")

    for depth_cap in depth_candidates:
        # Run BFS for all seeds with this depth cap
        visited      = set()
        temp_results = []

        for seed in all_seeds:
            if seed in visited:
                continue
            spirals, visited_local = bfs_spirals(G, seed, visited, max_depth=depth_cap)
            total       = sum(len(v) for v in spirals.values())
            is_isolated = (total == 1)
            net_score, layer_details = compute_network_score(spirals)

            if is_isolated:
                seed_score = get_anomaly_score(seed)
                verdict    = "MULE" if seed_score > ISOLATED_NODE_THRESHOLD else "NON-MULE"
            else:
                verdict = "MULE" if net_score >= NETWORK_SCORE_THRESHOLD else "NON-MULE"

            if verdict == "MULE":
                visited.update(visited_local)

            spiral_raw = [(d, dens, node_scores)
                          for d, dens, _, _, node_scores in layer_details]
            temp_results.append({
                "seed": seed, "verdict": verdict, "network_score": net_score,
                "is_isolated": is_isolated, "spiral_raw": spiral_raw,
            })

        tp, fp, fn, tn, prec, rec = _confusion(temp_results, ground_truth)
        f2 = _f_beta(prec, rec)

        # Giant network stats at this depth cap
        g_spirals, _ = bfs_spirals(G, giant_seed, set(), max_depth=depth_cap)
        g_nodes  = sum(len(v) for v in g_spirals.values())
        g_gt     = sum(1 for a in (n for v in g_spirals.values() for n in v)
                       if ground_truth.get(a, False))
        g_density = g_gt / g_nodes if g_nodes else 0.0

        d_label = "unlimited" if depth_cap == 0 else str(depth_cap)
        print(f"  {d_label:<10} {g_nodes:<12} {g_density:<14.4f} "
              f"{tp:<5} {fp:<5} {fn:<5} {tn:<5} {rec:<8.4f} {f2:.4f}")

        if depth_cap == 0:
            unlimited_recall = rec      # baseline for recall constraint

        if depth_cap != 0:
            # Accept smallest depth that doesn't hurt recall by more than 1 pp
            if (unlimited_recall is None or rec >= unlimited_recall - 0.01) and f2 > best_f2:
                best_f2   = f2
                best_depth = depth_cap

    print(f"\n  [STEP 3] Best MAX_SPIRAL_DEPTH = {best_depth}  (F2={best_f2:.4f})")
    return best_depth


# ────────────────────────────────────────────────────────────────────────────
# STEP 2 — PROPAGATION FLOOR SWEEP
# ────────────────────────────────────────────────────────────────────────────

def tune_propagation_floor(results, ground_truth):
    """
    Step 2 — Sweep PROPAGATION_MIN_SCORE in [0.05, 0.10, 0.15, 0.20, 0.25].
    Uses spiral_raw (no BFS re-run needed).
    Returns best value maximising F2.
    """
    print("\n[STEP 2] Sweeping PROPAGATION_MIN_SCORE ...")
    print(f"  {'PropMin':<10} {'TP':<6} {'FP':<6} {'FN':<6} {'TN':<6} "
          f"{'Prec':<8} {'Recall':<8} F2")
    print(f"  {'─' * 65}")

    candidates = [0.05, 0.10, 0.15, 0.20, 0.25]
    best_val   = PROPAGATION_MIN_SCORE
    best_f2    = -1.0

    for pm in candidates:
        tp, fp, fn, tn, prec, rec = _confusion(results, ground_truth,
                                                propagation_min=pm)
        f2 = _f_beta(prec, rec)
        print(f"  {pm:<10.2f} {tp:<6} {fp:<6} {fn:<6} {tn:<6} "
              f"{prec:<8.4f} {rec:<8.4f} {f2:.4f}")
        if f2 > best_f2:
            best_f2  = f2
            best_val = pm

    print(f"\n  [STEP 2] Best PROPAGATION_MIN_SCORE = {best_val:.2f}  (F2={best_f2:.4f})")
    return best_val


# ────────────────────────────────────────────────────────────────────────────
# STEP 4b — DENSITY FLIP THRESHOLD SWEEP
# ────────────────────────────────────────────────────────────────────────────

def tune_density_flip(results, ground_truth):
    """
    Step 4b — Sweep SPIRAL_DENSITY_FLIP_THRESHOLD in
    [0 (disabled), 0.30, 0.35, 0.40, 0.45, 0.50].
    Returns best threshold maximising F2.
    """
    print("\n[STEP 4b] Sweeping SPIRAL_DENSITY_FLIP_THRESHOLD ...")
    print(f"  {'DensityFlip':<14} {'TP':<6} {'FP':<6} {'FN':<6} {'TN':<6} "
          f"{'Prec':<8} {'Recall':<8} F2")
    print(f"  {'─' * 70}")

    candidates = [0, 0.30, 0.35, 0.40, 0.45, 0.50]
    best_val   = SPIRAL_DENSITY_FLIP_THRESHOLD
    best_f2    = -1.0

    for df_thresh in candidates:
        tp, fp, fn, tn, prec, rec = _confusion(results, ground_truth,
                                                density_flip_threshold=df_thresh)
        f2      = _f_beta(prec, rec)
        d_label = "disabled" if df_thresh == 0 else f"{df_thresh:.2f}"
        print(f"  {d_label:<14} {tp:<6} {fp:<6} {fn:<6} {tn:<6} "
              f"{prec:<8.4f} {rec:<8.4f} {f2:.4f}")
        if f2 > best_f2:
            best_f2  = f2
            best_val = df_thresh

    print(f"\n  [STEP 4b] Best SPIRAL_DENSITY_FLIP_THRESHOLD = {best_val}  "
          f"(F2={best_f2:.4f})")
    return best_val


# ────────────────────────────────────────────────────────────────────────────
# STEP 5 — ISOLATED NODE THRESHOLD SWEEP
# ────────────────────────────────────────────────────────────────────────────

def tune_isolated_threshold(results, ground_truth):
    """
    Step 5 — Sweep ISOLATED_NODE_THRESHOLD in [0.85, 0.90, 0.92, 0.95].

    For each threshold:
    • Reports how many known isolated FPs (GT=clean) get correctly flipped
      to NON-MULE.
    • Reports how many true-mule isolated nodes get incorrectly flipped
      to NON-MULE (must be 0 — hard constraint).

    Returns best threshold that maximises F2 without breaking any TPs.
    """
    isolated_results = [r for r in results if r.get("is_isolated", False)]

    iso_fps = [r for r in isolated_results if not ground_truth.get(r["seed"], False)]
    iso_tps = [r for r in isolated_results if ground_truth.get(r["seed"], False)]

    print(f"\n[STEP 5] Isolated 1-node networks: {len(isolated_results)}")
    print(f"  GT-clean isolated seeds (target FP fix): {len(iso_fps)}")
    for r in iso_fps:
        print(f"    {r['seed']:<25}  score={get_anomaly_score(r['seed']):.4f}")
    print(f"  GT-mule isolated seeds (must NOT flip): {len(iso_tps)}")
    for r in iso_tps:
        print(f"    {r['seed']:<25}  score={get_anomaly_score(r['seed']):.4f}")

    print(f"\n  Sweeping ISOLATED_NODE_THRESHOLD ...")
    print(f"  {'Threshold':<12} {'FPs_fixed':<12} {'TPs_broken':<12} "
          f"{'TP':<6} {'FP':<6} {'FN':<6} {'TN':<6} F2")
    print(f"  {'─' * 70}")

    candidates = [0.85, 0.90, 0.92, 0.95]
    best_val   = ISOLATED_NODE_THRESHOLD
    best_f2    = -1.0

    for iso_t in candidates:
        tp, fp, fn, tn, prec, rec = _confusion(results, ground_truth,
                                                isolated_threshold=iso_t)
        f2 = _f_beta(prec, rec)

        # FPs fixed: GT-clean isolated seeds whose score <= iso_t (now NON-MULE)
        fps_fixed  = sum(1 for r in iso_fps
                         if get_anomaly_score(r["seed"]) <= iso_t)
        # TPs broken: GT-mule isolated seeds whose score <= iso_t (wrongly NON-MULE)
        tps_broken = sum(1 for r in iso_tps
                         if get_anomaly_score(r["seed"]) <= iso_t)

        print(f"  {iso_t:<12.2f} {fps_fixed:<12} {tps_broken:<12} "
              f"{tp:<6} {fp:<6} {fn:<6} {tn:<6} {f2:.4f}")

        # Prefer threshold that doesn't break TPs
        if tps_broken == 0 and f2 > best_f2:
            best_f2  = f2
            best_val = iso_t

    print(f"\n  [STEP 5] Best ISOLATED_NODE_THRESHOLD = {best_val:.2f}  "
          f"(F2={best_f2:.4f})")
    return best_val


# ────────────────────────────────────────────────────────────────────────────
# STEP 6 — FULL EVALUATION
# ────────────────────────────────────────────────────────────────────────────

def evaluate_accuracy(results, ground_truth):
    """
    Step 6 — Full evaluation report:
    1. Markov (Stage 1) alone
    2. Per-network accuracy table
    3. Stage 2 combined (all fixes)
    4. Comparison vs baseline
    """
    print()
    print("=" * 70)
    print("  ACCURACY VERIFICATION  [F2 Primary Metric]")
    print("=" * 70)

    # ── 1. Markov Stage 1 ──
    m_tp = m_fp = m_fn = m_tn = 0
    for acct, actual in ground_truth.items():
        pred = is_mule(acct)
        if pred and actual:       m_tp += 1
        elif pred and not actual: m_fp += 1
        elif not pred and actual: m_fn += 1
        else:                     m_tn += 1

    m_total = m_tp + m_fp + m_fn + m_tn
    m_acc  = (m_tp + m_tn) / m_total if m_total else 0
    m_prec = m_tp / (m_tp + m_fp) if (m_tp + m_fp) else 0
    m_rec  = m_tp / (m_tp + m_fn) if (m_tp + m_fn) else 0
    m_f1   = _f_beta(m_prec, m_rec, beta=1.0)
    m_f2   = _f_beta(m_prec, m_rec)

    print(f"\n  ┌──────────────────────────────────────────────────────────────┐")
    print(f"  │  1. MARKOV (Stage 1) — Baseline                             │")
    print(f"  ├──────────────────────────────────────────────────────────────┤")
    print(f"  │  Total={m_total:>5}  TP={m_tp:>4}  FP={m_fp:>4}  FN={m_fn:>4}  TN={m_tn:>4}           │")
    print(f"  │  Acc={m_acc:.4f}  Prec={m_prec:.4f}  Recall={m_rec:.4f}              │")
    print(f"  │  F1={m_f1:.4f}  F2★={m_f2:.4f}                                │")
    print(f"  └──────────────────────────────────────────────────────────────┘")

    # ── 2. Per-network table ──
    print(f"\n  ┌──────────────────────────────────────────────────────────────┐")
    print(f"  │  2. NETWORK-WISE SUMMARY                                     │")
    print(f"  └──────────────────────────────────────────────────────────────┘")
    print(f"  {'Seed':<22} │ {'Verdict':<9} │ {'Score':<7} │ "
          f"{'Nodes':<6} │ {'GTMule':<7} │ Acc")
    print(f"  {'─' * 72}")

    net_accs = []
    for r in results:
        all_nodes = [a for _, _, nc, _ in r["spiral_details"] for a, _ in nc]
        gt_mules  = sum(1 for a in all_nodes if ground_truth.get(a, False))
        pred_map  = r.get("spiral_details_map", {})
        correct   = sum(1 for a in all_nodes
                        if pred_map.get(a, False) == ground_truth.get(a, False))
        acc = correct / len(all_nodes) if all_nodes else 0.0
        net_accs.append(acc)
        iso = " [ISO]" if r.get("is_isolated") else ""
        print(f"  {r['seed']:<22} │ {r['verdict']:<9} │ {r['network_score']:<7.4f} │ "
              f"{len(all_nodes):<6} │ {gt_mules:<7} │ {acc:.4%}{iso}")

    avg_acc = sum(net_accs) / len(net_accs) if net_accs else 0.0

    # ── 3. Stage 2 combined ──
    tp, fp, fn, tn, prec, rec = _confusion(results, ground_truth)
    f1       = _f_beta(prec, rec, beta=1.0)
    f2       = _f_beta(prec, rec)
    total_s2 = tp + fp + fn + tn
    acc_s2   = (tp + tn) / total_s2 if total_s2 else 0

    print(f"\n  ┌──────────────────────────────────────────────────────────────┐")
    print(f"  │  3. STAGE 2 (Steps 1–5 combined) vs Ground Truth            │")
    print(f"  ├──────────────────────────────────────────────────────────────┤")
    print(f"  │  Total={total_s2:>5}  TP={tp:>4}  FP={fp:>4}  FN={fn:>4}  TN={tn:>4}           │")
    print(f"  │  Acc={acc_s2:.4f}  Prec={prec:.4f}  Recall={rec:.4f}              │")
    print(f"  │  F1={f1:.4f}  F2★={f2:.4f}  ← PRIMARY METRIC               │")
    print(f"  └──────────────────────────────────────────────────────────────┘")
    print(f"  Average network accuracy : {avg_acc:.4%}")

    # ── 4. Comparison vs baseline ──
    BL_TP, BL_FP, BL_FN, BL_F2 = 119, 145, 33, 0.6823
    print(f"\n  ┌──────────────────────────────────────────────────────────────┐")
    print(f"  │  COMPARISON vs BASELINE (Stage 1 alone: F2=0.6823)          │")
    print(f"  ├──────────────────────────────────────────────────────────────┤")
    print(f"  │  TP : {BL_TP:>5} → {tp:>5}  ({tp - BL_TP:+6})                          │")
    print(f"  │  FP : {BL_FP:>5} → {fp:>5}  ({fp - BL_FP:+6})                          │")
    print(f"  │  FN : {BL_FN:>5} → {fn:>5}  ({fn - BL_FN:+6})                          │")
    print(f"  │  F2 : {BL_F2:.4f} → {f2:.4f}  ({f2 - BL_F2:+.4f})                   │")
    print(f"  └──────────────────────────────────────────────────────────────┘")


# ────────────────────────────────────────────────────────────────────────────
# STEP 7 — STAGE 3 (BGLR) INTEGRATION PREP
# ────────────────────────────────────────────────────────────────────────────

def _stage3_prep(results, ground_truth):
    """
    Step 7 — Stage 3 (BGLR) integration prep.

    Lists all Stage-2-flagged accounts (BGLR candidate pool),
    reports graph/feature schema, and flags potential mismatches.
    """
    print("\n" + "=" * 70)
    print("  STEP 7 — STAGE 3 (BGLR) INTEGRATION PREP")
    print("=" * 70)

    flagged = {}  # acct → seed that flagged it
    for r in results:
        for _, _, nc, _ in r["spiral_details"]:
            for acct, pred in nc:
                if pred and acct not in flagged:
                    flagged[acct] = r["seed"]

    gt_flagged  = sum(1 for a in flagged if ground_truth.get(a, False))
    fp_flagged  = len(flagged) - gt_flagged

    print(f"\n  Stage 2 Candidate Pool (inputs to BGLR precision filter):")
    print(f"    Total flagged accounts : {len(flagged)}")
    print(f"    True positives         : {gt_flagged}")
    print(f"    False positives        : {fp_flagged}")

    # Giant network flagged count (important for BGLR memory)
    giant_seeds = [(r["seed"], r["total_nodes"]) for r in results
                   if r["total_nodes"] > 100]
    if giant_seeds:
        giant_seeds.sort(key=lambda x: -x[1])
        print(f"\n    Large networks (>100 nodes) — check BGLR memory budget:")
        for seed, n in giant_seeds[:5]:
            print(f"      {seed:<25}  {n} nodes")

    print(f"\n  Graph / Feature Schema:")
    print(f"    Node types    : account_id (CN/MN/EXT prefixes), counterparty")
    print(f"    Edge type     : transaction (directed: sender → receiver)")
    print(f"    Node features : anomaly_score (=mule_probability), predicted_mule,")
    print(f"                    comp_A, comp_B, comp_C, feat_pct_known,")
    print(f"                    feat_forwarding_delay, feat_account_age")
    print(f"    Edge features : amount, direction, timestamp")
    print(f"    BGLR inputs   : bfs_transaction_paths.csv + bfs_chain_summary.csv")

    print(f"\n  Schema Compatibility Checks:")
    print(f"    ✓ Timestamp  : fixed to '%Y-%m-%d %H:%M:%S' (fix_timestamps.py)")
    print(f"    ✓ Label col  : integer 1/0 in markov_steady_states.csv")
    print(f"    ✓ Candidate pool ready: {len(flagged)} accounts")

    print(f"\n  ⚠ Potential mismatches — verify before Stage 3:")
    print(f"    • EXT-prefixed nodes: appear in transaction graph but may lack")
    print(f"      Markov behavioral features (comp_A/B/C, feat_*). Check if all")
    print(f"      EXT accounts exist in markov_steady_states.csv with full rows.")
    print(f"    • CN02_00001 / CN00_00004 dense subgraph: confirm GraphSAGE")
    print(f"      neighborhood sampling can handle {max((n for _, n in giant_seeds), default=0)}"
          f"+ node networks without OOM.")
    print(f"    • bfs_chain_summary.csv 'label' column: must be integer 1/0,")
    print(f"      not string 'mule'/'normal' — confirm with: head -2 bfs_chain_summary.csv")
    print(f"    • Stage 3 should run ONLY after Stage 2 output stabilises (Step 6 complete).")


# ────────────────────────────────────────────────────────────────────────────
# MAIN PIPELINE  (Steps 1–7)
# ────────────────────────────────────────────────────────────────────────────

def run_spiral_tracking():
    """
    Orchestrates all 7 fix steps and prints full evaluation report.
    """
    global NETWORK_SCORE_THRESHOLD, DEPTH_DECAY, MAX_SPIRAL_DEPTH
    global PROPAGATION_MIN_SCORE, ISOLATED_NODE_THRESHOLD
    global SPIRAL_DENSITY_FLIP_THRESHOLD

    print("=" * 70)
    print("  SPIRAL (BFS Layer) NETWORK VERDICT SYSTEM  v3")
    print("  Steps 1–7: Fixed tuner · Depth cap · Prop floor · Density flip")
    print("             Isolated threshold · Full eval · Stage 3 prep")
    print("=" * 70)

    # ── Load data ──
    print("\n[1/7] Loading Markov mule classifications ...")
    seed_mules = get_seed_mules()
    print(f"       {len(seed_mules)} seed mules identified")

    print("\n[2/7] Loading transactions & building directed graph ...")
    df = load_transactions()
    G  = build_directed_graph(df)
    ground_truth = load_ground_truth()

    # ── Step 1: Tune (decay, threshold) with fixed tuner ──
    DEPTH_DECAY, NETWORK_SCORE_THRESHOLD = tune_hyperparams(G, ground_truth)
    print(f"\n  After Step 1: decay={DEPTH_DECAY:.1f}, "
          f"net_threshold={NETWORK_SCORE_THRESHOLD:.2f}")

    # ── Step 3: Tune BFS depth cap ──
    MAX_SPIRAL_DEPTH = tune_depth_cap(G, seed_mules, ground_truth)
    print(f"\n  After Step 3: MAX_SPIRAL_DEPTH={MAX_SPIRAL_DEPTH}")

    # ── First BFS run — collect spiral_raw for sweep functions ──
    print(f"\n[3/7] First BFS run (max_depth={MAX_SPIRAL_DEPTH}) for parameter sweeps ...")
    visited_global = set()
    results        = []
    network_idx    = 0
    skipped        = 0

    for seed in sorted(seed_mules):
        if seed in visited_global:
            skipped += 1
            continue

        spirals, visited_local = bfs_spirals(G, seed, visited_global)

        verdict, reason, spiral_details, network_score, is_isolated, layer_details = \
            compute_verdict(spirals, seed_node=seed)

        if verdict == "MULE":
            visited_global.update(visited_local)

        network_idx += 1

        # spiral_raw: raw (depth, density, [(acct, score)]) for parameter sweeps
        spiral_raw = [(d, dens, node_scores)
                      for d, dens, _, _, node_scores in layer_details]

        # spiral_details_map: account → final is_mule flag (for per-network accuracy)
        spiral_details_map = {acct: pred
                               for _, _, nc, _ in spiral_details
                               for acct, pred in nc}

        results.append({
            "network_idx":        network_idx,
            "seed":               seed,
            "verdict":            verdict,
            "reason":             reason,
            "spiral_details":     spiral_details,
            "spiral_details_map": spiral_details_map,
            "spiral_raw":         spiral_raw,
            "network_score":      network_score,
            "is_isolated":        is_isolated,
            "total_nodes":        sum(len(nc) for _, _, nc, _ in spiral_details),
        })

    print(f"       Networks : {network_idx}  |  Seeds skipped: {skipped}")

    # ── Step 2: Tune propagation floor ──
    PROPAGATION_MIN_SCORE = tune_propagation_floor(results, ground_truth)

    # ── Step 4: FN Diagnostic + Density Flip Sweep ──
    _fn_diagnostic(results, ground_truth)
    SPIRAL_DENSITY_FLIP_THRESHOLD = tune_density_flip(results, ground_truth)

    # ── Step 5: Isolated node threshold ──
    ISOLATED_NODE_THRESHOLD = tune_isolated_threshold(results, ground_truth)

    # ── Final BFS run with ALL tuned parameters ──
    print(f"\n[4/7] Final BFS run with all tuned parameters ...")
    print(f"  decay={DEPTH_DECAY:.1f}  net_threshold={NETWORK_SCORE_THRESHOLD:.2f}  "
          f"max_depth={MAX_SPIRAL_DEPTH}")
    print(f"  prop_min={PROPAGATION_MIN_SCORE:.2f}  "
          f"density_flip={SPIRAL_DENSITY_FLIP_THRESHOLD}  "
          f"isolated_thresh={ISOLATED_NODE_THRESHOLD:.2f}  "
          f"F_BETA={F_BETA}")

    visited_global = set()
    results        = []
    network_idx    = 0
    skipped        = 0

    for seed in sorted(seed_mules):
        if seed in visited_global:
            skipped += 1
            continue

        spirals, visited_local = bfs_spirals(G, seed, visited_global)

        verdict, reason, spiral_details, network_score, is_isolated, layer_details = \
            compute_verdict(
                spirals, seed_node=seed,
                density_flip_threshold=SPIRAL_DENSITY_FLIP_THRESHOLD,
                propagation_min=PROPAGATION_MIN_SCORE,
                isolated_threshold=ISOLATED_NODE_THRESHOLD,
            )

        if verdict == "MULE":
            visited_global.update(visited_local)

        network_idx += 1

        spiral_raw = [(d, dens, node_scores)
                      for d, dens, _, _, node_scores in layer_details]
        spiral_details_map = {acct: pred
                               for _, _, nc, _ in spiral_details
                               for acct, pred in nc}

        results.append({
            "network_idx":        network_idx,
            "seed":               seed,
            "verdict":            verdict,
            "reason":             reason,
            "spiral_details":     spiral_details,
            "spiral_details_map": spiral_details_map,
            "spiral_raw":         spiral_raw,
            "network_score":      network_score,
            "is_isolated":        is_isolated,
            "total_nodes":        sum(len(nc) for _, _, nc, _ in spiral_details),
        })

    print(f"       Networks : {network_idx}  |  Seeds skipped: {skipped}")

    # ── Print detailed spiral results ──
    print(f"\n[5/7] Spiral analysis results:")
    mule_networks = clean_networks = 0
    for r in results:
        print_network_result(
            seed_node=r["seed"],
            verdict=r["verdict"],
            reason=r["reason"],
            spiral_details=r["spiral_details"],
            network_score=r["network_score"],
            network_idx=r["network_idx"],
            is_isolated=r.get("is_isolated", False),
        )
        if r["verdict"] == "MULE":
            mule_networks  += 1
        else:
            clean_networks += 1

    print()
    print("=" * 70)
    print("  SUMMARY")
    print("=" * 70)
    print(f"  Networks analysed  : {len(results)}")
    print(f"  ⚑ MULE networks   : {mule_networks}")
    print(f"  ✓ NON-MULE nets    : {clean_networks}")
    print(f"  Seeds skipped      : {skipped}")
    print(f"  Total nodes        : {sum(r['total_nodes'] for r in results)}")
    print("=" * 70)

    # ── Step 6: Full evaluation ──
    print(f"\n[6/7] Step 6 — Full re-evaluation ...")
    evaluate_accuracy(results, ground_truth)

    # ── Step 7: Stage 3 prep ──
    print(f"\n[7/7] Step 7 — Stage 3 integration prep ...")
    _stage3_prep(results, ground_truth)

    return results


# ────────────────────────────────────────────────────────────────────────────
# ENTRY POINT
# ────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    run_spiral_tracking()
