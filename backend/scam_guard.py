"""One scam check that joins the public safety tools, and demo cases that run through the same logic.

Nothing sent here is stored. The result never says "safe": finding no signs is not proof.
Demo people, messages and IDs are invented.
"""
from datetime import datetime, timedelta

import pandas as pd
from flask import Blueprint, jsonify

from backend.consumer import (HELP, _amount, _body, _hash_identifier, _level, _reports_for, limited, name_check,
                              parse_identifier, review_statement, scan_message)

guard = Blueprint("guard", __name__, url_prefix="/public")

# id: (what the user ticks, why it matters, stop on its own?, points to money-mule use?)
SITUATIONS = {
    "pay_to_receive": ("I must scan a QR or enter my UPI PIN to receive money",
                       "A UPI PIN or QR scan only ever sends money. You never need it to receive.", True, False),
    "secret_code": ("They want my OTP, PIN, CVV or password",
                    "No bank, police officer or company needs these. Anyone asking wants to take your money.", True, False),
    "screen": ("They want me to install an app, share my screen or dial a code",
               "This can let them see your OTPs, control your phone or receive your calls.", True, False),
    "official": ("A caller from the police, CBI, customs, RBI or a court wants money",
                 "Real officials never take payments or hold you on a video call. Digital arrest does not exist.", True, False),
    "safe_account": ("They want me to move my money to a \"safe\" or \"verification\" account",
                     "There is no such account. It belongs to the scammer or to a money mule.", True, False),
    "fee_to_withdraw": ("I must pay a tax or fee before I can withdraw my earnings",
                        "The balance on the screen is fake. Every fee you pay is lost too.", True, False),
    "blackmail": ("They threaten to share private photos or videos of me",
                  "Paying does not stop blackmail. It usually brings more demands.", True, False),
    "forward_money": ("They want me to receive money and send it on, or withdraw it as cash",
                      "This is money laundering. The money is usually stolen from another victim.", True, True),
    "lend_account": ("They want to use or rent my bank account, ATM card or SIM",
                     "Your account would carry stolen money. It can be frozen and you can face a police case.", True, True),
    "unknown_credit": ("Money I don't recognise reached me and someone wants it back",
                       "It may be stolen money, or a fake credit SMS. Only your bank should reverse it.", False, True),
    "new_number": ("Someone I know is asking for money from a new number",
                   "Scammers copy photos and even voices. Call the person on their old number first.", False, False),
    "changed_account": ("A company or seller sent me new bank details",
                        "Scammers break into chats and emails and swap account numbers.", False, False),
    "pay_first": ("I must pay first to get a job, loan, prize or parcel",
                  "Genuine employers and lenders do not ask you to pay before you start.", False, False),
    "high_return": ("I was promised guaranteed or very high returns",
                    "No genuine investment can promise this. Check the adviser on SEBI's website.", False, False),
    "pressure": ("They are rushing me or told me to keep it secret",
                 "Pressure and secrecy stop you from asking someone who would spot the scam.", False, False),
    "online_only": ("I know this person only from the internet",
                    "Friendly strangers often build trust for weeks before asking for money.", False, False),
}
STAGES = {
    "before": ("Nothing yet. I'm checking first.", []),
    "paid": ("I already paid", [
        "Call 1930 now. The sooner the bank is alerted, the better the chance of holding the money.",
        "Call your bank's official number, report the payment as fraud and note the complaint number.",
        "File at cybercrime.gov.in the same day. Keep the UTR number, chats, numbers and screenshots.",
        "Don't pay anyone who promises to recover your money. That is a second scam."]),
    "shared": ("I shared an OTP, card details or my screen", [
        "Turn off mobile data and Wi-Fi if someone can see your screen, then remove the app they asked for.",
        "Call your bank from another phone. Ask them to block UPI, cards and net banking.",
        "Change your banking and email passwords from another device.",
        "If you dialled a code they gave you, dial ##002# to cancel call forwarding.",
        "Check your account and UPI auto-pay list. If money has left, call 1930."]),
    "received": ("Money I don't recognise came into my account", [
        "Don't spend it, withdraw it or send it to anyone, even if they beg or threaten.",
        "Open your bank app to check it is real. Credit SMS messages can be faked.",
        "Tell your bank in writing and ask them to reverse it. Keep the complaint number.",
        "If someone is pressuring you, call 1930 or report at cybercrime.gov.in."]),
}
TITLES = {"stop": "Stop. This looks like a scam.", "verify": "Don't pay yet. Verify first.",
          "no_signs": "No warning signs found"}
