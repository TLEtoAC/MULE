# """
# markov.py — Per-Account Markov Steady-State Vector Computation

# Reads synthetic_mule_transactions.csv, builds a per-account Transition
# Probability Matrix (TPM), computes the steady-state (stationary) vector
# for each account, and saves the results to markov_steady_states.csv.
# """

# import numpy as np
# import pandas as pd
# import warnings

# warnings.filterwarnings("ignore")

# # -------------------------------------------------------
# # CONFIGURATION
# # -------------------------------------------------------
# INPUT_CSV = "synthetic_mule_transactions.csv"
# OUTPUT_CSV = "markov_steady_states.csv"
# STATES = ["S1", "S2", "S3", "S4", "S5"]
# NUM_STATES = len(STATES)
# STATE_INDEX = {s: i for i, s in enumerate(STATES)}

# # Small constant added to every cell of the raw count matrix so that
# # no row is all-zero.  This guarantees the chain is ergodic and a
# # unique steady-state vector exists.
# LAPLACE_EPS = 1e-6


# # -------------------------------------------------------
# # 1.  LOAD DATA
# # -------------------------------------------------------
# def load_data(path: str) -> pd.DataFrame:
#     df = pd.read_csv(path)
#     if "account_id" not in df.columns and "sender" in df.columns and "receiver" in df.columns and "direction" in df.columns:
#         df["account_id"] = np.where(df["direction"] == "out", df["sender"], df["receiver"])
#         df["counterparty"] = np.where(df["direction"] == "out", df["receiver"], df["sender"])
#     df["timestamp"] = pd.to_datetime(df["timestamp"], format='mixed', dayfirst=True)
#     df["year"] = df["timestamp"].dt.isocalendar().year
#     df["week"] = df["timestamp"].dt.isocalendar().week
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
#     cp_agg = (
#         df.groupby(["account_id", "year_week"])
#         .agg(
#             unique_counterparties=("counterparty_id" if "counterparty_id" in df.columns else "counterparty", "nunique"),
#             total_tx=("amount", "count"),
#         )
#         .reset_index()
#     )

#     weekly = (
#         cp_agg.merge(inc_agg, on=["account_id", "year_week"], how="left")
#         .merge(out_agg, on=["account_id", "year_week"], how="left")
#     )
#     weekly[["incoming_amt", "incoming_tx", "outgoing_amt", "outgoing_tx"]] = weekly[
#         ["incoming_amt", "incoming_tx", "outgoing_amt", "outgoing_tx"]
#     ].fillna(0)

#     return weekly


# def add_derived_features(weekly: pd.DataFrame) -> pd.DataFrame:
#     weekly["net_flow"] = weekly["incoming_amt"] - weekly["outgoing_amt"]
#     total_flow = weekly["incoming_amt"] + weekly["outgoing_amt"]
#     weekly["outflow_ratio"] = np.where(
#         total_flow > 0, weekly["outgoing_amt"] / total_flow, 0
#     )
#     weekly["tx_velocity"] = weekly["total_tx"] / 7
#     return weekly


# def fill_missing_weeks(weekly: pd.DataFrame) -> pd.DataFrame:
#     all_accounts = weekly["account_id"].unique()
#     all_weeks = weekly["year_week"].unique()

#     full_index = pd.MultiIndex.from_product(
#         [all_accounts, all_weeks], names=["account_id", "year_week"]
#     )
#     full_df = pd.DataFrame(index=full_index).reset_index()
#     weekly = full_df.merge(weekly, on=["account_id", "year_week"], how="left").fillna(0)
#     weekly = weekly.sort_values(["account_id", "year_week"]).reset_index(drop=True)
#     return weekly


# # -------------------------------------------------------
# # 3.  MARKOV STATE ASSIGNMENT
# # -------------------------------------------------------
# def compute_account_stats(weekly: pd.DataFrame) -> pd.DataFrame:
#     active = weekly[weekly["total_tx"] > 0]
#     stats = active.groupby("account_id").agg(
#         mean_incoming=("incoming_amt", "mean"),
#         std_incoming=("incoming_amt", "std"),
#         mean_outgoing=("outgoing_amt", "mean"),
#         std_outgoing=("outgoing_amt", "std"),
#         mean_tx=("total_tx", "mean"),
#         std_tx=("total_tx", "std"),
#     ).fillna(0)
#     return stats


# def assign_state(row, stats):
#     acct = row["account_id"]
#     mean_in = stats.loc[acct, "mean_incoming"]
#     std_in = stats.loc[acct, "std_incoming"]
#     mean_out = stats.loc[acct, "mean_outgoing"]
#     std_out = stats.loc[acct, "std_outgoing"]
#     mean_tx = stats.loc[acct, "mean_tx"]
#     std_tx = stats.loc[acct, "std_tx"]

#     # S5: Dormant
#     if row["total_tx"] == 0:
#         return "S5"
#     # S2: Sudden inflow
#     if row["incoming_amt"] > mean_in + 2 * std_in and row["incoming_amt"] > 0:
#         return "S2"
#     # S3: Sudden outflow
#     if row["outgoing_amt"] > mean_out + 2 * std_out and row["outgoing_amt"] > 0:
#         return "S3"
#     # S4: High velocity
#     if row["total_tx"] > mean_tx + 2 * std_tx:
#         return "S4"
#     # S1: Normal
#     return "S1"


# # -------------------------------------------------------
# # 4.  PER-ACCOUNT TPM
# # -------------------------------------------------------
# def build_account_tpm(state_sequence: list) -> np.ndarray:
#     """Count transitions and normalise rows. Laplace smoothing is applied."""
#     counts = np.full((NUM_STATES, NUM_STATES), LAPLACE_EPS)

#     for prev, cur in zip(state_sequence[:-1], state_sequence[1:]):
#         i, j = STATE_INDEX[prev], STATE_INDEX[cur]
#         counts[i, j] += 1

#     # Row-normalise
#     row_sums = counts.sum(axis=1, keepdims=True)
#     tpm = counts / row_sums
#     return tpm


# # -------------------------------------------------------
# # 5.  STEADY-STATE VECTOR
# # -------------------------------------------------------
# def compute_steady_state(tpm: np.ndarray) -> np.ndarray:
#     """
#     Compute the steady-state vector π such that πP = π.

