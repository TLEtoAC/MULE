"""Compare experiments with equal weight for each evaluation population."""

import pandas as pd


def summarize(rows: pd.DataFrame) -> pd.DataFrame:
    """Return macro means and pooled error counts in first-seen experiment order."""
    return rows.groupby("experiment", sort=False, observed=True).agg(
        accuracy=("accuracy", "mean"),
        recall=("recall", "mean"),
        balanced_accuracy=("balanced_accuracy", "mean"),
        ap=("ap", "mean"),
        fp=("fp", "sum"),
        fn=("fn", "sum"),
    )


def select(rows: pd.DataFrame) -> str:
    """Maximize accuracy at >=50% mean recall, breaking ties by input order.

    If every candidate misses the recall floor, maximize balanced accuracy.
    """
    scores = summarize(rows)
    if scores.empty:
        raise ValueError("No experiments to compare")
    eligible = scores.loc[scores.recall >= 0.5]
    if eligible.empty:
        return scores.balanced_accuracy.idxmax()
    return eligible.accuracy.idxmax()
