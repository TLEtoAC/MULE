import pandas as pd
from sklearn.metrics import (
    classification_report, confusion_matrix,
    roc_auc_score, average_precision_score
)

# Load pipeline output
df = pd.read_csv("results/confirmed_mule_chains.csv")

# Ground truth: chain is a mule if it has at least 1 mule node
df["true_label"] = (df["gt_mule_nodes"] > 0).astype(int)
df["pred_label"] = df["confirmed_mule_chain"].astype(int)

# ── Basic metrics ──────────────────────────────────────────
print("=== Classification Report ===")
print(classification_report(
    df["true_label"], df["pred_label"],
    target_names=["Non-Mule", "Mule"]
))

# ── Confusion matrix ───────────────────────────────────────
cm = confusion_matrix(df["true_label"], df["pred_label"])
tn, fp, fn, tp = cm.ravel()
print("=== Confusion Matrix ===")
print(f"  True Positives  (mule correctly caught)  : {tp}")
print(f"  True Negatives  (non-mule correctly clear): {tn}")
print(f"  False Positives (non-mule wrongly flagged): {fp}")
print(f"  False Negatives (mule missed)             : {fn}")

# ── Key ratios ─────────────────────────────────────────────
precision  = tp / (tp + fp + 1e-9)
recall     = tp / (tp + fn + 1e-9)
f1         = 2 * precision * recall / (precision + recall + 1e-9)
fpr        = fp / (fp + tn + 1e-9)   # false positive removal rate

print(f"\n=== Summary ===")
print(f"  Precision  : {precision:.4f}  (of flagged chains, how many are real mules)")
print(f"  Recall     : {recall:.4f}    (of real mules, how many did we catch)")
print(f"  F1 Score   : {f1:.4f}")
print(f"  FP Rate    : {fpr:.4f}      (false positives as fraction of all non-mules)")

# ── AUC scores (uses mule_score as probability) ────────────
if "mule_score" in df.columns:
    auc_roc = roc_auc_score(df["true_label"], df["mule_score"])
    auc_pr  = average_precision_score(df["true_label"], df["mule_score"])
    print(f"  ROC-AUC    : {auc_roc:.4f}  (1.0 = perfect, 0.5 = random)")
    print(f"  PR-AUC     : {auc_pr:.4f}   (better metric for imbalanced data)")