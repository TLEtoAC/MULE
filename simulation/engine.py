"""Real-time scoring rules a bank could run on its own customers' payments.

Rules see only what a bank would know: account age, declared income, device, balance, past payees
and recent credits. The simulator's hidden truth (``Account.role``) is never read here. Points and
cut-offs are design choices for the simulation, not RBI rules.
"""
REVIEW, WARN = 60, 35
WINDOW, DAY = 120, 1440  # minutes
CASH_LIMIT, NEAR = 50_000, 45_000


def _recent(rows, now, minutes):
    return [r for r in rows if now - r[0] <= minutes]


def profile_signals(account, bank, now, incoming=0):
    """Signals about the account itself, valid for money in and money out."""
    found = []
    if account.opened_days < 30:
        found.append((20, f"Account opened {account.opened_days} days ago"))
    shared = len(bank.devices[account.device])
    if shared >= 3:
        found.append((25, f"Same phone is used by {shared} accounts"))
    credits = sum(r[1] for r in _recent(account.credits, now, DAY)) + incoming
    if credits >= 20_000 and credits > 1.2 * account.income:
        found.append((20, f"₹{credits:,.0f} received in a day, against a declared ₹{account.income:,.0f} a month"))
    if now - account.last_active > 90 * DAY:
        found.append((15, "Account was unused for over 90 days"))
    return found


def score_out(payment, account, bank, now, payee_risk):
    """Score a payment leaving ``account``. Returns points, reasons and who looks at risk."""
    mule, payer = profile_signals(account, bank, now), []
    credits = sum(r[1] for r in _recent(account.credits, now, WINDOW))
    if credits >= 20_000:
        share = (payment.amount + sum(r[1] for r in _recent(account.debits, now, WINDOW))) / credits
        if share >= .4:
            mule.append((35 if share >= .8 else 25,
                         f"Sends on {min(share, 1):.0%} of money received in the last 2 hours"))
    if payment.amount >= 10_000 and account.balance - payment.amount < .05 * account.balance:
        mule.append((10, "Leaves the account almost empty"))
    if account.id in bank.registry():
        mule.append((30, "Account was already held or named in a fraud report"))
    if payment.dst not in account.payees and payment.channel != "ATM":
        payer.append((10, "First payment to this payee"))
        if payment.amount >= 25_000 and payment.amount > account.usual:
            payer.append((25, f"Far above this customer's usual ₹{account.usual:,.0f}"))
    if payee_risk:
        payer.append(payee_risk)
        mule.append(payee_risk)
    # Two separate questions: is this account a mule, or is this customer being cheated? Adding them
    # together would count one ordinary behaviour twice.
    totals = {kind: sum(points for points, _ in found) for kind, found in (("mule", mule), ("protect", payer))}
    kind = max(totals, key=totals.get)
    return min(100, totals[kind]), mule if kind == "mule" else payer, kind


def score_in(payment, account, bank, now, known_sender):
    """Score a credit of at least ₹20,000 arriving in ``account``."""
    if payment.amount < 20_000:
        return 0, []
    found = profile_signals(account, bank, now, payment.amount)
    if not known_sender:
        found.append((10, "Large first payment from this sender"))
    if account.id in bank.registry():
        found.append((30, "Account was already held or named in a fraud report"))
    return min(100, sum(p for p, _ in found)), found


def aml_patterns(account, now):
    """Patterns for later investigation and a possible STR. They never pause a payment."""
    cash = [r for r in _recent(account.credits, now, 3 * DAY) if r[2] == "CASH" and NEAR <= r[1] < CASH_LIMIT]
    if len(cash) >= 3:
        yield "structuring", [(60, f"{len(cash)} cash deposits just under ₹{CASH_LIMIT:,} in 3 days")]
    for sent, amount, payee in _recent(account.debits, now, DAY):
        back = next((r for r in account.credits if amount >= 100_000 and r[0] > sent and r[2] != payee
                     and abs(r[1] - amount) <= .04 * amount), None)
        if back:
            yield "circular", [(60, f"₹{amount:,.0f} sent out, then ₹{back[1]:,.0f} came back from a different party")]
            return
