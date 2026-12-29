"""Train on account labels after graph construction, or score using frozen weights."""
import numpy as np
import pandas as pd
from detection.calibration import calibrate, probability, reliability

from detection.behaviour import behaviour, fit_model, split
from detection.encoder import context, encode
from detection.evaluation import metrics
from detection.temporal import TemporalGraph


def fit_candidates(tables, y, test, transitions=None):
    report = {}
    models = {}
    for name, x in tables.items():
        model, threshold, oof, quality = fit_model(x.loc[y.index], y, details=True, transitions=transitions)
        # Fit a monotonic sigmoid to cross-fitted scores only.
        calibration = calibrate(y, oof)
        models[name] = (model, threshold, calibration)
        report[name] = dict(cv_f2=quality)
    # Prefer the simpler candidate on ties. Never use held-out results to select.
    choice = max(report, key=lambda key: report[key]["cv_f2"])
    if test is None:
        return choice, models, report
    for name, x in tables.items():
        model, threshold, calibration = models[name]
        if transitions is not None:
            x = x.join(transitions)[model.feature_names_in_]
        p = model.predict_proba(x.loc[test.index])[:, 1]
        report[name]["reliability"] = reliability(test, p, calibration)
        report[name]["held_out"] = metrics(test, p, p >= threshold)
    return choice, models, report


def tune_target(labels, raw, original):
    """Fit a cutoff on 30% of labelled target owners, audit on the other 70%."""
    audit, tune = split(labels)
    # Count errors at every distinct boundary, including the source decision.
    ordered = raw.loc[tune].sort_values()
    hits = np.r_[0, labels.loc[ordered.index].cumsum()]
    cutoffs = np.unique(np.r_[ordered.values, original])
    below = ordered.searchsorted(cutoffs)
    missed = hits[below]
    false_alarms = len(tune) - below - (hits[-1] - missed)
    baseline = np.searchsorted(cutoffs, original)
    # Minimise errors without missing more positives on the tuning subset.
    errors = np.where(missed <= missed[baseline], missed + false_alarms, np.inf)
    best = np.lexsort((np.abs(cutoffs - original), missed, errors))[0]
    cutoff = float(cutoffs[best])
    scores = raw.loc[audit]
    def evaluate(t):
        return metrics(labels.loc[audit], scores, scores >= t)
    return cutoff, tune, dict(original=evaluate(original), held_out=evaluate(cutoff),
                              tuning_accounts=len(tune))


