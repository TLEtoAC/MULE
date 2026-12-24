"""Public safety endpoints for everyday payment users.

Compliance rules this module follows:
- DPDP Act 2023: explicit consent before storing anything, only the data needed (identifiers are
  stored as keyed hashes, free text is redacted), a right to erase what you shared, and a fixed
  retention period.
- PMLA no tipping-off: bank model flags, review status and SAR/STR status are never returned
  here. Lookups use only reports made by the public.
- Fairness: results say how often something was reported, never that a person is a criminal,
  and account owners can dispute reports.
"""
import hashlib
import hmac
import math
import os
import re
import secrets
import sqlite3
import threading
import time
from collections import defaultdict, deque
from datetime import date, datetime, timedelta, timezone
from functools import wraps
from io import BytesIO
from pathlib import Path
from urllib.parse import urlparse

import pandas as pd
from flask import Blueprint, current_app, g, jsonify, request

public = Blueprint("public", __name__, url_prefix="/public")

RETENTION_DAYS = 365
CAUTION_REPORTS = 3
HELP = dict(helpline="1930", portal="https://cybercrime.gov.in",
            chakshu="https://sancharsaathi.gov.in/sfc/", ombudsman="https://cms.rbi.org.in")
CATEGORIES = {
    "job": "Fake job or task scam", "investment": "Investment or trading scam",
    "kyc": "Fake KYC or account block", "digital_arrest": "Digital arrest or fake police",
    "prize": "Lottery, prize or cashback", "shopping": "Fake shop or seller",
    "loan": "Loan app or loan fee", "courier": "Courier or customs", "bill": "Electricity or bill",
    "mule_recruitment": "Asked to rent or lend a bank account", "other": "Other",
}
KINDS = ("upi", "phone", "account", "link")
SCHEMA = """
create table if not exists reports (id text primary key, identifier text not null, kind text not null,
  category text not null, description text, incident_date text, created text not null, delete_hash text not null);
create table if not exists disputes (id text primary key, identifier text not null, kind text not null,
  reason text, created text not null, status text not null default 'open');
create table if not exists recovery (token_hash text primary key, created text not null, incident_date text,
  amount real, channel text, bank text, complaint_number text);
create table if not exists recovery_events (token_hash text not null, step text not null, note text, created text not null);
create index if not exists reports_identifier on reports(identifier);
"""


# ── Storage ───────────────────────────────────────────────────────────────────

def _data_dir():
    folder = Path(current_app.config.get("CONSUMER_DATA", Path(__file__).resolve().parent / "data"))
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def _key():
    configured = current_app.config.get("CONSUMER_HASH_KEY") or os.getenv("CONSUMER_HASH_KEY")
    if configured:
        return configured.encode()
    path = _data_dir() / "hash.key"
    if not path.exists():
        path.write_text(secrets.token_hex(32))
        try:
            path.chmod(0o600)
        except OSError:
            pass
    return path.read_text().strip().encode()


def db():
    if "consumer_db" not in g:
        g.consumer_db = sqlite3.connect(_data_dir() / "consumer.db")
        g.consumer_db.row_factory = sqlite3.Row
        g.consumer_db.executescript(SCHEMA)
        _purge(g.consumer_db)
    return g.consumer_db


@public.teardown_app_request
def _close(_):
    connection = g.pop("consumer_db", None)
    if connection:
        connection.close()


def _purge(connection):
    cutoff = (datetime.now(timezone.utc) - timedelta(days=RETENTION_DAYS)).date().isoformat()
    connection.execute("delete from reports where created < ?", (cutoff,))
    connection.execute("delete from disputes where created < ?", (cutoff,))
    old = [r[0] for r in connection.execute("select token_hash from recovery where created < ?", (cutoff,))]
    connection.executemany("delete from recovery_events where token_hash = ?", [(t,) for t in old])
    connection.execute("delete from recovery where created < ?", (cutoff,))
    connection.commit()


def _today():
    return datetime.now(timezone.utc).date().isoformat()


def _digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


# ── Identifiers, redaction, rate limits ───────────────────────────────────────

def parse_identifier(raw, kind=None):
    """Normalise a UPI ID, phone, account number or link; return (kind, value) or (None, None)."""
    text = str(raw or "").strip()
    if not text or len(text) > 300:
        return None, None
    digits = re.sub(r"\D", "", text)
    if kind == "link" or (not kind and re.match(r"^(https?://|www\.)", text, re.I)):
        host = _host(text)
        return ("link", host) if host else (None, None)
    if kind == "upi" or (not kind and "@" in text):
        value = text.lower().replace(" ", "")
        return ("upi", value) if re.fullmatch(r"[\w.\-]{2,256}@[a-z][a-z0-9.\-]{1,64}", value) else (None, None)
    if kind == "phone" or (not kind and re.fullmatch(r"(\+?91|0)?[6-9]\d{9}", digits)):
        phone = digits[-10:]
        return ("phone", phone) if re.fullmatch(r"[6-9]\d{9}", phone) else (None, None)
    if kind in (None, "account") and 9 <= len(digits) <= 18 and digits == re.sub(r"[\s-]", "", text):
        return "account", digits
    return None, None


