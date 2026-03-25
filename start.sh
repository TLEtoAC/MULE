#!/usr/bin/env bash
# ============================================================
#  DETECTRA — Full Stack Launcher
#  Starts every frontend and backend in parallel.
#  Press Ctrl+C once to stop everything cleanly.
# ============================================================

set -e

# ── Resolve project root (directory this script lives in) ───
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# ── Colours ──────────────────────────────────────────────────
RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'
CYAN='\033[0;36m'; BOLD='\033[1m'; RESET='\033[0m'

# ── PID tracking ─────────────────────────────────────────────
PIDS=()

log()  { echo -e "${CYAN}[DETECTRA]${RESET} $*"; }
ok()   { echo -e "${GREEN}[  OK  ]${RESET} $*"; }
warn() { echo -e "${YELLOW}[ WARN ]${RESET} $*"; }
err()  { echo -e "${RED}[ FAIL ]${RESET} $*"; }

# ── Cleanup on exit ───────────────────────────────────────────
cleanup() {
  echo ""
  log "Shutting down all services..."
  for pid in "${PIDS[@]}"; do
    kill "$pid" 2>/dev/null && ok "Killed PID $pid" || true
  done
  log "All services stopped. Goodbye."
  exit 0
}
trap cleanup SIGINT SIGTERM

# ── Helper: start a process in background ────────────────────
# Usage: start_service <label> <log_file> <cwd> <cmd...>
start_service() {
  local label="$1"; local logfile="$2"; local cwd="$3"
  shift 3
  mkdir -p "$(dirname "$logfile")"
  log "Starting ${BOLD}${label}${RESET}..."
  (cd "$cwd" && "$@" >> "$logfile" 2>&1) &
  local pid=$!
  PIDS+=("$pid")
  ok "${label} started (PID ${pid}) → log: ${logfile}"
}

# ── Copy bank logos into bank-web public folder ──────────────
LOGO_SRC="$ROOT/web/src/features/banks/bank_section/logo banks"
LOGO_DST="$ROOT/web/src/features/banks/bank_section/bank-web/public/assets/logos"
mkdir -p "$LOGO_DST"
cp "$LOGO_SRC/sbi logo.jpg"                  "$LOGO_DST/sbi.jpg"
cp "$LOGO_SRC/HDFC-Bank-logo.jpg"            "$LOGO_DST/hdfc.jpg"
cp "$LOGO_SRC/axis bank logo.jpg"            "$LOGO_DST/axis.jpg"
cp "$LOGO_SRC/pnb logo.jpg"                  "$LOGO_DST/pnb.jpg"
cp "$LOGO_SRC/bank-of-maharashtra logo.jpg"  "$LOGO_DST/bom.jpg"
ok "Bank logos copied to public/assets/logos/"

echo ""
echo -e "${BOLD}${CYAN}╔══════════════════════════════════════════════════╗${RESET}"
echo -e "${BOLD}${CYAN}║        DETECTRA — Full Stack Launcher            ║${RESET}"
echo -e "${BOLD}${CYAN}╚══════════════════════════════════════════════════╝${RESET}"
echo ""

# ────────────────────────────────────────────────────────────
#  BACKENDS
# ────────────────────────────────────────────────────────────

# 1. Main backend (pipeline + SAR + enforcement + network)  → :5001
#    Uses the project-level venv if present, otherwise system python
PYTHON_MAIN="python"
if [ -f "$ROOT/venv/bin/python" ]; then
  PYTHON_MAIN="$ROOT/venv/bin/python"
elif [ -f "$ROOT/venv/Scripts/python.exe" ]; then
  PYTHON_MAIN="$ROOT/venv/Scripts/python.exe"
fi

start_service \
  "Main Backend (port 5001)" \
  "$LOGS/backend_main.log" \
  "$ROOT/backend" \
  "$PYTHON_MAIN" server.py

# 2. Bank section backend  → :5002
PYTHON_BANK="python"
BANK_BACKEND="$ROOT/web/src/features/banks/bank_section/backend"
if [ -f "$ROOT/venv/bin/python" ]; then
  PYTHON_BANK="$ROOT/venv/bin/python"
elif [ -f "$ROOT/venv/Scripts/python.exe" ]; then
  PYTHON_BANK="$ROOT/venv/Scripts/python.exe"
fi

start_service \
  "Bank Backend (port 5002)" \
  "$LOGS/backend_bank.log" \
  "$BANK_BACKEND" \
  "$PYTHON_BANK" server.py

# 3. RBI section backend  → :5003
PYTHON_RBI="python"
RBI_BACKEND="$ROOT/web/src/features/rbi/rbi_section/backend"
if [ -f "$ROOT/venv/bin/python" ]; then
  PYTHON_RBI="$ROOT/venv/bin/python"
elif [ -f "$ROOT/venv/Scripts/python.exe" ]; then
  PYTHON_RBI="$ROOT/venv/Scripts/python.exe"
fi

start_service \
  "RBI Backend (port 5003)" \
  "$LOGS/backend_rbi.log" \
  "$RBI_BACKEND" \
  "$PYTHON_RBI" server.py

# ────────────────────────────────────────────────────────────
#  FRONTENDS
# ────────────────────────────────────────────────────────────

# 4. Main Detectra web  → :5173
start_service \
  "Main Web (port 5173)" \
  "$LOGS/frontend_main.log" \
  "$ROOT/web" \
  npm run dev

# 5. Bank web  → :5175
start_service \
  "Bank Web (port 5175)" \
  "$LOGS/frontend_bank.log" \
  "$ROOT/web/src/features/banks/bank_section/bank-web" \
  npm run dev

# 6. RBI web  → :5174
start_service \
  "RBI Web (port 5174)" \
  "$LOGS/frontend_rbi.log" \
  "$ROOT/web/src/features/rbi/rbi_section/rbi-web" \
  npm run dev

# ────────────────────────────────────────────────────────────
#  Summary
# ────────────────────────────────────────────────────────────
echo ""
echo -e "${BOLD}${GREEN}All 6 services launched.${RESET}"
echo ""
echo -e "  ${CYAN}Main Website   ${RESET}→  http://localhost:5173"
echo -e "  ${CYAN}Bank Portal    ${RESET}→  http://localhost:5175  (embedded in main)"
echo -e "  ${CYAN}RBI Portal     ${RESET}→  http://localhost:5174  (embedded in main)"
echo -e "  ${CYAN}Main Backend   ${RESET}→  http://localhost:5001/api/health"
echo -e "  ${CYAN}Bank Backend   ${RESET}→  http://localhost:5002/api/auth/banks"
echo -e "  ${CYAN}RBI Backend    ${RESET}→  http://localhost:5003/api/health"
echo ""
echo -e "  Logs → ${LOGS}/"
echo ""
echo -e "${YELLOW}Press Ctrl+C to stop everything.${RESET}"
echo ""

# ── Wait forever (until Ctrl+C) ──────────────────────────────
wait
