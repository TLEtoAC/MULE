"""
markov_checker.py — Markov-based Mule Checker
==============================================
Loads the pre-computed Markov steady-state results and exposes:
    is_mule(account_id)  → True / False
    get_seed_mules()     → set of account_ids flagged as mule

Uses the anomaly_score from markov_steady_states.csv with
a configurable percentile threshold (default: 80th → top 20% flagged).

This module is imported by the spiral tracker — it does NOT
re-run the Markov chain, only reads the saved results.
"""

import os
import pandas as pd

# -------------------------------------------------------
# CONFIGURATION
# -------------------------------------------------------
# Path to the Markov output file (relative to project root)
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MARKOV_CSV = os.path.join(_PROJECT_ROOT, "markov_steady_states.csv")

# Threshold percentile — accounts with anomaly_score >= this percentile
# are classified as mules.  Must match the value used in markov_2nd.py
MULE_PERCENTILE = 0.80


# -------------------------------------------------------
# MODULE-LEVEL STATE (loaded once on first call)
# -------------------------------------------------------
_markov_df = None
_mule_set = None
_threshold = None
_dynamic_mules = set()
_dynamic_scores = {}


def _load():
    """Load Markov results and compute threshold (once)."""
    global _markov_df, _mule_set, _threshold

    if _markov_df is not None:
        return

    if not os.path.exists(MARKOV_CSV):
        print(f"  [MarkovChecker] [WARN] Markov output not found at '{MARKOV_CSV}'. Using empty fallback.")
        _markov_df = pd.DataFrame(columns=["account_id", "anomaly_score"])
        _mule_set = set()
        _threshold = 0.80
        return

    try:
        _markov_df = pd.read_csv(MARKOV_CSV)

        # Ensure anomaly_score column exists
        if "anomaly_score" not in _markov_df.columns:
            if "pi_S1" in _markov_df.columns:
                _markov_df["anomaly_score"] = 1 - _markov_df["pi_S1"]
            else:
                raise ValueError(
                    "markov_steady_states.csv must have 'anomaly_score' or 'pi_S1'."
                )

        _threshold = _markov_df["anomaly_score"].quantile(MULE_PERCENTILE)
        _mule_set = set(
            _markov_df[_markov_df["anomaly_score"] >= _threshold]["account_id"]
        )

        print(f"  [MarkovChecker] Loaded {len(_markov_df)} accounts from '{MARKOV_CSV}'")
        print(f"  [MarkovChecker] Threshold ({MULE_PERCENTILE*100:.0f}th pct): {_threshold:.6f}")
        print(f"  [MarkovChecker] Mule seeds: {len(_mule_set)}")
    except Exception as e:
        print(f"  [MarkovChecker] [ERROR] Failed to load Markov CSV: {e}. Using empty fallback.")
        _markov_df = pd.DataFrame(columns=["account_id", "anomaly_score"])
        _mule_set = set()
        _threshold = 0.80


# -------------------------------------------------------
# PUBLIC API
# -------------------------------------------------------
def register_dynamic_mules(account_ids):
    """Register dynamically detected mule accounts."""
    global _dynamic_mules
    _dynamic_mules = set(account_ids)
    print(f"  [MarkovChecker] Registered {len(_dynamic_mules)} dynamic mules from transaction dataset")


def register_dynamic_scores(scores_dict):
    """Register dynamically detected aml/anomaly scores."""
    global _dynamic_scores
    _dynamic_scores = scores_dict


def is_mule(account_id: str) -> bool:
    """
    Check whether a given account_id is classified as a mule
    by the Markov anomaly score threshold.

    Parameters
    ----------
    account_id : str
        The account identifier to check.

    Returns
    -------
    bool
        True if the account is flagged as mule, False otherwise.
        Returns False for unknown accounts (not in Markov output).
    """
    _load()
    if account_id in _mule_set:
        return True
    return account_id in _dynamic_mules


def get_seed_mules() -> set:
    """
    Return the set of all account_ids flagged as mule by Markov.

    Returns
    -------
    set
        Set of account_id strings.
    """
    _load()
    return _mule_set.union(_dynamic_mules)


def get_threshold() -> float:
    """Return the anomaly score threshold used for mule classification."""
    _load()
    return _threshold


def get_anomaly_score(account_id: str) -> float:
    """
    Return the anomaly score for a given account.
    Returns 0.0 for unknown accounts.
    """
    _load()
    if account_id in _dynamic_scores:
        return _dynamic_scores[account_id]
    row = _markov_df[_markov_df["account_id"] == account_id]
    if row.empty:
        return 0.0
    return float(row.iloc[0]["anomaly_score"])