def _hash_identifier(kind, value):
    return hmac.new(_key(), f"{kind}:{value}".encode(), hashlib.sha256).hexdigest()


def redact(text, limit=1000):
    """Drop contact details and long numbers that users may paste into free text."""
    text = str(text or "")[:limit]
    text = re.sub(r"[\w.+-]+@[\w-]+(\.[\w-]+)*", "[id removed]", text)
    return re.sub(r"\d[\d\s-]{5,}\d", "[number removed]", text).strip()


_hits = defaultdict(deque)
_lock = threading.Lock()


def limited(count, seconds):
    def wrap(view):
        @wraps(view)
        def inner(*args, **kwargs):
            if not current_app.config.get("CONSUMER_RATE_LIMIT", True):
                return view(*args, **kwargs)
            key, now = (view.__name__, request.remote_addr), time.monotonic()
            with _lock:
                hits = _hits[key]
                while hits and now - hits[0] > seconds:
                    hits.popleft()
                if len(hits) >= count:
                    return jsonify(error="Too many requests. Please try again later."), 429
                hits.append(now)
            return view(*args, **kwargs)
        return inner
    return wrap


def _body():
    body = request.get_json(silent=True)
    return body if isinstance(body, dict) else {}


def _amount(value, cap=1e12):
    """Parse a rupee amount; reject negatives, NaN and infinity."""
    try:
        number = float(value or 0)
    except (TypeError, ValueError):
        return 0.0
    return round(number, 2) if math.isfinite(number) and 0 <= number <= cap else 0.0


# ── Payee check ───────────────────────────────────────────────────────────────

FILLER = {"mr", "mrs", "ms", "miss", "shri", "smt", "dr", "kumari", "the", "pvt", "ltd", "private",
          "limited", "llp", "and", "co"}
OFFICIAL = {"electricity", "board", "bank", "police", "government", "govt", "customs", "courier",
            "income", "tax", "department", "municipal", "corporation", "railway", "post", "rbi", "court"}


def _tokens(name):
    return {t for t in re.findall(r"[a-z]+", str(name or "").lower()) if t not in FILLER}


def name_check(expected, shown):
    """Compare who the user thinks they are paying with the name shown by the payment app."""
    if not expected or not shown:
        return None
    a, b = _tokens(expected), _tokens(shown)
    if a & OFFICIAL and not b & OFFICIAL:
        return dict(result="mismatch", message="You expect an organisation, but the payee looks like a person. "
                    "Official bodies do not collect bills or fines through personal UPI IDs.")
    if a == b:
        return dict(result="match", message="The payee name matches who you expect.")
    if {t for t in a & b if len(t) >= 3}:
        return dict(result="partial", message="The names only partly match. Confirm the payee before paying.")
    return dict(result="mismatch", message="The payee name is different from who you expect. Do not pay until you confirm.")


PAUSE_QUESTIONS = [
    "Did someone on a call, chat or video ask you to make this payment?",
    "Are you paying to get a job, a prize, a refund or a loan?",
    "Is someone telling you to hurry or keep this secret?",
    "Were you asked to install an app or share your screen?",
]


def _reports_for(identifier):
    rows = db().execute("select category, count(*) n, max(created) last from reports where identifier = ? "
                        "group by category", (identifier,)).fetchall()
    disputed = db().execute("select 1 from disputes where identifier = ? and status = 'open'",
                            (identifier,)).fetchone() is not None
    total = sum(r["n"] for r in rows)
    last = max((r["last"] for r in rows), default=None)
    return dict(reports=total, disputed=disputed, lastReported=last[:7] if last else None,
                categories={CATEGORIES[r["category"]]: r["n"] for r in rows})


def _level(total):
    return "no_reports" if total == 0 else "caution" if total >= CAUTION_REPORTS else "reported"


@public.post("/check-payee")
@limited(60, 60)
def check_payee():
    body = _body()
    kind, value = parse_identifier(body.get("identifier"), body.get("kind"))
    if not kind or kind == "link":
        return jsonify(error="Enter a valid UPI ID, 10-digit mobile number or account number."), 400
    found = _reports_for(_hash_identifier(kind, value))
    amount = _amount(body.get("amount"))
    first_time = bool(body.get("firstTime"))
    names = name_check(body.get("expectedName"), body.get("payeeName"))
    level = _level(found["reports"])
    risky = level != "no_reports" or (names and names["result"] == "mismatch")
    pause = 30 if risky or (first_time and amount >= 10_000) or amount >= 50_000 else 0
    return jsonify(kind=kind, level=level, **found, nameCheck=names, coolingOffSeconds=pause,
                   questions=PAUSE_QUESTIONS if pause else [], help=HELP,
                   notice="Based only on reports from the public. No reports does not mean the payee is safe.")


