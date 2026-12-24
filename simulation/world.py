"""Four invented banks with customers, live payments, fraud and a mock core-banking ledger.

Time moves only when ``step`` is called. Money is conserved: every rupee stolen is stopped, held,
taken out or still in an account. ``Account.role`` is the hidden truth, used to drive behaviour and
to mark decisions afterwards.
"""
import hashlib
import heapq
import random
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from types import SimpleNamespace

from detection.temporal import Transfer
from detection.tracing import trace
from simulation import engine

START = datetime(2027, 7, 1, 8)
TICK, DAY = 2, 1440
REVIEW_MINUTES = 60
BANKS = {"neel": "Neel Bank", "kesar": "Kesar Bank", "tara": "Tara Bank", "megh": "Megh Bank"}
CUSTOMERS = 300
KINDS = {"salaried": (.45, 25_000, 120_000), "student": (.2, 3_000, 12_000), "retired": (.12, 15_000, 50_000),
         "shop": (.15, 40_000, 250_000), "business": (.08, 300_000, 1_200_000)}
OUTSIDE = ("CASH", "ATM", "EXTERNAL", "EMPLOYER")


@dataclass(eq=False)
class Account:
    id: str
    bank: str
    kind: str
    income: float
    balance: float
    opened_days: int
    device: str
    role: str = "genuine"  # hidden truth: genuine, mule, structuring or circular
    last_active: int = 0
    payees: set = field(default_factory=set)
    credits: deque = field(default_factory=lambda: deque(maxlen=60))
    debits: deque = field(default_factory=lambda: deque(maxlen=60))
    holds: dict = field(default_factory=dict)
    confirmed: set = field(default_factory=set)
    stolen: float = 0.0

    @property
    def usual(self):
        return max(5_000, .3 * self.income)

    @property
    def available(self):
        return self.balance - sum(self.holds.values())

    @property
    def held(self):
        return sum(v for k, v in self.holds.items() if k in self.confirmed)


@dataclass(eq=False)
class Payment:
    id: int
    time: int
    src: str
    dst: str
    amount: float
    channel: str
    scam: bool = False
    hop: int = 1
    status: str = "paid"
    score: int = 0


class Bank:
    def __init__(self, world, key):
        self.world, self.key, self.devices, self.own = world, key, defaultdict(set), set()

    def registry(self):
        return self.world.shared if self.world.sharing else self.own


