"""
Bank Section Backend API Server
Secure, config-driven, multi-tenant Flask server
with isolated SQLite databases per bank.
"""
from flask import Flask, jsonify, request, g
from flask_cors import CORS
from dotenv import load_dotenv
from functools import wraps
import sqlite3
import json
import os
import sys
import hashlib
import jwt
import urllib.request
from datetime import datetime, timedelta

# ── Setup ─────────────────────────────────────────────────────────────────────
BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
BANK_SECTION_DIR = os.path.dirname(BACKEND_DIR)
CONFIG_DIR = os.path.join(BANK_SECTION_DIR, "config", "banks")

load_dotenv(os.path.join(BACKEND_DIR, ".env"))
GROQ_API_KEY     = os.environ.get("GROQ_API_KEY", "")
JWT_SECRET       = os.environ.get("JWT_SECRET", "detectra_fallback_secret")
RBI_INTERNAL_KEY = os.environ.get("RBI_INTERNAL_KEY", "")

app = Flask(__name__)
CORS(app)

# ── Config Loader ─────────────────────────────────────────────────────────────
_bank_configs = {}

def load_all_configs():
    global _bank_configs
    _bank_configs = {}
    for fname in os.listdir(CONFIG_DIR):
        if fname.endswith(".json"):
            with open(os.path.join(CONFIG_DIR, fname), "r") as f:
                cfg = json.load(f)
                _bank_configs[cfg["bank_id"]] = cfg
    print(f"[OK] Loaded configs for {len(_bank_configs)} bank(s): {list(_bank_configs.keys())}")

def get_bank_config(bank_id):
    return _bank_configs.get(bank_id)

# ── Database Access ───────────────────────────────────────────────────────────
def get_db(bank_id):
    cfg = get_bank_config(bank_id)
    if not cfg:
        return None
    db_path = os.path.join(BANK_SECTION_DIR, cfg["db_path"])
    if not os.path.exists(db_path):
        return None
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn

def audit_log(conn, user_email, action, target_type, target_id, details=""):
    conn.execute(
        "INSERT INTO audit_log (user_email, action, target_type, target_id, details, timestamp) VALUES (?,?,?,?,?,?)",
        (user_email, action, target_type, target_id, details, datetime.now().isoformat())
    )
    conn.commit()

# ── JWT Auth ──────────────────────────────────────────────────────────────────
def create_token(user_row, bank_id):
    payload = {
        "user_id": user_row["user_id"],
        "email": user_row["email"],
        "name": user_row["name"],
        "role": user_row["role"],
        "bank_id": bank_id,
        "exp": datetime.utcnow() + timedelta(hours=12)
    }
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")

def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = request.headers.get("Authorization", "").replace("Bearer ", "")
        if not token:
            return jsonify({"error": "Token required"}), 401
        try:
            payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
            g.user = payload
        except jwt.ExpiredSignatureError:
            return jsonify({"error": "Token expired"}), 401
        except jwt.InvalidTokenError:
            return jsonify({"error": "Invalid token"}), 401
        return f(*args, **kwargs)
    return decorated

# ── Auth Endpoints ────────────────────────────────────────────────────────────
@app.route("/api/auth/login", methods=["POST"])
def login():
    body = request.get_json(force=True, silent=True) or {}
    email = (body.get("email") or "").strip()
    password = (body.get("password") or "").strip()
    bank_id = (body.get("bank_id") or "").strip()

    if not all([email, password, bank_id]):
        return jsonify({"error": "email, password, and bank_id are required"}), 400

    conn = get_db(bank_id)
    if not conn:
        return jsonify({"error": "Bank not found"}), 404

    pw_hash = hashlib.sha256(password.encode()).hexdigest()
    user = conn.execute(
        "SELECT * FROM users WHERE email = ? AND password_hash = ? AND is_active = 1",
        (email, pw_hash)
    ).fetchone()

    if not user:
        conn.close()
        return jsonify({"error": "Invalid credentials"}), 401

    token = create_token(user, bank_id)
    cfg = get_bank_config(bank_id)
    audit_log(conn, email, "login", "user", str(user["user_id"]))
    conn.close()

    return jsonify({
        "token": token,
        "user": {"name": user["name"], "email": user["email"], "role": user["role"]},
        "bank": {"id": bank_id, "name": cfg["display_name"], "logo": cfg.get("logo", ""), "theme": cfg.get("theme_overrides", {})}
    })

