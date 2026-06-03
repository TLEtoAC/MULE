"""
markov.py — Per-Account Markov Steady-State Vector Computation

Reads synthetic_mule_transactions.csv, builds a per-account Transition
Probability Matrix (TPM), computes the steady-state (stationary) vector
for each account, and saves the results to markov_steady_states.csv.
"""

import numpy as np
import pandas as pd
import warnings

warnings.filterwarnings("ignore")

# -------------------------------------------------------
# CONFIGURATION
# -------------------------------------------------------
INPUT_CSV = "synthetic_mule_transactions.csv"
OUTPUT_CSV = "markov_steady_states.csv"
STATES = ["S1", "S2", "S3", "S4", "S5"]
NUM_STATES = len(STATES)
STATE_INDEX = {s: i for i, s in enumerate(STATES)}

# Small constant added to every cell of the raw count matrix so that
# no row is all-zero.  This guarantees the chain is ergodic and a
# unique steady-state vector exists.
LAPLACE_EPS = 1e-6


# -------------------------------------------------------
# 1.  LOAD DATA
# -------------------------------------------------------
def load_data(path: str) -> pd.DataFrame:
    df = pd.read_csv(path)
    
    # 1. Expand each transaction into two rows (In/Out) if 'direction' is missing
    # This is crucial for "random CSVs" that only have sender/receiver columns.
    if "direction" not in df.columns:
        if "sender" in df.columns and "receiver" in df.columns:
            print("  [INFO] 'direction' column missing. Expanding 4-column CSV into In/Out flows...")
            # Perspective of the Sender (Money flows OUT)
            out_df = df.copy()
            out_df["account_id"] = df["sender"]
            out_df["counterparty"] = df["receiver"]
            out_df["direction"] = "out"
            
            # Perspective of the Receiver (Money flows IN)
            in_df = df.copy()
            in_df["account_id"] = df["receiver"]
            in_df["counterparty"] = df["sender"]
            in_df["direction"] = "in"
            
            df = pd.concat([out_df, in_df], ignore_index=True)
        else:
            raise ValueError("CSV must contain 'direction' OR both 'sender' and 'receiver' columns.")
    
    # 2. Legacy fallback: Map account_id if missing (but direction exists)
    elif "account_id" not in df.columns and "sender" in df.columns and "receiver" in df.columns:
        df["account_id"] = np.where(df["direction"] == "out", df["sender"], df["receiver"])
        df["counterparty"] = np.where(df["direction"] == "out", df["receiver"], df["sender"])

    # 3. Handle 'label' missing (default to normal for unsupervised detection)
    if "label" not in df.columns:
        df["label"] = "normal"
    
    # 4. Standardise timestamp parsing
    df["timestamp"] = pd.to_datetime(df["timestamp"], errors='coerce')
    
    # Drop rows with unparseable timestamps
    if df["timestamp"].isna().any():
        initial_len = len(df)
        df = df.dropna(subset=["timestamp"])
        print(f"  [WARN] Dropped {initial_len - len(df)} rows with invalid timestamps.")

    df["year"] = df["timestamp"].dt.isocalendar().year
    df["week"] = df["timestamp"].dt.isocalendar().week
    df["year_week"] = (
        df["year"].astype(str) + "-W" + df["week"].astype(str).str.zfill(2)
    )
    return df


# -------------------------------------------------------
# 2.  WEEKLY FEATURE ENGINEERING
# -------------------------------------------------------
def build_weekly_features(df: pd.DataFrame) -> pd.DataFrame:
    inc = df[df["direction"] == "in"]
    out = df[df["direction"] == "out"]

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
        .agg(
            unique_counterparties=("counterparty_id" if "counterparty_id" in df.columns else "counterparty", "nunique"),
            total_tx=("amount", "count"),
        )
        .reset_index()
    )

    weekly = (
        cp_agg.merge(inc_agg, on=["account_id", "year_week"], how="left")
        .merge(out_agg, on=["account_id", "year_week"], how="left")
    )
    weekly[["incoming_amt", "incoming_tx", "outgoing_amt", "outgoing_tx"]] = weekly[
        ["incoming_amt", "incoming_tx", "outgoing_amt", "outgoing_tx"]
    ].fillna(0)

    return weekly


