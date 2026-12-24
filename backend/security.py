"""Staff login and request protection for every bank-side endpoint.

Closed by default: only OPEN paths work without a session, so a new endpoint is protected
unless it is listed here. Staff accounts live in backend/data/staff.json with scrypt password
hashes. Manage them on the server, never over the web:

    python -m backend.security add "A. Rao" analyst
    python -m backend.security add "S. Iyer" approver
    python -m backend.security remove "A. Rao"
    python -m backend.security list
"""
import argparse
import base64
import getpass
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import struct
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

from flask import Blueprint, current_app, g, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash

auth = Blueprint("auth", __name__, url_prefix="/auth")
ROLES = ("analyst", "approver")
OPEN = ("/health", "/auth/login")
OPEN_PREFIXES = ("/public/", "/sim/")  # /sim/ holds invented data only
QUIET = ("/status/", "/sar/status/")  # polled every second, so left out of the access log
IDLE, LIFETIME = 15 * 60, 8 * 3600
MAX_FAILURES, LOCK_SECONDS = 5, 15 * 60
MIN_PASSWORD = 12
ORIGINS = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3001,http://localhost"
DUMMY = generate_password_hash(secrets.token_hex(16))
SCHEMA = """
create table if not exists access_log (id integer primary key autoincrement, at text not null, staff text,
  address text, event text not null, detail text, status integer);
create trigger if not exists access_no_update before update on access_log
  begin select raise(abort, 'Access log entries cannot be changed'); end;
create trigger if not exists access_no_delete before delete on access_log
  begin select raise(abort, 'Access log entries cannot be deleted'); end;
"""
_sessions, _failures, _used_codes, _lock = {}, {}, {}, threading.Lock()


def origins():
    return [o.strip() for o in os.getenv("ALLOWED_ORIGINS", ORIGINS).split(",") if o.strip()]


# ── Accounts ──────────────────────────────────────────────────────────────────

def _default_folder():
    return Path(__file__).resolve().parent / "data"


def _folder():
    folder = Path(current_app.config.get("AML_DATA", _default_folder()))
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def accounts(folder):
    path = Path(folder) / "staff.json"
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    return {name: p for name, p in data.items() if isinstance(p, dict) and "password" in p}


def _save(folder, data):
    Path(folder).mkdir(parents=True, exist_ok=True)
    path = Path(folder) / "staff.json"
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    try:
        temporary.chmod(0o600)
    except OSError:
        pass
    temporary.replace(path)


def add_account(folder, name, role, password, totp=True):
    name = name.strip()
    if not name or len(name) > 80 or role not in ROLES:
        raise ValueError("Enter a name and a role: " + " or ".join(ROLES))
    if len(password) < MIN_PASSWORD or name.lower() in password.lower():
        raise ValueError(f"Use at least {MIN_PASSWORD} characters and leave the name out of the password")
    data = accounts(folder)
    # Names identify people in the audit trail and in the second-officer rule, so they must be unique.
    if name.lower() in (n.lower() for n in data):
        raise ValueError("That staff name already exists")
    secret = base64.b32encode(secrets.token_bytes(20)).decode() if totp else None
    data[name] = dict(role=role, password=generate_password_hash(password), totp=secret)
    _save(folder, data)
    return secret


# ── One-time codes (RFC 6238, as used by common authenticator apps) ───────────

def totp(secret, step):
    digest = hmac.new(base64.b32decode(secret), struct.pack(">Q", step), hashlib.sha1).digest()
    at = digest[-1] & 15
    return f"{(struct.unpack('>I', digest[at:at + 4])[0] & 0x7FFFFFFF) % 1_000_000:06d}"


def _code_step(secret, code):
    """Accept the current 30-second step and one either side, for clock drift."""
    current = int(time.time()) // 30
    return next((s for s in (current, current - 1, current + 1)
                 if hmac.compare_digest(totp(secret, s).encode(), code.encode())), None)


# ── Sessions ──────────────────────────────────────────────────────────────────

def _digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def issue(name, person):
    token, now = secrets.token_urlsafe(32), time.monotonic()
    with _lock:
        for key in [k for k, s in _sessions.items() if now - s["seen"] > IDLE or now - s["began"] > LIFETIME]:
            del _sessions[key]
        _sessions[_digest(token)] = dict(name=name, password=person["password"], began=now, seen=now)
    return token


def _token():
    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    return token.strip() if scheme == "Bearer" else ""


def _current():
    token, now = _token(), time.monotonic()
    if not token:
        return None
    with _lock:
        session = _sessions.get(_digest(token))
        if not session:
            return None
        if now - session["seen"] > IDLE or now - session["began"] > LIFETIME:
            del _sessions[_digest(token)]
            return None
        session["seen"] = now
    # Read the account each time, so removing someone or changing a password ends their session.
    person = accounts(_folder()).get(session["name"])
    if not person or person["password"] != session["password"]:
        return None
    return dict(name=session["name"], role=person["role"])


