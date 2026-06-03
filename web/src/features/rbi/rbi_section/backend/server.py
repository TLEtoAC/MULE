"""
RBI Intelligence Portal - Backend API Server
Flask server providing aggregate analytics, cross-bank intelligence,
directives management, escalation tracking, and AI-powered insights.
"""
from flask import Flask, jsonify, request
from flask_cors import CORS
from dotenv import load_dotenv
import sqlite3
import os
import json
import urllib.request
import requests as req_lib
from datetime import datetime, timedelta, date
from collections import defaultdict

# ── Setup ─────────────────────────────────────────────────────────────────────
BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BACKEND_DIR, '.env'))

GROQ_API_KEY = os.environ.get('GROQ_API_KEY', '')
RBI_INTERNAL_KEY = os.environ.get('RBI_INTERNAL_KEY', 'rbi_internal_secret_2024')
BANK_SERVER_URL = os.environ.get('BANK_SERVER_URL', 'http://localhost:5002')

CONFIG_PATH = os.path.join(BACKEND_DIR, '..', 'config', 'rbi_config.json')
with open(CONFIG_PATH, 'r') as f:
    config = json.load(f)

BASE_DIR = os.path.abspath(os.path.join(BACKEND_DIR, '..', '..', '..', 'banks'))
RBI_DB = os.path.join(BACKEND_DIR, '..', 'data', 'rbi.db')

app = Flask(__name__)
CORS(app)

# ── Helpers ───────────────────────────────────────────────────────────────────
def get_bank_db(bank_id):
    bank = next((b for b in config['banks'] if b['id'] == bank_id), None)
    if not bank:
        return None
    path = os.path.join(BASE_DIR, bank['db_path'])
    if not os.path.exists(path):
        return None
    return path

def open_bank_db(bank_id):
    path = get_bank_db(bank_id)
    if not path:
        return None
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn

def open_rbi_db():
    conn = sqlite3.connect(RBI_DB)
    conn.row_factory = sqlite3.Row
    return conn

def gen_id(prefix):
    """Generate a sequential ID like STR-20260324-0001"""
    today = datetime.now().strftime('%Y%m%d')
    conn = open_rbi_db()
    table_map = {'STR': 'str_reports', 'DIR': 'directives', 'ESC': 'escalations'}
    table = table_map.get(prefix, 'str_reports')
    try:
        count = conn.execute(f"SELECT COUNT(*) FROM {table} WHERE id LIKE ?", (f'{prefix}-{today}-%',)).fetchone()[0]
    except Exception:
        count = 0
    conn.close()
    return f'{prefix}-{today}-{str(count + 1).zfill(4)}'

GROQ_MODELS = ['llama-3.3-70b-versatile', 'llama-3.1-8b-instant', 'mixtral-8x7b-32768', 'gemma2-9b-it']

