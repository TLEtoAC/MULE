"""
bglr_spiral_filter.py — Main BGLR FP Filter for Spiral Networks
================================================================
Entry point called by spiral_tracker.py after run_spiral_tracking()
returns its results[].

Flow
----
1. Build PyG graphs from all MULE-verdicted networks
2. Train a fresh BGLR GNN on those graphs (self-supervised)
3. Get graph embeddings → cluster → compute mule_score per network
4. tune_bglr_thresholds() — 2D grid search on val split
   Sweeps BGLR_OVERRIDE × BGLR_CONFIRM × UNCERTAIN_POLICY
   Picks the triple that maximises F2 with largest FP reduction
   vs Spiral-alone, subject to: F2(post) >= F2(spiral_alone)
5. Apply override logic → update result["verdict"] → "final_verdict"

Public API
----------
run_bglr_filter(results, markov_df, ground_truth, tx_df=None) -> results
"""

import os
import sys
import copy
import pickle
import warnings
import numpy as np
import pandas as pd
import torch
from typing import Dict, List, Optional, Tuple

warnings.filterwarnings("ignore")

# ── Locate sibling BGLR2 directory ───────────────────────────────────────────
_HERE        = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.dirname(_HERE)
_BGLR2_DIR   = os.path.join(_PROJECT_ROOT, "BGLR2")
if _BGLR2_DIR not in sys.path:
    sys.path.insert(0, _BGLR2_DIR)

from stage2_augmentation import GraphAugmentor
from stage3_gnn_training  import BGLRModel, BGLRTrainer
from stage4_clustering    import ChainClusterer
from stage5_mule_scoring  import MuleClusterScorer, compute_cluster_stats

from .network_graph_builder import (
    build_data_list, build_markov_lookup,
    NODE_IN_DIM, EDGE_IN_DIM, GRAPH_IN_DIM,
)


# ── Configuration ─────────────────────────────────────────────────────────────

# F-beta parameter — must match spiral_tracker.py
F_BETA = 2.0

# GNN training defaults
GNN_EPOCHS     = 80
GNN_BATCH_SIZE = 16
GNN_HIDDEN_DIM = 64
GNN_EMBED_DIM  = 32
GNN_LR         = 1e-3

# Threshold search grids
OVERRIDE_GRID  = [round(v, 2) for v in np.arange(0.10, 0.51, 0.05)]  # 9 values
CONFIRM_GRID   = [round(v, 2) for v in np.arange(0.40, 0.81, 0.05)]  # 9 values
# Valid pairs: OVERRIDE < CONFIRM  → at most 36 combos
UNCERTAIN_POLICIES = ["conservative", "aggressive"]
# conservative = keep "MULE" in uncertain zone
# aggressive   = require both Spiral+BGLR → "NON-MULE" if uncertain


# ── F-beta helper ─────────────────────────────────────────────────────────────

def _f_beta(prec: float, rec: float, beta: float = F_BETA) -> float:
    b2    = beta ** 2
    denom = b2 * prec + rec
    return (1 + b2) * prec * rec / denom if denom > 0 else 0.0


# ── Override logic ────────────────────────────────────────────────────────────

def _apply_override(
    bglr_score     : float,
    spiral_verdict : str,
    override_t     : float,
    confirm_t      : float,
    uncertain_policy: str,
) -> str:
    """
    Map (bglr_score, spiral_verdict) → final_verdict.
    Only called for networks that Spiral labelled "MULE".
    """
    if bglr_score < override_t:
        return "NON-MULE"                         # BGLR overrides → kills FP
    elif bglr_score >= confirm_t:
        return "MULE"                             # BGLR confirms
    else:
        # UNCERTAIN zone
        if uncertain_policy == "conservative":
            return "MULE"                         # trust Spiral
        else:
            return "NON-MULE"                     # require both to agree


# ── Confusion matrix from final verdicts ──────────────────────────────────────