# ── Message and link checks ───────────────────────────────────────────────────

RULES = [
    ("otp", "Asks for an OTP, PIN, CVV or password", True,
     r"\b(share|send|tell|forward|give)\b.{0,25}\b(otp|pin|cvv|password)\b|\botp\b.{0,25}\b(share|send|tell)\b"
     r"|\b(otp|pin|cvv)\b.{0,20}(batao|bata do|bataiye|bhejo|bhej do|bhejiye|de do)|(ओटीपी|पिन).{0,20}(बताओ|बताएं|बताइए|भेजो|भेजें)"),
    ("remote_app", "Asks you to share your screen or install an unsafe app file", True,
     r"anydesk|teamviewer|quick ?support|rustdesk|screen ?shar|\.apk\b"),
    ("call_forward", "Gives you a code to dial that can send your calls and OTPs to them", True,
     r"\*\s?(21|61|62|67|401)\s?\*"),
    ("safe_account", "Asks you to move money to a \"safe\" or \"verification\" account", True,
     r"\b(transfer|move|send|deposit)\b.{0,60}\b(safe|secure|secret|verification|rbi|government|govt) (custody )?account"),
    ("fee_to_withdraw", "Asks for a tax or fee before you can take out your own money", True,
     r"\b(pay|deposit)\b.{0,40}\b(tax|fee|charges?|deposit)\b.{0,40}\b(withdraw\w*|release|unlock|unfreeze)"
     r"|withdraw\w*.{0,60}\b(pay|deposit)\b.{0,25}\b(tax|fee|charges?|deposit)\b"),
    ("blackmail", "Threatens to share private photos or videos unless you pay", True,
     r"\b(leak|viral|upload|send)\b.{0,60}\b(video|photos?|pics?|recording)\b.{0,100}\b(pay|money|paise|rs)\b"
     r"|\b(video|photos?|pics?|recording)\b.{0,60}\b(leak|viral|upload)\b.{0,100}\b(pay|money|paise|rs)\b"),
    ("digital_arrest", "Threatens arrest or a police, CBI, ED or customs case", True,
     r"digital arrest|\bcbi\b|narcotics|\bncb\b|enforcement directorate|money laundering case|arrest warrant"
     r"|giraftar|गिरफ्तार|parcel.{0,40}(drugs|illegal|seized)|video call.{0,30}(police|officer|investigation)"),
    ("collect", "Says you must scan or enter your PIN to receive money", True,
     r"\b(scan|enter (your )?(upi )?pin|approve)\b.{0,40}\b(receive|get|refund|credit|cashback)\b"
     r"|\bto (receive|get)\b.{0,30}\b(pin|scan|approve)\b"),
    ("mule_recruitment", "Offers money for using your bank account", True,
     r"\b(rent|lend|sell)\b.{0,25}\baccount\b|\bgive (me |us )?your (bank |savings |current )?account (on rent|to use|for use)"
     r"|\buse your (bank )?account\b|\bcommission\b.{0,40}\b(account|transfer|receiv\w*)\b"
     r"|\breceive (the )?(money|payments?|funds)\b.{0,40}\b(send|transfer|forward)\b"
     r"|\b(account|atm|sim) kit\b|\b(account|khata)\b.{0,20}\b(kiraye|rent)\b|\bkiraye\b.{0,20}\b(account|khata)\b"
     r"|\b(corporate|current|savings|bank) accounts?\b.{0,40}\b(gaming|betting|usdt|commission|settlement)\b"),
    ("kyc", "Says your KYC, account, card or SIM will be blocked", False,
     r"\bkyc\b.{0,40}(update|expir|pending|suspend|block)|(update|complete).{0,20}\bkyc\b"
     r"|\b(account|card|sim|pan)\b.{0,30}(block|suspend|deactivat|freez)|\b(khata|account)\b.{0,30}\bband\b"
     r"|(खाता|अकाउंट|सिम).{0,30}(बंद|ब्लॉक)"),
    ("mistaken_credit", "Says money was sent to you by mistake and asks for it back", False,
     r"(by mistake|wrongly|accidentally).{0,60}(sent|transfer|credit|return|refund|send)"
     r"|(sent|transferred|credited).{0,60}(by mistake|wrongly|accidentally)|galti se.{0,40}(bhej|transfer|paise|paisa)"
     r"|गलती से.{0,40}(भेज|ट्रांसफर|पैसे)"),
    ("new_number", "Claims to be someone you know on a new number", False,
     r"\b(my|this is my) (new|temporary|other) (number|phone)\b|\b(lost|broke|dropped) my phone\b|naya number"),
    ("payment_details", "Asks you to re-enter payment details", False,
     r"payment (has )?(failed|declined).{0,60}\b(update|confirm|verify)\b|\b(update|confirm|verify) your (payment|card|billing|bank) (details|info)"),
    ("app_install", "Asks you to install an app", False, r"\b(install|download)\b.{0,20}\bapp\b"),
    ("job", "Fake job or task offer", False,
     r"part[- ]?time|work from home|daily (income|earning|salary)|earn ₹?\s?\d|(like|subscribe).{0,20}(video|youtube)"
     r"|ghar baithe.{0,30}(kama|paise)|घर बैठे.{0,30}(कमा|पैसे)|task.{0,25}(earn|commission|reward)|rate (hotels|products|movies)|telegram.{0,25}(task|job)"),
    ("prize", "Lottery, prize or cashback offer", False,
     r"lottery|you (have )?won|winner|lucky draw|cashback.{0,25}(claim|receive)|\bkbc\b|claim (your )?(prize|reward)|reward points.{0,30}expir"
     r"|lottery lagi|inaam|लॉटरी|इनाम"),
    ("investment", "Promises guaranteed or very high returns", False,
     r"guaranteed (return|profit)|double (your )?money|\d+\s?% (daily|weekly|monthly)|stock tips|ipo allot"
     r"|crypto.{0,25}(profit|return)|trading group|vip group"),
    ("bill", "Threatens to cut your electricity or another service", False,
     r"(electricity|power|connection).{0,40}(disconnect|cut|tonight)|bill.{0,30}(not )?(paid|update).{0,30}(disconnect|cut)"),
    ("courier", "Courier or delivery problem that needs a fee", False,
     r"(courier|parcel|package|delivery|shipment).{0,40}(fail|held|pending|address|fee|charge|customs)"
     r"|\bcustoms\b.{0,60}\b(pay|fee|clearance|charges?)\b"),
    ("loan", "Loan offer that needs a fee first", False,
     r"instant loan|pre-?approved loan|loan.{0,30}(processing fee|approved.{0,20}fee)|no cibil"),
    ("urgency", "Pushes you to act immediately", False,
     r"urgent|immediately|\bturant\b|\bjaldi\b|तुरंत|within \d+ (hours?|minutes?|mins?)|today only|last (chance|warning)|act now"),
]
BRANDS = ("sbi", "hdfc", "icici", "axis", "kotak", "pnb", "canara", "paytm", "phonepe", "gpay", "googlepay",
          "bhim", "npci", "rbi", "incometax", "uidai", "aadhaar", "epfo", "indiapost", "kyc", "irctc")
