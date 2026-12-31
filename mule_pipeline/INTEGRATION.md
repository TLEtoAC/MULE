# MANTA operating guide

Use Python 3.11 or newer and install the dependencies in requirements.txt. PyTorch is optional for the neural link forecast. Run from the project root with a new output directory per job.

```powershell
python -m pip install -r mule_pipeline/requirements.txt
python -B -m mule_pipeline.run_pipeline_all --input payments.csv --output mule_pipeline/jobs/run01 --audit-size 20
```

To run the optional graph forecast, install torch and add `--gnn`. Use `--workers 1` to run the three independent feature modules sequentially when memory is constrained. The pipeline works in memory. It is a batch scorer, so benchmark peak memory and latency before making it a live service.

## Inputs and scope

CSV and Parquet are supported. Use UTF-8 CSV to retain significant leading zeros. Choose one layout.

- Directed payments use src, dst, time, amount. Both endpoints are scored by default. To restrict the review population, pass a collection of owner identifiers through the Python owners argument. Other parties still participate in flow and network analysis.
- Owner statements use account_id, counterparty, direction, timestamp, amount. Only listed owners are scored. Direction accepts in/out, credit/debit, cr/dr and related aliases. Use nonnegative magnitudes with explicit direction. Zero, negative or unparseable values are treated as missing amounts.
- Time accepts ISO timestamps or Unix seconds, milliseconds, microseconds or nanoseconds. Naive dates are treated as UTC. Use --as-of with an ISO timestamp for a strict inclusive cutoff. Undated payments are excluded in that mode. Avoid mixing incompatible calendars and time zones.
- Use payment_id for a stable unique payment reference. Repeated IDs with identical endpoints, time and amount collapse. Conflicting IDs fail. Without IDs use --mirrored only for paired statement postings. Matching opposite sides at equal time and amount are then counted once per pair.
- Device identifiers describe the sender. Generic device values on incoming statements are excluded. Convert amounts to one currency before scoring.
- For nonstandard or ambiguous names supply --mapping columns.json with a JSON object such as `{"src":"origin","dst":"beneficiary","time":"posted","amount":"principal","id":null}`. A null value disables an optional role. Inspect the resolved mapping and missing counts in the report. Unrecognized extra fields are ignored.
- Evaluate with --outcomes reviews.csv containing account_id and outcome, or --label followed by a column name. Directed payments also require --label-owner for inline outcomes. Supply consistent owner-level outcomes as 0/1, normal/mule, false/true or blank. Only independently verified outcomes should be used. Scoring excludes outcomes. Missing reviews remain unknown.

## Outputs and connection

The Flask upload route starts `python -m mule_pipeline.upload` in a separate process per job. The standalone runner remains available for independent scoring. To restart the local testing services, run these commands in separate terminals from the project root.

```powershell
python -B -m flask --app backend.server:app run --host 127.0.0.1 --port 5001 --no-reload --no-debugger
npm.cmd --prefix web run dev -- --host localhost --port 5173
```

The web CSV form uses sender, receiver, direction, amount and timestamp. Sender is the statement owner. An incoming row means a payment from receiver to sender. Matched opposite postings count once. Optional owner labels in the label column are evaluated after scoring. Only listed owners are scored. Use the standalone runner with src and dst for directed transfers without statement direction.

The web adapter enables the neural link forecast when PyTorch is installed. Set MANTA_GNN=0 to disable it. MANTA_MODEL accepts a historical MANTA JSON model path and MANTA_THRESHOLD accepts a numeric cutoff. Set these in the server environment before starting Flask. Check /health for the active pipeline. Job IDs live in server memory and must be replaced by a new upload after restart.

Web jobs also save normalized payments in results/payments.parquet and path summaries in bfs_chain_summary.csv and results/confirmed_mule_chains.csv. The latter filename and some response keys are retained for compatibility. A positive chain flag means at least one account was flagged for review. It does not establish criminal activity. A cluster label of -1 indicates no assigned cluster.

| Job-relative file | Meaning |
| --- | --- |
| results/account_verdicts.csv | One owner per row, review_rank, risk_score, threshold, bglr_pred as a Boolean compatibility field, decision, quality, role and explanation |
| results/metrics.json | Selected method, decision counts, observability, optional evaluation and curves |
| bfs_transaction_paths.csv | Up to four observed chronological steps per example, with a header even if no eligible path exists |
| results/features.csv | Role, timing, dependency, flow, graph, coordination and alternative explanation features |
| results/evidence.csv | Peer-adjusted expert evidence, masked-view errors and anomaly scores |
| results/fusion.csv | Features accepted by the historical review model |
| results/audit_queue.csv | Optional unflagged audit sample, separating random selection and targeted exploration |

Protect these files as sensitive financial records. Paths illustrate timing and amounts. They cannot prove ownership, intent or provenance. Review flags are for investigation only. Confidence summarizes observation support. Risk scores are rankings, not calibrated probabilities. A budget cap may leave accounts above the cutoff unflagged. Never interpret an abstention as a confirmed legitimate account.

## Python API

```python
from mule_pipeline import run
from mule_pipeline.schema import read_table

result = run(read_table("payments.csv"), gnn=True, audit_size=20)
result.save("mule_pipeline/jobs/run02")
```

The default ranking fits unsupervised views within the observation horizon. Each new run may change the reference population. The robust threshold, quality discounts and other constants are starting assumptions. Set --threshold to a number from 0 to 1 to override it. Use --budget to cap review volume. Neither setting imposes a minimum number of flags.

For historical learning, concatenate previously frozen fusion.csv snapshots with columns period (UTC observation cutoff) and outcome (0, 1, or missing). Use unique owner-period combinations and records adjudicated before deployment. The most recent period validates the threshold and its owners are excluded from earlier training. Use separate owner cohorts for this purpose. The validation period needs both known classes. Save the returned dictionary using json.dump and pass that JSON to --model. Use only on later observations and keep input semantics and feature settings consistent.

```python
from mule_pipeline import fit_review_model
model = fit_review_model(history, min_precision=minimum, max_fpr=limit)
```

Threshold selection maximizes validation F2 within the two constraints. With positive_only=True, training bags unknown examples against known positives. This estimates a relative ranking under selection assumptions. Validation still needs independently verified negatives. Retraining is explicit to avoid feeding review decisions automatically back into the scorer.

## Verification

```powershell
python -B -m pytest -s -q --noconftest -p no:cacheprovider mule_pipeline
```

The CLI test creates a temporary job inside this directory. Pytest and write access are required for that test. The optional neural tests skip if torch is absent.

Use mule_pipeline.validation.replay with a mapping of UTC cutoff to independently reviewed pandas Series indexed by owner. It reports prior-to-current score drift, repeated and new owner results, new finds and visibility gaps. Use ablate(result, outcomes) for a fixed-cutoff leave-one-vote-out comparison. This is a sensitivity check, not a full retraining experiment. Preserve untouched future periods and disconnected groups for final evaluation. Track recall, precision, average precision, alert burden, abstentions and performance by role. Sample unflagged cases independently to quantify missed activity. A small or selectively reviewed population cannot establish general performance.
