# Implementation Plan: RBI Portal Enhancements

## Overview

Incremental implementation covering: config/import bug fixes, backend endpoint additions, 6 new RBI frontend pages, and the Bank↔RBI communication bridge. Each task builds on the previous so no code is left orphaned.

## Tasks

- [ ] 1. Fix rbi_config.json DB paths
  - Update all 5 bank entries so `db_path` follows `bank_section/data/{bank_id}/{bank_id}_mule.db`
  - Add `name` field to each entry (e.g., `"name": "Axis Bank"`)
  - _Requirements: 2.1, 2.2_

  - [ ]* 1.1 Write property test for config DB path pattern
    - **Property 1: Config DB path pattern**
    - **Validates: Requirements 2.1, 2.2**

- [x] 2. Fix missing imports in ComplianceHub.jsx and PolicyManager.jsx
  - Add `useState`, `useEffect` from `react` to both files
  - Add `motion` from `framer-motion` to both files
  - Add `Download`, `Clock`, `CheckCircle2`, `FileCheck` from `lucide-react` to ComplianceHub
  - Add `Plus`, `AlertCircle`, `ToggleRight`, `ToggleLeft` from `lucide-react` to PolicyManager
  - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7_

  - [ ]* 2.1 Write unit tests for ComplianceHub and PolicyManager render
    - Verify both components render without runtime errors after import fix
    - _Requirements: 1.7_

- [x] 3. Add rbi_section/backend/.env
  - Create `.env` with `GROQ_API_KEY` and `RBI_INTERNAL_KEY` placeholders
  - _Requirements: 6.9, 11.1_

- [x] 4. Update rbi_section/init_rbi_db.py — add directives and escalations tables
  - Add `CREATE TABLE IF NOT EXISTS directives` with all columns from the data model
  - Add `CREATE TABLE IF NOT EXISTS escalations` with all columns from the data model
  - _Requirements: 8.2, 9.2_

- [x] 5. Update rbi_section/backend/server.py — heatmap and cross-bank endpoints
  - Load `GROQ_API_KEY` and `RBI_INTERNAL_KEY` from `.env`
  - Implement `get_bank_db(bank_id)` returning `None` for missing entries (offline handling)
  - Implement `GET /api/heatmap/regional` — aggregate mule counts by `branch_code` across all Bank_DBs
  - Implement updated `GET /api/network/cross-bank` — real counterparty-matched links with `cross_bank_link_count`
  - _Requirements: 2.2, 2.3, 3.1, 3.2, 4.1, 4.2, 4.3_

  - [ ]* 5.1 Write property test for heatmap response shape
    - **Property 2: Heatmap response shape**
    - **Validates: Requirements 3.1, 3.2**

  - [ ]* 5.2 Write property test for cross-bank link detection
    - **Property 3: Cross-bank link detection**
    - **Validates: Requirements 4.1, 4.2, 4.3**

- [x] 6. Update rbi_section/backend/server.py — STR and clusters endpoints
  - Implement `GET /api/str/flagged-accounts?bank_id={id}` — top 10 by `risk_score` descending
  - Implement `POST /api/reports/str` — validate required fields, insert into `str_reports` with `STR-YYYYMMDD-NNNN` id
  - Implement `GET /api/network/clusters` — connected-component clusters of accounts with `risk_score > 0.8`
  - _Requirements: 5.3, 5.4, 5.5, 5.6, 5.8, 7.2, 7.3_

  - [ ]* 6.1 Write property test for STR flagged-accounts ordering
    - **Property 4: STR flagged-accounts ordering**
    - **Validates: Requirements 5.3, 5.8**

  - [ ]* 6.2 Write property test for STR submission validation
    - **Property 5: STR submission validation**
    - **Validates: Requirements 5.4, 5.5**

  - [ ]* 6.3 Write property test for STR creation round-trip
    - **Property 6: STR creation round-trip**
    - **Validates: Requirements 5.6**

  - [ ]* 6.4 Write property test for cluster response shape
    - **Property 9: Cluster response shape and invariant**
    - **Validates: Requirements 7.2, 7.3**

- [x] 7. Update rbi_section/backend/server.py — AI chat endpoint
  - Implement `POST /api/rbi/ai/chat` — build system prompt with aggregate stats, call `call_groq` with model fallback list
  - Return HTTP 503 if all Groq models fail
  - _Requirements: 6.3, 6.4, 6.5, 6.8, 6.9_

  - [ ]* 7.1 Write property test for AI chat prompt completeness
    - **Property 7: AI chat prompt completeness**
    - **Validates: Requirements 6.4**

  - [ ]* 7.2 Write property test for Groq model fallback
    - **Property 8: Groq model fallback**
    - **Validates: Requirements 6.5**

