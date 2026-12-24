# Phase 2 state-wise entropy study

Run each source with the same uploads as the [duration study](COMBINED_DURATIONS.md).

```sh
for source in D2 Small Matched; do
  python3 -m detection.stage1_study "$source" --entropy --output "$source.csv"
done
python3 run_pipeline_all.py --input source.csv --entropy-variant incoming --output train
python3 run_pipeline_all.py --input target.csv --model train/results/detector.joblib --output replay
```

For each daily and weekly smoothed five-state matrix P, use stationary weights π
to calculate the probability of predecessor j given current state i as
π[j] P[j,i] / π[i]. Apply Shannon entropy using natural logs to each reverse
row (incoming) and each original row (outgoing). Their stationary averages
coincide, so retain individual rows. Difference is incoming minus outgoing.
Selected variants use S2, S3 and S5. The six variants add 10, 10, 20, 10, 6 and
12 features respectively. All use the full TPM before supervised cell selection.
Only the added features change. Each model refits its source-only F2 cutoff.

Tables use uncalibrated probabilities and the frozen source cutoff. Rates are
means over transfers and counts sum repeated decisions. Audit covers all six
ordered file pairs. Stress and fresh each cover 18 transfers to synthetic
populations with different seeds, prevalence and observation windows. Within
uses three held-out source splits. FP at 90% recall uses labels to diagnose
ranking only. Lower Brier indicates better probability estimates.
[Full results](entropy_results.csv) include K-means calibration and GMM and
hybrid thresholds on transfers.

## Audit

| Variant | Accuracy | Recall | F2 | FP | FN | Brier | FP at 90% recall | AP |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline | 80.88% | 96.76% | 88.92% | 588 | 73 | 0.1548 | 323 | 0.9137 |
| incoming | 86.28% | 96.72% | 92.44% | 462 | 74 | 0.1407 | 311 | 0.9191 |
| outgoing | 83.68% | 96.94% | 90.65% | 524 | 69 | 0.1460 | 310 | 0.9181 |
| both | 86.81% | 96.57% | 92.68% | 447 | 73 | 0.1385 | 304 | 0.9210 |
| difference | 82.72% | 97.03% | 90.17% | 550 | 67 | 0.1490 | 316 | 0.9185 |
| selected-incoming | 81.49% | 96.81% | 89.47% | 584 | 72 | 0.1533 | 335 | 0.9141 |
| selected-both | 80.50% | 96.89% | 89.14% | 618 | 70 | 0.1567 | 348 | 0.9121 |

## Stress

| Variant | Accuracy | Recall | F2 | FP | FN | Brier | FP at 90% recall | AP |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline | 60.64% | 42.89% | 21.16% | 1485 | 286 | 0.3605 | 3219 | 0.1357 |
| incoming | 63.18% | 40.22% | 20.31% | 1359 | 298 | 0.3502 | 3162 | 0.1377 |
| outgoing | 61.89% | 39.44% | 20.06% | 1419 | 296 | 0.3520 | 3159 | 0.1367 |
| both | 63.40% | 37.78% | 19.04% | 1339 | 308 | 0.3459 | 3154 | 0.1381 |
| difference | 60.91% | 42.44% | 20.78% | 1470 | 289 | 0.3566 | 3213 | 0.1383 |
| selected-incoming | 60.51% | 41.56% | 20.76% | 1488 | 289 | 0.3598 | 3225 | 0.1363 |
| selected-both | 60.27% | 40.33% | 20.49% | 1497 | 291 | 0.3574 | 3210 | 0.1372 |

## Fresh

| Variant | Accuracy | Recall | F2 | FP | FN | Brier | FP at 90% recall | AP |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline | 65.02% | 42.33% | 24.09% | 1296 | 278 | 0.3150 | 3073 | 0.1623 |
| incoming | 68.53% | 39.89% | 23.25% | 1121 | 295 | 0.3040 | 2988 | 0.1633 |
| outgoing | 66.62% | 41.00% | 23.58% | 1215 | 287 | 0.3061 | 3017 | 0.1625 |
| both | 68.91% | 38.56% | 22.45% | 1096 | 303 | 0.3000 | 2954 | 0.1628 |
| difference | 65.20% | 40.44% | 23.22% | 1282 | 284 | 0.3138 | 3004 | 0.1598 |
| selected-incoming | 64.89% | 43.22% | 24.14% | 1302 | 278 | 0.3148 | 3052 | 0.1616 |
| selected-both | 64.58% | 43.00% | 23.85% | 1314 | 280 | 0.3131 | 3043 | 0.1618 |

## Within

| Variant | Accuracy | Recall | F2 | FP | FN | Brier | FP at 90% recall | AP |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline | 99.66% | 100.00% | 99.88% | 3 | 0 | 0.0040 | 1 | 0.9997 |
| incoming | 99.66% | 100.00% | 99.88% | 3 | 0 | 0.0038 | 0 | 0.9999 |
| outgoing | 99.66% | 100.00% | 99.88% | 3 | 0 | 0.0039 | 0 | 0.9998 |
| both | 99.66% | 100.00% | 99.88% | 3 | 0 | 0.0038 | 0 | 0.9999 |
| difference | 99.43% | 100.00% | 99.79% | 5 | 0 | 0.0040 | 1 | 0.9995 |
| selected-incoming | 99.66% | 100.00% | 99.88% | 3 | 0 | 0.0039 | 0 | 0.9998 |
| selected-both | 99.66% | 100.00% | 99.88% | 3 | 0 | 0.0038 | 0 | 0.9998 |

## Interpretation

Both directions improved raw fixed accuracy on all six audit transfers.
Matched → Small contributed 101 of 141 fewer false positives. The same
73 total misses are distributed differently, explaining the slight drop
in mean recall. The Brier score and false positives at matched recall also
improved across all three transfer cohorts, but the frozen cutoff missed
22 more mules on stress and 25 more on fresh. These synthetic results need
independent validation before deployment.

Threshold choice matters. With raw GMM, both directions increased audit false
positives from 247 to 327 while reducing misses from 231 to 180. With raw
hybrid, false positives fell from 441 to 402 and misses from 109 to 101.
With K-means calibration and a fixed cutoff, both directions achieved the
best audit F2 (92.70%), with 481 false positives and 63 misses.
