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

`backend/scam_guard.py` adds two starting points:
- **Am I being scammed?** joins the user's situation, the message, link and payee checks into one answer
  (stop, verify, or no signs found) with steps for people who have already paid, shared a code or received
  unknown money. It never says "safe".
- **Real-life scam cases** are nine invented stories that run through the same live checks, including one
  genuine bank message that must raise no alarm. `tests/test_scam_guard.py` checks every case.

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

## Bank and RBI simulation (`#bank`, `#rbi`)

Four invented banks with about 1,200 customers and live payments. No real data and no staff login. Time moves only
while the page is running. Fraud happens far more often than in real life so there is something to see.

- **Crime:** 16 mules (new accounts on shared phones, sleepers and ordinary people who lent an account), scams that
  split money across banks and take it out as cash, cash deposits just under ₹50,000 and circular flows.
- **Engine** (`simulation/engine.py`): points for account age, shared phone, credits against declared income, sending
  money straight on, new payees and shared warnings. 60 points opens a case and 35 warns the payer. It never reads the
  hidden truth, and a test checks this. The points are design choices, not RBI rules.
- **Bank screen:** a risky payment waits up to 60 simulated minutes for an officer to hold, stop or allow it. With no
  decision it goes through. A hold covers the amount only, and ends after the customer has been asked to explain.
- **RBI screen:** bank-by-bank results, money traced after a call to 1930, chains across banks and a comparison of no
  detection, banks alone and banks sharing. Accounts are shown as codes.

Simplified on purpose: the 7-day reply is instant, one officer decides where RBI/2026-27/311 asks for higher-level
approval, real instant payments rarely wait an hour, and RBI does not watch individual payments. The rules and the
criminals were written together, so its accuracy says nothing about a real bank.

## AML desk (bank staff, `#aml`)

- **Alerts** (`detection/aml.py`) combine the model, mule types, layering chains, circular flows and links to
  flagged accounts. High means the model and a named pattern agree. Only high alerts offer a hold directly.
- **Trace stolen money** (`detection/tracing.py`) follows chosen fraud payments forward and shows where the money
  was last seen, here or at another bank. It assumes fraud money leaves first. Statements have no balances, so
  amounts are upper limits.
- **Holds** (`backend/holds.py`, `backend/aml.py`) record the debit-hold process in
  [RBI/2026-27/311](https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=13763&Mode=0) of 27 November 2026,
  in force from 1 July 2027 or earlier if the bank adopts it.

| Paragraph | What the code enforces or tracks |
|---|---|
| 68(2) | A different senior officer approves. Holding a whole account needs a fuller reason |
| 68(3) | Customer notice, then 7 calendar days to explain |
| 68(4) | Decision within 7 calendar days of the explanation. No police report before the reply period ends |
| 68(6), 68(8) | Due diligence after the police report. The hold is due for removal on day 31 without a direction |
| 50(1A) | Shows the 5-year record date. The audit table rejects edits and deletions |
| PML Rule 8(2) | STR due in 7 working days. Customer reasons that mention an STR are refused |

Bank policy choices, not RBI wording: who counts as senior, the alert tiers and the reason lengths. The reply
period runs from the customer notice, because 68(3) and 68(4) differ on the start date.

The service has no core banking, NCRP or FIU-IND connection. Staff act in those systems and record the reference.
The MHA/I4C SOP on returning money to victims (2 January 2026) is not implemented. The nodal officer complaint
register in 68(9) is not implemented either. Compliance staff must review the workflow before real use.

| Setting | Use |
|---|---|
| `BANK_HOLIDAYS` | Comma-separated ISO dates. Sundays and second and fourth Saturdays are already excluded |
| `AML_CONTACT` | Officer contact shown in customer notices |

## Security

- **Staff login:** every bank endpoint needs a signed-in staff member. Only `/health`, `/auth/login` and the public
  Safety hub are open, and a new endpoint is closed unless `backend/security.py` lists it. The fingerprint screen
  is a visual entry step. The server does not check it.
- **Accounts:** scrypt password hashes and one-time codes from an authenticator app. Create accounts on the server
  from the project folder:

  ```bash
  python -m backend.security add "A. Rao" analyst
  python -m backend.security add "S. Iyer" approver
  python -m backend.security list
  python -m backend.security remove "A. Rao"
  ```

- **Sessions:** end after 15 idle minutes or 8 hours, at sign-out, and when an account is removed. Five failed
  sign-ins lock that name for that address for 15 minutes.
- **Access log:** `backend/data/access.db` records sign-ins and each account page a staff member opens. It rejects
  edits and deletions through SQL, but someone with access to the file can still replace it.
- **Requests:** only sites in `ALLOWED_ORIGINS` (comma-separated) can call the API from a browser. Errors hide server
  details, and at most two uploads are analysed at once.

Before real use: serve over HTTPS, encrypt the disk holding `uploads/` and `backend/data/`, copy the access log to a
separate system, delete old uploads on a schedule and commission an independent security test.

## Quick start on Windows

Double-click **`start.bat`** in the project folder. It:
1. finds Python 3.10+ (a project `.venv` if present) and installs any missing packages,
2. asks once for a Groq API key so SAR drafts work (press Enter to skip; saved to `SAR\.env`),
3. installs the frontend packages on first run,
4. starts the backend (port 5001) and frontend (port 5173) in their own windows and opens the website.

Run **`stop.bat`** (or close the two DETECTRA windows) to stop. Requires Python and Node.js LTS;
the login screen uses Windows Hello (PIN, fingerprint or face).

