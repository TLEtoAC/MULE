# Five-state duration experiments on Phase 2

Each experiment adds one block to the original Phase 2 features. The nine-state
model and its cross-frequency differences are excluded from the classifier.
The default pipeline is unchanged. See [implementation](semimarkov.py) and
[per-transfer results](semimarkov_results.csv).

## Training and inference

```bash
python run_pipeline_all.py --input source.csv --duration-variant daily --output daily
python run_pipeline_all.py --input source.csv --stage1-phase 5 --cluster-method kmeans --duration-variant selected --output selected
python run_pipeline_all.py --input unseen.csv --model selected/results/detector.joblib --output replay
```

A variant alone selects Phase 2. With Phase 5 it selects feature phase 2.
Use a fresh output directory per run. The saved bundle includes the variant,
source thresholds, any duration prior or selected columns, classifier and
optional calibrator. Replay needs no labels. For GMM add `--threshold gmm`.
For hybrid, first fit a [policy](THRESHOLDS.md) on independent historical
populations for that exact score model.

## Evidence and assumptions

For each owner and frequency use the original five states in the original
priority order. A run of S2, S2, S3 contributes one S2 self-transition, one
S2 to S3 transition and one completed S2 holding time of two periods. The last
run has no observed destination. The first run can be truncated at the start
of the file. The following separate exports appear under the output's results
directory. Each matrix file includes 25 daily cells and 25 weekly cells per owner.

| File | Meaning |
|---|---|
| transition_matrices.csv | Smoothed Phase 2 probabilities including self-transitions |
| duration_matrices.csv | Raw mean completed run length by origin and destination in days or weeks |
| support_matrices.csv | Completed exit count for each duration cell |
| duration_features.csv | Actual additional classifier inputs after variant-specific transformations |

Matrix columns end in the one-based origin and destination. Duration and support
diagonals are zero. A raw duration of zero denotes no observed exit. This study
uses empirical holding-time features and does not fit a full semi-Markov likelihood.

| CLI variant | Additional inputs |
|---|---|
| both | 50 raw duration cells |
| daily | 25 daily duration cells |
| support | Raw durations plus log(1 + support) |
| bayesian | (N × D + 5 × prior) / (N + 5) per cell. Prior is the pooled training exit mean with fallback to origin mean, calendar mean, then one period. |
| relative | Log ratio of the smoothed duration to its source prior. Unsupported cells map to zero. |
| selected | Up to six raw durations per calendar with the most distinct source training owners exhibiting that exit |
| distributions | Per origin and frequency, median, population standard deviation, maximum, fraction lasting one period and fraction lasting at most three. No completed runs map to zeros. |
| censored | Per frequency, trailing idle periods, length of last active run, whether it is still open and five state-specific terminal ages |

Only the censored variant assumes continuous observation from the last transaction
through a common endpoint. It counts calendar boundaries since the last entry.
The benchmark uses the latest timestamp in each snapshot. Supply a known endpoint
with `--observation-end` for each run when available. If account closure or missing
coverage can explain the gap, this signal may mislead. The terminal run never
enters the completed-run matrix.

## Results

The same three source files, seed 42 owner splits, six cross-file audit subsets
and 18 generated stress transfers are used as in [Stage 1](STAGE1.md).
Raw and K-means-calibrated scores are evaluated separately. Fixed means each
classifier keeps its own out-of-fold F2 cutoff. GMM and hybrid use unlabelled
target scores. Hybrid is refitted on 36 historical generated populations per
model. Training-only duration references and coverage rankings are shared across
inner folds. No target labels select features or cutoffs. The fp90 diagnostic
uses labels retrospectively to compare ranking at at least 90% recall.

### Raw scores with source cutoffs

Rates are means across transfers. Error counts sum the 3,458 audit decisions,
including repeated target owners. Stress recall averages the 18 generated tests.

| Experiment | Accuracy | Recall | F2 | Brier ↓ | FP | FN | Stress recall |
|---|---:|---:|---:|---:|---:|---:|---:|
| Phase 2 | 80.88% | 96.76% | 88.92% | .1548 | 588 | 73 | 42.89% |
| Both | 83.61% | 96.34% | 90.06% | .1592 | 512 | 78 | 34.67% |
| Daily | 84.91% | 96.21% | 90.69% | .1478 | 470 | 81 | 33.22% |
| Support | 83.26% | 97.24% | 90.61% | .1659 | 554 | 58 | 34.22% |
| Bayesian | 84.99% | 96.08% | 90.60% | .1363 | 460 | 88 | 49.78% |
| Relative | 82.20% | 96.22% | 88.86% | .1426 | 516 | 85 | 52.00% |
| Selected | 83.33% | 96.35% | 89.74% | .1490 | 504 | 82 | 36.67% |
| Distributions | 84.86% | 95.09% | 90.04% | .1569 | 462 | 93 | 39.11% |
| Censored | 85.42% | 90.70% | 88.45% | .1316 | 432 | 145 | 30.67% |

Daily durations had the lowest log loss (.7207 versus .8036). Support reduced
both error counts on the uploads, but missed 328 versus 286 on generated tests.
Relative durations reduced retrospective false alarms at matched recall from
323 to 275 on uploads and from 3,219 to 3,135 on generated tests. With source
cutoffs they increased generated false alarms from 1,485 to 1,645.

### Selected durations with alternative calibration and decision rules

| Configuration | Accuracy | Recall | FP | FN |
|---|---:|---:|---:|---:|
| Phase 2 + GMM | 88.00% | 86.99% | 247 | 231 |
| Selected + GMM | 88.42% | 91.23% | 272 | 180 |
| Phase 2 + K-means + hybrid | 85.44% | 95.64% | 465 | 94 |
| Selected + K-means + hybrid | 85.91% | 96.27% | 432 | 84 |

The last comparison reversed on stress recall (50.00% to 46.44%).
The six cross-file comparisons reuse three synthetic datasets explored in earlier
experiments. These results do not establish a production winner.

## Reproduce

```bash
for source in D2 Matched Small; do
  python -m detection.stage1_study "$source" --durations --output "$source.csv"
done
python -m unittest discover -s tests
```

Each source produces 450 rows. Combine in the order shown with one header.
Within-file tests use only the source cutoff. Each cross-file and generated
test has three decision rules sharing the same probability scores.

## Follow-up experiments

The [combined duration study](COMBINED_DURATIONS.md) compares selection,
Bayesian smoothing and population-relative normalization in isolation and
together, including additional calendar, prior strength and coverage variants.
