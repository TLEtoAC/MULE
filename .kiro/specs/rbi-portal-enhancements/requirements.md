# Requirements Document

## Introduction

This document covers three scopes for the **Detectra RBI Intelligence Portal** (`rbi_section`):

1. **Audit & Fix** of all 6 existing pages — resolving known bugs (missing imports, wrong DB paths, static mock data, simulated cross-bank links) and hardening the backend.
2. **6 New Features** — STR/CTR Report Builder, AI Analyst Chat, Mule Network Clustering View, Bank Directive Inbox, Escalation Tracker, and Trend Analysis Page.
3. **Bank ↔ RBI Communication Bridge** — enabling the bank_section backend (port 5002) and the RBI portal backend (port 5003) to exchange data bidirectionally, so that escalated cases, directives, and compliance events flow between the two systems in real time.

The RBI portal runs on Flask (port 5003) + React/Vite, backed by `rbi.db` (SQLite) and per-bank SQLite databases at `bank_section/data/{bank_id}/{bank_id}_mule.db`. The bank_section backend runs on Flask (port 5002) with JWT authentication and serves 5 bank configs from `bank_section/config/banks/`.

---

## Glossary

- **Portal**: The Detectra RBI Intelligence Portal React/Flask application.
- **RBI_Server**: The Flask backend at `rbi_section/backend/server.py` running on port 5003.
- **RBI_DB**: The SQLite database at `rbi_section/data/rbi.db`.
- **Bank_DB**: A per-bank SQLite database at `bank_section/data/{bank_id}/{bank_id}_mule.db`.
- **Config**: The JSON file at `rbi_section/config/rbi_config.json` listing all 5 banks.
- **STR**: Suspicious Transaction Report — a regulatory filing submitted to FIU-IND.
- **CTR**: Cash Transaction Report — a regulatory filing for large cash transactions.
- **Directive**: An official notice or instruction issued by RBI to a specific bank.
- **Escalation**: A case elevated from bank-level investigation to RBI-level oversight.
- **Mule_Ring**: A cluster of accounts identified as participating in coordinated money laundering.
- **Groq_API**: The external LLM inference API used for AI-powered analysis.
- **Nodal_Officer**: The authenticated RBI user operating the portal.
- **ComplianceHub**: The existing page at `/rbi/compliance` showing STR/CTR reports.
- **PolicyManager**: The existing page at `/rbi/policies` showing global policy rules.
- **MuleCloud**: The existing page at `/rbi/mule-cloud` showing the cross-bank force graph.
- **RiskHeatmap**: The existing page at `/rbi/heatmap` showing geographic mule distribution.
- **BankAudit**: The existing page at `/rbi/audit` showing bank compliance scores.
- **Dashboard**: The existing page at `/rbi/dashboard` showing aggregate ecosystem stats.
- **Bank_Server**: The Flask backend at `bank_section/backend/server.py` running on port 5002 with JWT authentication.
- **RBI_Bridge**: The set of unauthenticated (API-key-secured) endpoints added to the Bank_Server that the RBI_Server can call to push directives and pull escalated cases.
- **Internal_API_Key**: A shared secret (`RBI_INTERNAL_KEY`) stored in both `.env` files, used to authenticate server-to-server calls between RBI_Server and Bank_Server.

---

## Requirements

---

### Requirement 1: Fix Missing Imports in ComplianceHub and PolicyManager

**User Story:** As a Nodal_Officer, I want ComplianceHub and PolicyManager to render without runtime errors, so that I can use these pages immediately after loading the portal.

#### Acceptance Criteria

1. THE ComplianceHub SHALL import `useState` and `useEffect` from `react`.
2. THE ComplianceHub SHALL import `motion` from `framer-motion`.
3. THE ComplianceHub SHALL import `Download`, `Clock`, `CheckCircle2`, and `FileCheck` from `lucide-react`.
4. THE PolicyManager SHALL import `useState` and `useEffect` from `react`.
5. THE PolicyManager SHALL import `motion` from `framer-motion`.
6. THE PolicyManager SHALL import `Plus`, `AlertCircle`, `ToggleRight`, and `ToggleLeft` from `lucide-react`.
7. WHEN ComplianceHub or PolicyManager is rendered, THE Portal SHALL display the page content without a JavaScript runtime error.

