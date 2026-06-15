"""
Version 2 log regression + 5 params
markov_mule_v3.py — Markov Mule Detection with Behavioural Features

CHANGES FROM v2:
    Added 6 behavioural features that modify components A and C
    before final scoring — catching edge cases v2 missed.

    DAMPENERS (reduce suspicion — protect innocent accounts):
        1. is_equal_split + pct_known  — equal split to KNOWN people = innocent
                                         equal split to STRANGERS = still suspicious
        2. pct_known                   — high % known counterparties = innocent

    BOOSTERS (increase suspicion — catch missed mules):
        3. pattern_repeats             — recurring dormancy→burst cycles
        4. is_rapid_fanout             — inflow and outflow on same day
        5. forwarding_delay            — short delay between receiving and sending
        6. account_age_weeks           — new accounts discounted (no history yet)

    EDGE CASES COVERED:
        Hackathon leader    → equal split + known contacts → correctly cleared
        Payroll account     → known contacts saves them
        Sophisticated mule  → forwarding_delay catches slow forwarders
        Smart equal-split   → equal split to strangers still flagged
        New account         → age discount prevents premature flagging

CHANGES FROM v3 (10-STATE UPDATE):
    Expanded from 5 to 10 Markov states for finer behavioural granularity.

    NEW STATES (S6–S10):
        S6  — High-velocity micro-transactions  (many small txs, low total amt)
        S7  — Mixed inflow+outflow burst        (simultaneous large in AND out)
        S8  — Counterparty explosion            (unusually many unique counterparties)
        S9  — Structuring / just-below-threshold (amounts cluster just below limits)
        S10 — Irregular burst after long dormancy (long gap then sudden activity)

    COMPONENT UPDATES:
        A now incorporates S6, S7, S8, S9, S10 with calibrated weights.
        C now uses all dormancy states (S5 + S10) × all burst states.
        B unchanged — still penalises low time-in-normal-state.

    STATE ASSIGNMENT:
        Priority order (highest to lowest specificity):
            S10 → S9 → S8 → S7 → S6 → S5 → S3 → S2 → S4 → S1
        Each new state has its own threshold computed from training data.

USAGE:
    python markov_mule_v3.py --mode train   --input your_data.csv
    python markov_mule_v3.py --mode predict --input new_data.csv --model saved_model.pkl
"""

import numpy as np
import pandas as pd
import warnings
import argparse
import pickle
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedShuffleSplit
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score,
    f1_score, confusion_matrix
)

warnings.filterwarnings("ignore")

# -------------------------------------------------------
# CONFIGURATION
# -------------------------------------------------------
INPUT_CSV             = "synthetic_mule_transactions.csv"
OUTPUT_CSV            = "markov_steady_states.csv"
MODEL_PATH            = "mule_markov_model.pkl"

# 10 states: original 5 + 5 new
STATES = ["S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8", "S9", "S10"]
# S1  — Normal / baseline activity
# S2  — High inflow burst
# S3  — High outflow burst
# S4  — High transaction velocity
# S5  — Dormant (zero activity)
# S6  — High-velocity micro-transactions (many small txs)
# S7  — Mixed burst (large inflow AND outflow simultaneously)
# S8  — Counterparty explosion (unusually many unique counterparties)
# S9  — Structuring / just-below-threshold amounts
# S10 — Irregular burst after long dormancy

NUM_STATES            = len(STATES)
STATE_INDEX           = {s: i for i, s in enumerate(STATES)}
LAPLACE_EPS           = 1e-6
PERCENTILE_CANDIDATES = [0.70, 0.75, 0.80, 0.85, 0.90, 0.95]
TRAIN_RATIO           = 0.70

# -------------------------------------------------------
# Behavioural feature weights
# -------------------------------------------------------
DAMPENER_EQUAL_SPLIT_KNOWN = 0.40
DAMPENER_PCT_KNOWN         = 0.30
DAMPENER_PCT_KNOWN_C       = 0.25
DAMPENER_NEW_ACCOUNT       = 0.20

BOOSTER_PATTERN_REPEATS    = 0.30
BOOSTER_RAPID_FANOUT       = 0.25
BOOSTER_FORWARD_DELAY      = 0.20

# Account age threshold
MIN_ACCOUNT_AGE_WEEKS = 8

# -------------------------------------------------------
# Structuring detection — amounts within this fraction
# below a round threshold are flagged as S9
# -------------------------------------------------------
STRUCTURING_THRESHOLDS = [1000, 3000, 5000, 10000, 50000]  # common reporting limits
STRUCTURING_MARGIN     = 0.05   # within 5% below threshold = suspicious


# -------------------------------------------------------
# 1. LOAD DATA
# -------------------------------------------------------
def load_data(path: str) -> pd.DataFrame:
    df = pd.read_csv(path)
    df["timestamp"] = pd.to_datetime(df["timestamp"], format="%Y-%m-%d %H:%M:%S")

    if "account_id" not in df.columns:
        if "sender" in df.columns:
            df["account_id"] = df["sender"]
        else:
            raise KeyError("CSV must have 'account_id' or 'sender' column")

    if "counterparty_id" not in df.columns and "counterparty" not in df.columns:
        df["counterparty_id"] = df["receiver"] if "receiver" in df.columns else "unknown"

    df["year"]      = df["timestamp"].dt.isocalendar().year
    df["week"]      = df["timestamp"].dt.isocalendar().week
    df["year_week"] = (
        df["year"].astype(str) + "-W" + df["week"].astype(str).str.zfill(2)
    )
    df["date"] = df["timestamp"].dt.date
    return df


