# Stage 1 experiments

These experiments isolate account scoring. The default detector is unchanged.
Only historical source labels train the score and calibration models. A saved
bundle accepts a new unlabelled file. Keep the same units and time conventions.

## Run and replay

From the repository root, train one configuration per output directory.

```bash
python run_pipeline_all.py --input source.csv --stage1-phase 4 --output durations
python run_pipeline_all.py --input source.csv --stage1-phase 5 --feature-phase 2 --cluster-method kmeans --output cluster
python run_pipeline_all.py --model cluster/results/detector.joblib --input unseen.csv --output replay
python run_pipeline_all.py --model cluster/results/detector.joblib --input unseen.csv --threshold gmm --output gmm
```

For hybrid scoring, attach a policy to the new bundle with
[the historical population procedure](THRESHOLDS.md). Refit the policy after
changing the score model. The runner retains the original review paths and
graph exports. Account decisions come only from the requested Stage 1 model.
The Markov CSV includes the classifier's raw probability and the probability
used for decisions. Feature contributions describe raw logistic log odds.
They do not include cluster calibration.

## Feature blocks

Phases 0–4 are cumulative. See [stage1.py](stage1.py).

- **0** reproduces the original 42-feature classifier and raw probability.
- **1** adds incoming share, incoming-to-outgoing frequency, adjacent forwarding
  within 1, 6 and 24 hours, similar-amount forwarding within 24 hours and log
  entry count. Similarity requires the smaller amount to exceed 80% of the larger.
  Tied timestamps provide no direction evidence. Adjacency is a proxy for order.
- **2** evaluates all 36 remaining five-state transition probabilities. Keep up
  to 12 by absolute correlation with the source labels. Recompute this selection
  within classifier training folds. Constant cells are excluded.
- **3** retains the five-state inputs and adds two nine-state TPMs and stationary
  vectors. S6 represents high inflow and outflow, S7 high inflow and frequency,
  S8 high outflow and frequency, and S9 all three. S1–S5 cover ordinary activity,
  inflow only, outflow only, frequency only and inactivity. Each row borrows five
  transitions from a source population prior. The prior pools observed counts
  and adds one uniform pseudo-observation per row. From this phase onwards,
  standardized features are clipped to ±5 because some rare transitions had
  near-zero source variance and produced extreme scores on transfer.
- **4** adds daily and weekly 9 × 9 duration matrices and nine absolute
  daily-weekly differences between corresponding stationary probabilities.
  D[i,j] is the mean run length in state i before an observed exit to j.
  For S2, S2, S2, S3 the observed D[2,3] is three periods. A final run with
  no observed exit is excluded. A first run may begin before the observed window.
  Zero means no observed exit, including the diagonal. Durations are in days
  or weeks and never normalized into a TPM. The separate CSV has one row per
  account and 162 named cells, e.g. daily_duration_2_3. These are empirical
  semi-Markov holding-time features, not fitted duration distributions.

## Phase 5 calibration

Select `--feature-phase` from 0 to 4 (default 4). The study tests 1, 2 and 4.
Choose logistic C from 0.2, 0.02 and 0.002 by minimum out-of-fold Brier loss.
[Calibration](cluster_calibration.py) uses source out-of-fold scores and the
standardized original 42 behavioural features for grouping.

| Option | Mapping |
|---|---|
| sigmoid | Global logistic mapping of raw log odds |
| isotonic | Global monotone stepwise fit clipped at the endpoints |
| kmeans | Local sigmoid in the closest cluster |
| soft | Diagonal Gaussian mixture with membership-weighted local sigmoids |
| blend (default) | Soft mixture with additional shrinkage toward the global sigmoid |

Use up to four clusters, bounded by distinct profiles and one cluster per 30
training owners. Below 60 owners or two distinct profiles use global calibration.
A cluster needs weighted support of at least five per class and a positive
sigmoid slope. Otherwise its mapping falls back to global. In blend mode the
local weight is m/(m+20), where m is the smaller weighted class count.
A non-increasing global sigmoid falls back to raw scores. These are design
choices. A cluster assigned to an unfamiliar owner can still be unreliable.