---

### Requirement 2: Fix rbi_config.json Bank DB Paths

**User Story:** As a Nodal_Officer, I want the RBI backend to correctly locate each bank's database, so that aggregate stats and cross-bank queries return real data instead of errors.

#### Acceptance Criteria

1. THE Config SHALL set each bank's `db_path` to `bank_section/data/{bank_id}/{bank_id}_mule.db` (e.g., `bank_section/data/axis/axis_mule.db`).
2. WHEN the RBI_Server calls `get_bank_db(bank_id)`, THE RBI_Server SHALL resolve the path relative to the project root and return a valid file path.
3. IF a resolved `db_path` does not exist on disk, THEN THE RBI_Server SHALL return `{"status": "offline"}` for that bank rather than raising an unhandled exception.

---

### Requirement 3: Connect RiskHeatmap to Real Backend Data

**User Story:** As a Nodal_Officer, I want the Risk Heatmap to display real mule concentration data per region derived from the bank databases, so that geographic risk analysis reflects actual detection results.

#### Acceptance Criteria

1. THE RBI_Server SHALL expose a `GET /api/heatmap/regional` endpoint that aggregates mule account counts grouped by `branch_code` across all Bank_DBs.
2. WHEN the endpoint is called, THE RBI_Server SHALL return a JSON array where each element contains `region`, `mule_count`, `total_accounts`, and `risk_level` fields.
3. THE RiskHeatmap SHALL fetch data from `/api/heatmap/regional` on mount instead of using the static `MAP_DATA` constant.
4. WHILE data is loading, THE RiskHeatmap SHALL display a loading indicator.
5. IF the backend returns an error, THEN THE RiskHeatmap SHALL display an error message and fall back to the last known data or an empty state.

---

### Requirement 4: Replace Simulated Cross-Bank Links in MuleCloud with Real Transaction Data

**User Story:** As a Nodal_Officer, I want the MuleCloud graph to show real inter-bank transaction links derived from counterparty account IDs, so that the network visualization reflects actual laundering chains.

#### Acceptance Criteria

1. THE RBI_Server SHALL update the `GET /api/network/cross-bank` endpoint to detect cross-bank links by matching counterparty account IDs against account IDs in other Bank_DBs.
2. WHEN a transaction's `counterparty` field matches an `account_id` in a different bank's database, THE RBI_Server SHALL create a link between the two nodes.
3. THE RBI_Server SHALL return a `cross_bank_link_count` field in the response summary.
4. THE MuleCloud SHALL render real cross-bank links with a visually distinct color (e.g., `#ef4444`) compared to intra-bank links.
5. IF no cross-bank links are found, THEN THE MuleCloud SHALL display a "No cross-bank links detected" notice on the graph overlay.

---

### Requirement 5: STR/CTR Report Builder

**User Story:** As a Nodal_Officer, I want a form-based workflow to draft and submit Suspicious Transaction Reports, so that I can file regulatory reports directly from the portal without switching to external tools.

#### Acceptance Criteria

1. THE Portal SHALL provide a new page at `/rbi/str-builder` accessible from the sidebar.
2. THE STR_Builder SHALL present a multi-step form with fields: `bank_id` (dropdown), `account_id` (text, with auto-populate from flagged accounts), `report_type` (STR or CTR), `reason` (textarea), `priority` (Low / High / Critical), and `fiu_reference` (optional text).
3. WHEN the Nodal_Officer selects a `bank_id`, THE STR_Builder SHALL fetch and display the top 10 highest-risk accounts from that bank as selectable suggestions for `account_id`.
4. WHEN the Nodal_Officer submits the form, THE RBI_Server SHALL validate that `bank_id`, `account_id`, `reason`, and `priority` are present.
5. IF any required field is missing, THEN THE RBI_Server SHALL return a 400 error with a descriptive message, and THE STR_Builder SHALL display the error inline.
6. WHEN validation passes, THE RBI_Server SHALL insert a new record into the `str_reports` table in RBI_DB with a generated `id` (format: `STR-{YYYYMMDD}-{4-digit-sequence}`), `status` set to `Received`, and `created_at` set to the current timestamp.
7. WHEN a report is successfully submitted, THE STR_Builder SHALL display a confirmation with the generated report ID and reset the form.
8. THE RBI_Server SHALL expose a `GET /api/str/flagged-accounts?bank_id={id}` endpoint returning the top 10 accounts by `risk_score` from the specified Bank_DB.