def detect(events, labels=None, bundle=None, epochs=30, adaptive=False, retune=False, snapshot=None, method="fixed",
           stage1_phase=None, cluster_method="blend", feature_phase=4,
           duration_variant=None, observation_end=None, matrix_output=None, entropy_variant=None, build_router=False, routing="auto"):
    training = bundle is None
    if build_router and (not training or adaptive or stage1_phase is not None):
        raise ValueError("A router requires standard source training")
    if routing not in ("auto", "legacy"):
        raise ValueError("Unknown routing policy")
    routed = not training and "router" in bundle and routing == "auto"
    if routed and (retune or method != "fixed"):
        raise ValueError("Automatic routing uses frozen expert thresholds. Select legacy for overrides")
    if method != "fixed" and (training or retune):
        raise ValueError("Dynamic cutoffs require frozen prediction without retuning")
    if training and retune:
        raise ValueError("Target tuning requires a frozen source model")
    if training:
        train, test = split(labels)
    print("STAGE 1: Markov Steady-State Computation", flush=True)
    if stage1_phase is not None and (not training or adaptive):
        raise ValueError("Stage 1 training requires fixed population limits and no saved bundle")
    if entropy_variant and duration_variant:
        raise ValueError("Choose one experiment at a time")
    if (entropy_variant or duration_variant) and (not training or not (stage1_phase == 2 or
                                                  (stage1_phase == 5 and feature_phase == 2))):
        raise ValueError("Feature experiments require Phase 2 features during training")
    if not training:
        entropy_variant = bundle.get("settings", {}).get("entropy_variant")
        duration_variant = bundle.get("settings", {}).get("duration_variant")
    if observation_end is not None and duration_variant != "censored":
        raise ValueError("Observation end only applies to the censored experiment")
    custom = stage1_phase is not None or (not training and "stage1" in bundle)
    if custom:
        from detection import stage1
        parts, settings = stage1.blocks(events, train if training else None,
                                        None if training else bundle["settings"])
        base, limits = parts[0], settings["limits"]
        if entropy_variant:
            from detection import entropy
            parts[1] = parts[1].join(entropy.features(parts)[entropy_variant])
            if training:
                settings["entropy_variant"] = entropy_variant
        if duration_variant:
            from detection import semimarkov
            data = semimarkov.matrices(events, limits)
            frames = semimarkov.matrix_frames(data)
            added = semimarkov.features(duration_variant, frames, data, events, settings,
                                        train if training else None, observation_end)
            parts[1] = parts[1].join(added)
            if training:
                settings["duration_variant"] = duration_variant
            if matrix_output is not None:
                matrix_output.update(frames)
                matrix_output["features"] = added
    elif training:
        base, limits = behaviour(events, train, adaptive=adaptive)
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
    report = {}
    if custom:
        if training:
            fitted = stage1.fit(parts, labels.loc[train], stage1_phase, cluster_method, feature_phase)
            choice = f"stage1_{stage1_phase}"
            entry = fitted["classifier"], fitted["cutoff"], None
            bundle = dict(encoder=state, limits=limits, choice=choice, settings=settings,
                          stage1=fitted, models={choice: entry, "behaviour": entry})
        choice = bundle["choice"]
        model, cutoff, calibration = bundle["models"][choice]
        x, raw, p = stage1.predict(parts, bundle["stage1"])
        if training:
            scores = pd.Series(p, index=x.index).loc[test]
            report[choice] = dict(held_out=metrics(labels.loc[test], scores, scores >= cutoff),
                                  brier=float(np.mean((scores-labels.loc[test])**2)),
                                  calibration=cluster_method if stage1_phase == 5 else "raw",
                                  C=fitted["c"], feature_phase=fitted["depth"])
    else:
        # Old and adaptive bundles keep their original 42-column behaviour schema.
        core = None if training else bundle.get("core")
        if training and not adaptive:
            core = dict(entropy="both", duration="relative")
        transitions = None
        if core is not None:
            from detection.stage1 import core_features
            base, transitions = core_features(events, base, limits, core,
                                              train if training else None, matrix_output)
        joint = base.join(flow)
        tables = {"behaviour": base, "flow": joint,
                  "graph": joint.join(z).join(context(graph, z, base.index))}
        if training:
            choice, models, report = fit_candidates(tables, labels.loc[train], labels.loc[test], transitions)
            bundle = dict(limits=limits, encoder=state, choice=choice, models=models)
            if build_router:
                from detection.routing import fit_original
                bundle["router"] = dict(original=fit_original(events,labels.loc[train],
                                                               tables["graph"],transitions))
            if core is not None:
                bundle["core"] = core
        choice = bundle["choice"]
        model, cutoff, calibration = bundle["models"][choice]
        x = tables[choice.split(":")[0]]
        if transitions is not None:
            base = base.join(transitions)[bundle["models"]["behaviour"][0].feature_names_in_]
            x = x.join(transitions)[model.feature_names_in_]
        p = model.predict_proba(x)[:, 1]
    expert = None
    if routed:
        from detection.routing import route, predict_original, signature
        components = {}
        from detection import specialist
        router = bundle["router"]
        name, reason = route(events, router["specialist"]["bounds"])
        if name != "legacy":
            expert = name
            calibration = None
            if name == "experiment_32":
                p = specialist.predict(router["specialist"], events, components).loc[x.index].to_numpy()
                cutoff = specialist.CUTOFF
            else:
                p, cutoff = predict_original(router["original"], events, tables["graph"], transitions, components)
        report["routing"] = dict(route=name, reason=reason, cutoff=float(cutoff),
                                 signature=signature(events).tolist(),
                                 bounds=np.asarray(router["specialist"]["bounds"]).tolist())
    if method != "fixed" and snapshot is None:
        snapshot = {}
    if snapshot is not None:
        from detection.population import profile
        snapshot.update(policy=bundle.get("policy"), profile=profile(events, base, flow, p),
                        scores=pd.Series(p, index=x.index), original=float(cutoff))
    if method != "fixed":
        from detection.thresholds import choose
        details = {}
        cutoff, fallback = choose(snapshot, method, details)
        report["threshold_policy"] = dict(method=method, original=snapshot["original"],
                                          raw_cutoff=cutoff, fallback=fallback, **details)
    if retune:
        cutoff, tune, report[choice] = tune_target(labels, pd.Series(p, index=x.index), cutoff)
        bundle = {**bundle, "models": {**bundle["models"], choice: (model, cutoff, calibration)}}
    score = probability(p, calibration)
    threshold = probability([cutoff], calibration)[0]
    baseline, t, _ = bundle["models"]["behaviour"]
    markov = base.copy()
    if custom:
        markov = x.copy()
        markov["raw_probability"] = raw
        markov["mule_probability"] = p
        t = cutoff
    else:
        markov["mule_probability"] = baseline.predict_proba(base)[:, 1]
    markov["predicted_mule"] = markov.mule_probability >= t
    markov["markov_f2_threshold"] = t
    verdict = pd.DataFrame(dict(markov_pred=markov.predicted_mule, bglr_pred=p >= cutoff,
                                risk_score=score, threshold=threshold, model=expert or choice), index=x.index)
    verdict["review_rank"] = verdict.risk_score.rank(method="min", ascending=False).astype(int)
    verdict["split"] = np.where(x.index.isin(test), "test", "train") if training else "predict"
    if retune:
        verdict["split"] = np.where(x.index.isin(tune), "tune", "test")
    if expert:
        for column, values in components.items():
            verdict[column] = values
        # Legacy contributions do not explain a routed verdict.
        verdict["routing_reason"] = report["routing"]["reason"]
    elif ":" in choice:
        # Tree importance is global, never present it as a local explanation.
        top = np.argsort(-np.asarray(model.feature_importances_))[:3]
        for i, column in enumerate(top, 1):
            verdict[f"global_feature_{i}"] = x.columns[column]
    else:
        contributions = model[:-1].transform(x) * model[-1].coef_[0]
        ranking = np.argsort(-contributions, axis=1)
        for i in range(3):
            order = ranking[:, i]
            verdict[f"feature_{i+1}"] = x.columns[order]
            verdict[f"contribution_{i+1}"] = contributions[np.arange(len(x)), order]
    return bundle, report, markov, verdict, graph, z