@app.route("/api/auth/banks", methods=["GET"])
def list_banks():
    banks = []
    for bid, cfg in _bank_configs.items():
        banks.append({
            "id": bid,
            "name": cfg["display_name"],
            "logo": cfg.get("logo", ""),
            "theme": cfg.get("theme_overrides", {})
        })
    return jsonify({"banks": banks})

# ── Dashboard ─────────────────────────────────────────────────────────────────
@app.route("/api/dashboard", methods=["GET"])
@token_required
def dashboard():
    bank_id = g.user["bank_id"]
    conn = get_db(bank_id)
    if not conn:
        return jsonify({"error": "Database not found"}), 500

    c = conn.cursor()
    total_accounts = c.execute("SELECT COUNT(*) FROM accounts").fetchone()[0]
    total_mules = c.execute("SELECT COUNT(*) FROM risk_scores WHERE is_mule = 1").fetchone()[0]
    total_alerts = c.execute("SELECT COUNT(*) FROM alerts WHERE is_read = 0").fetchone()[0]
    total_cases = c.execute("SELECT COUNT(*) FROM cases").fetchone()[0]
    open_cases = c.execute("SELECT COUNT(*) FROM cases WHERE status NOT IN ('closed','dismissed')").fetchone()[0]
    total_tx = c.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
    suspicious_volume = c.execute("SELECT COALESCE(SUM(amount), 0) FROM transactions WHERE label = 'mule'").fetchone()[0]

    # Severity distribution
    severity_dist = {}
    for row in c.execute("SELECT severity, COUNT(*) as cnt FROM alerts GROUP BY severity"):
        severity_dist[row[0]] = row[1]

    # Recent alerts
    recent_alerts = [dict(r) for r in c.execute(
        "SELECT * FROM alerts ORDER BY risk_magnitude DESC, created_at DESC LIMIT 10"
    ).fetchall()]

    conn.close()
    cfg = get_bank_config(bank_id)
    return jsonify({
        "bank": {"id": bank_id, "name": cfg["display_name"], "theme": cfg.get("theme_overrides", {})},
        "stats": {
            "totalAccounts": total_accounts,
            "flaggedMules": total_mules,
            "unreadAlerts": total_alerts,
            "totalCases": total_cases,
            "openCases": open_cases,
            "totalTransactions": total_tx,
            "suspiciousVolume": round(suspicious_volume, 2),
        },
        "severityDistribution": severity_dist,
        "recentAlerts": recent_alerts,
    })

# ── Accounts & 360° Profile ──────────────────────────────────────────────────
@app.route("/api/accounts", methods=["GET"])
@token_required
def list_accounts():
    bank_id = g.user["bank_id"]
    conn = get_db(bank_id)
    page = int(request.args.get("page", 1))
    per_page = int(request.args.get("per_page", 50))
    search = request.args.get("search", "").strip()
    risk_filter = request.args.get("risk", "").strip()
    offset = (page - 1) * per_page

    query = """
        SELECT a.*, r.risk_score as final_risk_score, r.risk_tier, r.is_mule, r.primary_reason
        FROM accounts a
        LEFT JOIN risk_scores r ON a.account_id = r.account_id
    """
    conditions = []
    params = []

    if search:
        conditions.append("(a.account_id LIKE ? OR a.name LIKE ? OR a.customer_id LIKE ?)")
        params.extend([f"%{search}%", f"%{search}%", f"%{search}%"])
    if risk_filter:
        conditions.append("r.risk_tier = ?")
        params.append(risk_filter)

    if conditions:
        query += " WHERE " + " AND ".join(conditions)

    total = conn.execute(f"SELECT COUNT(*) FROM ({query})", params).fetchone()[0]
    query += " ORDER BY COALESCE(r.risk_score, 0) DESC LIMIT ? OFFSET ?"
    params.extend([per_page, offset])

    rows = [dict(r) for r in conn.execute(query, params).fetchall()]
    audit_log(conn, g.user["email"], "view_accounts", "accounts", f"page={page}", f"search={search}")
    conn.close()
    return jsonify({"accounts": rows, "total": total, "page": page, "per_page": per_page})