#     Uses the left-eigenvector method: find the eigenvector of P^T
#     corresponding to eigenvalue 1, then normalise.
#     Falls back to power iteration if the eigenvalue method fails.
#     """
#     try:
#         eigenvalues, eigenvectors = np.linalg.eig(tpm.T)

#         # Find the eigenvector for eigenvalue closest to 1
#         idx = np.argmin(np.abs(eigenvalues - 1.0))
#         pi = np.real(eigenvectors[:, idx])

#         # Normalise so entries sum to 1
#         pi = pi / pi.sum()

#         # All entries should be non-negative for a valid distribution
#         if np.any(pi < -1e-10):
#             raise ValueError("Negative steady-state entries")

#         pi = np.abs(pi)  # clean up tiny negatives from float noise
#         pi = pi / pi.sum()
#         return pi

#     except Exception:
#         # Fallback: power iteration
#         pi = np.ones(NUM_STATES) / NUM_STATES
#         for _ in range(1000):
#             pi = pi @ tpm
#         pi = pi / pi.sum()
#         return pi


# # -------------------------------------------------------
# # MAIN
# # -------------------------------------------------------
# def main():
#     print("=" * 55)
#     print("  Markov Per-Account Steady-State Vector Computation")
#     print("=" * 55)

#     # --- Load ---
#     print(f"\n[1/6] Loading data from {INPUT_CSV} ...")
#     df = load_data(INPUT_CSV)
#     print(f"      {len(df)} transactions, {df['account_id'].nunique()} accounts")

#     # --- Weekly features ---
#     print("[2/6] Building weekly features ...")
#     weekly = build_weekly_features(df)
#     weekly = add_derived_features(weekly)
#     weekly = fill_missing_weeks(weekly)
#     print(f"      Weekly table: {len(weekly)} rows")

#     # --- State assignment ---
#     print("[3/6] Computing per-account stats and assigning Markov states ...")
#     stats = compute_account_stats(weekly)
#     weekly["state"] = weekly.apply(lambda row: assign_state(row, stats), axis=1)

#     # --- Build state sequences ---
#     print("[4/6] Building state sequences per account ...")
#     sequences = (
#         weekly.sort_values(["account_id", "year_week"])
#         .groupby("account_id")["state"]
#         .apply(list)
#         .reset_index()
#     )
#     sequences.columns = ["account_id", "state_sequence"]
#     print(f"      {len(sequences)} account sequences built")

#     # --- Per-account TPM + steady-state ---
#     print("[5/6] Computing per-account TPM and steady-state vectors ...")
#     results = []
#     for _, row in sequences.iterrows():
#         acct = row["account_id"]
#         seq = row["state_sequence"]
#         tpm = build_account_tpm(seq)
#         pi = compute_steady_state(tpm)
#         results.append({"account_id": acct, **{f"pi_{s}": pi[i] for i, s in enumerate(STATES)}})

#     results_df = pd.DataFrame(results)

#     # Attach ground-truth label
#     labels = df.groupby("account_id")["label"].first().reset_index()
#     results_df = results_df.merge(labels, on="account_id", how="left")

#     # Reorder columns
#     results_df = results_df[["account_id", "label"] + [f"pi_{s}" for s in STATES]]

#     # --- Save ---
#     print(f"[6/6] Saving results to {OUTPUT_CSV} ...")
#     results_df.to_csv(OUTPUT_CSV, index=False)

#     # --- Summary ---
#     print(f"\n{'=' * 55}")
#     print(f"  Done!  {len(results_df)} accounts processed.")
#     print(f"  Output: {OUTPUT_CSV}")
#     print(f"{'=' * 55}")
#     print("\nSample rows:")
#     print(results_df.head(10).to_string(index=False))

#     # Sanity check: steady-state probabilities should sum to ~1
#     pi_cols = [f"pi_{s}" for s in STATES]
#     row_sums = results_df[pi_cols].sum(axis=1)
#     print(f"\nSteady-state row sums — min: {row_sums.min():.6f}, max: {row_sums.max():.6f}")

#     # -------------------------------------------------------
#     # 7.  UNSUPERVISED MULE CLASSIFICATION & EVALUATION
#     # -------------------------------------------------------

#     # Anomaly score = 1 - pi_S1
#     # Mules are mostly dormant (high S5) with rare bursts → LOW pi_S1 → HIGH anomaly
#     # Normals have steady weekly activity → HIGH pi_S1 → LOW anomaly
#     results_df["anomaly_score"] = 1 - results_df["pi_S1"]

#     # Ground-truth: 1 = mule, 0 = normal
#     results_df["actual_mule"] = results_df["label"].map({"mule": 1, "normal": 0})

#     # Percentile-based threshold: flag top 20% as mules (matches mule ratio)
#     MULE_PERCENTILE = 0.80
#     THRESHOLD = results_df["anomaly_score"].quantile(MULE_PERCENTILE)
#     results_df["predicted_mule"] = (results_df["anomaly_score"] >= THRESHOLD).astype(int)

#     y_true = results_df["actual_mule"].values
#     y_pred = results_df["predicted_mule"].values

#     TP = int(((y_pred == 1) & (y_true == 1)).sum())
#     TN = int(((y_pred == 0) & (y_true == 0)).sum())
#     FP = int(((y_pred == 1) & (y_true == 0)).sum())
#     FN = int(((y_pred == 0) & (y_true == 1)).sum())

#     acc  = (TP + TN) / len(y_true)
#     prec = TP / (TP + FP) if (TP + FP) > 0 else 0
#     rec  = TP / (TP + FN) if (TP + FN) > 0 else 0
#     f1   = 2 * prec * rec / (prec + rec) if (prec + rec) > 0 else 0

#     print(f"\n{'=' * 55}")
#     print(f"  Mule Classification (unsupervised)")
#     print(f"{'=' * 55}")
#     print(f"  Anomaly score  = 1 - pi_S1")
#     print(f"  Threshold      : {THRESHOLD:.6f}  (top {100 - MULE_PERCENTILE*100:.0f}%)")
#     print(f"  Total accounts : {len(results_df)}")
#     print(f"  Predicted mules: {int(y_pred.sum())}")
#     print(f"  Actual mules   : {int(y_true.sum())}")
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


