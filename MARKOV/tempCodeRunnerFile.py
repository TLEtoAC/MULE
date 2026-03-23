# -------------------------------------------------------
# 6.  COMPOSITE ANOMALY SCORE
#
#   Three components:
#
#   A) Dominance score
#      Checks whether one state clearly dominates.
#      A trader consistently in S2 gets LOW score (healthy dominance).
#      A mule with no clear dominant state gets HIGH score.
#
#   B) Entropy score
#      Measures how spread the steady state is across all 5 states.
#      Concentrated in one state → low entropy → normal behaviour.
#      Spread across many states → high entropy → erratic → mule.
#
#   C) Dormancy-burst score
#      Flags the specific mule pattern of mixing dormancy (S5)
#      with burst activity (S2/S3). A retired person has high S5
#      but low S2/S3. A trader has high S2/S3 but near-zero S5.
#      Only a MULE has both simultaneously.
# -------------------------------------------------------
def compute_anomaly_score(pi: np.ndarray) -> tuple:
    """
    Returns (anomaly_score, dominant_state, dominant_prob)
    """
    # ── A) Dominance score ────────────────────────────────
    dominant_idx   = int(np.argmax(pi))
    dominant_prob  = float(pi[dominant_idx])
    dominant_state = STATES[dominant_idx]

    if dominant_state == "S1" and dominant_prob > 0.50:
        # Clearly normal — stays in S1 most of the time
        dominance_score = 0.0
    elif dominant_state in ["S2", "S3"] and dominant_prob > 0.55:
        # Consistently in burst state — likely a trader/business, not a mule
        # Low score because the behaviour is CONSISTENT not erratic
        dominance_score = 0.2
    elif dominant_state == "S5" and dominant_prob > 0.55:
        # Mostly dormant — retired person or inactive account, not a mule
        dominance_score = 0.1
    else:
        # No clear dominant state — erratic behaviour → suspicious
        dominance_score = 0.6

    # ── B) Entropy score ──────────────────────────────────
    # High entropy = spread across many states = mule-like erratic behaviour
    # Max entropy for 5 states = log(5) = 1.6094
    pi_safe      = np.clip(pi, 1e-10, 1.0)
    raw_entropy  = float(scipy_entropy(pi_safe))
    entropy_score = raw_entropy / np.log(5)   # normalise to 0-1

    # ── C) Dormancy-burst coexistence score ───────────────
    # Mule pattern: HIGH S5 AND HIGH S2/S3 at the same time
    # Normal patterns have one OR the other, never both
    dormancy     = float(pi[STATE_INDEX["S5"]])
    burst        = float(pi[STATE_INDEX["S2"]] + pi[STATE_INDEX["S3"]])
    db_raw       = dormancy * burst
    # Max possible value of dormancy*burst is 0.25 (when each = 0.5)
    dormancy_burst_score = min(db_raw / 0.25, 1.0)

    # ── Final weighted composite ──────────────────────────
    # Dominance : 30% — is behaviour erratic?
    # Entropy   : 40% — is it spread across states?
    # Dorm-burst: 30% — does it mix sleep with bursts?
    anomaly_score = (
        0.30 * dominance_score      +
        0.40 * entropy_score        +
        0.30 * dormancy_burst_score
    )

    return round(anomaly_score, 6), dominant_state, round(dominant_prob, 6)


