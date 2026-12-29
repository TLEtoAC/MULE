"""Account-level evaluation. Keep labels separate until fitting or evaluation."""
import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import pandas as pd
from sklearn.metrics import (average_precision_score, confusion_matrix,
                             fbeta_score, precision_score, recall_score)


ALIASES = {"sender": "account_id", "receiver": "counterparty", "receiever": "counterparty",
           "counterparty_id": "counterparty"}
FIELDS = ["account_id", "counterparty", "direction", "timestamp", "amount"]
DIRECTIONS = {"in": "in", "credit": "in", "out": "out", "debit": "out"}


def canonical_column(name):
    key = re.sub(r"[\s-]+", "_", name.strip().lower())
    return ALIASES.get(key, key)


def normalize_events(events):
    events["direction"] = events.direction.str.strip().str.lower().map(DIRECTIONS)
    if events.direction.isna().any():
        raise ValueError("Direction must be in, out, credit or debit")
    events["timestamp"] = pd.to_datetime(events.timestamp, format="mixed")
    events["amount"] = pd.to_numeric(events.amount)
    if events.isna().any().any() or not events.amount.between(0, float("inf"), inclusive="left").all():
        raise ValueError("Invalid transaction values")
    return events.sort_values("timestamp", kind="stable", ignore_index=True)


def account_transactions(path, account):
    """Read only matching rows from a previously validated upload for the ledger."""
    parts = []
    with pd.read_csv(path, dtype=str, chunksize=50000,
                     usecols=lambda name: canonical_column(name) in FIELDS) as chunks:
        for chunk in chunks:
            chunk.rename(columns=canonical_column, inplace=True)
            rows = chunk[chunk.account_id.eq(account) | chunk.counterparty.eq(account)]
            if not rows.empty:
                parts.append(rows.copy())
    if not parts:
        return pd.DataFrame(columns=FIELDS)
    return normalize_events(pd.concat(parts, ignore_index=True))


def transactions(path):
    columns = set(FIELDS) | {"label"}
    df = pd.read_csv(path, dtype=str, usecols=lambda name: canonical_column(name) in columns)
    df.rename(columns=canonical_column, inplace=True)
    if df.columns.duplicated().any():
        raise ValueError("Multiple CSV columns match the same transaction field")
    missing = [name for name in FIELDS if name not in df]
    if missing:
        raise ValueError("Missing CSV columns: " + ", ".join(missing))
    events = normalize_events(df[FIELDS].copy())
    labels = None
    if "label" in df:
        values = df.label.str.lower().map({"1": 1, "0": 0, "mule": 1, "normal": 0})
        grouped = values.groupby(df.account_id)
        if values.isna().any() or grouped.nunique().max() != 1:
            raise ValueError("Expected one consistent binary label per account")
        labels = grouped.first()
    return events, labels


def metrics(y, score, predicted):
    tn, fp, fn, tp = confusion_matrix(y, predicted, labels=[0, 1]).ravel()
    return dict(accounts=len(y), accuracy=float((tp + tn) / len(y)), tp=int(tp), fp=int(fp), fn=int(fn), tn=int(tn),
                precision=precision_score(y, predicted, zero_division=0),
                recall=recall_score(y, predicted, zero_division=0),
                f2=fbeta_score(y, predicted, beta=2, zero_division=0),
                average_precision=average_precision_score(y, score))


def upload_metrics(y, score, predicted):
    """Evaluate final owner decisions. Only aggregate diagnostics leave this function."""
    import numpy as np
    from sklearn.metrics import precision_recall_curve, roc_auc_score, roc_curve

    result = metrics(y, score, predicted)
    tp, tn, fp, fn = (result[k] for k in ("tp", "tn", "fp", "fn"))

    def ratio(a, b):
        return a / b if b else None

    result.update(precision=ratio(tp, tp + fp), recall=ratio(tp, tp + fn),
                  specificity=ratio(tn, tn + fp), npv=ratio(tn, tn + fn),
                  f1=ratio(2 * tp, 2 * tp + fp + fn), f2=ratio(5 * tp, 5 * tp + fp + 4 * fn),
                  fpr=ratio(fp, fp + tn), fnr=ratio(fn, tp + fn),
                  prevalence=(tp + fn) / len(y), alert_rate=(tp + fp) / len(y),
                  brier=float(np.mean((score - y) ** 2)), roc_auc=None, balanced_accuracy=None)
    if not tp + fn:
        result["average_precision"] = None
    if y.nunique() == 2:
        result["balanced_accuracy"] = (result["recall"] + result["specificity"]) / 2
        result["roc_auc"] = float(roc_auc_score(y, score))
        # Thin display points only. Summary metrics use every account.
        def points(x, y):
            indices = np.linspace(0, len(x) - 1, min(300, len(x)), dtype=int)
            return np.column_stack([x[indices], y[indices]]).tolist()

        fpr, tpr, _ = roc_curve(y, score)
        precision, recall, _ = precision_recall_curve(y, score)
        result["roc"] = points(fpr, tpr)
        result["pr"] = points(recall, precision)
    frame = pd.DataFrame(dict(score=score, label=y))
    result["calibration"] = [[float(g.score.mean()), float(g.label.mean()), len(g)]
                             for _, g in frame.groupby((frame.score * 10).astype(int).clip(0, 9))]
    return result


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
