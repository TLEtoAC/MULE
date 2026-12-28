# DETECTRA

DETECTRA helps analysts review possible money mule activity. Upload a transaction statement, prioritise accounts by risk, trace payments through the network and optionally prepare a Suspicious Activity Report (SAR) draft for human review.

The detector runs locally. Only the optional report writer needs a Groq API key. Start with synthetic data. An alert is a reason to investigate, and synthetic test results cannot establish performance on real accounts.

## How an investigation works

```mermaid
flowchart TD
    A[Upload a statement CSV] --> B[Validate and sort transactions]
    B --> C{Saved model configured?}
    C -->|No| D[Train on labelled accounts]
    C -->|Yes| E[Load trusted model]
    D --> F[Score accounts and trace payments]
    E --> F
    F --> G[Review ranked accounts]
    G --> H[Inspect payment paths and counterparties]
    H --> I{Draft needed?}
    I -->|No| J[Record review status]
    I -->|Yes| K[Retrieve local reference excerpts]
    K --> L[Groq generates a draft]
    L --> M[Analyst verifies facts and context]
    M --> J
```

## Quick start

Use Python 3.11, Node.js 22.12 or newer in the 22.x series, and npm. These commands use a macOS or Linux shell. Run them from the repository root after cloning.

```bash
git clone https://github.com/TLEtoAC/MULE.git
cd MULE
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r detection/requirements.txt
```

### Run a synthetic example

Generate 100 accounts, train the detector and save the results. No web server or API key is required.

```bash
python -m detection.scenarios demo/data --accounts 100 --rates 0.2
python run_pipeline_all.py --input demo/data/scenario-42-0.2.csv --output demo/train
```

Look for `PIPELINE COMPLETED SUCCESSFULLY`. Open `demo/train/results/account_verdicts.csv` for scores and `demo/train/results/metrics.json` for the selected model and held-out results. The small example checks that the pipeline works.

### Start the web app

In the same environment, install the API dependencies and start Flask.

```bash
python -m pip install -r backend/requirements.txt
python backend/server.py
```

In a second terminal at the repository root, start the React frontend.

```bash
cd web
npm ci
npm run dev
```