---

### Requirement 6: AI Analyst Chat

**User Story:** As a Nodal_Officer, I want an RBI-level AI assistant that can answer questions about mule patterns, bank statistics, and system health, so that I can get instant analytical insights without manually querying the database.

#### Acceptance Criteria

1. THE Portal SHALL provide a new page at `/rbi/ai-chat` accessible from the sidebar.
2. THE AI_Chat SHALL display a scrollable message thread with user messages and AI responses.
3. WHEN the Nodal_Officer submits a question, THE AI_Chat SHALL send a `POST /api/rbi/ai/chat` request with the question text.
4. THE RBI_Server SHALL construct a system prompt that includes: total mule count across all banks, total transaction volume, per-bank mule counts, active alert counts, and the current date.
5. THE RBI_Server SHALL call the Groq_API using the same `call_groq` pattern as the bank section (model fallback list: `llama3-70b-8192`, `llama3-8b-8192`, `mixtral-8x7b-32768`, `gemma2-9b-it`).
6. WHILE the Groq_API call is in progress, THE AI_Chat SHALL display a typing indicator.
7. WHEN the Groq_API returns a response, THE AI_Chat SHALL append the response to the message thread.
8. IF the Groq_API returns an error or is unavailable, THEN THE RBI_Server SHALL return a 503 response and THE AI_Chat SHALL display a user-friendly error message.
9. THE RBI_Server SHALL read the `GROQ_API_KEY` from the environment (`.env` file in `rbi_section/backend/`).

---

### Requirement 7: Mule Network Clustering View

**User Story:** As a Nodal_Officer, I want to see detected mule rings displayed as labeled clusters in the network graph, so that I can identify coordinated laundering groups at a glance.

#### Acceptance Criteria

1. THE Portal SHALL provide a new page at `/rbi/clusters` accessible from the sidebar.
2. THE RBI_Server SHALL expose a `GET /api/network/clusters` endpoint that groups high-risk accounts (risk_score > 0.8) into clusters using connected-component analysis on the transaction graph.
3. WHEN the endpoint is called, THE RBI_Server SHALL return a list of clusters, each containing: `cluster_id`, `bank_id`, `node_count`, `total_volume`, and a `nodes` array with `account_id`, `name`, `risk_score`.
4. THE Cluster_View SHALL render each cluster as a visually grouped region on a ForceGraph2D canvas, with a distinct color per cluster and a visible cluster label.
5. WHEN the Nodal_Officer clicks a cluster label, THE Cluster_View SHALL display a side panel with the cluster's member accounts, total volume, and a risk summary.
6. THE Cluster_View SHALL display a legend showing the number of clusters detected and total nodes involved.

---

### Requirement 8: Bank Directive Inbox

**User Story:** As a Nodal_Officer, I want to send official directives to specific banks and track their acknowledgement status, so that I can enforce compliance actions and maintain an audit trail of RBI communications.

#### Acceptance Criteria

