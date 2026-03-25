# Design Document: RBI Portal Enhancements

## Overview

This document describes the technical design for the Detectra RBI Intelligence Portal enhancements. The work spans three areas:

1. **Bug fixes** to 4 existing pages/configs (missing imports, wrong DB paths, static mock data, simulated graph links).
2. **6 new frontend pages** with corresponding backend endpoints.
3. **Bank ↔ RBI Communication Bridge** — bidirectional server-to-server data exchange secured by a shared `RBI_INTERNAL_KEY`.

The system is a two-server architecture: `RBI_Server` (Flask, port 5003) reads from `rbi.db` and from per-bank SQLite databases; `Bank_Server` (Flask, port 5002) serves JWT-authenticated bank analysts. New internal endpoints on `Bank_Server` use header-based API key auth instead of JWT, allowing `RBI_Server` to call them directly.

---

## Architecture

```mermaid
graph TD
    subgraph RBI Portal (port 5174)
        RBI_FE[React/Vite Frontend]
    end

    subgraph RBI Backend (port 5003)
        RBI_BE[Flask server.py]
        RBI_DB[(rbi.db)]
    end

    subgraph Bank Backend (port 5002)
        BANK_BE[Flask server.py]
        BANK_DB_AXIS[(axis_mule.db)]
        BANK_DB_SBI[(sbi_mule.db)]
        BANK_DB_HDFC[(hdfc_mule.db)]
        BANK_DB_PNB[(pnb_mule.db)]
        BANK_DB_BOM[(bom_mule.db)]
    end

    subgraph Bank Portal (port 5173)
        BANK_FE[React/Vite Frontend]
    end

    RBI_FE -->|/api/*| RBI_BE
    RBI_BE -->|reads| RBI_DB
    RBI_BE -->|reads| BANK_DB_AXIS
    RBI_BE -->|reads| BANK_DB_SBI
    RBI_BE -->|reads| BANK_DB_HDFC
    RBI_BE -->|reads| BANK_DB_PNB
    RBI_BE -->|reads| BANK_DB_BOM
    RBI_BE -->|POST /api/internal/directives\nRBI_INTERNAL_KEY| BANK_BE
    RBI_BE -->|GET /api/internal/escalated-cases\nRBI_INTERNAL_KEY| BANK_BE
    BANK_FE -->|/api/*| BANK_BE
    BANK_BE -->|reads/writes| BANK_DB_AXIS
```

**Key design decisions:**

- `RBI_Server` accesses bank databases **directly** (file-level SQLite reads) for aggregate analytics — this avoids network overhead for read-heavy operations like heatmap and trend queries.
- `RBI_Server` calls `Bank_Server` over HTTP only for the bridge operations (directives push, escalation pull) — these require the bank's own write path and audit trail.
- The `RBI_INTERNAL_KEY` is a shared secret in both `.env` files; it is never exposed to the frontend.
- All new RBI frontend pages follow the existing pattern: `motion.div` wrapper, `glass-card` / `data-table` / `btn` CSS classes, `var(--primary)` gold color scheme.

---

## Components and Interfaces

### Backend: RBI_Server (`rbi_section/backend/server.py`)

New and modified endpoints:

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/heatmap/regional` | Aggregate mule counts by branch_code across all Bank_DBs |
| GET | `/api/network/cross-bank` | Real counterparty-matched cross-bank links (replaces simulated) |
| GET | `/api/network/clusters` | Connected-component clusters of high-risk accounts |
| POST | `/api/reports/str` | Submit a new STR/CTR report |
| GET | `/api/str/flagged-accounts` | Top 10 high-risk accounts for a given bank |
| POST | `/api/rbi/ai/chat` | RBI-level AI chat via Groq API |
| GET | `/api/directives` | List all directives from RBI_DB |
| POST | `/api/directives` | Create directive, persist to RBI_DB, push to Bank_Server |
| PUT | `/api/directives/<id>/acknowledge` | Mark directive acknowledged |
| GET | `/api/escalations` | List escalations (polls Bank_Server, merges into RBI_DB) |
| POST | `/api/escalations` | Create manual escalation in RBI_DB |
| PUT | `/api/escalations/<id>/status` | Update escalation status |
| GET | `/api/trends/detection` | Weekly mule detection counts per bank |
| GET | `/api/trends/alerts` | Weekly alert counts per bank |
| GET | `/api/trends/str-filings` | Monthly STR filing counts |

### Backend: Bank_Server (`bank_section/backend/server.py`)

New internal endpoints (no JWT, `RBI_INTERNAL_KEY` header required):

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/internal/escalated-cases` | Returns cases with `status='escalated'` |
| POST | `/api/internal/directives` | Inserts directive into bank's `rbi_directives` table |
| GET | `/api/internal/directives` | Returns all directives from bank's `rbi_directives` table |