# -------------------------------------------------------
# 2. WEEKLY FEATURE ENGINEERING  (extended for new states)
# -------------------------------------------------------
def build_weekly_features(df: pd.DataFrame) -> pd.DataFrame:
    inc    = df[df["direction"] == "in"]
    out    = df[df["direction"] == "out"]
    cp_col = "counterparty_id" if "counterparty_id" in df.columns else "counterparty"

    inc_agg = (
        inc.groupby(["account_id", "year_week"])
        .agg(incoming_amt=("amount", "sum"), incoming_tx=("amount", "count"))
        .reset_index()
    )
    out_agg = (
        out.groupby(["account_id", "year_week"])
        .agg(outgoing_amt=("amount", "sum"), outgoing_tx=("amount", "count"))
        .reset_index()
    )
    cp_agg = (
        df.groupby(["account_id", "year_week"])
        .agg(unique_counterparties=(cp_col, "nunique"), total_tx=("amount", "count"))
        .reset_index()
    )

    # ── New: avg transaction amount and structuring flag ──────────
    amt_agg = (
        df.groupby(["account_id", "year_week"])
        .agg(avg_tx_amt=("amount", "mean"), max_tx_amt=("amount", "max"))
        .reset_index()
    )

    # Structuring: any tx within STRUCTURING_MARGIN below a known threshold
    def has_structuring(amounts):
        for thresh in STRUCTURING_THRESHOLDS:
            lower = thresh * (1 - STRUCTURING_MARGIN)
            if any(lower <= a < thresh for a in amounts):
                return 1
        return 0

    struct_agg = (
        df.groupby(["account_id", "year_week"])["amount"]
        .apply(lambda x: has_structuring(x.tolist()))
        .reset_index()
    )
    struct_agg.columns = ["account_id", "year_week", "has_structuring"]

    weekly = (
        cp_agg
        .merge(inc_agg,    on=["account_id", "year_week"], how="left")
        .merge(out_agg,    on=["account_id", "year_week"], how="left")
        .merge(amt_agg,    on=["account_id", "year_week"], how="left")
        .merge(struct_agg, on=["account_id", "year_week"], how="left")
    )
    fill_cols = [
        "incoming_amt","incoming_tx","outgoing_amt","outgoing_tx",
        "avg_tx_amt","max_tx_amt","has_structuring"
    ]
    weekly[fill_cols] = weekly[fill_cols].fillna(0)

    total_flow              = weekly["incoming_amt"] + weekly["outgoing_amt"]
    weekly["net_flow"]      = weekly["incoming_amt"] - weekly["outgoing_amt"]
    weekly["outflow_ratio"] = np.where(total_flow > 0, weekly["outgoing_amt"] / total_flow, 0)
    weekly["tx_velocity"]   = weekly["total_tx"] / 7

    # Mixed burst flag: both high inflow AND high outflow in the same week
    # (set later after thresholds are known — placeholder column)
    weekly["is_mixed_burst"] = 0

    return weekly


def fill_missing_weeks(weekly: pd.DataFrame) -> pd.DataFrame:
    all_accounts = weekly["account_id"].unique()
    all_weeks    = weekly["year_week"].unique()
    full_index   = pd.MultiIndex.from_product(
        [all_accounts, all_weeks], names=["account_id", "year_week"]
    )
    full_df = pd.DataFrame(index=full_index).reset_index()
    weekly  = full_df.merge(weekly, on=["account_id", "year_week"], how="left").fillna(0)
    weekly  = weekly.sort_values(["account_id", "year_week"]).reset_index(drop=True)
    return weekly