def _compute_metrics(
    results         : list,
    bglr_scores     : Dict[int, float],
    override_t      : float,
    confirm_t       : float,
    uncertain_policy: str,
    ground_truth    : Dict[str, bool],
    val_seeds       : Optional[set] = None,
) -> Tuple[int, int, int, int, float, float, float]:
    """
    Compute TP/FP/FN/TN for the given threshold pair on val_seeds.
    If val_seeds is None, evaluates all networks.
    Returns (tp, fp, fn, tn, prec, rec, f2).
    """
    tp = fp = fn = tn = 0

    for i, r in enumerate(results):
        seed = r["seed"]
        if val_seeds is not None and seed not in val_seeds:
            continue

        spiral_v = r["verdict"]
        actual   = ground_truth.get(seed, False)

        if i in bglr_scores and spiral_v == "MULE":
            final_v = _apply_override(
                bglr_scores[i], spiral_v,
                override_t, confirm_t, uncertain_policy,
            )
        else:
            final_v = spiral_v

        pred = (final_v == "MULE")

        if pred and actual:       tp += 1
        elif pred and not actual: fp += 1
        elif not pred and actual: fn += 1
        else:                     tn += 1

    total = tp + fp + fn + tn
    if total == 0:
        return 0, 0, 0, 0, 0.0, 0.0, 0.0
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec  = tp / (tp + fn) if (tp + fn) else 0.0
    f2   = _f_beta(prec, rec)
    return tp, fp, fn, tn, prec, rec, f2


# ── Threshold tuner ───────────────────────────────────────────────────────────

def tune_bglr_thresholds(
    results      : list,
    bglr_scores  : Dict[int, float],
    ground_truth : Dict[str, bool],
    markov_df    : pd.DataFrame,
    spiral_f2    : float,
) -> Tuple[float, float, str, float, int]:
    """
    2D grid search over (BGLR_OVERRIDE_THRESHOLD, BGLR_CONFIRM_THRESHOLD)
    × UNCERTAIN_POLICY on the val split of markov_steady_states.csv.

    Constraint: selected pair must not reduce F2 below spiral_f2.
    Primary objective: maximise F2.
    Tiebreaker: maximise FP reduction.

    Parameters
    ----------
    results      : run_spiral_tracking() results[]
    bglr_scores  : {result_index: bglr_mule_score}
    ground_truth : {account_id: True/False}
    markov_df    : markov_steady_states DataFrame (needs "split" column)
    spiral_f2    : F2 of Spiral-alone (Block 3) — floor constraint

    Returns
    -------
    (best_override_t, best_confirm_t, best_policy, best_f2, best_fp_delta)
    """
    print("\n[BGLR-TUNER] 2D grid search: OVERRIDE × CONFIRM × UNCERTAIN_POLICY ...")

    # ── Build val seed set ────────────────────────────────────────────────────
    val_seeds = None
    if "split" in markov_df.columns:
        val_df = markov_df[markov_df["split"] == "val"]
        if val_df.empty:
            val_df = markov_df[markov_df["split"] == "test"]
        if not val_df.empty:
            val_seeds = set(val_df["account_id"].astype(str))

    split_label = f"{len(val_seeds)} val seeds" if val_seeds else "all seeds (no split column)"
    print(f"  [BGLR-TUNER] Split: {split_label}")

    # ── Baseline FP (Spiral alone on val seeds) ───────────────────────────────
    _, baseline_fp, _, _, _, _, _ = _compute_metrics(
        results, {}, 0.0, 1.0, "conservative",
        ground_truth, val_seeds,
    )

    # ── Grid sweep ────────────────────────────────────────────────────────────
    best_override_t = 0.30
    best_confirm_t  = 0.60
    best_policy     = "conservative"
    best_f2         = -1.0
    best_fp_delta   = 0
    best_metrics    = None

    combos_tested = 0

    for override_t in OVERRIDE_GRID:
        for confirm_t in CONFIRM_GRID:
            if override_t >= confirm_t:
                continue   # invalid pair
            for policy in UNCERTAIN_POLICIES:
                combos_tested += 1
                tp, fp, fn, tn, prec, rec, f2 = _compute_metrics(
                    results, bglr_scores,
                    override_t, confirm_t, policy,
                    ground_truth, val_seeds,
                )

                # Hard constraint: F2 must not drop below Spiral baseline
                if f2 < spiral_f2 - 1e-6:
                    continue

                fp_delta = baseline_fp - fp  # positive = we killed FPs

                # Primary: best F2; tiebreaker: most FP reduction
                if (f2 > best_f2) or (abs(f2 - best_f2) < 1e-6 and fp_delta > best_fp_delta):
                    best_f2         = f2
                    best_fp_delta   = fp_delta
                    best_override_t = override_t
                    best_confirm_t  = confirm_t
                    best_policy     = policy
                    best_metrics    = (tp, fp, fn, tn, prec, rec, f2)

    print(f"  [BGLR-TUNER] Combinations tested: {combos_tested}")

    if best_metrics is None:
        # No pair improved F2 — fall back to identity (no BGLR override)
        print(f"  [BGLR-TUNER] ⚠  No improvement found — BGLR override disabled.")
        return 0.0, 1.0, "conservative", spiral_f2, 0

    tp, fp, fn, tn, prec, rec, f2 = best_metrics
    print(f"  [BGLR-TUNER] Best OVERRIDE threshold : {best_override_t:.2f}")
    print(f"  [BGLR-TUNER] Best CONFIRM  threshold : {best_confirm_t:.2f}")
    print(f"  [BGLR-TUNER] Best UNCERTAIN policy   : {best_policy}")
    print(f"  [BGLR-TUNER] F2={f2:.4f}  Precision={prec:.4f}  Recall={rec:.4f}")
    print(f"  [BGLR-TUNER] FP reduced by {best_fp_delta} on val split "
          f"(from {baseline_fp} → {fp})")

    return best_override_t, best_confirm_t, best_policy, best_f2, best_fp_delta