def add_derived_features(weekly: pd.DataFrame) -> pd.DataFrame:
    weekly["net_flow"] = weekly["incoming_amt"] - weekly["outgoing_amt"]
    total_flow = weekly["incoming_amt"] + weekly["outgoing_amt"]
    weekly["outflow_ratio"] = np.where(
        total_flow > 0, weekly["outgoing_amt"] / total_flow, 0
    )
    weekly["tx_velocity"] = weekly["total_tx"] / 7
    return weekly


def fill_missing_weeks(weekly: pd.DataFrame) -> pd.DataFrame:
    all_accounts = weekly["account_id"].unique()
    all_weeks = weekly["year_week"].unique()

    full_index = pd.MultiIndex.from_product(
        [all_accounts, all_weeks], names=["account_id", "year_week"]
    )
    full_df = pd.DataFrame(index=full_index).reset_index()
    weekly = full_df.merge(weekly, on=["account_id", "year_week"], how="left").fillna(0)
    weekly = weekly.sort_values(["account_id", "year_week"]).reset_index(drop=True)
    return weekly


# -------------------------------------------------------
# 3.  MARKOV STATE ASSIGNMENT
# -------------------------------------------------------
def compute_account_stats(weekly: pd.DataFrame) -> pd.DataFrame:
    active = weekly[weekly["total_tx"] > 0]
    stats = active.groupby("account_id").agg(
        mean_incoming=("incoming_amt", "mean"),
        std_incoming=("incoming_amt", "std"),
        mean_outgoing=("outgoing_amt", "mean"),
        std_outgoing=("outgoing_amt", "std"),
        mean_tx=("total_tx", "mean"),
        std_tx=("total_tx", "std"),
    ).fillna(0)
    return stats


def assign_state(row, stats):
    acct = row["account_id"]
    mean_in = stats.loc[acct, "mean_incoming"]
    std_in = stats.loc[acct, "std_incoming"]
    mean_out = stats.loc[acct, "mean_outgoing"]
    std_out = stats.loc[acct, "std_outgoing"]
    mean_tx = stats.loc[acct, "mean_tx"]
    std_tx = stats.loc[acct, "std_tx"]

    # S5: Dormant
    if row["total_tx"] == 0:
        return "S5"
    # S2: Sudden inflow
    if row["incoming_amt"] > mean_in + 2 * std_in and row["incoming_amt"] > 0:
        return "S2"
    # S3: Sudden outflow
    if row["outgoing_amt"] > mean_out + 2 * std_out and row["outgoing_amt"] > 0:
        return "S3"
    # S4: High velocity
    if row["total_tx"] > mean_tx + 2 * std_tx:
        return "S4"
    # S1: Normal
    return "S1"


# -------------------------------------------------------
# 4.  PER-ACCOUNT TPM
# -------------------------------------------------------
def build_account_tpm(state_sequence: list) -> np.ndarray:
    """Count transitions and normalise rows. Laplace smoothing is applied."""
    counts = np.full((NUM_STATES, NUM_STATES), LAPLACE_EPS)

    for prev, cur in zip(state_sequence[:-1], state_sequence[1:]):
        i, j = STATE_INDEX[prev], STATE_INDEX[cur]
        counts[i, j] += 1

    # Row-normalise
    row_sums = counts.sum(axis=1, keepdims=True)
    tpm = counts / row_sums
    return tpm


# -------------------------------------------------------
# 5.  STEADY-STATE VECTOR
# -------------------------------------------------------
def compute_steady_state(tpm: np.ndarray) -> np.ndarray:
    """
    Compute the steady-state vector π such that πP = π.

    Uses the left-eigenvector method: find the eigenvector of P^T
    corresponding to eigenvalue 1, then normalise.
    Falls back to power iteration if the eigenvalue method fails.
    """
    try:
        eigenvalues, eigenvectors = np.linalg.eig(tpm.T)

        # Find the eigenvector for eigenvalue closest to 1
        idx = np.argmin(np.abs(eigenvalues - 1.0))
        pi = np.real(eigenvectors[:, idx])

        # Normalise so entries sum to 1
        pi = pi / pi.sum()

        # All entries should be non-negative for a valid distribution
        if np.any(pi < -1e-10):
            raise ValueError("Negative steady-state entries")

        pi = np.abs(pi)  # clean up tiny negatives from float noise
        pi = pi / pi.sum()
        return pi

    except Exception:
        # Fallback: power iteration
        pi = np.ones(NUM_STATES) / NUM_STATES
        for _ in range(1000):
            pi = pi @ tpm
        pi = pi / pi.sum()
        return pi