Open the local URL printed by Vite, usually [localhost:5173](http://localhost:5173). The frontend calls [localhost:5001](http://localhost:5001/health). Keep the development server on a trusted local network. A startup warning about missing previous results is expected on a fresh checkout. The web workspace uses its own uploads.

To try the generated sample in the web uploader, run this command from the repository root. It renames the first two columns in a new copy.

```bash
sed '1s/^account_id,counterparty/sender,receiver/' demo/data/scenario-42-0.2.csv > demo/upload.csv
```

Choose **Upload**, select `demo/upload.csv` and wait for processing. Open the review queue, choose an account and inspect its network. Uploads and results remain under `uploads/<job-id>/` until removed. Restarting the API clears active job references. Review status is local to the browser tab.

## Prepare your own CSV

Use one row per statement entry. The example shows the web uploader's headers.

```csv
sender,receiver,direction,amount,timestamp,label
A001,B012,in,10000.00,2026-01-10 10:00:00,1
A001,C034,out,9800.00,2026-01-10 10:15:00,1
```

- **sender** always identifies the statement owner. **receiver** identifies the counterparty. In the first row B012 pays A001. In the second A001 pays C034. The CLI also accepts `account_id` and `counterparty` as the two headers.
- **direction** is `in` or `out` from the owner's perspective. Use finite nonnegative amounts, consistent currency units and a common time convention.
- **label** must be consistent for each owner. Training requires at least five distinct owners per class, with `0` for normal and `1` for mule. The two rows above show the format only.
- For unlabelled data, omit the label column and supply a trusted trained model. Only load joblib files from a trusted source.

### Score another file without retraining

```bash
python run_pipeline_all.py --input new.csv \
  --model demo/train/results/detector.joblib --output demo/replay
```

For web uploads, set the model path in the API terminal before starting Flask. Without this setting the API trains a model on each labelled upload.

```bash
export MULE_MODEL="$PWD/demo/train/results/detector.joblib"
python backend/server.py
```

### Automatic routing for frozen prediction

The [frozen methodology](detection/FINAL_METHOD.md) records the selected models, reference environment and evaluation. Supply the labelled synthetic D2 CSV locally for the example below. Build a trusted local bundle once per installation. The D2 example trains the original ensemble on its stratified source split and trains Experiment 32 on separate synthetic populations. Training is offline. The builder refuses to overwrite existing files.

```bash
python -m detection.routing --source uploads/synthetic_mule_transactions_d2.csv --output results/routed.joblib
python run_pipeline_all.py --input new.csv --output demo/routed
```

Both the CLI and API discover this file for unlabelled inputs. Labelled inputs retain training mode unless you supply a model. To route labelled uploads without fitting on them, use `--model results/routed.joblib` or set `MULE_MODEL="$PWD/results/routed.joblib"` for the API. Explicit model paths take precedence. Old bundles retain their original classifier. Only install locally trusted joblib files. The generated bundle is ignored by Git.

The router chooses once per statement batch. It compares distinct counterparties per owner across the batch, median partner count, median transaction count and the share of entries with another statement owner as counterparty against specialist training ranges. The tolerances are heuristic. In-range batches use Experiment 32 with its frozen 0.233453 cutoff. Other batches use 80% ExtraTrees and 20% nearest neighbours with Otsu thresholding. Batches with fewer than 30 owners use the source classifier. These rules have been checked on synthetic populations only.

Use `--routing legacy` or `MULE_ROUTING=legacy` to bypass the router. Retuning and alternate thresholds on a routed bundle require this override. The workspace, metrics report and account verdicts identify the selected model. Markov predictions remain diagnostic. Final scores are review signals, and the legacy feature contributions are omitted for ensemble decisions.

## How the detector works

```mermaid
flowchart TD
    A[Chronological statements] --> B[Daily and weekly activity]
    A --> C[Directed payment graph]
    B --> D[Two Markov matrices and steady-state vectors]
    D --> E[42 original behavioural features]
    E --> B1[Up to 122 behavioural features]
    A --> B2[Transaction order and forwarding times]
    B2 --> B1
    D --> B3[Selected transitions, state entropy and relative durations]
    B3 --> B1
    C --> F[8 financial flow features]
    C --> G[GraphSAGE encoder]
    E --> G
    G --> H[16 account and neighbourhood features]
    B1 --> I[Behaviour alone]
    B1 --> J[Behaviour plus flow]
    F --> J
    J --> K[Behaviour plus flow and network]
    H --> K
    I --> L[Compare candidates on training folds]
    J --> L
    K --> L
    L --> M[Save selected model and alert cutoff]
    M --> N[Rank accounts for review]
```

The diagram shows default training. When scoring a new file, the saved model reuses its selected features and fitted settings.

1. **Behaviour** — Classify each day and week as ordinary, high inflow, high outflow, high frequency or idle. Each calendar has its own transition probabilities and long-run state weights. These describe activity patterns. The classifier also uses seven transaction-order features, up to three extra transitions selected on training folds, incoming and outgoing entropy per state, and holding times smoothed against the training population and expressed as log ratios. The graph encoder keeps the original 42 inputs.
2. **Financial flow** — Examine senders, recipients, payment delays, amount similarity and paths through the graph. Pairing receipts with later payments gives an estimate of onward movement. It cannot prove where the money went.
3. **Network** — GraphSAGE learns numerical descriptions of accounts using their behaviour and directed transfers. Network evidence is limited when counterparties have no visible statement history.

The training pipeline compares three logistic regression candidates using cross-validated F2, which gives recall more weight than precision. Check false positives and missed mules on held-out accounts before choosing an operating policy. Run `python run_pipeline_all.py --help` for optional experiments and cutoff settings.

## Optional SAR drafts

Use a separate environment for the report writer. The backend detects the interpreter under `SAR/.venv`.

```bash
python3.11 -m venv SAR/.venv
SAR/.venv/bin/python -m pip install -r SAR/requirements.txt
cp -n SAR/.exampleenv SAR/.env
```

Set `GROQ_API_KEY` in `SAR/.env` or in the API server environment. The default `GROQ_MODEL` is `openai/gpt-oss-120b`. Keep credentials out of version control.

Open **SAR drafts** and choose an account with a review path. The backend retrieves relevant passages from local PDFs in `SAR/legal_docs/` using FAISS. It replaces account IDs with aliases and sends path details, amounts and reference excerpts to Groq through LangChain. Use only data approved for external processing. Verify the draft against the original transactions and references before exporting it. DETECTRA does not file reports.

## Where to look

| Location | Contents |
|---|---|
| [run_pipeline_all.py](run_pipeline_all.py) | Command-line training, scoring and exports |
| [detection/](detection/) | Behaviour, flow, graph, model selection and evaluation |
| [backend/](backend/) and [web/](web/) | Flask API and React workspace |
| [SAR/](SAR/) | Reference retrieval and Groq report generation |
| [tests/](tests/) | Automated checks, run with `python -m unittest discover -s tests` |
| `<output>/bfs_transaction_paths.csv` | Payment paths for investigation |
| `<output>/results/confirmed_mule_chains.csv` | Flagged paths for review, despite the historical filename |
| `<output>/results/detector.joblib` | Reusable trained model |
