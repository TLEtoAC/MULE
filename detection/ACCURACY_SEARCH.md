# Cross-dataset accuracy search

Run from the project root using the three synthetic CSVs in uploads.

```sh
python3 -m detection.accuracy_search --stage study --output detection/accuracy_results.csv
python3 -m detection.accuracy_search --stage vote_refinements --families all \
  --validate all/vote_k5_leaf1_w20/otsu --output detection/accuracy_validation.csv
```

The first command writes every development transfer and a separate ranking. The second evaluates the frozen choice and default. Omit the optional joblib cache when inputs or labels change. Only load trusted caches built with stage2_study.prepare and seed 18800 for validation.

## Selection

Each of D2, Small and Matched serves as source for each of the other two targets. Train on the stratified 70% source split. Rank by the unweighted mean accuracy on the six target development splits (70%). Sum error counts across transfers, so the same target account can contribute twice. The 30% reserved labels were excluded from this search. Previous project studies have examined these populations. Graph context and adaptive thresholds use unlabeled data from the full target batch, including reserved accounts. Single-account scoring would require a different threshold policy.

| Round | Search | Best mean accuracy |
|---|---|---:|
| 1 | Linear models, trees, boosting, neighbours, SVM and voting | 95.56% |
| 2 | Feature subsets, clipping and neighbour counts | 95.85% |
| 3 | Distance functions, PCA and local model blends | 95.87% |
| 4 | Finer clipping and neighbourhood choices | 96.05% |
| 5 | Voting across feature sets | 96.92% |
| 6 | Voting weights, tree leaf size and neighbour count | 97.40% |

The final two gains were 0.88 and 0.48 percentage points. This satisfies the stopping rule within the tested search space. Some configurations deliberately repeat prior controls.

## Selected model

The five nearest neighbours vote on 24 standardized history features clipped to three standard deviations. These include source-class likelihood ratios for transaction pairs and triples, with each training account removed from its own reference distributions. A 96-tree ExtraTrees classifier uses the combined behavioural, financial, graph and history features except the two likelihood ratios. Weight the forest score by 80% and the neighbour score by 20%. Otsu selects a cutoff from each unlabeled target score distribution. Treat the blend as a ranking score, not a calibrated probability.

| Evaluation | Default accuracy | Ensemble accuracy | Default FP / FN | Ensemble FP / FN |
|---|---:|---:|---:|---:|
| Development | 90.08% | 97.40% | 274 / 127 | 44 / 62 |
| Reserved | 89.11% | 97.70% | 123 / 60 | 15 / 26 |
| Fresh synthetic | 71.09% | 70.40% | 979 / 322 | 971 / 361 |

Fresh targets use seeds 18800 through 18805, 250 owners each, 2%, 10% or 20% mule prevalence and 60 or 120 days. Each is scored from three sources. Mean recall fell from 32.89% to 30.33% there. Keep the ensemble experimental. Neither model has established performance on real accounts.
