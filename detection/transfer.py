"""Evaluate a frozen model on a separate labelled statement snapshot."""
import argparse
import json

import joblib
import torch

from detection.evaluation import metrics, transactions
from detection.fusion import detect


def evaluate_transfer(path, model):
    events, labels = transactions(path)
    if labels is None:
        raise ValueError("Evaluation requires labels")
    _, _, _, verdict, _, _ = detect(events, bundle=joblib.load(model))
    return metrics(labels.loc[verdict.index], verdict.risk_score, verdict.bglr_pred)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv")
    parser.add_argument("model", help="Trusted local detector.joblib")
    args = parser.parse_args()
    torch.set_num_threads(1)
    print(json.dumps(evaluate_transfer(args.csv, args.model)))
