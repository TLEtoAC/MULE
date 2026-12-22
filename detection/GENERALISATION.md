# Testing on unfamiliar transaction data

**Use these models for experiments and human review.** The synthetic tests show that a detector can do very well on new accounts from a familiar file and still miss many mules or flag most legitimate accounts in another file.

## What changed

| Phase | Change | What it tells us |
|---|---|---|
| 6 | Test eight combinations of features. Split by account, whole network or time. Shuffle each input column five times to measure how much ranking quality drops. | Which information matters and whether results depend on familiar networks. Correlated columns can hide each other's importance. |
| 7 | Combine population thresholds with profiles of similar accounts and each account's recent activity. | Whether a transaction looks unusual for this kind of account. |
| 8 | Generate ordinary accounts with unusual bursts and labelled mules with weak signals. Vary the share of mules and the scale of payments. | How the detector handles legitimate lookalikes and rare positives. |
| 9 | Pool independent files. Hold out one entire file at a time, refitting the model on the others. | How the detector works on a new population. |
| 10 | Compare logistic regression, random forest, XGBoost, LightGBM and CatBoost on 42, 50 and 66 inputs. | Whether a more complex classifier helps. The four tree methods combine many decision rules. |
| 11 | Compare cutoffs across files. Estimate how reliable the risk numbers are. Add review_rank to the account CSV, highest risk first. | How performance varies with the decision rule and which accounts to review first. |

## Run the checks

Run from the repository root. Only load trusted joblib files. The base classifier set uses logistic regression and random forest. For the three optional boosting libraries, install the extra dependencies in the same environment used for scoring. XGBoost and LightGBM may also need a system OpenMP runtime.

```bash
python -m pip install -r detection/boosting-requirements.txt
python -m unittest discover -s tests
python -m detection.audit first.csv --mode account
python -m detection.audit first.csv --mode network
python -m detection.audit first.csv --mode future
python -m detection.scenarios scenarios --accounts 5000
python -m detection.cohorts first.csv second.csv third.csv --output reference --account-reference
python -m detection.cohorts first.csv second.csv third.csv --output comparison --all-classifiers
python run_pipeline_all.py --input unseen.csv --model comparison/detector.joblib --output replay
python -m detection.transfer labelled_unseen.csv comparison/detector.joblib
```

- **Single file.** The existing runner retains the original population thresholds by default. Add `--adaptive` to a training run or audit to try Phase 7. A saved model always reuses its own settings. Backend scoring can use a trusted bundle via `MULE_MODEL`.
- **Adaptive thresholds.** The daily model uses 7, 30 and 90 days. The weekly model uses 1, 4 and 13 weeks. Personal averages exclude the current period. The training population supplies up to four groups of similar activity profiles using K-means, a method for grouping nearby values. After two earlier active periods the reference can include peer thresholds. Five earlier active periods give personal history its maximum weight of one half. The multipliers and windows are design choices. Training-wide thresholds and peer profiles are fixed before scoring.
- **Synthetic scenarios.** The default rates are 20%, 10%, 5%, 1% and 0.1%. They are test settings. The generator includes salary, merchant, charity, freelance, emergency, seasonal and returning accounts. Each seed changes payment sizes, activity and IDs. All scenarios share code and assumptions, so they cannot validate performance at a real bank.
- **Pooled training.** Both modes use adaptive thresholds. Use at least three independent files with consistent units and dates and at least five accounts per class per file. Two files work but leave only one source for inner validation. The loader rejects shared account or partner IDs and files with at least 80% overlap in the smaller set of unique time, amount and direction combinations. These checks cannot establish that generators or source populations are independent.
- **Selection.** The Phase 9 reference chooses among three logistic models using account folds within the training files. The newer method holds out entire training files internally and rebuilds the features for each fold. For each candidate it chooses the cutoff giving the highest minimum F2 across those files. Mean F2 breaks ties, then fewer alerts. It selects a candidate by worst F2 and then mean F2. With only one training file, internal validation shares feature transforms across account folds.
- **Calibration.** A sigmoid is a smooth curve that rescales model scores using training predictions. It changes the displayed score and corresponding cutoff together. The underlying decision uses the raw cutoff. Use `--calibrate` to request rescaling on the newer pooled bundle. If the curve is flat or decreasing, raw scores are retained. The account reference and single-file path keep their earlier calibration behaviour.
- **Outputs.** Read `validation.json` for results on held-out files. Read `selection.json` and `selected.json` for training comparisons and the final choice. The saved model uses all input files, so test it on a separate file. Tree models report overall feature importance, which does not explain any single account.