STEPS = {
    "stop": ["Don't pay, share a code or click anything. End the call or chat.",
             "Tell someone you trust what happened.",
             "Save the number, chat and payment details, then report them on Chakshu or cybercrime.gov.in."],
    "verify": ["Wait. A genuine person will not mind if you check.",
               "Call them on a number you already had, or one from the official website or your bank card.",
               "Check that the name in your payment app matches the person or company you expect."],
    "no_signs": ["Check the name in your payment app before you enter your PIN.",
                 "For a new payee, send a small amount first and confirm they got it.",
                 "Come back if they start to rush you, ask for a code or change the account."],
}
MULE_STEPS = ["Don't accept, forward or withdraw money for anyone, and never hand over your account, ATM card or SIM.",
              "If you already did, stop now, tell your bank and report it at cybercrime.gov.in. Coming forward early helps."]


def assess(situations=(), stage="before", text="", payee=None):
    """Join every signal into one answer: stop, verify or no_signs."""
    payee, reasons, strong, weak, mule = payee or {}, [], 0, 0, False

    def add(source, label, why, is_strong):
        nonlocal strong, weak
        reasons.append(dict(source=source, label=label, why=why, strong=is_strong))
        strong, weak = strong + is_strong, weak + (not is_strong)

    for key in dict.fromkeys(situations):
        label, why, is_strong, is_mule = SITUATIONS[key]
        add("situation", label, why, is_strong)
        mule |= is_mule
    message = scan_message(text) if text.strip() else None
    if message:
        signs = message["signs"]
        mule |= any(s["id"] in ("mule_recruitment", "mistaken_credit") for s in signs)
        for link in message["links"]:
            if link["level"] in ("suspicious", "likely_scam"):
                add("message", f"Link to {link['host']}", " ".join(link["reasons"]), link["level"] == "likely_scam")
        for sign in signs:
            add("message", sign["label"], "", sign["strong"])
        # The message checker also weighs weaker signs together, so keep its verdict.
        strong += message["verdict"] == "likely_scam"
        weak += message["verdict"] == "suspicious" and not weak
    lookup = None
    kind, value = parse_identifier(payee.get("identifier"))
    if kind and kind != "link":
        found = _reports_for(_hash_identifier(kind, value))
        lookup = dict(level=_level(found["reports"]), **found)
        if found["reports"]:
            add("payee", f"Reported {found['reports']} time(s) by other users",
                "The owner disputes this." if found["disputed"] else "", lookup["level"] == "caution")
    names = name_check(payee.get("expectedName"), payee.get("payeeName"))
    if names and names["result"] != "match":
        add("payee", "The payee name does not fully match", names["message"], False)
    if payee.get("firstTime") and _amount(payee.get("amount")) >= 10_000:
        add("payee", "Large first payment to a new payee", "Send a small amount first and confirm it arrived.", False)

    decision = "stop" if strong or weak >= 2 else "verify" if weak or stage == "received" else "no_signs"
    mule |= stage == "received"
    steps = STAGES[stage][1] + (STEPS[decision] if stage == "before" else [])
    return dict(decision=decision, title=TITLES[decision], reasons=reasons, steps=steps, muleRisk=mule,
                muleSteps=MULE_STEPS if mule else [], payee=lookup, stage=stage, help=HELP,
                notice="This check looks for known scam signs. It can miss new tricks, so no signs does not mean safe. "
                       "Nothing you enter here is stored.")


@guard.get("/scam-check")
@limited(120, 60)
def options():
    return jsonify(situations=[dict(id=k, label=v[0]) for k, v in SITUATIONS.items()],
                   stages=[dict(id=k, label=v[0]) for k, v in STAGES.items()])


@guard.post("/scam-check")
@limited(60, 60)
def scam_check():
    body = _body()
    chosen, payee = body.get("situations"), body.get("payee")
    chosen = [k for k in chosen if isinstance(k, str) and k in SITUATIONS] if isinstance(chosen, list) else []
    payee = payee if isinstance(payee, dict) else {}
    text, stage = str(body.get("text") or "")[:5000], body.get("stage")
    stage = stage if isinstance(stage, str) and stage in STAGES else "before"
    if str(payee.get("identifier") or "").strip() and parse_identifier(payee["identifier"])[0] in (None, "link"):
        return jsonify(error="Enter a valid UPI ID, 10-digit mobile number or account number, or leave it empty."), 400
    if not chosen and not text.strip() and not payee.get("identifier") and stage == "before":
        return jsonify(error="Tick what is happening, paste the message or enter who you are paying."), 400
    return jsonify(assess(chosen, stage, text, payee))


# ── Demo cases ────────────────────────────────────────────────────────────────