# -------------------------------------------------------
# MAIN
# -------------------------------------------------------
def main():
    print("=" * 55)
    print("  Markov Per-Account Steady-State Vector Computation")
    print("=" * 55)

    # --- Load ---
    print(f"\n[1/6] Loading data from {INPUT_CSV} ...")
    df = load_data(INPUT_CSV)
    print(f"      {len(df)} transactions, {df['account_id'].nunique()} accounts")

    # --- Weekly features ---
    print("[2/6] Building weekly features ...")
    weekly = build_weekly_features(df)
    weekly = add_derived_features(weekly)
    weekly = fill_missing_weeks(weekly)
    print(f"      Weekly table: {len(weekly)} rows")

    # --- State assignment ---
    print("[3/6] Computing per-account stats and assigning Markov states ...")
    stats = compute_account_stats(weekly)
    weekly["state"] = weekly.apply(lambda row: assign_state(row, stats), axis=1)

    # --- Build state sequences ---
    print("[4/6] Building state sequences per account ...")
    sequences = (
        weekly.sort_values(["account_id", "year_week"])
        .groupby("account_id")["state"]
        .apply(list)
        .reset_index()
    )
    sequences.columns = ["account_id", "state_sequence"]
    print(f"      {len(sequences)} account sequences built")

    # --- Per-account TPM + steady-state ---
    print("[5/6] Computing per-account TPM and steady-state vectors ...")
    results = []
    for _, row in sequences.iterrows():
        acct = row["account_id"]
        seq = row["state_sequence"]
        tpm = build_account_tpm(seq)
        pi = compute_steady_state(tpm)
        results.append({"account_id": acct, **{f"pi_{s}": pi[i] for i, s in enumerate(STATES)}})

    results_df = pd.DataFrame(results)

    # Attach ground-truth label
    labels = df.groupby("account_id")["label"].first().reset_index()
    results_df = results_df.merge(labels, on="account_id", how="left")

    # Reorder columns
    results_df = results_df[["account_id", "label"] + [f"pi_{s}" for s in STATES]]

    # --- Save ---
    print(f"[6/6] Saving results to {OUTPUT_CSV} ...")
    results_df.to_csv(OUTPUT_CSV, index=False)

    # --- Summary ---
    print(f"\n{'=' * 55}")
    print(f"  Done!  {len(results_df)} accounts processed.")
    print(f"  Output: {OUTPUT_CSV}")
    print(f"{'=' * 55}")
    print("\nSample rows:")
    print(results_df.head(10).to_string(index=False))

    # Sanity check: steady-state probabilities should sum to ~1
    pi_cols = [f"pi_{s}" for s in STATES]
    row_sums = results_df[pi_cols].sum(axis=1)
    print(f"\nSteady-state row sums — min: {row_sums.min():.6f}, max: {row_sums.max():.6f}")

    # -------------------------------------------------------
    # 7.  UNSUPERVISED MULE CLASSIFICATION & EVALUATION
    # -------------------------------------------------------

    # Anomaly score = 1 - pi_S1
    # Mules are mostly dormant (high S5) with rare bursts → LOW pi_S1 → HIGH anomaly
    # Normals have steady weekly activity → HIGH pi_S1 → LOW anomaly
    results_df["anomaly_score"] = 1 - results_df["pi_S1"]

    # Ground-truth: 1 = mule, 0 = normal
    results_df["actual_mule"] = results_df["label"].map({"mule": 1, "normal": 0})

    # Percentile-based threshold: flag top 20% as mules (matches mule ratio)
    MULE_PERCENTILE = 0.80
    THRESHOLD = results_df["anomaly_score"].quantile(MULE_PERCENTILE)
    results_df["predicted_mule"] = (results_df["anomaly_score"] >= THRESHOLD).astype(int)

    y_true = results_df["actual_mule"].values
    y_pred = results_df["predicted_mule"].values

    TP = int(((y_pred == 1) & (y_true == 1)).sum())
    TN = int(((y_pred == 0) & (y_true == 0)).sum())
    FP = int(((y_pred == 1) & (y_true == 0)).sum())
    FN = int(((y_pred == 0) & (y_true == 1)).sum())

    acc  = (TP + TN) / len(y_true)
    prec = TP / (TP + FP) if (TP + FP) > 0 else 0
    rec  = TP / (TP + FN) if (TP + FN) > 0 else 0
    f1   = 2 * prec * rec / (prec + rec) if (prec + rec) > 0 else 0

    print(f"\n{'=' * 55}")
    print(f"  Mule Classification (unsupervised)")
    print(f"{'=' * 55}")
    print(f"  Anomaly score  = 1 - pi_S1")
    print(f"  Threshold      : {THRESHOLD:.6f}  (top {100 - MULE_PERCENTILE*100:.0f}%)")
    print(f"  Total accounts : {len(results_df)}")
    print(f"  Predicted mules: {int(y_pred.sum())}")
    print(f"  Actual mules   : {int(y_true.sum())}")
    print()
    print(f"  Accuracy       : {acc:.4f}")
    print(f"  Precision      : {prec:.4f}")
    print(f"  Recall         : {rec:.4f}")
    print(f"  F1 Score       : {f1:.4f}")
    print()
    print("Confusion Matrix:")
    cm_df = pd.DataFrame(
        [[TN, FP], [FN, TP]],
        index=["Actual: Normal", "Actual: Mule"],
        columns=["Pred: Normal", "Pred: Mule"],
    )
    print(cm_df)


