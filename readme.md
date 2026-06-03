# DETECTRA – AML Mule Detection & Intelligence Platform

> AI-powered money mule detection using Markov chains, BFS graph traversal, GNN clustering, and RAG-based SAR generation. Includes RBI Brain compliance Q&A, bank-level monitoring, network drill-down, and enforcement workflow tools.

---

## Table of Contents
1. [Project Structure](#project-structure)
2. [Prerequisites](#prerequisites)
3. [Installation](#installation)
4. [Dataset Generation](#dataset-generation)
5. [Running the Classification Pipeline](#running-the-classification-pipeline)
6. [Running the Web Platform](#running-the-web-platform)
7. [Platform Sections](#platform-sections)
8. [Environment Variables](#environment-variables)
9. [API Reference](#api-reference)

---

## Project Structure

```
MULE/
├── MARKOV/               # Stage 1 – Markov steady-state computation
├── BFS/                  # Stage 2 – BFS multi-hop chain tracer
├── BGLR2/                # Stage 3 – GNN + clustering + mule scoring
│   └── results/          # confirmed_mule_chains.csv written here
├── SAR/                  # RAG-based SAR report generator (Gemini)
│   ├── ragv3.py
│   ├── legal_docs/       # AML/KYC PDF context documents
│   └── requirements.txt
├── backend/              # Flask API server (port 5001)
│   ├── server.py
│   ├── .env              # ← your secrets (not committed)
│   ├── .env.example      # template
│   └── requirements.txt
├── web/                  # React/Vite frontend (port 3001)
├── dataset gen/
│   ├── datasetgen.py     # original generator
│   └── datasetgen_v2.py  # enhanced generator (recommended)
├── requirements.txt      # root pipeline deps
├── run_pipeline.sh       # one-shot pipeline runner (bash)
└── run_pipeline_all.py   # one-shot pipeline runner (Python)
```

---

## Prerequisites

| Requirement | Version |
|---|---|
| Python | 3.10 – 3.12 |
| Node.js | 18+ |
| npm | 9+ |

---

## Installation

### 1. Clone & enter the repo

```bash
git clone <repo-url>
cd MULE
```

### 2. Pipeline dependencies (Markov + BFS + BGLR2)

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt

# PyTorch Geometric (adjust for your CUDA/CPU build)
pip install torch-geometric torch-scatter torch-sparse \
    -f https://data.pyg.org/whl/torch-$(python -c "import torch; print(torch.__version__)").html
```

### 3. Backend API dependencies

```bash
cd backend
python -m venv mulenv
source mulenv/bin/activate      # Windows: mulenv\Scripts\activate
pip install -r requirements.txt
cd ..
```

### 4. SAR RAG engine dependencies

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

## Dataset Generation

The enhanced dataset generator (`datasetgen_v2.py`) produces all CSV files required by the platform with realistic Indian banking / AML data.

```bash
cd "dataset gen"
python datasetgen_v2.py
cd ..
```

This generates in the project root:
- `synthetic_mule_transactions.csv` — transactions with chain IDs, risk scores, RBI rule triggers, suspicion reasons
- `accounts.csv` — accounts with bank/branch/city, KYC status, risk level, flagged status
- `mule_chains.csv` — chains with typology, entry/exit accounts, linked banks, case status
- `sar_reports.csv` — SAR records with severity, status, report reason

> These files are gitignored. Regenerate them locally before running the pipeline.

---

## Running the Classification Pipeline

### Input

Place your transactions CSV in the project root as `synthetic_mule_transactions.csv` (or generate it above).

### Option A – Bash

```bash
chmod +x run_pipeline.sh
./run_pipeline.sh
```

### Option B – Python

```bash
python run_pipeline_all.py
```

### Option C – Individual stages

```bash
# Stage 1 – Markov steady-state computation
python MARKOV/markov_2nd.py

# Stage 2
python BFS/bfs2.py

# Stage 3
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
| `results/confirmed_mule_chains.csv` | Final scored mule chains |

---

## Running the Web Platform

> Run the pipeline at least once before starting the backend.

### Terminal 1 – Backend API

```bash
cd backend
source mulenv/bin/activate
python server.py
# → Local: http://localhost:5001 or Hosted: https://sagar882006-mules.hf.space
```

### Terminal 2 – Frontend

```bash
cd web
npm run dev
# → http://localhost:3001
```

Open **http://localhost:3001**, pass the BiometricGate, then navigate using the top navbar.

---

## Platform Sections

### Home
Overview stats, pipeline summary, and quick links to all sections.

### Transaction Analysis
Upload a CSV and run the full Markov → BFS → GNN pipeline live. Watch stage progress in real time.

### SAR Investigation
Enter an account ID to generate a full Suspicious Activity Report using RAG (Gemini + FAISS over legal docs).

### RBI Brain
- **Policy Feed** — indexed AML/KYC regulatory documents from `SAR/legal_docs/`
- **Compliance Score** — global and bank-wise compliance scores based on flagged account ratios
- **Threshold Monitor** — alerts for structuring, large suspicious transactions, high-velocity accounts
- **Ask RBI Brain** — Groq-powered compliance Q&A grounded in local legal document context

### Banks
- Bank selector dropdown (regulator sees all; bank view filters to selected bank)
- Stats: total accounts, flagged mule accounts, suspicious volume, compliance score
- Chain role: entry-point vs exit-point counts
- Top risky branches and counterpart banks
- Flagged activity trend sparkline

### Network
- Chain explorer with search by chain ID or typology
- Chain drill-down: entry/exit accounts, hop path, linked banks, suspicion reason, RBI rule triggered
- Typology overview: fan-in, fan-out, layering, rapid-pass-through, circular-flow

### Enforcement
- **Case Tracker** — filter by status (open / under review / escalated / closed), view case details
- **SAR Queue** — all SAR records with severity, status, chain linkage
- **AI Enforcement Assistant** — Groq-powered investigator summary and escalation note generation (grounded in actual case data)

### About
Pipeline explanation, tech stack, regulatory documents used, architecture overview.

---

## Environment Variables

### Backend (`backend/.env`)

```bash
cp backend/.env.example backend/.env
# then edit backend/.env
```

| Key | Description |
|---|---|
| `GROQ_API_KEY` | Groq API key for RBI Brain Q&A and Enforcement AI assistant |

### SAR Engine (`SAR/.env`)

```bash
cp SAR/.exampleenv SAR/.env
# then edit SAR/.env
```

| Key | Description |
|---|---|
| `GOOGLE_API_KEY` | Gemini API key for SAR report generation |

---

## API Reference

### Core Pipeline
| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/health` | Health check |
| POST | `/api/upload` | Upload CSV and start pipeline |
| GET | `/api/status/<job_id>` | Pipeline job status |
| POST | `/api/process` | Get full pipeline results |
| GET | `/api/chain/<id>` | Chain details |
| GET | `/api/statistics` | Pipeline statistics |

### Banks
| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/banks/list` | List all banks |
| GET | `/api/banks/<bank>/summary` | Bank stats |
| GET | `/api/banks/<bank>/exposure` | Entry/exit roles, risky branches, counterparts |
| GET | `/api/banks/<bank>/trend` | Flagged activity trend |

### Network
| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/network/chains` | All mule chains |
| GET | `/api/network/chains/<id>` | Chain drill-down |
| GET | `/api/network/typologies` | Typology counts |

### Enforcement
| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/enforcement/cases` | Case list (filterable by status/severity) |
| GET | `/api/enforcement/cases/<id>` | Case detail |
| GET | `/api/enforcement/sar-queue` | SAR queue |
| POST | `/api/enforcement/generate-summary` | Groq investigator summary |
| POST | `/api/enforcement/generate-escalation` | Groq escalation note |

### RBI Brain
| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/rbi/docs` | List legal documents |
| GET | `/api/rbi/compliance-score` | Global + bank-wise compliance scores |
| GET | `/api/rbi/threshold-alerts` | Threshold monitoring alerts |
| POST | `/api/rbi/ask` | Groq compliance Q&A |
| POST | `/api/rbi/rule-map` | Map chain to triggered RBI rules |

### User
| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/user/scan-transaction` | Scan a transaction for risk |
| GET | `/api/user/alerts` | User-facing suspicious activity alerts |

### SAR
| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/sar/generate` | Start SAR generation job |
| GET | `/api/sar/status/<job_id>` | SAR job status |