OFFICIAL_DOMAINS = ("sbi.co.in", "onlinesbi.sbi", "sbi.bank.in", "hdfcbank.com", "icicibank.com", "axisbank.com",
                    "kotak.com", "pnbindia.in", "canarabank.com", "paytm.com", "phonepe.com", "google.com",
                    "bhimupi.org.in", "npci.org.in", "rbi.org.in", "incometax.gov.in", "uidai.gov.in",
                    "epfindia.gov.in", "indiapost.gov.in", "irctc.co.in")
SHORTENERS = ("bit.ly", "tinyurl.com", "cutt.ly", "is.gd", "rb.gy", "shorturl.at", "tiny.cc", "t.ly", "ow.ly", "goo.su")
LINK = r"(?:https?://|www\.)[^\s<>\"']+|\b(?:[a-z0-9-]+\.)+[a-z]{2,}/[^\s<>\"']*"
RISKY_TLDS = (".xyz", ".top", ".click", ".live", ".shop", ".buzz", ".icu", ".rest", ".monster", ".cyou",
              ".sbs", ".cfd", ".loan", ".work", ".zip", ".mov", ".apk")


def _host(url):
    text = url.strip()
    if not re.match(r"^[a-z][a-z0-9+.-]*://", text, re.I):
        text = "http://" + text
    try:
        host = (urlparse(text).hostname or "").lower().rstrip(".")
    except ValueError:
        return None
    return host if re.fullmatch(r"[a-z0-9.\-]{1,253}", host) and "." in host else None


def _is_official(host):
    return (host.endswith((".gov.in", ".nic.in", ".bank.in"))
            or any(host == d or host.endswith("." + d) for d in OFFICIAL_DOMAINS))