## What the tests showed

F2 combines precision (how many flags were correct) and recall (how many mules were found), with more weight on recall. It is different from overall accuracy.

### Phase 6 audit on the original D2 file

| Input group | Separate accounts | Separate networks | Later period |
|---|---:|---:|---:|
| Weekly | 98.77% | 98.79% | 94.50% |
| Daily | 98.65% | 99.15% | 96.23% |
| Both | 99.26% | 99.51% | 94.67% |
| Financial flow | 91.63% | 94.72% | 84.33% |
| Learned network values | 96.42% | 98.66% | 91.22% |
| Behaviour and flow | 99.26% | 99.64% | 97.22% |
| Behaviour and learned network values | 99.51% | 99.51% | 98.06% |
| All 66 inputs | 100% | 99.51% | 97.75% |

The network split separates every connected account, including external partners. If no valid split exists, the audit stops with an explanation. The time split trains on transactions before the 70th percentile timestamp and scores the remaining window separately. It had 411 returning owners. It measures later activity for the same file's labels, not future fraud onset. Network features are calculated separately in each partition. Embeddings already incorporate behavioural information.

### Phase 7 single-file transfer

Turning on adaptive thresholds reduced D2 → Small recall from 66% to 34%. Small → D2 F2 increased from 89.67% to 90.35%. This is why the single-file default stayed unchanged.

### Phases 9–11 on three original synthetic files

Each row tests one whole file after training on the other two. The two columns compare different selection procedures. Several settings change together, so the table cannot identify a single cause.

| Held-out file | Phase 9 reference F2 | All 15 candidates, selected model F2 | Selected classifier | False alarms | Missed mules |
|---|---:|---:|---|---:|---:|
| D2 | 87.45% | 84.57% | CatBoost, 50 inputs | 4 | 100 |
| Small | 94.29% | 55.74% | Random forest, 50 inputs | 397 | 0 |
| Timestamp matched | 92.66% | 96.49% | Logistic regression, 50 inputs | 21 | 18 |

The Brier score is the average squared difference between a predicted probability and the actual 0 or 1 label. Lower is better. For the selected classifiers, rescaling worsened it on every file, from 0.075 to 0.130 on D2, 0.399 to 0.631 on Small and 0.048 to 0.166 on Timestamp matched. Pooled calibration is therefore optional.

A separate stress test trained on the three original files and scored 300 newly generated owners (seed 45, 2% mules). The all-classifier search selected a model that found 3 of 6 mules and raised 65 false alarms. The Phase 9 reference found 0 of 6 and raised 17 false alarms. This small test has few positives and significant uncertainty. The results give no basis for assuming that a saved cutoff transfers safely between populations.

## Optional target cutoff adjustment

The three repository snapshots all scored 100% accuracy on the selected model's
within-file account split in this rerun. This leaves little room to measure
improvements there. The older tracked verdict CSV lacks current score fields.
Regenerate it with the runner before comparing results.

Train a source bundle normally. To evaluate a separate labelled target population run

```sh
python run_pipeline_all.py --input target.csv --model source/results/detector.joblib --retune --output trial
```

This freezes the estimator, feature transformations and probability mapping.
On a stratified 30% target sample (seed 42), choose the raw cutoff with the fewest
classification errors subject to missing no more positives than the original.
Break ties by fewer misses then proximity to the original. The remaining owners
supply both comparisons in metrics.json. The graph shares unlabelled context
within a snapshot. The source model is left intact. Use trial/results/adapted.joblib
only after reviewing errors and validating on fresh data. Normal prediction
does not read labels to adjust its cutoff.

| Source to target | Original accuracy | Adjusted accuracy | False alarms before / after | Misses before / after |
|---|---:|---:|---:|---:|
| Small to D2 | 80.14% | 81.01% | 121 / 113 | 17 / 19 |
| Matched to D2 | 86.76% | 84.32% | 43 / 91 | 49 / 18 |
| D2 to Small | 92.84% | 97.71% | 0 / 1 | 25 / 7 |
| Matched to Small | 77.65% | 98.28% | 78 / 5 | 0 / 1 |
| D2 to Matched | 93.14% | 92.26% | 4 / 3 | 43 / 50 |
| Small to Matched | 58.10% | 58.98% | 276 / 267 | 11 / 14 |

These exploratory comparisons used the default single-file source training
and synthetic uploads. Several cutoff strategies were explored on these files.
The recall constraint applies only to tuning owners. The results show why
automatic promotion is unsafe. Check population overlap and test on independent,
later statements before deployment.
