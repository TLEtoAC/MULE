"""Out-of-time replay, review diagnostics and family-level sensitivity tests."""
import pandas as pd
from scipy.stats import ks_2samp

from .evaluation import evaluate
from .fusion import combine, decide
from .pipeline import run


def drift(previous, current):
    """Descriptive KS distances. Repeated owners invalidate independent-sample p values."""
    result = {}
    for field in previous.evidence:
        a, b = previous.evidence[field], current.evidence[field]
        result[field] = float(ks_2samp(a,b,method="asymp").statistic) if min(len(a),len(b))>1 else float(abs(a.mean()-b.mean()))
    return result


def ablate(result, outcomes):
    """Drop one vote at a time with operating cutoff held fixed. No model refit."""
    if result.report["mode"] != "adaptive evidence ranking":
        raise ValueError("Ablations require the unsupervised ranking")
    tests = {"full": evaluate(result.verdicts, outcomes)}
    for key in result.evidence:
        evidence = result.evidence.copy()
        evidence[key] = 0.
        combined = combine(result.features, evidence)
        verdicts = decide(result.features, evidence, combined,
                          result.verdicts.network_lead.reindex(evidence.index),
                          threshold=result.report["threshold"], budget=result.report["budget"])
        tests[key] = evaluate(verdicts, outcomes)
    return tests


def replay(frame, checkpoints, **options):
    """Each checkpoint maps a UTC cutoff to independently adjudicated owner outcomes.

    Only pass previously frozen models. Missing outcomes are excluded from evaluation.
    An owner may be observed repeatedly. Never pool checkpoints as independent trials.
    """
    if {"as_of","label","outcomes"} & options.keys():
        raise ValueError("Supply outcomes and observation times via checkpoints")
    previous = None
    seen = set()
    discovered = set()
    rows = []
    for stamp, y in sorted(checkpoints.items(),key=lambda item:pd.to_datetime(item[0],utc=True)):
        current = run(frame, as_of=stamp, **options)
        v = current.verdicts
        positives = set(y.index[y==1])
        hits = positives.intersection(v.index[v.bglr_pred])
        rows.append({"as_of": str(stamp), "evaluated": evaluate(v,y),
                     "new_owners": evaluate(v.loc[~v.index.isin(seen)],y),
                     "newly_found": sorted(hits-discovered),
                     "outside_visibility": len(positives.difference(v.index)),
                     "score_drift": {} if previous is None else drift(previous,current)})
        discovered.update(hits)
        seen.update(v.index)
        previous = current
    return rows