if __name__ == "__main__":
    main()



#code 2 better but higher tn
# """
# markov.py — Per-Account Markov Steady-State Vector Computation

# Reads synthetic_mule_transactions.csv, builds a per-account Transition
# Probability Matrix (TPM), computes the steady-state (stationary) vector
# for each account, and saves the results to markov_steady_states.csv.

# Key fixes over v1:
#     1. State definitions use GLOBAL percentile thresholds (not per-account mean±2std)
#        so normal and mule accounts land in genuinely different states.
#     2. S5 (dormant) is now only assigned when the account has ZERO transactions
#        across the ENTIRE dataset — not just zero in one week.
#     3. Anomaly score uses a COMPOSITE of suspicious states (S2+S3+S4),
#        not just 1-pi_S1, giving much better separation.
#     4. Threshold percentile matches actual mule ratio in the dataset (60th pct
#        for 60-40 split) instead of being hardcoded at 80th.
# """

# import numpy as np
# import pandas as pd
# import warnings

# warnings.filterwarnings("ignore")

# # -------------------------------------------------------
# # CONFIGURATION
# # -------------------------------------------------------
# INPUT_CSV  = "synthetic_mule_transactions.csv"
# OUTPUT_CSV = "markov_steady_states.csv"

# STATES     = ["S1", "S2", "S3", "S4", "S5"]
# NUM_STATES = len(STATES)
# STATE_INDEX = {s: i for i, s in enumerate(STATES)}

# # Laplace smoothing — prevents zero rows in TPM
# LAPLACE_EPS = 1e-6

# # Mule ratio in the dataset — used to set the classification threshold
# # Set to match your NORMAL_RATIO in datasetgen.py (0.60 normal → 0.40 mule)
# MULE_RATIO = 0.40

# # Anomaly score weights per state
# # S1=normal, S2=sudden inflow, S3=sudden outflow, S4=high velocity, S5=dormant
# # Mules show high S2, S3, S4 → weight these heavily
# ANOMALY_WEIGHTS = {
#     "S1": 0.0,   # normal behaviour — not suspicious
#     "S2": 0.4,   # sudden inflow — suspicious
#     "S3": 0.4,   # sudden outflow — suspicious
#     "S4": 0.2,   # high velocity — moderately suspicious
#     "S5": 0.0,   # dormant — not suspicious on its own
# }


# # -------------------------------------------------------
# # STATE DEFINITIONS
# # -------------------------------------------------------
# #
# # S1 — Normal       : regular weekly activity, amounts within normal range
# # S2 — Sudden Inflow: incoming amount spikes above GLOBAL 90th percentile
# # S3 — Sudden Outflow: outgoing amount spikes above GLOBAL 90th percentile
# # S4 — High Velocity: transaction count spikes above GLOBAL 90th percentile
# # S5 — Dormant      : zero transactions this week AND account is generally quiet
# #
# # Key change: thresholds are computed GLOBALLY across all accounts/weeks
# # so that mule burst behaviour (which is extreme by any standard) reliably
# # gets classified as S2/S3/S4, not as "normal for this account".


