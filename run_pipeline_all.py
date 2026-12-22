"""Train and evaluate on labelled statements, or score with a trusted local bundle."""
import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import torch

from detection.evaluation import transactions
from detection.fusion import detect
from detection.output import review_tables
from detection.thresholds import METHODS


def run(path, output, model=None, epochs=30, adaptive=False, retune=False, profile=False, method="fixed"):
    if retune and model and Path(model).resolve() == (output / "results/adapted.joblib").resolve():
        raise ValueError("Use a separate output directory to preserve the source model")
    events, labels = transactions(path)
    bundle = joblib.load(model) if model else None
    snapshot = {} if profile else None
    fitted, report, markov, verdict, graph, z = detect(events, labels, bundle, epochs, adaptive=adaptive, retune=retune, snapshot=snapshot, method=method)
    paths, summary, clusters, confirmed = review_tables(graph, z, verdict)
    markov["label"] = np.where(verdict.bglr_pred, "mule", "normal")
    markov["risk_score"] = verdict.risk_score
    markov["split"] = verdict.split
    results = output / "results"
    results.mkdir(exist_ok=True, parents=True)
    markov.to_csv(output / "markov_steady_states.csv")
    paths.to_csv(output / "bfs_transaction_paths.csv", index=False)
    summary.to_csv(output / "bfs_chain_summary.csv", index=False)
    clusters.to_csv(results / "chain_clusters.csv", index=False)
    confirmed.to_csv(results / "confirmed_mule_chains.csv", index=False)
    verdict.to_csv(results / "account_verdicts.csv")
    if profile:
        (results / "population.json").write_text(json.dumps(snapshot["profile"], indent=2, allow_nan=False))
    if retune:
        joblib.dump(fitted, results / "adapted.joblib")
    elif not model:
        joblib.dump(fitted, results / "detector.joblib")
    metadata = dict(selected=fitted["choice"], evaluation=report,
                    mode="retune" if retune else "predict" if model else "train")
    (results / "metrics.json").write_text(json.dumps(metadata, indent=2))
    print(json.dumps(metadata))
    print("PIPELINE COMPLETED SUCCESSFULLY")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--model", type=Path, help="Trusted bundle for prediction or explicit cutoff adjustment")
    parser.add_argument("--adaptive", action="store_true", help="Use peer and rolling baselines during training")
    parser.add_argument("--retune", action="store_true", help="Tune frozen cutoff on labelled target accounts")
    parser.add_argument("--profile", action="store_true", help="Write label-free population summaries")
    parser.add_argument("--threshold", choices=METHODS, default="fixed")
    args = parser.parse_args()
    if args.threshold != "fixed" and (not args.model or args.retune):
        parser.error("Dynamic cutoffs require --model without --retune")
    if args.retune and not args.model:
        parser.error("--retune requires --model")
    if args.model and args.adaptive:
        parser.error("A saved model already defines its thresholds")
    torch.set_num_threads(1)
    run(args.input, args.output, args.model, adaptive=args.adaptive, retune=args.retune, profile=args.profile, method=args.threshold)
