"""AML desk for bank staff: alerts, fund tracing and the debit-hold workflow.

This service recommends and records. It has no link to core banking, so it cannot move or block
money. Staff place the hold in the bank's own system and enter its reference here.

Every call needs a signed-in staff member, see backend/security.py.
"""
import json
import os
import sqlite3
import threading
import uuid
from pathlib import Path

import pandas as pd
from flask import Blueprint, current_app, g, jsonify, request

from backend import holds

aml = Blueprint("aml", __name__, url_prefix="/aml")
SCHEMA = """
create table if not exists cases (id text primary key, run text not null, account_id text not null,
  scope text not null, amount real, reason text not null, customer_reason text not null, evidence text not null,
  status text not null, proposed_by text not null, created text not null, approved_by text, reference text,
  placed_at text, notice_since text, notified_at text, explained_at text, referred_at text, edd text,
  direction_at text, closed_at text, suspicion_at text, str_at text);
create table if not exists audit (id integer primary key autoincrement, case_id text not null, at text not null,
  staff text not null, action text not null, detail text not null);
create trigger if not exists audit_no_update before update on audit
  begin select raise(abort, 'Audit entries cannot be changed'); end;
create trigger if not exists audit_no_delete before delete on audit
  begin select raise(abort, 'Audit entries cannot be deleted'); end;
create unique index if not exists one_open_hold on cases(account_id, scope)
  where status in ('proposed', 'approved', 'held', 'referred');
"""
_runs, _lock = {}, threading.Lock()


class Refused(Exception):
    def __init__(self, message, code=400):
        super().__init__(message)
        self.code = code


@aml.errorhandler(Refused)
def _refused(error):
    return jsonify(error=str(error)), error.code


# ── Staff and storage ─────────────────────────────────────────────────────────

def _folder():
    folder = Path(current_app.config.get("AML_DATA", Path(__file__).resolve().parent / "data"))
    folder.mkdir(parents=True, exist_ok=True)
    return folder


@aml.before_request
def _signed_in():
    # The app-wide guard sets g.staff. Refuse everything if this blueprint is ever used without it.
    if request.method != "OPTIONS" and not g.get("staff"):
        return jsonify(error="Please sign in"), 401


def _require_approver():
    if g.staff["role"] != "approver":
        raise Refused("Only a senior approving officer can do this", 403)


def db():
    if "aml_db" not in g:
        g.aml_db = sqlite3.connect(_folder() / "aml.db", timeout=10)
        g.aml_db.row_factory = sqlite3.Row
        g.aml_db.executescript(SCHEMA)
    return g.aml_db


@aml.teardown_app_request
def _close(_):
    connection = g.pop("aml_db", None)
    if connection:
        connection.close()


def _now():
    return current_app.config.get("AML_CLOCK", holds.now)()


# ── Detection ─────────────────────────────────────────────────────────────────

def _run(run):
    """Load a completed upload once: events, graph, model verdicts and ranked alerts."""
    from detection.aml import alerts
    from detection.evaluation import transactions
    from detection.temporal import TemporalGraph

    source = current_app.config["RESOLVE_RUN"](run)
    if not source:
        raise Refused("Upload unavailable. Please upload the statements again.", 404)
    with _lock:
        if run not in _runs:
            statements, results = source
            events, _ = transactions(statements)
            verdict = pd.read_csv(Path(results) / "account_verdicts.csv",
                                  dtype={"account_id": str}).set_index("account_id")
            graph = TemporalGraph(events)
            found = alerts(events, graph, verdict)
            if len(_runs) >= 4:
                _runs.pop(next(iter(_runs)))
            _runs[run] = dict(graph=graph, verdict=verdict, alerts=found)
        return _runs[run]


@aml.get("/source")
def source():
    return jsonify(holds.SOURCE)


@aml.get("/runs/<run>/alerts")
def list_alerts(run):
    from detection.aml import labels
    data = _run(run)
    counts = {t: sum(a["tier"] == t for a in data["alerts"]) for t in ("high", "medium", "watch")}
    return jsonify(alerts=data["alerts"], counts=counts, accounts=len(data["verdict"]), patterns=labels())


