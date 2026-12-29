"""Fit Experiment 32 once, then score complete, unlabeled statement batches."""

from tempfile import TemporaryDirectory
from pathlib import Path

import numpy as np
import pandas as pd
import torch

from detection import deep_sequence, deep_graph, deep_burst, deep_robust
from detection.deep_data import SPLITS, prepare, financial
from detection.deep_study import financial as financial_models, stack_scores
from detection.generalist_features import features
from detection.generalist_models import _episodes

CUTOFF = 0.23345296006138277


def train_specialist():
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        prepare(root, {k: SPLITS[k] for k in ("train", "meta", "aux")})
        return fit_specialist(root)


def fit_specialist(root):
    train, meta, aux = [pd.read_pickle(root / f"{k}.pkl") for k in ("train", "meta", "aux")]
    data = pd.concat([train, meta])
    events = pd.concat(
        [pd.read_pickle(root / f"{k}_events.pkl") for k in ("train", "meta")], ignore_index=True
    )
    x = data.drop(columns=["population", "label"])
    from detection.routing import signature, envelope

    profiles = [signature(frame) for _, frame in events.groupby(events.account_id.map(train.population))]
    state = dict(columns=list(x), bounds=envelope(profiles))
    args = events, train.index, train.label
    scores = {}
    for iterator in (
        deep_sequence.build(*args, state),
        financial_models(x, train.index, train.label, state),
        deep_graph.build(*args, state),
        deep_robust.build(x, train.index, train.label, train.population, (aux[x.columns], aux.label), state),
        deep_burst.build(*args, state),
    ):
        scores.update(iterator)
    stack_scores(
        pd.DataFrame(scores, index=x.index), x, data.label, data.population, {"meta": meta.index}, state
    )
    return state


@torch.no_grad()
def predict(state, events, components=None):
    x = features(events).join(
        pd.DataFrame.from_dict(
            {owner: financial(frame) for owner, frame in events.groupby("account_id")}, orient="index"
        )
    )
    x = x[state["columns"]]
    p = pd.DataFrame(index=x.index)

    ids, sequence, hours, values = deep_sequence._sequences(events)
    ll = [deep_sequence._hmm(sequence, None, params) for params in state["01_hmm"]]
    p["01_hmm"] = pd.Series(1 / (1 + np.exp(np.clip(ll[0] - ll[1], -50, 50))), index=ids)
    for name, block in deep_sequence._statistics(sequence, hours, values):
        p[name] = pd.Series(state[name].predict_proba(block)[:, 1], index=ids)
    for name in ["05_tcn", "06_transformer"]:
        scores = torch.cat([state[name](b).sigmoid() for b in torch.from_numpy(values).split(256)])
        p[name] = pd.Series(scores.numpy(), index=ids)

    for name in ["07_matching", "08_transport", "10_survival", "11_relative", "all_finance"]:
        model = state[name]
        p[name] = model.predict_proba(x[model.feature_names_in_])[:, 1]
    episodes, observed = _episodes(x)
    scores = np.zeros(observed.shape)
    if observed.any():
        scores[observed] = state["09_episode_mil"].predict_proba(episodes[observed])[:, 1]
    p["09_episode_mil"] = np.where(
        observed.any(axis=1), 0.75 * p["08_transport"] + 0.25 * scores.max(1), p["08_transport"]
    )

    graph = deep_graph._prepare(events)
    tensors = deep_graph.tensors(graph, *state["graph_scalers"])
    for name in ["12_sage", "13_gat", "14_temporal", "15_heterogeneous"]:
        p[name] = pd.Series(state[name](*tensors).sigmoid().numpy(), index=graph[0])
    p["16_temporal_motifs"] = pd.Series(
        state["16_temporal_motifs"].predict_proba(graph[1])[:, 1], index=graph[0]
    )
    raw = x.to_numpy(dtype=np.float32)
    scaled = torch.from_numpy(np.clip(state["robust_scale"].transform(raw), -5, 5))
    for name in ["17_group_dro", "18_domain_adversarial", "19_contrastive"]:
        p[name] = state[name](scaled).flatten().sigmoid().numpy()
    for name in ["20_curriculum", "21_iterative_hard", "22_multi_generator"]:
        p[name] = state[name].predict_proba(raw)[:, 1]
    ids, block = deep_burst.transform(events)
    p["28_burst"] = pd.Series(state["28_burst"].predict_proba(block)[:, 1], index=ids)
    for name, model in zip(["23_stack", "29_burst_stack", "31_compact"], state["stacks"], strict=True):
        p[name] = model.predict_proba(p[model.feature_names_in_])[:, 1]
    if components is not None:
        components.update(compact_score=p["31_compact"], burst_score=p["29_burst_stack"])
    return 0.75 * p["31_compact"] + 0.25 * p["29_burst_stack"]