1. THE Portal SHALL provide a new page at `/rbi/directives` accessible from the sidebar.
2. THE RBI_DB SHALL contain a `directives` table with columns: `id` (TEXT PK), `bank_id` (TEXT), `subject` (TEXT), `body` (TEXT), `priority` (TEXT), `status` (TEXT: `Sent`, `Acknowledged`, `Overdue`), `sent_at` (TIMESTAMP), `acknowledged_at` (TIMESTAMP nullable), `due_date` (DATE).
3. THE Directive_Inbox SHALL display all directives in a table with columns: Directive ID, Target Bank, Subject, Priority, Status, Sent Date, Due Date, and an Acknowledge action.
4. WHEN the Nodal_Officer clicks "New Directive", THE Directive_Inbox SHALL display a modal form with fields: `bank_id` (dropdown of 5 banks), `subject`, `body`, `priority` (Normal / Urgent / Critical), and `due_date`.
5. WHEN the form is submitted, THE RBI_Server SHALL insert the directive into RBI_DB with `status` set to `Sent`, `id` formatted as `DIR-{YYYYMMDD}-{4-digit-sequence}`, and `sent_at` set to the current timestamp.
6. WHEN the Nodal_Officer clicks "Acknowledge" on a directive, THE RBI_Server SHALL update the directive's `status` to `Acknowledged` and set `acknowledged_at` to the current timestamp.
7. WHEN the current date exceeds a directive's `due_date` and `status` is still `Sent`, THE RBI_Server SHALL return `status` as `Overdue` in the listing response.
8. THE Directive_Inbox SHALL visually distinguish `Overdue` directives with a red badge and `Acknowledged` directives with a green badge.

---

### Requirement 9: Escalation Tracker

**User Story:** As a Nodal_Officer, I want to view and manage cases escalated from bank level to RBI, with a timeline and resolution status, so that I can ensure high-priority cases receive timely oversight.

#### Acceptance Criteria

1. THE Portal SHALL provide a new page at `/rbi/escalations` accessible from the sidebar.
2. THE RBI_DB SHALL contain an `escalations` table with columns: `id` (TEXT PK), `bank_id` (TEXT), `account_id` (TEXT), `case_summary` (TEXT), `severity` (TEXT: `Medium`, `High`, `Critical`), `status` (TEXT: `Open`, `Under Review`, `Resolved`, `Dismissed`), `assigned_officer` (TEXT), `escalated_at` (TIMESTAMP), `resolved_at` (TIMESTAMP nullable), `resolution_notes` (TEXT nullable).
3. THE Escalation_Tracker SHALL display all escalations in a table with columns: Escalation ID, Bank, Account ID, Severity, Status, Assigned Officer, Escalated Date, and Actions.
4. WHEN the Nodal_Officer clicks "New Escalation", THE Escalation_Tracker SHALL display a form with fields: `bank_id`, `account_id`, `case_summary`, `severity`, and `assigned_officer`.
5. WHEN the form is submitted, THE RBI_Server SHALL insert the escalation into RBI_DB with `status` set to `Open`, `id` formatted as `ESC-{YYYYMMDD}-{4-digit-sequence}`, and `escalated_at` set to the current timestamp.
6. WHEN the Nodal_Officer updates an escalation's status to `Resolved`, THE RBI_Server SHALL set `resolved_at` to the current timestamp and require a non-empty `resolution_notes` field.
7. IF `resolution_notes` is empty when resolving, THEN THE RBI_Server SHALL return a 400 error and THE Escalation_Tracker SHALL display an inline validation message.
8. THE Escalation_Tracker SHALL display a timeline panel for each escalation showing: escalation date, status changes, and resolution date (if resolved).
9. THE Escalation_Tracker SHALL display summary cards showing counts of Open, Under Review, and Resolved escalations.

---

### Requirement 10: Trend Analysis Page

**User Story:** As a Nodal_Officer, I want to view time-series charts of mule detection rates, alert volumes, and STR filings over time per bank, so that I can identify emerging patterns and measure the effectiveness of interventions.

#### Acceptance Criteria