class World:
    def __init__(self, seed=1, detection=True, sharing=True, autopilot=False):
        self.seed, self.detection, self.sharing, self.autopilot = seed, detection, sharing, autopilot
        self.traffic, self.crime, self.escape, self.reaction = (random.Random(f"{seed}:{n}") for n in "tcer")
        self.now, self._serial, self._queue = 0, 0, []
        self.accounts, self.shared, self.cases, self.reports = {}, set(), {}, []
        self.payments, self.ledger = deque(maxlen=3000), []
        self.totals = defaultdict(float)
        self.by_bank = {b: defaultdict(float) for b in BANKS}
        self.banks = {b: Bank(self, b) for b in BANKS}
        self._people()
        self._plan_crime(0)

    # ── Set-up ────────────────────────────────────────────────────────────────

    def _people(self):
        rng = random.Random(f"{self.seed}:people")
        for b, key in enumerate(BANKS):
            for i in range(CUSTOMERS):
                kind = rng.choices(list(KINDS), [k[0] for k in KINDS.values()])[0]
                income = round(rng.uniform(*KINDS[kind][1:]), -2)
                number = f"{b + 1}{i:03d}{rng.randrange(10**6):06d}"
                self.accounts[number] = Account(number, key, kind, income, round(income * rng.uniform(.5, 4)),
                                                rng.randint(1, 29) if rng.random() < .04 else rng.randint(30, 4000),
                                                f"phone-{number}")
        everyone = list(self.accounts.values())
        self.shops = [a.id for a in everyone if a.kind in ("shop", "business")]
        people = [a for a in everyone if a.kind not in ("shop", "business")]
        self.people = [a.id for a in people]
        for a in everyone:
            a.payees = {c.id for c in rng.sample(people, 6)} | set(rng.sample(self.shops, 8))
        # Some families share one phone, so a shared phone alone proves nothing.
        for _ in range(12):
            family = rng.sample([a for a in people if a.bank == rng.choice(list(BANKS))], 3)
            for a in family:
                a.device = family[0].device
        mules = rng.sample([a for a in people if a.kind != "retired"], 16)
        for n, a in enumerate(mules):
            a.role = "mule"
            if n < 9:  # opened for crime: new, run from a shared phone
                a.opened_days, a.device, a.balance = rng.randint(2, 25), f"farm-{a.bank}-{n % 2}", rng.randint(200, 3000)
            elif n < 11:
                a.last_active = -120 * DAY  # sleeper
            # The rest are ordinary people paid to lend their account. They are the hardest to spot.
        self.mules = [a.id for a in mules]
        firms = [a for a in everyone if a.kind == "business"]
        self.structurers = [a.id for a in rng.sample(firms, 3)]
        rest = [a for a in firms if a.id not in self.structurers]
        self.ring = []
        for key in rng.sample(list(BANKS), 3):
            self.ring.append(rng.choice([a for a in rest if a.bank == key]).id)
        for i in self.structurers:
            self.accounts[i].role = "structuring"
        for i in self.ring:
            self.accounts[i].role = "circular"
            self.accounts[i].balance = max(self.accounts[i].balance, 900_000)
        for a in everyone:
            self.banks[a.bank].devices[a.device].add(a.id)

    def _at(self, when, action, *args):
        self._serial += 1
        heapq.heappush(self._queue, (int(when), self._serial, action, args))

    def _plan_crime(self, start):
        rng = self.crime
        for _ in range(10):
            # Decide everything about a scam now, so runs with other settings face the same ones.
            plan = (rng.choice(self.people), rng.choice(self.mules), rng.uniform(.4, .9), rng.choice(("UPI", "IMPS")),
                    rng.random() < .7, rng.randint(20, 180))
            self._at(start + rng.randint(10, 1000), self._scam, *plan)
        for i in self.structurers:
            when = start + rng.randint(30, 300)
            for _ in range(rng.randint(3, 5)):
                self._at(when, self._deposit, i, rng.randint(45_500, 49_900))
                when += rng.randint(60, 180)
        amount, when = rng.randint(200_000, 500_000), start + rng.randint(60, 400)
        for n in range(3):
            self._at(when, self._send, self.ring[n], self.ring[(n + 1) % 3], amount, "RTGS")
            when, amount = when + rng.randint(30, 120), round(amount * .99)
        self._at(start + DAY, self._plan_crime, start + DAY)

    # ── Time ──────────────────────────────────────────────────────────────────

    def waiting(self):
        return [c for c in self.cases.values() if c["status"] == "open" and c["due"]]

    def step(self, ticks=1, pause=False):
        """Move time on. With ``pause``, stop as soon as a new payment needs an officer."""
        before = {c["id"] for c in self.waiting()}
        for _ in range(ticks):
            if pause and any(c["id"] not in before for c in self.waiting()):
                break
            self.now += TICK
            while self._queue and self._queue[0][0] <= self.now:
                _, _, action, args = heapq.heappop(self._queue)
                action(*args)
            self._everyday()
            for case in self.waiting():
                if self.autopilot and self.now - case["opened"] >= 6:
                    strong = case["score"] >= 70
                    self.decide(case["id"], ("stop" if case["kind"] == "protect" else "hold") if strong else "allow", "Autopilot")
                elif self.now >= case["due"]:
                    self._let_through(case, "expired", "No decision in time")

    def _everyday(self):
        rng, hour = self.traffic, (START.hour + self.now // 60) % 24
        expected = len(self.accounts) * 1.6 * TICK / DAY * (1.5 if 8 <= hour < 22 else .15)
        count = int(expected) + (rng.random() < expected % 1)
        for _ in range(count):
            a = self.accounts[rng.choice(self.people if rng.random() < .85 else self.shops)]
            pick, small = rng.random(), min(a.income, 60_000)
            if pick < .60:
                self._send(a.id, rng.choice(self.shops), rng.randint(20, 3000), rng.choice(("UPI", "UPI", "UPI", "CARD")))
            elif pick < .82:
                self._send(a.id, rng.choice(sorted(a.payees)), rng.randint(200, max(300, int(small * .25))), "UPI")
            elif pick < .89:
                self._send(a.id, rng.choice(self.people), rng.randint(300, max(500, int(small * .3))), "UPI")
            elif pick < .92:  # rent, fees or a hospital bill
                top = int(min(150_000, a.balance * .8))
                if top > 15_000:
                    payee = rng.choice(self.shops) if rng.random() < .4 else rng.choice(sorted(a.payees))
                    self._send(a.id, payee, rng.randint(15_000, top), rng.choice(("UPI", "IMPS", "NEFT")))
            elif pick < .935:  # family sends money for a bill that is paid soon after
                helper = self.accounts[rng.choice(self.people)]
                amount = rng.randint(20_000, 80_000)
                if helper.available > amount:
                    self._send(helper.id, a.id, amount, "IMPS")
                    self._at(self.now + rng.randint(10, 90), self._send, a.id, rng.choice(self.shops), round(amount * .97), "UPI")
            elif pick < .955 and a.kind == "salaried":
                self._send("EMPLOYER", a.id, a.income, "NEFT")
            elif pick < .965:
                self._deposit(rng.choice(self.shops), rng.randint(5_000, 70_000))
            else:
                self._send(a.id, "ATM", rng.randint(5, 100) * 100, "ATM")

    # ── Crime behaviour ───────────────────────────────────────────────────────

    def _scam(self, victim, mule, share, channel, reports, delay):
        victim = self.accounts[victim]
        amount = round(min(victim.available * share, 400_000), -2)
        if victim.role == "genuine" and amount >= 15_000:
            payment = self._send(victim.id, mule, amount, channel, scam=True)
            if payment and reports:
                self._at(self.now + delay, self._report, payment)

    def _forward(self, mule, hop, tries=0):
        """Mules move stolen money on quickly, split it across banks and take it out."""
        rng, a = self.escape, self.accounts[mule]
        amount = min(a.stolen, a.available)
        if amount < 500:
            if a.stolen > 500 and tries < 6:
                self._at(self.now + 25, self._forward, mule, hop, tries + 1)
            return
        if hop >= 3 or rng.random() < .25:
            for n in range(3):
                part = min(40_000, amount)
                if part >= 500:
                    self._at(self.now + 4 * n, self._send, mule, "ATM", round(part, 2), "ATM")
                amount -= part
            if amount >= 500:
                self._at(self.now + 14, self._send, mule, "EXTERNAL", round(amount, 2), "IMPS")
        else:
            parts = rng.randint(1, 3)
            for n, other in enumerate(rng.sample([m for m in self.mules if m != mule], parts)):
                self._at(self.now + 3 * n, self._send, mule, other, round(amount * .98 / parts, 2), rng.choice(("UPI", "IMPS")), False, hop + 1)
        if tries < 6:
            self._at(self.now + 60, self._forward, mule, hop, tries + 1)

    def _deposit(self, account, amount):
        self._send("CASH", account, amount, "CASH")

    # ── Payments and mock core banking ────────────────────────────────────────

    def _send(self, src, dst, amount, channel, scam=False, hop=1):
        if src == dst or amount <= 0:
            return None
        payer = self.accounts.get(src)
        self._serial += 1
        p = Payment(self._serial, self.now, src, dst, float(amount), channel, scam, hop)
        if payer and payer.available < p.amount:
            p.status = "declined"
            self.payments.append(p)
            return None
        self.payments.append(p)
        self._count(p, "payments")
        if scam:
            self.totals["stolen"] += p.amount
            self.by_bank[payer.bank]["stolen"] += p.amount
        if payer and self.detection:
            p.score, reasons, kind = engine.score_out(p, payer, self.banks[payer.bank], self.now, self._payee_risk(p, payer))
            if p.score >= engine.REVIEW:
                self._open(p, payer, kind, reasons, "out")
                return p
            if p.score >= engine.WARN and kind == "protect":
                self._count(p, "warnings")
                if self.reaction.random() < (.3 if scam else .04):
                    self._cancel(p)
                    return p
        self._settle(p)
        return p

    def _payee_risk(self, p, payer):
        """What the payer's bank can learn about the payee. Other banks answer only when sharing is on."""
        payee = self.accounts.get(p.dst)
        if not payee or (payee.bank != payer.bank and not self.sharing):
            return None
        bank = self.banks[payee.bank]
        if payee.id in bank.registry():
            return 40, "Payee was already held or named in a fraud report"
        if sum(x for x, _ in engine.profile_signals(payee, bank, self.now, p.amount)) >= 45:
            return 30, "Payee's bank rates the account as high risk"
        return None

    def _settle(self, p):
        payer, payee = self.accounts.get(p.src), self.accounts.get(p.dst)
        p.status, p.time = "paid", self.now
        stolen = p.amount if p.scam else 0.0
        if payer:
            if not p.scam:  # stolen money is treated as first out
                stolen = min(payer.stolen, p.amount)
                payer.stolen -= stolen
            payer.balance -= p.amount
            payer.debits.append((self.now, p.amount, p.dst))
            payer.payees.add(p.dst)
            payer.last_active = self.now
        self.ledger.append(Transfer(self.now, p.src, p.dst, p.amount, p.id))
        if not payee:
            self.totals["taken"] += stolen
            return
        known = p.src in payee.payees or p.src in OUTSIDE or any(r[2] == p.src for r in payee.credits)
        if self.detection:
            score, reasons = engine.score_in(p, payee, self.banks[payee.bank], self.now, known)
        payee.balance += p.amount
        payee.stolen += stolen
        payee.credits.append((self.now, p.amount, p.src))
        payee.last_active = self.now
        if stolen > 0 and payee.role == "mule":
            self._at(self.now + self.escape.randint(3, 25), self._forward, payee.id, p.hop)
        if self.detection:
            if score >= engine.REVIEW:
                p.score = max(p.score, score)
                self._open(p, payee, "mule", reasons, "in", score)
            for account in filter(None, (payer, payee)):
                for pattern, why in engine.aml_patterns(account, self.now):
                    self._open_aml(account, pattern, why)

    def _cancel(self, p):
        p.status = "stopped"
        if p.scam:
            self.totals["stopped"] += p.amount
            self.by_bank[self.accounts[p.src].bank]["stopped"] += p.amount
        else:
            self._count(p, "genuine_cancelled")

    def _count(self, p, key):
        for bank in {self.accounts[x].bank for x in (p.src, p.dst) if x in self.accounts}:
            self.by_bank[bank][key] += 1
        self.totals[key] += 1

    # ── Cases ─────────────────────────────────────────────────────────────────

    def _case(self, account, **values):
        self._serial += 1
        case = dict(id=self._serial, bank=account.bank, account=account.id, opened=self.now, status="open",
                    due=None, payment=None, direction=None, amount=0, explanation=None, by=None, note=None,
                    pattern=None, closed=None, **{k: v for k, v in values.items() if k in ("kind", "score", "reasons")})
        case.update(values)
        self.cases[case["id"]] = case
        self.by_bank[account.bank]["cases"] += 1
        return case

    def _open(self, p, account, kind, reasons, direction, score=None):
        case = self._case(account, kind=kind, score=score or p.score, reasons=reasons, amount=p.amount, payment=p,
                          direction=direction, due=self.now + REVIEW_MINUTES,
                          real=p.scam if kind == "protect" else account.role == "mule")
        account.holds[case["id"]] = p.amount if direction == "out" else min(p.amount, max(0, account.available))
        if direction == "out":
            p.status = "review"
        self.by_bank[account.bank]["good_cases" if case["real"] else "false_cases"] += 1

    def _open_aml(self, account, pattern, reasons):
        if any(c["account"] == account.id and c["pattern"] == pattern and c["opened"] > self.now - 3 * DAY
               for c in self.cases.values()):
            return
        case = self._case(account, kind="aml", score=60, reasons=reasons, pattern=pattern, real=account.role == pattern)
        self.by_bank[account.bank]["good_cases" if case["real"] else "false_cases"] += 1

    def _flag(self, account):
        self.shared.add(account.id)
        self.banks[account.bank].own.add(account.id)

    def _let_through(self, case, status, by):
        self.accounts[case["account"]].holds.pop(case["id"], None)
        case.update(status=status, by=by, closed=self.now)
        if status == "expired":
            self.by_bank[case["bank"]]["expired"] += 1
        if case["direction"] == "out":
            self._settle(case["payment"])

    def decide(self, case_id, action, by="Officer"):
        case = self.cases.get(case_id)
        if not case:
            raise KeyError("Case not found")
        account, key = self.accounts[case["account"]], (case["kind"], case["status"], action)
        if key in (("protect", "open", "allow"), ("mule", "open", "allow")):
            self._let_through(case, "allowed", by)
        elif key == ("protect", "open", "stop"):
            account.holds.pop(case_id, None)
            p = case["payment"]
            self._cancel(p)
            case.update(status="stopped", by=by, closed=self.now, note=(
                "Customer confirmed on a call-back that this was a scam" if p.scam else "Customer said the payment was genuine"))
            if p.scam:
                self._flag(self.accounts[p.dst])
        elif key == ("mule", "open", "hold"):
            account.confirmed.add(case_id)
            if case["direction"] == "out":
                case["payment"].status = "held"
                if case["payment"].scam:  # a victim mistaken for a mule: the money never left them
                    self.totals["stopped"] += case["amount"]
                    self.by_bank[case["bank"]]["stopped"] += case["amount"]
            self._flag(account)
            case.update(status="held", by=by)
            if not case["real"]:
                self.by_bank[case["bank"]]["genuine_held"] += 1
            if by == "Autopilot":
                self._at(self.now + 60, self._autopilot_follow_up, case_id)
        elif key == ("mule", "held", "ask"):
            if case["explanation"]:
                raise ValueError("The customer was already asked")
            case["explanation"] = ("No reply in 7 days" if case["real"] else
                                   "Customer sent bills and proof of who paid them")
        elif key in (("mule", "held", "release"), ("mule", "held", "refer")):
            if not case["explanation"]:
                raise ValueError("Ask the customer for an explanation first")
            if action == "release":
                account.holds.pop(case_id, None)
                account.confirmed.discard(case_id)
                if not account.confirmed:
                    self.shared.discard(account.id)
                    self.banks[account.bank].own.discard(account.id)
            case.update(status="released" if action == "release" else "referred", closed=self.now)
        elif key in (("aml", "open", "str"), ("aml", "open", "dismiss")):
            case.update(status="str" if action == "str" else "dismissed", by=by, closed=self.now)
        else:
            raise ValueError(f"Not possible while the case is {case['status']}")
        return case

    def _autopilot_follow_up(self, case_id):
        if self.cases[case_id]["status"] == "held" and not self.cases[case_id]["explanation"]:
            self.decide(case_id, "ask")
            self.decide(case_id, "refer" if self.cases[case_id]["real"] else "release")

    def _report(self, p):
        """The victim calls 1930. Banks along the trail hold only the disputed amount still there."""
        if p.status != "paid":
            return
        edges = [e for e in self.ledger if e.event >= p.id and e.time >= p.time]
        first = next(e for e in edges if e.event == p.id)
        edges = edges[edges.index(first):]
        found = trace(SimpleNamespace(edges=edges, sent={p.src: [first]}), p.src, [p.id], self.accounts)
        held, trail = 0.0, []
        for row in found["accounts"]:
            account = self.accounts.get(row["account_id"])
            lien = round(min(row["remaining"], max(0, account.available)), 2) if account else 0
            if lien >= 100:
                self._serial += 1
                account.holds[f"1930-{self._serial}"] = lien
                account.confirmed.add(f"1930-{self._serial}")
                held += lien
            if account and row["received"] >= 10_000:
                self._flag(account)
            trail.append(dict(account=row["account_id"], hop=row["hop"], received=row["received"], held=lien))
        self.reports.append(dict(time=self.now, victim=p.src, lost=p.amount, held=round(held, 2), paid=p.time,
                                 trail=sorted(trail, key=lambda r: r["hop"])[:20]))

    # ── Results ───────────────────────────────────────────────────────────────

    def money(self):
        """Where all stolen money is now. The parts always add up to ``stolen``."""
        held = sum(min(a.stolen, a.held) for a in self.accounts.values())
        pending = sum(c["amount"] for c in self.cases.values()
                      if c["status"] == "open" and c["direction"] == "out" and c["payment"].scam)
        moving = sum(a.stolen for a in self.accounts.values()) - held + pending
        t = self.totals
        return {k: round(v, 2) for k, v in dict(stolen=t["stolen"], stopped=t["stopped"], held=held,
                                               taken=t["taken"], moving=moving).items()}

    def token(self, account):
        return "T-" + hashlib.sha256(f"{self.seed}:{account}".encode()).hexdigest()[:8].upper()

    def clock(self, minutes=None):
        return (START + timedelta(minutes=self.now if minutes is None else minutes)).isoformat()