def check_link(url):
    host = _host(url)
    if not host:
        return dict(url=url, level="unknown", reasons=["This does not look like a web address."])
    reasons, level = [], 0
    def flag(points, text):
        nonlocal level
        level = max(level, points)
        reasons.append(text)
    if re.fullmatch(r"[\d.]+", host):
        flag(3, "Uses a raw number address instead of a website name.")
    if "xn--" in host:
        flag(3, "Uses look-alike letters that can imitate a real website.")
    parts = re.split(r"[.\-]", host)
    if not _is_official(host) and any(part.startswith(brand) for part in parts for brand in BRANDS):
        flag(3, "Uses a bank, payment or government name but is not its official website.")
    if host in SHORTENERS:
        flag(2, "A shortened link hides where it really goes.")
    if host.endswith(RISKY_TLDS):
        flag(2, "Uses a web ending often seen in scam sites.")
    if host.count("-") >= 3 or "@" in url:
        flag(2, "The address is unusually complicated.")
    if url.strip().lower().startswith("http://"):
        flag(1, "The connection is not secure (http).")
    found = db().execute("select count(*) from reports where identifier = ?",
                         (_hash_identifier("link", host),)).fetchone()[0]
    if found:
        flag(3 if found >= CAUTION_REPORTS else 2, f"Reported {found} time(s) by other users.")
    if _is_official(host) and not reasons:
        reasons.append("This is an official website domain. Still never share OTPs or PINs.")
    return dict(url=url, host=host, level=["no_known_signs", "low", "suspicious", "likely_scam"][level],
                reasons=reasons)


# Genuine alerts say "do not share your OTP". Drop those sentences so the warning itself is not read as a request.
# "Except our officer" is a trick, so those sentences stay.
SAFETY_LINE = re.compile(
    r"(?:\b(?:do not|don['’]?t|never|not to)\b(?:(?!\b(?:and|but|then)\b)[^.!?\n]){0,20}\b(?:share|disclose|tell|reveal|give|send|ask|enter)\b"
    r"|\b(?:kisi ko|kisi ke)\b[^.!?\n]*\b(?:na|mat|nahi)\b|किसी (?:को|के)[^।.!?\n]*(?:न|मत|नहीं)\s)"
    r"(?:(?!\b(?:and|but|then|aur|lekin)\b)[^।.!?\n])*", re.I)


def _requests(text):
    return SAFETY_LINE.sub(lambda m: m[0] if re.search(r"\b(except|only|other than|sirf)\b", m[0], re.I) else " ", text)


ADVICE = {
    "likely_scam": ["Do not reply, click links, pay or share any code.",
                    "Report the number or message on Chakshu (Sanchar Saathi).",
                    "If you already paid, call 1930 immediately and report at cybercrime.gov.in."],
    "suspicious": ["Do not act on this message yet.",
                   "Contact the organisation using the number on its official website or your card.",
                   "Never share OTPs, PINs or passwords with anyone."],
    "no_known_signs": ["We found no common scam signs, but stay careful.",
                       "Banks, police and government never ask for OTPs, PINs or payments to personal accounts."],
}


def scan_message(text):
    lower = _requests(text.lower())
    signs = [dict(id=key, label=label, strong=strong) for key, label, strong, pattern in RULES
             if re.search(pattern, lower)]
    links = [check_link(u) for u in dict.fromkeys(re.findall(LINK, text, re.I))][:5]
    strong = any(s["strong"] for s in signs) or any(l["level"] == "likely_scam" for l in links)
    score = len([s for s in signs if s["id"] != "urgency"]) + any(l["level"] == "suspicious" for l in links)
    urgent = any(s["id"] == "urgency" for s in signs)
    verdict = ("likely_scam" if strong or score >= 2 or (score and urgent)
               else "suspicious" if score or urgent or any(l["level"] == "low" for l in links) else "no_known_signs")
    return dict(verdict=verdict, signs=signs, links=links, advice=ADVICE[verdict], help=HELP,
                notice="Automatic checks catch common scams but can miss new ones. Nothing you paste is stored.")


@public.post("/check-message")
@limited(60, 60)
def check_message():
    text = str(_body().get("text") or "")[:5000]
    if not text.strip():
        return jsonify(error="Paste the message you received."), 400
    return jsonify(scan_message(text))


@public.post("/check-link")
@limited(60, 60)
def link_check():
    url = str(_body().get("url") or "")[:2000]
    if not url.strip():
        return jsonify(error="Paste a link."), 400
    return jsonify(**check_link(url), help=HELP)


# ── Reports and disputes ──────────────────────────────────────────────────────

def _consented(body):
    return body.get("consent") is True