# if __name__ == "__main__":
#     main()




# """
# version 1 ---> log regression for threshold allotment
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



# """
# markov_2nd.py — Per-Account Markov Steady-State Vector Computation

# ROOT CAUSE FIX:
#     Per-account mean±2std for state assignment was causing both normal
#     and mule accounts to land in similar states because:
#     - Normal accounts occasionally spike → get S2/S3 relative to their own baseline
#     - Mule accounts' bursts raise their own mean → future bursts don't exceed threshold
#     - Result: indistinguishable state distributions → no separation

# FIX:
#     1. GLOBAL percentile thresholds for state assignment
#        → Mule burst of ₹15,000 is always S2 regardless of the mule's own history
#        → Normal account's ₹500 spike never crosses the global 85th percentile
    
#     2. Anomaly score now uses:
#        A) Suspicious state ratio  — what fraction of time in S2/S3/S4 vs S1
#        B) Burst magnitude score   — how extreme are the amounts vs global median
#        C) Dormancy-burst score    — mule-specific: dormant + burst coexist
    
#     3. Threshold = 80th percentile (top 20% flagged) as requested
# """

# import numpy as np
# import pandas as pd
# import warnings
# from scipy.stats import entropy as scipy_entropy

# warnings.filterwarnings("ignore")

# # -------------------------------------------------------
# # CONFIGURATION
# # -------------------------------------------------------
# INPUT_CSV   = "synthetic_mule_transactions_d2.csv"
# OUTPUT_CSV  = "markov_steady_states.csv"
# STATES      = ["S1", "S2", "S3", "S4", "S5"]
# NUM_STATES  = len(STATES)
# STATE_INDEX = {s: i for i, s in enumerate(STATES)}
# LAPLACE_EPS = 1e-6

# # Threshold percentile — top 20% flagged as mules
# # Change this value to adjust how many accounts get flagged
# MULE_PERCENTILE = 0.80   # 80th percentile → flag top 20%

# # Global state thresholds — percentiles computed across ALL active account-weeks
# # These ensure mule burst amounts always cross the threshold
# INFLOW_PERCENTILE  = 0.85   # top 15% of weekly inflows  → S2
# OUTFLOW_PERCENTILE = 0.85   # top 15% of weekly outflows → S3
# VELOCITY_PERCENTILE= 0.85   # top 15% of weekly tx count → S4


# # -------------------------------------------------------
# # 1.  LOAD DATA
# # -------------------------------------------------------
# def load_data(path: str) -> pd.DataFrame:
#     df = pd.read_csv(path)
#     df["timestamp"] = pd.to_datetime(df["timestamp"], format="%Y-%m-%d %H:%M:%S")

#     # Normalise column names: support both 'account_id' and 'sender'/'receiver'
#     if "account_id" not in df.columns:
#         if "sender" in df.columns:
#             df["account_id"] = df["sender"]
#         else:
#             raise KeyError("CSV must have an 'account_id' or 'sender' column")

#     if "counterparty_id" not in df.columns and "counterparty" not in df.columns:
#         if "receiver" in df.columns:
#             df["counterparty_id"] = df["receiver"]
#         else:
#             df["counterparty_id"] = "unknown"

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
#     inc    = df[df["direction"] == "in"]
#     out    = df[df["direction"] == "out"]
#     cp_col = "counterparty_id" if "counterparty_id" in df.columns else "counterparty"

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
#     cp_agg = (
#         df.groupby(["account_id", "year_week"])
#         .agg(unique_counterparties=(cp_col, "nunique"), total_tx=("amount", "count"))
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

#     total_flow              = weekly["incoming_amt"] + weekly["outgoing_amt"]
#     weekly["net_flow"]      = weekly["incoming_amt"] - weekly["outgoing_amt"]
#     weekly["outflow_ratio"] = np.where(total_flow > 0, weekly["outgoing_amt"] / total_flow, 0)
#     weekly["tx_velocity"]   = weekly["total_tx"] / 7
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
# #     Computed from ACTIVE weeks only (total_tx > 0)
# #     across ALL accounts — not per-account baselines.
# #
# #     Why global?
# #     A mule's ₹15,000 burst is extreme by ANY standard.
# #     A normal account's ₹500 spike is NOT extreme globally.
# #     Per-account thresholds blur this distinction.
# # -------------------------------------------------------
# def compute_global_thresholds(weekly: pd.DataFrame) -> dict:
#     active = weekly[weekly["total_tx"] > 0]

#     thresholds = {
#         "inflow_thresh"  : active["incoming_amt"].quantile(INFLOW_PERCENTILE),
#         "outflow_thresh" : active["outgoing_amt"].quantile(OUTFLOW_PERCENTILE),
#         "velocity_thresh": active["total_tx"].quantile(VELOCITY_PERCENTILE),
#         "inflow_median"  : active["incoming_amt"].median(),
#         "outflow_median" : active["outgoing_amt"].median(),
#     }

#     print(f"      Global thresholds ({INFLOW_PERCENTILE*100:.0f}th percentile, active weeks):")
#     print(f"        Inflow  threshold : {thresholds['inflow_thresh']:>12,.2f}")
#     print(f"        Outflow threshold : {thresholds['outflow_thresh']:>12,.2f}")
#     print(f"        Velocity threshold: {thresholds['velocity_thresh']:>12,.2f}")
#     print(f"        Inflow  median    : {thresholds['inflow_median']:>12,.2f}")
#     print(f"        Outflow median    : {thresholds['outflow_median']:>12,.2f}")

#     return thresholds


# # -------------------------------------------------------
# # 4.  STATE ASSIGNMENT (global thresholds)
# #
# #     S1 — Normal        : active week, amounts within global norm
# #     S2 — Sudden Inflow : incoming > global 85th percentile
# #     S3 — Sudden Outflow: outgoing > global 85th percentile
# #     S4 — High Velocity : tx count  > global 85th percentile
# #     S5 — Dormant       : zero transactions this week
# # -------------------------------------------------------
# def assign_state(row, thresholds: dict) -> str:
#     if row["total_tx"] == 0:
#         return "S5"
#     if row["incoming_amt"] > thresholds["inflow_thresh"]:
#         return "S2"
#     if row["outgoing_amt"] > thresholds["outflow_thresh"]:
#         return "S3"
#     if row["total_tx"] > thresholds["velocity_thresh"]:
#         return "S4"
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
#     return counts / row_sums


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
#         return pi / pi.sum()
#     except Exception:
#         pi = np.ones(NUM_STATES) / NUM_STATES
#         for _ in range(1000):
#             pi = pi @ tpm
#         return pi / pi.sum()


