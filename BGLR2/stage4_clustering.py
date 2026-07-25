"""
Stage 4 — Clustering
Groups chain embeddings into clusters using HDBSCAN (density-based,
no need to pre-specify k) with a KMeans fallback.
"""

import numpy as np
import torch
import pandas as pd
from sklearn.cluster import KMeans, AgglomerativeClustering
from sklearn.preprocessing import normalize
from sklearn.decomposition import PCA
from sklearn.metrics import silhouette_score
from typing import List, Dict, Optional, Tuple
import warnings

try:
    import hdbscan
    HDBSCAN_AVAILABLE = True
except ImportError:
    HDBSCAN_AVAILABLE = False
    warnings.warn("hdbscan not installed. Falling back to KMeans. "
                  "Install with: pip install hdbscan")


# ─── Dimensionality reduction (optional) ──────────────────────────────────────

def reduce_embeddings(
    embeddings: np.ndarray,
    n_components: int = 16,
    use_pca: bool = True,
) -> np.ndarray:
    """
    Reduce embedding dimension before clustering.
    Helps with high-dim cosine geometry.
    """
    if not use_pca or embeddings.shape[1] <= n_components:
        return embeddings
    pca = PCA(n_components=n_components, random_state=42)
    return pca.fit_transform(embeddings)


# ─── HDBSCAN clustering ────────────────────────────────────────────────────────

def cluster_hdbscan(
    embeddings: np.ndarray,
    min_cluster_size: int = 5,
    min_samples: int = 3,
    metric: str = "euclidean",
) -> np.ndarray:
    """
    Density-based clustering. Label -1 = noise (unchained outliers).
    These are candidate false positives — handled in stage 5.
    """
    if not HDBSCAN_AVAILABLE:
        raise ImportError("Install hdbscan: pip install hdbscan")
    clusterer = hdbscan.HDBSCAN(
        min_cluster_size=min_cluster_size,
        min_samples=min_samples,
        metric=metric,
        cluster_selection_method="eom",
        prediction_data=True,
    )
    labels = clusterer.fit_predict(embeddings)
    return labels, clusterer


# ─── KMeans clustering ────────────────────────────────────────────────────────

def cluster_kmeans(
    embeddings: np.ndarray,
    n_clusters: int = 10,
    auto_k: bool = True,
    k_range: Tuple[int, int] = (2, 20),
    random_state: int = 42,
) -> np.ndarray:
    """
    K-Means clustering. If auto_k=True, selects k via silhouette score.
    """
    emb_norm = normalize(embeddings, norm="l2")

    if auto_k:
        best_k, best_score = n_clusters, -1
        lo, hi = k_range
        hi = min(hi, len(embeddings) - 1)

        for k in range(max(lo, 2), hi + 1):
            km = KMeans(n_clusters=k, n_init=10, random_state=random_state)
            labels = km.fit_predict(emb_norm)
            if len(set(labels)) < 2:
                continue
            score = silhouette_score(emb_norm, labels, sample_size=min(500, len(labels)))
            if score > best_score:
                best_score, best_k = score, k

        print(f"[KMeans] Best k={best_k}, silhouette={best_score:.4f}")
        n_clusters = best_k

    km     = KMeans(n_clusters=n_clusters, n_init=15, random_state=random_state)
    labels = km.fit_predict(emb_norm)
    return labels, km


# ─── Agglomerative (Ward) fallback ────────────────────────────────────────────

def cluster_ward(
    embeddings: np.ndarray,
    n_clusters: int = 10,
) -> np.ndarray:
    agg = AgglomerativeClustering(n_clusters=n_clusters, linkage="ward")
    labels = agg.fit_predict(embeddings)
    return labels, agg


# ─── Main clustering step ─────────────────────────────────────────────────────

class ChainClusterer:

    def __init__(
        self,
        method: str = "hdbscan",      # "hdbscan" | "kmeans" | "ward"
        reduce_dim: bool = True,
        pca_components: int = 16,
        # HDBSCAN params
        min_cluster_size: int = 5,
        min_samples: int = 3,
        # KMeans params
        n_clusters: int = 10,
        auto_k: bool = True,
    ):
        self.method         = method if (method != "hdbscan" or HDBSCAN_AVAILABLE) else "kmeans"
        self.reduce_dim     = reduce_dim
        self.pca_components = pca_components
        self.hdb_params     = dict(min_cluster_size=min_cluster_size, min_samples=min_samples)
        self.km_params      = dict(n_clusters=n_clusters, auto_k=auto_k)
        self.labels_        = None
        self.clusterer_     = None

    def fit_predict(self, embeddings: torch.Tensor) -> np.ndarray:
        emb = embeddings.numpy() if isinstance(embeddings, torch.Tensor) else embeddings
        emb = reduce_embeddings(emb, self.pca_components, self.reduce_dim)

        if self.method == "hdbscan":
            labels, self.clusterer_ = cluster_hdbscan(emb, **self.hdb_params)
        elif self.method == "kmeans":
            labels, self.clusterer_ = cluster_kmeans(emb, **self.km_params)
        else:
            labels, self.clusterer_ = cluster_ward(emb, n_clusters=self.km_params["n_clusters"])

        self.labels_ = labels
        n_clusters = len(set(labels)) - (1 if -1 in labels else 0)
        noise      = (labels == -1).sum() if -1 in labels else 0
        print(f"[{self.method.upper()}] {n_clusters} clusters found | noise points: {noise}")
        return labels

    def build_cluster_df(
        self,
        chain_ids: List[str],
        embeddings: torch.Tensor,
        gt_mule_nodes: List[int],
        avg_anomaly_list: Optional[List[float]] = None,
        seed_density_list: Optional[List[float]] = None,
    ) -> pd.DataFrame:
        """
        Returns a DataFrame with one row per chain:
        chain_id, cluster_label, gt_mule_nodes, avg_anomaly (optional), emb_dim0...
        """
        labels = self.labels_ if self.labels_ is not None else self.fit_predict(embeddings)
        emb    = embeddings.numpy() if isinstance(embeddings, torch.Tensor) else embeddings

        df = pd.DataFrame({
            "chain_id":      chain_ids,
            "cluster_label": labels,
            "gt_mule_nodes": gt_mule_nodes,
        })
        if avg_anomaly_list is not None:
            df["avg_anomaly"]  = avg_anomaly_list
        if seed_density_list is not None:
            df["seed_density"] = seed_density_list
        for i in range(min(emb.shape[1], 8)):   # store first 8 dims for inspection
            df[f"emb_{i}"] = emb[:, i]
        return df


# ─── Quick test ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    torch.manual_seed(0)
    embs = torch.cat([
        torch.randn(20, 64) + torch.tensor([3.0] * 64),
        torch.randn(20, 64) + torch.tensor([-3.0] * 64),
        torch.randn(10, 64),
    ])
    ids   = [f"chain_{i}" for i in range(50)]
    mules = [2] * 20 + [0] * 20 + [1] * 10

    clusterer = ChainClusterer(method="kmeans", auto_k=True, reduce_dim=False)
    clusterer.fit_predict(embs)
    df = clusterer.build_cluster_df(ids, embs, mules)
    print(df.groupby("cluster_label")["gt_mule_nodes"].sum())