@public.post("/reports")
@limited(5, 3600)
def create_report():
    body = _body()
    if not _consented(body):
        return jsonify(error="Please agree to the privacy notice before reporting."), 400
    kind, value = parse_identifier(body.get("identifier"), body.get("kind"))
    category = body.get("category")
    if not kind:
        return jsonify(error="Enter a valid UPI ID, mobile number, account number or link."), 400
    if category not in CATEGORIES:
        return jsonify(error="Choose what kind of scam this was."), 400
    incident = str(body.get("incidentDate") or "")[:10]
    try:
        incident = date.fromisoformat(incident).isoformat() if incident else None
    except ValueError:
        incident = None
    report_id, token = secrets.token_hex(8), secrets.token_urlsafe(16)
    db().execute("insert into reports values (?, ?, ?, ?, ?, ?, ?, ?)",
                 (report_id, _hash_identifier(kind, value), kind, category, redact(body.get("description")),
                  incident, _today(), _digest(token)))
    db().commit()
    return jsonify(id=report_id, deleteToken=token, help=HELP,
                   message="Thank you. Your report helps warn others. Save the delete code to remove it later."), 201


@public.delete("/reports/<report_id>")
@limited(20, 3600)
def delete_report(report_id):
    token = str(_body().get("deleteToken") or "")
    row = db().execute("select delete_hash from reports where id = ?", (report_id,)).fetchone()
    if not row or not hmac.compare_digest(row["delete_hash"], _digest(token)):
        return jsonify(error="Report not found or wrong delete code."), 404
    db().execute("delete from reports where id = ?", (report_id,))
    db().commit()
    return jsonify(deleted=True)


@public.post("/disputes")
@limited(5, 3600)
def create_dispute():
    body = _body()
    if not _consented(body):
        return jsonify(error="Please agree to the privacy notice first."), 400
    kind, value = parse_identifier(body.get("identifier"), body.get("kind"))
    if not kind:
        return jsonify(error="Enter the UPI ID, mobile number or account number you own."), 400
    dispute_id = secrets.token_hex(8)
    db().execute("insert into disputes (id, identifier, kind, reason, created) values (?, ?, ?, ?, ?)",
                 (dispute_id, _hash_identifier(kind, value), kind, redact(body.get("reason")), _today()))
    db().commit()
    return jsonify(id=dispute_id, message="Your dispute is recorded. Lookups will show that reports are disputed "
                   "while they are reviewed."), 201


# ── Personal statement check ──────────────────────────────────────────────────

ALIASES = {"date": "timestamp", "txn_date": "timestamp", "transaction_date": "timestamp", "value_date": "timestamp",
           "narration": "counterparty", "description": "counterparty", "particulars": "counterparty",
           "party": "counterparty", "payee": "counterparty", "receiver": "counterparty", "type": "direction",
           "dr_cr": "direction", "cr_dr": "direction"}
DIRECTIONS = {"in": "in", "credit": "in", "cr": "in", "c": "in", "out": "out", "debit": "out", "dr": "out", "d": "out"}
WARNINGS = {
    "pass_through": "Large amounts arrive and leave your account within days. This is how accounts used by fraudsters look. "
                    "If someone asked you to receive and forward money, stop, tell your bank and call 1930.",
    "collector": "Many different people send money to you. If you don't know them, your account may be being misused.",
    "distributor": "You send money to many different people. Check that you know every payee.",
    "structuring": "Several amounts sit just below common reporting limits. Splitting payments to avoid checks is an offence.",
    "round_tripping": "Money goes out and comes back from the same people. Check these transfers are genuine.",
    "dormant_activation": "Your account was unused for a long time, then suddenly became very busy.",
    "round_amounts": "Most of your payments are exact round sums, which is common in scams. Check them.",
}


def _statement(file):
    df = pd.read_csv(BytesIO(file.read(5 * 1024 * 1024 + 1)), dtype=str, nrows=50_000)
    df.columns = [ALIASES.get(c.strip().lower().replace(" ", "_"), c.strip().lower()) for c in df.columns]
    if not {"timestamp", "amount", "direction", "counterparty"} <= set(df.columns):
        raise ValueError("Your file needs date, amount, direction (credit/debit) and counterparty columns.")
    events = df[["timestamp", "amount", "direction", "counterparty"]].copy()
    events["timestamp"] = pd.to_datetime(events.timestamp, format="mixed", dayfirst=True, errors="coerce")
    events["amount"] = pd.to_numeric(events.amount.str.replace(r"[₹,\s]", "", regex=True), errors="coerce").abs()
    events["direction"] = events.direction.str.strip().str.lower().map(DIRECTIONS)
    events["counterparty"] = events.counterparty.fillna("Unknown").str.strip().str[:80]
    events = events.dropna()
    if events.empty:
        raise ValueError("We could not read any transactions from this file.")
    return events.assign(account_id="you").sort_values("timestamp")


