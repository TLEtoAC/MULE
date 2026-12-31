"""Unlabelled peer, neighbourhood, and masked-view prediction models."""
import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from sklearn.ensemble import ExtraTreesRegressor, IsolationForest
from sklearn.model_selection import KFold
from sklearn.neighbors import LocalOutlierFactor
from sklearn.preprocessing import RobustScaler
from threadpoolctl import threadpool_limits


FAMILIES = ("role", "temporal", "flow", "dependency", "graph", "coordination")


def percentile(x, group=None):
    """Midrank with a zero for ties across the whole reference group."""
    ref = x if group is None else x.groupby(group)
    n = x.count() if group is None else ref.transform("count")
    p = (ref.rank(method="average") - 1) / np.maximum(1, n - 1)
    return p.where(ref.rank(method="max") - ref.rank(method="min") < n - 1, 0).fillna(0)


def context(events, index):
    ends = pd.concat([events.src, events.dst], ignore_index=True)
    counts = ends.value_counts().reindex(index, fill_value=0)
    a = index.get_indexer(events.src)
    b = index.get_indexer(events.dst)
    ok = (a >= 0) & (b >= 0) & (a != b)
    adj = csr_matrix((np.ones(ok.sum()), (a[ok], b[ok])), shape=(len(index),)*2)
    # Mean message passing in each direction. Downweight ubiquitous hubs.
    def transition(matrix):
        matrix = matrix.tocsr()
        matrix.data = np.log1p(matrix.data)
        popular = np.bincount(matrix.indices, minlength=len(index))
        matrix.data /= np.sqrt(popular[matrix.indices])
        return matrix.multiply(1/np.maximum(1, matrix.sum(axis=1).A1)[:, None]).tocsr()
    return counts, transition(adj), transition(adj.T)


def experts(features, counts, links):
    """Shrink sparse peer ranks towards pooled ranks. Preserve magnitude on ties."""
    group = features.role_name + ":" + np.floor(np.log2(counts+1)).astype(int).astype(str)
    size = group.map(group.value_counts())
    w = size / (size + 24)
    result = pd.DataFrame(index=features.index)
    for family in FAMILIES:
        q = features[family + "_quality"]
        votes = []
        for key in features:
            # Network proximity informs representation learning and leads only.
            if key == "graph_relay_neighbours":
                continue
            if not key.startswith(family + "_") or key.endswith(("_quality", "_name", "_benign")):
                continue
            x = features[key].clip(lower=0).where(q > 0)
            # Compare with direct neighbours only when they have observable values.
            degree = links @ x.notna().to_numpy(dtype=float)
            local = (links @ x.fillna(0).to_numpy()) / np.maximum(1e-8, degree)
            contrast = ((x - local) / (x.abs() + local + 1e-8)).clip(lower=0)
            relative = w * percentile(x, group) + (1-w) * percentile(x)
            magnitude = x.clip(upper=1)
            vote = np.sqrt(magnitude * (0.5*magnitude + 0.5*relative))
            votes.append((vote + .1 * np.minimum(1, degree) * contrast * (1-vote)).fillna(0))
        ranked = np.sort(np.column_stack(votes), axis=1)
        result[family] = .65*ranked[:, -1] + .35*ranked[:, -2:].mean(axis=1)
    return result


@threadpool_limits.wrap(limits=1)
def learn(events, features, seed):
    counts, outgoing, incoming = context(events, features.index)
    evidence = experts(features, counts, outgoing + incoming)
    evidence["masked"] = 0.
    evidence["anomaly"] = 0.
    # Training is transductive within the supplied observation horizon only.
    use = counts.to_numpy() > 0
    n = int(use.sum())
    if n < 16:
        return evidence
    x = features.select_dtypes("number").fillna(0)
    x = x.loc[:, x.nunique() > 1]
    if x.empty:
        return evidence
    z = RobustScaler().fit_transform(x.to_numpy()).clip(-6, 6)
    out, inc = outgoing @ z, incoming @ z
    full = np.column_stack([z, out, inc, outgoing @ inc, incoming @ out])[use]
    iso = IsolationForest(n_estimators=80, max_samples=min(512,n), random_state=seed)
    iso.fit(full)
    rng = np.random.default_rng(seed)
    train = rng.choice(n, min(n, 4096), replace=False)
    lof = LocalOutlierFactor(n_neighbors=min(25, int(np.sqrt(n))), novelty=True)
    lof.fit(full[train])
    local = np.concatenate([-lof.score_samples(block) for block in
                            np.array_split(full, max(1, (n+2047)//2048))])
    # Rank only positive deviations above the median. Rarity alone cannot flag.
    def tail(values):
        return (2*percentile(pd.Series(values))-1).clip(lower=0).to_numpy()
    evidence.loc[use, "anomaly"] = (tail(-iso.score_samples(full)) + tail(local)) / 2
    # Cross-fit two masked prediction tasks. No target columns, including their
    # neighbourhood aggregates, are present in the predictor block.
    block = x.columns.str.startswith(("graph_", "coordination_", "flow_", "dependency_"))
    errors = []
    for mask in (block, ~block):
        if not mask.any() or mask.all():
            continue
        inputs = full[:, np.tile(~mask, 5)]
        targets = z[use][:, mask]
        pred = np.zeros_like(targets)
        for fit, test in KFold(3, shuffle=True, random_state=seed).split(inputs):
            fit = rng.choice(fit, min(len(fit), 16000), replace=False)
            model = ExtraTreesRegressor(n_estimators=24, min_samples_leaf=4,
                                        max_depth=12, random_state=seed)
            model.fit(inputs[fit], targets[fit].squeeze(axis=1) if targets.shape[1]==1 else targets[fit])
            pred[test] = model.predict(inputs[test]).reshape(len(test), -1)
        errors.append(tail(np.mean((targets - pred)**2, axis=1)))
    if errors:
        evidence.loc[use, "masked"] = np.mean(errors, axis=0)
    return evidence
