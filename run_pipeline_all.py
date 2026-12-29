"""Score statements with a frozen bundle and evaluate any supplied labels after prediction."""
import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import torch

from detection.evaluation import upload_metrics, transactions
from detection.fusion import detect
from detection.output import review_tables
from detection.thresholds import METHODS
from detection.semimarkov import EXPERIMENTS
from detection.cluster_calibration import METHODS as CALIBRATIONS


DEFAULT_MODEL = Path(__file__).resolve().parent / "results" / "routed.joblib"


def run(path, output, model=None, epochs=30, adaptive=False, retune=False, profile=False, method="fixed",
        stage1_phase=None, cluster_method="blend", feature_phase=4,
        duration_variant=None, observation_end=None, entropy_variant=None, routing="auto", train=False):
    if retune and model and Path(model).resolve() == (output / "results/adapted.joblib").resolve():
        raise ValueError("Use a separate output directory to preserve the source model")
    events, labels = transactions(path)
    training = train or adaptive or stage1_phase is not None
    if training and (model or retune):
        raise ValueError("Training cannot be combined with a saved model or retuning")
    if not training and not model:
        # Never discover a pickle relative to an upload or user-selected output.
        if not DEFAULT_MODEL.is_file():
            raise FileNotFoundError("Install results/routed.joblib or supply a trusted model with --model")
        model = DEFAULT_MODEL
    predicting = not training and not retune
    bundle = joblib.load(model) if model else None
    snapshot = {} if profile else None
    matrices = {}
    fitted, report, markov, verdict, graph, z = detect(
        events, None if predicting else labels, bundle, epochs, adaptive=adaptive, retune=retune,
        snapshot=snapshot, method=method, stage1_phase=stage1_phase,
        cluster_method=cluster_method, feature_phase=feature_phase,
        duration_variant=duration_variant, observation_end=observation_end, matrix_output=matrices,
        entropy_variant=entropy_variant, routing=routing)
    print("STAGE 4: Review and evaluation", flush=True)
    if predicting and labels is not None:
        # Match the final decisions to owners, independent of statement row order.
        truth = labels.loc[verdict.index]
        report.setdefault(verdict.model.iloc[0], {})["uploaded"] = upload_metrics(
            truth, verdict.risk_score, verdict.bglr_pred)
    paths, summary, clusters, confirmed = review_tables(graph, z, verdict)
    markov["label"] = np.where(verdict.bglr_pred, "mule", "normal")
    markov["risk_score"] = verdict.risk_score
    markov["split"] = verdict.split
    results = output / "results"
    results.mkdir(exist_ok=True, parents=True)
    duration = markov.filter(regex=r"^(daily|weekly)_duration_")
    if matrices:
        for key, table in matrices.items():
            filename = "duration_features.csv" if key == "features" else f"{key}_matrices.csv"
            table.to_csv(results / filename, index_label="account_id")
        markov = markov.drop(columns=matrices["features"].columns)
    elif len(duration.columns):
        duration.to_csv(results / "duration_matrices.csv")
        markov = markov.drop(columns=duration.columns)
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
    metadata = dict(selected=verdict.model.iloc[0], evaluation=report,
                    mode="retune" if retune else "predict" if model else "train")
    if fitted.get("settings", {}).get("entropy_variant"):
        metadata["entropy_variant"] = fitted["settings"]["entropy_variant"]
    if fitted.get("core"):
        metadata["entropy_variant"] = fitted["core"]["entropy"]
        metadata["duration_variant"] = fitted["core"]["duration"]
    elif matrices:
        metadata["duration_variant"] = fitted["settings"]["duration_variant"]
        if metadata["duration_variant"] == "censored":
            metadata["observation_end"] = str(observation_end or events.timestamp.max())
    (results / "metrics.json").write_text(json.dumps(metadata, indent=2))
    print(json.dumps(metadata))
    print("PIPELINE COMPLETED SUCCESSFULLY")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--train", action="store_true", help="Train a new source classifier on labelled accounts")
    parser.add_argument("--model", type=Path, help="Trusted bundle for prediction or explicit cutoff adjustment")
    parser.add_argument("--routing", choices=("auto","legacy"), default="auto",
                        help="Select frozen experts automatically or keep the source classifier")
    parser.add_argument("--adaptive", action="store_true", help="Use peer and rolling baselines during training")
    parser.add_argument("--retune", action="store_true", help="Tune frozen cutoff on labelled target accounts")
    parser.add_argument("--profile", action="store_true", help="Write label-free population summaries")
    parser.add_argument("--threshold", choices=METHODS, default="fixed")
    parser.add_argument("--stage1-phase", type=int, choices=range(6),
                        help="Train the standalone behavioural classifier through this phase")
    parser.add_argument("--cluster-method", choices=CALIBRATIONS)
    parser.add_argument("--feature-phase", type=int, choices=range(5),
                        help="Feature blocks to use for Phase 5 calibration (default 4)")
    from detection.entropy import VARIANTS
    experiment = parser.add_mutually_exclusive_group()
    experiment.add_argument("--entropy-variant", choices=VARIANTS, help="Add state-wise Phase 2 entropy features")
    experiment.add_argument("--duration-variant", choices=EXPERIMENTS, help="Add one Phase 2 duration experiment")
    parser.add_argument("--observation-end", help="Common snapshot endpoint for censored durations")
    args = parser.parse_args()
    if args.duration_variant or args.entropy_variant:
        if args.model:
            parser.error("The saved model determines the feature variant")
        if args.stage1_phase is None:
            args.stage1_phase = 2
        if args.stage1_phase == 5 and args.feature_phase is None:
            args.feature_phase = 2
        if args.stage1_phase not in (2, 5) or args.feature_phase not in (None, 2):
            parser.error("Feature experiments require Phase 2 features")
    if args.feature_phase is not None and args.stage1_phase != 5:
        parser.error("--feature-phase requires --stage1-phase 5")
    if args.cluster_method and args.stage1_phase != 5:
        parser.error("--cluster-method requires --stage1-phase 5")
    if args.stage1_phase is not None and (args.model or args.adaptive):
        parser.error("--stage1-phase trains a new bundle with population limits")
    if args.threshold != "fixed" and (not args.model or args.retune):
        parser.error("Dynamic cutoffs require --model without --retune")
    if args.retune and not args.model:
        parser.error("--retune requires --model")
    if args.model and args.train:
        parser.error("--train cannot be combined with --model")
    if args.model and args.adaptive:
        parser.error("A saved model already defines its thresholds")
    torch.set_num_threads(1)
    run(args.input, args.output, args.model, adaptive=args.adaptive, retune=args.retune, profile=args.profile, method=args.threshold,
        stage1_phase=args.stage1_phase, cluster_method=args.cluster_method or "blend",
        feature_phase=4 if args.feature_phase is None else args.feature_phase,
        duration_variant=args.duration_variant, observation_end=args.observation_end,
        entropy_variant=args.entropy_variant, routing=args.routing, train=args.train)