def _recurring(out):
    found = []
    for party, rows in out.groupby("counterparty"):
        months = rows.timestamp.dt.to_period("M").nunique()
        if months >= 3 and rows.amount.std(ddof=0) <= 0.1 * rows.amount.mean():
            found.append(dict(counterparty=party, amount=round(float(rows.amount.mean()), 2), months=int(months),
                              last=str(rows.timestamp.max().date())))
    return sorted(found, key=lambda r: -r["amount"])[:20]


@public.post("/statement-check")
@limited(10, 3600)
def statement_check():
    file = request.files.get("file")
    if not file or not file.filename.lower().endswith(".csv"):
        return jsonify(error="Upload your statement as a CSV file."), 400
    try:
        events = _statement(file)
    except (ValueError, pd.errors.ParserError, UnicodeDecodeError) as error:
        return jsonify(error=str(error) if isinstance(error, ValueError) else "We could not read this CSV file."), 400
    return jsonify(review_statement(events))


def review_statement(events):
    from detection.typologies import TYPES, account_typologies
    inc, out = events[events.direction == "in"], events[events.direction == "out"]
    month = events.timestamp.dt.to_period("M").astype(str)
    monthly = (events.assign(month=month, inflow=events.amount.where(events.direction == "in", 0),
                             outflow=events.amount.where(events.direction == "out", 0))
               .groupby("month")[["inflow", "outflow"]].sum().round(2).reset_index().to_dict("records"))
    top = out.groupby("counterparty").amount.agg(["sum", "size"]).sort_values("sum", ascending=False).head(5)
    found = account_typologies(events)
    one_time = int((inc.counterparty.value_counts() == 1).sum())
    return dict(
        period=dict(start=str(events.timestamp.min().date()), end=str(events.timestamp.max().date())),
        totals=dict(inflow=round(float(inc.amount.sum()), 2), outflow=round(float(out.amount.sum()), 2),
                    entries=len(events)),
        monthly=monthly,
        topPayees=[dict(counterparty=p, amount=round(float(r["sum"]), 2), payments=int(r["size"]))
                   for p, r in top.iterrows()],
        recurring=_recurring(out), oneTimeSenders=one_time,
        warnings=[dict(pattern=TYPES[k][0], message=WARNINGS[k], evidence=v) for k, v in found.items() if k in WARNINGS],
        stored=False, help=HELP,
        notice="Your statement was checked in memory and not saved.")


# ── Daily quiz ────────────────────────────────────────────────────────────────

QUIZ = [
    ("A caller says they are from your bank and asks for the OTP to stop a fraud. What do you do?",
     ["Share it quickly", "Hang up and call the number on your card", "Share only half"], 1,
     "Banks never ask for OTPs. Hang up and call the official number yourself."),
    ("You get a UPI request saying 'Enter PIN to receive ₹5,000'. What happens if you enter your PIN?",
     ["You receive ₹5,000", "You send ₹5,000", "Nothing"], 1,
     "You only ever enter your UPI PIN to send money, never to receive it."),
    ("A 'police officer' on a video call says you are under digital arrest and must pay. This is:",
     ["A real legal process", "A scam", "Normal for parcels"], 1,
     "There is no such thing as digital arrest. Police never demand payment on video calls."),
    ("Someone offers ₹2,000 a week to let them use your bank account. What is the risk?",
     ["None, it's easy money", "Your account can be used to launder money and you can face legal action", "Only tax"], 1,
     "This makes you a money mule. Your account can be frozen and you can face criminal charges."),
    ("A job asks you to pay a 'registration fee' before you start rating products online. This is:",
     ["Normal", "A task scam", "A government scheme"], 1,
     "Genuine jobs do not ask you to pay to start working."),
    ("A message says your electricity will be cut tonight unless you call a mobile number. You should:",
     ["Call the number", "Check with the official electricity website or office", "Pay by UPI to the sender"], 1,
     "Electricity boards do not send threats from personal numbers. Check through official channels."),
    ("Which link is the safest way to log in to SBI?",
     ["sbi-kyc-update.xyz", "onlinesbi.sbi", "bit.ly/sbi-login"], 1,
     "Use the official domain. Look-alike names and short links are common in phishing."),
    ("You lost money to a scam five minutes ago. What is the first thing to do?",
     ["Wait a day", "Call 1930 and report at cybercrime.gov.in", "Post about it online"], 1,
     "Reporting fast gives the best chance of freezing the money before it moves."),
    ("An investment group promises 5% profit every day. This is most likely:",
     ["A great opportunity", "A scam", "Regulated by SEBI"], 1,
     "Guaranteed high returns are a key sign of investment fraud."),
    ("A seller asks you to install AnyDesk so they can 'help with the refund'. You should:",
     ["Install it", "Refuse and end the conversation", "Install it but stay watching"], 1,
     "Screen-sharing apps let scammers see your OTPs and take over your phone."),
    ("You notice a payment you did not make. When should you tell your bank?",
     ["The same day", "When the next statement comes", "After the police reply"], 0,
     "Report at once. For third-party fraud, RBI rules give zero liability if you report within 5 calendar days "
     "(payments from 1 January 2027) or 3 working days (earlier payments)."),
    ("Someone you met online asks you to receive money and send it on to another account. You should:",
     ["Help them", "Refuse; this is how mule accounts are recruited", "Keep a small commission"], 1,
     "Forwarding money for others is money laundering, even if you didn't know where it came from."),
]


