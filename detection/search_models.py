"""Deterministic model families for transfer experiments. Fit on source owners only."""
import numpy as np
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
from sklearn.ensemble import ExtraTreesClassifier, HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, QuantileTransformer, StandardScaler
from sklearn.svm import SVC


def clip(x):
    return np.clip(x, -3, 3)


def estimators(n):
    """All pipelines accept the same dense, numeric columns, in training order."""
    def lr(c):
        return LogisticRegression(C=c, max_iter=1000, random_state=42)

    for c in (.002, .02, .2, 2.):
        yield f"lr_{c}", make_pipeline(StandardScaler(), lr(c))
    for c in (.02, .2):
        yield f"clip_{c}", make_pipeline(StandardScaler(), FunctionTransformer(clip), lr(c))
    rank = QuantileTransformer(n_quantiles=min(n, 100), random_state=42)
    yield "rank", make_pipeline(rank, StandardScaler(), lr(.2))
    yield "lda", make_pipeline(StandardScaler(), LinearDiscriminantAnalysis(solver="lsqr", shrinkage="auto"))
    yield "knn", make_pipeline(StandardScaler(), FunctionTransformer(clip),
                               KNeighborsClassifier(n_neighbors=min(n, 15), weights="distance"))
    yield "svm", make_pipeline(StandardScaler(), FunctionTransformer(clip),
                               SVC(C=2., probability=True, random_state=42))
    for leaf in (1, 5):
        for name, family in (("rf", RandomForestClassifier), ("extra", ExtraTreesClassifier)):
            yield f"{name}_{leaf}", family(n_estimators=96, min_samples_leaf=leaf,
                                          random_state=42, n_jobs=1)
    for leaves in (3, 9):
        yield f"boost_{leaves}", HistGradientBoostingClassifier(
            max_iter=60, learning_rate=.1, max_leaf_nodes=leaves, l2_regularization=1.,
            min_samples_leaf=10, early_stopping=False, random_state=42)


BLENDS = {
    "forest_vote": ("rf_1", "rf_5", "extra_1", "extra_5"),
    "linear_vote": ("rank", "clip_0.2", "lr_0.02", "lda"),
    "mixed_vote": ("rf_1", "extra_1", "rank", "clip_0.2", "boost_9", "svm"),
    "soft_vote": ("lr_0.2", "extra_5", "rank", "lda"),
}


def candidates(x, y, targets):
    """Yield each model's probability vector per target in the supplied row order."""
    if not x.index.equals(y.index):
        raise ValueError("Training labels and features must be aligned by account")
    training = x.to_numpy(dtype=float)
    stacked = np.vstack([v.loc[:, x.columns].to_numpy(dtype=float) for v in targets.values()])
    cuts = np.cumsum([len(v) for v in targets.values()])[:-1]
    scores = {}
    for name, estimator in estimators(len(training)):
        estimator.fit(training, y.to_numpy())
        p = estimator.predict_proba(stacked)[:, 1]
        scores[name] = p
        yield name, dict(zip(targets, np.split(p, cuts)))
    for name, keys in BLENDS.items():
        p = np.mean([scores[k] for k in keys], axis=0)
        yield name, dict(zip(targets, np.split(p, cuts)))


def refinements(x, y, targets):
    """Focused variants after the initial comparison, compatible with core-only frames."""
    if not x.index.equals(y.index):
        raise ValueError("Training labels and features must be aligned by account")
    stacked = np.vstack([v.loc[:, x.columns].to_numpy(dtype=float) for v in targets.values()])
    cuts = np.cumsum([len(v) for v in targets.values()])[:-1]
    train = x.to_numpy(dtype=float)
    labels = y.to_numpy()
    scale = StandardScaler().fit(train)
    a, b = scale.transform(train), scale.transform(stacked)
    for bound in (1.5, 2., 2.5):
        for k in (25, 35, 45):
            model = KNeighborsClassifier(n_neighbors=min(k, len(train)), weights="distance")
            model.fit(np.clip(a, -bound, bound), labels)
            p = model.predict_proba(np.clip(b, -bound, bound))[:, 1]
            yield f"knn_{bound:g}_{k}", dict(zip(targets, np.split(p, cuts)))
    if "history_partner_fraction" not in x:
        return
    history = x.columns.str.startswith("history_")
    unsupervised = ~x.columns.str.endswith("_llr")
    compact = history & x.columns.str.contains("partner|diversity|amount_width|amount_log_sd")
    for view, mask in (("compact", compact), ("history", history & unsupervised),
                       ("no_llr", unsupervised)):
        for name, estimator in (
            ("lr", make_pipeline(StandardScaler(), LogisticRegression(C=.2, max_iter=1000))),
            ("extra", ExtraTreesClassifier(n_estimators=96, min_samples_leaf=2,
                                           random_state=42, n_jobs=1))):
            estimator.fit(train[:, mask], labels)
            p = estimator.predict_proba(stacked[:, mask])[:, 1]
            yield f"{view}_{name}", dict(zip(targets, np.split(p, cuts)))


def final_refinements(x, y, targets):
    yield from _neighbours(x, y, targets, tight=False)


def tight_refinements(x, y, targets):
    yield from _neighbours(x, y, targets, tight=True)


