# DETECTRA – MULE Classification & SAR Intelligence Platform

> AI-powered money mule detection using Markov chains, BFS graph traversal, GNN clustering, and RAG-based Suspicious Activity Report generation.

---

## Table of Contents
1. [Project Structure](#project-structure)
2. [Prerequisites](#prerequisites)
3. [Installation](#installation)
4. [Running the Classification Pipeline](#running-the-classification-pipeline)
5. [Running the Web Platform](#running-the-web-platform)
6. [SAR Investigation](#sar-investigation)
7. [Environment Variables](#environment-variables)

---

## Project Structure

```
MULE/
├── MARKOV/               # Stage 1 – Markov steady-state computation
├── BFS/                  # Stage 2 – BFS multi-hop chain tracer
├── BGLR2/                # Stage 3 – GNN + clustering + mule scoring
│   └── results/          # ← confirmed_mule_chains.csv written here
├── SAR/                  # RAG-based SAR report generator
│   ├── ragv3.py          # Main RAG script (reads BGLR2/results directly)
│   ├── legal_docs/       # AML/KYC PDF context documents
│   └── requirements.txt
├── backend/              # Flask API server (port 5001)
│   └── requirements.txt
├── web/                  # React/Vite frontend (port 3001)
├── requirements.txt      # Root – pipeline deps (Markov, BFS, BGLR2)
├── run_pipeline.sh       # One-shot pipeline runner (bash)
└── run_pipeline_all.py   # One-shot pipeline runner (Python)
```

---

## Prerequisites

| Requirement | Version |
|---|---|
| Python | 3.10 – 3.12 |
| Node.js | 18+ |
| npm | 9+ |
| pyenv (recommended) | any |

---

## Installation

### 1. Clone & enter the repo

```bash
git clone <repo-url>
cd MULE
```

### 2. Pipeline dependencies (Markov + BFS + BGLR2)

The root `requirements.txt` covers all three pipeline stages.

```bash
# Create and activate a virtual environment (recommended)
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

pip install -r requirements.txt

# PyTorch Geometric needs extra index URLs for your CUDA/CPU build:
pip install torch-geometric torch-scatter torch-sparse \
    -f https://data.pyg.org/whl/torch-$(python -c "import torch; print(torch.__version__)").html
```

> **Tip:** BGLR2 ships its own `BGLR2/requirements.txt` with pinned versions — use it if you hit dependency conflicts:
> ```bash
> pip install -r BGLR2/requirements.txt
> ```

### 3. Backend API dependencies

```bash
cd backend
python -m venv mulenv
source mulenv/bin/activate

pip install -r requirements.txt
cd ..
```

### 4. SAR RAG engine dependencies

The SAR engine uses a separate venv so its LangChain/HuggingFace deps don't conflict with the pipeline.

```bash
cd SAR
python -m venv langenv
source langenv/bin/activate

pip install -r requirements.txt
cd ..
```

### 5. Frontend dependencies

```bash
cd web
npm install
cd ..
```

---

## Running the Classification Pipeline

### Input data

Place your transactions CSV in the project root as:
```
synthetic_mule_transactions.csv
```

### Option A – Bash (recommended)

```bash
chmod +x run_pipeline.sh
./run_pipeline.sh
```

### Option B – Python

```bash
python run_pipeline_all.py
```

### Option C – Run stages individually

```bash
# Stage 1 – Markov steady-state computation
python MARKOV/markov_2nd.py

# Stage 2 – BFS multi-hop chain tracer
python BFS/bfs2.py

# Stage 3 – GNN clustering + mule scoring
python BGLR2/run_pipeline.py \
    --tx_csv bfs_transaction_paths.csv \
    --summary_csv bfs_chain_summary.csv \
    --output_dir results/ \
    --epochs 100 \
    --method hdbscan
```

### Pipeline outputs

| File | Description |
|---|---|
| `markov_steady_states.csv` | Per-account Markov steady states |
| `bfs_transaction_paths.csv` | Multi-hop edge traversal paths |
| `bfs_chain_summary.csv` | Chain-level aggregated metrics |
| `results/chain_clusters.csv` | GNN cluster assignments |
| `results/confirmed_mule_chains.csv` | Final scored mule chains ← **used by SAR** |

---

## Running the Web Platform

> The pipeline must be run at least once before starting the backend.

### Terminal 1 – Backend API

```bash
cd backend
source mulenv/bin/activate      # or: venv/bin/activate from root
python server.py
# → Running on https://sagar882006-mules.hf.space
```

### Terminal 2 – Frontend

```bash
cd web
npm run dev
# → Running on http://localhost:3001
```

Open **http://localhost:3001** in your browser.  
Log in via the BiometricGate, then use the navbar to navigate.

---

## SAR Investigation

The **SAR Intel** button in the navbar opens the investigation page.

1. Enter an Account ID (must appear in `results/confirmed_mule_chains.csv`)
2. Click **Generate SAR Report**
3. The backend calls `SAR/ragv3.py` which:
   - Loads `BGLR2/results/confirmed_mule_chains.csv` directly
   - Retrieves AML legal context from `SAR/legal_docs/` via FAISS
   - Calls Gemini 2.5 Flash to classify and generate the SAR
4. The report renders in structured sections — click **Download PDF** to export

### SAR environment variable

```bash
# SAR/.env  (create from SAR/.exampleenv)
GOOGLE_API_KEY=your_gemini_api_key_here
```

> The backend auto-detects `SAR/langenv/bin/python` and uses it to run `ragv3.py`. If that venv is missing it falls back to the current Python interpreter (which must then have the SAR dependencies installed).

---

## Environment Variables

| File | Key | Description |
|---|---|---|
| `SAR/.env` | `GOOGLE_API_KEY` | Gemini API key for LLM calls |

Copy the example and fill in your key:

```bash
cp SAR/.exampleenv SAR/.env
# then edit SAR/.env
```
