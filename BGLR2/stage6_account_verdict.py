"""
stage6_account_verdict.py — Account-Level Verdict + Full Pipeline Evaluation
=============================================================================

Maps BGLR chain-level labels back to individual account-level verdicts and
computes the final TP/FP/FN/TN/F2 metrics for the full pipeline:

    Stage 1  (Markov)          →  account-level baseline
    Stage 2  (Spiral/BFS)      →  chain-level candidate pool
    Stage 3  (BGLR)            →  confirmed mule chains
    Stage 3+ (Account verdict) →  final account-level decision

Logic:
    An account is labelled MULE if it appears in ANY confirmed_mule_chain.
    Accounts only in non-confirmed chains → labelled NON-MULE (FP reduction).
    Accounts not in any BFS chain          → fall back to Markov label.

Inputs required:
    tx_csv          bfs_transaction_paths.csv   (BFS chain → account map)
    confirmed_csv   results/confirmed_mule_chains.csv (BGLR output)
    markov_csv      markov_steady_states.csv    (Markov per-account labels + GT)
    gt_csv          latest_dataset.csv          (ground truth labels per account)
"""

import os
import sys
import argparse
import pandas as pd
import numpy as np
from typing import Tuple, Dict, Set

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _f_beta(precision: float, recall: float, beta: float = 2.0) -> float:
    b2    = beta ** 2
    denom = b2 * precision + recall
    return (1 + b2) * precision * recall / denom if denom > 0 else 0.0


def load_ground_truth(gt_csv: str) -> Dict[str, bool]:
    """
    Load account-level ground truth.
    Returns {account_id: is_mule (bool)}.
    Accepts 'mule'/'normal' string or 1/0 integer labels.
    """
    df = pd.read_csv(gt_csv)

    # Find label column
    label_col = None
    for col in ["label", "true_label", "gt_label", "is_mule"]:
        if col in df.columns:
            label_col = col
            break
    if label_col is None:
        raise ValueError(f"No label column found in {gt_csv}. "
                         f"Expected one of: label, true_label, gt_label, is_mule")

    # Find account_id column
    acct_col = None
    for col in ["account_id", "account", "id", "sender"]:
        if col in df.columns:
            acct_col = col
            break
    if acct_col is None:
        raise ValueError(f"No account_id column found in {gt_csv}.")

    # Normalise label to bool
    raw = df[label_col]
    if raw.dtype == object:
        is_mule = raw.str.strip().str.lower().isin(["mule", "1", "true"])
    else:
        is_mule = raw.astype(bool)

    return dict(zip(df[acct_col].astype(str), is_mule))


def load_markov_labels(markov_csv: str) -> Dict[str, bool]:
    """Load Markov predicted labels. Returns {account_id: is_mule}."""
    df = pd.read_csv(markov_csv)
    if "predicted_mule" in df.columns:
        return dict(zip(df["account_id"].astype(str),
                        df["predicted_mule"].astype(bool)))
    # Fall back to anomaly_score > 0.5
    score_col = "anomaly_score" if "anomaly_score" in df.columns else "mule_probability"
    return dict(zip(df["account_id"].astype(str),
                    df[score_col].fillna(0) > 0.5))


def build_chain_account_map(tx_df: pd.DataFrame) -> Dict[str, Set[str]]:
    """
    Returns {chain_id: set of account_ids appearing in that chain (src + dst)}.
    """
    chain_map: Dict[str, Set[str]] = {}
    for _, row in tx_df.iterrows():
        cid = str(row["chain_id"])
        chain_map.setdefault(cid, set())
        chain_map[cid].add(str(row["src"]))
        chain_map[cid].add(str(row["dst"]))
    return chain_map


def compute_account_verdicts(
    chain_account_map: Dict[str, Set[str]],
    confirmed_df: pd.DataFrame,
    markov_labels: Dict[str, bool],
    fallback_to_markov: bool = True,
) -> Dict[str, bool]:
    """
    Compute per-account MULE/NON-MULE verdict after BGLR chain filtering.

    Rule:
      - If account appears in ≥1 confirmed_mule_chain → MULE
      - If account appears ONLY in non-confirmed chains → NON-MULE (FP removed)
      - If account is NOT in any BFS chain:
          fallback_to_markov=True  → use Markov label
          fallback_to_markov=False → NON-MULE

    Returns
    -------
    dict : {account_id: pred_is_mule (bool)}
    """
    confirmed_chains = set(
        str(cid) for cid in confirmed_df[confirmed_df["confirmed_mule_chain"]][
            "chain_id"
        ].tolist()
    )
    all_chain_ids = set(str(cid) for cid in confirmed_df["chain_id"].tolist())

    # Accounts in confirmed chains → MULE
    mule_accounts: Set[str] = set()
    for cid in confirmed_chains:
        if cid in chain_account_map:
            mule_accounts.update(chain_account_map[cid])

    # Accounts that appear in at least one BFS chain
    all_bfs_accounts: Set[str] = set()
    for cid in all_chain_ids:
        if cid in chain_account_map:
            all_bfs_accounts.update(chain_account_map[cid])

    verdicts: Dict[str, bool] = {}

    # Accounts in BFS chains
    for acct in all_bfs_accounts:
        verdicts[acct] = acct in mule_accounts

    # Accounts NOT in any BFS chain
    for acct in markov_labels:
        if acct not in verdicts:
            verdicts[acct] = markov_labels[acct] if fallback_to_markov else False

    return verdicts