@aml.get("/runs/<run>/payments")
def list_payments(run):
    from detection.tracing import payments
    rows = payments(_run(run)["graph"], request.args.get("account", "").strip())
    if not rows:
        raise Refused("No payments sent from this account in the upload", 404)
    return jsonify(payments=rows[:500], total=len(rows))


@aml.post("/runs/<run>/trace")
def trace_funds(run):
    from detection.tracing import trace
    data, body = _run(run), _body()
    chosen = body.get("events")
    if not isinstance(chosen, list) or not all(type(e) is int for e in chosen):
        raise Refused("Choose the fraud payments to trace")
    try:
        result = trace(data["graph"], _text(body, "account"), chosen, data["verdict"].index)
    except ValueError as error:
        raise Refused(str(error))
    by_account = {a["account_id"]: a for a in data["alerts"]}
    for row in result["accounts"]:
        row["tier"] = by_account.get(row["account_id"], {}).get("tier")
    result["moves"] = result["moves"][:1000]
    return jsonify(result)


# ── Hold workflow ─────────────────────────────────────────────────────────────

def _body():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        raise Refused("Send a JSON object")
    return body


def _text(body, key, minimum=1, label=None):
    value = body.get(key)
    value = value.strip() if isinstance(value, str) else ""
    if not minimum <= len(value) <= 2000:
        raise Refused(f"Enter {label or key}" + (f" (at least {minimum} characters)" if minimum > 1 else ""))
    return value


def _log(case_id, action, detail):
    db().execute("insert into audit (case_id, at, staff, action, detail) values (?,?,?,?,?)",
                 (case_id, _now().isoformat(), g.staff["name"], action, json.dumps(detail, ensure_ascii=False)))


def _case(case_id):
    row = db().execute("select * from cases where id = ?", (case_id,)).fetchone()
    if not row:
        raise Refused("Case not found", 404)
    return dict(row)


def _view(case, full=False):
    case = dict(case)
    case["evidence"] = json.loads(case["evidence"])
    case["tasks"] = holds.tasks(case, _now().date())
    if case["placed_at"]:
        case["retain_until"] = holds.five_years(holds.day(case["placed_at"])).isoformat()
    if full:
        case["audit"] = [{**dict(r), "detail": json.loads(r["detail"])} for r in
                         db().execute("select at, staff, action, detail from audit where case_id = ? order by id",
                                      (case["id"],))]
        if case["placed_at"]:
            case["notice"] = holds.notice(case, os.getenv("AML_CONTACT", "[officer name, phone and email]"))
    return case


@aml.get("/cases")
def list_cases():
    rows = [_view(r) for r in db().execute("select * from cases order by created desc")]
    rows.sort(key=lambda c: (c["status"] not in holds.OPEN, not any(t["overdue"] for t in c["tasks"])))
    return jsonify(cases=rows)


@aml.get("/cases/<case_id>")
def get_case(case_id):
    return jsonify(_view(_case(case_id), full=True))


@aml.post("/cases")
def propose():
    body = _body()
    run, account, scope = _text(body, "run"), _text(body, "account"), body.get("scope")
    data = _run(run)
    if account not in data["verdict"].index:
        raise Refused("This account is not held at this bank. Refer it to the other bank through NCRP-CFCFRMS.")
    if scope not in ("amount", "account"):
        raise Refused("Choose whether to hold an amount or the whole account")
    amount = body.get("amount")
    if scope == "amount" and (type(amount) not in (int, float) or not 0 < amount < 1e12):
        raise Refused("Enter the amount to hold")
    # Paragraph 68(2): account-level holds must not be mechanical, so ask for a fuller reason.
    reason = _text(body, "reason", 60 if scope == "account" else 20, "the internal reason")
    told = _text(body, "customerReason", 20, "the reason the customer will see")
    if holds.TIPPING_OFF.search(told):
        raise Refused("The customer's notice must not mention an STR or FIU-IND")
    alert = next((a for a in data["alerts"] if a["account_id"] == account), None)
    case_id = uuid.uuid4().hex[:12]
    evidence = dict(alert=alert, model_score=float(data["verdict"].at[account, "risk_score"]))
    try:
        db().execute("insert into cases (id, run, account_id, scope, amount, reason, customer_reason, evidence, "
                     "status, proposed_by, created) values (?,?,?,?,?,?,?,?,?,?,?)",
                     (case_id, run, account, scope, amount if scope == "amount" else None, reason, told,
                      json.dumps(evidence, ensure_ascii=False), "proposed", g.staff["name"], _now().isoformat()))
    except sqlite3.IntegrityError:
        raise Refused("This account already has an open hold of this kind", 409)
    _log(case_id, "propose", dict(scope=scope, amount=amount if scope == "amount" else None, reason=reason))
    db().commit()
    return jsonify(_view(_case(case_id), full=True)), 201


