"""
BGLR Pipeline — Main Runner
Executes all 5 stages end-to-end.

Usage:
    python run_pipeline.py \
        --tx_csv      data/bfs_chains_transactions.csv \
        --summary_csv data/bfs_chains_summary.csv \
        --output_dir  results/ \
        --epochs      100 \
        --method      hdbscan
"""

import argparse
import os
import torch
import pandas as pd
import numpy as np

from stage1_feature_extraction import ChainFeatureBuilder
from stage2_augmentation        import GraphAugmentor
from stage3_gnn_training        import BGLRModel, BGLRTrainer
from stage4_clustering          import ChainClusterer
from stage5_mule_scoring        import MuleClusterScorer, build_final_output


# ─── Defaults ─────────────────────────────────────────────────────────────────

NODE_IN_DIM  = 12
EDGE_IN_DIM  = 5
GRAPH_IN_DIM = 7


def parse_args():
    p = argparse.ArgumentParser(description="BGLR Mule Chain Pipeline")
    p.add_argument("--tx_csv",       required=True)
    p.add_argument("--summary_csv",  required=True)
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

    chain_ids     = [d.chain_id      for d in data_list]
    gt_mule_nodes = [d.gt_mule_nodes for d in data_list]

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
        method       = args.method,
        reduce_dim   = True,
        pca_components = 16,
        min_cluster_size = 5,
        min_samples      = 3,
        n_clusters   = args.n_clusters,
        auto_k       = args.auto_k,
    )
    labels    = clusterer.fit_predict(embeddings)
    chain_df  = clusterer.build_cluster_df(chain_ids, embeddings, gt_mule_nodes)
    chain_df_path = os.path.join(args.output_dir, "chain_clusters.csv")
    chain_df.to_csv(chain_df_path, index=False)
    print(f"  Cluster assignments saved → {chain_df_path}")

    # ── Stage 5: Mule scoring ─────────────────────────────────────────────────
    print("\n=== Stage 5: Mule Cluster Scoring ===")
    scorer = MuleClusterScorer(
        threshold        = args.threshold,
        threshold_method = "gmm" if args.threshold is None else "fixed",
        top_pct          = args.top_pct,
    )
    scorer.fit(chain_df)
    print("\nCluster report:")
    print(scorer.report().to_string(index=False))

    summary_df = pd.read_csv(args.summary_csv)
    final_df   = build_final_output(chain_df, summary_df, scorer)
    final_path = os.path.join(args.output_dir, "confirmed_mule_chains.csv")
    final_df.to_csv(final_path, index=False)

    mule_count = final_df["confirmed_mule_chain"].sum()
    total      = len(final_df)
    print(f"\n=== Done ===")
    print(f"  Total chains evaluated : {total}")
    print(f"  Confirmed mule chains  : {mule_count}")
    print(f"  False positives removed: {total - mule_count}")
    print(f"  Results saved → {final_path}")


if __name__ == "__main__":
    main()