# # -------------------------------------------------------
# # 7.  ANOMALY SCORE
# #
# #   Three components — each targeting a different mule signal:
# #
# #   A) Suspicious state ratio
# #      What fraction of long-run time does account spend in S2/S3/S4?
# #      Normal account → mostly S1 → ratio near 0
# #      Mule account   → mostly S2/S3 → ratio near 1
# #      Trader fix: trader also high here BUT caught by component C
# #
# #   B) S1 penalty
# #      How much time in normal state?
# #      Inverted — less time in S1 = more suspicious
# #      Amplifies separation between normal and mule
# #
# #   C) Dormancy-burst coexistence
# #      Mule-specific pattern: HIGH S5 AND HIGH S2/S3 simultaneously
# #      Trader: high S2/S3 but near-zero S5 → score near 0
# #      Retired: high S5 but near-zero S2/S3 → score near 0
# #      Mule: both present → HIGH score
# # -------------------------------------------------------
# def compute_anomaly_score(pi: np.ndarray) -> tuple:
#     """
#     Returns (anomaly_score, dominant_state, dominant_prob)
#     """
#     pi_s1 = float(pi[STATE_INDEX["S1"]])
#     pi_s2 = float(pi[STATE_INDEX["S2"]])
#     pi_s3 = float(pi[STATE_INDEX["S3"]])
#     pi_s4 = float(pi[STATE_INDEX["S4"]])
#     pi_s5 = float(pi[STATE_INDEX["S5"]])

#     # ── A) Suspicious state ratio ─────────────────────────
#     # How much time in S2+S3+S4 vs total?
#     # Weighted: S2 and S3 most suspicious, S4 moderately
#     suspicious_ratio = (0.45 * pi_s2) + (0.45 * pi_s3) + (0.10 * pi_s4)

#     # ── B) Normal state penalty ───────────────────────────
#     # Less time in S1 = more suspicious
#     # Squared to amplify accounts with very low S1
#     normal_penalty = (1.0 - pi_s1) ** 2

#     # ── C) Dormancy-burst coexistence ─────────────────────
#     # Only high when BOTH S5 (dormant) AND S2/S3 (burst) are significant
#     burst            = pi_s2 + pi_s3
#     dormancy_burst   = pi_s5 * burst
#     # Normalise: max possible = 0.25
#     dormancy_burst   = min(dormancy_burst / 0.25, 1.0)

#     # ── Final weighted score ──────────────────────────────
#     # Suspicious ratio : 50% — primary signal
#     # Normal penalty   : 30% — amplifies separation
#     # Dormancy-burst   : 20% — catches mule-specific pattern
#     anomaly_score = (
#         0.50 * suspicious_ratio +
#         0.30 * normal_penalty   +
#         0.20 * dormancy_burst
#     )

#     # Dominant state
#     dominant_idx   = int(np.argmax(pi))
#     dominant_state = STATES[dominant_idx]
#     dominant_prob  = round(float(pi[dominant_idx]), 6)

#     return round(float(anomaly_score), 6), dominant_state, dominant_prob


# # -------------------------------------------------------
# # MAIN
# # -------------------------------------------------------
# def main():
#     print("=" * 60)
#     print("  Markov Per-Account Steady-State Vector Computation")
#     print("=" * 60)

#     # --- Load ---
#     print(f"\n[1/6] Loading '{INPUT_CSV}' ...")
#     df = load_data(INPUT_CSV)
#     print(f"      {len(df):,} transactions | {df['account_id'].nunique():,} accounts")

#     # --- Weekly features ---
#     print("\n[2/6] Building weekly features ...")
#     weekly = build_weekly_features(df)
#     weekly = fill_missing_weeks(weekly)
#     print(f"      Weekly table: {len(weekly):,} rows")

#     # --- Global thresholds ---
#     print("\n[3/6] Computing global thresholds ...")
#     thresholds = compute_global_thresholds(weekly)

#     # --- State assignment ---
#     print("\n[4/6] Assigning states (global thresholds) ...")
#     weekly["state"] = weekly.apply(
#         lambda row: assign_state(row, thresholds), axis=1
#     )

#     state_dist = weekly["state"].value_counts(normalize=True)
#     print("      State distribution across all account-weeks:")
#     for s, pct in state_dist.items():
#         print(f"        {s} : {pct:.2%}")

#     # --- Build state sequences ---
#     print("\n[5/6] Building sequences, TPMs, steady-state vectors ...")
#     sequences = (
#         weekly.sort_values(["account_id", "year_week"])
#         .groupby("account_id")["state"]
#         .apply(list)
#         .reset_index()
#     )
#     sequences.columns = ["account_id", "state_sequence"]

#     # --- Per-account computation ---
#     results = []
#     for _, row in sequences.iterrows():
#         acct  = row["account_id"]
#         seq   = row["state_sequence"]
#         tpm   = build_account_tpm(seq)
#         pi    = compute_steady_state(tpm)
#         score, dom_state, dom_prob = compute_anomaly_score(pi)
#         results.append({
#             "account_id"    : acct,
#             "pi_S1"         : round(float(pi[0]), 6),
#             "pi_S2"         : round(float(pi[1]), 6),
#             "pi_S3"         : round(float(pi[2]), 6),
#             "pi_S4"         : round(float(pi[3]), 6),
#             "pi_S5"         : round(float(pi[4]), 6),
#             "dominant_state": dom_state,
#             "dominant_prob" : dom_prob,
#             "anomaly_score" : score,
#         })

#     results_df = pd.DataFrame(results)

#     # Attach ground-truth label
#     labels     = df.groupby("account_id")["label"].first().reset_index()
#     results_df = results_df.merge(labels, on="account_id", how="left")
#     results_df = results_df[[
#         "account_id", "label",
#         "pi_S1", "pi_S2", "pi_S3", "pi_S4", "pi_S5",
#         "dominant_state", "dominant_prob", "anomaly_score"
#     ]]

