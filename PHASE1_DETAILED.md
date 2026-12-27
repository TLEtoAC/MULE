# Phase 1 detailed methodology — From Markov calendars to transaction order

## Scope and conclusion

**The most useful change in Phase 1 was preserving the order of individual payments.** The original model could assign two accounts identical inputs even when one received money before sending it and the other did the reverse. Seven new measurements recover part of that information. Across the six original synthetic transfers, false positives fell by 121 and false negatives fell by 21. The stress tests show a different trade-off, with 143 fewer false positives and 18 more misses.

[Read the shorter guide](PHASE1_SUMMARY.md) for a walkthrough. This document uses the experiment names in [stage1.py](detection/stage1.py). **Stage 1** covers the whole behavioural scoring layer. **Phase 1** is the first refinement within it. Sections 1–6 isolate this change. Sections 7–9 explain what happened when we extended it, how to reproduce the comparisons and where the evidence ends.

## 1. Which existing methodology is the baseline?

There are two comparisons worth making.

| Question | Reference | Reason |
|---|---|---|
| Did transaction order improve the behavioural model? | Phase 0, 42 inputs, raw probabilities and source cutoff | Holds the classifier family, training procedure and decision rule constant |
| Should this replace the existing detector? | Full pipeline with its own candidate selection and cutoff policy | Includes the operational alternatives available before these experiments |

The [default detector](detection/fusion.py) compares behaviour alone, behaviour with eight flow features, and those inputs plus 16 network features. The last 16 consist of eight learned account values and eight neighbourhood averages. The default can choose a smaller feature set. Explicit Stage 1 experiments score accounts with the requested behavioural model alone. Review graphs may still be generated.

The experimental path keeps two decisions separate. A **score** estimates how closely the account resembles labelled mules. A **cutoff** turns the score into an alert. Even when the rule for learning a cutoff stays the same, its numerical value can change after retraining. We therefore examine ranking and probability errors as well as the alerts.

## 2. Reconstructing the original 42 inputs

### 2.1 Statement and calendar

The [loader](detection/evaluation.py) treats the upload's sender column as the statement owner, receiver as the counterparty and direction as the movement relative to the owner. This convention matters for incoming rows. The order features require chronologically sorted entries and consistent timestamps.

For each owner, [behaviour.py](detection/behaviour.py) independently builds calendar days and weeks ending Sunday. It sums incoming amounts, outgoing amounts and entry counts. Each period between the first and last observed periods gets a row. A missing interior period receives three zeroes. The model makes no assumption about inactivity before the account first appears or after it disappears.

For each calendar the training accounts supply three 85th-percentile limits over observed active account-periods. The inserted empty periods do not set these limits. Accounts with more active periods contribute more observations. The trained limits are reused on other files. Currency, reporting length and transaction frequency can therefore affect transfer quality.

### 2.2 One state per period

Read these tests from top to bottom. The first match wins.

| Test | Assigned state | Interpretation |
|---|---|---|
| No entries | S5 | Idle |
| Incoming total exceeds its limit | S2 | High inflow |
| Outgoing total exceeds its limit | S3 | High outflow |
| Entry count exceeds its limit | S4 | High frequency |
| All remaining active periods | S1 | Ordinary activity |

Equality with a limit does not trigger that condition. A day with high incoming and outgoing amounts becomes S2. Its direction changes within the day are invisible in the state. A week is classified from weekly totals using weekly limits, so its state can differ from the most common daily state.

### 2.3 Two transition matrices and two steady-state vectors

Consider a daily sequence S5 → S2 → S3 → S5 → S2 → S2. It contains five transitions. The S2 row observes one exit to S3 and one transition back to S2. The final S2 has no observed successor.

For each calendar, count transitions from state i to state j in C. Let N be the sum of that row. The smoothed transition probability is

```text
P[i,j] = (C[i,j] + 0.2) / (N + 1)
```

Adding 0.2 to each of five cells contributes one artificial observation per row. In the example the S2 row becomes approximately [0.0667, 0.4000, 0.4000, 0.0667, 0.0667]. An unobserved row becomes uniform. This avoids treating an unseen transition as impossible. A very short history can be dominated by this assumption.

The steady-state vector π solves πP = π with entries summing to one. Think of repeatedly applying the fitted probabilities for a long time. The limiting fraction associated with each state is its stationary weight. Each account has a 5 × 5 daily matrix and a separate 5 × 5 weekly matrix. Each produces its own five-element vector. Neither vector is a fraud label or a forecast of the exact next transaction.