- [x] 8. Update rbi_section/backend/server.py — directives and escalations CRUD endpoints
  - Implement `GET /api/directives` — list all, compute `Overdue` at query time for past-due `Sent` directives
  - Implement `POST /api/directives` — insert with `DIR-YYYYMMDD-NNNN` id, `status=Sent`, push to Bank_Server via `POST /api/internal/directives`
  - Implement `PUT /api/directives/<id>/acknowledge` — set `status=Acknowledged`, `acknowledged_at=now`
  - Implement `GET /api/escalations` — poll Bank_Server for each bank, merge new escalated cases (deduplicate by `bank_id+source_case_id`), return from RBI_DB
  - Implement `POST /api/escalations` — insert with `ESC-YYYYMMDD-NNNN` id, `status=Open`
  - Implement `PUT /api/escalations/<id>/status` — require non-empty `resolution_notes` when resolving, set `resolved_at=now`
  - _Requirements: 8.3, 8.4, 8.5, 8.6, 9.3, 9.4, 9.5, 9.6, 9.7, 11.5, 11.6, 11.7_

  - [ ]* 8.1 Write property test for directive creation round-trip
    - **Property 10: Directive creation round-trip**
    - **Validates: Requirements 8.4**

  - [ ]* 8.2 Write property test for directive acknowledgement state transition
    - **Property 11: Directive acknowledgement state transition**
    - **Validates: Requirements 8.5**

  - [ ]* 8.3 Write property test for overdue directive detection
    - **Property 12: Overdue directive detection**
    - **Validates: Requirements 8.6**

  - [ ]* 8.4 Write property test for escalation creation round-trip
    - **Property 13: Escalation creation round-trip**
    - **Validates: Requirements 9.4**

  - [ ]* 8.5 Write property test for escalation resolution requires notes
    - **Property 14: Escalation resolution requires notes**
    - **Validates: Requirements 9.5, 9.6**

  - [ ]* 8.6 Write property test for directive push on creation
    - **Property 17: Directive push on creation**
    - **Validates: Requirements 11.5**

  - [ ]* 8.7 Write property test for escalation sync deduplication
    - **Property 18: Escalation sync deduplication**
    - **Validates: Requirements 11.6**

- [x] 9. Update rbi_section/backend/server.py — trends endpoints
  - Implement `GET /api/trends/detection` — weekly mule detection counts per bank for past N weeks
  - Implement `GET /api/trends/alerts` — weekly alert counts per bank for past N weeks
  - Implement `GET /api/trends/str-filings` — monthly STR filing counts for past N months
  - Accept `weeks` / `months` query param (default 12)
  - _Requirements: 10.2, 10.3, 10.4_

  - [ ]* 9.1 Write property test for trend endpoint data shape
    - **Property 15: Trend endpoint data shape**
    - **Validates: Requirements 10.2, 10.3, 10.4**

- [ ] 10. Checkpoint — Ensure all backend tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 11. Fix RiskHeatmap.jsx — connect to real backend
  - Remove static `MAP_DATA` constant
  - Fetch from `GET /api/heatmap/regional` on mount
  - Add loading indicator and error fallback state
  - _Requirements: 3.3, 3.4, 3.5_

- [x] 12. Fix MuleCloud.jsx — real cross-bank links with distinct colors
  - Remove simulated link generation
  - Use `cross_bank_link_count` and real links from `GET /api/network/cross-bank`
  - Render cross-bank links in `#ef4444`, intra-bank links in existing color
  - Show "No cross-bank links detected" overlay when count is 0
  - _Requirements: 4.4, 4.5_

- [x] 13. Create STRBuilder.jsx page
  - Multi-step form: `bank_id` dropdown → fetch flagged accounts → `account_id`, `report_type`, `reason`, `priority`, `fiu_reference`
  - On `bank_id` select, call `GET /api/str/flagged-accounts?bank_id={id}` and show suggestions
  - Submit to `POST /api/reports/str`, display confirmation with generated ID, reset form on success
  - Inline error display for 400 responses
  - _Requirements: 5.1, 5.2, 5.3, 5.5, 5.7_

- [x] 14. Create AIChat.jsx page
  - Scrollable message thread with user and AI message bubbles
  - Typing indicator while awaiting Groq response
  - POST to `POST /api/rbi/ai/chat`, append response to thread
  - User-friendly error message on 503
  - _Requirements: 6.1, 6.2, 6.3, 6.6, 6.7, 6.8_

- [x] 15. Create ClusterView.jsx page
  - ForceGraph2D canvas rendering clusters as visually grouped regions with distinct colors per cluster and visible labels
  - Side panel on cluster label click showing member accounts, total volume, risk summary
  - Legend showing cluster count and total nodes
  - Fetch from `GET /api/network/clusters` on mount with loading/error states
  - _Requirements: 7.1, 7.4, 7.5, 7.6_