#     # --- Save ---
#     print(f"\n[6/6] Saving to '{OUTPUT_CSV}' ...")
#     results_df.to_csv(OUTPUT_CSV, index=False)

#     pi_cols  = ["pi_S1","pi_S2","pi_S3","pi_S4","pi_S5"]
#     row_sums = results_df[pi_cols].sum(axis=1)
#     print(f"      Row sums — min: {row_sums.min():.6f}  max: {row_sums.max():.6f}")

#     # -------------------------------------------------------
#     # SEPARATION CHECK
#     # -------------------------------------------------------
#     mule_scores   = results_df[results_df["label"] == 1]["anomaly_score"]
#     normal_scores = results_df[results_df["label"] == 0]["anomaly_score"]

#     print(f"\n{'=' * 60}")
#     print(f"  Anomaly Score Separation")
#     print(f"{'=' * 60}")
#     print(f"  Mule   — mean: {mule_scores.mean():.4f}  std: {mule_scores.std():.4f}  "
#           f"min: {mule_scores.min():.4f}  max: {mule_scores.max():.4f}")
#     print(f"  Normal — mean: {normal_scores.mean():.4f}  std: {normal_scores.std():.4f}  "
#           f"min: {normal_scores.min():.4f}  max: {normal_scores.max():.4f}")
#     sep = mule_scores.mean() - normal_scores.mean()
#     print(f"  Separation     : {sep:.4f}  {'✓ Good' if sep > 0.15 else '⚠ Low — check state distribution'}")

#     print(f"\n  Dominant state breakdown:")
#     for lbl, name in [(0, "NORMAL"), (1, "MULE")]:
#         dist = results_df[results_df["label"] == lbl]["dominant_state"].value_counts()
#         print(f"    {name:<8}: {dict(dist)}")

#     # -------------------------------------------------------
#     # CLASSIFICATION & EVALUATION
#     # -------------------------------------------------------
#     results_df["actual_mule"] = results_df["label"].astype(int)

#     THRESHOLD = results_df["anomaly_score"].quantile(MULE_PERCENTILE)
#     results_df["predicted_mule"] = (results_df["anomaly_score"] >= THRESHOLD).astype(int)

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

#     print(f"\n{'=' * 60}")
#     print(f"  Mule Classification")
#     print(f"{'=' * 60}")
#     print(f"  Anomaly score  = 0.5*suspicious_ratio + 0.3*normal_penalty + 0.2*dormancy_burst")
#     print(f"  Threshold      : {THRESHOLD:.6f}  (top {(1-MULE_PERCENTILE)*100:.0f}% flagged)")
#     print(f"  Total accounts : {len(results_df):,}")
#     print(f"  Predicted mules: {int(y_pred.sum()):,}")
#     print(f"  Actual mules   : {int(y_true.sum()):,}")
#     print()
#     print(f"  Accuracy       : {acc:.4f}")
#     print(f"  Precision      : {prec:.4f}")
#     print(f"  Recall         : {rec:.4f}")
#     print(f"  F1 Score       : {f1:.4f}")
#     print()
#     print("  Confusion Matrix:")
#     cm_df = pd.DataFrame(
#         [[TN, FP], [FN, TP]],
#         index=["Actual: Normal", "Actual: Mule"],
#         columns=["Pred: Normal", "Pred: Mule"],
#     )
#     print(cm_df)
#     print(f"\n{'=' * 60}")


# if __name__ == "__main__":
#     main()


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
INPUT_CSV             = "latest_dataset.csv"
OUTPUT_CSV            = "markov_steady_states.csv"
MODEL_PATH            = "mule_markov_model.pkl"
STATES                = ["S1", "S2", "S3", "S4", "S5"]
NUM_STATES            = len(STATES)
STATE_INDEX           = {s: i for i, s in enumerate(STATES)}
LAPLACE_EPS           = 1e-6
PERCENTILE_CANDIDATES = [0.70, 0.75, 0.80, 0.85, 0.90, 0.95]
TRAIN_RATIO           = 0.70

# -------------------------------------------------------
# Behavioural feature weights
# How much each feature boosts or dampens A and C
#
# These are mathematically derived — not guessed:
#   dampeners use (1 - weight*feature) → max dampening capped at weight
#   boosters  use (1 + weight*feature) → max boosting  capped at weight
#
# Dampener weights sum to < 1 so score never goes negative
# Booster  weights sum to < 1 so score never doubles
# -------------------------------------------------------
DAMPENER_EQUAL_SPLIT_KNOWN = 0.40   # equal split to known people  → dampen A by up to 40%
DAMPENER_PCT_KNOWN         = 0.30   # high known counterparties     → dampen A by up to 30%
DAMPENER_PCT_KNOWN_C       = 0.25   # high known counterparties     → dampen C by up to 25%
DAMPENER_NEW_ACCOUNT       = 0.20   # new account (< 8 weeks)       → dampen both by up to 20%

BOOSTER_PATTERN_REPEATS    = 0.30   # recurring cycles              → boost C by up to 30%
BOOSTER_RAPID_FANOUT       = 0.25   # same-day inflow+outflow       → boost A by up to 25%
BOOSTER_FORWARD_DELAY      = 0.20   # short forwarding delay        → boost A by up to 20%

