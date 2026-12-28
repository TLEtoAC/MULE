# Final batch methodology

## Frozen baseline

The frozen routing policy uses the original ensemble (80% ExtraTrees, 20% five-neighbour voting with a bounded Otsu cutoff) and Experiment 32 (`32_vote75`). Batches below 30 owners use the source classifier. The [README](../README.md#automatic-routing-for-frozen-prediction) describes routing and export. The later refinements remain research comparisons. All benchmarks use synthetic data.

The local reference export used Python 3.12.7, numpy 1.26.2, pandas 2.1.4, scipy 1.13.1, scikit-learn 1.8.0, torch 2.10.0, joblib 1.4.2. The input and model are local artifacts excluded from Git. The following SHA-256 digests identify the exact files used for verification. Rebuilds can differ at the byte level.

- `uploads/synthetic_mule_transactions_d2.csv` — `f3bb3aaf281b459cb997b2c2eec02dc659a3ab754c72fad467b2f3989f09287c`
- `results/routed.joblib` — `846f7de3d94f84c9b987f22de4002687d6a73de4a31baef8a1d1695112c70ef4`

## Bounded Otsu for Model A

Model A computes Otsu on the unlabelled batch and clips the cutoff to [0.485, 0.655]. With negligible score variation it uses 0.5. The router still sends batches below 30 owners to the source classifier. Existing bundles need no retraining. Only Model A decisions outside the bounds can change. Experiment 32 keeps its fixed threshold.

Run `python -m detection.bounded_otsu` and then `python -m detection.otsu_calibration` with the three original uploads and the installed D2 bundle. The first command reconstructs the standard and manual controls. The second tests 7,474 bound pairs on 18 calibration batches, preserving the six original cutoffs. It minimizes errors, breaking ties by fewer misses and then wider bounds. The 30 separate test batches each contain 200 synthetic owners. The results in `otsu_prevalence_results.csv` apply to this generator family. The original mixed decisions are checked separately in `otsu_original_replay.csv`.

## From statements to review

1. Use owner, counterparty, timestamp, direction and nonnegative amount. Sort statements by time. Keep labels outside all model inputs. Each account receives one score per batch.
2. Compute parallel evidence for each owner. The burst detector considers subsets of up to four of the next six debits within 72 hours and evaluates how unusual the split is relative to normal payment sizes and rates. The financial forest combines history, cash-flow allocation, retention, partial transport and shared-counterparty statistics. The curriculum forest introduces progressively harder examples. The temporal network updates account representations from weekly counterparty messages.
3. Fit the base models on 18 training populations. Fit standardized logistic regression on a separate 12 populations to combine the four scores into a compact score. A second standardized logistic regression combines burst, financial, temporal motif and broad ensemble scores. The broad ensemble incorporates sequence, financial, graph and robustness models. Generate its intermediate training scores with four population-disjoint folds.
4. Compute 0.75 times the compact score plus 0.25 times the second score. Flag scores at or above 0.23345296006138277. This is a review signal. Precision on the last test was 38.34%, so a flag alone cannot establish wrongdoing.
5. The frozen cutoff came from 12 calibration populations and the original development comparison. The new tests leave it fixed. See DEEP_STUDY.md for the original selection.

## Further experiments

Run from the repository root with the detection dependencies installed.

```sh
python3 -m detection.relay_study
python3 -m detection.relay_final
python3 -m unittest discover -s tests
```

The first runner compares likelihood, rank pooling, constrained stacking, batch adjustments and blends. The second tests direct multiscale filters, deep sets, attention pooling, forward versus reversed histories and reduced-weight blends. Both use the same 36 development populations, including the previous study's 24 test populations. The later four rounds failed to improve development accuracy while preserving the incumbent's mean recall. Ranking files include repeated controls. No test labels set thresholds.

The challenger gained 0.15 percentage points in accuracy across seeds 91000–91047. This gain did not repeat across seeds 95000–95059. The final 15,000 accounts contained 1,600 mules. Experiment 32 detected 991, missed 609 and generated 1,594 false alarms. The challenger detected 990, missed 610 and generated 1,596 false alarms. Its accuracy change was −0.02 percentage points with a paired 95% bootstrap interval from −0.127 to +0.087. Resampling preserves the six prevalence and horizon combinations. Recall averages give equal weight to each population. Pooled recall gives equal weight to each mule.

All final test populations share one simulator. An always-negative classifier scores 89.33% accuracy and zero recall. More evidence requires independently labeled populations with different mechanisms. Neither result estimates production accuracy.
