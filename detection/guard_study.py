"""Sequential candidate experiments. Run python -m detection.guard_study --output study.csv."""
import argparse
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import torch
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from detection.behaviour import fit_model, split
from detection.candidate_verifier import constrained_cutoff, expand
from detection.evaluation import metrics
from detection.stage1 import select_transitions
from detection.stage2 import experiment_flows
from detection.stage2_refinements import reliability
from detection.stage2_study import FILES, prepare


def populations(directory, cache=None):
    """Share source transformations across synthetic cohorts without repeating uploads."""
    for seed in (8800, 9800, 10800):
        data = (joblib.load(cache / f"{seed}.joblib") if cache else prepare(directory, seed))
        if seed == 8800:
            merged = ({}, {}, {}, {})
        for i, table in enumerate(data):
            for key, value in table.items():
                k = key[1] if i == 2 else key
                if k in FILES and seed != 8800:
                    continue
                target = k if k in FILES else str(seed + int(k))
                merged[i][(key[0], target) if i == 2 else target] = value
    return merged


def stability(graph, owners):
    """Observable normal-activity proxies, computed without account labels."""
    rows = []
    for owner in owners:
        records = []
        for edges, attr in ((graph.received[owner], "src"), (graph.sent[owner], "dst")):
            partners = {}
            for e in edges:
                partners.setdefault(getattr(e, attr), []).append(e)
            recurring = regular = 0
            for group in partners.values():
                if (group[-1].time - group[0].time).days >= 30:
                    recurring += len(group)
                for a, b in zip(group, group[1:]):
                    if 26 <= (b.time-a.time).days <= 35 and min(a.amount, b.amount) >= .9*max(a.amount, b.amount):
                        regular += 1
            records.extend([recurring/max(1, len(edges)), regular/max(1, len(edges))])
        rows.append(records)
    return pd.DataFrame(rows, index=owners, columns=["long_in", "monthly_in", "long_out", "monthly_out"])


def flags(frame, cutoff, seed_cutoff, score="verify"):
    threshold = np.where(frame.seed, seed_cutoff, cutoff)
    return frame.candidate & (frame[score] >= threshold)


def optimize(y, frame, cutoff):
    """Minimise source OOF false alerts while retaining guarded TP count."""
    original = flags(frame, cutoff, cutoff/10)
    required = y[original].sum()
    best = (int((1-y[original]).sum()), -required, 0.)
    pair = cutoff, cutoff/10
    for neighbor in np.unique(np.r_[cutoff, np.linspace(.1, 1, 19)]):
        for seed in np.unique(np.r_[cutoff/10, np.linspace(0, neighbor, 21)]):
            if seed > neighbor:
                continue
            accepted = flags(frame, neighbor, seed)
            hits = y[accepted].sum()
            loss = (int(accepted.sum()-hits), -hits, abs(cutoff-neighbor)+abs(cutoff/10-seed))
            if hits >= required and loss < best:
                best, pair = loss, (neighbor, seed)
    return pair