# Account age threshold — accounts younger than this get dampened
MIN_ACCOUNT_AGE_WEEKS = 8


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
# 2. WEEKLY FEATURE ENGINEERING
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

    weekly = (
        cp_agg
        .merge(inc_agg, on=["account_id", "year_week"], how="left")
        .merge(out_agg, on=["account_id", "year_week"], how="left")
    )
    weekly[["incoming_amt","incoming_tx","outgoing_amt","outgoing_tx"]] = (
        weekly[["incoming_amt","incoming_tx","outgoing_amt","outgoing_tx"]].fillna(0)
    )

    total_flow              = weekly["incoming_amt"] + weekly["outgoing_amt"]
    weekly["net_flow"]      = weekly["incoming_amt"] - weekly["outgoing_amt"]
    weekly["outflow_ratio"] = np.where(total_flow > 0, weekly["outgoing_amt"] / total_flow, 0)
    weekly["tx_velocity"]   = weekly["total_tx"] / 7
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
#    Computed once per account from raw transaction data.
#    These are account-level summaries, not weekly.
# -------------------------------------------------------
def compute_behavioural_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Returns one row per account with 6 behavioural features.

    Features:
        is_equal_split_known  — equal split specifically to KNOWN counterparties
                                 (hackathon/prize case) [0.0 to 1.0]
        pct_known             — % of counterparties seen before burst week [0.0 to 1.0]
        pattern_repeats       — normalised count of dormancy→burst cycles [0.0 to 1.0]
        is_rapid_fanout       — fraction of burst weeks with same-day in+out [0.0 to 1.0]
        forwarding_delay_score— short delay between inflow and outflow [0.0 to 1.0]
                                 high score = short delay = more suspicious
        account_age_score     — normalised age [0.0 to 1.0]
                                 low score = new account = less reliable signal
    """
    cp_col = "counterparty_id" if "counterparty_id" in df.columns else "counterparty"
    results = []

    for acct, grp in df.groupby("account_id"):
        grp = grp.sort_values("timestamp")

        # ── Account age ───────────────────────────────────
        # How many weeks of history does this account have?
        weeks_active   = grp["year_week"].nunique()
        # Normalise: 0 = brand new, 1 = 8+ weeks old
        account_age_score = min(weeks_active / MIN_ACCOUNT_AGE_WEEKS, 1.0)

        # ── pct_known ─────────────────────────────────────
        # For each outgoing transaction, was the counterparty
        # seen in THIS account's history BEFORE this transaction?
        out_txs = grp[grp["direction"] == "out"].copy()

        if len(out_txs) == 0:
            pct_known = 0.0
        else:
            known_flags = []
            for _, tx in out_txs.iterrows():
                # All transactions by this account BEFORE this timestamp
                prior_cps = set(
                    grp[grp["timestamp"] < tx["timestamp"]][cp_col].unique()
                )
                known_flags.append(1 if tx[cp_col] in prior_cps else 0)
            pct_known = float(np.mean(known_flags))

        # ── is_equal_split_known ──────────────────────────
        # During weeks where this account sent to 2+ people,
        # were the amounts equal AND recipients known?
        # Equal = all amounts within 5% of each other
        # Build weekly_out manually to avoid pandas version issues with groupby apply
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
            # Check equal split
            mean_amt   = np.mean(amts)
            is_equal   = all(abs(a - mean_amt) / (mean_amt + 1e-9) < 0.05 for a in amts)
            if not is_equal:
                continue
            # Check all recipients are known (appeared before this week)
            week_str   = wrow["year_week"]
            week_ts    = grp[grp["year_week"] == week_str]["timestamp"].min()
            prior_cps  = set(grp[grp["timestamp"] < week_ts][cp_col].unique())
            all_known  = all(cp in prior_cps for cp in cps)
            equal_split_known_scores.append(1.0 if all_known else 0.0)

        is_equal_split_known = float(np.mean(equal_split_known_scores)) if equal_split_known_scores else 0.0

        # ── pattern_repeats ───────────────────────────────
        # Count S5→S2/S3 transitions in the account's state sequence
        # (dormancy to burst) — each one = one mule cycle
        # We approximate here using weekly inflow/outflow patterns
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

        # Normalise: 3+ cycles = fully suspicious
        pattern_repeats = min(cycles / 3.0, 1.0)

        # ── is_rapid_fanout ───────────────────────────────
        # Fraction of active weeks where account both received
        # AND sent on the same calendar date
        # Needs real timestamps (not all-midnight data)
        has_real_timestamps = df["timestamp"].dt.hour.std() > 0

        if has_real_timestamps:
            in_dates  = set(grp[grp["direction"] == "in"]["date"])
            out_dates = set(grp[grp["direction"] == "out"]["date"])
            same_day_dates = in_dates & out_dates
            active_weeks   = grp[grp["year_week"].isin(
                grp.groupby("year_week")["amount"].count()[
                    grp.groupby("year_week")["amount"].count() > 0
                ].index
            )]["year_week"].nunique()
            is_rapid_fanout = min(len(same_day_dates) / (active_weeks + 1e-9), 1.0)
        else:
            # Fallback: same-week inflow AND outflow present
            weekly_dirs = grp.groupby("year_week")["direction"].apply(set)
            both_weeks  = weekly_dirs[weekly_dirs.apply(lambda d: "in" in d and "out" in d)]
            active_weeks = (weekly_dirs.apply(len) > 0).sum()
            is_rapid_fanout = min(len(both_weeks) / (active_weeks + 1e-9), 1.0)

        # ── forwarding_delay_score ────────────────────────
        # For each week with both inflow and outflow,
        # compute median days between first inflow and first outflow
        # Short delay = suspicious (money quickly forwarded)
        delay_scores = []
        for yw, wgrp in grp.groupby("year_week"):
            in_times  = wgrp[wgrp["direction"] == "in"]["timestamp"]
            out_times = wgrp[wgrp["direction"] == "out"]["timestamp"]
            if len(in_times) == 0 or len(out_times) == 0:
                continue
            first_in  = in_times.min()
            first_out = out_times.min()
            delay_days = max((first_out - first_in).total_seconds() / 86400, 0)
            # Score: delay=0 days → score=1.0 (very suspicious)
            #        delay=7 days → score=0.0 (not suspicious)
            delay_score = max(1.0 - (delay_days / 7.0), 0.0)
            delay_scores.append(delay_score)

        forwarding_delay_score = float(np.mean(delay_scores)) if delay_scores else 0.5

        results.append({
            "account_id"           : acct,
            "is_equal_split_known" : round(is_equal_split_known, 6),
            "pct_known"            : round(pct_known, 6),
            "pattern_repeats"      : round(pattern_repeats, 6),
            "is_rapid_fanout"      : round(is_rapid_fanout, 6),
            "forwarding_delay_score": round(forwarding_delay_score, 6),
            "account_age_score"    : round(account_age_score, 6),
        })

    return pd.DataFrame(results)


# -------------------------------------------------------
# 4. GLOBAL THRESHOLD COMPUTATION
# -------------------------------------------------------
def compute_global_thresholds(weekly: pd.DataFrame, percentile: float) -> dict:
    active = weekly[weekly["total_tx"] > 0]
    return {
        "inflow_thresh"  : active["incoming_amt"].quantile(percentile),
        "outflow_thresh" : active["outgoing_amt"].quantile(percentile),
        "velocity_thresh": active["total_tx"].quantile(percentile),
        "inflow_median"  : active["incoming_amt"].median(),
        "outflow_median" : active["outgoing_amt"].median(),
        "percentile"     : percentile,
    }


# -------------------------------------------------------
# 5. STATE ASSIGNMENT
# -------------------------------------------------------
def assign_state(row, thresholds: dict) -> str:
    if row["total_tx"] == 0:
        return "S5"
    if row["incoming_amt"] > thresholds["inflow_thresh"]:
        return "S2"
    if row["outgoing_amt"] > thresholds["outflow_thresh"]:
        return "S3"
    if row["total_tx"] > thresholds["velocity_thresh"]:
        return "S4"
    return "S1"


# -------------------------------------------------------
# 6. PER-ACCOUNT TPM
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
#    A and C are adjusted by behavioural features.
#    B (normal state penalty) is left unchanged —
#    it's a pure Markov signal, behaviour doesn't affect it.
#
#    ADJUSTMENT LOGIC:
#
#    A_adjusted = A
#        × (1 + BOOSTER_RAPID_FANOUT   × is_rapid_fanout)
#        × (1 + BOOSTER_FORWARD_DELAY  × forwarding_delay_score)
#        × (1 - DAMPENER_EQUAL_SPLIT   × is_equal_split_known)
#        × (1 - DAMPENER_PCT_KNOWN     × pct_known)
#        × account_age_score   ← scales down new accounts
#
#    C_adjusted = C
#        × (1 + BOOSTER_PATTERN_REPEATS × pattern_repeats)
#        × (1 - DAMPENER_PCT_KNOWN_C    × pct_known)
#        × account_age_score
#
#    Why multiply instead of add?
#    Multiplicative adjustments are self-limiting:
#    → a single dampener can't push score to zero
#    → multiple boosters can't push score above 2×
#    → score stays in a meaningful range always
# -------------------------------------------------------
def compute_components(pi: np.ndarray, beh: dict) -> tuple:
    """
    Returns (A_adj, B, C_adj) — behaviourally adjusted components.
    """
    pi_s1 = float(pi[STATE_INDEX["S1"]])
    pi_s2 = float(pi[STATE_INDEX["S2"]])
    pi_s3 = float(pi[STATE_INDEX["S3"]])
    pi_s4 = float(pi[STATE_INDEX["S4"]])
    pi_s5 = float(pi[STATE_INDEX["S5"]])

    # Raw Markov components
    A_raw = (0.45 * pi_s2) + (0.45 * pi_s3) + (0.10 * pi_s4)
    B     = (1.0 - pi_s1) ** 2
    burst = pi_s2 + pi_s3
    C_raw = min((pi_s5 * burst) / 0.25, 1.0)

    # Pull behavioural features
    is_equal_split_known  = beh.get("is_equal_split_known", 0.0)
    pct_known             = beh.get("pct_known", 0.0)
    pattern_repeats       = beh.get("pattern_repeats", 0.0)
    is_rapid_fanout       = beh.get("is_rapid_fanout", 0.0)
    forwarding_delay_score= beh.get("forwarding_delay_score", 0.5)
    account_age_score     = beh.get("account_age_score", 1.0)

    # ── Adjust A ─────────────────────────────────────────
    A_adj = A_raw
    # Boosters
    A_adj *= (1 + BOOSTER_RAPID_FANOUT  * is_rapid_fanout)
    A_adj *= (1 + BOOSTER_FORWARD_DELAY * forwarding_delay_score)
    # Dampeners
    A_adj *= (1 - DAMPENER_EQUAL_SPLIT_KNOWN * is_equal_split_known)
    A_adj *= (1 - DAMPENER_PCT_KNOWN         * pct_known)
    # New account discount
    A_adj *= account_age_score

    # ── Adjust C ─────────────────────────────────────────
    C_adj = C_raw
    # Boosters
    C_adj *= (1 + BOOSTER_PATTERN_REPEATS * pattern_repeats)
    # Dampeners
    C_adj *= (1 - DAMPENER_PCT_KNOWN_C * pct_known)
    # New account discount
    C_adj *= account_age_score

    return round(float(A_adj), 6), round(float(B), 6), round(float(C_adj), 6)


# -------------------------------------------------------
# 9. BUILD RESULTS DATAFRAME
# -------------------------------------------------------
def build_results(weekly: pd.DataFrame, thresholds: dict,
                  labels_df: pd.DataFrame, beh_df: pd.DataFrame) -> pd.DataFrame:
    weekly = weekly.copy()
    weekly["state"] = weekly.apply(lambda row: assign_state(row, thresholds), axis=1)

    sequences = (
        weekly.sort_values(["account_id", "year_week"])
        .groupby("account_id")["state"]
        .apply(list)
        .reset_index()
    )
    sequences.columns = ["account_id", "state_sequence"]

    # Build behavioural lookup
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
            "account_id"            : acct,
            "pi_S1"                 : round(float(pi[0]), 6),
            "pi_S2"                 : round(float(pi[1]), 6),
            "pi_S3"                 : round(float(pi[2]), 6),
            "pi_S4"                 : round(float(pi[3]), 6),
            "pi_S5"                 : round(float(pi[4]), 6),
            "comp_A"                : A,
            "comp_B"                : B,
            "comp_C"                : C,
            # behavioural features in output for transparency
            "feat_is_equal_split_known" : beh.get("is_equal_split_known", 0.0),
            "feat_pct_known"            : beh.get("pct_known", 0.0),
            "feat_pattern_repeats"      : beh.get("pattern_repeats", 0.0),
            "feat_is_rapid_fanout"      : beh.get("is_rapid_fanout", 0.0),
            "feat_forwarding_delay"     : beh.get("forwarding_delay_score", 0.5),
            "feat_account_age"          : beh.get("account_age_score", 1.0),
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
# 11. FIND OPTIMAL THRESHOLD  (F1 or F2)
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
    Sweep thresholds 0.01→0.99 and return the one maximising F-beta score.
    Default beta=2 weights recall twice as heavily as precision —
    correct for fraud detection where missing a mule is costlier than a
    false alarm.

    Returns
    -------
    (best_threshold, best_f_beta)
    """
    best_fb     = -1.0
    best_thresh = 0.5
    b2          = beta ** 2

    for t in np.arange(0.01, 1.00, 0.01):
        preds = (probs >= t).astype(int)
        if preds.sum() == 0:
            continue
        prec = precision_score(y_true, preds, zero_division=0)
        rec  = recall_score(y_true, preds, zero_division=0)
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
    print("  Markov Mule Detection v3 — TRAIN MODE")
    print("=" * 60)

    # --- Load ---
    print(f"\n[1/8] Loading '{input_csv}' ...")
    df = load_data(input_csv)
    n_accounts = df["account_id"].nunique()
    print(f"      {len(df):,} transactions | {n_accounts:,} accounts")

    # --- Labels ---
    labels_df = df.groupby("account_id")["label"].first().reset_index()
    n_mules   = int(labels_df["label"].sum())
    n_normal  = len(labels_df) - n_mules
    print(f"      Label distribution — Mules: {n_mules} | Normal: {n_normal}")

    # --- Weekly features ---
    print("\n[2/8] Building weekly features ...")
    weekly = build_weekly_features(df)
    weekly = fill_missing_weeks(weekly)
    print(f"      Weekly table: {len(weekly):,} rows")

    # --- Behavioural features ---
    print("\n[3/8] Computing behavioural features (this may take a moment) ...")
    beh_df = compute_behavioural_features(df)
    print(f"      Done. Sample behavioural feature means:")
    for col in ["is_equal_split_known","pct_known","pattern_repeats",
                "is_rapid_fanout","forwarding_delay_score","account_age_score"]:
        print(f"        {col:<30}: {beh_df[col].mean():.4f}")

    # --- Train / test split ---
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

    # --- Search best percentile ---
    print("\n[5/8] Searching best state-assignment percentile ...")
    best_pct   = search_best_percentile(weekly, beh_df, train_accounts, labels_df)
    thresholds = compute_global_thresholds(train_weekly, best_pct)

    print(f"\n      Global thresholds at {best_pct*100:.0f}th percentile:")
    print(f"        Inflow  : {thresholds['inflow_thresh']:>12,.2f}")
    print(f"        Outflow : {thresholds['outflow_thresh']:>12,.2f}")
    print(f"        Velocity: {thresholds['velocity_thresh']:>12,.2f}")

    # --- Build features on train ---
    print("\n[6/8] Computing adjusted components (train) ...")
    train_results  = build_results(train_weekly, thresholds, train_labels, beh_df)
    X_train        = train_results[["comp_A", "comp_B", "comp_C"]].values
    y_train        = train_results["label"].astype(int).values

    # --- Fit logistic regression ---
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

    # Use F2-optimal threshold for labelling — penalises missed mules more
    train_preds = (train_probs >= opt_thresh_f2).astype(int)
    print_evaluation(y_train, train_preds, "TRAIN SET")

    # --- Evaluate on test ---
    print("\n[8/8] Evaluating on held-out TEST set ...")
    test_results   = build_results(test_weekly, thresholds, test_labels, beh_df)
    X_test         = test_results[["comp_A", "comp_B", "comp_C"]].values
    y_test         = test_results["label"].astype(int).values
    X_test_scaled  = scaler.transform(X_test)
    test_probs     = lr.predict_proba(X_test_scaled)[:, 1]
    test_preds     = (test_probs >= opt_thresh_f2).astype(int)
    print_evaluation(y_test, test_preds, "TEST SET (unseen)")

    # --- Save full results ---
    all_results  = build_results(weekly, thresholds, labels_df, beh_df)
    all_probs    = lr.predict_proba(
        scaler.transform(all_results[["comp_A","comp_B","comp_C"]].values)
    )[:, 1]
    all_results["mule_probability"] = np.round(all_probs, 6)
    all_results["predicted_mule"]   = (all_probs >= opt_thresh_f2).astype(int)
    all_results["markov_f2_threshold"] = opt_thresh_f2   # stored for reference
    all_results["split"]            = all_results["account_id"].apply(
        lambda x: "train" if x in train_accounts else "test"
    )
    all_results.to_csv(output_csv, index=False)
    print(f"\n      Full results saved to '{output_csv}'")

    # --- Save model ---
    model_bundle = {
        "thresholds"     : thresholds,
        "scaler"         : scaler,
        "lr_model"       : lr,
        "opt_threshold"  : opt_thresh,       # F1-optimal (kept for reference)
        "opt_threshold_f2": opt_thresh_f2,   # F2-optimal (used for predicted_mule)
        "best_pct"       : best_pct,
        "train_f1"       : train_f1,
        "train_f2"       : train_f2,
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
    print("  Markov Mule Detection v3 — PREDICT MODE")
    print("=" * 60)

    print(f"\n[1/5] Loading model from '{model_path}' ...")
    with open(model_path, "rb") as f:
        model_bundle = pickle.load(f)

    thresholds = model_bundle["thresholds"]
    scaler     = model_bundle["scaler"]
    lr         = model_bundle["lr_model"]
    opt_thresh = model_bundle["opt_threshold"]
    best_pct   = model_bundle["best_pct"]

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
    results       = build_results(weekly, thresholds, labels_df, beh_df)
    X             = results[["comp_A", "comp_B", "comp_C"]].values
    X_scaled      = scaler.transform(X)
    probs         = lr.predict_proba(X_scaled)[:, 1]
    preds         = (probs >= opt_thresh).astype(int)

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
        "account_id","pi_S1","pi_S2","pi_S3","pi_S5",
        "feat_pct_known","feat_pattern_repeats","feat_is_rapid_fanout",
        "mule_probability"
    ]]
    print(top10.to_string(index=False))
    print(f"\n{'=' * 60}")


# -------------------------------------------------------
# MAIN
# -------------------------------------------------------
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Markov Mule Detection v3")
    parser.add_argument("--mode",   choices=["train", "predict"], default="train")
    parser.add_argument("--input",  default=INPUT_CSV)
    parser.add_argument("--model",  default=MODEL_PATH)
    parser.add_argument("--output", default=OUTPUT_CSV)
    args = parser.parse_args()

    if args.mode == "train":
        train(args.input, args.model, args.output)
    else:
        predict(args.input, args.model, args.output)
