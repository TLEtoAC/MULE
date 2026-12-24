"""Debit-hold rules from RBI's money mule SOP, kept apart from web and storage code.

Source: RBI (Commercial Banks - Know Your Customer) Second Amendment Directions, 2026,
RBI/2026-27/311, 27 November 2026, new paragraph 68 and paragraph 50(1A). In force from
1 July 2027, or earlier if the bank adopts it.
"""
import os
import re
from datetime import date, datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
SOURCE = dict(title="RBI/2026-27/311, KYC Second Amendment Directions, 27 November 2026",
              url="https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=13763&Mode=0",
              effective="2027-07-01")
OPEN = ("proposed", "approved", "held", "referred")
REPLY_DAYS, DECISION_DAYS, DIRECTION_DAYS, RECORD_YEARS, STR_WORKING_DAYS = 7, 7, 30, 5, 7
TIPPING_OFF = re.compile(r"\b(STR|SAR|FIU|FIU-IND|suspicious transaction report\w*|financial intelligence unit)\b", re.I)


def now():
    return datetime.now(IST)


def day(value):
    return datetime.fromisoformat(value).date() if isinstance(value, str) else value


def holidays():
    """Comma-separated ISO dates of bank holidays in BANK_HOLIDAYS. They differ by state."""
    return {date.fromisoformat(d.strip()) for d in os.getenv("BANK_HOLIDAYS", "").split(",") if d.strip()}


def working(d, closed=()):
    """Banks close on Sundays and on second and fourth Saturdays."""
    return not (d.weekday() == 6 or (d.weekday() == 5 and (d.day - 1) // 7 in (1, 3)) or d in closed)


def add_working(d, count):
    closed = holidays()
    while count:
        d += timedelta(days=1)
        count -= working(d, closed)
    return d


def five_years(d):
    try:
        return d.replace(year=d.year + RECORD_YEARS)
    except ValueError:
        return date(d.year + RECORD_YEARS, 3, 1)


def may_refer(case, today):
    """Refer after considering a reply, or once 7 days have passed since the customer was told."""
    if case["explained_at"]:
        return True
    return bool(case["notified_at"]) and today > day(case["notified_at"]) + timedelta(days=REPLY_DAYS)


def lapse_date(case):
    return day(case["referred_at"]) + timedelta(days=DIRECTION_DAYS + 1)


def tasks(case, today):
    """What the bank must do next and by when, with the paragraph that requires it."""
    todo = []

    def add(text, due, rule):
        todo.append(dict(task=text, due=due.isoformat() if due else None, rule=rule,
                         overdue=bool(due and today > due)))

    state = case["status"]
    if state == "proposed":
        add("Senior officer to approve or reject", None, "68(2)")
    if state == "approved":
        add("Place the hold in core banking and record the reference", None, "68(2)")
    if case["notice_since"]:
        add("Tell the customer: at once by SMS or email, or by this date if neither is on record",
            add_working(day(case["notice_since"]), 1), "68(3), 68(5), 68(7), 68(8)")
    if state == "held":
        if case["explained_at"]:
            add("Decide: remove the hold, or continue it and report to the police",
                day(case["explained_at"]) + timedelta(days=DECISION_DAYS), "68(4)")
        elif case["notified_at"]:
            end = day(case["notified_at"]) + timedelta(days=REPLY_DAYS)
            if today > end:
                add("No reply: continue the hold and report to the police with reasons", end, "68(4)")
            else:
                add("Wait for the customer's explanation. Report to the police if none arrives", end, "68(3)")
    if state == "referred":
        if not case["edd"]:
            add("Complete enhanced due diligence", None if case["direction_at"] else lapse_date(case), "68(6)")
        if not case["direction_at"]:
            if today >= lapse_date(case):
                if case["edd"] == "satisfactory":
                    add("No direction received: remove the hold today", lapse_date(case), "68(8)")
                elif case["edd"]:
                    add("Hold continues. Apply the inoperative-account instructions", None, "68(8)")
            else:
                add("Wait for a police or court direction. If none, remove the hold on this date "
                    "when due diligence is satisfactory", lapse_date(case), "68(8)")
    if case["suspicion_at"] and not case["str_at"]:
        add("File the STR with FIU-IND", add_working(day(case["suspicion_at"]), STR_WORKING_DAYS), "PML Rule 8(2)")
    return todo


def notice(case, officer):
    """Customer notice with the content paragraph 68(3) asks for and no mention of any STR."""
    what = ("debits from your account" if case["scope"] == "account"
            else f"an amount of ₹{case['amount']:,.2f} in your account")
    return (f"Dear customer,\n\nOn {day(case['placed_at']):%d %B %Y} we placed a temporary hold on {what} "
            f"ending {case['account_id'][-4:]}.\n\nReason: {case['customer_reason']}\n\n"
            f"To have the hold removed, please send us an explanation and supporting documents within "
            f"{REPLY_DAYS} calendar days. We will decide within {DECISION_DAYS} calendar days of receiving them "
            f"and tell you the result.\n\nContact: {officer}\n\n"
            "If you disagree with our action, you can complain to the bank's Nodal Officer. Contact details are "
            "on our website and at every branch. We never ask for your PIN, OTP or password.")
