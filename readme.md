# DETECTRA – MULE Classification & SAR draftsligence Platform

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
├── detection/            # Active detector and benchmark
├── MARKOV/               # Markov helpers and baseline
├── BFS/                  # Historical tracer
├── BGLR2/                # Historical graph pipeline
├── results/              # Generated account, chain and model outputs
├── SAR/                  # RAG-based SAR report generator
│   ├── ragv3.py          # Main RAG script (reads results directly)
│   ├── legal_docs/       # AML/KYC PDF context documents
│   └── requirements.txt
├── backend/              # Flask API server (port 5001)
│   └── requirements.txt
├── web/                  # React/Vite frontend (port 3001)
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

### 2. Pipeline dependencies

```bash
python -m venv venv
source venv/bin/activate
python -m pip install -r detection/requirements.txt
```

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
python -m venv .venv
source .venv/bin/activate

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

Use one statement per row with account_id, counterparty, direction (in or out), amount and timestamp. The synthetic sender and receiver aliases mean statement owner and counterparty in both directions. Training also requires a consistent binary label per owner and at least five accounts per class.

```bash
python run_pipeline_all.py --input labelled.csv
python run_pipeline_all.py --input unlabelled.csv --model results/detector.joblib --output replay
```

Use only trusted model files. Set MULE_MODEL to an absolute trusted bundle path for prediction-only backend uploads. Without it the backend trains on each labelled upload. The default output directory feeds the dashboard. Use separate output directories for concurrent CLI runs.

See the [phase results, limitations and reproduction commands](detection/README.md).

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

After an upload completes, the **SAR drafts** button in the navbar opens the investigation page.

1. Enter an Account ID (must appear in `results/confirmed_mule_chains.csv`)
2. Click **Generate SAR draft**
3. The backend calls `SAR/ragv3.py` which:
   - Loads the selected upload’s review paths
   - Retrieves AML legal context from `SAR/legal_docs/` via FAISS
   - Calls Groq to classify and generate the SAR
4. The report renders in structured sections — click **Download PDF** to export

The server reads the process environment, then SAR/.env and backend/.env.
The LangChain client uses Groq’s OpenAI-compatible chat endpoint. Account IDs
are replaced by aliases before sending path details, amounts and legal excerpts.
Only use approved data. A draft requires human verification.
Uploads are stored under uploads/<job-id>/ and remain on disk until removed.
Restarting the server clears active job references. Review status is tab-local.

### SAR environment variables

```bash
# SAR/.env  (create from SAR/.exampleenv)
GROQ_API_KEY=your_groq_api_key_here
GROQ_MODEL=openai/gpt-oss-120b
```

> The backend auto-detects `SAR/.venv/bin/python` and uses it to run `ragv3.py`. If that venv is missing it falls back to the current Python interpreter (which must then have the SAR dependencies installed).

---

## Environment Variables

| File | Key | Description |
|---|---|---|
| `SAR/.env` | `GROQ_API_KEY` | Groq API key for LLM calls |

Copy the example and fill in your key:

```bash
cp -n SAR/.exampleenv SAR/.env
# then edit SAR/.env
```

## Mule types and the Safety hub

### Mule types (analysts)
`detection/typologies.py` tags each account with named laundering patterns and the evidence behind
them: pass-through, collector, distributor, structuring (amounts just under ₹50,000 / ₹2 lakh /
₹10 lakh), round-tripping, sleeper (dormant then busy), new-account velocity (needs opening dates)
and round amounts. The review queue shows each account's mule type, a filter and the evidence; the
overview counts each type. Patterns are leads for human review, not findings.

### Safety hub (everyday users, `#safety`)
Check before you pay (report lookup, payee name match, "PIN never receives money" warning and a
cooling-off pause), message and link checker, scam reporting with an evidence pack, "Is my account
safe?" statement check with spending and subscription summary, daily quiz, recovery tracker and
emergency guides (digital arrest, lost phone, frozen account, mule recruitment).

Endpoints live under `/public/*` in `backend/consumer.py`, stored in SQLite at `backend/data/`
(set `CONSUMER_HASH_KEY` in production).

Compliance rules:
- **DPDP Act 2023:** consent before storing, identifiers kept only as keyed hashes, contact details
  removed from free text, erase with a delete code, automatic deletion after 1 year. Checked
  messages and statements are never stored.
- **PMLA no tipping-off:** public lookups never show bank model flags, review status or STR status.
- **Fairness:** results report how often something was reported, never call anyone a criminal,
  and owners can dispute.

Run tests with `python -m unittest discover -s tests -t .`.

## Quick start on Windows

Double-click **`start.bat`** in the project folder. It:
1. finds Python 3.10+ (a project `.venv` if present) and installs any missing packages,
2. asks once for a Groq API key so SAR drafts work (press Enter to skip; saved to `SAR\.env`),
3. installs the frontend packages on first run,
4. starts the backend (port 5001) and frontend (port 5173) in their own windows and opens the website.

Run **`stop.bat`** (or close the two DETECTRA windows) to stop. Requires Python and Node.js LTS;
the login screen uses Windows Hello (PIN, fingerprint or face).

