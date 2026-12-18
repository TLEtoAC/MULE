"""Combine population, peer and prior activity baselines in log space."""
import numpy as np
from sklearn.cluster import KMeans


def prior_means(x, windows):
    # Cumulative totals exclude the period being classified.
    active = (x[:, 2] > 0).astype(float)
    totals = np.vstack([np.zeros(3), np.cumsum(np.log1p(x), axis=0)])
    counts = np.r_[0, active.cumsum()]
    ends = np.arange(len(x))
    means, sizes = [], []
    for width in windows:
        start = np.maximum(0, ends - width)
        n = counts[ends] - counts[start]
        means.append((totals[ends] - totals[start]) / np.maximum(n[:, None], 1))
        sizes.append(n)
    return np.stack(means), np.stack(sizes)


def fit_peers(groups, windows):
    # Cluster historical profiles. Each profile describes an active period
    # using only the earlier activity of its owner.
    samples = []
    for x in groups:
        profiles, sizes = prior_means(x, windows)
        valid = (sizes[-1] >= 2) & (x[:, 2] > 0)
        samples.append(np.column_stack([profiles[-1][valid], np.log1p(x[valid])]))
    data = np.vstack(samples)
    if len(data) < 20:
        return None
    k = min(4, len(np.unique(data[:, :3], axis=0)), len(data)//20)
    model = KMeans(n_clusters=k, n_init=5, random_state=42).fit(data[:, :3])
    cutoffs = [np.quantile(data[model.labels_ == i, 3:], .85, axis=0) for i in range(k)]
    return model.cluster_centers_, np.stack(cutoffs)


def adaptive_limits(x, population, peers, windows):
    history, size = prior_means(x, windows)
    global_log = np.log1p(population)
    reference = np.broadcast_to(global_log, x.shape).copy()
    if peers is not None:
        centers, cutoffs = peers
        nearest = ((history[-1, :, None] - centers)**2).sum(axis=2).argmin(axis=1)
        enough = size[-1] >= 2
        reference[enough] = .5 * (global_log + cutoffs[nearest[enough]])
    valid = size > 0
    personal = history.sum(axis=0) / np.maximum(valid.sum(axis=0)[:, None], 1)
    # Shrink sparse histories toward the reference. A personal burst is
    # measured against twice the typical active-period value.
    weight = .5 * np.minimum(size[-1, :, None] / 5, 1)
    combined = reference + weight * (personal + np.log(2) - reference)
    return np.where(weight > 0, np.expm1(combined), population).T
