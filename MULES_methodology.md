# DETECTRA methodology

**Each statement owner gets two 5 × 5 transition probability matrices (TPMs) and two five-element steady-state vectors.** One model describes changes from day to day. The other describes changes from week to week. The detector keeps the two vectors separate as ten features within a larger set of 42 behavioural features.

The output is a ranked list of accounts for human review. A flagged account, a payment path and a draft Suspicious Activity Report (SAR) are three different kinds of evidence. Only the account classifier makes a detection decision.

This document follows [the active runner](run_pipeline_all.py). The [historical methodology](https://github.com/TLEtoAC/MULE/blob/c012aca/MULES_methodology.md) describes earlier experiments including Spiral network scoring and cluster-based verdicts.

## 1. From statements to account decisions

```text
Statement rows ordered by timestamp
  ├─ Weekly totals → weekly states → weekly TPM → π_weekly + 16 other features
  ├─ Daily totals  → daily states  → daily TPM  → π_daily  + 16 other features
  └─ Directed transfers → flow features and neighbourhood information

Behaviour (42) ──┬─ behaviour classifier
                 ├─ + flow (8) → flow classifier
                 └─ + flow (8) + graph (16) → graph classifier

Training selects one classifier and its cutoff
  → account scores and review ranks
  → representative paths and similarity groups
  → analyst review and optional Groq SAR draft
```

### Input contract

[Input validation](detection/evaluation.py) treats each row as an entry on one owner's statement.

| Field | Meaning |
|---|---|
| `sender` or `account_id` | Statement owner, preserved as a string |
| `receiver`, `counterparty` or `counterparty_id` | Other participant |
| `direction` | `in` means the owner received money. `out` means the owner sent it. |
| `amount` | Finite, nonnegative amount in a consistent unit |
| `timestamp` | Transaction time used for ordering and calendar aggregation |
| `label` | One consistent value per owner, either `mule` / `1` or `normal` / `0` |

For example, a row with sender A, receiver B and direction `in` represents **B → A**. Only owners receive scores. External counterparties can still appear on paths.

Single-file training requires at least five owners per class. Prediction with a saved bundle accepts unlabelled statements. Target cutoff adjustment requires labelled statements. Labels are kept separate from the transaction features.

## 2. Daily and weekly Markov models

[Feature extraction](detection/behaviour.py) runs the same procedure twice over the original statement rows. Weekly states are computed from weekly totals. Averaging daily probabilities would lose the ordering needed to estimate weekly transitions.

### 2.1 Build two calendars

For each owner and frequency, sum incoming amounts, sum outgoing amounts and count entries. The daily calendar uses calendar days. The weekly calendar uses Monday through Sunday. Each runs from the first observed period through the last, filling internal gaps with zeros. Time outside that interval contributes no inactive periods.

By default, each frequency has its own three thresholds. They are the 85th percentiles of the corresponding totals across observed training-owner periods, calculated before filling gaps. Prediction reuses the saved thresholds.

With `--adaptive`, [rolling baselines](detection/adaptive.py) use earlier active periods within 7, 30 and 90 days or 1, 4 and 13 weeks. Where available, peer groups contribute after two earlier active periods. Personal history reaches a maximum weight of one half after five. The current period is excluded from its personal reference. These windows change the state thresholds without adding more TPMs.

### 2.2 Assign exactly one state per period

The first matching row wins. The state numbering is the same for both calendars.

| Priority | State | Rule |
|---|---|---|
| 1 | S5 · Inactive | No entries |
| 2 | S2 · High inflow | Incoming total exceeds its threshold |
| 3 | S3 · High outflow | Outgoing total exceeds its threshold |
| 4 | S4 · High frequency | Entry count exceeds its threshold |
| 5 | S1 · Other activity | All remaining active periods |

A period with both high inflow and high outflow becomes S2. The separate `both` feature retains information about periods with positive flow in both directions. S1 describes activity within the thresholds. It does not establish that the owner is legitimate.

### 2.3 Estimate each transition matrix

For a sequence of T states, count the T − 1 adjacent transitions. Row i is the current state and column j is the next state. Let C be the resulting count matrix. The smoothed transition probabilities are

$$
P_{ij} = \frac{C_{ij}+0.2}{\sum_{k=1}^{5} C_{ik}+1}.
$$

Each row receives one pseudo-observation spread equally over its five destinations. Every row sums to one. For example, if S2 is followed by S3 three times and S1 once, the S2 row is

$$
[0.24,\ 0.04,\ 0.64,\ 0.04,\ 0.04].
$$

The daily and weekly matrices are estimated separately. Both use the same transactions, so their signals can be correlated.

### 2.4 Solve for the two steady-state vectors

For each frequency, the [steady-state solver](MARKOV/markov_2nd.py) finds the eigenvector of the transposed TPM whose eigenvalue is closest to one. It normalizes the result and falls back to power iteration if needed.

$$
\pi_d P_d = \pi_d, \qquad \pi_w P_w = \pi_w, \qquad
\sum_i \pi_{d,i}=\sum_i \pi_{w,i}=1.
$$

Each component estimates the long-run share of periods in a state if the fitted transition pattern persists. It is neither the observed fraction of periods nor a probability of being a mule.

**Example from the synthetic D2 run.** The owner with the longest daily calendar produced the following values, rounded to four decimals.

| Calendar | Periods | π(S1) | π(S2) | π(S3) | π(S4) | π(S5) |
|---|---:|---:|---:|---:|---:|---:|
| Daily | 385 | 0.1055 | 0.0206 | 0.0077 | 0.0025 | 0.8637 |
| Weekly | 56 | 0.3333 | 0.1167 | 0.0167 | 0.0167 | 0.5167 |

An owner can be inactive on most days and still transact in many weeks. The two S5 values describe that difference at different time scales.

**Short histories need special care.** A single observed period yields no transitions. Smoothing then makes every row and the stationary vector uniform at 0.2 per state. That vector contains no evidence about transition behaviour. Check the period counts before interpreting it.

| Synthetic upload | Owners | One daily period | One weekly period |
|---|---:|---:|---:|
| D2 | 993 | 192 | 367 |
| Small timestamp matched | 500 | 0 | 0 |
| Timestamp matched | 979 | 16 | 89 |

### 2.5 Reconcile the 42 features with the CSV

The weekly columns have no prefix. Their daily counterparts use `daily_`. For example, `pi_S5` and `daily_pi_S5` are the weekly and daily inactivity probabilities. The full TPMs are intermediate calculations. The export keeps seven selected entries from each.

| Feature group | Weekly column names | Per calendar |
|---|---|---:|
| Stationary distribution | `pi_S1` through `pi_S5` | 5 |
| Selected transitions | `p52`, `p23`, `p35`, `p24`, `p45`, `p11`, `p55` | 7 |
| Entropy rate | `entropy` | 1 |
| Inactivity and cycles | `longest_idle`, `cycles` | 2 |
| Activity and coverage | `both`, `active_fraction`, `periods` | 3 |
| Surges relative to earlier activity | `in_surge`, `out_surge`, `velocity_surge` | 3 |
| **Total** | **21 weekly + 21 daily** | **21** |

For example, `p23` estimates movement from high inflow to high outflow in the next period. `cycles` counts consecutive S5 → S2 → S3 → S5 sequences. Entropy is the stationary-weighted average of row entropies using natural logarithms. Each surge is the largest positive difference between an active period's log(1 + value) and the mean of earlier active periods on that scale.

The classifier learns separate coefficients for daily and weekly inputs. There is no fixed weight combining the two vectors.

## 3. Transfer evidence and graph features

[Temporal graph construction](detection/temporal.py) converts statement entries to directed transfers. Matching opposite entries with identical endpoints, timestamp and amount are paired one-to-one. Repeated entries from the same side remain distinct. This matching is a heuristic when transaction IDs are unavailable.

**Eight flow features** describe unique senders, unique recipients, counterparty reciprocity, inflow/outflow balance, paired fraction, median transfer delay, amount similarity and maximum path depth. First-in, first-out matching pairs an outgoing transfer with an unused earlier or simultaneous incoming transfer within 48 hours. Similar timing and amounts alone cannot establish the origin of funds.

**Sixteen graph features** come from the [directed encoder](detection/encoder.py). It combines owner behaviour, a history-availability indicator, transfer amounts and recency. Incoming and outgoing messages are aggregated separately. Training uses two independently masked views and a moving-average teacher for 30 epochs by default. The resulting eight owner coordinates are joined with eight averages over unique immediate neighbours.

The encoder is fitted on training-owner statements. At inference the complete unlabelled snapshot supplies graph context. Owners in different account splits can share neighbours.

## 4. Model selection and evaluation

The [single-file detector](detection/fusion.py) uses a stratified owner split with seed 42, reserving approximately 30% for evaluation. It compares three standardized logistic regression models.

| Candidate | Inputs | Count |
|---|---|---:|
| `behaviour` | Both Markov feature sets | 42 |
| `flow` | Behaviour plus transfer features | 50 |
| `graph` | Behaviour, transfer features and graph coordinates | 66 |

For each candidate, up to five stratified training folds produce out-of-fold classifier scores. The cutoff maximizes

$$
F_2 = \frac{5TP}{5TP+4FN+FP}.
$$

This objective penalizes missed positives more heavily than false alarms. Accuracy measures the fraction of all owners classified correctly. Report both alongside precision, recall and error counts.

The highest training F2 wins, with simpler candidates preferred on ties. A monotonic sigmoid fitted to training predictions rescales the displayed score and cutoff when possible. The decision uses the raw score at or above the raw cutoff. The held-out labels are used for reporting. Feature transformations are shared across inner classifier folds.

### What the synthetic results support

The selected models made zero errors on the within-file held-out splits of D2 (298 owners), Small (151) and Timestamp matched (294). These splits share a generator environment and can share network context. They do not establish accuracy on future activity or new populations.

For a frozen source model, `--retune` uses approximately 30% of labelled target owners to minimize errors without increasing misses on that subset. It compares both cutoffs on the remaining target owners. Feature transformations, classifier weights and score calibration stay frozen.

| Source → target | Original accuracy | Adjusted accuracy | Misses before → after |
|---|---:|---:|---:|
| Small → D2 | 80.14% | 81.01% | 17 → 19 |
| Matched → D2 | 86.76% | 84.32% | 49 → 18 |
| D2 → Small | 92.84% | 97.71% | 25 → 7 |
| Matched → Small | 77.65% | 98.28% | 0 → 1 |
| D2 → Matched | 93.14% | 92.26% | 43 → 50 |
| Small → Matched | 58.10% | 58.98% | 11 → 14 |

Accuracy rose in four comparisons and fell in two. The constraint on misses applies only to tuning owners. For example, Small → D2 gained accuracy while missing two more positives. Adjustment remains opt-in. Review both error types and validate on independent later data before promoting a bundle.

See [the benchmark](detection/README.md) and [generalisation experiments](detection/GENERALISATION.md) for false alarms, network and time splits, pooled training, alternative classifiers and calibration results.

## 5. From scores to investigations

[Review paths](detection/output.py) are traced upstream and downstream with breadth-first search. Each direction examines up to 256 events per starting owner. Paths contain at most three transfers spanning up to 48 hours, respect time order and avoid revisiting a node.

The runner selects a longest path per owner, breaking ties by the latest end time, and removes identical paths. A payment may appear on multiple paths. The network view counts shared events once. Portfolio totals use the complete transfer set, while account totals use each owner's statement entries.

A path receives the highest score among its scored owners. Its flagged fraction excludes external participants. HDBSCAN groups mean path embeddings for exploration when at least five paths exist. Cluster membership does not change an account decision. A path containing a flagged account does not implicate every participant.

The [workspace](web/src/features/Workspace.jsx) provides an overview, upload progress, a searchable review queue, a network view and SAR drafts. The [server](backend/server.py) keeps each upload under its own job ID. Review status stays in the browser tab. Restarting the server clears active job references while files remain on disk.

### SAR drafting

When an analyst requests a draft, [the SAR pipeline](SAR/ragv3.py) finds paths containing the exact account ID and processes them in descending path-score order. It replaces participant IDs with aliases, retrieves five relevant text chunks from local legal PDFs using MiniLM and FAISS, and sends path evidence and retrieved context to [Groq through LangChain](SAR/groq_client.py).

The default Groq model is `openai/gpt-oss-120b`. Configure `GROQ_API_KEY` server-side and optionally override `GROQ_MODEL`. The prompts assume INR. Confirm the dataset's units and permission to send the remaining data to Groq. Review every draft against the original transactions and legal sources. Drafts do not feed back into detection.

## 6. Reproduce and inspect a run

Run from the repository root with the dependencies in [the setup guide](readme.md). Use separate output directories and trusted local model bundles.

```bash
python -m unittest discover -s tests
python run_pipeline_all.py --input source.csv --output train
python run_pipeline_all.py --input unseen.csv --model train/results/detector.joblib --output scored
python run_pipeline_all.py --input labelled_target.csv --model train/results/detector.joblib --retune --output trial
```

| Artifact relative to output directory | Interpretation |
|---|---|
| `markov_steady_states.csv` | 42 features, behaviour-only probability and decision, selected model label and risk, split |
| `results/account_verdicts.csv` | Selected model, threshold, score, rank, decision, split and feature evidence |
| `results/metrics.json` | Run mode, selected candidate and available evaluations |
| `results/detector.joblib` | Training bundle with fitted transformations, encoder, classifiers and cutoffs |
| `results/adapted.joblib` | Optional copy with the adjusted target cutoff |
| `bfs_transaction_paths.csv` | Representative path steps with event identifiers |
| `bfs_chain_summary.csv` | Path duration, flow, owner counts and review flags |
| `results/chain_clusters.csv` | Descriptive similarity groups and path embeddings |
| `results/confirmed_mule_chains.csv` | All representative paths with a flag indicating whether any scored owner was flagged |

**Legacy names matter when reading results.** In the Markov CSV, `predicted_mule` is the behaviour-only decision and `label` is the selected model's prediction. In account verdicts, `bglr_pred` holds the selected decision even if the behaviour model won. None of these fields supplies ground truth. Use the input labels and the designated evaluation split for performance claims.

## Experimental cutoffs for unlabelled uploads

See [population profiling and threshold experiments](detection/THRESHOLDS.md) for the four unsupervised methods, learned cutoff, fallback rules and comparison with supervised retuning. The saved cutoff remains the default.

## 7. Optional Stage 1 experiments

The [five-phase comparison](detection/STAGE1.md) isolates the behavioural classifier.
The default runner still selects among behaviour, flow and graph. With
`--stage1-phase`, the selected Stage 1 model supplies the verdict and graph
processing supplies review evidence. The daily and weekly nine-state holding
times are exported separately in `results/duration_matrices.csv` for feature
phase 4. Phase 5 calibrates account scores using behavioural clusters before
applying a decision rule. The cluster model and the score-distribution GMM
used for cutoff selection have separate inputs and objectives.

## 8. Five-state semi-Markov experiments

The [eight duration experiments](detection/SEMIMARKOV.md) branch directly from
Phase 2. Each adds a single feature block to the five-state model. The nine-state
expansion is excluded from the classifier. The runner exports probabilities,
mean holding times and exit counts separately. All configurations are opt-in.

## 9. State-wise entropy

The [six entropy experiments](detection/ENTROPY.md) use Phase 2 without
duration features. For each state we measure how diverse its predecessors
and successors are, separately for days and weeks. The reverse probabilities
come from the steady-state flow into that state. Keeping individual states
lets the classifier distinguish patterns hidden by the overall entropy rate.

With both directions and the source-trained cutoff, mean cross-file accuracy
rose from 80.88% to 86.81%. False positives fell from 588 to 447 and total
misses stayed at 73. Matched → Small accounted for 101 of the 141 fewer
false positives. Recall dropped on both synthetic stress cohorts, so
`--entropy-variant both` remains optional.