def call_groq(messages, max_tokens=600, temperature=0.3):
    if not GROQ_API_KEY:
        return None, 'GROQ_API_KEY not configured'
    last_error = None
    for model in GROQ_MODELS:
        payload = json.dumps({
            'model': model,
            'messages': messages,
            'max_tokens': max_tokens,
            'temperature': temperature
        }).encode()
        req = urllib.request.Request(
            'https://api.groq.com/openai/v1/chat/completions',
            data=payload,
            headers={
                'Authorization': f'Bearer {GROQ_API_KEY}',
                'Content-Type': 'application/json',
                'User-Agent': 'Mozilla/5.0',
                'Accept': 'application/json',   
            }
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                result = json.loads(resp.read())
            return result['choices'][0]['message']['content'].strip(), None
        except urllib.error.HTTPError as e:
            last_error = f'HTTP {e.code}: {e.reason}'
            if e.code == 429:
                break
            continue
        except Exception as e:
            last_error = str(e)
            continue
    return None, last_error

# ── Health ────────────────────────────────────────────────────────────────────
@app.route('/api/health', methods=['GET'])
def health():
    return jsonify({'status': 'RBI Portal Online', 'timestamp': datetime.now().isoformat()})


# ── Aggregate Stats ───────────────────────────────────────────────────────────
@app.route('/api/aggregate/stats', methods=['GET'])
def get_aggregate_stats():
    stats = []
    total_mules = 0
    total_txs = 0
    for bank in config['banks']:
        conn = open_bank_db(bank['id'])
        if not conn:
            stats.append({'id': bank['id'], 'name': bank['name'], 'status': 'offline'})
            continue
        try:         
            mules = conn.execute("SELECT COUNT(*) FROM risk_scores WHERE is_mule=1").fetchone()[0]
            txs = conn.execute('SELECT COUNT(*) FROM transactions').fetchone()[0]
            alerts = conn.execute('SELECT COUNT(*) FROM alerts').fetchone()[0]
            stats.append({
                'id': bank['id'], 'name': bank['name'],
                'mules': mules, 'transactions': txs, 'alerts': alerts, 'status': 'online'
            })
            total_mules += mules
            total_txs += txs
            conn.close()
        except Exception as e:
            stats.append({'id': bank['id'], 'name': bank['name'], 'status': 'error', 'error': str(e)})
    return jsonify({
        'banks': stats,
        'summary': {
            'total_mules': total_mules,
            'total_transactions': total_txs,
            'system_risk_index': round((total_mules / max(1, total_txs)) * 1000, 2)
        }
    })

# ── Bank Compliance (Audit) ───────────────────────────────────────────────────
@app.route('/api/banks/compliance', methods=['GET'])
def get_compliance():
    try:
        conn = open_rbi_db()
        rows = [dict(r) for r in conn.execute('SELECT * FROM bank_entities').fetchall()]
        conn.close()
        # Map to expected frontend fields
        result = []
        for r in rows:
            result.append({
                'bank': r.get('name', r.get('id', '')),
                'audit_score': r.get('compliance_score', 0),
                'alert_responsiveness': 'High' if r.get('compliance_score', 0) > 85 else 'Low',
                'last_audit': r.get('last_audit_date', ''),
                'status': r.get('status', 'online')
            })
        return jsonify(result)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ── Global Policies ───────────────────────────────────────────────────────────
@app.route('/api/policies/global', methods=['GET'])
def get_policies():
    try:
        conn = open_rbi_db()
        rows = [dict(r) for r in conn.execute('SELECT * FROM global_policies').fetchall()]
        conn.close()
        return jsonify(rows)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ── STR Reports ───────────────────────────────────────────────────────────────
@app.route('/api/reports/str', methods=['GET'])
def get_strs():
    try:
        conn = open_rbi_db()
        rows = [dict(r) for r in conn.execute(
            'SELECT * FROM str_reports ORDER BY created_at DESC'
        ).fetchall()]
        conn.close()
        return jsonify(rows)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/reports/str', methods=['POST'])
def create_str():
    body = request.get_json(force=True, silent=True) or {}
    for field in ['bank_id', 'account_id', 'reason', 'priority']:
        if not body.get(field):
            return jsonify({'error': f'{field} is required'}), 400
    report_id = gen_id('STR')
    now = datetime.now().isoformat()
    try:
        conn = open_rbi_db()
        conn.execute(
            'INSERT INTO str_reports (id, bank_id, account_id, reason, priority, status, created_at) VALUES (?,?,?,?,?,?,?)',
            (report_id, body['bank_id'], body['account_id'], body['reason'],
             body['priority'], 'Received', now)
        )
        conn.commit()
        conn.close()
        return jsonify({'message': 'STR submitted', 'id': report_id}), 201
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/str/flagged-accounts', methods=['GET'])
def get_flagged_accounts():
    bank_id = request.args.get('bank_id', '').strip()
    if not bank_id:
        return jsonify({'error': 'bank_id is required'}), 400
    conn = open_bank_db(bank_id)
    if not conn:
        return jsonify({'error': f'Bank {bank_id} not found or offline'}), 404
    try:
        rows = [dict(r) for r in conn.execute(
            'SELECT account_id, name, risk_score FROM accounts ORDER BY risk_score DESC LIMIT 10'
        ).fetchall()]
        conn.close()
        return jsonify(rows)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ── Heatmap ───────────────────────────────────────────────────────────────────
@app.route('/api/heatmap/regional', methods=['GET'])
def get_heatmap():
    region_data = defaultdict(lambda: {'mule_count': 0, 'total_accounts': 0})
    for bank in config['banks']:
        conn = open_bank_db(bank['id'])
        if not conn:
            continue
        try:
            rows = conn.execute("""
                SELECT a.branch_code,
                       COUNT(a.account_id) as total,
                       SUM(CASE WHEN r.is_mule=1 THEN 1 ELSE 0 END) as mules
                FROM accounts a
                LEFT JOIN risk_scores r ON a.account_id = r.account_id
                GROUP BY a.branch_code
            """).fetchall()
            for r in rows:
                region = r['branch_code'] or 'Unknown'
                region_data[region]['mule_count'] += r['mules'] or 0
                region_data[region]['total_accounts'] += r['total'] or 0
            conn.close()
        except Exception:
            pass
    result = []
    for region, d in region_data.items():
        ratio = d['mule_count'] / max(1, d['total_accounts'])
        risk_level = 'High' if ratio > 0.3 else ('Moderate' if ratio > 0.1 else 'Low')
        result.append({
            'region': region,
            'mule_count': d['mule_count'],
            'total_accounts': d['total_accounts'],
            'risk_level': risk_level
        })
    result.sort(key=lambda x: x['mule_count'], reverse=True)
    return jsonify(result[:50])  # top 50 regions

# ── Cross-Bank Network ────────────────────────────────────────────────────────
@app.route('/api/network/cross-bank', methods=['GET'])
def get_cross_bank_network():
    # Build account_id -> bank_id index
    account_bank_map = {}
    bank_accounts = {}
    for bank in config['banks']:
        conn = open_bank_db(bank['id'])
        if not conn:
            continue
        try:
            rows = conn.execute(
                'SELECT account_id FROM accounts'
            ).fetchall()
            ids = {r['account_id'] for r in rows}
            bank_accounts[bank['id']] = ids
            for aid in ids:
                account_bank_map[aid] = bank['id']
            conn.close()
        except Exception:
            pass

    nodes = []
    links = []
    seen_nodes = set()
    cross_bank_links = 0

    for bank in config['banks']:
        conn = open_bank_db(bank['id'])
        if not conn:
            continue
        try:
            high_risk = conn.execute(
                'SELECT a.account_id, a.name, r.risk_score FROM accounts a JOIN risk_scores r ON a.account_id = r.account_id WHERE r.is_mule = 1 LIMIT 15'
            ).fetchall()
            for row in high_risk:
                node_id = f"{bank['id']}:{row['account_id']}"
                if node_id not in seen_nodes:
                    nodes.append({
                        'id': node_id, 'name': row['name'],
                        'bank': bank['id'], 'val': row['risk_score'] * 5,
                        'color': '#d4af37' if row['risk_score'] < 0.9 else '#ef4444',
                        'link_type': 'intra'
                    })
                    seen_nodes.add(node_id)

            # Find real cross-bank counterparties
            txs = conn.execute(
                'SELECT DISTINCT account_id, counterparty FROM transactions WHERE counterparty IS NOT NULL'
            ).fetchall()
            for tx in txs:
                src_id = tx['account_id']
                cp_id = tx['counterparty']
                cp_bank = account_bank_map.get(cp_id)
                if cp_bank and cp_bank != bank['id']:
                    src_node = f"{bank['id']}:{src_id}"
                    tgt_node = f"{cp_bank}:{cp_id}"
                    if src_node in seen_nodes or tgt_node in seen_nodes:
                        links.append({
                            'source': src_node, 'target': tgt_node,
                            'value': 3, 'link_type': 'cross_bank'
                        })
                        cross_bank_links += 1
            conn.close()
        except Exception:
            pass

    return jsonify({
        'nodes': nodes, 'links': links,
        'summary': {'cross_bank_link_count': cross_bank_links}
    })

# ── Mule Clusters ─────────────────────────────────────────────────────────────
@app.route('/api/network/clusters', methods=['GET'])
def get_clusters():
    clusters = []
    cluster_id = 0
    for bank in config['banks']:
        conn = open_bank_db(bank['id'])
        if not conn:
            continue
        try:
            high_risk = conn.execute(
                'SELECT account_id, name, risk_score FROM accounts WHERE risk_score > 0.8'
            ).fetchall()
            if not high_risk:
                conn.close()
                continue

            # Build adjacency from transactions
            hr_ids = {r['account_id'] for r in high_risk}
            adj = defaultdict(set)
            txs = conn.execute(
                'SELECT account_id, counterparty FROM transactions WHERE counterparty IS NOT NULL'
            ).fetchall()
            for tx in txs:
                if tx['account_id'] in hr_ids and tx['counterparty'] in hr_ids:
                    adj[tx['account_id']].add(tx['counterparty'])
                    adj[tx['counterparty']].add(tx['account_id'])

            # Connected components BFS
            visited = set()
            for start_row in high_risk:
                start = start_row['account_id']
                if start in visited:
                    continue
                component = []
                queue = [start]
                while queue:
                    node = queue.pop(0)
                    if node in visited:
                        continue
                    visited.add(node)
                    component.append(node)
                    queue.extend(adj[node] - visited)

                if len(component) < 2:
                    continue

                # Get volumes
                placeholders = ','.join('?' * len(component))
                vol_row = conn.execute(
                    f'SELECT COALESCE(SUM(amount),0) as vol FROM transactions WHERE account_id IN ({placeholders})',
                    component
                ).fetchone()
                total_vol = vol_row['vol'] if vol_row else 0

                nodes_data = []
                for acc_id in component:
                    acc = conn.execute(
                        'SELECT account_id, name, risk_score FROM accounts WHERE account_id=?', (acc_id,)
                    ).fetchone()
                    if acc:
                        nodes_data.append({
                            'account_id': acc['account_id'],
                            'name': acc['name'],
                            'risk_score': acc['risk_score']
                        })

                cluster_id += 1
                clusters.append({
                    'cluster_id': cluster_id,
                    'bank_id': bank['id'],
                    'bank_name': bank['name'],
                    'node_count': len(nodes_data),
                    'total_volume': round(total_vol, 2),
                    'nodes': nodes_data
                })
            conn.close()
        except Exception:
            pass

    return jsonify({'clusters': clusters, 'total_clusters': len(clusters)})


# ── AI Chat ───────────────────────────────────────────────────────────────────
@app.route('/api/rbi/ai/chat', methods=['POST'])
def rbi_ai_chat():
    body = request.get_json(force=True, silent=True) or {}
    question = (body.get('question') or '').strip()
    if not question:
        return jsonify({'error': 'question is required'}), 400

    # Gather aggregate context
    total_mules = 0
    total_txs = 0
    total_alerts = 0
    bank_stats = []
    for bank in config['banks']:
        conn = open_bank_db(bank['id'])
        if not conn:
            bank_stats.append(f"  - {bank['name']}: offline")
            continue
        try:
            mules = conn.execute("SELECT COUNT(*) FROM risk_scores WHERE is_mule=1").fetchone()[0]
            txs = conn.execute('SELECT COUNT(*) FROM transactions').fetchone()[0]
            alerts = conn.execute('SELECT COUNT(*) FROM alerts WHERE is_read=0').fetchone()[0]
            total_mules += mules
            total_txs += txs
            total_alerts += alerts
            bank_stats.append(f"  - {bank['name']}: {mules} mules, {txs} transactions, {alerts} unread alerts")
            conn.close()
        except Exception as e:
            bank_stats.append(f"  - {bank['name']}: error ({e})")

    system_prompt = f"""You are an AI analyst for the RBI (Reserve Bank of India) Central Oversight Portal.
You have access to real-time data from 5 Indian banks as of {datetime.now().strftime('%B %d, %Y')}.

SYSTEM STATISTICS:
- Total Mule Accounts Detected: {total_mules}
- Total Transaction Volume: {total_txs} transactions
- Total Unread Alerts: {total_alerts}

PER-BANK BREAKDOWN:
{chr(10).join(bank_stats)}

Answer questions about mule detection, fraud patterns, compliance, and system health.
Be concise, factual, and use ₹ for Indian Rupee amounts. Max 200 words per response."""

    answer, error = call_groq([
        {'role': 'system', 'content': system_prompt},
        {'role': 'user', 'content': question}
    ], max_tokens=400)

    if error and not answer:
        return jsonify({'error': f'AI service unavailable: {error}'}), 503

    return jsonify({'answer': answer})

# ── Directives ────────────────────────────────────────────────────────────────
@app.route('/api/directives', methods=['GET'])
def list_directives():
    try:
        conn = open_rbi_db()
        rows = [dict(r) for r in conn.execute(
            'SELECT * FROM directives ORDER BY sent_at DESC'
        ).fetchall()]
        conn.close()
        today = date.today().isoformat()
        for r in rows:
            if r['status'] == 'Sent' and r.get('due_date', '') < today:
                r['status'] = 'Overdue'
        return jsonify(rows)
    except Exception as e:
        return jsonify({'error': str(e)}), 500
 
@app.route('/api/directives', methods=['POST'])
def create_directive():
    body = request.get_json(force=True, silent=True) or {}
    for field in ['bank_id', 'subject', 'body', 'priority', 'due_date']:
        if not body.get(field):
            return jsonify({'error': f'{field} is required'}), 400
    directive_id = gen_id('DIR')
    now = datetime.now().isoformat()
    try:
        conn = open_rbi_db()
        conn.execute(
            'INSERT INTO directives (id, bank_id, subject, body, priority, status, sent_at, due_date) VALUES (?,?,?,?,?,?,?,?)',
            (directive_id, body['bank_id'], body['subject'], body['body'],
             body['priority'], 'Sent', now, body['due_date'])
        )
        conn.commit()
        conn.close()
    except Exception as e:
        return jsonify({'error': str(e)}), 500

    # Push to Bank_Server
    try:
        req_lib.post(
            f'{BANK_SERVER_URL}/api/internal/directives?bank_id={body["bank_id"]}',
            json={'id': directive_id, 'subject': body['subject'], 'body': body['body'],
                  'priority': body['priority'], 'due_date': body['due_date']},
            headers={'RBI_INTERNAL_KEY': RBI_INTERNAL_KEY},
            timeout=5
        )
    except Exception:
        pass  # Bank server offline — directive still saved in RBI_DB

    return jsonify({'message': 'Directive created', 'id': directive_id}), 201

@app.route('/api/directives/<directive_id>/acknowledge', methods=['PUT'])
def acknowledge_directive(directive_id):
    now = datetime.now().isoformat()
    try:
        conn = open_rbi_db()
        conn.execute(
            "UPDATE directives SET status='Acknowledged', acknowledged_at=? WHERE id=?",
            (now, directive_id)
        )
        conn.commit()
        conn.close()
        return jsonify({'message': 'Directive acknowledged'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ── Escalations ───────────────────────────────────────────────────────────────
@app.route('/api/escalations', methods=['GET'])
def list_escalations():
    # Poll Bank_Server for new escalated cases
    for bank in config['banks']:
        try:
            resp = req_lib.get(
                f'{BANK_SERVER_URL}/api/internal/escalated-cases?bank_id={bank["id"]}',
                headers={'RBI_INTERNAL_KEY': RBI_INTERNAL_KEY},
                timeout=5
            )
            if resp.status_code == 200:
                cases = resp.json().get('cases', [])
                conn = open_rbi_db()
                for c in cases:
                    existing = conn.execute(
                        'SELECT id FROM escalations WHERE bank_id=? AND source_case_id=?',
                        (bank['id'], str(c.get('case_id', '')))
                    ).fetchone()
                    if not existing:
                        esc_id = gen_id('ESC')
                        conn.execute(
                            '''INSERT INTO escalations
                               (id, bank_id, account_id, case_summary, severity, status,
                                assigned_officer, escalated_at, source_case_id)
                               VALUES (?,?,?,?,?,?,?,?,?)''',
                            (esc_id, bank['id'], c.get('account_id', ''),
                             c.get('notes', '') or c.get('typology', 'Escalated case'),
                             c.get('severity', 'High'), 'Open',
                             c.get('assigned_to', 'RBI Nodal Officer'),
                             c.get('created_at', datetime.now().isoformat()),
                             str(c.get('case_id', '')))
                        )
                conn.commit()
                conn.close()
        except Exception:
            pass  # Bank offline — use cached data

    try:
        conn = open_rbi_db()
        rows = [dict(r) for r in conn.execute(
            'SELECT * FROM escalations ORDER BY escalated_at DESC'
        ).fetchall()]
        conn.close()
        return jsonify(rows)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/escalations', methods=['POST'])
def create_escalation():
    body = request.get_json(force=True, silent=True) or {}
    for field in ['bank_id', 'account_id', 'case_summary', 'severity', 'assigned_officer']:
        if not body.get(field):
            return jsonify({'error': f'{field} is required'}), 400
    esc_id = gen_id('ESC')
    now = datetime.now().isoformat()
    try:
        conn = open_rbi_db()
        conn.execute(
            '''INSERT INTO escalations
               (id, bank_id, account_id, case_summary, severity, status, assigned_officer, escalated_at)
               VALUES (?,?,?,?,?,?,?,?)''',
            (esc_id, body['bank_id'], body['account_id'], body['case_summary'],
             body['severity'], 'Open', body['assigned_officer'], now)
        )
        conn.commit()
        conn.close()
        return jsonify({'message': 'Escalation created', 'id': esc_id}), 201
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/escalations/<esc_id>/status', methods=['PUT'])
def update_escalation_status(esc_id):
    body = request.get_json(force=True, silent=True) or {}
    new_status = body.get('status', '').strip()
    valid = ['Open', 'Under Review', 'Resolved', 'Dismissed']
    if new_status not in valid:
        return jsonify({'error': f'status must be one of {valid}'}), 400
    if new_status == 'Resolved' and not (body.get('resolution_notes') or '').strip():
        return jsonify({'error': 'resolution_notes is required when resolving'}), 400
    now = datetime.now().isoformat()
    try:
        conn = open_rbi_db()
        if new_status == 'Resolved':
            conn.execute(
                'UPDATE escalations SET status=?, resolved_at=?, resolution_notes=? WHERE id=?',
                (new_status, now, body.get('resolution_notes', ''), esc_id)
            )
        else:
            conn.execute('UPDATE escalations SET status=? WHERE id=?', (new_status, esc_id))
        conn.commit()
        conn.close()
        return jsonify({'message': f'Escalation updated to {new_status}'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ── Trends ────────────────────────────────────────────────────────────────────
@app.route('/api/trends/detection', methods=['GET'])
def trends_detection():
    weeks = int(request.args.get('weeks', 12))
    result = {}
    now = datetime.now()
    week_labels = [(now - timedelta(weeks=i)).strftime('W%W') for i in range(weeks - 1, -1, -1)]

    for bank in config['banks']:
        conn = open_bank_db(bank['id'])
        if not conn:
            result[bank['id']] = [0] * weeks
            continue
        try:
            counts = defaultdict(int)
            rows = conn.execute(
                "SELECT strftime('%W', a.account_opening_date) as wk, COUNT(*) as cnt "
                "FROM accounts a JOIN risk_scores r ON a.account_id = r.account_id "
                "WHERE r.is_mule=1 GROUP BY wk"
            ).fetchall()
            for r in rows:
                counts[f"W{r['wk']}"] = r['cnt']
            result[bank['id']] = [counts.get(w, 0) for w in week_labels]
            conn.close()
        except Exception:
            result[bank['id']] = [0] * weeks

    return jsonify({'labels': week_labels, 'data': result})

@app.route('/api/trends/alerts', methods=['GET'])
def trends_alerts():
    weeks = int(request.args.get('weeks', 12))
    result = {}
    now = datetime.now()
    week_labels = [(now - timedelta(weeks=i)).strftime('W%W') for i in range(weeks - 1, -1, -1)]

    for bank in config['banks']:
        conn = open_bank_db(bank['id'])
        if not conn:
            result[bank['id']] = [0] * weeks
            continue
        try:
            counts = defaultdict(int)
            rows = conn.execute(
                "SELECT strftime('%W', created_at) as wk, COUNT(*) as cnt FROM alerts GROUP BY wk"
            ).fetchall()
            for r in rows:
                counts[f"W{r['wk']}"] = r['cnt']
            result[bank['id']] = [counts.get(w, 0) for w in week_labels]
            conn.close()
        except Exception:
            result[bank['id']] = [0] * weeks

    return jsonify({'labels': week_labels, 'data': result})

@app.route('/api/trends/str-filings', methods=['GET'])
def trends_str():
    months = int(request.args.get('months', 12))
    now = datetime.now()
    month_labels = [(now.replace(day=1) - timedelta(days=30 * i)).strftime('%Y-%m') for i in range(months - 1, -1, -1)]
    try:
        conn = open_rbi_db()
        counts = defaultdict(int)
        rows = conn.execute(
            "SELECT strftime('%Y-%m', created_at) as mo, COUNT(*) as cnt FROM str_reports GROUP BY mo"
        ).fetchall()
        for r in rows:
            counts[r['mo']] = r['cnt']
        conn.close()
        data = [counts.get(m, 0) for m in month_labels]
        return jsonify({'labels': month_labels, 'data': data})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ── Main ──────────────────────────────────────────────────────────────────────
if __name__ == '__main__':
    print('\n' + '=' * 60)
    print('  DETECTRA RBI INTELLIGENCE PORTAL - API SERVER')
    print('=' * 60 + '\n')
    print(f'Starting on http://localhost:5003\n')
    app.run(host='0.0.0.0', port=5003, debug=True)
