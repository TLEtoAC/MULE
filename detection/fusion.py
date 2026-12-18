"""Train on account labels after graph construction, or score using frozen weights."""
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

from detection.behaviour import behaviour, fit_model, split
from detection.encoder import context, encode
from detection.evaluation import metrics
from detection.temporal import TemporalGraph


def logit(scores):
    p = np.clip(np.asarray(scores), 1e-7, 1 - 1e-7)
    return np.log(p / (1 - p)).reshape(-1, 1)


def fit_candidates(tables, y, test):
    report = {}
    models = {}
    for name, x in tables.items():
        model, threshold, oof, quality = fit_model(x.loc[y.index], y, details=True)
        # Fit a monotonic sigmoid to cross-fitted scores only.
        calibration = LogisticRegression().fit(logit(oof), y)
        if calibration.coef_[0, 0] <= 0:
            calibration = None
        models[name] = (model, threshold, calibration)
        report[name] = dict(cv_f2=quality)
    # Prefer the simpler candidate on ties. Never use held-out results to select.
    choice = max(report, key=lambda key: report[key]["cv_f2"])
    if test is None:
        return choice, models, report
    for name, x in tables.items():
        model, threshold, _ = models[name]
        p = model.predict_proba(x.loc[test.index])[:, 1]
        report[name]["held_out"] = metrics(test, p, p >= threshold)
    return choice, models, report


def detect(events, labels=None, bundle=None, epochs=30):
    training = bundle is None
    if training:
        train, test = split(labels)
    print("STAGE 1: Markov Steady-State Computation", flush=True)
    if training:
        base, limits = behaviour(events, train)
    else:
        base, limits = behaviour(events, limits=bundle["limits"])
    print("STAGE 2: BFS Chain Tracer", flush=True)
    graph = TemporalGraph(events)
    flow = graph.features(base.index)
    print("STAGE 3: BGLR GNN Pipeline", flush=True)
    if training:
        # Learn the encoder on training statements only. The scored snapshot
        # can contain shared counterparties across account splits.
        training_graph = TemporalGraph(events[events.account_id.isin(train)])
        _, state = encode(training_graph, base.loc[train], epochs=epochs)
    else:
        state = bundle["encoder"]
    z, _ = encode(graph, base, state)
    joint = base.join(flow)
    tables = {"behaviour": base, "flow": joint,
              "graph": joint.join(z).join(context(graph, z, base.index))}
    report = {}
    if training:
        choice, models, report = fit_candidates(tables, labels.loc[train], labels.loc[test])
        bundle = dict(limits=limits, encoder=state, choice=choice, models=models)
    choice = bundle["choice"]
    model, cutoff, calibration = bundle["models"][choice]
    x = tables[choice.split(":")[0]]
    p = model.predict_proba(x)[:, 1]
    score = calibration.predict_proba(logit(p))[:, 1] if calibration else p
    threshold = calibration.predict_proba(logit([cutoff]))[0, 1] if calibration else cutoff
    baseline, t, _ = bundle["models"]["behaviour"]
    markov = base.copy()
    markov["mule_probability"] = baseline.predict_proba(base)[:, 1]
    markov["predicted_mule"] = markov.mule_probability >= t
    markov["markov_f2_threshold"] = t
    verdict = pd.DataFrame(dict(markov_pred=markov.predicted_mule, bglr_pred=p >= cutoff,
                                risk_score=score, threshold=threshold, model=choice), index=x.index)
    verdict["split"] = np.where(x.index.isin(test), "test", "train") if training else "predict"
    if ":" in choice:
        # Tree importance is global, never present it as a local explanation.
        top = np.argsort(-np.asarray(model.feature_importances_))[:3]
        for i, column in enumerate(top, 1):
            verdict[f"global_feature_{i}"] = x.columns[column]
    else:
        contributions = model[0].transform(x) * model[1].coef_[0]
        ranking = np.argsort(-contributions, axis=1)
        for i in range(3):
            order = ranking[:, i]
            verdict[f"feature_{i+1}"] = x.columns[order]
            verdict[f"contribution_{i+1}"] = contributions[np.arange(len(x)), order]
    return bundle, report, markov, verdict, graph, z