@app.route("/api/accounts/<account_id>/360", methods=["GET"])
@token_required
def account_360(account_id):
    bank_id = g.user["bank_id"]
    conn = get_db(bank_id)

    account = conn.execute("SELECT * FROM accounts WHERE account_id = ?", (account_id,)).fetchone()
    if not account:
        conn.close()
        return jsonify({"error": "Account not found"}), 404

    risk = conn.execute("SELECT * FROM risk_scores WHERE account_id = ?", (account_id,)).fetchone()
    transactions = [dict(r) for r in conn.execute(
        "SELECT * FROM transactions WHERE account_id = ? ORDER BY timestamp DESC LIMIT 100", (account_id,)
    ).fetchall()]
    alerts = [dict(r) for r in conn.execute(
        "SELECT * FROM alerts WHERE account_id = ? ORDER BY created_at DESC", (account_id,)
    ).fetchall()]
    cases = [dict(r) for r in conn.execute(
        "SELECT * FROM cases WHERE account_id = ? ORDER BY created_at DESC", (account_id,)
    ).fetchall()]
    feedback = [dict(r) for r in conn.execute(
        "SELECT * FROM analyst_feedback WHERE account_id = ? ORDER BY created_at DESC", (account_id,)
    ).fetchall()]

    # Counterparty analysis
    counterparties = [dict(r) for r in conn.execute("""
        SELECT counterparty, COUNT(*) as tx_count, SUM(amount) as total_amount,
               AVG(amount) as avg_amount, direction
        FROM transactions WHERE account_id = ?
        GROUP BY counterparty, direction ORDER BY total_amount DESC LIMIT 20
    """, (account_id,)).fetchall()]

    audit_log(conn, g.user["email"], "view_360", "account", account_id)
    conn.close()

    return jsonify({
        "account": dict(account),
        "risk": dict(risk) if risk else None,
        "transactions": transactions,
        "alerts": alerts,
        "cases": cases,
        "feedback": feedback,
        "counterparties": counterparties,
    })

