"""
BGLR Pipeline — Main Runner  (v2)
Executes all 6 stages end-to-end.

Usage:
    python run_pipeline.py \\
        --tx_csv      bfs_transaction_paths.csv \\
        --summary_csv bfs_chain_summary.csv \\
        --output_dir  results/ \\
        --epochs      100 \\
        --method      hdbscan \\
        --noise_min_anomaly 0.30 \\
        --gt_csv      latest_dataset.csv \\
        --markov_csv  markov_steady_states.csv

Stages:
    Stage 1  Feature extraction     (ChainFeatureBuilder)
    Stage 2  Graph augmentation     (GraphAugmentor — applied inside trainer)
    Stage 3  GNN training + embed   (BGLRModel / BGLRTrainer)
    Stage 4  Clustering             (ChainClusterer)
    Stage 5a Cluster mule scoring   (MuleClusterScorer)
    Stage 5b Noise chain rescoring  (score_noise_chains — fixes HDBSCAN FNs)
    Stage 6  Account-level verdict  (stage6_account_verdict)
"""

import argparse
import os
import sys
import torch
import pandas as pd
import numpy as np

# Ensure BGLR2 directory is on path for local imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from stage1_feature_extraction import ChainFeatureBuilder
from stage2_augmentation        import GraphAugmentor
from stage3_gnn_training        import BGLRModel, BGLRTrainer
from stage4_clustering          import ChainClusterer
from stage5_mule_scoring        import MuleClusterScorer, build_final_output, score_noise_chains
from stage6_account_verdict     import run_account_verdict


# ─── Defaults ─────────────────────────────────────────────────────────────────

NODE_IN_DIM  = 12
EDGE_IN_DIM  = 5
GRAPH_IN_DIM = 7


def parse_args():
    p = argparse.ArgumentParser(description="BGLR Mule Chain Pipeline v2")
    p.add_argument("--tx_csv",       required=True,
                   help="Path to bfs_transaction_paths.csv")
    p.add_argument("--summary_csv",  required=True,
                   help="Path to bfs_chain_summary.csv")
    p.add_argument("--output_dir",   default="results")
    p.add_argument("--epochs",       type=int,   default=100)
    p.add_argument("--batch_size",   type=int,   default=32)
    p.add_argument("--hidden_dim",   type=int,   default=128)
    p.add_argument("--embed_dim",    type=int,   default=64)
    p.add_argument("--lr",           type=float, default=1e-3)
    p.add_argument("--method",       default="hdbscan",
                   choices=["hdbscan", "kmeans", "ward"])
    p.add_argument("--n_clusters",   type=int,   default=10)
    p.add_argument("--auto_k",       action="store_true", default=True)
    p.add_argument("--top_pct",      type=float, default=0.35,
                   help="Fraction of clusters labelled as mule (percentile threshold)")
    p.add_argument("--threshold",    type=float, default=None,
                   help="Override mule_score threshold (overrides top_pct)")
    p.add_argument("--device",       default="cpu")
    p.add_argument("--loss",         default="bootstrap",
                   choices=["bootstrap", "ntxent"])
    # Stage 5b: noise chain rescoring
    p.add_argument("--noise_min_anomaly",      type=float, default=0.30,
                   help="Min avg Markov anomaly score to flag a noise-cluster chain "
                        "as MULE (Stage 5b). Default=0.30")
    p.add_argument("--noise_min_seed_density", type=float, default=0.0,
                   help="Min Markov seed density to flag noise chain as MULE. "
                        "0.0 = disabled (use anomaly only)")
    p.add_argument("--skip_noise_scoring", action="store_true",
                   help="Skip noise-chain rescoring (Stage 5b)")
    # Stage 6: account-level evaluation
    p.add_argument("--gt_csv",      default=None,
                   help="Ground-truth labels CSV (account_id, label). "
                        "If provided, runs Stage 6 account-level evaluation.")
    p.add_argument("--markov_csv",  default="markov_steady_states.csv",
                   help="Markov steady-state output CSV (for Stage 6)")
    p.add_argument("--beta",        type=float, default=2.0,
                   help="F-beta for evaluation (default=2.0)")
    return p.parse_args()


