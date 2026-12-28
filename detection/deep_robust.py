"""Independent population-robust classifiers for the experimental specialist.

All scaling, weighting and representation learning use labelled source owners.
Only the final pooled forest sees auxiliary synthetic training populations.
"""
import numpy as np
import pandas as pd
import torch
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.preprocessing import StandardScaler
from torch import nn
from torch.nn import functional as F


def _contrastive(z, y):
    """Supervised contrastive loss with the anchor removed from each denominator."""
    z = F.normalize(z, dim=1)
    diagonal = torch.eye(len(z), dtype=torch.bool)
    pairs = (y[:, None] == y[None, :]) & ~diagonal
    similarity = (z @ z.T / .15).masked_fill(diagonal, -1e6)
    count = pairs.sum(1)
    logp = F.log_softmax(similarity, dim=1)
    return -(pairs * logp).sum() / count.sum().clamp_min(1)


def _neural(method, source, truth, domains, target, export=None):
    # Keep initialization and training randomness local to this experiment.
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(192)
        data = torch.from_numpy(source)
        y = torch.from_numpy(truth).float()
        g = torch.as_tensor(domains, dtype=torch.long)
        n_domains = int(g.max()) + 1
        encoder = nn.Sequential(nn.Linear(data.shape[1], 64), nn.ReLU(), nn.Dropout(.15),
                                nn.Linear(64, 24), nn.ReLU())
        classifier = nn.Linear(24, 1)
        discriminator = nn.Linear(24, n_domains)
        modules = nn.ModuleList([encoder, classifier, discriminator])
        opt = torch.optim.AdamW(modules.parameters(), lr=.003)
        # Give each observed class equal mass inside each population for DRO.
        cells = 2*g + y.long()
        inv = 1. / torch.bincount(cells)[cells]
        mass = torch.bincount(g, weights=inv)
        logits = torch.zeros(n_domains)
        pos_weight = ((1-y).sum()/y.sum()).sqrt()
        dro = method == "17_group_dro"
        steps, size = (60, len(data)) if dro else (12, 256)
        for epoch in range(steps):
            for idx in torch.randperm(len(data)).split(size):
                z = encoder(data[idx])
                pred = classifier(z).flatten()
                loss = F.binary_cross_entropy_with_logits(
                    pred, y[idx], reduction="none", pos_weight=None if dro else pos_weight)
                if dro:
                    risks = torch.zeros(n_domains).scatter_add_(0, g[idx], loss*inv[idx])/mass
                    logits += .3 * risks.detach()
                    objective = logits.softmax(0) @ risks
                else:
                    objective = loss.mean()
                    if method == "18_domain_adversarial":
                        # Reverse the domain gradient only on the encoder side.
                        reverse = z.view_as(z)
                        reverse.register_hook(lambda grad: -.2 * grad)
                        objective = objective + F.cross_entropy(discriminator(reverse), g[idx])
                    elif method == "19_contrastive":
                        objective = objective + .15 * _contrastive(z, y[idx])
                opt.zero_grad()
                objective.backward()
                opt.step()
        modules.eval()
        if export is not None:
            export[method] = nn.Sequential(encoder, classifier).eval()
        with torch.no_grad():
            return classifier(encoder(torch.from_numpy(target))).flatten().sigmoid().numpy()


def _forest(seed, oob=False):
    return ExtraTreesClassifier(n_estimators=96, min_samples_leaf=3, bootstrap=oob,
                                oob_score=oob, random_state=seed, n_jobs=1)


def _mistakes(x, y, weights, seed):
    probe = _forest(seed, oob=True).fit(x, y, sample_weight=weights)
    return np.abs(y - probe.oob_decision_function_[:, 1])


def _curriculum(x, y, difficulty, target, export=None):
    """Grow a forest in stages, progressively including harder source owners."""
    model = _forest(192).set_params(warm_start=True)
    # Rank within class to avoid starting with a single-class training set.
    ranks = pd.Series(difficulty).groupby(y).rank(method="min", pct=True).to_numpy()
    for n_trees, fraction in [(24, .5), (48, .75), (96, 1.)]:
        keep = ranks <= fraction
        for cls in (0, 1):
            indices = np.flatnonzero(y == cls)
            keep[indices[np.argmin(difficulty[indices])]] = True
        model.set_params(n_estimators=n_trees).fit(x[keep], y[keep])
    if export is not None:
        export["20_curriculum"] = model
    return model.predict_proba(target)[:, 1]


def build(x, train, labels, groups, aux, export=None):
    """Yield experiments 17–22 in order, with scores aligned to the full owner index."""
    truth = labels.loc[train].to_numpy(dtype=np.float32)
    domains = pd.factorize(groups.loc[train])[0]
    if set(truth) != {0., 1.} or (domains < 0).any():
        raise ValueError("Both classes and complete source population IDs required")
    raw = x.loc[train].to_numpy(dtype=np.float32)
    query = x.to_numpy(dtype=np.float32)
    scaler = StandardScaler().fit(raw)
    a = np.clip(scaler.transform(raw), -5, 5)
    b = np.clip(scaler.transform(query), -5, 5)
    if export is not None:
        export["robust_scale"] = scaler
    for name in ["17_group_dro", "18_domain_adversarial", "19_contrastive"]:
        p = _neural(name, a, truth, domains, b, export)
        yield name, pd.Series(p, index=x.index)

    errors = _mistakes(raw, truth, None, 192)
    p = _curriculum(raw, truth, errors, query, export)
    yield "20_curriculum", pd.Series(p, index=x.index)

    # Out-of-bag residuals estimate difficulty without scoring a tree's own examples.
    for seed in (193, 194):
        updated = _mistakes(raw, truth, 1 + 3*errors, seed)
        errors = (errors + updated) / 2
    hard = _forest(195).fit(raw, truth, sample_weight=1 + 3*errors)
    yield "21_iterative_hard", pd.Series(hard.predict_proba(query)[:, 1], index=x.index)

    extra, extra_labels = aux
    extra_x = extra.loc[:, x.columns].to_numpy(dtype=np.float32)
    extra_y = extra_labels.loc[extra.index].to_numpy(dtype=np.float32)
    combined = _forest(196).fit(np.vstack([raw, extra_x]), np.r_[truth, extra_y])
    if export is not None:
        export["21_iterative_hard"] = hard
        export["22_multi_generator"] = combined
    yield "22_multi_generator", pd.Series(combined.predict_proba(query)[:, 1], index=x.index)