# ── Dataset CRUD ──────────────────────────────────────────────────────────────
@app.route("/api/accounts", methods=["POST"])
@token_required
def add_account():
    if g.user["role"] not in ("admin", "supervisor"):
        return jsonify({"error": "Insufficient permissions"}), 403
    bank_id = g.user["bank_id"]
    conn = get_db(bank_id)
    body = request.get_json(force=True, silent=True) or {}
    required = ["account_id", "customer_id", "name"]
    for r in required:
        if not body.get(r):
            conn.close()
            return jsonify({"error": f"{r} is required"}), 400
    try:
        conn.execute("""
            INSERT INTO accounts (account_id, customer_id, name, phone_number, account_type, account_status, balance_after, branch_code, risk_score, risk_category)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (body["account_id"], body["customer_id"], body["name"], body.get("phone_number",""),
              body.get("account_type","savings"), body.get("account_status","active"),
              body.get("balance_after", 0), body.get("branch_code",""), body.get("risk_score", 0),
              body.get("risk_category","low")))
        conn.commit()
        audit_log(conn, g.user["email"], "add_account", "account", body["account_id"])
        conn.close()
        return jsonify({"message": "Account added", "account_id": body["account_id"]}), 201
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify({"error": "Account already exists"}), 409

@app.route("/api/accounts/<account_id>", methods=["DELETE"])
@token_required
def delete_account(account_id):
    if g.user["role"] != "admin":
        return jsonify({"error": "Admin only"}), 403
    bank_id = g.user["bank_id"]
    conn = get_db(bank_id)
    conn.execute("DELETE FROM transactions WHERE account_id = ?", (account_id,))
    conn.execute("DELETE FROM risk_scores WHERE account_id = ?", (account_id,))
    conn.execute("DELETE FROM alerts WHERE account_id = ?", (account_id,))
    conn.execute("DELETE FROM accounts WHERE account_id = ?", (account_id,))
    conn.commit()
    audit_log(conn, g.user["email"], "delete_account", "account", account_id)
    conn.close()
    return jsonify({"message": f"Account {account_id} deleted"})

@app.route("/api/accounts/<account_id>", methods=["PUT"])
@token_required
def update_account(account_id):
    if g.user["role"] not in ("admin", "supervisor"):
        return jsonify({"error": "Insufficient permissions"}), 403
    bank_id = g.user["bank_id"]
    conn = get_db(bank_id)
    body = request.get_json(force=True, silent=True) or {}
    allowed = ["name", "phone_number", "account_type", "account_status", "balance_after", "branch_code", "risk_score", "risk_category"]
    updates = []
    params = []
    for k in allowed:
        if k in body:
            updates.append(f"{k} = ?")
            params.append(body[k])
    if not updates:
        conn.close()
        return jsonify({"error": "No fields to update"}), 400
    params.append(account_id)
    conn.execute(f"UPDATE accounts SET {', '.join(updates)} WHERE account_id = ?", params)
    conn.commit()
    audit_log(conn, g.user["email"], "update_account", "account", account_id, json.dumps(body))
    conn.close()
    return jsonify({"message": f"Account {account_id} updated"})

# ── Alert Queue ───────────────────────────────────────────────────────────────
@app.route("/api/alerts", methods=["GET"])
@token_required
def list_alerts():
    bank_id = g.user["bank_id"]
    conn = get_db(bank_id)
    severity = request.args.get("severity", "")
    is_read = request.args.get("is_read", "")
    page = int(request.args.get("page", 1))
    per_page = int(request.args.get("per_page", 50))

    query = "SELECT * FROM alerts"
    conditions, params = [], []
    if severity:
        conditions.append("severity = ?"); params.append(severity)
    if is_read in ("0", "1"):
        conditions.append("is_read = ?"); params.append(int(is_read))
    if conditions:
        query += " WHERE " + " AND ".join(conditions)
    query += " ORDER BY risk_magnitude DESC, created_at DESC"

    total = conn.execute(f"SELECT COUNT(*) FROM ({query})", params).fetchone()[0]
    query += " LIMIT ? OFFSET ?"
    params.extend([per_page, (page - 1) * per_page])

    rows = [dict(r) for r in conn.execute(query, params).fetchall()]
    conn.close()
    return jsonify({"alerts": rows, "total": total})

@app.route("/api/alerts/<int:alert_id>/read", methods=["POST"])
@token_required
def mark_alert_read(alert_id):
    bank_id = g.user["bank_id"]
    conn = get_db(bank_id)
    conn.execute("UPDATE alerts SET is_read = 1 WHERE alert_id = ?", (alert_id,))
    conn.commit()
    conn.close()
    return jsonify({"message": "Alert marked as read"})

# ── Case Lifecycle ────────────────────────────────────────────────────────────
@app.route("/api/cases", methods=["GET"])
@token_required
def list_cases():
    bank_id = g.user["bank_id"]
    conn = get_db(bank_id)
    status = request.args.get("status", "")
    query = "SELECT * FROM cases"
    params = []
    if status:
        query += " WHERE status = ?"; params.append(status)
    query += " ORDER BY created_at DESC"
    rows = [dict(r) for r in conn.execute(query, params).fetchall()]
    conn.close()
    return jsonify({"cases": rows, "total": len(rows)})

@app.route("/api/cases", methods=["POST"])
@token_required
def create_case():
    bank_id = g.user["bank_id"]
    conn = get_db(bank_id)
    body = request.get_json(force=True, silent=True) or {}
    now = datetime.now().isoformat()

    conn.execute("""
        INSERT INTO cases (account_id, chain_id, status, severity, assigned_to, created_at, updated_at, notes, typology, total_amount)
        VALUES (?, ?, 'new', ?, ?, ?, ?, ?, ?, ?)
    """, (body.get("account_id"), body.get("chain_id"), body.get("severity","medium"),
          body.get("assigned_to", g.user["email"]), now, now,
          body.get("notes",""), body.get("typology",""), body.get("total_amount", 0)))
    conn.commit()
    case_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]

    # Create notification
    conn.execute("""
        INSERT INTO notifications (type, title, message, severity, created_at, related_case_id, related_account_id)
        VALUES ('case_created', 'New Case Created', ?, ?, ?, ?, ?)
    """, (f"Case #{case_id} created for account {body.get('account_id','N/A')}",
          body.get("severity","medium"), now, case_id, body.get("account_id")))
    conn.commit()

    audit_log(conn, g.user["email"], "create_case", "case", str(case_id))
    conn.close()
    return jsonify({"message": "Case created", "case_id": case_id}), 201

@app.route("/api/cases/<int:case_id>/status", methods=["PUT"])
@token_required
def update_case_status(case_id):
    bank_id = g.user["bank_id"]
    conn = get_db(bank_id)
    body = request.get_json(force=True, silent=True) or {}
    new_status = body.get("status", "")
    valid = ["new", "under_review", "frozen", "escalated", "closed", "dismissed"]
    if new_status not in valid:
        conn.close()
        return jsonify({"error": f"Invalid status. Must be one of: {valid}"}), 400

    now = datetime.now().isoformat()
    conn.execute("UPDATE cases SET status = ?, updated_at = ? WHERE case_id = ?", (new_status, now, case_id))

    # Create notification
    conn.execute("""
        INSERT INTO notifications (type, title, message, severity, created_at, related_case_id)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (f"case_{new_status}", f"Case #{case_id} {new_status.replace('_',' ').title()}",
          f"Case status changed to '{new_status}' by {g.user['name']}", 
          "critical" if new_status in ("frozen","escalated") else "info", now, case_id))
    conn.commit()

    audit_log(conn, g.user["email"], f"case_status_{new_status}", "case", str(case_id))
    conn.close()
    return jsonify({"message": f"Case {case_id} status updated to {new_status}"})