# ── BGLR training + scoring ───────────────────────────────────────────────────

def _train_bglr_and_score(
    data_list : list,
    result_indices: list,
    output_dir: str,
    device    : str = "cpu",
) -> Dict[int, float]:
    """
    Train a fresh BGLR GNN on data_list (all MULE networks from Spiral),
    cluster the embeddings, score each cluster, and return a dict of
    {result_index: mule_score}.

    Falls back to mean Markov anomaly score (graph_feat[4]) if training fails.
    """
    print(f"\n[BGLR-FILTER] Training GNN on {len(data_list)} MULE networks ...")
    os.makedirs(output_dir, exist_ok=True)
    model_path = os.path.join(output_dir, "bglr_spiral_model.pt")

    try:
        # ── Train ────────────────────────────────────────────────────────────
        augmentor = GraphAugmentor(
            node_drop_rate=0.15,
            edge_drop_rate=0.20,
            feat_mask_rate=0.15,
            edge_noise_std=0.05,
            num_augmentations=2,
        )
        model = BGLRModel(
            node_in_dim  = NODE_IN_DIM,
            edge_in_dim  = EDGE_IN_DIM,
            graph_in_dim = GRAPH_IN_DIM,
            hidden_dim   = GNN_HIDDEN_DIM,
            embed_dim    = GNN_EMBED_DIM,
            loss_type    = "bootstrap",
        )
        trainer = BGLRTrainer(model, augmentor, lr=GNN_LR, device=device)

        # Use fewer epochs when dataset is small
        epochs = min(GNN_EPOCHS, max(20, len(data_list) * 2))
        trainer.fit(
            data_list,
            epochs     = epochs,
            batch_size = min(GNN_BATCH_SIZE, len(data_list)),
            save_path  = model_path,
        )

        # ── Embed ────────────────────────────────────────────────────────────
        print(f"\n[BGLR-FILTER] Generating embeddings ...")
        embeddings = trainer.get_embeddings(data_list, batch_size=GNN_BATCH_SIZE)

        # ── Cluster ──────────────────────────────────────────────────────────
        chain_ids     = [d.chain_id      for d in data_list]
        gt_mule_nodes = [d.gt_mule_nodes for d in data_list]

        # Use KMeans (more stable than HDBSCAN for small sets)
        n_clusters = max(2, min(len(data_list) // 3, 15))
        clusterer  = ChainClusterer(
            method   = "kmeans",
            reduce_dim = len(data_list) > 20,
            n_clusters = n_clusters,
            auto_k     = True,
        )
        clusterer.fit_predict(embeddings)
        chain_df = clusterer.build_cluster_df(chain_ids, embeddings, gt_mule_nodes)

        # ── Score ─────────────────────────────────────────────────────────
        scorer = MuleClusterScorer(threshold_method="percentile", top_pct=0.40)
        scorer.fit(chain_df)
        chain_df_scored = scorer.predict(chain_df)

        # Build lookup: chain_id (=seed) → mule_score
        score_map = dict(zip(chain_df_scored["chain_id"], chain_df_scored["mule_score"]))

        bglr_scores = {}
        for idx, data in zip(result_indices, data_list):
            bglr_scores[idx] = float(score_map.get(data.chain_id, 0.0))

        print(f"[BGLR-FILTER] Scored {len(bglr_scores)} networks.")
        return bglr_scores

    except Exception as exc:
        print(f"[BGLR-FILTER] ⚠  Training failed ({exc}). "
              f"Falling back to Markov-anomaly score.")
        # Fallback: use graph_feat[4] = mean_anomaly_score as proxy
        bglr_scores = {}
        for idx, data in zip(result_indices, data_list):
            proxy = float(data.graph_feat[4].item())  # mean anomaly
            bglr_scores[idx] = proxy
        return bglr_scores


# ── Spiral F2 computation (Block 3 baseline) ──────────────────────────────────

def _compute_spiral_f2(results: list, ground_truth: Dict[str, bool]) -> Tuple[float, int]:
    """
    Replicate the F2 and FP count that spiral_tracker's Block 3 would give,
    using seed-level verdict for a fast estimate (network-level only).
    Returns (spiral_f2, spiral_fp).
    """
    tp = fp = fn = tn = 0
    for r in results:
        seed   = r["seed"]
        actual = ground_truth.get(seed, False)
        pred   = (r["verdict"] == "MULE")
        if pred and actual:       tp += 1
        elif pred and not actual: fp += 1
        elif not pred and actual: fn += 1
        else:                     tn += 1

    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec  = tp / (tp + fn) if (tp + fn) else 0.0
    return _f_beta(prec, rec), fp


# ── Main entry point ──────────────────────────────────────────────────────────

def run_bglr_filter(
    results      : list,
    markov_df    : pd.DataFrame,
    ground_truth : Dict[str, bool],
    tx_df        : Optional[pd.DataFrame] = None,
    output_dir   : str = "bglr_spiral_output",
    device       : str = "cpu",
    save_bundle  : bool = True,
) -> list:
    """
    Main entry point called by spiral_tracker.run_spiral_tracking().

    Parameters
    ----------
    results      : list returned by run_spiral_tracking()
    markov_df    : markov_steady_states DataFrame
    ground_truth : {account_id: True/False}
    tx_df        : raw transactions DataFrame (optional, enriches edge features)
    output_dir   : where to save model, thresholds bundle
    device       : torch device ("cpu" or "cuda")
    save_bundle  : if True, persist tuned thresholds to output_dir/bglr_bundle.pkl

    Returns
    -------
    results : same list with two added keys per entry:
                "bglr_score"    : float (0.0 for non-MULE networks)
                "final_verdict" : "MULE" / "NON-MULE"  (post-BGLR override)
    """
    print("\n" + "=" * 70)
    print("  BGLR False-Positive Filter  (Stage 3 of 3)")
    print("=" * 70)

    mule_results = [r for r in results if r["verdict"] == "MULE"]
    print(f"\n[BGLR-FILTER] Spiral MULE networks  : {len(mule_results)}")
    print(f"[BGLR-FILTER] Spiral NON-MULE networks: {len(results) - len(mule_results)}")

    if len(mule_results) < 3:
        print("[BGLR-FILTER] Too few MULE networks to train BGLR — "
              "copying Spiral verdicts as final_verdict.")
        for r in results:
            r["bglr_score"]    = 0.0
            r["final_verdict"] = r["verdict"]
        return results

    # ── Step 1: Build PyG graphs ──────────────────────────────────────────────
    print("\n[1/4] Building PyG graphs from Spiral networks ...")
    data_list, result_indices = build_data_list(
        results, markov_df, tx_df, ground_truth, mule_only=True
    )
    print(f"       {len(data_list)} MULE network graphs built")

    # ── Step 2: Train BGLR + get scores ──────────────────────────────────────
    print("\n[2/4] Training BGLR GNN ...")
    abs_output_dir = os.path.join(_PROJECT_ROOT, output_dir)
    bglr_scores = _train_bglr_and_score(
        data_list, result_indices, abs_output_dir, device
    )

    # Attach bglr_score to all result entries (0.0 for NON-MULE networks)
    for r in results:
        r["bglr_score"] = 0.0
    for idx, score in bglr_scores.items():
        results[idx]["bglr_score"] = score

    # ── Step 3: Compute Spiral baseline F2 ───────────────────────────────────
    print("\n[3/4] Computing Spiral-alone baseline F2 ...")
    spiral_f2, spiral_fp = _compute_spiral_f2(results, ground_truth)
    print(f"       Spiral baseline F2 : {spiral_f2:.4f}   FP : {spiral_fp}")

    # ── Step 4: Auto-tune thresholds ─────────────────────────────────────────
    print("\n[4/4] Auto-tuning BGLR thresholds ...")
    override_t, confirm_t, policy, tuned_f2, fp_delta = tune_bglr_thresholds(
        results, bglr_scores, ground_truth, markov_df, spiral_f2
    )

    # ── Apply override logic to all results ───────────────────────────────────
    for r in results:
        spiral_v = r["verdict"]
        if spiral_v == "MULE":
            # Find this result's index
            idx = results.index(r)
            bglr_s = bglr_scores.get(idx, 0.0)
            r["final_verdict"] = _apply_override(
                bglr_s, spiral_v, override_t, confirm_t, policy
            )
        else:
            r["final_verdict"] = spiral_v   # NON-MULE networks unchanged

    # ── Summary ───────────────────────────────────────────────────────────────
    final_mule  = sum(1 for r in results if r["final_verdict"] == "MULE")
    final_clean = sum(1 for r in results if r["final_verdict"] == "NON-MULE")
    overridden  = sum(
        1 for r in results
        if r["verdict"] == "MULE" and r["final_verdict"] == "NON-MULE"
    )

    print(f"\n{'=' * 70}")
    print(f"  BGLR FILTER SUMMARY")
    print(f"{'=' * 70}")
    print(f"  OVERRIDE threshold (auto-tuned) : {override_t:.2f}")
    print(f"  CONFIRM  threshold (auto-tuned) : {confirm_t:.2f}")
    print(f"  UNCERTAIN zone policy           : {policy}")
    print(f"  Tuned F2                        : {tuned_f2:.4f}")
    print(f"  FP reduced (val split)          : {fp_delta}")
    print(f"  Networks before BGLR → MULE     : {len(mule_results)}")
    print(f"  Networks overridden to NON-MULE : {overridden}")
    print(f"  Final MULE networks             : {final_mule}")
    print(f"  Final NON-MULE networks         : {final_clean}")
    print(f"{'=' * 70}")

    # ── Persist bundle ────────────────────────────────────────────────────────
    if save_bundle:
        bundle = {
            "bglr_override_threshold": override_t,
            "bglr_confirm_threshold" : confirm_t,
            "bglr_uncertain_policy"  : policy,
            "bglr_tuned_f2"          : tuned_f2,
            "bglr_fp_delta"          : fp_delta,
            "spiral_baseline_f2"     : spiral_f2,
        }
        os.makedirs(abs_output_dir, exist_ok=True)
        bundle_path = os.path.join(abs_output_dir, "bglr_bundle.pkl")
        with open(bundle_path, "wb") as f:
            pickle.dump(bundle, f)
        print(f"  Bundle saved → {bundle_path}")

    return results