@public.get("/quiz")
def quiz():
    day = date.today().toordinal()
    picked = [QUIZ[(day * 3 + i) % len(QUIZ)] for i in range(3)]
    return jsonify(date=date.today().isoformat(),
                   questions=[dict(question=q, options=o, answer=a, explanation=e) for q, o, a, e in picked])


# ── Recovery tracker ──────────────────────────────────────────────────────────

STEPS = {
    "called_1930": "Called the 1930 cyber fraud helpline",
    "filed_cybercrime": "Filed a complaint at cybercrime.gov.in",
    "informed_bank": "Told my bank (same day is best; RBI limit is 5 calendar days, or 3 working days for payments before 2027)",
    "got_acknowledgement": "Got a complaint or acknowledgement number",
    "police_fir": "Filed a police FIR",
    "bank_response": "Bank replied",
    "ombudsman": "Complained to the RBI Ombudsman (no reply in 30 days or unhappy with it)",
    "money_returned": "Money returned",
}


def _case(token):
    token_hash = _digest(token)
    row = db().execute("select * from recovery where token_hash = ?", (token_hash,)).fetchone()
    return token_hash, row


def _case_json(token_hash, row):
    events = db().execute("select step, note, created from recovery_events where token_hash = ? order by rowid",
                          (token_hash,)).fetchall()
    done = {e["step"] for e in events}
    return dict(incidentDate=row["incident_date"], amount=row["amount"], channel=row["channel"], bank=row["bank"],
                complaintNumber=row["complaint_number"], created=row["created"],
                steps=[dict(id=k, label=v, done=k in done) for k, v in STEPS.items()],
                events=[dict(step=STEPS.get(e["step"], e["step"]), note=e["note"], date=e["created"]) for e in events],
                help=HELP)


@public.post("/recovery")
@limited(5, 3600)
def create_recovery():
    body = _body()
    if not _consented(body):
        return jsonify(error="Please agree to the privacy notice first."), 400
    amount = _amount(body.get("amount"))
    incident = str(body.get("incidentDate") or "")[:10]
    try:
        incident = date.fromisoformat(incident).isoformat() if incident else None
    except ValueError:
        incident = None
    token = secrets.token_urlsafe(16)
    db().execute("insert into recovery values (?, ?, ?, ?, ?, ?, ?)",
                 (_digest(token), _today(), incident, amount, redact(body.get("channel"), 40),
                  redact(body.get("bank"), 80), re.sub(r"[^\w/-]", "", str(body.get("complaintNumber") or ""))[:40]))
    db().commit()
    token_hash, row = _case(token)
    return jsonify(token=token, **_case_json(token_hash, row)), 201


@public.get("/recovery/<token>")
@limited(60, 60)
def get_recovery(token):
    token_hash, row = _case(token)
    return jsonify(**_case_json(token_hash, row)) if row else (jsonify(error="Case not found."), 404)


@public.post("/recovery/<token>/events")
@limited(60, 60)
def add_recovery_event(token):
    body = _body()
    token_hash, row = _case(token)
    if not row:
        return jsonify(error="Case not found."), 404
    if body.get("step") not in STEPS:
        return jsonify(error="Unknown step."), 400
    db().execute("insert into recovery_events values (?, ?, ?, ?)",
                 (token_hash, body["step"], redact(body.get("note"), 300), _today()))
    number = re.sub(r"[^\w/-]", "", str(body.get("complaintNumber") or ""))[:40]
    if number:
        db().execute("update recovery set complaint_number = ? where token_hash = ?", (number, token_hash))
    db().commit()
    return jsonify(**_case_json(*_case(token)))


@public.delete("/recovery/<token>")
@limited(20, 3600)
def delete_recovery(token):
    token_hash, row = _case(token)
    if not row:
        return jsonify(error="Case not found."), 404
    db().execute("delete from recovery_events where token_hash = ?", (token_hash,))
    db().execute("delete from recovery where token_hash = ?", (token_hash,))
    db().commit()
    return jsonify(deleted=True)