The `bank_id` is passed as a query parameter (`?bank_id=axis`) so the single Bank_Server can route to the correct database.

### Frontend: RBI Portal (`rbi_section/rbi-web/src/`)

New pages and sidebar entries:

| Route | Component | Sidebar Label |
|-------|-----------|---------------|
| `/rbi/str-builder` | `STRBuilder.jsx` | STR/CTR Builder |
| `/rbi/ai-chat` | `AIChat.jsx` | AI Analyst |
| `/rbi/clusters` | `ClusterView.jsx` | Mule Clusters |
| `/rbi/directives` | `DirectiveInbox.jsx` | Directive Inbox |
| `/rbi/escalations` | `EscalationTracker.jsx` | Escalations |
| `/rbi/trends` | `TrendAnalysis.jsx` | Trend Analysis |

### Frontend: Bank Portal (`bank_section/bank-web/src/`)

New page:

| Route | Component | Sidebar Label |
|-------|-----------|---------------|
| `/app/rbi-directives` | `RBIDirectives.jsx` | RBI Directives |

---

## Data Models

### RBI_DB (`rbi_section/data/rbi.db`) — New Tables

**`directives`**
```sql
CREATE TABLE IF NOT EXISTS directives (
    id TEXT PRIMARY KEY,           -- DIR-YYYYMMDD-NNNN
    bank_id TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    priority TEXT NOT NULL,        -- Normal, Urgent, Critical
    status TEXT NOT NULL DEFAULT 'Sent',  -- Sent, Acknowledged, Overdue
    sent_at TIMESTAMP NOT NULL,
    acknowledged_at TIMESTAMP,
    due_date DATE NOT NULL
);
```

**`escalations`**
```sql
CREATE TABLE IF NOT EXISTS escalations (
    id TEXT PRIMARY KEY,           -- ESC-YYYYMMDD-NNNN
    bank_id TEXT NOT NULL,
    account_id TEXT NOT NULL,
    case_summary TEXT NOT NULL,
    severity TEXT NOT NULL,        -- Medium, High, Critical
    status TEXT NOT NULL DEFAULT 'Open',  -- Open, Under Review, Resolved, Dismissed
    assigned_officer TEXT NOT NULL,
    escalated_at TIMESTAMP NOT NULL,
    resolved_at TIMESTAMP,
    resolution_notes TEXT,
    source_case_id TEXT            -- bank case_id if synced from Bank_Server
);
```

**`str_reports`** — existing table, no schema change needed. The `id` generation logic moves to the server.

### Bank_DB (each `{bank_id}_mule.db`) — New Table

**`rbi_directives`**
```sql
CREATE TABLE IF NOT EXISTS rbi_directives (
    id TEXT PRIMARY KEY,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    priority TEXT NOT NULL,
    due_date DATE NOT NULL,
    received_at TIMESTAMP NOT NULL,
    status TEXT NOT NULL DEFAULT 'Received'
);
```

This table is created by `bank_section/init_db.py` (migration added) and also lazily created by the `POST /api/internal/directives` handler if it doesn't exist.

### Config Fix (`rbi_section/config/rbi_config.json`)

Current (broken):
```json
{ "id": "axis", "db_path": "bank_section/data/axis.db" }
```

Fixed:
```json
{ "id": "axis", "name": "Axis Bank", "db_path": "bank_section/data/axis/axis_mule.db" }
```

All 5 banks follow the pattern `bank_section/data/{bank_id}/{bank_id}_mule.db`.

---

## Correctness Properties


*A property is a characteristic or behavior that should hold true across all valid executions of a system — essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Config DB path pattern

*For any* bank entry in `rbi_config.json`, the `db_path` value must match the pattern `bank_section/data/{bank_id}/{bank_id}_mule.db`, and `get_bank_db(bank_id)` must resolve to a path rooted at the project root.

**Validates: Requirements 2.1, 2.2**

### Property 2: Heatmap response shape

*For any* call to `GET /api/heatmap/regional`, every element in the returned JSON array must contain the fields `region`, `mule_count`, `total_accounts`, and `risk_level`, and `mule_count` must be ≤ `total_accounts`.

**Validates: Requirements 3.1, 3.2**

### Property 3: Cross-bank link detection

*For any* pair of bank databases where a transaction's `counterparty` field matches an `account_id` in a different bank, the `GET /api/network/cross-bank` response must include a link between those two nodes, and the `cross_bank_link_count` in the summary must equal the number of such links.

**Validates: Requirements 4.1, 4.2, 4.3**

### Property 4: STR flagged-accounts ordering