### 2.4 Feature inventory

| Per calendar | Count | Meaning |
|---|---:|---|
| Stationary probabilities | 5 | Long-run weight for S1 through S5 |
| Selected transition cells | 7 | S5→S2, S2→S3, S3→S5, S2→S4, S4→S5, S1→S1, S5→S5 |
| Entropy rate | 1 | Average uncertainty of the next state, weighted by π |
| Longest idle run | 1 | Maximum consecutive inactive periods |
| Cycles | 1 | Count of exact S5→S2→S3→S5 sequences |
| Both directions | 1 | Fraction of periods containing both receipts and payments |
| Active fraction | 1 | Fraction of periods with any entry |
| Period count | 1 | Inclusive observation length |
| Surges | 3 | Largest positive jump in log-transformed incoming value, outgoing value and count against earlier active-period averages |
| **Total** | **21** | **Two calendars give 42 inputs** |

The original model already captured some timing. It knew that a period with receipts could precede one with payments. Its resolution stopped at the calendar boundary.

## 3. The seven Phase 1 measurements

Consider two accounts with identical histories except for these two entries.

| Time | Account A | Account B |
|---|---|---|
| 10:00 | Receives ₹10,000 | Sends ₹9,800 |
| 10:15 | Sends ₹9,800 | Receives ₹10,000 |

Both accounts have the same daily and weekly totals, transaction counts and active periods. Their original Markov inputs are identical. Account A shows a possible rapid onward payment. Account B's earlier payment could not have been funded by that later receipt.

Phase 1 looks at consecutive entries on each account's statement before that ordering information disappears. It keeps the two original calendars intact. It adds the following information once per account.

| New measurement | What it tells a reviewer |
|---|---|
| Incoming share | How often the account receives money among all its entries |
| Incoming followed by outgoing | How often the next entry after a receipt is a later outgoing payment |
| Forwarding within 1 hour | How frequently receipts are followed by a rapid payment |
| Forwarding within 6 hours | How much additional activity appears over several hours |
| Forwarding within 24 hours | How often this happens within a full day, including across midnight |
| Similar amount within 24 hours | How often the smaller amount exceeds 80% of the larger one in such a pair |
| Log entry count | How much history supports these measurements, with very large counts compressed |

The time windows overlap. A payment after 15 minutes contributes to all three. The model can learn whether most of the activity happens immediately or over a longer period.

### Worked example — Follow one account through the calculation

| Time | Direction | Amount |
|---|---|---:|
| Monday 09:00 | In | ₹10,000 |
| Monday 09:15 | Out | ₹9,800 |
| Monday 11:00 | In | ₹5,000 |
| Monday 16:00 | Out | ₹2,000 |
| Tuesday 08:00 | In | ₹3,000 |

Three of five entries are receipts, so incoming share is **60%**. Two receipts have a next entry. Both are followed by outgoing payments at a later time, so the direction-change rate is **100%**.

The time-window calculations use all three receipts. One is followed by a payment within an hour, giving **33.3%**. Two are followed by payments within six hours, giving **66.7%**. The 24-hour figure is also **66.7%**.

Only the first pair has similar amounts. ₹9,800 is 98% of ₹10,000, while ₹2,000 is only 40% of ₹5,000. The similar-forwarding feature is therefore **33.3%**. The final feature is the natural logarithm of six, about **1.79**.

The last receipt illustrates an important limitation. It has no next entry, so it is excluded from the direction-change denominator. It still counts in the time-window denominators. A file that ends immediately after many receipts can make forwarding appear less common.

These measurements describe a sequence. A legitimate business can exhibit the same sequence. The model cannot establish the source of funds, identify intent or prove wrongdoing from these entries.

### Exact definitions and edge cases

The [event feature function](detection/stage1.py) groups entries by owner. Let T be the number of entries, I the number of incoming entries and E the number of incoming entries with a successor. A qualifying pair consists of an incoming entry immediately followed by an outgoing entry at a strictly later time. Let F count such pairs and F(h) count those with elapsed time at most h hours.

| Field | Calculation |
|---|---|
| incoming_share | I / T |
| in_to_out | F / max(1, E) |
| forward_1h | F(1) / max(1, I) |
| forward_6h | F(6) / max(1, I) |
| forward_24h | F(24) / max(1, I) |
| similar_forward | Count of F(24) pairs satisfying min(amounts) > 0.8 × max(amounts), divided by max(1, I) |
| log_entries | ln(1 + T) |