1. THE Portal SHALL provide a new page at `/rbi/trends` accessible from the sidebar.
2. THE RBI_Server SHALL expose a `GET /api/trends/detection` endpoint that returns weekly mule detection counts per bank for the past 12 weeks, derived from account `created_at` or `flagged_at` timestamps in each Bank_DB.
3. THE RBI_Server SHALL expose a `GET /api/trends/alerts` endpoint that returns weekly alert counts per bank for the past 12 weeks, derived from the `alerts` table in each Bank_DB.
4. THE RBI_Server SHALL expose a `GET /api/trends/str-filings` endpoint that returns monthly STR filing counts for the past 12 months, derived from the `str_reports` table in RBI_DB.
5. THE Trend_Analysis SHALL render a multi-line `LineChart` (using recharts) for mule detection trends, with one line per bank, using the 5 sovereign gold color variants defined in `index.css`.
6. THE Trend_Analysis SHALL render a stacked `BarChart` (using recharts) for alert volume trends, with one bar segment per bank.
7. THE Trend_Analysis SHALL render a `AreaChart` (using recharts) for STR filing trends.
8. WHILE any trend endpoint is loading, THE Trend_Analysis SHALL display a skeleton loader for the corresponding chart.
9. THE Trend_Analysis SHALL provide a time-range selector allowing the Nodal_Officer to switch between "Last 4 Weeks", "Last 12 Weeks", and "Last 12 Months" views.
10. WHEN the time range is changed, THE Trend_Analysis SHALL re-fetch data from the relevant endpoints with the updated range parameter.

---

### Requirement 11: Bank ↔ RBI Communication Bridge

**User Story:** As a Nodal_Officer, I want the RBI portal to automatically receive escalated cases from the bank_section and push directives back to banks, so that both systems stay in sync without manual data entry.

#### Acceptance Criteria

1. BOTH the Bank_Server and the RBI_Server SHALL read a shared `RBI_INTERNAL_KEY` from their respective `.env` files to authenticate server-to-server requests.

2. THE Bank_Server SHALL expose a `GET /api/internal/escalated-cases` endpoint (no JWT required, `RBI_INTERNAL_KEY` header required) that returns all cases with `status = 'escalated'` from the bank's database, including fields: `case_id`, `account_id`, `severity`, `notes`, `typology`, `total_amount`, `created_at`, `assigned_to`.

3. THE Bank_Server SHALL expose a `POST /api/internal/directives` endpoint (no JWT required, `RBI_INTERNAL_KEY` header required) that accepts a directive payload (`id`, `subject`, `body`, `priority`, `due_date`) and inserts it into a `rbi_directives` table in the bank's database so bank analysts can view RBI directives from their portal.

4. THE Bank_Server SHALL expose a `GET /api/internal/directives` endpoint (no JWT required, `RBI_INTERNAL_KEY` header required) that returns all directives stored in the bank's `rbi_directives` table.

5. WHEN the RBI_Server creates a new directive via `POST /api/directives`, THE RBI_Server SHALL also call `POST /api/internal/directives` on the target Bank_Server (at `http://localhost:5002`) with the directive payload and the `RBI_INTERNAL_KEY` header.

6. WHEN the RBI_Server's `GET /api/escalations` endpoint is called, THE RBI_Server SHALL poll `GET /api/internal/escalated-cases` on the Bank_Server for each of the 5 banks and merge any new escalated cases into the `escalations` table in RBI_DB (deduplicating by `bank_id + case_id`).

7. IF the Bank_Server is unreachable during a sync, THE RBI_Server SHALL log the failure and return the last known escalations from RBI_DB rather than returning an error to the frontend.

8. THE bank_section frontend SHALL display a "RBI Directives" section in the sidebar (or within the existing Cases or Rules page) showing directives received from RBI, with fields: Directive ID, Subject, Priority, Due Date, and Status.

9. WHEN a bank analyst views a directive in the bank_section frontend, THE bank_section frontend SHALL call `GET /api/internal/directives?bank_id={id}` via the Bank_Server and render the results in a read-only table.

10. THE Bank_Server SHALL add a `rbi_directives` table to each bank's SQLite database (via `init_db.py` or a migration) with columns: `id` (TEXT PK), `subject` (TEXT), `body` (TEXT), `priority` (TEXT), `due_date` (DATE), `received_at` (TIMESTAMP), `status` (TEXT default `Received`).
