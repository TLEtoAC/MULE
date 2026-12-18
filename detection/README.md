# Account risk assessment

See [Phases 6–11](GENERALISATION.md) for whole-file tests, adaptive settings and failure cases. The benchmark below records the earlier single-file methodology.

The runner scores each statement owner. External counterparties provide context only.
Use the same observation period and population coverage for training and scoring where possible.

## Phases and measured effects

1. The baseline replays the original Markov classifier in a temporary directory. The old chain scoring code uses true labels, so it cannot serve as an independent prediction baseline.
2. Daily and weekly Markov features capture order, gaps, overlapping inflow and outflow, and deviations from earlier active periods. State thresholds use training accounts. We use the 85th percentile and one pseudo-observation per transition row. Each account's observed calendar runs from its first through last transaction.
3. Directed BFS searches up to three transfers over 48 hours with a 256-event budget per direction. FIFO pairing estimates timing and amount similarity without reusing transfers. Mirrored statement rows with identical endpoints, time and amount pair one-to-one. These are heuristics. They cannot establish the origin of funds.
4. A bootstrap encoder learns incoming and outgoing messages using amounts and recency. A logistic classifier combines account and neighbourhood embeddings with behaviour and flow. Cross-validated training F2 chooses between behaviour, behaviour plus flow, and the full model. Ties favour the simpler model. Sigmoid calibration uses out-of-fold classifier scores. Thresholds and encoder features are shared within training folds. The outer test labels are reserved for reporting.
5. HDBSCAN groups representative paths for exploration. A path appears for review if it contains a flagged account. Its score is the highest individual risk on that path. Other participants retain their own decisions. The dashboard shows one longest recent example per owner, deduplicated across identical paths. The BFS export is a sample of observed relationships.

## Local synthetic benchmark

The split holds out 30% of sorted account IDs using stratification and seed 42. Cells give false positives / missed mules. Each candidate uses its own training cutoff. These files are local and excluded from Git.

| Dataset | Test accounts | Legacy Markov | Behaviour | With flow | With embeddings | Selected |
|---|---:|---:|---:|---:|---:|---|
| D2 | 298 | 21 / 1 | 2 / 1 | 0 / 1 | 0 / 0 | Embeddings |
| Small timestamp matched | 151 | 1 / 0 | 0 / 0 | 0 / 1 | 0 / 0 | Behaviour |
| Timestamp matched | 294 | 6 / 0 | 2 / 0 | 2 / 0 | 0 / 0 | Embeddings |

Accounts can share counterparties across splits. Graph inference sees the complete unlabelled snapshot. These results do not measure future periods or unseen networks. Synthetic generators may have easy-to-learn patterns.

Frozen transfer tests expose sensitivity to population changes. Training on D2 and scoring the small file caught 66 of 100 mules with zero false alarms. Reversing the direction caught 512 of 543 with 171 false alarms. Validate on independent, later cohorts before relying on thresholds. Treat flags as leads for review.

## Reproduction

Run from the repository root with a labelled synthetic CSV and a second evaluation file.

```bash
python -m unittest discover -s tests
python -m detection.evaluation first.csv
python run_pipeline_all.py --input first.csv --output run
python -m detection.transfer second.csv run/results/detector.joblib
```

The original baseline expects numeric labels and the original timestamp format. Use only trusted local joblib files. The training bundle uses the training partition only. Inspect results/metrics.json for all candidates. Account verdicts include the split, selected model, score, threshold and largest signed contributions to the raw log odds. The legacy bglr_pred field is the selected model decision. The Markov CSV label and legacy dashboard GT keys carry predictions. The new path CSV uses src_prediction and dst_prediction, and summaries use flagged_nodes. Cluster labels describe similarity only. The legacy is_mule_cluster field is always false.