def _approve(case, body, at):
    if g.staff["name"] == case["proposed_by"]:
        raise Refused("A different officer must approve this hold", 403)
    return dict(status="approved", approved_by=g.staff["name"])


def _refer(case, body, at):
    if not holds.may_refer(case, at.date()):
        raise Refused("Tell the customer and allow 7 calendar days to reply before reporting to the police", 409)
    return dict(status="referred", referred_at=at.isoformat(), notice_since=at.isoformat())


def _notify(case, body, at):
    if not case["notice_since"]:
        raise Refused("No customer notice is due", 409)
    # Only the first notice starts the customer's reply period.
    return dict(notice_since=None, notified_at=case["notified_at"] or at.isoformat())


def _edd(case, body, at):
    if body.get("outcome") not in ("satisfactory", "unsatisfactory"):
        raise Refused("Choose the due diligence outcome")
    return dict(edd=body["outcome"])


def _direction(case, body, at):
    if body.get("outcome") == "continue":
        # A direction can arrive before the bank refers the case, for example through NCRP-CFCFRMS.
        return dict(status="referred", referred_at=case["referred_at"] or at.isoformat(),
                    direction_at=at.isoformat(), notice_since=at.isoformat())
    if body.get("outcome") == "release":
        return dict(status="released", closed_at=at.isoformat(), notice_since=at.isoformat())
    raise Refused("Choose what the authority directed")


def _release(case, body, at):
    if case["direction_at"]:
        raise Refused("An authority directed this hold to continue. Record its release direction instead.", 409)
    return dict(status="released", closed_at=at.isoformat(), notice_since=at.isoformat())


def _once(field, message):
    def change(case, body, at):
        if case[field]:
            raise Refused(message, 409)
        return {field: at.isoformat()}
    return change


def _filed(case, body, at):
    if not case["suspicion_at"]:
        raise Refused("Record when the suspicion was formed first", 409)
    return _once("str_at", "The STR is already recorded")(case, body, at)


ANY = ("proposed", "approved", "held", "referred", "released", "rejected")
# action: (allowed states, needs an approver, change)
ACTIONS = {
    "approve": (("proposed",), True, _approve),
    "reject": (("proposed",), True, lambda c, b, at: dict(status="rejected", closed_at=at.isoformat())),
    "place": (("approved",), False, lambda c, b, at: dict(
        status="held", placed_at=at.isoformat(), notice_since=at.isoformat(), reference=b["note"])),
    "notify": (("held", "referred", "released"), False, _notify),
    "explain": (("held",), False, _once("explained_at", "The explanation is already recorded")),
    "refer": (("held",), True, _refer),
    "edd": (("referred",), False, _edd),
    "direction": (("held", "referred"), True, _direction),
    "release": (("held", "referred"), True, _release),
    "suspicion": (ANY, False, _once("suspicion_at", "The suspicion date is already recorded")),
    "str_filed": (ANY, False, _filed),
}


@aml.post("/cases/<case_id>/<action>")
def act(case_id, action):
    if action not in ACTIONS:
        raise Refused("Unknown action", 404)
    states, senior, change = ACTIONS[action]
    if senior:
        _require_approver()
    body = _body()
    note = body["note"] = _text(body, "note", 3, "a note or reference")
    # Take the write lock before reading so two officers cannot act on the same state.
    db().execute("begin immediate")
    case = _case(case_id)
    if case["status"] not in states:
        raise Refused(f"Not possible while the case is {case['status']}", 409)
    fields = change(case, body, _now())
    db().execute(f"update cases set {', '.join(f + ' = ?' for f in fields)} where id = ?",
                 (*fields.values(), case_id))
    _log(case_id, action, dict(note=note, **({"outcome": body["outcome"]} if action in ("edd", "direction") else {})))
    db().commit()
    return jsonify(_view(_case(case_id), full=True))
