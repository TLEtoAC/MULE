# Choosing a cutoff for unlabelled statements

Use a trusted frozen detector. The default remains its saved raw cutoff. None of the
experimental methods updates model weights, Markov limits or calibration. Decisions
use raw scores. The displayed cutoff and score receive the same calibration transform.

```sh
python run_pipeline_all.py --model source/results/detector.joblib --input unseen.csv --profile --threshold gmm --output trial
python -m detection.learn_cutoff source/results/detector.joblib history/*.csv --output learned.joblib
python run_pipeline_all.py --model learned.joblib --threshold learned --input unseen.csv --output learned-run
python -m detection.compare_thresholds learned.joblib labelled_test/*.csv --output comparison.csv
```

The backend accepts the same method names through MULE_THRESHOLD when MULE_MODEL
points to a bundle. Changing the setting affects subsequent uploads. Results include
the policy, original and applied raw cutoffs and fallback reason in metrics.json
under evaluation.threshold_policy for experimental runs. The supervised --retune
option requires target labels and cannot be combined with these methods.

## Phase 1. Profile the population

--profile writes results/population.json. The 124 summaries include means and
standard deviations of 42 behavioural and eight flow features, single-period and
uniform-vector rates, account count, observation span, amount and timing statistics,
multi-hop rate, score quantiles, dispersion, shape and histogram entropy. Undefined
moments or missing gaps use zero. No owner IDs or target labels enter the regressor.
Use a frozen source for deployment. Profiling a training run includes in-sample scores.

## Phase 2. Compare unlabelled rules

All rules flag scores at or above their cutoff. Fewer than 30 accounts or a score
range below 1e-8 triggers the fixed cutoff. These are engineering choices.

- **fixed** uses the source cutoff.
- **otsu** maximizes between-group variance at a distinct score gap.
- **gmm** uses the weighted density intersection between two Gaussian means.
  It falls back when two components do not improve BIC or the boundary is ambiguous.
  Components can represent ordinary customer segments.
- **evt** fits a generalized Pareto distribution above the 90th percentile to
  estimate the 99th. Insufficient or unstable tails use the source cutoff.
- **percentile** uses the 95th percentile. Ties can flag more than 5%.

## Phase 3. Learn a cutoff per frozen detector

Use six or more separate labelled historical files, each with at least 30 owners,
five per class and varied scores. More diverse independent cohorts are preferable.
Keep the original detector's training population and evaluation populations separate
from these histories. The trainer checks overlap among histories only. The operator
must establish independence from the detector source and test files.

Each historical file supplies one training row. Its target is the raw cutoff
maximizing F2 on that file. Inputs combine the 124 summaries with GMM parameters,
separation, BIC gain and intersection. Five-fold cross-validation across files
selects ridge regression, random forest or optional CatBoost by mean absolute
cutoff error. The selected estimator is refit on all historical files. Use
--catboost with CatBoost installed for training and retain the dependency for
loading a CatBoost bundle. The original model stays intact.

The learned method falls back if the nearest standardized historical profile is
farther than 1.5 times the 95th percentile of historical leave-one-out nearest
distances. This heuristic can miss changes in the relationship between scores and
labels. A supported profile does not guarantee improved performance.

## Dynamic hybrid

Pass --threshold hybrid with a learned bundle or set MULE_THRESHOLD=hybrid
and MULE_MODEL to the learned bundle for uploads. The weights change with
the unlabelled snapshot. They are heuristics, not calibrated probabilities.

- GMM strength G is (1 − exp(−BIC gain / owners)) × separation / (1 + separation).
  An unsupported intersection receives zero weight.
- Learned support L is max(0, 1 − nearest historical distance / radius).
  If the radius is zero only an exact match receives support.
- The saved cutoff receives residual strength (1 − G)(1 − L).
  Normalize all three strengths to sum to one and average the raw cutoffs.
  If both signals are unsupported, use the saved cutoff alone.

Inspect evaluation.threshold_policy in metrics.json for the actual weights,
cutoffs and any exclusion. The method requires no labels on the upload.

On the six audit comparisons, all learned weights were zero because the
populations were outside historical support. Gains there came from blending
GMM with the saved cutoff. Mean recall rose when weighting each comparison
equally, but pooled recall fell from 1495/1640 (91.16%) to 1484/1640 (90.49%).
The hybrid missed 11 additional positives while avoiding 104 false alarms.
On 48 generated transfers where the learned predictor was supported, mean
accuracy reached 57.56%, recall 58.84% and F2 36.62%. The zero-positive
tests produced 527 false alarms. Keep the hybrid experimental.

## Reproducible synthetic comparison

Install detection/boosting-requirements.txt for the optional comparison including
CatBoost. Run the following from the project root with a fresh output directory.

```sh
python -m detection.threshold_study --uploads uploads --output study --catboost
```

[Per-run results](threshold_results.csv) include raw cutoffs, fallbacks and
confusion counts. Each original file trains its own detector with the existing
split. A fourth detector uses 500 generated owners at 20% prevalence, seed 701.
For each detector 36 scenario files (seeds 1000–1035) train its cutoff regressor.
They use 120–180 accounts, rates from 2.5% to 50% and 45, 75 or 120 days.
Ridge won for D2 and Matched, forest for Small and CatBoost for Generated.
The 12 generated evaluation files use different seeds and 60 or 105 days.
They share the same generator, so these are exploratory tests. The same target
populations recur across detectors. Averages give each source-target pair equal weight.

### Same audit accounts as the earlier supervised study

The six original source-target pairs use the same approximately 70% target audit
accounts as --retune. Only retuned uses labels from the remaining 30% to adjust
its cutoff. Unlabelled policies see the full target score distribution. FP and FN
are summed across 3,458 evaluations, including repeated owners.

| Method | Accuracy | Precision | Recall | F2 | FP | FN |
|---|---:|---:|---:|---:|---:|---:|
| Fixed | 81.44% | 77.69% | 88.72% | 84.02% | 522 | 145 |
| Otsu | 81.28% | 76.98% | 88.92% | 84.11% | 522 | 149 |
| GMM | 86.81% | 87.88% | 84.95% | 85.04% | 217 | 306 |
| EVT | 63.22% | 85.20% | 18.34% | 18.07% | 151 | 1,236 |
| Percentile | 62.05% | 87.58% | 15.87% | 18.80% | 37 | 1,430 |
| Learned | 81.44% | 77.69% | 88.72% | 84.02% | 522 | 145 |
| Dynamic hybrid | 85.22% | 82.73% | 91.32% | 88.62% | 418 | 156 |
| Supervised retuning | 85.43% | 83.99% | 93.59% | 90.78% | 480 | 109 |

GMM removed 305 false alarms but missed 161 additional positives. Learned fell
back on all six original pairs. No unlabelled method consistently improved both
accuracy and recall across the experiments.

### Additional checks

- **uploads** uses every target owner across the six pairs. Fixed accuracy was
  81.73% and GMM reached 86.93%. Learned used the source cutoff every time.
- **generated** covers 48 comparisons. Learned activated in all 48. Versus fixed,
  mean F2 rose from 30.06% to 43.33% and recall from 51.27% to 69.12%.
  Accuracy fell from 57.38% to 54.25%.
- **zero** uses only negative owners from seeds 2000 and 2001 across four models.
  Of 1,152 evaluations, fixed produced 539 false alarms, learned 559 and GMM 564.
  Recall and F2 are undefined here. A score split can flag legitimate accounts
  even when no mules exist.
- **reverse** evaluates the generated source on the three original files separately.

Keep fixed as the default pending independent validation on representative bank
populations. Use the comparison command for retrospective tests with known labels.