def evaluate_verdicts(
    verdicts: Dict[str, bool],
    ground_truth: Dict[str, bool],
    beta: float = 2.0,
) -> Tuple[int, int, int, int, float, float, float]:
    """
    Compare account-level verdicts against ground truth.
    Returns (tp, fp, fn, tn, precision, recall, f_beta).
    """
    tp = fp = fn = tn = 0
    for acct, gt_mule in ground_truth.items():
        pred = verdicts.get(acct, False)
        if pred and gt_mule:       tp += 1
        elif pred and not gt_mule: fp += 1
        elif not pred and gt_mule: fn += 1
        else:                      tn += 1

    prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    rec  = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    fb   = _f_beta(prec, rec, beta)
    return tp, fp, fn, tn, prec, rec, fb


# ─── Full evaluation report ───────────────────────────────────────────────────

def run_account_verdict(
    tx_csv:       str,
    confirmed_csv: str,
    markov_csv:   str,
    gt_csv:       str,
    output_dir:   str = "results",
    beta:         float = 2.0,
    fallback_to_markov: bool = True,
) -> pd.DataFrame:
    """
    Full account-level evaluation: Stage 1 vs Stage 2 (BGLR chain-filtered).

    Saves results/account_verdicts.csv with per-account predictions.
    Prints a formatted comparison table.

    Returns the verdict DataFrame.
    """
    print("\n=== Stage 6: Account-Level Verdict ===")
    print(f"  tx_csv       : {tx_csv}")
    print(f"  confirmed_csv: {confirmed_csv}")
    print(f"  markov_csv   : {markov_csv}")
    print(f"  gt_csv       : {gt_csv}")
    print(f"  F-beta       : beta={beta}")

    # ── Load inputs ──
    tx_df        = pd.read_csv(tx_csv)
    confirmed_df = pd.read_csv(confirmed_csv)
    ground_truth = load_ground_truth(gt_csv)
    markov_labels = load_markov_labels(markov_csv)

    print(f"\n  Ground-truth accounts : {len(ground_truth)}")
    print(f"  GT mules              : {sum(ground_truth.values())}")
    print(f"  BFS chains (total)    : {len(confirmed_df)}")
    print(f"  Confirmed mule chains : {confirmed_df['confirmed_mule_chain'].sum()}")

    # ── Build account map ──
    chain_account_map = build_chain_account_map(tx_df)
    all_bfs_accts = set(a for v in chain_account_map.values() for a in v)
    print(f"  Accounts in BFS chains: {len(all_bfs_accts)}")

    # ── BGLR account-level verdicts ──
    bglr_verdicts = compute_account_verdicts(
        chain_account_map, confirmed_df, markov_labels, fallback_to_markov
    )
    tp_b, fp_b, fn_b, tn_b, prec_b, rec_b, fb_b = evaluate_verdicts(
        bglr_verdicts, ground_truth, beta
    )

    # ── Markov (Stage 1) baseline ──
    m_tp = m_fp = m_fn = m_tn = 0
    for acct, gt_mule in ground_truth.items():
        pred = markov_labels.get(acct, False)
        if pred and gt_mule:       m_tp += 1
        elif pred and not gt_mule: m_fp += 1
        elif not pred and gt_mule: m_fn += 1
        else:                      m_tn += 1
    m_prec = m_tp / (m_tp + m_fp) if (m_tp + m_fp) else 0.0
    m_rec  = m_tp / (m_tp + m_fn) if (m_tp + m_fn) else 0.0
    m_fb   = _f_beta(m_prec, m_rec, beta)

    # ── Print comparison ──
    print()
    print("=" * 72)
    print(f"  ACCOUNT-LEVEL EVALUATION  [primary metric: F{int(beta)} = beta={beta}]")
    print("=" * 72)
    print(f"  {'':25} {'TP':>6} {'FP':>6} {'FN':>6} {'TN':>6}  "
          f"{'Prec':>7} {'Recall':>8}  F{int(beta)}")
    print(f"  {'─' * 72}")
    print(f"  {'Stage 1  (Markov)':25} {m_tp:>6} {m_fp:>6} {m_fn:>6} {m_tn:>6}  "
          f"{m_prec:>7.4f} {m_rec:>8.4f}  {m_fb:.4f}")
    print(f"  {'Stage 3  (BGLR)':25} {tp_b:>6} {fp_b:>6} {fn_b:>6} {tn_b:>6}  "
          f"{prec_b:>7.4f} {rec_b:>8.4f}  {fb_b:.4f}")
    print(f"  {'─' * 72}")
    print(f"  {'Δ (BGLR - Markov)':25} {tp_b - m_tp:>+6} {fp_b - m_fp:>+6} "
          f"{fn_b - m_fn:>+6} {tn_b - m_tn:>+6}  "
          f"{prec_b - m_prec:>+7.4f} {rec_b - m_rec:>+8.4f}  {fb_b - m_fb:+.4f}")
    print("=" * 72)

    # Role breakdown: mule accounts flagged by stage (seed vs. propagated)
    seed_accounts = set()
    for _, row in tx_df.iterrows():
        if str(row.get("src_is_seed_mule", "False")).lower() in ("true", "1"):
            seed_accounts.add(str(row["src"]))
        if str(row.get("dst_is_seed_mule", "False")).lower() in ("true", "1"):
            seed_accounts.add(str(row["dst"]))

    bglr_mule_set = {a for a, v in bglr_verdicts.items() if v}
    seed_in_mule   = len(bglr_mule_set & seed_accounts & {a for a, v in ground_truth.items() if v})
    prop_in_mule   = tp_b - seed_in_mule

    print(f"\n  Breakdown of {tp_b} true-positive accounts:")
    print(f"    Markov seeds (direct)   : {seed_in_mule}")
    print(f"    BFS propagated          : {prop_in_mule}")
    print(f"\n  FP reduction vs. Markov  : {m_fp - fp_b} accounts cleared")
    print(f"  FN increase vs. Markov   : {fn_b - m_fn} extra missed mules")

    # ── Save verdict CSV ──
    os.makedirs(output_dir, exist_ok=True)
    all_accounts = sorted(set(ground_truth.keys()) | set(bglr_verdicts.keys()))
    verdict_df = pd.DataFrame({
        "account_id":    all_accounts,
        "gt_mule":       [ground_truth.get(a, False)  for a in all_accounts],
        "markov_pred":   [markov_labels.get(a, False)  for a in all_accounts],
        "bglr_pred":     [bglr_verdicts.get(a, False)  for a in all_accounts],
        "in_bfs_chain":  [a in set(x for v in chain_account_map.values() for x in v)
                          for a in all_accounts],
    })
    verdict_path = os.path.join(output_dir, "account_verdicts.csv")
    verdict_df.to_csv(verdict_path, index=False)
    print(f"\n  Account-level verdicts saved → {verdict_path}")

    # ── Error analysis: who are the remaining FPs? ──
    remaining_fps = verdict_df[(verdict_df.bglr_pred) & (~verdict_df.gt_mule)]
    if len(remaining_fps) > 0:
        print(f"\n  Remaining FPs ({len(remaining_fps)} accounts) — top candidates for Stage 4:")
        for _, row in remaining_fps.head(20).iterrows():
            chain_info = [cid for cid, accts in chain_account_map.items()
                          if row["account_id"] in accts]
            print(f"    {row['account_id']:<22}  chains={chain_info[:3]}")

    # ── Missed mules (FNs): where did they go? ──
    missed = verdict_df[(~verdict_df.bglr_pred) & (verdict_df.gt_mule)]
    if len(missed) > 0:
        in_cleared_chain = missed["in_bfs_chain"].sum()
        not_in_chain     = (~missed["in_bfs_chain"]).sum()
        print(f"\n  Missed mules ({len(missed)} FNs):")
        print(f"    In cleared BFS chains (BGLR cleared their chain) : {in_cleared_chain}")
        print(f"    Not in any BFS chain (never reached by BFS)       : {not_in_chain}")

    return verdict_df


