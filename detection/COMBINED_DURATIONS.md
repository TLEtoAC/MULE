# Combining five-state durations

This study compares [Phase 2 and its eight duration variants](SEMIMARKOV.md)
with 11 new configurations. All experiments use the same five-state daily and
weekly calendars. The original runner remains the default.

## Reproduction

```bash
python run_pipeline_all.py --input source.csv --duration-variant combined --output train
python run_pipeline_all.py --input unseen.csv --model train/results/detector.joblib --output replay
for source in D2 Matched Small; do
  python -m detection.stage1_study "$source" --combinations --output "$source.csv"
done
```

Add `--stage1-phase 5 --cluster-method kmeans` when training to enable
behavioural cluster calibration. For hybrid inference fit a new policy using
[historical populations](THRESHOLDS.md) for that bundle. Each input file's
observation window and units should be comparable. See [all results](combined_duration_results.csv).

## What changes

Let D denote a completed mean holding time, N the corresponding exit count,
and R the training population mean for the same frequency and state pair.
The combined feature is

$$
z = \log\left(\frac{N D + \alpha R}{(N+\alpha)R}\right).
$$

An unobserved exit maps to zero log deviation. The selected cells are ranked by
the number of source training owners who exhibit that exit. The saved model
retains the selected keys and reference values. Selection uses no target
labels or target frequency rankings. Raw probability, duration and support
matrices remain separate from the transformed classifier inputs.

| Technique | All cells | Up to six per calendar |
|---|---|---|
| Raw duration, zero for missing | both | selected |
| Bayesian smoothing | bayesian | selected-bayesian |
| Relative only, missing imputed at R | normalized | selected-normalized |
| Bayesian smoothing then relative normalization | relative | combined |

The prior contributes five pseudo-exits by default. The following variations
change one aspect of the combined method at a time.

| Variant | Change |
|---|---|
| combined-daily, combined-weekly | Only use the indicated calendar |
| combined-weak, combined-strong | Use one or twenty pseudo-exits |
| combined-top3, combined-top9 | Keep up to three or nine cells per calendar |
| combined-support | Append log(1 + N) for the selected cells |

## How to read the study

The 20 configurations include Phase 2, the eight previous variants and the
11 new variants. Each has raw and K-means calibrated scores. Compare each
against the same calibration and cutoff rule. Fixed uses each model's own
source-trained F2 cutoff. GMM and hybrid see the whole unlabelled snapshot.
The hybrid policy is refitted on 36 historical populations per score model.

The audit uses the six original directed transfers. Stress uses the previous
six synthetic populations. Fresh uses six new seeds 7800–7805, 250 owners each,
with 2%, 10% or 20% positives over 60 or 120 days. Both generated groups use
the same simulator, each scored from three sources. Within-file results use
the fixed cutoff only. There are 1,720 rows per training source. Rates are
means over transfers, while FP and FN sum repeated decisions. The fp90 column
uses labels retrospectively and cannot set a cutoff at inference.

The study is exploratory. Choosing configurations after viewing these results
requires separate validation before deployment.

## Findings

### Phase 2, raw probabilities and source-trained cutoffs

The first six metrics use the original audit transfers. The last two show
F2 on the previously used stress seeds and the new seeds. Lower Brier is better.

