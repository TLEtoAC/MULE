"""Account-level evaluation. Keep labels separate until fitting or evaluation."""
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import pandas as pd
from sklearn.metrics import (average_precision_score, confusion_matrix,
                             fbeta_score, precision_score, recall_score)


def transactions(path):
    df = pd.read_csv(path, dtype=str).rename(columns={
        "sender": "account_id", "receiver": "counterparty",
        "counterparty_id": "counterparty",
    })
    fields = ["account_id", "counterparty", "direction", "timestamp", "amount"]
    if df.columns.duplicated().any() or not set(fields).issubset(df):
        raise ValueError("Expected one unambiguous account and counterparty column")
    events = df[fields].copy()
    events["timestamp"] = pd.to_datetime(events.timestamp, format="mixed")
    events["amount"] = pd.to_numeric(events.amount)
    if (events.isna().any().any() or not events.direction.isin(["in", "out"]).all()
            or not events.amount.between(0, float("inf"), inclusive="left").all()):
        raise ValueError("Invalid transaction values")
    labels = None
    if "label" in df:
        values = df.label.str.lower().map({"1": 1, "0": 0, "mule": 1, "normal": 0})
        grouped = values.groupby(df.account_id)
        if values.isna().any() or grouped.nunique().max() != 1:
            raise ValueError("Expected one consistent binary label per account")
        labels = grouped.first()
    return events.sort_values("timestamp", kind="stable").reset_index(drop=True), labels


def metrics(y, score, predicted):
    tn, fp, fn, tp = confusion_matrix(y, predicted, labels=[0, 1]).ravel()
    return dict(accounts=len(y), accuracy=float((tp + tn) / len(y)), tp=int(tp), fp=int(fp), fn=int(fn), tn=int(tn),
                precision=precision_score(y, predicted, zero_division=0),
                recall=recall_score(y, predicted, zero_division=0),
                f2=fbeta_score(y, predicted, beta=2, zero_division=0),
                average_precision=average_precision_score(y, score))


def baseline(path):
    script = Path(__file__).resolve().parents[1] / "MARKOV/markov_2nd.py"
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([sys.executable, str(script), "--input", str(Path(path).resolve())],
                       cwd=tmp, check=True, stdout=sys.stderr)
        result = pd.read_csv(Path(tmp) / "markov_steady_states.csv")
    test = result[result.split == "test"]
    return metrics(test.label, test.mule_probability, test.predicted_mule)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("csv")
    print(json.dumps(baseline(parser.parse_args().csv), indent=2))
