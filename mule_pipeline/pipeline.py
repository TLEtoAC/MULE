"""Compose replaceable engines and export the workspace contract."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import behavior, flow, network, paths
from .evaluation import evaluate, labels_for, review_queue
from .fusion import combine, decide
from .learning import learn
from .schema import normalize


@dataclass
class Result:
    verdicts: pd.DataFrame
    features: pd.DataFrame
    evidence: pd.DataFrame
    fusion: pd.DataFrame
    paths: pd.DataFrame
    audit_queue: pd.DataFrame
    report: dict
    payments: pd.DataFrame | None = None

    def save(self, directory):
        root = Path(directory)
        results = root / "results"
        results.mkdir(parents=True, exist_ok=True)
        for name, frame in (("account_verdicts", self.verdicts), ("features", self.features),
                            ("evidence", self.evidence), ("fusion", self.fusion),
                            ("audit_queue", self.audit_queue)):
            frame.to_csv(results / (name + ".csv"), index_label="account_id")
        self.paths.to_csv(root / "bfs_transaction_paths.csv", index=False)
        (results / "metrics.json").write_text(
            json.dumps(self.report, allow_nan=False, indent=2), encoding="utf-8")


def run(frame, *, mapping=None, owners=None, as_of=None, mirrored=False,
        threshold=None, budget=None, model=None, audit_size=0, seed=17, gnn=False,
        label=None, label_owner=None, outcomes=None, workers=3, progress=None, workspace=False):
    """Score a single observation horizon. All outcome access is after decisions."""
    stage = progress or (lambda n: None)
    stage(1)
    stream = normalize(frame, mapping, as_of=as_of, owners=owners, mirrored=mirrored)
    e, ids = stream.events, stream.accounts
    if model is not None:
        if e.time.isna().any() or e.time.max() <= pd.Timestamp(model["through"]).timestamp():
            raise ValueError("Review model requires dated observations extending beyond validation")
    stage(2)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        jobs = [pool.submit(m.analyze, e, ids) for m in (behavior, flow, network)]
        features = pd.concat([j.result() for j in jobs], axis=1, verify_integrity=True)
    if not features.index.equals(ids) or not np.isfinite(features.select_dtypes("number")).all().all():
        raise ValueError("Engine returned misaligned or nonfinite evidence")
    stage(3)
    evidence = learn(e, features, seed)
    if gnn:
        from .gnn import analyze
        links = analyze(e, ids, seed=seed)
        features = features.join(links)
        unexpected = (2*links.link_surprise-1).clip(lower=0) * links.link_quality
        evidence["masked"] = np.maximum(evidence.masked, unexpected)
    fusion = combine(features, evidence)
    leads = network.propagate(e, fusion.base_score)
    verdicts = decide(features, evidence, fusion, leads, threshold, model, budget)
    stage(4)
    selected = verdicts.bglr_pred | verdicts.decision.isin(["emerging risk","network lead"])
    traces = paths.trace(e, ids[selected], event_ids=workspace)
    verdicts["in_bfs_chain"] = ids.isin(pd.concat([traces.src,traces.dst]))
    verdicts = verdicts.sort_values("review_rank")
    queue = review_queue(verdicts, audit_size, seed)
    if label is not None:
        if outcomes is not None:
            raise ValueError("Choose either inline or external outcomes")
        owner = label_owner or stream.audit["columns"].get("account")
        if not owner:
            raise ValueError("Specify label_owner for directed payments")
        if label in stream.audit["columns"].values():
            raise ValueError("Outcome must be separate from all financial fields")
        outcomes = labels_for(frame, owner, label)
    metrics = evaluate(verdicts, outcomes) if outcomes is not None else None
    method = model["mode"] if model else "adaptive evidence ranking"
    report = dict(selected="MANTA", mode=method, evaluation={
        "routing":dict(route="MANTA", reason=method + " / review scores are not guilt probabilities"),
        "MANTA":dict(uploaded=metrics)}, observability=stream.audit, seed=seed,
        decision_counts={k:int(v) for k,v in verdicts.decision.value_counts().items()},
        flagged=int(verdicts.bglr_pred.sum()), threshold=float(verdicts.threshold.iloc[0]),
        budget=budget, as_of=str(as_of) if as_of is not None else None, gnn=gnn,
        audit_size=len(queue))
    return Result(verdicts, features, evidence, fusion, traces, queue, report,
                  e if workspace else None)