Several details affect interpretation.

- The 1, 6 and 24 hour limits include equality. Exactly 80% similarity fails the strict amount test.
- A receipt followed by a payment after 25 hours contributes to F only. Midnight has no special effect.
- A tie has zero elapsed time and cannot qualify. A tied row can still occupy the adjacent position. Timestamp precision matters.
- With only outgoing entries, the five pair-based rates are zero. A zero can indicate absent opportunities or observed opportunities with no match.
- A single incoming entry gives incoming share one and zero qualifying pairs. The log count provides evidence about sample size. It does not impose a confidence interval.
- Counterparty identity never enters these seven calculations. The outgoing payment may even return to the original sender.
- F(1) ≤ F(6) ≤ F(24). Similar forwarding cannot exceed 24-hour forwarding. These correlated inputs complicate attempts to assign the gain to one particular feature.

Each pair is a local observation. For receipts of ₹4,000 and ₹6,000 followed by one payment of ₹9,900, only the second receipt is adjacent. The amount test fails even though the payment resembles the combined value. Phase 1 does not allocate funds across several transfers.

## 4. Training and evaluation

1. Split labelled source owners by class with seed 42. Approximately 70% train the model and 30% form the within-file test. All entries of a given owner stay together.
2. Fit daily and weekly limits on the training owners. Build the original 42 inputs. Phase 1 appends seven values once, giving 49 rather than seven extra values for each calendar.
3. Use up to five stratified folds. Fit a standard scaler and logistic regression with C = 0.2 inside each classifier training fold. Standardisation expresses inputs in training standard deviations. Regularisation limits the size of fitted coefficients.
4. Score each held-out fold. These out-of-fold scores let us choose a cutoff using owners excluded from that fold’s classifier fit. The source population limits are shared across inner folds. This is a partial cross-validation procedure.
5. Choose the cutoff maximising F2 = 5 × precision × recall / (4 × precision + recall). Refit the classifier on all source training owners. Phase 0 and Phase 1 use the raw logistic probability.
6. Freeze the source model and cutoff. For each other upload evaluate the same approximately 70% target audit subset used in the threshold study. The target audit labels measure performance. They do not select the fixed cutoff. The other target accounts are excluded from this audit.

For a standardised feature vector x, the fitted logistic model adds an intercept to the sum of each feature times its coefficient. A sigmoid maps that sum to a value between zero and one. There is no hand-written rule assigning a specific risk increase to a fast payment. The fitted coefficients depend on the training accounts.

## 5. Results for the original six transfers

Each pair reads **Phase 0 → Phase 1**. FP counts legitimate accounts flagged. FN counts labelled mules missed.

| Train → evaluate | Decisions | Cutoff | Accuracy | FP | FN | FP at ≥90% recall |
|---|---:|---:|---:|---:|---:|---:|
| D2 → Small | 349 | 0.2929 → 0.2696 | 72.21% → 87.11% | 97 → 45 | 0 → 0 | 0 → 0 |
| D2 → Matched | 685 | 0.2929 → 0.2696 | 84.96% → 82.77% | 82 → 96 | 21 → 22 | 22 → 8 |
| Matched → D2 | 695 | 0.5134 → 0.5721 | 86.33% → 90.22% | 46 → 44 | 49 → 24 | 93 → 37 |
| Matched → Small | 349 | 0.5134 → 0.5721 | 77.65% → 79.66% | 78 → 71 | 0 → 0 | 7 → 8 |
| Small → D2 | 695 | 0.7276 → 0.7929 | 80.14% → 81.15% | 121 → 116 | 17 → 15 | 113 → 109 |
| Small → Matched | 685 | 0.7276 → 0.7929 | 58.10% → 67.45% | 276 → 207 | 11 → 16 | 218 → 145 |

### Summary across test populations

| Test | Phase | Accuracy | Precision | Recall | F2 | Average precision | Brier | Log loss | FP | FN | FP at ≥90% recall |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| audit | 0 | 76.57% | 64.92% | 95.66% | 85.68% | 88.59% | 0.1692 | 1.0771 | 700 | 98 | 453 |
| audit | 1 | 81.39% | 69.48% | 96.58% | 88.80% | 90.99% | 0.1473 | 0.8871 | 579 | 77 | 307 |
| within | 0 | 99.44% | 99.18% | 99.80% | 99.67% | 99.95% | 0.0048 | 0.0258 | 4 | 1 | 1 |
| within | 1 | 99.11% | 98.98% | 98.68% | 98.74% | 99.97% | 0.0049 | 0.0253 | 5 | 2 | 0 |
| stress | 0 | 55.13% | 11.21% | 50.89% | 23.18% | 12.50% | 0.3944 | 3.8126 | 1770 | 249 | 3074 |
| stress | 1 | 57.91% | 11.33% | 47.33% | 21.91% | 12.77% | 0.3772 | 3.1970 | 1627 | 267 | 3097 |