def _rows(entries):
    start = datetime(2026, 10, 1, 10)
    return pd.DataFrame([dict(account_id="you", timestamp=start + timedelta(days=day, hours=hour), amount=float(amount),
                              direction=way, counterparty=party) for day, hour, amount, way, party in entries]
                        ).sort_values("timestamp")


def _mule_statement():
    entries = [(d * 3, 0, 240 + d * 35, "in", f"Friend {d + 1}") for d in range(9)]
    for i, day in enumerate((30, 34, 38)):
        entries += [(day, 0, 49_500, "in", f"Unknown sender {i + 1}"), (day, 2, 47_000, "out", f"Account given by 'HR' {i + 1}")]
    return _rows(entries)


def _normal_statement():
    entries = []
    for month in (0, 31, 61):
        entries += [(month, 0, 42_350, "in", "Salary"), (month + 2, 0, 11_500, "out", "House rent"),
                    (month + 5, 0, 649, "out", "Video subscription"), (month + 9, 0, 2_340, "out", "Groceries"),
                    (month + 16, 0, 1_185, "out", "Electricity"), (month + 21, 0, 2_710, "out", "Groceries")]
    return _rows(entries)


STATEMENTS = {"mule": _mule_statement, "normal": _normal_statement}


def _case(title, who, story, sender, text, question, options, answer, lesson, trail, situations=(), stage="before",
          payee=None, statement=None):
    return dict(title=title, who=who, story=story, sender=sender, text=text, question=question, options=options,
                answer=answer, lesson=lesson, trail=trail, situations=situations, stage=stage, payee=payee, statement=statement)