*For any* valid `bank_id`, the `GET /api/str/flagged-accounts?bank_id={id}` endpoint must return at most 10 accounts, and the returned list must be sorted by `risk_score` in descending order.

**Validates: Requirements 5.3, 5.8**

### Property 5: STR submission validation

*For any* POST to `POST /api/reports/str` that is missing one or more of `bank_id`, `account_id`, `reason`, or `priority`, the server must return HTTP 400 with a descriptive error message.

**Validates: Requirements 5.4, 5.5**

### Property 6: STR creation round-trip

*For any* valid STR submission, after the server returns success the record in `str_reports` must have: `id` matching `STR-YYYYMMDD-NNNN`, `status = 'Received'`, and `created_at` set to a non-null timestamp.

**Validates: Requirements 5.6**

### Property 7: AI chat prompt completeness

*For any* call to `POST /api/rbi/ai/chat`, the system prompt constructed by the server must contain total mule count, total transaction volume, per-bank mule counts, active alert counts, and the current date before being sent to the Groq API.

**Validates: Requirements 6.4**

### Property 8: Groq model fallback

*For any* Groq API call where the primary model (`llama3-70b-8192`) returns an error, the server must attempt the next model in the fallback list (`llama3-8b-8192`, `mixtral-8x7b-32768`, `gemma2-9b-it`) before returning a failure response.

**Validates: Requirements 6.5**

### Property 9: Cluster response shape and invariant

*For any* call to `GET /api/network/clusters`, every cluster in the response must contain `cluster_id`, `bank_id`, `node_count`, `total_volume`, and a `nodes` array; `node_count` must equal `len(nodes)`; and no `account_id` must appear in more than one cluster.

**Validates: Requirements 7.2, 7.3**

### Property 10: Directive creation round-trip

*For any* valid directive payload submitted to `POST /api/directives`, the record inserted into `directives` must have `status = 'Sent'`, `id` matching `DIR-YYYYMMDD-NNNN`, and `sent_at` set to a non-null timestamp.

**Validates: Requirements 8.4**

### Property 11: Directive acknowledgement state transition

*For any* directive with `status = 'Sent'`, calling `PUT /api/directives/<id>/acknowledge` must result in `status = 'Acknowledged'` and `acknowledged_at` being set to a non-null timestamp.

**Validates: Requirements 8.5**

### Property 12: Overdue directive detection

*For any* directive where `due_date` is in the past and `status` is `'Sent'`, the `GET /api/directives` listing response must return `status = 'Overdue'` for that directive.

**Validates: Requirements 8.6**

### Property 13: Escalation creation round-trip

*For any* valid escalation payload submitted to `POST /api/escalations`, the record inserted into `escalations` must have `status = 'Open'`, `id` matching `ESC-YYYYMMDD-NNNN`, and `escalated_at` set to a non-null timestamp.

**Validates: Requirements 9.4**

### Property 14: Escalation resolution requires notes

*For any* attempt to update an escalation's status to `'Resolved'` with an empty or missing `resolution_notes`, the server must return HTTP 400; when `resolution_notes` is non-empty, `resolved_at` must be set to a non-null timestamp.

**Validates: Requirements 9.5, 9.6**

### Property 15: Trend endpoint data shape

*For any* call to `GET /api/trends/detection` or `GET /api/trends/alerts` with a `weeks` parameter N, the response must contain exactly N weekly data points per bank; for `GET /api/trends/str-filings` with a `months` parameter M, the response must contain exactly M monthly data points.

**Validates: Requirements 10.2, 10.3, 10.4**

### Property 16: Internal endpoint authentication

*For any* request to `/api/internal/escalated-cases`, `/api/internal/directives` (POST or GET) that does not include the correct `RBI_INTERNAL_KEY` header, the Bank_Server must return HTTP 401 or 403 and must not return or modify any data.

**Validates: Requirements 11.2, 11.3, 11.4**

### Property 17: Directive push on creation

*For any* directive created via `POST /api/directives` on the RBI_Server, the RBI_Server must make a `POST /api/internal/directives` call to the Bank_Server for the target bank with the same directive payload and the `RBI_INTERNAL_KEY` header.

**Validates: Requirements 11.5**

### Property 18: Escalation sync deduplication

*For any* escalated case on the Bank_Server that has already been merged into `escalations` in RBI_DB, a subsequent call to `GET /api/escalations` must not create a duplicate row (deduplication by `bank_id + source_case_id`).

**Validates: Requirements 11.6**

---

## Error Handling

### RBI_Server