Rates and losses are unweighted averages by transfer. Error counts are sums. A small and a large target contribute equally to mean accuracy, so subtracting total errors divided by total decisions from one produces a different statistic. The audit covers 3,458 decisions, including repeated owners evaluated from different sources. See the [raw rows](detection/stage1_results.csv).

### Did the scores improve, or did the cutoff move?

Both changed. At their own source cutoffs, false alarms fell by **17.3%** (121 / 700) and misses by **21.4%** (21 / 98). Accuracy improved by about 4.8 percentage points. Five transfers improved in accuracy. D2 to Matched deteriorated on both error counts. Small to Matched accounts for 69 of the 121 net false alarms saved, at the cost of five extra misses there.

Three further checks help interpret that result.

1. **Ranking.** Average precision summarises precision as recall increases down the ranked queue. It rose from 88.59% to 90.99%. The ordering improved on average.
2. **Probability error.** Brier score averages squared probability errors. A prediction of 0.8 contributes 0.04 for a mule and 0.64 for a legitimate account. Log loss penalises confident errors strongly. Both losses fell on the audit. This does not establish that exactly 80% of all accounts scored 0.8 will be mules in a new population.
3. **Comparable recall.** For each transfer, sort the labelled positive scores and take the score needed to capture at least 90% of positives. Count negatives at or above it. False alarms fell from 453 to 307, a 32.2% reduction. Rounding and tied scores can push recall above 90%. This diagnostic uses target labels after scoring and cannot be used to set a live threshold.

## 6. Why the stress results matter

Within-file tests use held-out owners from the same source. Errors increased from five to seven. Both models already exceeded 99% mean accuracy there. These very high figures say little about the harder task of scoring an unfamiliar file.

The stress cohort uses six generated populations, seeds 3900–3905, each with 250 owners. The settings vary mule prevalence across 2%, 10% and 20%, and history length between 60 and 120 days. Each population is scored by three source models, giving 18 comparisons.

Here Phase 1 raised accuracy while lowering recall by 3.56 percentage points. False alarms at the retrospective 90% recall target also increased from 3,074 to 3,097. That result weakens the case for deploying Phase 1 everywhere. Shorter histories, different activity patterns and changing class proportions are plausible contributors. The experiment does not isolate which caused the decline.

## 7. How the rest of Stage 1 evolved

These experiments build on the order features. Their results must be attributed to the complete configuration. The table uses each model’s source-trained cutoff on the original six transfers.

| Configuration | Accuracy | Recall | Brier | FP | FN |
|---|---:|---:|---:|---:|---:|
| Phase 0 original | 76.57% | 95.66% | 0.1692 | 700 | 98 |
| Phase 1 event order | 81.39% | 96.58% | 0.1473 | 579 | 77 |
| Phase 2 selected transitions | 80.88% | 96.76% | 0.1548 | 588 | 73 |
| Phase 3 expanded states | 73.83% | 89.51% | 0.1937 | 673 | 238 |
| Phase 4 expanded durations | 69.67% | 90.11% | 0.2002 | 778 | 220 |
| Phase 5 blend on Phase 4 | 67.43% | 91.26% | 0.2382 | 844 | 194 |
| Phase 5 K-means on Phase 2 | 85.31% | 96.66% | 0.1600 | 496 | 71 |

### Phase 2 — Which state transitions did we overlook?

The original matrices contain 50 cells, of which only 14 enter the classifier directly. Phase 2 examines the remaining 36. It removes constant cells, ranks the others by absolute correlation with training labels and retains up to 12 across both calendars. Selection repeats inside each training fold. The final model stores the chosen columns. This gives up to 61 features.

The model caught four additional mules relative to Phase 1 but flagged nine more legitimate accounts. Average precision rose to 91.37% while Brier error worsened. Ranking quality and probability accuracy can move independently.

### Phase 3 — Can we represent overlapping activity?