CASES = {
    "forward-money-job": _case(
        "The payment processing job", "Aman, 21, college student",
        "Aman finds a \"work from home\" job. Money comes into his account, he keeps 5% and sends the rest on.",
        "HR Priya, on Telegram",
        "Work from home, no experience needed. Receive payments in your bank account and transfer them to our vendors. "
        "Keep 5% commission on every transfer.",
        "The first ₹49,500 has arrived. What should Aman do?",
        ["Send it on and keep the commission", "Leave the money alone and tell his bank", "Withdraw it as cash"], 1,
        "No real company runs its payments through a student's account. Aman is being used as a money mule.",
        ["Another victim loses ₹49,500", "It lands in Aman's account", "Aman forwards it within hours",
         "Police follow the trail to Aman's name"],
        ("forward_money", "online_only"), "received", statement="mule"),
    "rent-account": _case(
        "₹15,000 a month for your bank account", "Meena, 34, shop worker",
        "A neighbour's friend offers monthly rent for a bank account, with its ATM card and SIM.",
        "Unknown number, on WhatsApp",
        "Need savings account on rent for gaming funds. Account kit with SIM and ATM card required. Monthly 15000, 100% safe.",
        "What should Meena do?", ["Rent out an old account she never uses", "Refuse and report the number", "Give the account but keep the ATM card"], 1,
        "The account stays in her name, so she answers for every rupee that passes through it.",
        ["Stolen money from many victims", "Meena's rented account", "Split across other rented accounts", "Cash or crypto"],
        ("lend_account",)),
    "digital-arrest": _case(
        "The digital arrest video call", "Mr Rao, 68, retired teacher",
        "A man in uniform says on video that a parcel in Mr Rao's name had drugs. He must stay on the call and pay.",
        "\"CBI officer\", on a video call",
        "This is CBI. There is an arrest warrant in a money laundering case against you. Transfer your savings to the RBI "
        "verification account today. Do not tell your family.",
        "What should Mr Rao do?", ["Pay, and get the money back after verification", "Hang up and call 1930 or his family", "Stay on the call and explain"], 1,
        "Digital arrest does not exist in Indian law. No officer checks money by having it sent to an account.",
        ["Mr Rao's life savings", "A money mule's account", "Many smaller accounts in minutes", "Cash, or moved abroad"],
        ("official", "safe_account", "pressure"),
        payee=dict(identifier="verify.officer@demo", expectedName="RBI", payeeName="Suresh K", amount=850000, firstTime=True)),
    "scan-to-receive": _case(
        "The buyer who sends a QR code", "Farah, 29, selling a sofa online",
        "A buyer agrees to the price at once, says he is in the army and sends a QR code.",
        "Buyer, on WhatsApp",
        "I am sending 8000 advance. Scan this QR and enter your UPI PIN to receive the money in your account.",
        "What happens if Farah scans and enters her PIN?", ["She receives ₹8,000", "She loses ₹8,000", "Nothing happens"], 1,
        "Scanning a QR and entering a PIN always sends money. To receive money you do nothing.",
        ["Farah's ₹8,000", "The \"buyer's\" mule account", "Sent on within minutes"], ("pay_to_receive",),
        payee=dict(identifier="army.buyer@demo", expectedName="Vikram Singh", payeeName="Pooja Traders", amount=8000, firstTime=True)),
    "sent-by-mistake": _case(
        "\"I sent you money by mistake\"", "Imran, 41, auto driver",
        "Imran gets an SMS saying ₹5,000 was credited. A minute later a worried caller asks for it back.",
        "Unknown number",
        "Bhaiya galti se 5000 aapko bhej diya, hospital ka paisa hai. Please jaldi is number par wapas bhejo.",
        "What should Imran do?", ["Send ₹5,000 back to that number", "Check his bank app, then ask the bank to reverse it", "Keep it"], 1,
        "The SMS may be fake, or the money may be stolen. If it is real, only the bank should send it back.",
        ["A fake credit SMS, or a victim's money", "Imran sends his own ₹5,000", "The scammer gets clean money"],
        ("unknown_credit", "pressure"), "received"),
    "fake-trading-app": _case(
        "The trading app that won't pay out", "Kavita, 45, accountant",
        "Kavita joined a VIP stock group. Her app shows ₹6 lakh profit, but withdrawing it is blocked.",
        "\"SEBI registered\" adviser, on WhatsApp",
        "Congratulations! Guaranteed profit achieved. Pay 18% tax of 108000 first to withdraw your balance. Offer valid today only.",
        "What should Kavita do?", ["Pay the tax to unlock ₹6 lakh", "Stop paying and report it", "Ask to pay half the tax"], 1,
        "The profit was only a number on a screen. Real tax is never paid to an app before you withdraw.",
        ["Kavita's deposits", "Several shell company accounts", "Mixed with other victims' money", "Crypto"],
        ("fee_to_withdraw", "high_return", "online_only")),
    "kyc-apk": _case(
        "The bank KYC file", "Joseph, 57, small business owner",
        "Late on a Friday, Joseph gets a message that his account will close tonight.",
        "\"Bank support\", by SMS",
        "Dear customer, your account will be blocked tonight. Update KYC immediately: http://sbi-kyc-update.xyz/kyc.apk",
        "What should Joseph do?", ["Install the file quickly", "Delete it and call the number on his bank card", "Reply asking for more time"], 1,
        "An APK file from a message can read your SMS and OTPs. Banks do not send apps this way.",
        ["Joseph's phone is taken over", "OTPs are read silently", "His account is emptied to mule accounts"],
        ("screen", "pressure")),
    "new-number": _case(
        "\"Mummy, this is my new number\"", "Sunita, 52, mother of two",
        "A message with her son's photo asks for urgent help. His real phone has not been called.",
        "Unknown number with her son's photo",
        "Mummy I lost my phone, this is my new number. Need 25000 urgent for hospital, send to my friend's UPI.",
        "What should Sunita do first?", ["Send the money, it is an emergency", "Call her son's old number", "Ask for a photo as proof"], 1,
        "Photos and even voices can be copied. One call to a number she already has settles it.",
        ["Sunita's ₹25,000", "A stranger's mule account", "Withdrawn at an ATM"], ("new_number", "pressure"),
        payee=dict(identifier="friend.help@demo", expectedName="Rohan Mehta", payeeName="Deepak S", amount=25000, firstTime=True)),
    "genuine-bank-sms": _case(
        "A genuine bank message", "Neha, 26, office worker",
        "Neha is buying shoes online and gets an OTP message for her own payment.",
        "Her bank, by SMS",
        "482913 is the OTP for your payment of Rs 1,499. Do not share your OTP with anyone. The bank never asks for it.",
        "Is this message a scam?", ["Yes, it mentions an OTP", "No. She started this payment and it asks for nothing", "Yes, all bank SMS are fake"], 1,
        "She made the payment, and the message asks her to share nothing. Her statement also looks normal.",
        ["Neha's ₹1,499", "The shop she chose"], statement="normal"),
}


@guard.get("/demo-cases")
@limited(120, 60)
def demo_cases():
    keep = ("title", "who", "story", "sender", "text", "question", "options", "answer", "lesson", "trail")
    return jsonify([dict(id=key, **{k: case[k] for k in keep}) for key, case in CASES.items()])


@guard.get("/demo-cases/<case_id>")
@limited(120, 60)
def demo_case(case_id):
    """Run a demo case through the live checks, so the result shown is what the tools really say."""
    case = CASES.get(case_id)
    if not case:
        return jsonify(error="Case not found."), 404
    kind = case["statement"]
    return jsonify(check=assess(case["situations"], case["stage"], case["text"], case["payee"]),
                   situations=[SITUATIONS[k][0] for k in case["situations"]],
                   statement=review_statement(STATEMENTS[kind]()) if kind else None)