def main():
    args = parse_args()
    os.makedirs(args.output_dir, exist_ok=True)
    device = args.device if torch.cuda.is_available() or args.device == "cpu" else "cpu"

    # ── Stage 1: Feature extraction ──────────────────────────────────────────
    print("\n=== Stage 1: Feature Extraction ===")
    builder   = ChainFeatureBuilder()
    data_list = builder.build(args.tx_csv, args.summary_csv, fit_scalers=True)
    builder.save_scalers(os.path.join(args.output_dir, "scalers.pkl"))
    print(f"  Loaded {len(data_list)} chain graphs")

    chain_ids         = [d.chain_id       for d in data_list]
    gt_mule_nodes     = [d.gt_mule_nodes  for d in data_list]
    avg_anomaly_list  = [float(d.avg_anomaly)   for d in data_list]
    seed_density_list = [float(d.seed_density)  for d in data_list]

    # ── Stage 2: Augmentation (config only — applied inside trainer) ─────────
    print("\n=== Stage 2: Augmentation Config ===")
    augmentor = GraphAugmentor(
        node_drop_rate=0.20,
        edge_drop_rate=0.25,
        feat_mask_rate=0.20,
        edge_noise_std=0.10,
        num_augmentations=2,
    )
    print("  Augmentor ready (drop_nodes + drop_edges + mask_feats + perturb_edges)")

    # ── Stage 3: GNN Training ─────────────────────────────────────────────────
    print("\n=== Stage 3: BGLR GNN Training ===")
    model = BGLRModel(
        node_in_dim  = NODE_IN_DIM,
        edge_in_dim  = EDGE_IN_DIM,
        graph_in_dim = GRAPH_IN_DIM,
        hidden_dim   = args.hidden_dim,
        embed_dim    = args.embed_dim,
        loss_type    = args.loss,
    )
    trainer = BGLRTrainer(
        model, augmentor, lr=args.lr, device=device)
    model_path = os.path.join(args.output_dir, "bglr_model.pt")
    trainer.fit(
        data_list,
        epochs     = args.epochs,
        batch_size = args.batch_size,
        save_path  = model_path,
    )

    print("\n  Generating embeddings for all chains...")
    embeddings = trainer.get_embeddings(data_list)  # [N, embed_dim]
    emb_path   = os.path.join(args.output_dir, "embeddings.pt")
    torch.save(embeddings, emb_path)
    print(f"  Embeddings saved → {emb_path}  shape={tuple(embeddings.shape)}")

    # ── Stage 4: Clustering ───────────────────────────────────────────────────
    print("\n=== Stage 4: Clustering ===")
    clusterer = ChainClusterer(
        method           = args.method,
        reduce_dim       = True,
        pca_components   = 16,
        min_cluster_size = 5,
        min_samples      = 3,
        n_clusters       = args.n_clusters,
        auto_k           = args.auto_k,
    )
    labels    = clusterer.fit_predict(embeddings)
    chain_df  = clusterer.build_cluster_df(
        chain_ids, embeddings, gt_mule_nodes,
        avg_anomaly_list  = avg_anomaly_list,
        seed_density_list = seed_density_list,
    )
    chain_df_path = os.path.join(args.output_dir, "chain_clusters.csv")
    chain_df.to_csv(chain_df_path, index=False)
    print(f"  Cluster assignments saved → {chain_df_path}")

    noise_chains  = (labels == -1).sum()
    n_clusters_ok = len(set(labels)) - (1 if -1 in labels else 0)
    print(f"  Proper clusters : {n_clusters_ok}")
    print(f"  Noise chains    : {noise_chains}  (will be rescored in Stage 5b)")

    # ── Stage 5a: Cluster mule scoring ───────────────────────────────────────
    print("\n=== Stage 5a: Mule Cluster Scoring ===")
    scorer = MuleClusterScorer(
        threshold        = args.threshold,
        threshold_method = "gmm" if args.threshold is None else "fixed",
        top_pct          = args.top_pct,
        noise_cluster_policy = "exclude",   # handled separately in Stage 5b
    )
    scorer.fit(chain_df)
    print("\nCluster report:")
    print(scorer.report().to_string(index=False))

    summary_df = pd.read_csv(args.summary_csv)
    final_df   = build_final_output(chain_df, summary_df, scorer)

    # ── Stage 5b: Noise chain rescoring ───────────────────────────────────────
    if not args.skip_noise_scoring:
        print(f"\n=== Stage 5b: Noise Chain Rescoring ===")
        print(f"  noise_min_anomaly      = {args.noise_min_anomaly}")
        print(f"  noise_min_seed_density = {args.noise_min_seed_density}")
        final_df = score_noise_chains(
            final_df,
            noise_min_anomaly      = args.noise_min_anomaly,
            noise_min_seed_density = args.noise_min_seed_density,
        )

    # Save final output
    final_path = os.path.join(args.output_dir, "confirmed_mule_chains.csv")
    final_df.to_csv(final_path, index=False)

    mule_count = final_df["confirmed_mule_chain"].sum()
    total      = len(final_df)
    print(f"\n=== BGLR Chain Summary ===")
    print(f"  Total chains evaluated : {total}")
    print(f"  Confirmed mule chains  : {mule_count}")
    print(f"  Non-mule chains        : {total - mule_count}")
    print(f"  Results saved          → {final_path}")

    # Chain-level evaluation (using gt_mule_nodes as proxy)
    true_mule = (final_df["gt_mule_nodes"] > 0).astype(int)
    pred_mule = final_df["confirmed_mule_chain"].astype(int)
    tp = ((true_mule == 1) & (pred_mule == 1)).sum()
    fp = ((true_mule == 0) & (pred_mule == 1)).sum()
    fn = ((true_mule == 1) & (pred_mule == 0)).sum()
    tn = ((true_mule == 0) & (pred_mule == 0)).sum()
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec  = tp / (tp + fn) if (tp + fn) else 0.0
    beta = args.beta
    fb   = (1 + beta**2) * prec * rec / (beta**2 * prec + rec) if (beta**2 * prec + rec) else 0.0
    print(f"\n  Chain-level metrics (gt_mule_nodes > 0 as ground truth):")
    print(f"    TP={tp}  FP={fp}  FN={fn}  TN={tn}")
    print(f"    Precision={prec:.4f}  Recall={rec:.4f}  F{int(beta)}={fb:.4f}")

    # ── Stage 6: Account-level verdict ────────────────────────────────────────
    if args.gt_csv and os.path.exists(args.gt_csv):
        print(f"\n=== Stage 6: Account-Level Verdict ===")
        markov_csv = args.markov_csv
        if not os.path.isabs(markov_csv):
            # Look for it relative to project root (parent of BGLR2)
            candidate = os.path.join(
                os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                markov_csv
            )
            if os.path.exists(candidate):
                markov_csv = candidate

        gt_csv = args.gt_csv
        if not os.path.isabs(gt_csv):
            candidate = os.path.join(
                os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                gt_csv
            )
            if os.path.exists(candidate):
                gt_csv = candidate

        run_account_verdict(
            tx_csv        = args.tx_csv,
            confirmed_csv = final_path,
            markov_csv    = markov_csv,
            gt_csv        = gt_csv,
            output_dir    = args.output_dir,
            beta          = args.beta,
        )
    else:
        if args.gt_csv:
            print(f"\n  [Stage 6 skipped] gt_csv not found: {args.gt_csv}")
        else:
            print(f"\n  [Stage 6 skipped] Pass --gt_csv latest_dataset.csv to enable "
                  f"account-level evaluation.")


if __name__ == "__main__":
    main()