Four extra states capture high inflow plus outflow, inflow plus frequency, outflow plus frequency, and all three. The original inputs remain. Each additional calendar contributes 81 transition probabilities and nine stationary weights. Each row borrows five transitions worth of evidence from a training population prior. Standardised values are clipped within five standard deviations to limit extreme transfer values.

The extra detail creates many more possible transitions for the same history. Rare combinations can have little direct evidence. This is a plausible explanation for declining performance. Several modelling choices changed together, so the results cannot identify one cause.

### Phase 4 — How long does a state last?

A separate matrix D records the average completed run length in state i before an exit to j. For S2, S2, S2, S3, the duration D[2,3] receives one observation of three periods. The transition matrix still counts two self-transitions and one exit. A final run has no known destination and is excluded. The first run may have started earlier. A raw zero means no completed exit was observed.

The two nine-state duration matrices add 162 cells, plus nine absolute differences between daily and weekly stationary weights. Probability rows sum to one. Duration rows have units of days or weeks. Keeping these matrices separate preserves that distinction. This experiment used empirical holding times, without fitting a full semi-Markov likelihood. Its poor result motivated a simpler five-state study.

### Phase 5 — Does the same score mean the same thing for every group?

[Calibration](detection/cluster_calibration.py) fits a mapping from raw scores to observed outcomes using out-of-fold source predictions. The classifier first selects regularisation strength from 0.2, 0.02 and 0.002 by Brier loss. The calibration step can use a global sigmoid, an isotonic curve, K-means groups, soft Gaussian mixture membership or a blend with the global mapping.

Clustering uses the original 42 standardised inputs. Up to four groups are allowed. Small populations fall back to global calibration. A local sigmoid needs support equivalent to five accounts in each class and a positive slope. The blend gives more weight to the global curve when evidence is sparse. The procedure cross-fits calibration before choosing the source F2 cutoff. Some training settings are shared across folds, so the internal estimate is not fully nested.

K-means on Phase 2 reduced both error counts versus raw Phase 2. Its Brier error increased from 0.1548 to 0.1600. Better alert decisions at one cutoff can coexist with less accurate probability estimates.

### Focused duration studies — What if we keep five states?

The [eight initial variants](detection/SEMIMARKOV.md) tested raw daily and weekly durations, daily alone, support counts, Bayesian smoothing, relative duration, selected exits, distribution summaries and incomplete runs. The [combination study](detection/COMBINED_DURATIONS.md) added 11 variants. It varied the calendar, number of retained cells, strength of smoothing, normalisation and inclusion of support.

For each exit pair, let D be the owner's average duration, N its completed exit count and R the average for that exit in the source training population. The combined variant selects up to six exit types per calendar by the number of training owners exhibiting them.

```text
smoothed duration = (N × D + 5 × R) / (N + 5)
relative feature  = ln(smoothed duration / R)
```

If an owner has one six-day exit and the reference is two days, smoothing gives 16 / 6 ≈ 2.67 days. The log ratio is about 0.288. With no evidence the relative feature is zero. Repeated observations gradually outweigh the reference. Raw transition, duration and support matrices remain separately available.

| Phase 2 extension, raw fixed rule | Accuracy | Recall | FP | FN | Audit F2 | Stress F2 | Fresh F2 |
|---|---:|---:|---:|---:|---:|---:|---:|
| No duration extension | 80.88% | 96.76% | 588 | 73 | 88.92% | 21.16% | 24.09% |
| Bayesian smoothing | 84.99% | 96.08% | 460 | 88 | 90.60% | 23.70% | 25.44% |
| Normalisation only | 86.51% | 95.41% | 423 | 103 | 91.72% | 21.92% | 24.42% |
| Smoothed relative, all cells | 82.20% | 96.22% | 516 | 85 | 88.86% | 24.70% | 25.61% |
| Selected, smoothed and relative | 84.01% | 95.67% | 493 | 93 | 90.02% | 18.17% | 22.07% |
| Same combination, daily only | 86.76% | 94.67% | 423 | 94 | 91.33% | 17.62% | 21.57% |

Fresh tests use seeds 7800–7805 from the same simulator. Daily-only combination lowered audit false alarms but lost F2 on both generated cohorts. Smoothing alone and normalisation alone improved F2 across all three groups relative to Phase 2.

### State-wise entropy — How predictable is each state’s history?