def _record(event, detail=None, status=None, name=None):
    connection = sqlite3.connect(_folder() / "access.db", timeout=10)
    try:
        connection.executescript(SCHEMA)
        connection.execute("insert into access_log (at, staff, address, event, detail, status) values (?,?,?,?,?,?)",
                           (datetime.now(timezone.utc).isoformat(), name, request.remote_addr, event, detail, status))
        connection.commit()
    finally:
        connection.close()


@auth.post("/login")
def login():
    body = request.get_json(silent=True)
    body = body if isinstance(body, dict) else {}
    name, password, code = (body.get(k) if isinstance(body.get(k), str) else "" for k in ("name", "password", "code"))
    name, code = name.strip()[:80], code.replace(" ", "")[:6]
    if len(password) > 200:
        password = ""
    known = accounts(_folder())
    if not known:
        return jsonify(error='No staff accounts yet. On the server run: python -m backend.security add "Your name" approver'), 403
    key, now = (name.lower(), request.remote_addr), time.monotonic()
    with _lock:
        for old in [k for k, times in _failures.items() if now - times[-1] > LOCK_SECONDS]:
            del _failures[old]
        # Count the attempt before checking it, so parallel guesses cannot slip past the limit.
        attempts = _failures.setdefault(key, [])
        locked = len(attempts) >= MAX_FAILURES
        if not locked:
            attempts.append(now)
    if locked:
        _record("login_locked", name=name, status=429)
        return jsonify(error="Too many failed attempts. Try again in 15 minutes."), 429
    person = known.get(name)
    # Check a dummy hash for unknown names so timing does not reveal who works here.
    valid = check_password_hash(person["password"] if person else DUMMY, password) and bool(person)
    if valid and person["totp"]:
        step = _code_step(person["totp"], code)
        with _lock:
            valid = step is not None and step > _used_codes.get(name, 0)
            if valid:
                _used_codes[name] = step
    if not valid:
        _record("login_failed", name=name, status=401)
        return jsonify(error="Name, password or code is wrong"), 401
    with _lock:
        _failures.pop(key, None)
    _record("login", name=name, status=200)
    return jsonify(token=issue(name, person), name=name, role=person["role"])


@auth.get("/me")
def me():
    return jsonify(**g.staff)


@auth.post("/logout")
def logout():
    with _lock:
        _sessions.pop(_digest(_token()), None)
    return jsonify(ok=True)


# ── Whole-app protection ──────────────────────────────────────────────────────

def _guard():
    if request.method == "OPTIONS" or request.path in OPEN or request.path.startswith(OPEN_PREFIXES):
        return None
    g.staff = _current()
    if not g.staff:
        return jsonify(error="Please sign in"), 401


def _after(response):
    person = g.get("staff")
    if person and not request.path.startswith(QUIET):
        # Records who looked at which account. Bodies are left out because they can hold case notes.
        _record(request.method, request.full_path.rstrip("?")[:500], response.status_code, person["name"])
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
    response.headers["Cache-Control"] = "no-store"
    if request.is_secure:
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
    return response


def protect(app):
    app.register_blueprint(auth)
    app.before_request(_guard)
    app.after_request(_after)


# ── Command line ──────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Manage staff accounts")
    commands = parser.add_subparsers(dest="command", required=True)
    add = commands.add_parser("add")
    add.add_argument("name")
    add.add_argument("role", choices=ROLES)
    add.add_argument("--no-code", action="store_true", help="Skip the one-time code. Local testing only")
    commands.add_parser("remove").add_argument("name")
    commands.add_parser("list")
    args, folder = parser.parse_args(), _default_folder()
    if args.command == "list":
        for name, person in accounts(folder).items():
            print(f"{name}: {person['role']}{'' if person['totp'] else ' (no one-time code)'}")
        return 0
    if args.command == "remove":
        data = accounts(folder)
        if not data.pop(args.name, None):
            print("No such staff account")
            return 1
        _save(folder, data)
        print("Removed. Any open session has ended.")
        return 0
    password = getpass.getpass(f"Password (at least {MIN_PASSWORD} characters): ")
    if password != getpass.getpass("Repeat password: "):
        print("The passwords differ")
        return 1
    try:
        secret = add_account(folder, args.name, args.role, password, not args.no_code)
    except ValueError as error:
        print(error)
        return 1
    print(f"Added {args.name} as {args.role}.")
    if secret:
        print(f"Add this key to an authenticator app now. It is not shown again:\n  {secret}\n"
              f"  otpauth://totp/DETECTRA:{quote(args.name)}?secret={secret}&issuer=DETECTRA")
    return 0


if __name__ == "__main__":
    sys.exit(main())