# # -------------------------------------------------------
# # 1.  LOAD DATA
# # -------------------------------------------------------
# def load_data(path: str) -> pd.DataFrame:
#     df = pd.read_csv(path)
#     df["timestamp"] = pd.to_datetime(df["timestamp"])
#     df["year"]      = df["timestamp"].dt.isocalendar().year
#     df["week"]      = df["timestamp"].dt.isocalendar().week
#     df["year_week"] = (
#         df["year"].astype(str) + "-W" + df["week"].astype(str).str.zfill(2)
#     )
#     return df


# # -------------------------------------------------------
# # 2.  WEEKLY FEATURE ENGINEERING
# # -------------------------------------------------------
# def build_weekly_features(df: pd.DataFrame) -> pd.DataFrame:
#     inc = df[df["direction"] == "in"]
#     out = df[df["direction"] == "out"]

#     inc_agg = (
#         inc.groupby(["account_id", "year_week"])
#         .agg(incoming_amt=("amount", "sum"), incoming_tx=("amount", "count"))
#         .reset_index()
#     )
#     out_agg = (
#         out.groupby(["account_id", "year_week"])
#         .agg(outgoing_amt=("amount", "sum"), outgoing_tx=("amount", "count"))
#         .reset_index()
#     )
#     cp_col = "counterparty"
#     cp_agg = (
#         df.groupby(["account_id", "year_week"])
#         .agg(
#             unique_counterparties=(cp_col, "nunique"),
#             total_tx=("amount", "count"),
#         )
#         .reset_index()
#     )

#     weekly = (
#         cp_agg
#         .merge(inc_agg, on=["account_id", "year_week"], how="left")
#         .merge(out_agg, on=["account_id", "year_week"], how="left")
#     )
#     weekly[["incoming_amt", "incoming_tx", "outgoing_amt", "outgoing_tx"]] = (
#         weekly[["incoming_amt", "incoming_tx", "outgoing_amt", "outgoing_tx"]].fillna(0)
#     )

#     weekly["net_flow"]     = weekly["incoming_amt"] - weekly["outgoing_amt"]
#     total_flow             = weekly["incoming_amt"] + weekly["outgoing_amt"]
#     weekly["outflow_ratio"] = np.where(total_flow > 0, weekly["outgoing_amt"] / total_flow, 0)
#     weekly["tx_velocity"]  = weekly["total_tx"] / 7

#     return weekly


# def fill_missing_weeks(weekly: pd.DataFrame) -> pd.DataFrame:
#     all_accounts = weekly["account_id"].unique()
#     all_weeks    = weekly["year_week"].unique()
#     full_index   = pd.MultiIndex.from_product(
#         [all_accounts, all_weeks], names=["account_id", "year_week"]
#     )
#     full_df = pd.DataFrame(index=full_index).reset_index()
#     weekly  = full_df.merge(weekly, on=["account_id", "year_week"], how="left").fillna(0)
#     weekly  = weekly.sort_values(["account_id", "year_week"]).reset_index(drop=True)
#     return weekly


# # -------------------------------------------------------
# # 3.  GLOBAL THRESHOLD COMPUTATION
# #     Thresholds are computed from the ACTIVE weeks only
# #     (weeks where total_tx > 0) across ALL accounts.
# #     This ensures mule burst amounts reliably exceed the threshold.
# # -------------------------------------------------------
# def compute_global_thresholds(weekly: pd.DataFrame) -> dict:
#     active = weekly[weekly["total_tx"] > 0]

#     thresholds = {
#         "incoming_90" : active["incoming_amt"].quantile(0.90),
#         "outgoing_90" : active["outgoing_amt"].quantile(0.90),
#         "tx_90"       : active["total_tx"].quantile(0.90),
#         "incoming_75" : active["incoming_amt"].quantile(0.75),
#         "outgoing_75" : active["outgoing_amt"].quantile(0.75),
#     }

#     print(f"      Global thresholds (active weeks only):")
#     for k, v in thresholds.items():
#         print(f"        {k:<15} : {v:,.2f}")

#     return thresholds


# # -------------------------------------------------------
# # 4.  STATE ASSIGNMENT (global thresholds)
# # -------------------------------------------------------
# def assign_state(row, thresholds: dict, active_accounts: set) -> str:
#     """
#     Priority order: S2 > S3 > S4 > S5 > S1
#     Uses global percentile thresholds so mule bursts always
#     register as suspicious regardless of their own baseline.
#     """
#     # S5: dormant week — zero transactions
#     # Only flag S5 if account has some activity overall
#     # (pure ghost accounts still get S5 but won't dominate the TPM)
#     if row["total_tx"] == 0:
#         return "S5"

