# DETECTRA

DETECTRA helps analysts review possible money mule activity. Upload a transaction statement, prioritise accounts by risk, trace payments through the network and optionally prepare a Suspicious Activity Report (SAR) draft for human review.

The detector runs locally. Only the optional report writer needs a Groq API key. Start with synthetic data. An alert is a reason to investigate, and synthetic test results cannot establish performance on real accounts.

[Read the complete methodology](METHODOLOGY.md) for a worked example, model routing, alert decisions and benchmark results.

## How an investigation works

```mermaid
flowchart TD
    A[Upload a statement CSV] --> B[Validate and sort transactions]
    B --> C[Set aside any labels by owner]
    C --> E[Load frozen model]
    E --> F[Score accounts and trace payments]
    F --> D{Labels available?}
    D -->|Yes| V[Compare final decisions with labels]
    V --> G[Review ranked accounts]
    D -->|No| G
    G --> H[Inspect payment paths and counterparties]
    H --> I{Draft needed?}
    I -->|No| J[Record review status]
    I -->|Yes| K[Retrieve local reference excerpts]
    K --> L[Groq generates a draft]
    L --> M[Analyst verifies facts and context]
    M --> J
```

## Quick start

Run the Flask API and React frontend in **two terminals**. Flask starts the detector and the optional SAR writer on demand. You do not need a separate model server, database or local LLM.

