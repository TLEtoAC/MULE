"""Practice simulation for the Bank and RBI screens. All banks, people and payments are invented.

Open without a staff login because it holds no real data and shares nothing with the AML desk.
Worlds live in memory only and the oldest is dropped when there are too many.
"""
import secrets
import threading
from collections import Counter, OrderedDict
from datetime import timedelta
from types import SimpleNamespace

from flask import Blueprint, jsonify, request

from simulation.world import BANKS, DAY, OUTSIDE, START, World

sim = Blueprint("sim", __name__, url_prefix="/sim")
MAX_WORLDS, MAX_TICKS, MAX_DAYS = 12, 60, 14
_worlds, _lock, _comparing = OrderedDict(), threading.Lock(), threading.Lock()


class Bad(Exception):
    def __init__(self, message, code=400):
        super().__init__(message)
        self.code = code


@sim.errorhandler(Bad)
def _bad(error):
    return jsonify(error=str(error)), error.code


def _body():
    body = request.get_json(silent=True)
    return body if isinstance(body, dict) else {}


def _seed(body):
    seed = body.get("seed", 1)
    if type(seed) is not int or not 0 <= seed < 10**6:
        raise Bad("Seed must be a whole number from 0 to 999999")
    return seed


def _open(world_id):
    with _lock:
        if world_id not in _worlds:
            raise Bad("This simulation has ended. Start a new one.", 404)
        _worlds.move_to_end(world_id)
        return _worlds[world_id]


# ── Views ─────────────────────────────────────────────────────────────────────

def _mask(world, account, bank):
    """A bank sees its own account numbers. Accounts at other banks show only the last four digits."""
    if account in OUTSIDE:
        return {"CASH": "Cash deposit", "ATM": "ATM withdrawal", "EXTERNAL": "Outside account", "EMPLOYER": "Employer"}[account]
    a = world.accounts[account]
    return account if a.bank == bank else f"••••{account[-4:]} · {BANKS[a.bank]}"


def _case(world, c):
    a, p = world.accounts[c["account"]], c["payment"]
    finished = c["status"] not in ("open", "held")
    return dict(
        id=c["id"], kind=c["kind"], status=c["status"], score=c["score"], pattern=c["pattern"], amount=c["amount"],
        direction=c["direction"], account=a.id, by=c["by"], note=c["note"], explanation=c["explanation"],
        reasons=[dict(points=n, text=t) for n, t in c["reasons"]], opened=world.clock(c["opened"]),
        minutes_left=max(0, c["due"] - world.now) if c["due"] and c["status"] == "open" else None,
        other=_mask(world, p.dst if c["direction"] == "out" else p.src, a.bank) if p else None,
        channel=p.channel if p else None,
        profile=dict(type=a.kind, opened_days=a.opened_days, income=a.income, balance=round(a.balance, 2),
                     held=round(a.held, 2), device_accounts=len(world.banks[a.bank].devices[a.device])),
        # The answer is revealed only once the officer has finished with the case.
        truth=("fraud" if c["real"] else "genuine") if finished else None)


def _stats(world, bank):
    s = world.by_bank[bank]
    here = [c for c in world.cases.values() if c["bank"] == bank]
    raised = s["good_cases"] + s["false_cases"]
    return dict(bank=bank, name=BANKS[bank], payments=int(s["payments"]), cases=int(s["cases"]),
                waiting=sum(c["status"] == "open" for c in here), warnings=int(s["warnings"]),
                stolen=s["stolen"], stopped=s["stopped"], expired=int(s["expired"]),
                held=round(sum(a.held for a in world.accounts.values() if a.bank == bank), 2),
                genuine_held=int(s["genuine_held"]), correct=round(s["good_cases"] / raised, 3) if raised else None)


def bank_view(world, bank):
    if bank not in BANKS:
        raise Bad("Unknown bank", 404)
    mine = [c for c in world.cases.values() if c["bank"] == bank]
    active = sorted((c for c in mine if c["status"] in ("open", "held")),
                    key=lambda c: (c["status"] != "open", c["due"] is None, c["due"] or 0, -c["score"]))
    closed = sorted((c for c in mine if c["status"] not in ("open", "held")), key=lambda c: -(c["closed"] or 0))
    feed = []
    for p in reversed(world.payments):
        ends = [world.accounts.get(x) for x in (p.src, p.dst)]
        if any(a and a.bank == bank for a in ends):
            own = ends[0] and ends[0].bank == bank
            feed.append(dict(id=p.id, time=world.clock(p.time), src=_mask(world, p.src, bank), dst=_mask(world, p.dst, bank),
                             amount=p.amount, channel=p.channel, status=p.status, score=p.score if own else 0))
            if len(feed) == 25:
                break
    return dict(stats=_stats(world, bank), active=[_case(world, c) for c in active[:30]],
                closed=[_case(world, c) for c in closed[:15]], feed=feed)