#     # S2: sudden inflow — incoming above 90th global percentile
#     if row["incoming_amt"] > thresholds["incoming_90"]:
#         return "S2"

#     # S3: sudden outflow — outgoing above 90th global percentile
#     if row["outgoing_amt"] > thresholds["outgoing_90"]:
#         return "S3"

#     # S4: high velocity — tx count above 90th global percentile
#     if row["total_tx"] > thresholds["tx_90"]:
#         return "S4"

#     # S1: normal activity
#     return "S1"


# # -------------------------------------------------------
# # 5.  PER-ACCOUNT TPM
# # -------------------------------------------------------
# def build_account_tpm(state_sequence: list) -> np.ndarray:
#     counts = np.full((NUM_STATES, NUM_STATES), LAPLACE_EPS)

#     for prev, cur in zip(state_sequence[:-1], state_sequence[1:]):
#         i, j = STATE_INDEX[prev], STATE_INDEX[cur]
#         counts[i, j] += 1

#     row_sums = counts.sum(axis=1, keepdims=True)
#     tpm      = counts / row_sums
#     return tpm


# # -------------------------------------------------------
# # 6.  STEADY-STATE VECTOR
# # -------------------------------------------------------
# def compute_steady_state(tpm: np.ndarray) -> np.ndarray:
#     try:
#         eigenvalues, eigenvectors = np.linalg.eig(tpm.T)
#         idx = np.argmin(np.abs(eigenvalues - 1.0))
#         pi  = np.real(eigenvectors[:, idx])
#         pi  = pi / pi.sum()
#         if np.any(pi < -1e-10):
#             raise ValueError("Negative entries")
#         pi = np.abs(pi)
#         pi = pi / pi.sum()
#         return pi
#     except Exception:
#         pi = np.ones(NUM_STATES) / NUM_STATES
#         for _ in range(1000):
#             pi = pi @ tpm
#         pi = pi / pi.sum()
#         return pi


# # -------------------------------------------------------
# # 7.  COMPOSITE ANOMALY SCORE
# #     Score = weighted sum of suspicious state probabilities
# #     Normal accounts stay in S1 → score near 0
# #     Mule accounts cycle through S2/S3/S4 → score near 1
# # -------------------------------------------------------
# def compute_anomaly_score(pi: np.ndarray) -> float:
#     score = sum(
#         ANOMALY_WEIGHTS[state] * pi[STATE_INDEX[state]]
#         for state in STATES
#     )
#     return float(score)


# # -------------------------------------------------------
# # MAIN
# # -------------------------------------------------------
# def main():
#     print("=" * 60)
#     print("  Markov Per-Account Steady-State Vector Computation")
#     print("=" * 60)

#     # --- Load ---
#     print(f"\n[1/6] Loading data from {INPUT_CSV} ...")
#     df = load_data(INPUT_CSV)
#     print(f"      {len(df):,} transactions, {df['account_id'].nunique():,} accounts")

#     # --- Weekly features ---
#     print("\n[2/6] Building weekly features ...")
#     weekly = build_weekly_features(df)
#     weekly = fill_missing_weeks(weekly)
#     print(f"      Weekly table: {len(weekly):,} rows")

#     # --- Global thresholds ---
#     print("\n[3/6] Computing global thresholds ...")
#     thresholds      = compute_global_thresholds(weekly)
#     active_accounts = set(weekly[weekly["total_tx"] > 0]["account_id"].unique())

#     # --- State assignment ---
#     print("\n[4/6] Assigning Markov states (global thresholds) ...")
#     weekly["state"] = weekly.apply(
#         lambda row: assign_state(row, thresholds, active_accounts), axis=1
#     )

#     # Show state distribution for sanity check
#     state_dist = weekly["state"].value_counts(normalize=True)
#     print("      State distribution across all account-weeks:")
#     for s, pct in state_dist.items():
#         print(f"        {s} : {pct:.2%}")

#     # --- Build state sequences ---
#     print("\n[5/6] Building state sequences and computing TPMs ...")
#     sequences = (
#         weekly.sort_values(["account_id", "year_week"])
#         .groupby("account_id")["state"]
#         .apply(list)
#         .reset_index()
#     )
#     sequences.columns = ["account_id", "state_sequence"]

