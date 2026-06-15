# BGLR as Post-Network False-Positive Filter

## Problem Statement

After the Spiral Tracking network-wise evaluation (`evaluate_accuracy` in
[spiral_tracker.py](file:///c:/Users/Laptop/Downloads/mules/MULES/MULE/Spiral_Tracking/spiral_tracker.py)),
the final metrics are degraded by a **large number of false positives** —
accounts being flagged MULE even though they're clean. The current v2 pipeline
has two chained signals (Markov → Spiral), but neither is good enough alone at
suppressing FPs while keeping FN low.

The fix: pass the Spiral network verdict through **BGLR** as a third, independent
verification stage that re-evaluates each flagged network before issuing the
final verdict.

---

## Why BGLR Here?

BGLR already works at the **chain/network level** (Stage 1–5 in
[BGLR2/run_pipeline.py](file:///c:/Users/Laptop/Downloads/mules/MULES/MULE/BGLR2/run_pipeline.py)).
It uses a GNN to embed chain graphs, clusters them, and scores each cluster
by mule density. This is exactly the right tool to look at a network of
accounts and decide "is this structural pattern consistent with mule laundering
or not?"

The key insight:  
> Markov/Spiral flag accounts **individually + by shallow neighbourhood**.  
> BGLR evaluates the **whole chain topology as a structural pattern**.

A network can fool Markov (individual anomaly scores) and Spiral (depth-weighted
density) while having a structural signature that BGLR's GNN can recognise as
clean — or vice versa. BGLR therefore acts as a **structural second opinion**
on all networks Spiral has already flagged MULE.

---

## Proposed Pipeline Flow

```
Raw Transactions (latest_dataset.csv)
        │
        ▼
[Stage 1] markov_2nd.py  (train mode)
   - Per-account: weekly features, state TPM, steady-state π
   - Behavioural features (rapid fanout, forwarding delay, etc.)
   - Components A, B, C → Logistic Regression → mule_probability
   - Output: markov_steady_states.csv  (account_id, mule_probability, predicted_mule, split)
        │
        ▼
[Stage 2] spiral_tracker.py  (unchanged entry point)
   - Loads markov_steady_states.csv via markov_checker.py
   - Builds directed transaction graph
   - BFS spiral per Markov seed → network_score
   - Verdict: MULE / NON-MULE per network
   - Returns: results[] list  ← THIS IS THE HANDOFF POINT
        │
        │  ← results[] now contains: seed, verdict, network_score,
        │                            spiral_details (all nodes + Markov scores)
        ▼
[Stage 3 — NEW] bglr_verdict_filter.py
   - Receives only the networks Spiral labelled MULE
   - For each MULE network, assembles a mini chain graph
     from the BFS spiral structure
   - Runs BGLR feature extraction (Stage 1 of BGLR2)
   - Produces BGLR mule_score per network
   - If BGLR score < BGLR_OVERRIDE_THRESHOLD  → downgrade to NON-MULE
   - If BGLR score >= BGLR_CONFIRM_THRESHOLD  → confirm as MULE
   - In between                               → UNCERTAIN (keep Spiral verdict)
        │
        ▼
[Stage 4] Final Verdict Assembly + Evaluation
   - Merge Spiral verdict + BGLR override
   - Compute final account-level labels
   - Evaluate against ground truth (same F2 framework as before)
```

---

## Detailed Logic: What Goes into BGLR

### Input: What BGLR receives per network

From `results[]` returned by `run_spiral_tracking()`, each entry has:

| Field | Description |
|---|---|
| `seed` | Seed account ID (always Markov-confirmed) |
| `verdict` | `"MULE"` or `"NON-MULE"` from Spiral |
| `network_score` | Float 0–1, the weighted BFS density score |
| `spiral_details` | `[(depth, has_mule, node_checks, density)]` — every node at every spiral layer |

BGLR only processes entries where `verdict == "MULE"` — there's no point
running BGLR to confirm what Spiral already cleared.

### Graph Construction (for BGLR)

Each Spiral network maps naturally to a **chain graph** (which BGLR already
expects):

```
Spiral layer 0 (seed)     → root node
Spiral layer 1            → depth-1 children
Spiral layer 2            → depth-2 children
...
```

Node features to extract (matching the 12-dim `NODE_IN_DIM` in BGLR2):
1. Markov anomaly score (continuous, already in `get_anomaly_score()`)
2. Markov mule probability (from `markov_steady_states.csv`)
3. `pi_S1`, `pi_S2`, `pi_S3`, `pi_S4`, `pi_S5` (steady-state vector)
4. Behavioural: `feat_pct_known`, `feat_pattern_repeats`, `feat_is_rapid_fanout`, `feat_forwarding_delay`
5. BFS depth (position in spiral)

Edge features (5-dim `EDGE_IN_DIM`):
1. Transaction amount (mean of edges between sender/receiver)
2. Transaction count between the two nodes
3. Outflow ratio
4. Time delay between first in and first out
5. Depth difference between nodes

Graph-level features (7-dim `GRAPH_IN_DIM`):
1. Total nodes in network
2. Total Spiral layers (max depth)
3. Network score (from Spiral)
4. Fraction of nodes with Markov score ≥ 0.5
5. Mean Markov anomaly score
6. Seed's Markov probability
7. Max node anomaly score in the network

### BGLR Score Usage: The Override Logic

After BGLR produces a `mule_score` per network, two thresholds govern the final verdict:

```
BGLR_OVERRIDE_THRESHOLD  — below this → FP, override to NON-MULE
BGLR_CONFIRM_THRESHOLD   — above this → Confirmed MULE
(gap between them)       — UNCERTAIN zone → falls back to UNCERTAIN_POLICY

if bglr_score < BGLR_OVERRIDE_THRESHOLD:
    final_verdict = "NON-MULE"       # BGLR overrides Spiral → kills FP

elif bglr_score >= BGLR_CONFIRM_THRESHOLD:
    final_verdict = "MULE"           # BGLR confirms Spiral

else:  # UNCERTAIN zone
    final_verdict = spiral_verdict   # configurable via UNCERTAIN_POLICY
```

> [!IMPORTANT]
> **Both thresholds are auto-tuned via grid search — nothing is hardcoded.**  
> They are found by `tune_bglr_thresholds()` (described below) and stored  
> in the same `model_bundle` pickle that Markov already uses.

---

### Threshold Auto-Tuning: `tune_bglr_thresholds()`

This function mirrors Spiral's existing `tune_hyperparams()` design exactly —
a 2D grid search over both thresholds on the **validation split** of
`markov_steady_states.csv`, optimising for **F2** (recall-weighted, same as
everywhere else in the pipeline).

**Grid:**

| Parameter | Candidates | Count |
|---|---|---|
| `BGLR_OVERRIDE_THRESHOLD` | 0.10 → 0.50, step 0.05 | 9 |
| `BGLR_CONFIRM_THRESHOLD` | 0.40 → 0.80, step 0.05 | 9 |
| **Total combinations** | valid pairs where OVERRIDE < CONFIRM | ≤ 36 |

**Algorithm:**

```
for each (override_t, confirm_t) where override_t < confirm_t:
    for each MULE-verdicted network in val split:
        apply override logic → provisional_verdict
    compute TP, FP, FN, TN, Precision, Recall, F2
    if F2 > best_F2:
        best_pair = (override_t, confirm_t)
        best_F2   = F2
        record FP delta vs Spiral-alone

return best_pair
```

**Constraint enforced during sweep:**  
A pair is only selected if it **does not reduce F2 below Spiral's baseline F2**.  
Precision improvement (FP reduction) is a secondary objective — F2 is primary.

**Output stored in model bundle:**

```python
model_bundle["bglr_override_threshold"] = best_override_t
model_bundle["bglr_confirm_threshold"]  = best_confirm_t
model_bundle["bglr_tuned_f2"]           = best_f2
model_bundle["bglr_fp_delta"]           = fp_before - fp_after
```

**Validation split source:**  
Same `"val"` split column already in `markov_steady_states.csv` (written by  
`markov_2nd.py`). The tuner filters networks whose seed node falls in the  
val split — identical to how Spiral's `tune_hyperparams()` selects val seeds.

---

## Where BGLR is Invoked (Code Integration Point)

In `spiral_tracker.py`, the `run_spiral_tracking()` function currently ends at:

```python
# [5/5] Accuracy verification
evaluate_accuracy(results, ground_truth)
return results
```

The new flow becomes:

```python
# [5/6] Pass MULE-flagged networks to BGLR for false positive reduction
from bglr_verdict_filter import run_bglr_filter

results = run_bglr_filter(results, markov_df, ground_truth)

# [6/6] Final evaluation — now using BGLR-refined verdicts
evaluate_accuracy(results, ground_truth)
return results
```

`run_bglr_filter()` will be a new module (`bglr_verdict_filter.py`) in the
`Spiral_Tracking/` directory that:
1. Filters `results` for MULE verdicts
2. Builds mini-graphs per network
3. Runs BGLR feature extraction
4. Applies the GNN (if model exists) or falls back to threshold on Spiral score
5. Returns updated `results[]` with `verdict`, `bglr_score`, and `final_verdict`

---

## Evaluation Changes

The final `evaluate_accuracy()` call currently evaluates:
1. Markov alone vs Ground Truth
2. Per-network summary
3. Combined (Markov OR Network) signal vs Ground Truth

After BGLR integration, a **4th block** is added:

```
4. FINAL VERDICT (Markov + Spiral + BGLR) vs Ground Truth
   - Uses final_verdict (post BGLR override) per account
   - Reports: TP, FP, FN, TN, Accuracy, Precision, Recall, F1, F2
   - Primary target: FP reduction from block 3 to block 4
     while keeping F2 (recall-weighted) ≥ block 3 F2
```

> [!NOTE]
> The seed node's MULE label is **still never overridden** — consistent with
> the existing v2 decoupled seed policy. BGLR can only override the
> **network-level verdict**, which then flows into account-level labelling
> via `_account_is_mule()`.

---

## Data Flow Summary

```
markov_steady_states.csv
        ↓
markov_checker.py  ←── loaded by spiral_tracker.py at startup
        ↓
run_spiral_tracking()
        ↓ returns results[]
run_bglr_filter(results, markov_df)
        ↓  [for each MULE network]
        ├── build_network_graph(spiral_details) → PyG Data object
        ├── extract_node_features()             → 12-dim per node
        ├── extract_edge_features()             → 5-dim per edge
        ├── extract_graph_features()            → 7-dim scalar
        ├── BGLRModel.forward()                 → graph embedding
        ├── MuleClusterScorer.predict()         → mule_score
        └── apply_override_logic()              → final_verdict
        ↓ returns updated results[]
evaluate_accuracy(results, ground_truth)        → Stage 4 block
```

---

## Open Questions

> [!IMPORTANT]
> **1. BGLR model state — train fresh or reuse existing BGLR2 weights?**  
> The existing `BGLR2/` pipeline trains on `bfs_chains_transactions.csv` +
> `bfs_chains_summary.csv`. Should we retrain BGLR on Spiral's output, or
> load the existing `bglr_model.pt` if it exists?

> [!NOTE]
> **2. Threshold calibration — RESOLVED.**  
> Both `BGLR_OVERRIDE_THRESHOLD` and `BGLR_CONFIRM_THRESHOLD` are auto-tuned  
> via `tune_bglr_thresholds()` on the same `"val"` split already in  
> `markov_steady_states.csv`. No manual values needed.

> [!IMPORTANT]
> **3. UNCERTAIN zone policy — conservative or aggressive FP pruning?**  
> When BGLR score falls between OVERRIDE and CONFIRM thresholds, should we:  
> (A) Keep Spiral's MULE verdict (lower FP reduction, higher recall)  
> (B) Require both Spiral AND BGLR to agree (higher FP reduction, risk of lower recall)

> [!NOTE]
> **4. Seed node protection scope**  
> Currently seed nodes (Markov-confirmed) are immune to Spiral clearing.  
> Should they also be immune to BGLR override? Current plan: yes, seed stays MULE.

---

## Verification Plan

### Metrics to Compare (Before vs After BGLR)

| Metric | Before BGLR | Target After BGLR |
|---|---|---|
| FP (Combined Signal) | high | significantly reduced |
| Precision | low | improved |
| Recall (F2 Primary) | baseline | must not drop below baseline |
| F2 Score | baseline | must not decrease |

### Test Procedure
1. Run `spiral_tracker.py` — capture baseline FP, Precision, Recall, F2
2. Integrate `bglr_verdict_filter.py` — run again with BGLR enabled
3. Compare Block 3 (Spiral alone) vs Block 4 (Spiral + BGLR)
4. `tune_bglr_thresholds()` auto-runs on val split → picks the (OVERRIDE, CONFIRM) pair  
   that maximises F2 while delivering the largest FP reduction vs Spiral alone
5. Tuned thresholds are persisted in `model_bundle` — no hardcoded values anywhere