def cross_bank(world):
    """Chains and loops of large payments that no single bank can see in full."""
    from detection.aml import network_patterns
    since = world.now - 2 * DAY
    edges = [e._replace(time=START + timedelta(minutes=e.time)) for e in world.ledger
             if e.time >= since and e.amount >= 10_000 and e.src not in OUTSIDE and e.dst not in OUTSIDE]
    sent, received = {}, {}
    for e in edges:
        sent.setdefault(e.src, []).append(e)
        received.setdefault(e.dst, []).append(e)
    graph = SimpleNamespace(edges=edges, sent=sent, received=received)
    accounts = sorted(set(sent) | set(received))
    found = network_patterns(graph, accounts, world.shared, dict(link_hours=6, cycle_days=1, min_chain=3))
    rows = {}
    for key, label in (("circular_flow", "Circular flow"), ("layering", "Layering chain"), ("flagged_partners", "Linked to flagged")):
        for account, text in found[key].items():
            row = rows.setdefault(account, dict(token=world.token(account), bank=BANKS[world.accounts[account].bank],
                                                known=account in world.shared, patterns=[], reasons=[]))
            row["patterns"].append(label)
            row["reasons"].append(text)
    return sorted(rows.values(), key=lambda r: (-len(r["patterns"]), "Circular flow" not in r["patterns"], r["token"]))[:20]


def central_view(world):
    """What a supervisor could be given: totals per bank and masked accounts, never customer details."""
    def name(account):
        return dict(token=world.token(account), bank=BANKS[world.accounts[account].bank]) if account in world.accounts \
            else dict(token=_mask(world, account, None), bank=None)
    flows = Counter()
    for r in world.reports:
        before = world.accounts[r["victim"]].bank
        for row in r["trail"]:
            here = world.accounts[row["account"]].bank if row["account"] in world.accounts else "out"
            flows[before, here] += row["received"]
            before = here if here != "out" else before
    return dict(banks=[_stats(world, b) for b in BANKS], flagged=len(world.shared), patterns=cross_bank(world),
                flows=[dict(source=a, target=b, amount=round(v, 2)) for (a, b), v in flows.items()],
                reports=[dict(time=world.clock(r["time"]), victim=name(r["victim"]), lost=r["lost"], held=r["held"],
                              delay=r["time"] - r["paid"], trail=[{**name(t["account"]), "hop": t["hop"],
                              "received": t["received"], "held": t["held"]} for t in r["trail"]])
                         for r in world.reports[-10:][::-1]])


def _state(world_id, world, view):
    kind, _, bank = str(view or "bank:neel").partition(":")
    if kind not in ("bank", "rbi"):
        raise Bad("Unknown view")
    return jsonify(id=world_id, clock=world.clock(), seed=world.seed, sharing=world.sharing, autopilot=world.autopilot,
                   money=world.money(), finished=world.now >= MAX_DAYS * DAY,
                   waiting=[dict(id=c["id"], bank=c["bank"]) for c in world.waiting()],
                   banks=[dict(id=k, name=v) for k, v in BANKS.items()],
                   view=bank_view(world, bank) if kind == "bank" else central_view(world))


# ── Endpoints ─────────────────────────────────────────────────────────────────

@sim.post("/worlds")
def create():
    body = _body()
    world = World(_seed(body), sharing=body.get("sharing") is not False, autopilot=body.get("autopilot") is True)
    world_id = secrets.token_urlsafe(12)
    with _lock:
        while len(_worlds) >= MAX_WORLDS:
            _worlds.popitem(last=False)
        _worlds[world_id] = (world, threading.Lock())
    return _state(world_id, world, body.get("view")), 201


@sim.post("/worlds/<world_id>/step")
def step(world_id):
    body, ticks = _body(), _body().get("ticks", 1)
    if type(ticks) is not int or not 0 <= ticks <= MAX_TICKS:
        raise Bad(f"Move between 0 and {MAX_TICKS} ticks at a time")
    world, lock = _open(world_id)
    with lock:
        for key in ("sharing", "autopilot"):
            if type(body.get(key)) is bool:
                setattr(world, key, body[key])
        if world.now < MAX_DAYS * DAY:
            world.step(ticks, pause=body.get("pause") is True and not world.autopilot)
        return _state(world_id, world, body.get("view"))


@sim.post("/worlds/<world_id>/cases/<int:case_id>/<action>")
def decide(world_id, case_id, action):
    world, lock = _open(world_id)
    with lock:
        try:
            world.decide(case_id, action)
        except KeyError:
            raise Bad("Case not found", 404)
        except ValueError as error:
            raise Bad(str(error), 409)
        return _state(world_id, world, _body().get("view"))


@sim.post("/compare")
def compare():
    """Run the same planned scams three ways over several worlds. Autopilot stands in for the officers."""
    seed = _seed(_body())
    if not _comparing.acquire(blocking=False):
        raise Bad("A comparison is already running. Try again in a few seconds.", 429)
    try:
        rows = []
        for label, options in (("No detection", dict(detection=False)),
                               ("Each bank alone", dict(sharing=False, autopilot=True)),
                               ("Banks share warnings", dict(sharing=True, autopilot=True))):
            total, held, raised, right, payments = Counter(), 0, 0, 0, 0
            for n in range(5):
                world = World(seed + n, **options)
                world.step(DAY)  # two simulated days
                total.update(world.money())
                payments += int(world.totals["payments"])
                for s in world.by_bank.values():
                    held, right = held + int(s["genuine_held"]), right + int(s["good_cases"])
                    raised += int(s["good_cases"] + s["false_cases"])
            rows.append(dict(label=label, **{k: round(v, 2) for k, v in total.items()}, genuine_held=held, cases=raised,
                             correct=round(right / raised, 3) if raised else None, payments=payments))
        return jsonify(rows=rows, worlds=5, days=2)
    finally:
        _comparing.release()