def _neighbours(x, y, targets, tight):
    """Sweep neighbour metrics and local projections without fitting on target rows."""
    from sklearn.decomposition import PCA
    from sklearn.neighbors import NearestNeighbors

    if not x.index.equals(y.index):
        raise ValueError("Training labels and features must be aligned by account")
    query = np.vstack([v.loc[:, x.columns].to_numpy(dtype=float) for v in targets.values()])
    cuts = np.cumsum([len(v) for v in targets.values()])[:-1]
    train = x.to_numpy(dtype=float)
    labels = y.to_numpy()
    scale = StandardScaler().fit(train)
    a, b = clip(scale.transform(train)), clip(scale.transform(query))
    lr = LogisticRegression(C=2., max_iter=1000).fit(a, labels).predict_proba(b)[:, 1]
    svm = SVC(C=5., probability=True, random_state=42).fit(a, labels).predict_proba(b)[:, 1]
    if not tight:
        yield "rbf5", dict(zip(targets, np.split(svm, cuts)))
    pca = PCA(n_components=.95, svd_solver="full").fit(a)
    spaces = [("l1", "manhattan", a, b), ("l2", "euclidean", a, b),
              ("pca", "euclidean", pca.transform(a), pca.transform(b))]
    for bound in ((1.75, 2., 2.25) if tight else ()):
        spaces.append((f"clip{bound:g}", "euclidean", np.clip(a, -bound, bound), np.clip(b, -bound, bound)))
    for space, metric, source, target in (spaces[3:] if tight else spaces):
        nn = NearestNeighbors(n_neighbors=min(35, len(source)), metric=metric, algorithm="brute")
        distances, indices = nn.fit(source).kneighbors(target)
        responses = labels[indices]
        widths = (19, 21, 23, 24, 25, 26, 27, 29, 31) if space.startswith("clip") else (3, 5, 9, 15, 21, 31, 35)
        for k in widths:
            d = distances[:, :k]
            exact = d == 0.
            w = np.divide(1., d, out=np.zeros_like(d), where=~exact)
            w = np.where(exact.any(axis=1, keepdims=True), exact, w)
            local = responses[:, :k]
            weighted = np.sum(w * local, axis=1) / w.sum(axis=1)
            key = f"local_{space}_{k}"
            yield key, dict(zip(targets, np.split(weighted, cuts)))
            yield key + "_uniform", dict(zip(targets, np.split(local.mean(axis=1), cuts)))
            if k in (9, 15, 25, 35):
                for percent in (25, 50, 75):
                    p = (weighted * (100-percent) + lr * percent) / 100.
                    yield key + f"_lr{percent}", dict(zip(targets, np.split(p, cuts)))
                yield key + "_rbf", dict(zip(targets, np.split((weighted+svm)/2, cuts)))


def cross_refinements(x, y, targets):
    """Soft voting across full, history-only and label-free feature views."""
    from itertools import combinations

    if not x.index.equals(y.index):
        raise ValueError("Training labels and features must be aligned by account")
    history = x.columns.str.startswith("history_")
    if not history.any() or history.all():
        return
    cols = x.columns[history]
    raw = x.columns[~x.columns.str.endswith("_llr")]
    views = {
        "all25": (x.columns, 2., KNeighborsClassifier(n_neighbors=min(25, len(y)), weights="distance")),
        "new15": (cols, 3., KNeighborsClassifier(n_neighbors=min(15, len(y)), weights="distance")),
        "new5": (cols, 3., KNeighborsClassifier(n_neighbors=min(5, len(y)))),
        "newlr": (cols, np.inf, LogisticRegression(C=2., max_iter=1000)),
        "extra": (raw, None, ExtraTreesClassifier(n_estimators=96, min_samples_leaf=2,
                                                  random_state=42, n_jobs=1)),
    }
    cuts = np.cumsum([len(v) for v in targets.values()])[:-1]
    scores = {}
    for key, (columns, bound, model) in views.items():
        training = x[columns].to_numpy(dtype=float)
        query = np.vstack([v[columns].to_numpy(dtype=float) for v in targets.values()])
        if bound:
            scaler = StandardScaler().fit(training)
            training = np.clip(scaler.transform(training), -bound, bound)
            query = np.clip(scaler.transform(query), -bound, bound)
        scores[key] = model.fit(training, y.to_numpy()).predict_proba(query)[:, 1]
    for a, b in combinations(scores, 2):
        for w in (25, 50, 75):
            p = (w * scores[a] + (100-w) * scores[b]) / 100
            yield f"cross_{a}_{b}_{w}", dict(zip(targets, np.split(p, cuts)))


def vote_refinements(x, y, targets):
    """Refine the history neighbour and no-LLR forest blend, retaining k5/leaf2/25%."""
    if not x.index.equals(y.index):
        raise ValueError("Training labels and features must be aligned by account")
    history = x.columns.str.startswith("history_")
    if not history.any() or history.all():
        return
    raw = ~x.columns.str.endswith("_llr")
    train = x.to_numpy(dtype=float)
    query = np.vstack([v.loc[:, x.columns].to_numpy(dtype=float) for v in targets.values()])
    cuts = np.cumsum([len(v) for v in targets.values()])[:-1]
    labels = y.to_numpy()
    scaler = StandardScaler().fit(train[:, history])
    a, b = clip(scaler.transform(train[:, history])), clip(scaler.transform(query[:, history]))
    local = {}
    for k in (3, 5, 7, 9):
        model = KNeighborsClassifier(n_neighbors=min(k, len(y)))
        local[k] = model.fit(a, labels).predict_proba(b)[:, 1]
    for leaf in (1, 2, 4):
        model = ExtraTreesClassifier(n_estimators=96, min_samples_leaf=leaf,
                                     random_state=42, n_jobs=1)
        forest = model.fit(train[:, raw], labels).predict_proba(query[:, raw])[:, 1]
        for k, neighbours in local.items():
            for weight in (10, 15, 20, 25, 30, 35, 40):
                p = (weight * neighbours + (100 - weight) * forest) / 100
                yield f"vote_k{k}_leaf{leaf}_w{weight}", dict(zip(targets, np.split(p, cuts)))
