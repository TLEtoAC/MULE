# Fresh-population experiments

Run from the project root. The study needs no uploads. The reference check uses the three original synthetic uploads and previous accuracy results.

```sh
python3 -m detection.generalist_study
python3 -m detection.generalist_reference
python3 -m unittest discover -s tests
```

These are isolated batch experiments. No application model, threshold, or automatic routing between the original ensemble and the new models changes.

## Protocol

Each synthetic population has 250 accounts. Prevalence cycles through 2%, 10% and 20%, and statement duration alternates between 60 and 120 days. All samples come from the same generator.

| Purpose | Inclusive seed range |
|---|---|
| Training | 61000–61017 |
| Stacking meta-model | 62000–62005 |
| Threshold calibration | 63000–63011 |
| Adversarial training candidates | 64000–64005 |
| Development and selection | 18800–18805 |
| Hidden evaluation after selection | 65000–65005 |

Each model takes the highest score cutoff that covers at least 55% mean recall on calibration populations. Selection maximizes mean development accuracy among methods with at least 50% mean development recall. If none qualify, the fallback is highest balanced accuracy. All models and thresholds are frozen before hidden evaluation. Treat these hidden results as known in future studies.

## Methods in execution order

1. Train ExtraTrees on pooled transaction histories and transition frequencies.
2. Route by distance between unlabeled history quantiles and training populations. Combine three nearest specialists with the pooled model.
3. Balance each observed class within each population and add peer features.
4. Add receipt-to-debit matching over up to eight consecutive debits within 72 hours.
5. Assign positive accounts a candidate episode, refit episode trees and reassign twice. Blend maximum episode score with the relay model.
6. Upweight legitimate accounts with high out-of-bag risk.
7. Use percentile ranks within activity groups.
8. Estimate target prevalence by expectation maximization under a label-shift assumption.
9. Add daily and weekly shared-counterparty degrees and neighbouring accounts' relay activity to the history and relay classifier. This uses fixed time bins and full-batch information.
10. Combine four expert scores using distance from 0.5 as a confidence heuristic.
11. Learn logistic stacking weights on separate populations.
12. Generate additional populations and retain the highest-error examples per class and population for adversarial retraining.

## Interpretation

The selected temporal graph model at 0.25 scored 84.07% on development and 84.27% on hidden accounts. On hidden data it detected 89 of 160 mules with 165 false positives. Its macro recall was 53.67%, pooled recall 55.63%, precision 35.04% and balanced accuracy 70.74%. An all-negative rule reached 89.33% accuracy with zero recall.

| Hidden prevalence | Accuracy | Mean recall | FP | FN |
|---|---:|---:|---:|---:|
| 2% | 85.60% | 50% | 67 | 5 |
| 10% | 83.60% | 54% | 59 | 23 |
| 20% | 83.60% | 57% | 39 | 43 |

The original ensemble was trained on each of three original sources separately and scored each hidden population three times. Compare mean rates with the new models, which trained on synthetic populations and scored each target once. Raw error totals have different denominators. The gain includes a change of training distribution and cannot be attributed to graph features alone. The generator assigns relay episodes probabilistically to both classes. The study does not establish performance on other generators or real accounts.