# ── Notifications ─────────────────────────────────────────────────────────────
@app.route("/api/notifications", methods=["GET"])
@token_required
def list_notifications():
    bank_id = g.user["bank_id"]
    conn = get_db(bank_id)
    rows = [dict(r) for r in conn.execute(
        "SELECT * FROM notifications ORDER BY created_at DESC LIMIT 50"
    ).fetchall()]
    unread = conn.execute("SELECT COUNT(*) FROM notifications WHERE is_read = 0").fetchone()[0]
    conn.close()
    return jsonify({"notifications": rows, "unread": unread})

@app.route("/api/notifications/read-all", methods=["POST"])
@token_required
def mark_all_read():
    bank_id = g.user["bank_id"]
    conn = get_db(bank_id)
    conn.execute("UPDATE notifications SET is_read = 1")
    conn.commit()
    conn.close()
    return jsonify({"message": "All notifications marked as read"})

# ── Custom Rules ──────────────────────────────────────────────────────────────
@app.route("/api/rules", methods=["GET"])
@token_required
def list_rules():
    bank_id = g.user["bank_id"]
    conn = get_db(bank_id)
    rows = [dict(r) for r in conn.execute("SELECT * FROM custom_rules ORDER BY created_at DESC").fetchall()]
    conn.close()
    return jsonify({"rules": rows})

@app.route("/api/rules", methods=["POST"])
@token_required
def create_rule():
    if g.user["role"] != "admin":
        return jsonify({"error": "Admin only"}), 403
    bank_id = g.user["bank_id"]
    conn = get_db(bank_id)
    body = request.get_json(force=True, silent=True) or {}
    now = datetime.now().isoformat()

    conn.execute("""
        INSERT INTO custom_rules (rule_name, field, operator, threshold, severity, is_active, created_by, created_at)
        VALUES (?, ?, ?, ?, ?, 1, ?, ?)
    """, (body.get("rule_name",""), body.get("field","amount"), body.get("operator",">"),
          body.get("threshold", 0), body.get("severity","high"), g.user["email"], now))
    conn.commit()

    # Notification
    conn.execute("""
        INSERT INTO notifications (type, title, message, severity, created_at)
        VALUES ('rule_changed', 'New Rule Created', ?, 'info', ?)
    """, (f"Rule '{body.get('rule_name','')}' created by {g.user['name']}", now))
    conn.commit()

    audit_log(conn, g.user["email"], "create_rule", "rule", body.get("rule_name",""))
    conn.close()
    return jsonify({"message": "Rule created"}), 201

@app.route("/api/rules/<int:rule_id>", methods=["DELETE"])
@token_required
def delete_rule(rule_id):
    if g.user["role"] != "admin":
        return jsonify({"error": "Admin only"}), 403
    bank_id = g.user["bank_id"]
    conn = get_db(bank_id)
    conn.execute("DELETE FROM custom_rules WHERE rule_id = ?", (rule_id,))
    conn.commit()
    audit_log(conn, g.user["email"], "delete_rule", "rule", str(rule_id))
    conn.close()
    return jsonify({"message": "Rule deleted"})

@app.route("/api/rules/<int:rule_id>/toggle", methods=["POST"])
@token_required
def toggle_rule(rule_id):
    if g.user["role"] != "admin":
        return jsonify({"error": "Admin only"}), 403
    bank_id = g.user["bank_id"]
    conn = get_db(bank_id)
    conn.execute("UPDATE custom_rules SET is_active = CASE WHEN is_active = 1 THEN 0 ELSE 1 END WHERE rule_id = ?", (rule_id,))
    conn.commit()
    conn.close()
    return jsonify({"message": "Rule toggled"})