The original entropy rate averages uncertainty across states. [The entropy study](detection/ENTROPY.md) kept each state's uncertainty separately. Outgoing entropy asks how varied the next states are. Incoming entropy asks how varied the possible preceding states are. To obtain the probability of predecessor j given current state i, use π[j] × P[j,i] / π[i]. Apply the same entropy calculation, minus the sum of p × ln(p), to each row.

Using both directions adds 20 inputs across two calendars. With Phase 2 this gave 86.81% audit accuracy, 96.57% recall, 447 false alarms, 73 misses and 0.1385 Brier error. Stress recall fell from 42.89% to 37.78% and fresh recall from 42.33% to 38.56% compared with Phase 2. The extra features improved the original audit without solving transfer to unfamiliar populations.

## 8. Comparing against the existing full detector

The [threshold study](detection/THRESHOLDS.md) evaluates rules that can examine the whole unlabelled target score distribution. A GMM cutoff estimates groups in those scores. A hybrid policy combines threshold evidence using historical population experience. These operations differ from clustering account profiles to calibrate individual scores.

| Model and cutoff | Accuracy | Recall | FP | FN |
|---|---:|---:|---:|---:|
| Existing full detector, GMM | 86.81% | 84.95% | 217 | 306 |
| Existing full detector, hybrid | 85.22% | 91.32% | 418 | 156 |
| Phase 1 only, GMM | 85.52% | 89.77% | 299 | 229 |
| Phase 1 only, hybrid | 84.68% | 94.75% | 424 | 118 |

Under GMM, Phase 1 generated 82 additional false alarms and missed 77 fewer mules than the full detector. Under hybrid it generated six additional false alarms and missed 38 fewer mules. These are comparisons of complete configurations. The candidate feature sets and score models differ. The reduction from 700 to 579 applies specifically to the controlled behavioural comparison in Section 5.

## 9. Reproducing and checking the evidence

From the repository root, use the project's Python environment. Give each run a separate output directory.

```bash
source_file=uploads/synthetic_mule_transactions_d2.csv
target_file=uploads/synthetic_mule_transactions_small_ts_matched.csv
python3 run_pipeline_all.py --input "$source_file" --stage1-phase 0 --output runs/original
python3 run_pipeline_all.py --input "$source_file" --stage1-phase 1 --output runs/events
python3 run_pipeline_all.py --input "$target_file" --model runs/events/results/detector.joblib --output runs/replay
```

Replay scores the input file. To reproduce the audit subsets, use the [study runner](detection/stage1_study.py) instead. It trains the other phases too. Hybrid policies use 36 generated historical populations per score model.

```bash
mkdir -p runs/study
for source in D2 Matched Small; do
  python3 -m detection.stage1_study "$source" --uploads uploads --output "runs/study/$source.csv"
done
```

To check the published Phase 0 and Phase 1 comparison without retraining, run the following against the committed [study CSV](detection/stage1_results.csv).

```python
import csv
from statistics import mean

with open("detection/stage1_results.csv", newline="") as file:
    rows = list(csv.DictReader(file))

for phase in ("0", "1"):
    selected = [r for r in rows if r["cohort"] == "audit"
                and r["phase"] == phase and r["calibration"] == "raw"
                and r["rule"] == "fixed"]
    assert len(selected) == 6
    assert sum(int(r["accounts"]) for r in selected) == 3458
    print("Phase", phase)
    for key in ("accuracy", "precision", "recall", "f2", "average_precision",
                "brier", "log_loss"):
        print(key, round(mean(float(r[key]) for r in selected), 4))
    for key in ("fp", "fn", "fp90"):
        print(key, sum(int(r[key]) for r in selected))
```

The other studies have separate result files for [thresholds](detection/threshold_results.csv), [five-state durations](detection/semimarkov_results.csv), [combinations](detection/combined_duration_results.csv) and [entropy](detection/entropy_results.csv). Filter by cohort, calibration and rule before averaging. Pooling the three rules would count the same score predictions repeatedly.

### Decision and remaining uncertainty

Keep Phase 1 as a compact reference for further testing. The six original transfers support using transaction order. They cannot establish which of the seven inputs caused the gain. That requires retraining with individual features removed. The studies reuse synthetic populations and compare many variants. The best observed result can be optimistic. No real-bank performance estimate follows from these figures.

Before changing the default, freeze a candidate and test it on independent accounts from a later period. Compare false positives at the same recall, check probability errors by history length and evaluate the review workload. Test the improved behavioural features alongside flow and graph evidence separately. These are proposed checks, outside the completed Phase 1 experiment.