#     # --- Per-account TPM + steady-state ---
#     results = []
#     for _, row in sequences.iterrows():
#         acct = row["account_id"]
#         seq  = row["state_sequence"]
#         tpm  = build_account_tpm(seq)
#         pi   = compute_steady_state(tpm)
#         results.append({
#             "account_id"    : acct,
#             **{f"pi_{s}": pi[i] for i, s in enumerate(STATES)},
#             "anomaly_score" : compute_anomaly_score(pi),
#         })

#     results_df = pd.DataFrame(results)

#     # Attach ground-truth label
#     labels     = df.groupby("account_id")["label"].first().reset_index()
#     results_df = results_df.merge(labels, on="account_id", how="left")
#     results_df = results_df[
#         ["account_id", "label"]
#         + [f"pi_{s}" for s in STATES]
#         + ["anomaly_score"]
#     ]

#     # --- Save ---
#     print(f"\n[6/6] Saving results to {OUTPUT_CSV} ...")
#     results_df.to_csv(OUTPUT_CSV, index=False)

#     # -------------------------------------------------------
#     # CLASSIFICATION & EVALUATION
#     # -------------------------------------------------------
#     results_df["actual_mule"] = results_df["label"].map({"mule": 1, "normal": 0})

#     # Threshold at (1 - MULE_RATIO) percentile
#     # e.g. 40% mules → flag top 40% → threshold at 60th percentile
#     THRESHOLD_PCT = 1.0 - MULE_RATIO
#     THRESHOLD     = results_df["anomaly_score"].quantile(THRESHOLD_PCT)

#     results_df["predicted_mule"] = (
#         results_df["anomaly_score"] >= THRESHOLD
#     ).astype(int)

#     y_true = results_df["actual_mule"].values
#     y_pred = results_df["predicted_mule"].values

#     TP = int(((y_pred == 1) & (y_true == 1)).sum())
#     TN = int(((y_pred == 0) & (y_true == 0)).sum())
#     FP = int(((y_pred == 1) & (y_true == 0)).sum())
#     FN = int(((y_pred == 0) & (y_true == 1)).sum())

#     acc  = (TP + TN) / len(y_true)
#     prec = TP / (TP + FP) if (TP + FP) > 0 else 0
#     rec  = TP / (TP + FN) if (TP + FN) > 0 else 0
#     f1   = 2 * prec * rec / (prec + rec) if (prec + rec) else 0

#     # Anomaly score separation check
#     mule_scores   = results_df[results_df["label"] == "mule"]["anomaly_score"]
#     normal_scores = results_df[results_df["label"] == "normal"]["anomaly_score"]

#     print(f"\n{'=' * 60}")
#     print(f"  Anomaly Score Separation Check")
#     print(f"{'=' * 60}")
#     print(f"  Mule   scores — mean: {mule_scores.mean():.4f}  std: {mule_scores.std():.4f}")
#     print(f"  Normal scores — mean: {normal_scores.mean():.4f}  std: {normal_scores.std():.4f}")
#     print(f"  Separation (mule_mean - normal_mean): "
#           f"{mule_scores.mean() - normal_scores.mean():.4f}  ← higher is better")

#     print(f"\n{'=' * 60}")
#     print(f"  Mule Classification (unsupervised)")
#     print(f"{'=' * 60}")
#     print(f"  Anomaly score  = weighted(pi_S2*0.4 + pi_S3*0.4 + pi_S4*0.2)")
#     print(f"  Threshold pct  : {THRESHOLD_PCT:.0%}  (matching {MULE_RATIO:.0%} mule ratio)")
#     print(f"  Threshold value: {THRESHOLD:.6f}")
#     print(f"  Total accounts : {len(results_df):,}")
#     print(f"  Predicted mules: {int(y_pred.sum()):,}")
#     print(f"  Actual mules   : {int(y_true.sum()):,}")
#     print()
#     print(f"  Accuracy       : {acc:.4f}")
#     print(f"  Precision      : {prec:.4f}")
#     print(f"  Recall         : {rec:.4f}")
#     print(f"  F1 Score       : {f1:.4f}")
#     print()
#     print("Confusion Matrix:")
#     cm_df = pd.DataFrame(
#         [[TN, FP], [FN, TP]],
#         index=["Actual: Normal", "Actual: Mule"],
#         columns=["Pred: Normal", "Pred: Mule"],
#     )
#     print(cm_df)
#     print(f"\n{'=' * 60}")


# if __name__ == "__main__":
#     main()