# ── Analyst Feedback ──────────────────────────────────────────────────────────
@app.route("/api/feedback", methods=["POST"])
@token_required
def submit_feedback():
    bank_id = g.user["bank_id"]
    conn = get_db(bank_id)
    body = request.get_json(force=True, silent=True) or {}
    now = datetime.now().isoformat()

    conn.execute("""
        INSERT INTO analyst_feedback (account_id, alert_id, case_id, verdict, comment, analyst_name, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (body.get("account_id"), body.get("alert_id"), body.get("case_id"),
          body.get("verdict",""), body.get("comment",""), g.user["name"], now))
    conn.commit()
    audit_log(conn, g.user["email"], "submit_feedback", "feedback", body.get("account_id",""))
    conn.close()
    return jsonify({"message": "Feedback submitted"}), 201

# ── Network Graph ─────────────────────────────────────────────────────────────
@app.route("/api/network/<account_id>", methods=["GET"])
@token_required
def network_graph(account_id):
    bank_id = g.user["bank_id"]
    conn = get_db(bank_id)
    depth = int(request.args.get("depth", 2))

    nodes = {}
    edges = []
    visited = set()
    queue = [(account_id, 0)]

    while queue:
        current, d = queue.pop(0)
        if current in visited or d > depth:
            continue
        visited.add(current)

        acc = conn.execute("SELECT * FROM accounts WHERE account_id = ?", (current,)).fetchone()
        risk = conn.execute("SELECT * FROM risk_scores WHERE account_id = ?", (current,)).fetchone()

        nodes[current] = {
            "id": current,
            "name": acc["name"] if acc else current,
            "risk_score": risk["risk_score"] if risk else 0,
            "is_mule": bool(risk["is_mule"]) if risk else False,
            "risk_tier": risk["risk_tier"] if risk else "unknown",
            "depth": d
        }

        counterparties = conn.execute("""
            SELECT counterparty, SUM(amount) as total, COUNT(*) as cnt, direction
            FROM transactions WHERE account_id = ?
            GROUP BY counterparty, direction
        """, (current,)).fetchall()

        for cp in counterparties:
            cp_id = cp["counterparty"]
            edges.append({
                "source": current, "target": cp_id,
                "amount": cp["total"], "tx_count": cp["cnt"],
                "direction": cp["direction"]
            })
            if cp_id not in visited and d + 1 <= depth:
                queue.append((cp_id, d + 1))

    conn.close()
    return jsonify({"nodes": list(nodes.values()), "edges": edges})

# ── Branch Risk Ranking ───────────────────────────────────────────────────────
@app.route("/api/branches", methods=["GET"])
@token_required
def branch_risk():
    bank_id = g.user["bank_id"]
    conn = get_db(bank_id)

    rows = [dict(r) for r in conn.execute("""
        SELECT a.branch_code,
               COUNT(*) as total_accounts,
               COALESCE(SUM(CASE WHEN r.is_mule = 1 THEN 1 ELSE 0 END), 0) as mule_accounts,
               ROUND(AVG(COALESCE(r.risk_score, 0)), 2) as avg_risk_score
        FROM accounts a
        LEFT JOIN risk_scores r ON a.account_id = r.account_id
        GROUP BY a.branch_code
        ORDER BY mule_accounts DESC, avg_risk_score DESC
    """).fetchall()]

    conn.close()
    return jsonify({"branches": rows})

# ── Groq AI Features ─────────────────────────────────────────────────────────
GROQ_MODELS = ["llama-3.3-70b-versatile", "llama-3.1-8b-instant", "mixtral-8x7b-32768", "gemma2-9b-it"]

def call_groq(prompt, max_tokens=500, temperature=0.3):
    if not GROQ_API_KEY:
        return "⚠ GROQ_API_KEY not configured. Please add a valid key to backend/.env"
    
    last_error = None
    for model in GROQ_MODELS:
        payload = json.dumps({
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens,
            "temperature": temperature
        }).encode()
        req = urllib.request.Request(
            "https://api.groq.com/openai/v1/chat/completions",
            data=payload,
            headers={
                "Authorization": f"Bearer {GROQ_API_KEY}",
                "Content-Type": "application/json",
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Accept": "application/json",
            }
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                result = json.loads(resp.read())
            return result["choices"][0]["message"]["content"].strip()
        except urllib.error.HTTPError as e:
            last_error = f"HTTP {e.code}: {e.reason}"
            if e.code == 429:
                break  # rate limited, no point trying other models
            continue
        except Exception as e:
            last_error = str(e)
            continue
    
    return (
        f"⚠ AI service unavailable ({last_error}). "
        "Please verify your GROQ_API_KEY at console.groq.com and update backend/.env"
    )

@app.route("/api/ai/case-summary", methods=["POST"])
@token_required
def ai_case_summary():
    body = request.get_json(force=True, silent=True) or {}
    account_id = body.get("account_id", "")
    bank_id = g.user["bank_id"]
    conn = get_db(bank_id)

    acc = conn.execute("SELECT * FROM accounts WHERE account_id = ?", (account_id,)).fetchone()
    risk = conn.execute("SELECT * FROM risk_scores WHERE account_id = ?", (account_id,)).fetchone()
    tx_stats = conn.execute("""
        SELECT COUNT(*) as cnt, SUM(amount) as total, AVG(amount) as avg_amt
        FROM transactions WHERE account_id = ?
    """, (account_id,)).fetchone()
    conn.close()

    prompt = f"""You are an AML investigator at an Indian bank. Generate a formal investigator's summary (max 200 words) for:

Account ID: {account_id}
Name: {acc['name'] if acc else 'N/A'}
Risk Score: {risk['risk_score'] if risk else 'N/A'}
Risk Tier: {risk['risk_tier'] if risk else 'N/A'}
Is Mule: {risk['is_mule'] if risk else 'N/A'}
Primary Reason: {risk['primary_reason'] if risk else 'N/A'}
Total Transactions: {tx_stats['cnt'] if tx_stats else 0}
Total Volume: ₹{tx_stats['total'] if tx_stats else 0:,.2f}
Average Transaction: ₹{tx_stats['avg_amt'] if tx_stats else 0:,.2f}

Write factual, formal SAR-style summary. Use ₹ symbol. Don't speculate."""

    summary = call_groq(prompt)
    return jsonify({"summary": summary})

@app.route("/api/ai/explain-risk", methods=["POST"])
@token_required
def ai_explain_risk():
    body = request.get_json(force=True, silent=True) or {}
    account_id = body.get("account_id", "")
    bank_id = g.user["bank_id"]
    conn = get_db(bank_id)

    risk = conn.execute("SELECT * FROM risk_scores WHERE account_id = ?", (account_id,)).fetchone()
    acc = conn.execute("SELECT * FROM accounts WHERE account_id = ?", (account_id,)).fetchone()
    conn.close()

    prompt = f"""Explain in 3-4 bullet points why this account is flagged as risky:

Account: {account_id}
Risk Score: {risk['risk_score'] if risk else 'N/A'}
Risk Tier: {risk['risk_tier'] if risk else 'N/A'}
Primary Reason: {risk['primary_reason'] if risk else 'N/A'}
Net Flow: ₹{risk['net_flow'] if risk else 0:,.2f}
Total Debit: ₹{risk['total_debit'] if risk else 0:,.2f}

Use simple language. Be factual. Use ₹ symbol."""

    explanation = call_groq(prompt, max_tokens=300)
    return jsonify({"explanation": explanation})

@app.route("/api/ai/chat", methods=["POST"])
@token_required
def ai_chat():
    body = request.get_json(force=True, silent=True) or {}
    question = (body.get("question") or "").strip()
    if not question:
        return jsonify({"error": "question is required"}), 400

    bank_id = g.user["bank_id"]
    conn = get_db(bank_id)
    cfg = get_bank_config(bank_id)

    # Get summary stats for context
    stats = conn.execute("SELECT COUNT(*) as total FROM accounts").fetchone()
    mules = conn.execute("SELECT COUNT(*) as total FROM risk_scores WHERE is_mule = 1").fetchone()
    tx_vol = conn.execute("SELECT COALESCE(SUM(amount),0) as vol FROM transactions").fetchone()
    conn.close()

    prompt = f"""You are an AI assistant for {cfg['display_name']}'s AML compliance team.
You have access to the following bank statistics:
- Total Accounts: {stats['total']}
- Flagged Mule Accounts: {mules['total']}
- Total Transaction Volume: ₹{tx_vol['vol']:,.2f}

Answer this question concisely (max 150 words): {question}

Be helpful and factual. Use ₹ for amounts."""

    answer = call_groq(prompt, max_tokens=300)
    return jsonify({"answer": answer})

# ── Audit Logs ────────────────────────────────────────────────────────────────
@app.route("/api/audit-log", methods=["GET"])
@token_required
def view_audit_log():
    if g.user["role"] != "admin":
        return jsonify({"error": "Admin only"}), 403
    bank_id = g.user["bank_id"]
    conn = get_db(bank_id)
    rows = [dict(r) for r in conn.execute(
        "SELECT * FROM audit_log ORDER BY timestamp DESC LIMIT 200"
    ).fetchall()]
    conn.close()
    return jsonify({"logs": rows})

# ── Transactions ─────────────────────────────────────────────────────────────
@app.route("/api/transactions", methods=["GET"])
@token_required
def list_transactions():
    bank_id = g.user["bank_id"]
    conn = get_db(bank_id)
    page = int(request.args.get("page", 1))
    per_page = int(request.args.get("per_page", 50))
    account_id = request.args.get("account_id", "").strip()
    direction = request.args.get("direction", "").strip()
    label = request.args.get("label", "").strip()
    min_amount = request.args.get("min_amount", "").strip()
    max_amount = request.args.get("max_amount", "").strip()

    query = "SELECT * FROM transactions"
    conditions, params = [], []
    if account_id:
        conditions.append("account_id LIKE ?"); params.append(f"%{account_id}%")
    if direction:
        conditions.append("direction = ?"); params.append(direction)
    if label:
        conditions.append("label = ?"); params.append(label)
    if min_amount:
        conditions.append("amount >= ?"); params.append(float(min_amount))
    if max_amount:
        conditions.append("amount <= ?"); params.append(float(max_amount))
    if conditions:
        query += " WHERE " + " AND ".join(conditions)

    total = conn.execute(f"SELECT COUNT(*) FROM ({query})", params).fetchone()[0]
    query += " ORDER BY timestamp DESC LIMIT ? OFFSET ?"
    params.extend([per_page, (page - 1) * per_page])

    rows = [dict(r) for r in conn.execute(query, params).fetchall()]
    conn.close()
    return jsonify({"transactions": rows, "total": total, "page": page, "per_page": per_page})

# ── Health ────────────────────────────────────────────────────────────────────
@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "banks": list(_bank_configs.keys()), "timestamp": datetime.now().isoformat()})