# -------------------------------------------------------
# MAIN
# -------------------------------------------------------
def main():
    print("=" * 60)
    print("  Markov Per-Account Steady-State Vector Computation")
    print("=" * 60)

    # --- Load ---
    print(f"\n[1/6] Loading data from '{INPUT_CSV}' ...")
    df = load_data(INPUT_CSV)
    print(f"      {len(df):,} transactions | {df['account_id'].nunique():,} accounts")

    # --- Weekly features ---
    print("\n[2/6] Building weekly features ...")
    weekly = build_weekly_features(df)
    weekly = add_derived_features(weekly)
    weekly = fill_missing_weeks(weekly)
    print(f"      Weekly table: {len(weekly):,} rows")

    # --- State assignment ---
    print("\n[3/6] Computing per-account stats and assigning Markov states ...")
    stats          = compute_account_stats(weekly)
    weekly["state"] = weekly.apply(lambda row: assign_state(row, stats), axis=1)

    # State distribution sanity check
    state_dist = weekly["state"].value_counts(normalize=True)
    print("      State distribution across all account-weeks:")
    for s, pct in state_dist.items():
        print(f"        {s} : {pct:.2%}")

    # --- Build state sequences ---
    print("\n[4/6] Building state sequences per account ...")
    sequences = (
        weekly.sort_values(["account_id", "year_week"])
        .groupby("account_id")["state"]
        .apply(list)
        .reset_index()
    )
    sequences.columns = ["account_id", "state_sequence"]
    print(f"      {len(sequences):,} account sequences built")

    # --- Per-account TPM + steady-state + anomaly score ---
    print("\n[5/6] Computing TPMs, steady-state vectors and anomaly scores ...")
    results = []
    for _, row in sequences.iterrows():
        acct  = row["account_id"]
        seq   = row["state_sequence"]
        tpm   = build_account_tpm(seq)
        pi    = compute_steady_state(tpm)
        score, dom_state, dom_prob = compute_anomaly_score(pi)

        results.append({
            "account_id"    : acct,
            "pi_S1"         : round(float(pi[0]), 6),
            "pi_S2"         : round(float(pi[1]), 6),
            "pi_S3"         : round(float(pi[2]), 6),
            "pi_S4"         : round(float(pi[3]), 6),
            "pi_S5"         : round(float(pi[4]), 6),
            "dominant_state": dom_state,
            "dominant_prob" : dom_prob,
            "anomaly_score" : score,
        })

    results_df = pd.DataFrame(results)

    # Attach ground-truth label
    labels     = df.groupby("account_id")["label"].first().reset_index()
    results_df = results_df.merge(labels, on="account_id", how="left")

    # Reorder columns
    results_df = results_df[[
        "account_id", "label",
        "pi_S1", "pi_S2", "pi_S3", "pi_S4", "pi_S5",
        "dominant_state", "dominant_prob",
        "anomaly_score"
    ]]

    # --- Save ---
    print(f"\n[6/6] Saving results to '{OUTPUT_CSV}' ...")
    results_df.to_csv(OUTPUT_CSV, index=False)

    # Sanity check
    pi_cols  = ["pi_S1", "pi_S2", "pi_S3", "pi_S4", "pi_S5"]
    row_sums = results_df[pi_cols].sum(axis=1)
    print(f"      Steady-state row sums — min: {row_sums.min():.6f}  max: {row_sums.max():.6f}")

    # -------------------------------------------------------
    # ANOMALY SCORE SEPARATION CHECK
    # -------------------------------------------------------
    mule_scores   = results_df[results_df["label"] == "mule"]["anomaly_score"]
    normal_scores = results_df[results_df["label"] == "normal"]["anomaly_score"]

    print(f"\n{'=' * 60}")
    print(f"  Anomaly Score Separation Check")
    print(f"{'=' * 60}")
    print(f"  Mule   — mean: {mule_scores.mean():.4f}  std: {mule_scores.std():.4f}  "
          f"min: {mule_scores.min():.4f}  max: {mule_scores.max():.4f}")
    print(f"  Normal — mean: {normal_scores.mean():.4f}  std: {normal_scores.std():.4f}  "
          f"min: {normal_scores.min():.4f}  max: {normal_scores.max():.4f}")
    print(f"  Separation : {mule_scores.mean() - normal_scores.mean():.4f}  ← higher is better")

    # Dominant state distribution per label
    print(f"\n  Dominant state breakdown:")
    for label in ["normal", "mule"]:
        dist = results_df[results_df["label"] == label]["dominant_state"].value_counts()
        print(f"    {label.upper():<8}: {dict(dist)}")

    # -------------------------------------------------------
    # CLASSIFICATION & EVALUATION
    # -------------------------------------------------------
    results_df["actual_mule"] = results_df["label"].map({"mule": 1, "normal": 0})

    # Threshold: flag top MULE_RATIO fraction as mules
    THRESHOLD_PCT = 1.0 - MULE_RATIO
    THRESHOLD     = results_df["anomaly_score"].quantile(THRESHOLD_PCT)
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
    f1   = 2 * prec * rec / (prec + rec) if (prec + rec) else 0

    print(f"\n{'=' * 60}")
    print(f"  Mule Classification (unsupervised)")
    print(f"{'=' * 60}")
    print(f"  Anomaly score  = 0.3*dominance + 0.4*entropy + 0.3*dormancy_burst")
    print(f"  Threshold pct  : {THRESHOLD_PCT:.0%}  (top {MULE_RATIO*100:.0f}% flagged)")
    print(f"  Threshold value: {THRESHOLD:.6f}")
    print(f"  Total accounts : {len(results_df):,}")
    print(f"  Predicted mules: {int(y_pred.sum()):,}")
    print(f"  Actual mules   : {int(y_true.sum()):,}")
    print()
    print(f"  Accuracy       : {acc:.4f}")
    print(f"  Precision      : {prec:.4f}")
    print(f"  Recall         : {rec:.4f}")
    print(f"  F1 Score       : {f1:.4f}")
    print()
    print("  Confusion Matrix:")
    cm_df = pd.DataFrame(
        [[TN, FP], [FN, TP]],
        index=["Actual: Normal", "Actual: Mule"],
        columns=["Pred: Normal", "Pred: Mule"],
    )
    print(cm_df)
    print(f"\n{'=' * 60}")


if __name__ == "__main__":
    main()