class Trial:
    def __init__(self, data, source):
        self.graphs, self.flow, features, self.labels = data
        self.source = source
        self.parts = {k: features[source, k] for k in self.labels}
        train, test = split(self.labels[source])
        self.y = self.labels[source].loc[train]
        self.ids = {k: (test if k == source else split(y)[0] if k in FILES else y.index)
                    for k, y in self.labels.items()}
        self.joint = {k: base.join(self.flow[k]).join(net)
                      for k, (base, _, net) in self.parts.items()}
        base, extra, _ = self.parts[source]
        self.x = self.joint[source].loc[train]
        self.seed_model, self.seed_t, p, _ = fit_model(base.loc[train], self.y, True, extra)
        self.verifier, _, v, _ = fit_model(self.x, self.y, True, extra)
        self.train = self.frame(source, train, p, v)
        self.cutoff = constrained_cutoff(self.y, self.train.seed, self.train.candidate,
                                         self.train["verify"])
        self.frames = {}
        for k, (base, extra, _) in self.parts.items():
            ids = test if k == source else base.index
            x = self.joint[k].join(extra).loc[ids]
            self.frames[k] = self.frame(k, ids, self.predict(self.seed_model, x),
                                        self.predict(self.verifier, x))

    @staticmethod
    def predict(model, x):
        return model.predict_proba(x[model.feature_names_in_])[:, 1]

    def frame(self, k, ids, p, v):
        df = pd.DataFrame(dict(markov=p, verify=v, seed=p >= self.seed_t), index=ids)
        df["candidate"] = expand(self.graphs[k], df.seed)
        return df

    def financial(self):
        if "financial" in self.train:
            return
        blocks = experiment_flows("A8", self.graphs, self.flow, self.source, self.labels)
        model, _, raw, _ = fit_model(blocks[self.source].loc[self.y.index], self.y, True)
        self.train["financial"] = raw
        for k, frame in self.frames.items():
            frame["financial"] = self.predict(model, blocks[k].loc[frame.index])
        for k, frame in [(self.source, self.train), *self.frames.items()]:
            w = .5 * reliability(self.graphs[k], frame.index)
            frame["weighted"] = (1-w)*frame.markov + w*frame.financial

    def retrain(self, method):
        if method + "_score" in self.frames[self.source]:
            return
        y, train = self.y, self.train
        joint = self.joint
        if method == "stability":
            joint = {k: x.join(stability(self.graphs[k], x.index)) for k, x in joint.items()}
        mask = pd.Series(True, index=y.index)
        weights = np.ones(len(y))
        negatives = y.eq(0)
        # Source is nearly separable. Include the hardest near-misses for support.
        hard = train.loc[negatives, "verify"].nlargest(max(5, int(.1*negatives.sum()))).index
        if method == "hard":
            weights[negatives & (train.seed | train.index.isin(hard))] = 3
        if method == "candidate":
            mask = train.candidate.copy()
            for label in (0, 1):
                needed = max(0, 10-int((mask & y.eq(label)).sum()))
                supplement = train.loc[~mask & y.eq(label), "markov"].nlargest(needed)
                mask.loc[supplement.index] = True
        selected = self.parts[self.source][1]
        keys = select_transitions(selected, y[mask], maximum=3)
        model = make_pipeline(StandardScaler(), LogisticRegression(C=.2, max_iter=1000))
        model.fit(joint[self.source].join(selected[keys]).loc[y[mask].index], y[mask],
                  logisticregression__sample_weight=weights[mask])
        for k, df in self.frames.items():
            df[method + "_score"] = self.predict(model, joint[k].join(self.parts[k][1][keys]).loc[df.index])

    def run(self, name):
        t = self.cutoff
        neighbor, seed = t, t/10
        score = "verify"
        if name == "adaptive":
            # Decrease the learned seed barrier as Markov confidence increases.
            weakest = self.train.loc[self.train.seed & self.y.eq(1)]
            margin = ((1-weakest.markov)/(1-self.seed_t+1e-9)).clip(lower=.01)
            scale = min(t, (weakest["verify"]/margin).min())
        elif name == "constrained":
            neighbor, seed = optimize(self.y, self.train, t)
        elif name == "weighted":
            self.financial()
            score = name
            neighbor = constrained_cutoff(self.y, self.train.seed, self.train.candidate,
                                           self.train.weighted)
            seed = neighbor/10
        elif name in ("hard", "candidate", "stability"):
            self.retrain(name)
            score = name + "_score"
        elif name == "disagreement":
            self.financial()
            def inputs(f):
                x = f[["markov", "verify", "financial"]].copy()
                x["spread"] = x.max(axis=1)-x.min(axis=1)
                return x
            x = inputs(self.train)
            limit = max(.1, x.spread.quantile(.75))
            subset = x.spread >= limit
            if self.y[subset].nunique() < 2:
                subset = x.spread >= x.spread.median()
            if self.y[subset].nunique() < 2:
                subset = x.spread >= 0
            model = LogisticRegression(C=1).fit(x[subset], self.y[subset])
            for f in self.frames.values():
                v = inputs(f)
                f[name] = np.where(v.spread >= limit, model.predict_proba(v)[:, 1], f["verify"])
            score = name
        elif name == "combined":
            self.financial()
            for method in ("hard", "stability", "candidate"):
                self.retrain(method)
            score = name
            for f in self.frames.values():
                f[name] = combined_score(f, t)
        elif name != "guarded":
            raise ValueError(name)
        for k, df in self.frames.items():
            barrier = seed
            if name == "adaptive":
                barrier = scale*((1-df.markov)/(1-self.seed_t+1e-9)).clip(.01, 1)
            accepted = flags(df, neighbor, barrier, score)
            previous = flags(df, t, t/10)
            ids = self.ids[k]
            y = self.labels[k].loc[ids]
            prev, current = previous.loc[ids], accepted.loc[ids]
            group = ("within" if k == self.source else "audit" if k in FILES else
                     "stress" if int(k)<9800 else "fresh" if int(k)<10800 else "holdout")
            yield dict(experiment=name, source=self.source, target=k, cohort=group,
                       recovered=int(y[current & ~prev].sum()), lost=int(y[prev & ~current].sum()),
                       **metrics(y, df[score].where(df.candidate, 0).loc[ids], current))


def combined_score(frame, cutoff):
    """Use two conservative verifiers and require corroboration for recoveries."""
    score = (frame.hard_score + frame.stability_score) / 2
    # A candidate-only classifier is permissive. Require both classifiers
    # to reach the full neighbour threshold before restoring a rejected alert.
    rescue = (frame.candidate_score >= cutoff) & (frame.weighted >= cutoff)
    return score.where(~rescue, np.maximum(score, frame.weighted))


METHODS = ["guarded", "adaptive", "constrained", "weighted", "hard", "candidate",
           "disagreement", "stability", "combined"]


def study(data):
    trials = [Trial(data, source) for source in FILES]
    for name in METHODS:
        rows = pd.DataFrame(row for trial in trials for row in trial.run(name))
        print(name, rows.groupby("cohort").agg(dict(accuracy="mean", f2="mean", fp="sum",
                                                     fn="sum", recovered="sum", lost="sum")), flush=True)
        yield rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--uploads", type=Path, default=Path("uploads"))
    parser.add_argument("--cache", type=Path, help="Trusted local prepare() caches named by seed")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    torch.set_num_threads(1)
    with threadpool_limits(1):
        pd.concat(study(populations(args.uploads, args.cache))).to_csv(args.output, index=False)