# ── RBI Internal Bridge ───────────────────────────────────────────────────────
def internal_key_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        key = request.headers.get("X-RBI-Internal-Key", "")
        if not RBI_INTERNAL_KEY or key != RBI_INTERNAL_KEY:
            return jsonify({"error": "Unauthorized"}), 401
        return f(*args, **kwargs)
    return decorated

def _ensure_rbi_directives_table(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS rbi_directives (
            id TEXT PRIMARY KEY,
            subject TEXT NOT NULL,
            body TEXT,
            priority TEXT DEFAULT 'Medium',
            due_date TEXT,
            status TEXT DEFAULT 'Sent',
            sent_at TEXT,
            acknowledged_at TEXT
        )
    """)
    conn.commit()

@app.route("/api/internal/escalated-cases", methods=["GET"])
@internal_key_required
def internal_escalated_cases():
    bank_id = request.args.get("bank_id", "")
    conn = get_db(bank_id)
    if conn is None:
        return jsonify({"error": f"Bank '{bank_id}' not found"}), 404
    try:
        rows = conn.execute(
            "SELECT * FROM cases WHERE status = 'escalated' ORDER BY created_at DESC LIMIT 50"
        ).fetchall()
        conn.close()
        return jsonify({"cases": [dict(r) for r in rows]})
    except Exception as e:
        conn.close()
        return jsonify({"cases": [], "warning": str(e)})

@app.route("/api/internal/directives", methods=["GET"])
@internal_key_required
def internal_get_directives():
    bank_id = request.args.get("bank_id", "")
    conn = get_db(bank_id)
    if conn is None:
        return jsonify({"error": f"Bank '{bank_id}' not found"}), 404
    _ensure_rbi_directives_table(conn)
    rows = conn.execute("SELECT * FROM rbi_directives ORDER BY sent_at DESC").fetchall()
    conn.close()
    return jsonify({"directives": [dict(r) for r in rows]})

@app.route("/api/internal/directives", methods=["POST"])
@internal_key_required
def internal_post_directive():
    bank_id = request.args.get("bank_id", "")
    conn = get_db(bank_id)
    if conn is None:
        return jsonify({"error": f"Bank '{bank_id}' not found"}), 404
    data = request.get_json() or {}
    _ensure_rbi_directives_table(conn)
    conn.execute(
        "INSERT OR REPLACE INTO rbi_directives (id, subject, body, priority, due_date, status, sent_at) VALUES (?,?,?,?,?,?,?)",
        (data.get("id"), data.get("subject"), data.get("body"), data.get("priority", "Medium"),
         data.get("due_date"), "Sent", data.get("sent_at", datetime.now().isoformat()))
    )
    conn.commit()
    conn.close()
    return jsonify({"ok": True}), 201

# ── Main ──────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("  DETECTRA BANK SECTION - API SERVER")
    print("=" * 60 + "\n")
    load_all_configs()
    print(f"\nStarting on http://localhost:5002\n")
    app.run(host="0.0.0.0", port=5002, debug=True)