# -------------------------------------------------------
# 3. BEHAVIOURAL FEATURES
# -------------------------------------------------------
def compute_behavioural_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Returns one row per account with 6 behavioural features.
    """
    cp_col = "counterparty_id" if "counterparty_id" in df.columns else "counterparty"
    results = []

    for acct, grp in df.groupby("account_id"):
        grp = grp.sort_values("timestamp")

        # ── Account age ───────────────────────────────────
        weeks_active      = grp["year_week"].nunique()
        account_age_score = min(weeks_active / MIN_ACCOUNT_AGE_WEEKS, 1.0)

        # ── pct_known ─────────────────────────────────────
        out_txs = grp[grp["direction"] == "out"].copy()

        if len(out_txs) == 0:
            pct_known = 0.0
        else:
            known_flags = []
            for _, tx in out_txs.iterrows():
                prior_cps = set(
                    grp[grp["timestamp"] < tx["timestamp"]][cp_col].unique()
                )
                known_flags.append(1 if tx[cp_col] in prior_cps else 0)
            pct_known = float(np.mean(known_flags))

        # ── is_equal_split_known ──────────────────────────
        weekly_out_rows = []
        for yw, w in out_txs.groupby("year_week"):
            weekly_out_rows.append({
                "year_week"     : yw,
                "amounts"       : list(w["amount"]),
                "counterparties": list(w[cp_col]),
                "timestamps"    : list(w["timestamp"]),
            })
        weekly_out = pd.DataFrame(weekly_out_rows)

        equal_split_known_scores = []
        for _, wrow in weekly_out.iterrows():
            amts = wrow["amounts"]
            cps  = wrow["counterparties"]
            if len(amts) < 2:
                continue
            mean_amt   = np.mean(amts)
            is_equal   = all(abs(a - mean_amt) / (mean_amt + 1e-9) < 0.05 for a in amts)
            if not is_equal:
                continue
            week_str   = wrow["year_week"]
            week_ts    = grp[grp["year_week"] == week_str]["timestamp"].min()
            prior_cps  = set(grp[grp["timestamp"] < week_ts][cp_col].unique())
            all_known  = all(cp in prior_cps for cp in cps)
            equal_split_known_scores.append(1.0 if all_known else 0.0)

        is_equal_split_known = (
            float(np.mean(equal_split_known_scores)) if equal_split_known_scores else 0.0
        )

        # ── pattern_repeats ───────────────────────────────
        weekly_grp = grp.groupby("year_week").agg(
            total_tx=("amount", "count"),
            in_amt  =("amount", lambda x: x[grp.loc[x.index, "direction"] == "in"].sum()),
        ).reset_index().sort_values("year_week")

        cycles = 0
        was_dormant = False
        for _, wrow in weekly_grp.iterrows():
            is_dormant = wrow["total_tx"] == 0
            is_burst   = wrow["in_amt"] > 0 and not is_dormant
            if was_dormant and is_burst:
                cycles += 1
            was_dormant = is_dormant

        pattern_repeats = min(cycles / 3.0, 1.0)

        # ── is_rapid_fanout ───────────────────────────────
        has_real_timestamps = df["timestamp"].dt.hour.std() > 0

        if has_real_timestamps:
            in_dates       = set(grp[grp["direction"] == "in"]["date"])
            out_dates      = set(grp[grp["direction"] == "out"]["date"])
            same_day_dates = in_dates & out_dates
            active_weeks   = grp[grp["year_week"].isin(
                grp.groupby("year_week")["amount"].count()[
                    grp.groupby("year_week")["amount"].count() > 0
                ].index
            )]["year_week"].nunique()
            is_rapid_fanout = min(len(same_day_dates) / (active_weeks + 1e-9), 1.0)
        else:
            weekly_dirs = grp.groupby("year_week")["direction"].apply(set)
            both_weeks  = weekly_dirs[weekly_dirs.apply(lambda d: "in" in d and "out" in d)]
            active_weeks = (weekly_dirs.apply(len) > 0).sum()
            is_rapid_fanout = min(len(both_weeks) / (active_weeks + 1e-9), 1.0)

        # ── forwarding_delay_score ────────────────────────
        delay_scores = []
        for yw, wgrp in grp.groupby("year_week"):
            in_times  = wgrp[wgrp["direction"] == "in"]["timestamp"]
            out_times = wgrp[wgrp["direction"] == "out"]["timestamp"]
            if len(in_times) == 0 or len(out_times) == 0:
                continue
            first_in   = in_times.min()
            first_out  = out_times.min()
            delay_days = max((first_out - first_in).total_seconds() / 86400, 0)
            delay_score = max(1.0 - (delay_days / 7.0), 0.0)
            delay_scores.append(delay_score)

        forwarding_delay_score = float(np.mean(delay_scores)) if delay_scores else 0.5

        results.append({
            "account_id"            : acct,
            "is_equal_split_known"  : round(is_equal_split_known, 6),
            "pct_known"             : round(pct_known, 6),
            "pattern_repeats"       : round(pattern_repeats, 6),
            "is_rapid_fanout"       : round(is_rapid_fanout, 6),
            "forwarding_delay_score": round(forwarding_delay_score, 6),
            "account_age_score"     : round(account_age_score, 6),
        })

    return pd.DataFrame(results)


# -------------------------------------------------------
# 4. GLOBAL THRESHOLD COMPUTATION  (extended for new states)
# -------------------------------------------------------
def compute_global_thresholds(weekly: pd.DataFrame, percentile: float) -> dict:
    active = weekly[weekly["total_tx"] > 0]
    return {
        # Original thresholds
        "inflow_thresh"   : active["incoming_amt"].quantile(percentile),
        "outflow_thresh"  : active["outgoing_amt"].quantile(percentile),
        "velocity_thresh" : active["total_tx"].quantile(percentile),
        "inflow_median"   : active["incoming_amt"].median(),
        "outflow_median"  : active["outgoing_amt"].median(),
        "percentile"      : percentile,
        # S6 — micro-transaction: high tx count but low avg amount
        # flag when tx count is high but avg amount is below the 30th pct
        "micro_tx_count_thresh" : active["total_tx"].quantile(percentile),
        "micro_amt_thresh"      : active["avg_tx_amt"].quantile(0.30)
            if "avg_tx_amt" in active.columns else 0,
        # S7 — mixed burst: both inflow AND outflow exceed their medians
        "mixed_inflow_thresh"   : active["incoming_amt"].quantile(0.70),
        "mixed_outflow_thresh"  : active["outgoing_amt"].quantile(0.70),
        # S8 — counterparty explosion
        "cp_explosion_thresh"   : active["unique_counterparties"].quantile(percentile),
    }


# -------------------------------------------------------
# 5. STATE ASSIGNMENT  (10 states)
#
#    Priority order (most specific first):
#      S10 → S9 → S8 → S7 → S6 → S5 → S3 → S2 → S4 → S1
# -------------------------------------------------------
def assign_state(row, thresholds: dict, prev_was_dormant: bool = False) -> str:
    """
    Assign one of 10 states to a weekly account row.

    S10 — Irregular burst after dormancy  (needs context flag prev_was_dormant)
    S9  — Structuring / just-below-threshold amounts
    S8  — Counterparty explosion
    S7  — Mixed burst (high inflow AND high outflow simultaneously)
    S6  — High-velocity micro-transactions
    S5  — Dormant
    S3  — High outflow burst
    S2  — High inflow burst
    S4  — High velocity
    S1  — Normal / baseline
    """
    if row["total_tx"] == 0:
        return "S5"  # Dormant

    # S10 — Burst immediately after dormancy
    if prev_was_dormant and (
        row["incoming_amt"] > thresholds["inflow_thresh"] or
        row["outgoing_amt"] > thresholds["outflow_thresh"]
    ):
        return "S10"

    # S9 — Structuring (amounts clustering just below reporting thresholds)
    if row.get("has_structuring", 0) == 1:
        return "S9"

    # S8 — Counterparty explosion
    if row["unique_counterparties"] > thresholds.get("cp_explosion_thresh", float("inf")):
        return "S8"

    # S7 — Mixed burst: both inflow AND outflow are elevated simultaneously
    if (
        row["incoming_amt"] > thresholds.get("mixed_inflow_thresh", float("inf")) and
        row["outgoing_amt"] > thresholds.get("mixed_outflow_thresh", float("inf"))
    ):
        return "S7"

    # S6 — High velocity micro-transactions: many txs, low average amount
    if (
        row["total_tx"] > thresholds.get("micro_tx_count_thresh", float("inf")) and
        row.get("avg_tx_amt", float("inf")) < thresholds.get("micro_amt_thresh", 0)
    ):
        return "S6"

    # Original states
    if row["incoming_amt"] > thresholds["inflow_thresh"]:
        return "S2"
    if row["outgoing_amt"] > thresholds["outflow_thresh"]:
        return "S3"
    if row["total_tx"] > thresholds["velocity_thresh"]:
        return "S4"
    return "S1"


# -------------------------------------------------------
# 6. PER-ACCOUNT TPM  (now 10×10)
# -------------------------------------------------------
def build_account_tpm(state_sequence: list) -> np.ndarray:
    counts = np.full((NUM_STATES, NUM_STATES), LAPLACE_EPS)
    for prev, cur in zip(state_sequence[:-1], state_sequence[1:]):
        i, j = STATE_INDEX[prev], STATE_INDEX[cur]
        counts[i, j] += 1
    row_sums = counts.sum(axis=1, keepdims=True)
    return counts / row_sums


# -------------------------------------------------------
# 7. STEADY-STATE VECTOR
# -------------------------------------------------------
def compute_steady_state(tpm: np.ndarray) -> np.ndarray:
    try:
        eigenvalues, eigenvectors = np.linalg.eig(tpm.T)
        idx = np.argmin(np.abs(eigenvalues - 1.0))
        pi  = np.real(eigenvectors[:, idx])
        pi  = pi / pi.sum()
        if np.any(pi < -1e-10):
            raise ValueError("Negative entries")
        pi = np.abs(pi)
        return pi / pi.sum()
    except Exception:
        pi = np.ones(NUM_STATES) / NUM_STATES
        for _ in range(1000):
            pi = pi @ tpm
        return pi / pi.sum()


# -------------------------------------------------------
# 8. COMPONENTS A, B, C  +  BEHAVIOURAL ADJUSTMENT
#
#    A — Weighted suspicious-state ratio (S2, S3, S4 + new S6–S10)
#    B — Normal-state penalty (unchanged)
#    C — Dormancy × burst interaction (now includes S10)
#
#    New state weights in A:
#      S6  (micro-tx)      : 0.20  moderate — alone not conclusive
#      S7  (mixed burst)   : 0.50  high — simultaneous in+out is classic pass-through
#      S8  (cp explosion)  : 0.35  moderate-high — fan-out to many is suspicious
#      S9  (structuring)   : 0.55  high — deliberate threshold avoidance
#      S10 (post-dormancy) : 0.40  moderate-high — dormancy-burst cycle confirmed
#
#    C update:
#      dormancy = pi_S5 + 0.5 × pi_S10  (S10 implies recent dormancy)
#      burst    = pi_S2 + pi_S3 + pi_S7 + pi_S10
# -------------------------------------------------------
def compute_components(pi: np.ndarray, beh: dict) -> tuple:
    """
    Returns (A_adj, B, C_adj) — behaviourally adjusted components.
    """
    pi_s1  = float(pi[STATE_INDEX["S1"]])
    pi_s2  = float(pi[STATE_INDEX["S2"]])
    pi_s3  = float(pi[STATE_INDEX["S3"]])
    pi_s4  = float(pi[STATE_INDEX["S4"]])
    pi_s5  = float(pi[STATE_INDEX["S5"]])
    pi_s6  = float(pi[STATE_INDEX["S6"]])
    pi_s7  = float(pi[STATE_INDEX["S7"]])
    pi_s8  = float(pi[STATE_INDEX["S8"]])
    pi_s9  = float(pi[STATE_INDEX["S9"]])
    pi_s10 = float(pi[STATE_INDEX["S10"]])

    # ── Component A (suspicious state mass) ──────────────
    # Original states
    A_raw = (
        0.45 * pi_s2 +
        0.45 * pi_s3 +
        0.10 * pi_s4 +
        # New states
        0.20 * pi_s6 +   # micro-tx: elevated but not conclusive alone
        0.50 * pi_s7 +   # mixed burst: simultaneous in+out = pass-through
        0.35 * pi_s8 +   # cp explosion: fan-out to many new parties
        0.55 * pi_s9 +   # structuring: deliberate amount manipulation
        0.40 * pi_s10    # post-dormancy burst: classic mule cycle
    )
    # Cap A at 1.0 — weights sum > 1 is fine because pi values sum to 1
    A_raw = min(A_raw, 1.0)

    # ── Component B (normal state penalty) ───────────────
    # Unchanged — pure Markov signal
    B = (1.0 - pi_s1) ** 2

    # ── Component C (dormancy × burst) ───────────────────
    # Dormancy now includes S10 (which implies a recent dormancy period)
    dormancy = pi_s5 + 0.5 * pi_s10
    # Burst now includes S7 (mixed burst) and S10 (post-dormancy burst)
    burst    = pi_s2 + pi_s3 + pi_s7 + pi_s10
    C_raw    = min((dormancy * burst) / 0.25, 1.0)

    # ── Behavioural adjustments ───────────────────────────
    is_equal_split_known   = beh.get("is_equal_split_known", 0.0)
    pct_known              = beh.get("pct_known", 0.0)
    pattern_repeats        = beh.get("pattern_repeats", 0.0)
    is_rapid_fanout        = beh.get("is_rapid_fanout", 0.0)
    forwarding_delay_score = beh.get("forwarding_delay_score", 0.5)
    account_age_score      = beh.get("account_age_score", 1.0)

    # Adjust A
    A_adj  = A_raw
    A_adj *= (1 + BOOSTER_RAPID_FANOUT  * is_rapid_fanout)
    A_adj *= (1 + BOOSTER_FORWARD_DELAY * forwarding_delay_score)
    A_adj *= (1 - DAMPENER_EQUAL_SPLIT_KNOWN * is_equal_split_known)
    A_adj *= (1 - DAMPENER_PCT_KNOWN         * pct_known)
    A_adj *= account_age_score

    # Adjust C
    C_adj  = C_raw
    C_adj *= (1 + BOOSTER_PATTERN_REPEATS * pattern_repeats)
    C_adj *= (1 - DAMPENER_PCT_KNOWN_C * pct_known)
    C_adj *= account_age_score

    return round(float(A_adj), 6), round(float(B), 6), round(float(C_adj), 6)


# -------------------------------------------------------
# 9. BUILD RESULTS DATAFRAME  (state assignment with context)
# -------------------------------------------------------
def build_results(weekly: pd.DataFrame, thresholds: dict,
                  labels_df: pd.DataFrame, beh_df: pd.DataFrame) -> pd.DataFrame:
    weekly = weekly.copy()

    # State assignment needs previous-week dormancy context for S10
    # Process per account to carry prev_was_dormant flag
    state_rows = []
    for acct, grp in weekly.sort_values(["account_id", "year_week"]).groupby("account_id"):
        prev_dormant = False
        for _, row in grp.iterrows():
            state = assign_state(row, thresholds, prev_was_dormant=prev_dormant)
            state_rows.append((row["account_id"], row["year_week"], state))
            prev_dormant = (row["total_tx"] == 0)

    state_df = pd.DataFrame(state_rows, columns=["account_id", "year_week", "state"])
    weekly   = weekly.merge(state_df, on=["account_id", "year_week"], how="left")

    sequences = (
        weekly.sort_values(["account_id", "year_week"])
        .groupby("account_id")["state"]
        .apply(list)
        .reset_index()
    )
    sequences.columns = ["account_id", "state_sequence"]

    beh_lookup = beh_df.set_index("account_id").to_dict("index")

    results = []
    for _, row in sequences.iterrows():
        acct = row["account_id"]
        seq  = row["state_sequence"]
        tpm  = build_account_tpm(seq)
        pi   = compute_steady_state(tpm)
        beh  = beh_lookup.get(acct, {})
        A, B, C = compute_components(pi, beh)

        results.append({
            "account_id"              : acct,
            # Original 5 states
            "pi_S1"                   : round(float(pi[0]), 6),
            "pi_S2"                   : round(float(pi[1]), 6),
            "pi_S3"                   : round(float(pi[2]), 6),
            "pi_S4"                   : round(float(pi[3]), 6),
            "pi_S5"                   : round(float(pi[4]), 6),
            # New 5 states
            "pi_S6"                   : round(float(pi[5]), 6),
            "pi_S7"                   : round(float(pi[6]), 6),
            "pi_S8"                   : round(float(pi[7]), 6),
            "pi_S9"                   : round(float(pi[8]), 6),
            "pi_S10"                  : round(float(pi[9]), 6),
            # Components
            "comp_A"                  : A,
            "comp_B"                  : B,
            "comp_C"                  : C,
            # Behavioural features
            "feat_is_equal_split_known": beh.get("is_equal_split_known", 0.0),
            "feat_pct_known"           : beh.get("pct_known", 0.0),
            "feat_pattern_repeats"     : beh.get("pattern_repeats", 0.0),
            "feat_is_rapid_fanout"     : beh.get("is_rapid_fanout", 0.0),
            "feat_forwarding_delay"    : beh.get("forwarding_delay_score", 0.5),
            "feat_account_age"         : beh.get("account_age_score", 1.0),
        })

    results_df = pd.DataFrame(results)
    results_df = results_df.merge(labels_df, on="account_id", how="left")
    return results_df


# -------------------------------------------------------
# 10. SEARCH BEST PERCENTILE
# -------------------------------------------------------
def search_best_percentile(weekly: pd.DataFrame, beh_df: pd.DataFrame,
                            train_accounts: list, labels_df: pd.DataFrame) -> float:
    print("\n  Searching best state-assignment percentile on train set...")
    print(f"  {'Percentile':>12} | {'F1':>8} | {'Precision':>10} | {'Recall':>8}")
    print("  " + "-" * 46)

    train_weekly = weekly[weekly["account_id"].isin(train_accounts)].copy()
    train_labels = labels_df[labels_df["account_id"].isin(train_accounts)]

    best_f1         = -1
    best_percentile = 0.85

    for pct in PERCENTILE_CANDIDATES:
        thresholds = compute_global_thresholds(train_weekly, pct)
        results    = build_results(train_weekly, thresholds, train_labels, beh_df)

        X = results[["comp_A", "comp_B", "comp_C"]].values
        y = results["label"].astype(int).values

        scaler   = StandardScaler()
        X_scaled = scaler.fit_transform(X)
        lr       = LogisticRegression(random_state=42, max_iter=1000)
        lr.fit(X_scaled, y)

        probs          = lr.predict_proba(X_scaled)[:, 1]
        best_t, _      = find_optimal_threshold(y, probs)
        preds          = (probs >= best_t).astype(int)

        f1   = f1_score(y, preds)
        prec = precision_score(y, preds)
        rec  = recall_score(y, preds)

        print(f"  {pct:>12.2f} | {f1:>8.4f} | {prec:>10.4f} | {rec:>8.4f}")

        if f1 > best_f1:
            best_f1         = f1
            best_percentile = pct

    print(f"\n  ✓ Best percentile: {best_percentile}  (train F1 = {best_f1:.4f})")
    return best_percentile


# -------------------------------------------------------
# 11. FIND OPTIMAL THRESHOLD
# -------------------------------------------------------
def find_optimal_threshold(y_true: np.ndarray, probs: np.ndarray) -> tuple:
    """Sweep thresholds 0.01→0.99 and return the one maximising F1."""
    best_f1     = -1
    best_thresh = 0.5

    for t in np.arange(0.01, 1.00, 0.01):
        preds = (probs >= t).astype(int)
        if preds.sum() == 0:
            continue
        f1 = f1_score(y_true, preds, zero_division=0)
        if f1 > best_f1:
            best_f1     = f1
            best_thresh = t

    return round(best_thresh, 2), round(best_f1, 4)


def find_optimal_threshold_f2(y_true: np.ndarray, probs: np.ndarray,
                               beta: float = 2.0) -> tuple:
    """
    Sweep thresholds and return the one maximising F-beta (default beta=2).
    Recall-weighted — missing a mule is costlier than a false alarm.
    """
    best_fb     = -1.0
    best_thresh = 0.5
    b2          = beta ** 2

    for t in np.arange(0.01, 1.00, 0.01):
        preds = (probs >= t).astype(int)
        if preds.sum() == 0:
            continue
        prec  = precision_score(y_true, preds, zero_division=0)
        rec   = recall_score(y_true, preds, zero_division=0)
        denom = b2 * prec + rec
        fb    = (1 + b2) * prec * rec / denom if denom > 0 else 0.0
        if fb > best_fb:
            best_fb     = fb
            best_thresh = t

    return round(best_thresh, 2), round(best_fb, 4)


# -------------------------------------------------------
# 12. PRINT EVALUATION
# -------------------------------------------------------
def print_evaluation(y_true, y_pred, split_name=""):
    acc  = accuracy_score(y_true, y_pred)
    prec = precision_score(y_true, y_pred, zero_division=0)
    rec  = recall_score(y_true, y_pred, zero_division=0)
    f1   = f1_score(y_true, y_pred, zero_division=0)
    cm   = confusion_matrix(y_true, y_pred)
    TN, FP, FN, TP = cm.ravel()

    print(f"\n  {'=' * 50}")
    print(f"  {split_name} Evaluation")
    print(f"  {'=' * 50}")
    print(f"  Total accounts  : {len(y_true):,}")
    print(f"  Actual mules    : {int(y_true.sum()):,}")
    print(f"  Predicted mules : {int(y_pred.sum()):,}")
    print()
    print(f"  Accuracy        : {acc:.4f}")
    print(f"  Precision       : {prec:.4f}")
    print(f"  Recall          : {rec:.4f}")
    print(f"  F1 Score        : {f1:.4f}")
    print()
    print("  Confusion Matrix:")
    cm_df = pd.DataFrame(
        [[TN, FP], [FN, TP]],
        index=["Actual: Normal", "Actual: Mule"],
        columns=["Pred: Normal", "Pred: Mule"],
    )
    print(cm_df)
    return acc, prec, rec, f1


# -------------------------------------------------------
# TRAIN MODE
# -------------------------------------------------------
def train(input_csv: str, model_path: str, output_csv: str):
    print("=" * 60)
    print("  Markov Mule Detection v3 — TRAIN MODE  (10 States)")
    print("=" * 60)

    print(f"\n[1/8] Loading '{input_csv}' ...")
    df = load_data(input_csv)
    n_accounts = df["account_id"].nunique()
    print(f"      {len(df):,} transactions | {n_accounts:,} accounts")

    labels_df = df.groupby("account_id")["label"].first().reset_index()
    n_mules   = int(labels_df["label"].sum())
    n_normal  = len(labels_df) - n_mules
    print(f"      Label distribution — Mules: {n_mules} | Normal: {n_normal}")

    print("\n[2/8] Building weekly features ...")
    weekly = build_weekly_features(df)
    weekly = fill_missing_weeks(weekly)
    print(f"      Weekly table: {len(weekly):,} rows")

    print("\n[3/8] Computing behavioural features (this may take a moment) ...")
    beh_df = compute_behavioural_features(df)
    print(f"      Done. Sample behavioural feature means:")
    for col in ["is_equal_split_known","pct_known","pattern_repeats",
                "is_rapid_fanout","forwarding_delay_score","account_age_score"]:
        print(f"        {col:<30}: {beh_df[col].mean():.4f}")

    print("\n[4/8] Splitting accounts 70/30 (stratified) ...")
    sss         = StratifiedShuffleSplit(n_splits=1, test_size=1-TRAIN_RATIO, random_state=42)
    account_ids = labels_df["account_id"].values
    y_all       = labels_df["label"].astype(int).values

    for train_idx, test_idx in sss.split(account_ids, y_all):
        train_accounts = list(account_ids[train_idx])
        test_accounts  = list(account_ids[test_idx])

    print(f"      Train: {len(train_accounts)} accounts | Test: {len(test_accounts)} accounts")

    train_weekly = weekly[weekly["account_id"].isin(train_accounts)].copy()
    test_weekly  = weekly[weekly["account_id"].isin(test_accounts)].copy()
    train_labels = labels_df[labels_df["account_id"].isin(train_accounts)]
    test_labels  = labels_df[labels_df["account_id"].isin(test_accounts)]

    print("\n[5/8] Searching best state-assignment percentile ...")
    best_pct   = search_best_percentile(weekly, beh_df, train_accounts, labels_df)
    thresholds = compute_global_thresholds(train_weekly, best_pct)

    print(f"\n      Global thresholds at {best_pct*100:.0f}th percentile:")
    print(f"        Inflow           : {thresholds['inflow_thresh']:>12,.2f}")
    print(f"        Outflow          : {thresholds['outflow_thresh']:>12,.2f}")
    print(f"        Velocity         : {thresholds['velocity_thresh']:>12,.2f}")
    print(f"        Micro-tx count   : {thresholds['micro_tx_count_thresh']:>12,.2f}")
    print(f"        Micro-amt ceiling: {thresholds['micro_amt_thresh']:>12,.2f}")
    print(f"        CP explosion     : {thresholds['cp_explosion_thresh']:>12,.2f}")
    print(f"        Mixed-in thresh  : {thresholds['mixed_inflow_thresh']:>12,.2f}")
    print(f"        Mixed-out thresh : {thresholds['mixed_outflow_thresh']:>12,.2f}")

    print("\n[6/8] Computing adjusted components (train) ...")
    train_results  = build_results(train_weekly, thresholds, train_labels, beh_df)
    X_train        = train_results[["comp_A", "comp_B", "comp_C"]].values
    y_train        = train_results["label"].astype(int).values

    print("\n[7/8] Training logistic regression ...")
    scaler         = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    lr             = LogisticRegression(random_state=42, max_iter=1000, class_weight="balanced")
    lr.fit(X_train_scaled, y_train)

    coefs = lr.coef_[0]
    print(f"      Learned weights:")
    print(f"        Component A (suspicious ratio, behaviour-adjusted) : {coefs[0]:+.4f}")
    print(f"        Component B (normal state penalty)                 : {coefs[1]:+.4f}")
    print(f"        Component C (dormancy-burst, behaviour-adjusted)   : {coefs[2]:+.4f}")

    train_probs              = lr.predict_proba(X_train_scaled)[:, 1]
    opt_thresh,  train_f1    = find_optimal_threshold(y_train, train_probs)
    opt_thresh_f2, train_f2  = find_optimal_threshold_f2(y_train, train_probs)
    print(f"\n      F1-optimal threshold : {opt_thresh}    (train F1 = {train_f1:.4f})")
    print(f"      F2-optimal threshold : {opt_thresh_f2}  (train F2 = {train_f2:.4f})")
    print(f"      → Using F2-optimal threshold for predicted_mule labels")

    train_preds = (train_probs >= opt_thresh_f2).astype(int)
    print_evaluation(y_train, train_preds, "TRAIN SET")

    print("\n[8/8] Evaluating on held-out TEST set ...")
    test_results   = build_results(test_weekly, thresholds, test_labels, beh_df)
    X_test         = test_results[["comp_A", "comp_B", "comp_C"]].values
    y_test         = test_results["label"].astype(int).values
    X_test_scaled  = scaler.transform(X_test)
    test_probs     = lr.predict_proba(X_test_scaled)[:, 1]
    test_preds     = (test_probs >= opt_thresh_f2).astype(int)
    print_evaluation(y_test, test_preds, "TEST SET (unseen)")

    all_results  = build_results(weekly, thresholds, labels_df, beh_df)
    all_probs    = lr.predict_proba(
        scaler.transform(all_results[["comp_A","comp_B","comp_C"]].values)
    )[:, 1]
    all_results["mule_probability"]     = np.round(all_probs, 6)
    all_results["predicted_mule"]       = (all_probs >= opt_thresh_f2).astype(int)
    all_results["markov_f2_threshold"]  = opt_thresh_f2
    all_results["split"]                = all_results["account_id"].apply(
        lambda x: "train" if x in train_accounts else "test"
    )
    all_results.to_csv(output_csv, index=False)
    print(f"\n      Full results saved to '{output_csv}'")

    model_bundle = {
        "thresholds"       : thresholds,
        "scaler"           : scaler,
        "lr_model"         : lr,
        "opt_threshold"    : opt_thresh,
        "opt_threshold_f2" : opt_thresh_f2,
        "best_pct"         : best_pct,
        "train_f1"         : train_f1,
        "train_f2"         : train_f2,
        "num_states"       : NUM_STATES,   # stored so predict mode can verify
    }
    with open(model_path, "wb") as f:
        pickle.dump(model_bundle, f)
    print(f"      Model saved to '{model_path}'")
    print(f"\n{'=' * 60}")


# -------------------------------------------------------
# PREDICT MODE
# -------------------------------------------------------
def predict(input_csv: str, model_path: str, output_csv: str):
    print("=" * 60)
    print("  Markov Mule Detection v3 — PREDICT MODE  (10 States)")
    print("=" * 60)

    print(f"\n[1/5] Loading model from '{model_path}' ...")
    with open(model_path, "rb") as f:
        model_bundle = pickle.load(f)

    thresholds = model_bundle["thresholds"]
    scaler     = model_bundle["scaler"]
    lr         = model_bundle["lr_model"]
    opt_thresh = model_bundle["opt_threshold"]
    best_pct   = model_bundle["best_pct"]
    saved_states = model_bundle.get("num_states", 5)

    if saved_states != NUM_STATES:
        print(f"  ⚠ WARNING: model was trained with {saved_states} states "
              f"but code expects {NUM_STATES}. Re-train the model.")

    print(f"      State assignment percentile : {best_pct*100:.0f}th")
    print(f"      Classification threshold    : {opt_thresh}")

    print(f"\n[2/5] Loading '{input_csv}' ...")
    df = load_data(input_csv)
    print(f"      {len(df):,} transactions | {df['account_id'].nunique():,} accounts")

    print("\n[3/5] Building weekly features ...")
    weekly = build_weekly_features(df)
    weekly = fill_missing_weeks(weekly)

    print("\n[4/5] Computing behavioural features ...")
    beh_df = compute_behavioural_features(df)

    labels_df = pd.DataFrame({
        "account_id": df["account_id"].unique(),
        "label"     : -1
    })

    print("\n[5/5] Computing predictions ...")
    results  = build_results(weekly, thresholds, labels_df, beh_df)
    X        = results[["comp_A", "comp_B", "comp_C"]].values
    X_scaled = scaler.transform(X)
    probs    = lr.predict_proba(X_scaled)[:, 1]
    preds    = (probs >= opt_thresh).astype(int)

    results["mule_probability"] = np.round(probs, 6)
    results["predicted_mule"]   = preds
    results = results.drop(columns=["label"])
    results.to_csv(output_csv, index=False)

    n_flagged = preds.sum()
    print(f"\n      Total accounts  : {len(results):,}")
    print(f"      Flagged as mules: {n_flagged:,}  ({n_flagged/len(results)*100:.1f}%)")
    print(f"      Results saved to '{output_csv}'")

    print(f"\n  Top 10 highest-risk accounts:")
    top10 = results.nlargest(10, "mule_probability")[[
        "account_id",
        "pi_S1","pi_S2","pi_S3","pi_S5",
        "pi_S6","pi_S7","pi_S8","pi_S9","pi_S10",
        "feat_pct_known","feat_pattern_repeats","feat_is_rapid_fanout",
        "mule_probability"
    ]]
    print(top10.to_string(index=False))
    print(f"\n{'=' * 60}")


# -------------------------------------------------------
# MAIN
# -------------------------------------------------------
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Markov Mule Detection v3 (10 States)")
    parser.add_argument("--mode",   choices=["train", "predict"], default="train")
    parser.add_argument("--input",  default=INPUT_CSV)
    parser.add_argument("--model",  default=MODEL_PATH)
    parser.add_argument("--output", default=OUTPUT_CSV)
    args = parser.parse_args()

    if args.mode == "train":
        train(args.input, args.model, args.output)
    else:
        predict(args.input, args.model, args.output)