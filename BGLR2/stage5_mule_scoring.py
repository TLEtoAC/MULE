"""
Stage 5 — Cluster Mule Scoring & Final Labelling
Scores each cluster by mule node density, labels mule clusters,
and produces the final list of confirmed mule chains.
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Optional, Tuple
from sklearn.mixture import GaussianMixture


# ─── Cluster-level aggregation ────────────────────────────────────────────────

def compute_cluster_stats(chain_df: pd.DataFrame) -> pd.DataFrame:
    """
    Aggregates per-chain rows into per-cluster statistics.

    Expected columns in chain_df:
        chain_id, cluster_label, gt_mule_nodes
        (optionally: total_nodes, mule_ratio from summary CSV)
    """
    agg = (
        chain_df
        .groupby("cluster_label")
        .agg(
            chain_count       = ("chain_id",       "count"),
            total_gt_mules    = ("gt_mule_nodes",  "sum"),
            mean_gt_mules     = ("gt_mule_nodes",  "mean"),
            max_gt_mules      = ("gt_mule_nodes",  "max"),
            # Optional enriched columns — fill 0 if absent
            total_nodes_sum   = ("total_nodes",    "sum")   if "total_nodes"   in chain_df else ("chain_id", "count"),
            mule_ratio_mean   = ("mule_ratio",     "mean")  if "mule_ratio"    in chain_df else ("chain_id", "count"),
        )
        .reset_index()
    )

    # Mule density = fraction of chains in cluster that have ≥1 mule node
    chains_with_mule = (
        chain_df[chain_df["gt_mule_nodes"] > 0]
        .groupby("cluster_label")["chain_id"].count()
        .rename("chains_with_mule")
    )
    agg = agg.merge(chains_with_mule, on="cluster_label", how="left")
    agg["chains_with_mule"] = agg["chains_with_mule"].fillna(0)
    agg["mule_chain_ratio"] = agg["chains_with_mule"] / agg["chain_count"]

    # Normalised score: weighted combo of density and absolute count
    agg["mule_score"] = (
        0.6 * agg["mule_chain_ratio"] +
        0.4 * (agg["mean_gt_mules"] / (agg["mean_gt_mules"].max() + 1e-9))
    )
    return agg.sort_values("mule_score", ascending=False).reset_index(drop=True)


# ─── Threshold selection ───────────────────────────────────────────────────────

def pick_threshold_gmm(scores: np.ndarray, n_components: int = 2) -> float:
    """
    Fit a 2-component Gaussian Mixture to the mule_score distribution.
    Returns the decision boundary (midpoint between component means).
    Useful when you don't have a labelled validation set.
    """
    gmm = GaussianMixture(n_components=n_components, random_state=42)
    gmm.fit(scores.reshape(-1, 1))
    means = sorted(gmm.means_.flatten())
    return float(np.mean(means))   # midpoint between the two Gaussians


def pick_threshold_percentile(scores: np.ndarray, top_pct: float = 0.35) -> float:
    """Keep clusters in the top `top_pct` fraction by mule_score."""
    return float(np.quantile(scores, 1 - top_pct))


# ─── Final labelling ──────────────────────────────────────────────────────────

class MuleClusterScorer:
    """
    Labels clusters as mule/non-mule and returns confirmed mule chains.
    Noise cluster (label -1 from HDBSCAN) is scored independently.
    """

    def __init__(
        self,
        threshold: Optional[float] = None,
        threshold_method: str = "gmm",   # "gmm" | "percentile" | "fixed"
        top_pct: float = 0.35,
        noise_cluster_policy: str = "exclude",  # "exclude" | "score"
    ):
        self.threshold          = threshold
        self.threshold_method   = threshold_method
        self.top_pct            = top_pct
        self.noise_policy       = noise_cluster_policy

        self.cluster_stats_: Optional[pd.DataFrame] = None
        self.threshold_:     Optional[float]         = None

    def fit(self, chain_df: pd.DataFrame) -> "MuleClusterScorer":
        """Compute cluster stats and select threshold."""
        df = chain_df.copy()
        if self.noise_policy == "exclude":
            df = df[df["cluster_label"] != -1]

        self.cluster_stats_ = compute_cluster_stats(df)
        scores = self.cluster_stats_["mule_score"].values

        if self.threshold is not None:
            self.threshold_ = self.threshold
        elif self.threshold_method == "gmm" and len(scores) >= 4:
            self.threshold_ = pick_threshold_gmm(scores)
        else:
            self.threshold_ = pick_threshold_percentile(scores, self.top_pct)

        self.cluster_stats_["is_mule_cluster"] = (
            self.cluster_stats_["mule_score"] >= self.threshold_
        )

        n_mule = self.cluster_stats_["is_mule_cluster"].sum()
        print(f"[Scorer] threshold={self.threshold_:.4f} | "
              f"mule clusters: {n_mule}/{len(self.cluster_stats_)}")
        return self

    def predict(self, chain_df: pd.DataFrame) -> pd.DataFrame:
        """
        Returns chain_df with added columns:
            is_mule_cluster, mule_score, confirmed_mule_chain
        """
        if self.cluster_stats_ is None:
            raise RuntimeError("Call .fit() first.")

        label_map = self.cluster_stats_.set_index("cluster_label")[
            ["is_mule_cluster", "mule_score"]
        ]
        result = chain_df.merge(label_map, on="cluster_label", how="left")
        result["is_mule_cluster"]       = result["is_mule_cluster"].fillna(False)
        result["mule_score"]            = result["mule_score"].fillna(0.0)
        result["confirmed_mule_chain"]  = result["is_mule_cluster"]
        return result

    def get_mule_chains(self, chain_df: pd.DataFrame) -> List[str]:
        """Returns list of chain_ids that are confirmed mule chains."""
        result = self.predict(chain_df)
        return result[result["confirmed_mule_chain"]]["chain_id"].tolist()

    def report(self) -> pd.DataFrame:
        """Summary of cluster stats with mule labelling."""
        if self.cluster_stats_ is None:
            raise RuntimeError("Call .fit() first.")
        cols = [
            "cluster_label", "chain_count", "total_gt_mules",
            "mule_chain_ratio", "mule_score", "is_mule_cluster",
        ]
        present = [c for c in cols if c in self.cluster_stats_.columns]
        return self.cluster_stats_[present].copy()


# ─── End-to-end summary builder ───────────────────────────────────────────────

def build_final_output(
    chain_df: pd.DataFrame,          # output of ChainClusterer.build_cluster_df
    summary_df: pd.DataFrame,        # original bfs_chains_summary
    scorer: MuleClusterScorer,
) -> pd.DataFrame:
    """
    Merges clustering results with original summary stats and produces
    the final output table ready for reporting / downstream storage.
    """
    result = scorer.predict(chain_df)

    # Merge in original summary fields
    if "chain_id" in summary_df.columns:
        result = result.merge(
            summary_df[["chain_id", "total_nodes", "mule_ratio",
                        "total_flow_amount", "time_span_hours",
                        "dominant_flow"]],
            on="chain_id", how="left",
        )

    output_cols = [
        "chain_id", "cluster_label", "mule_score", "is_mule_cluster",
        "confirmed_mule_chain", "gt_mule_nodes",
        "total_nodes", "mule_ratio", "total_flow_amount",
        "time_span_hours", "dominant_flow",
    ]
    present = [c for c in output_cols if c in result.columns]
    return result[present].sort_values(
        ["confirmed_mule_chain", "mule_score"], ascending=[False, False]
    ).reset_index(drop=True)


# ─── Quick test ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    np.random.seed(0)
    n = 60
    chain_df = pd.DataFrame({
        "chain_id":      [f"chain_{i}" for i in range(n)],
        "cluster_label": ([0]*20 + [1]*20 + [2]*10 + [-1]*10),
        "gt_mule_nodes": (
            np.random.poisson(3, 20).tolist() +   # cluster 0: many mules
            np.random.poisson(0.2, 20).tolist() + # cluster 1: few mules
            np.random.poisson(1, 10).tolist() +   # cluster 2: medium
            np.random.poisson(0.1, 10).tolist()   # noise
        ),
    })

    scorer = MuleClusterScorer(threshold_method="percentile", top_pct=0.4)
    scorer.fit(chain_df)
    print(scorer.report())

    final = scorer.predict(chain_df)
    mule_chains = scorer.get_mule_chains(chain_df)
    print(f"\nConfirmed mule chains: {len(mule_chains)}")
    print(mule_chains[:5])