The calibration layer is cross-fitted to pick a source F2 cutoff. Inner folds
share source population limits, priors and the selected C. This is not a fully
nested validation estimate. Outer source test and target evaluation labels
never fit the classifier or its calibrator.

## Results and limitations

Each row below averages six transfers between D2, Small and Matched using
the same audit owners as the [cutoff study](THRESHOLDS.md). FP and FN are
totals over 3,458 decisions, including repeated target owners. Lower Brier
and log loss are better. Each configuration uses its own source F2 cutoff.

| Phase | Accuracy | Recall | Average precision | Brier | Log loss | FP | FN |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0 original | 76.57% | 95.66% | 88.59% | .1692 | 1.0771 | 700 | 98 |
| 1 events | 81.39% | 96.58% | 90.99% | .1473 | .8871 | 579 | 77 |
| 2 transitions | 80.88% | 96.76% | 91.37% | .1548 | .8036 | 588 | 73 |
| 3 expanded | 73.83% | 89.51% | 83.02% | .1937 | .8368 | 673 | 238 |
| 4 durations | 69.67% | 90.11% | 81.42% | .2002 | .8658 | 778 | 220 |
| 5 blend on 4 | 67.43% | 91.26% | 79.97% | .2382 | 1.2189 | 844 | 194 |
| 5 K-means on 2 | 85.31% | 96.66% | 90.95% | .1600 | 1.0777 | 496 | 71 |

On Phase 2 features, sigmoid, isotonic, K-means, soft and blend produced
Brier losses of .1555, .1569, .1600, .1620 and .1602 respectively.
K-means improved decisions at the learned cutoff while worsening probability
error versus raw Phase 2. Phase 1 with global sigmoid achieved .1414 Brier
but log loss rose to 1.1426. No single variant dominates.

| Six transfers | Accuracy | Recall | F2 | FP | FN |
|---|---:|---:|---:|---:|---:|
| Existing full detector, GMM | 86.81% | 84.95% | 85.04% | 217 | 306 |
| Existing full detector, hybrid | 85.22% | 91.32% | 88.62% | 418 | 156 |
| Phase 2 + K-means, GMM | 85.94% | 93.24% | 89.68% | 385 | 148 |
| Phase 2 + K-means, hybrid | 85.44% | 95.64% | 91.18% | 465 | 94 |

The existing full-detector rows are from [the prior benchmark](threshold_results.csv).
They include model selection across feature families. Compare Phase 0 for
the isolated behavioural baseline. Cluster calibration and GMM cutoff selection
are separate operations. The hybrid policy is refitted per score model using
36 generated historical populations. Dynamic rules see all target scores before
evaluation on the audit subset. The fp90 column is a retrospective ranking
diagnostic using labels to reach at least 90% recall.

On six additional generated populations (seeds 3900–3905, 250 owners each,
2%, 10% or 20% positives, 60 or 120 days), the three sources yield 18 tests.
With source cutoffs, Phase 2 plus K-means improved mean accuracy from 55.13%
to 62.58% versus Phase 0 but recall fell from 50.89% to 39.56%. Misses rose
from 249 to 309. Within-file mean accuracy was 99.44% and 99.55% respectively.
These synthetic files were reused during exploration. Validate on independent
populations before adopting any configuration.

## Reproduction

The [results CSV](stage1_results.csv) contains 1,500 rows for 20 configurations.
Each source produces 500 rows. Concatenate the output files in D2, Matched,
Small order with a single header. Scores are shared across decision rules.

```bash
for source in D2 Matched Small; do
  python -m detection.stage1_study "$source" --uploads uploads --output "$source.csv"
done
python -m unittest discover -s tests
```