| Duration block | Accuracy | Recall | F2 | Brier | FP | FN | Stress F2 | Fresh F2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline | 80.88% | 96.76% | 88.92% | 0.1548 | 588 | 73 | 21.16% | 24.09% |
| bayesian | 84.99% | 96.08% | 90.60% | 0.1363 | 460 | 88 | 23.70% | 25.44% |
| both | 83.61% | 96.34% | 90.06% | 0.1592 | 512 | 78 | 17.22% | 21.14% |
| censored | 85.42% | 90.70% | 88.45% | 0.1316 | 432 | 145 | 14.73% | 16.79% |
| combined | 84.01% | 95.67% | 90.02% | 0.1539 | 493 | 93 | 18.17% | 22.07% |
| combined-daily | 86.76% | 94.67% | 91.33% | 0.1466 | 423 | 94 | 17.62% | 21.57% |
| combined-strong | 81.14% | 95.76% | 87.98% | 0.1681 | 555 | 91 | 19.18% | 22.90% |
| combined-support | 82.12% | 96.85% | 89.34% | 0.1609 | 553 | 71 | 18.26% | 21.64% |
| combined-top3 | 80.40% | 96.08% | 88.01% | 0.1590 | 581 | 88 | 21.07% | 23.44% |
| combined-top9 | 85.11% | 95.25% | 90.62% | 0.1523 | 466 | 98 | 18.60% | 22.91% |
| combined-weak | 85.10% | 95.55% | 90.87% | 0.1469 | 465 | 100 | 17.86% | 21.66% |
| combined-weekly | 83.16% | 96.30% | 90.07% | 0.1643 | 536 | 79 | 18.70% | 22.84% |
| daily | 84.91% | 96.21% | 90.69% | 0.1478 | 470 | 81 | 16.29% | 20.51% |
| distributions | 84.86% | 95.09% | 90.04% | 0.1569 | 462 | 93 | 20.08% | 21.41% |
| normalized | 86.51% | 95.41% | 91.72% | 0.1420 | 423 | 103 | 21.92% | 24.42% |
| relative | 82.20% | 96.22% | 88.86% | 0.1426 | 516 | 85 | 24.70% | 25.61% |
| selected | 83.33% | 96.35% | 89.74% | 0.1490 | 504 | 82 | 18.52% | 22.36% |
| selected-bayesian | 85.98% | 95.16% | 91.55% | 0.1457 | 454 | 100 | 17.85% | 21.79% |
| selected-normalized | 85.58% | 95.37% | 91.23% | 0.1479 | 453 | 104 | 17.36% | 21.27% |
| support | 83.26% | 97.24% | 90.61% | 0.1659 | 554 | 58 | 17.60% | 20.57% |

**Probability estimation.** Daily-only combination lowered Brier on audit,
stress and fresh from .1548/.3605/.3150 to .1466/.3528/.3081. Audit average
precision rose from .9137 to .9242. But false alarms at retrospectively matched
90% recall increased from 323 to 334. At source cutoffs, fresh misses increased
from 278 to 307. The gain in average accuracy includes a real recall cost.

**Decision quality.** Normalization alone, with no smoothing or selection,
improved mean F2 across all three groups while reducing both types of error
on both generated groups. Its fresh Brier worsened from .3150 to .3369.
Bayesian smoothing alone also improved F2 in all three groups. It caught more
positives on both generated groups but triggered more false alarms.

### Changing the decision rule

| Audit configuration | Accuracy | Recall | F2 | FP | FN |
|---|---:|---:|---:|---:|---:|
| Phase 2 + K-means + hybrid | 85.44% | 95.64% | 91.18% | 465 | 94 |
| Selected + K-means + hybrid | 85.91% | 96.27% | 91.27% | 432 | 84 |
| Combined + K-means + hybrid | 83.00% | 95.20% | 88.75% | 495 | 108 |
| Combined daily + K-means + hybrid | 85.74% | 94.51% | 90.41% | 428 | 115 |
| Phase 2 + GMM cutoff | 88.00% | 86.99% | 87.15% | 247 | 231 |
| Selected + GMM cutoff | 88.42% | 91.23% | 89.78% | 272 | 180 |

The previous selected-duration GMM configuration led audit accuracy, and
Phase 2 with K-means and a source cutoff led audit F2 (91.84%). None of the
new combinations consistently improved both accuracy and recall over the
matching Phase 2 baseline across audit, stress and fresh. Compare the same
decision rule and calibration before attributing gains to duration features.
All 1,350 historical rows were checked against the earlier study.
