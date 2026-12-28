"""Isolated twelve-method study. Run with python -m detection.generalist_study."""
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, balanced_accuracy_score
from threadpoolctl import threadpool_limits

from detection.generalist_compare import select, summarize
from detection.generalist_features import batch
from detection.generalist_models import build, _table


def inputs(group):
    return group.drop(columns=["label", "population"]).reset_index(drop=True)


def adapt_prior(p, prior):
    """Estimate the target class prior by EM under a label-shift assumption."""
    ratio = np.clip(p, .001, .999)
    ratio = ratio / (1-ratio) * (1-prior) / prior
    q = prior
    for _ in range(20):
        adjusted = q*ratio / (1-q+q*ratio)
        q = np.clip(adjusted.mean(), .005, .5)
    return adjusted


def confidence(votes):
    weights = np.abs(votes-.5) + .05
    return np.average(votes, weights=weights, axis=1)


def experiments(train, meta, adversarial):
    models = {}
    for name, predict in build(train, meta):
        models[name] = predict
        yield name, predict
    raw = list(train.filter(regex="^(history|relay)_"))
    peer = _table(train, list(train.filter(regex="^peer_")))
    yield "07_peer", peer
    relay = models["04_relay"]
    prior = train.label.mean()
    yield "08_prior", lambda x: adapt_prior(relay(x), prior)
    graph = _table(train, raw + list(train.filter(regex="^graph_")))
    yield "09_temporal_graph", graph
    experts = [relay, peer, graph, models["05_mil"]]

    def votes(x):
        return np.column_stack([expert(x) for expert in experts])

    yield "10_confidence", lambda x: confidence(votes(x))
    stack = LogisticRegression(C=5).fit(votes(inputs(meta)), meta.label)
    yield "11_stack", lambda x: stack.predict_proba(votes(x))[:, 1]
    # Rejection sampling on a separate generator stream, targeting confident errors.
    pool = adversarial()
    risk = graph(inputs(pool))
    error = np.abs(pool.label.to_numpy() - risk)
    hard = pool.assign(error=error).sort_values("error", ascending=False)
    hard = hard.groupby(["population", "label"]).head(15).drop(columns="error")
    yield "12_adversarial", _table(pd.concat([train, hard]), raw)


def cutoff(predict, calibration):
    # Equal weight per population. Predict positives down to 55% macro recall.
    scores, weights = [], []
    for _, g in calibration.groupby("population"):
        p = predict(inputs(g))[g.label.to_numpy() == 1]
        scores.extend(p)
        weights.extend([1/len(p)]*len(p))
    order = np.argsort(scores)[::-1]
    mass = np.cumsum(np.asarray(weights)[order])
    return np.asarray(scores)[order[np.searchsorted(mass, .55*mass[-1])]]


def evaluate(name, predict, t, data, cohort):
    for seed, group in data.groupby("population"):
        p = predict(inputs(group))
        y = group.label.to_numpy()
        pred = p >= t
        yield dict(experiment=name, population=seed, cohort=cohort, cutoff=t,
                   prevalence=y.mean(), accuracy=(pred == y).mean(), recall=pred[y == 1].mean(),
                   balanced_accuracy=balanced_accuracy_score(y, pred),
                   ap=average_precision_score(y, p), fp=sum(pred & (y == 0)), fn=sum(~pred & (y == 1)))


def run(load=batch, output=Path(__file__).with_name("generalist_results.csv")):
    train, meta, cal, dev = (load(s, n) for s, n in
                             [(61000, 18), (62000, 6), (63000, 12), (18800, 6)])
    records, frozen = [], {}
    for name, predict in experiments(train, meta, lambda: load(64000, 6)):
        t = cutoff(predict, cal)
        frozen[name] = (predict, t)
        rows = list(evaluate(name, predict, t, dev, "development"))
        records.extend(rows)
        print(summarize(pd.DataFrame(rows)), flush=True)
    assert len(frozen) == 12
    winner = select(pd.DataFrame(records))
    print("Frozen winner", winner, frozen[winner][1], flush=True)
    pd.DataFrame(records).to_csv(output, index=False)
    hidden = load(65000, 6)
    for name, (predict, t) in frozen.items():
        records.extend(evaluate(name, predict, t, hidden, "hidden"))
    for cohort, data in [("development", dev), ("hidden", hidden)]:
        records.extend(evaluate("always_negative", lambda x: np.zeros(len(x)), .5, data, cohort))
    df = pd.DataFrame(records)
    df["selected"] = df.experiment == winner
    df.to_csv(output, index=False)
    print(summarize(df[df.cohort == "hidden"]))


if __name__ == "__main__":
    with threadpool_limits(1):
        run()