- [x] 16. Create DirectiveInbox.jsx page
  - Table with columns: Directive ID, Target Bank, Subject, Priority, Status, Sent Date, Due Date, Acknowledge action
  - "New Directive" button opens modal form: `bank_id`, `subject`, `body`, `priority`, `due_date`
  - Submit to `POST /api/directives`, refresh list on success
  - Acknowledge button calls `PUT /api/directives/<id>/acknowledge`
  - Red badge for `Overdue`, green badge for `Acknowledged`
  - _Requirements: 8.1, 8.3, 8.4, 8.5, 8.6, 8.7, 8.8_

- [x] 17. Create EscalationTracker.jsx page
  - Table with columns: Escalation ID, Bank, Account ID, Severity, Status, Assigned Officer, Escalated Date, Actions
  - Summary cards for Open / Under Review / Resolved counts
  - "New Escalation" form: `bank_id`, `account_id`, `case_summary`, `severity`, `assigned_officer`
  - Status update with `resolution_notes` required for Resolved; inline validation on 400
  - Timeline panel per escalation showing escalation date, status changes, resolution date
  - _Requirements: 9.1, 9.3, 9.4, 9.5, 9.6, 9.7, 9.8, 9.9_

- [x] 18. Create TrendAnalysis.jsx page
  - Multi-line `LineChart` (recharts) for mule detection trends, one line per bank using gold color variants
  - Stacked `BarChart` (recharts) for alert volume trends, one segment per bank
  - `AreaChart` (recharts) for STR filing trends
  - Skeleton loaders while each chart is loading
  - Time-range selector: "Last 4 Weeks" / "Last 12 Weeks" / "Last 12 Months"; re-fetch on change
  - _Requirements: 10.1, 10.5, 10.6, 10.7, 10.8, 10.9, 10.10_

- [x] 19. Update rbi_section Layout.jsx and App.jsx — add 6 new routes and sidebar items
  - Add sidebar entries: STR/CTR Builder (`/rbi/str-builder`), AI Analyst (`/rbi/ai-chat`), Mule Clusters (`/rbi/clusters`), Directive Inbox (`/rbi/directives`), Escalations (`/rbi/escalations`), Trend Analysis (`/rbi/trends`)
  - Add corresponding `<Route>` entries in App.jsx for all 6 new pages
  - _Requirements: 5.1, 6.1, 7.1, 8.1, 9.1, 10.1_

- [ ] 20. Checkpoint — Ensure all RBI frontend pages render correctly
  - Ensure all tests pass, ask the user if questions arise.

- [x] 21. Add Bank_Server internal endpoints (bank_section/backend/server.py)
  - Add `internal_key_required` decorator checking `RBI_INTERNAL_KEY` header; return 401 on mismatch
  - Implement `GET /api/internal/escalated-cases?bank_id={id}` — return cases with `status='escalated'`
  - Implement `POST /api/internal/directives?bank_id={id}` — `CREATE TABLE IF NOT EXISTS rbi_directives`, insert directive
  - Implement `GET /api/internal/directives?bank_id={id}` — return all rows from `rbi_directives`
  - _Requirements: 11.1, 11.2, 11.3, 11.4_

  - [ ]* 21.1 Write property test for internal endpoint authentication
    - **Property 16: Internal endpoint authentication**
    - **Validates: Requirements 11.2, 11.3, 11.4**

- [x] 22. Add rbi_directives table migration to bank_section/init_db.py
  - Add `CREATE TABLE IF NOT EXISTS rbi_directives` for each bank DB with all required columns
  - _Requirements: 11.10_

- [x] 23. Create RBIDirectives.jsx page in bank_section/bank-web/src/pages/
  - Read-only table showing directives from `GET /api/internal/directives?bank_id={id}`
  - Columns: Directive ID, Subject, Priority, Due Date, Status
  - Loading and error states
  - _Requirements: 11.8, 11.9_

- [x] 24. Update bank_section App.jsx and Layout.jsx — add RBI Directives route and sidebar item
  - Add "RBI Directives" sidebar entry pointing to `/app/rbi-directives`
  - Add corresponding `<Route>` in App.jsx for `RBIDirectives` page
  - _Requirements: 11.8_

- [x] 25. Final checkpoint — Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- Tasks marked with `*` are optional and can be skipped for a faster MVP
- Property tests use **Hypothesis** (Python backend) with a minimum of 100 iterations each
- Each task references specific requirements for traceability
- The `RBI_INTERNAL_KEY` must never be exposed to any frontend bundle
- All new RBI frontend pages follow the existing `motion.div` + `glass-card` + `var(--primary)` gold pattern