- **Missing bank DB**: `get_bank_db` returns `None` if the config entry is missing; callers check for `None` and append `{"status": "offline"}` to the response rather than raising.
- **DB read errors**: All bank DB queries are wrapped in `try/except`; errors are caught and the bank is marked `{"status": "error", "error": str(e)}`.
- **Bank_Server unreachable** (bridge calls): `requests.post/get` calls to `http://localhost:5002` are wrapped in `try/except requests.RequestException`; on failure the RBI_Server logs the error and continues with cached RBI_DB data.
- **Groq API errors**: The existing `call_groq` fallback pattern is reused. If all models fail, the endpoint returns HTTP 503 with `{"error": "AI service unavailable"}`.
- **Validation errors**: All POST endpoints validate required fields and return HTTP 400 with `{"error": "<field> is required"}` for the first missing field.
- **Overdue directive logic**: Computed at query time in the `GET /api/directives` handler using `datetime.now().date() > due_date and status == 'Sent'`; no background job needed.

### Bank_Server (new internal endpoints)

- **Missing RBI_INTERNAL_KEY**: A decorator `internal_key_required` checks `request.headers.get('RBI_INTERNAL_KEY')` against the env var; returns HTTP 401 if missing or incorrect.
- **Missing bank_id param**: Returns HTTP 400 if `bank_id` query param is absent.
- **DB not found**: Returns HTTP 404 if the bank config or DB file doesn't exist.
- **rbi_directives table missing**: The `POST /api/internal/directives` handler runs `CREATE TABLE IF NOT EXISTS rbi_directives ...` before inserting, ensuring the table exists even if `init_db.py` hasn't been re-run.

### Frontend

- All pages use a `loading` state with a spinner/skeleton and an `error` state with an inline error message.
- API errors surface the `error` field from the response body when available, falling back to a generic message.

---

## Testing Strategy

### Dual Testing Approach

Both unit tests and property-based tests are required. Unit tests cover specific examples, integration points, and edge cases. Property tests verify universal correctness across randomized inputs.

### Unit Tests

Focus areas:
- Render tests for ComplianceHub and PolicyManager (verify no runtime error after import fix).
- API mock tests for each new frontend page (verify correct endpoint is called on mount, loading/error states render correctly).
- Edge case: `get_bank_db` with a non-existent bank_id returns `None`.
- Edge case: `GET /api/escalations` when Bank_Server is unreachable returns cached data without crashing.
- Edge case: `PUT /api/escalations/<id>/status` with `status=Resolved` and empty `resolution_notes` returns 400.
- Integration: directive creation triggers Bank_Server push (mock `requests.post`).

### Property-Based Tests

Library: **Hypothesis** (Python) for backend properties; **fast-check** (TypeScript/JS) for frontend properties where applicable.

Each property test runs a minimum of **100 iterations**.

Tag format: `# Feature: rbi-portal-enhancements, Property {N}: {property_text}`

| Property | Test Description |
|----------|-----------------|
| P1 | Generate all 5 bank IDs, assert `db_path` matches pattern and resolved path starts with project root |
| P2 | Mock bank DBs with random branch data, call heatmap endpoint, assert every element has required fields and `mule_count <= total_accounts` |
| P3 | Generate random cross-bank transaction pairs, call cross-bank endpoint, assert all matching pairs appear as links and `cross_bank_link_count` is correct |
| P4 | Generate random bank DBs with N accounts, call flagged-accounts, assert len ≤ 10 and list is sorted descending by risk_score |
| P5 | Generate all subsets of {bank_id, account_id, reason, priority}, assert missing-field submissions return 400 |
| P6 | Generate random valid STR payloads, submit, query DB, assert id pattern, status, and created_at |
| P7 | Generate random system stats, call prompt-builder function, assert all required fields appear in the output string |
| P8 | Mock Groq API to fail on first N models, assert server tries next model in list |
| P9 | Generate random high-risk account graphs, call clusters endpoint, assert shape invariants and no duplicate account_ids across clusters |
| P10 | Generate random directive payloads, submit, query DB, assert id pattern, status=Sent, sent_at set |
| P11 | Generate directives in Sent status, acknowledge, assert status=Acknowledged and acknowledged_at set |
| P12 | Generate directives with past due_date and status=Sent, call listing, assert Overdue returned |
| P13 | Generate random escalation payloads, submit, query DB, assert id pattern, status=Open, escalated_at set |
| P14 | Generate escalation resolve attempts with empty/non-empty notes, assert 400 for empty and resolved_at set for non-empty |
| P15 | Call trend endpoints with random N (weeks/months), assert exactly N data points per bank/total |
| P16 | Generate random headers (missing key, wrong key, correct key), assert 401/403 for invalid and 200 for valid |
| P17 | Mock Bank_Server, create directive, assert mock received exactly one POST with correct payload and key |
| P18 | Sync same escalated case twice, assert only one row in escalations table |