These commands use a macOS or Linux shell, Python 3.12, Node.js 22.12+ and npm. Start each terminal in the repository root. For an existing installation, skip to [starting the services](#4-start-the-services).

### 1. Install dependencies once

```bash
git clone https://github.com/TLEtoAC/MULE.git
cd MULE
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r detection/requirements.txt \
  numpy==1.26.2 pandas==2.1.4 scipy==1.13.1 scikit-learn==1.8.0 \
  torch==2.10.0 joblib==1.4.2 Flask==3.0.0 Flask-Cors==4.0.0 'networkx>=3'
npm --prefix web ci
```

These versions match the [reference model environment](detection/FINAL_METHOD.md). Run `npm --prefix web ci` again after pulling a changed lockfile.

### 2. Choose a model

**Full pipeline with automatic Model A/B routing.** If you already have a trusted `results/routed.joblib`, keep it and skip the build. Git excludes both the bundle and its D2 training CSV. To rebuild locally, place the labelled D2 file at the path below and run this once. Training both experts can take a while.

```bash
python -m detection.routing --source uploads/synthetic_mule_transactions_d2.csv --output results/routed.joblib
```

**Fresh clone without the D2 file or bundle.** Train a small demo classifier instead. This lets you explore the interface and scoring workflow. Automatic A/B routing requires the full bundle.

```bash
python -m detection.scenarios demo/train-data --accounts 100 --seed 42 --rates 0.2
python run_pipeline_all.py --train --input demo/train-data/scenario-42-0.2.csv --output demo/train
```

For either option, generate a separate sample to upload. It contains labels for checking predictions after scoring.

```bash
python -m detection.scenarios demo/data --accounts 100 --seed 43 --rates 0.2
```

### 3. Enable SAR drafts if needed

Follow the [SAR setup](#optional-sar-drafts) once to install the separate Python environment and configure Groq. You can skip this for detection, visualization and evaluation.

### 4. Start the services

**Terminal 1 · Flask API**. The commands below use the full bundle when installed and otherwise select the demo classifier from step 2. The server runs on the loopback interface.

```bash
source .venv/bin/activate
unset MULE_MODEL MULE_THRESHOLD
export MULE_ROUTING=auto
if [ ! -f results/routed.joblib ]; then
  export MULE_MODEL="$PWD/demo/train/results/detector.joblib"
fi
python -m flask --app backend.server run --host 127.0.0.1 --port 5001
```

**Terminal 2 · React frontend**

```bash
npm --prefix web run dev -- --host localhost --port 5173 --strictPort
```

1. Check [API health](http://localhost:5001/health). Look for `"status": "ok"`. The legacy cache can show `data_loaded: false` before an upload. The health check does not load or validate a model.
2. Open [DETECTRA](http://localhost:5173) in a browser with a platform authenticator such as Touch ID or Windows Hello. Select the access tile and complete the browser prompt. The interface uses a local WebAuthn demo gate. Keep the app local and use synthetic data.
3. Choose **Upload**, select `demo/data/scenario-43-0.2.csv` and click **Upload & Analyze**. After processing, open **Evaluation** to check the selected model, cutoff and accuracy. Open **Review queue** and select an account to trace its payments.
4. For an unlabelled run, omit the `label` column. The same scoring path runs without accuracy metrics.

Stop both processes with **Ctrl+C** in their respective terminals. To restart, repeat step 4. Uploads and results remain under `uploads/<job-id>/`. Restarting Flask clears active job references, so upload the CSV again. Review status stays in the browser tab.

### Large CSV uploads

The default maximum is **500 MiB per CSV** (524,288,000 bytes). The upload page reads the limit from the API. To change it, set `MULE_MAX_UPLOAD_MB` to a positive whole number in Terminal 1 before starting Flask. Restart Flask and refresh the uploader after changing it. If using a reverse proxy, allow at least 501 MiB per request at the default setting to accommodate multipart headers.

The browser checks the first 64 KiB, so keep the header within that prefix. Flask spools large requests to temporary storage before saving them. Allow disk space for both copies and the results. Scoring still builds one in-memory transaction graph for the complete batch. A 500 MiB file can require several times that much RAM, depending on the number of rows and accounts. Removing unused columns can reduce upload size. Splitting a statement into separate uploads can change routing and hide cross-file transfers.

### Startup checks

| Symptom | What to check |
|---|---|
| The upload fails during scoring | Check Terminal 1. Confirm the selected model file exists and the Python environment matches the one used to train it. Only load trusted joblib files. |
| The dashboard shows the demo classifier | Install the routed bundle, restart Terminal 1 and upload again. Batches below 30 owners use the source classifier even with routing enabled. |
| The frontend cannot reach the API | Check port 5001 and use the localhost URLs above. The web client calls `http://localhost:5001`. |
| The access prompt fails | Use a supported browser on localhost with device verification configured. |
| SAR generation fails | Check the [SAR environment and key](#optional-sar-drafts), internet connectivity and that the selected account has a review path. |

To verify the installation from the repository root with the Python environment active, run `python -m unittest discover -s tests` and `npm --prefix web run build`.

## Investigate a completed upload

1. **Overview** shows how the pipeline reached its decisions. Replay the stages, switch between amounts and counts, zoom the payment history and inspect payment groups. The weekday heatmap uses statement time. Select a dot on the turnover chart to inspect an owner.
2. **Review queue** ranks owners by risk. Select an account ID to inspect its score, component weights and cutoff. Change review status as you investigate.
3. **Money flow** follows payments visible in the upload, including counterparties without their own statements. Filter by date, direction or partner. Select a partner to follow the next hop. Cumulative change starts at zero and excludes any opening balance. Example paths show possible sequences. Timing alone cannot establish where a particular receipt went.
4. **3D network** shows selected paths only. Gold dots move from payer to recipient at an illustrative speed. Select a node to focus on its connections, then open its payment history.
5. **Evaluation** shows the routing rule and, when labels exist, all owner outcomes, accuracy, error rates, ranking metrics and calibration. The ROC and precision–recall curves require both classes. A dash indicates an undefined metric.
6. **SAR drafts** lets you verify a path before explicitly requesting a cloud draft. Check facts and references, edit the text and print or save a PDF before leaving. Edits stay in the page.

Apache ECharts renders the portfolio, payment and evaluation charts. Framer Motion animates processing and replay. React Three Fiber renders the path network. Run `npm ci` in `web` after updating dependencies.

## Prepare your own CSV

Use one row per statement entry. The uploader and CLI select fields by header in any order. They ignore unrelated columns, such as `branch` below. Header matching ignores case and surrounding whitespace. The uploader previews the selected columns before you submit.

```csv
branch,sender,receiver,amount,timestamp,direction,label
North,A001,B012,10000.00,2026-01-10 10:00:00,Credit,1
North,A001,C034,9800.00,2026-01-10 10:15:00,Debit,1
```

- **sender** always identifies the statement owner. **receiver** identifies the counterparty. In the first row B012 pays A001. In the second A001 pays C034. You can use `account_id` for the owner and `counterparty`, `counterparty_id` or `receiever` for the other party. Supply one header per field.
- **direction** is required. Use `credit` or `in` for money received by the owner and `debit` or `out` for money sent. Capitalization and surrounding spaces are ignored. Use finite nonnegative amounts, consistent currency units and a common time convention.
- **timestamp** accepts values such as `2026-07-01 01:49:03+05:30`. Use a consistent UTC offset throughout the CSV, or use local timestamps without offsets throughout.
- **label** is optional. Use one consistent value per owner, `0` or `normal` for normal and `1` or `mule` for mule. Only explicit training requires at least five owners per class. The two rows above show the format only.
- For unlabelled data, omit the label column and supply a trusted trained model. Only load joblib files from a trusted source.

### Score another file without retraining

```bash
python run_pipeline_all.py --input new.csv \
  --model demo/train/results/detector.joblib --output demo/replay
```

To override the default routed bundle with the demo classifier, set its path before starting Flask.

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

The CLI and API automatically load this bundle for both labelled and unlabelled files. They set labels aside before scoring. Once predictions are final, the dashboard shows accuracy, precision, recall, F2, false alarms and misses for all labelled owners. Each owner counts once. These results appear in `results/metrics.json` under `evaluation.<selected>.uploaded`. Use fresh data to measure generalisation. A missing bundle stops prediction. Use `--train` for a separate training run.

Explicit model paths take precedence. Old bundles retain their original classifier. Only install locally trusted joblib files. The generated bundle is ignored by Git.

The router chooses once per statement batch. It compares distinct counterparties per owner across the batch, median partner count, median transaction count and the share of entries with another statement owner as counterparty against specialist training ranges. The tolerances are heuristic. In-range batches use Experiment 32 with its frozen 0.233453 cutoff. Other batches use 80% ExtraTrees and 20% nearest neighbours with an Otsu cutoff bounded between 0.485 and 0.655. Batches with fewer than 30 owners use the source classifier. These rules have been checked on synthetic populations only.

Use `--routing legacy` or `MULE_ROUTING=legacy` to bypass the router. Retuning and alternate thresholds on a routed bundle require this override. The workspace, metrics report and account verdicts identify the selected model. Markov predictions remain diagnostic. Final scores are review signals, and the legacy feature contributions are omitted for ensemble decisions.

## How the detector works

The diagrams follow one statement batch. Arrows show which information feeds the next calculation. The Python runner executes most branches sequentially. [The detailed walkthrough](METHODOLOGY.md) follows one account through the same steps and explains each algorithm’s inputs, outputs and purpose.

### 1. Read the CSV and build common features

The parser separates labels from the transaction history, sorts entries by time and pairs matching opposite statement entries when building the payment graph. Only statement owners receive verdicts.

```mermaid
flowchart TD
    CSV[Ordered transactions] --> H[Owner histories]
    CSV --> G[Directed payment graph]
    H --> M[Daily and weekly Markov states]
    M --> B[42 basic behaviour values]
    M --> E[Extra timing, duration and entropy measures]
    G --> F[FIFO matching and BFS depth]
    F --> V[8 flow values]
    G --> N[Graph encoder]
    B --> N
    N --> Z[8 owner and 8 neighbour values]
    B --> T[Source classifier inputs]
    E --> T
    V --> T
    Z --> T
    T --> P[Source score and saved cutoff]
```

- **Markov analysis** assigns daily and weekly states, measures how they change and estimates how long they last. Transaction-level timing helps distinguish events that fall within the same day.
- **Financial flow** measures senders, recipients, reciprocity, balance, paired receipts, delays, amount similarity and path depth. First-in, first-out matching pairs each eligible receipt with one payment within 48 hours.
- **Graph encoding** combines behaviour with incoming and outgoing neighbour information. Eight numbers describe each node. Another eight summarise its immediate neighbours.

Explicit training with `--train` compares three logistic regression classifiers using behaviour alone, behaviour plus flow, or all three groups. Training folds select the model with the highest F2 score, which gives extra weight to recall. Reserved owners provide a separate evaluation. When using a routed bundle, the pipeline computes the saved source score first, then uses the selected expert for the final decision.

### 2. Select one route per batch

```mermaid
flowchart TD
    A{Routed bundle and automatic mode?} -->|No| S[Source classifier]
    A -->|Yes| B{At least 30 owners?}
    B -->|No| S
    B -->|Yes| C{All four measures in range?}
    C -->|Yes| D[Model B - Experiment 32]
    C -->|No| E[Model A - original ensemble]
    S --> V[Account scores and flags]
    D --> V
    E --> V
```

The four measures describe partner coverage, typical partner count, typical activity and the share of entries involving another owner. [See the formulas and worked example](METHODOLOGY.md#4-how-the-router-chooses-a-model). Model B reads the batch directly. It does not recheck Model A’s decisions.

### 3A. Model A combines trees and similar accounts

```mermaid
flowchart TD
    A[Ordered owner history] --> H[24 history features]
    H --> K[Standardise and clip extreme values]
    K --> N[Five nearest neighbours]
    H -->|22 features| F[96 ExtraTrees]
    C[Behaviour, flow and graph features] --> F
    F -->|80 percent| S[Weighted score per owner]
    N -->|20 percent| S
    S --> T[Otsu split across the batch]
    T --> B[Limit cutoff to 0.485 through 0.655]
    S --> V{Score at or above cutoff?}
    B --> V
    V -->|Yes| R[Flag for review]
    V -->|No| U[Below cutoff]
```

The forest learns combinations of behavioural, financial, network and history measurements. The neighbour classifier compares each owner with similar training histories, including two extra measurements of how closely the event sequence resembles known mule and legitimate patterns.

For example, a tree score of 0.90 and four positive neighbours out of five give 0.80 × 0.90 + 0.20 × 0.80 = **0.88**. Otsu searches for a split between lower and higher scores. Bounds limit extreme cutoffs. Nearly constant scores use 0.5. The 80/20 blend led the original transfer search.

### 3B. Model B combines 24 scores through three stacks

```mermaid
flowchart TD
    E[Ordered transaction events] --> S[6 sequence scores]
    E --> F[6 financial scores]
    E --> G[5 graph scores]
    E --> R[6 scores from different training strategies]
    E --> D[1 dedicated burst score]
    S --> B[Broad stack of 23 scores]
    F --> B
    G --> B
    R --> B
    F -->|Combined financial score| C[Compact stack]
    G -->|Weekly network score| C
    R -->|Curriculum score| C
    D --> C
    B --> U[Burst stack]
    D --> U
    F -->|Combined financial score| U
    G -->|Timed motif score| U
    C -->|75 percent| V[Final score]
    U -->|25 percent| V
    V --> T{At or above the fixed cutoff?}
    T -->|Yes| Y[Flag for review]
    T -->|No| N[Below cutoff]
```

| Score group | Algorithms and purpose |
|---|---|
| 6 sequence scores | Hidden, second-order and continuous-time Markov models, change-point detection, temporal convolutions and a Transformer examine order, timing and changes across up to 64 recent entries |
| 6 financial scores | Amount matching, optimal transport, multiple-instance learning, retention analysis, relative amounts and a combined forest estimate redistribution and unusual episodes |
| 5 graph scores | GraphSAGE, graph attention, weekly recurrent updates, separate owner and partner roles, and timed motifs capture relationships |
| 6 generalisation scores | Group DRO, domain-adversarial training, contrastive learning, curriculum learning, hard-example mining and multi-generator training address difficult or unfamiliar populations |
| 1 dedicated burst score | A forest examines unusual combinations of up to four of the next six debits within 72 hours of a receipt |

Stacking uses logistic regression to learn how to combine scores. The broad stack combines the first 23. The burst stack uses that result with the dedicated burst, financial and motif scores. The compact stack takes the dedicated burst, financial, curriculum and weekly graph scores directly.

The selected blend gives **75% to the compact stack and 25% to the burst stack**. A score at or above 0.23345296006138277 triggers review. [See the 24 algorithms and worked calculation](METHODOLOGY.md#7-model-b--experiment-32).

### 4. Review the evidence and optionally draft a report

```mermaid
flowchart TD
    A[Final account verdicts] --> R[Rank owners by score]
    G[Payment graph] --> B[Trace upstream and downstream with BFS]
    B --> P[Select and deduplicate example paths]
    A --> P
    P --> C[Average node embeddings per path]
    C --> H[Group similar paths with HDBSCAN when possible]
    R --> Q[Analyst review queue]
    H --> Q
    Q --> D{Draft requested and path available?}
    D -->|No| X[Record review status]
    D -->|Yes| S[Replace identifiers with aliases]
    PDF[Local PDF reference text] --> V[Embed text and search with FAISS]
    V --> L[LangChain prepares the prompt]
    S --> L
    L --> M[Groq generates a SAR draft]
    M --> Y[Analyst checks facts and references]
    Y --> X
```

BFS traces up to three transfers within 48 hours in each direction. The reviewer sees selected example paths. HDBSCAN groups similar paths using their average node embeddings. These groups do not change account verdicts. A missing path does not clear a flagged account.

### 5. Interpret the benchmark results

On the original six synthetic transfers, Model A averaged **97.40% development accuracy** and **97.70% reserved accuracy**. On a separate final test of 15,000 synthetic accounts, Model B averaged **85.31% accuracy** and **63.07% recall**. It detected 991 of 1,600 mules and produced 1,594 false alarms. These evaluations cover different populations. [Read the counts, precision and limitations](METHODOLOGY.md#10-how-to-read-the-results).

## Optional SAR drafts

Use a separate environment for the report writer. The backend detects the interpreter under `SAR/.venv`.

```bash
python3.11 -m venv SAR/.venv
SAR/.venv/bin/python -m pip install -r SAR/requirements.txt
cp -n SAR/.exampleenv SAR/.env
```

Open `SAR/.env` in your editor and set `GROQ_API_KEY`, or export it in Terminal 1 before starting Flask. The first draft may download the `all-MiniLM-L6-v2` embedding model. Flask launches the writer automatically when you select **Generate SAR draft**. The default `GROQ_MODEL` is `openai/gpt-oss-120b`. Keep credentials out of version control.

Open **SAR drafts** and choose an account with a review path. The backend retrieves relevant passages from local PDFs in `SAR/legal_docs/` using FAISS. It replaces account IDs with aliases and sends path details, amounts and reference excerpts to Groq through LangChain. Use only data approved for external processing. Verify the draft against the original transactions and references before exporting it. DETECTRA does not file reports.

## Optional showcase video

The standalone Remotion project is separate from the web app. Rendering requires local media excluded from Git. Supply `showcase-video/public/clips/hero.mp4`, `showcase-video/public/clips/graph.mp4` and `showcase-video/public/audio/master.mp3` before running these commands. Rendering replaces `DETECTRA-showcase.mp4` at the repository root.

```bash
npm --prefix showcase-video ci
npm --prefix showcase-video run render
```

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