# ─── CLI ─────────────────────────────────────────────────────────────────────

def main():
    p = argparse.ArgumentParser(
        description="Stage 6: Account-level BGLR verdict and full pipeline evaluation"
    )
    p.add_argument("--tx_csv",        required=True,
                   help="bfs_transaction_paths.csv")
    p.add_argument("--confirmed_csv", default="results/confirmed_mule_chains.csv",
                   help="BGLR confirmed_mule_chains.csv")
    p.add_argument("--markov_csv",    default="markov_steady_states.csv",
                   help="Markov steady-state output CSV")
    p.add_argument("--gt_csv",        default="latest_dataset.csv",
                   help="Ground-truth labels CSV (account_id, label)")
    p.add_argument("--output_dir",    default="results",
                   help="Output directory for account_verdicts.csv")
    p.add_argument("--beta",          type=float, default=2.0,
                   help="F-beta metric (default=2.0)")
    p.add_argument("--no_fallback",   action="store_true",
                   help="Don't fall back to Markov label for out-of-BFS accounts")
    args = p.parse_args()

    run_account_verdict(
        tx_csv        = args.tx_csv,
        confirmed_csv = args.confirmed_csv,
        markov_csv    = args.markov_csv,
        gt_csv        = args.gt_csv,
        output_dir    = args.output_dir,
        beta          = args.beta,
        fallback_to_markov = not args.no_fallback,
    )


if __name__ == "__main__":
    main()
