import json
import unittest

from flask import Flask

from backend import simulation
from backend.security import protect
from simulation import engine
from simulation.world import DAY, World


def balanced(world):
    m = world.money()
    return abs(m["stolen"] - m["stopped"] - m["held"] - m["taken"] - m["moving"]) < 1


def until_case(world, kind, status="open"):
    for _ in range(2000):
        found = next((c for c in world.cases.values() if c["kind"] == kind and c["status"] == status), None)
        if found:
            return found
        world.step()
    raise AssertionError(f"no {kind} case")


class WorldTests(unittest.TestCase):
    def test_stolen_money_is_always_accounted_for(self):
        for seed in range(3):
            for options in (dict(detection=False), dict(), dict(autopilot=True), dict(autopilot=True, sharing=False)):
                world = World(seed, **options)
                for _ in range(6):
                    world.step(DAY // 6)
                    self.assertTrue(balanced(world), (seed, options, world.money()))

    def test_no_account_is_overdrawn(self):
        world = World(2, autopilot=True)
        world.step(DAY)
        self.assertGreaterEqual(min(a.available for a in world.accounts.values()), -0.01)

    def test_same_seed_repeats(self):
        runs = [World(4, autopilot=True) for _ in range(2)]
        for w in runs:
            w.step(400)
        self.assertEqual(runs[0].money(), runs[1].money())

    def test_rules_never_see_the_answer(self):
        world = World(1)
        world.step(300)
        def scores():
            return [engine.profile_signals(a, world.banks[a.bank], world.now) for a in world.accounts.values()]
        before = scores()
        for a in world.accounts.values():
            a.role, a.stolen = "genuine", 0
        self.assertEqual(before, scores())
        with open(engine.__file__, encoding="utf-8") as f:
            code = f.read().split('"""', 2)[2]
        for secret in (".role", ".stolen", ".scam"):
            self.assertNotIn(secret, code)

    def test_banks_alone_learn_nothing_about_other_banks(self):
        world = World(1, sharing=False)
        payer = next(a for a in world.accounts.values() if a.bank == "neel")
        payee = next(a for a in world.accounts.values() if a.bank == "tara")
        world._flag(payee)
        payment = type("P", (), dict(dst=payee.id, amount=50_000))
        self.assertIsNone(world._payee_risk(payment, payer))
        world.sharing = True
        self.assertEqual(world._payee_risk(payment, payer)[0], 40)

    def test_detection_reduces_losses(self):
        def taken(**options):
            total = 0
            for seed in range(3):
                world = World(seed, **options)
                world.step(DAY)
                total += world.money()["taken"]
            return total
        self.assertLess(taken(autopilot=True), .5 * taken(detection=False))


class CaseTests(unittest.TestCase):
    def test_hold_needs_an_explanation_before_it_ends(self):
        world = World(1)
        case = until_case(world, "mule")
        world.decide(case["id"], "hold")
        self.assertIn(case["id"], world.accounts[case["account"]].holds)
        with self.assertRaises(ValueError):
            world.decide(case["id"], "refer")
        world.decide(case["id"], "ask")
        world.decide(case["id"], "release")
        self.assertNotIn(case["id"], world.accounts[case["account"]].holds)
        with self.assertRaises(ValueError):
            world.decide(case["id"], "hold")

    def test_ignored_cases_expire_and_pay(self):
        world = World(1)
        case = until_case(world, "mule")
        world.step(31)
        self.assertEqual(case["status"], "expired")
        self.assertEqual(case["payment"].status, "paid")

    def test_pause_leaves_the_full_time_to_decide(self):
        world = World(1)
        for _ in range(20):
            world.step(60, pause=True)
            if world.waiting():
                break
        self.assertEqual([c["due"] - world.now for c in world.waiting()], [60] * len(world.waiting()))
        self.assertTrue(world.waiting())

    def test_wrong_action_is_refused(self):
        world = World(1)
        with self.assertRaises(ValueError):
            world.decide(until_case(world, "aml")["id"], "hold")
        with self.assertRaises(KeyError):
            world.decide(-1, "hold")


class ApiTests(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        protect(app)
        app.register_blueprint(simulation.sim)
        simulation._worlds.clear()
        self.client = app.test_client()

    def post(self, path, code=200, **body):
        response = self.client.post("/sim" + path, json=body)
        self.assertEqual(response.status_code, code, response.json)
        return response.json

    def test_bank_sees_own_accounts_only_and_no_answers(self):
        world = self.post("/worlds", 201, seed=1)
        for _ in range(12):
            state = self.post(f"/worlds/{world['id']}/step", ticks=60, view="bank:neel")
        inside = simulation._worlds[world["id"]][0]
        others = [a.id for a in inside.accounts.values() if a.bank != "neel"]
        text = json.dumps(state)
        self.assertFalse([a for a in others if a in text])
        for case in state["view"]["active"]:
            self.assertIsNone(case["truth"])
        self.assertTrue(any(c["truth"] for c in state["view"]["closed"]))

    def test_rbi_view_hides_account_numbers(self):
        world = self.post("/worlds", 201, seed=1, autopilot=True)
        for _ in range(12):
            state = self.post(f"/worlds/{world['id']}/step", ticks=60, view="rbi")
        inside = simulation._worlds[world["id"]][0]
        text = json.dumps(state)
        self.assertFalse([a for a in inside.accounts if a in text])
        self.assertTrue(state["view"]["reports"])
        self.assertEqual(len(state["view"]["banks"]), 4)

    def test_bad_requests(self):
        self.post("/worlds", 400, seed="x")
        self.post("/worlds/none/step", 404)
        world = self.post("/worlds", 201)["id"]
        self.post(f"/worlds/{world}/step", 400, ticks=10_000)
        self.post(f"/worlds/{world}/step", 404, ticks=0, view="bank:nope")
        self.post(f"/worlds/{world}/step", 400, ticks=0, view="other")
        self.post(f"/worlds/{world}/cases/999/hold", 404)

    def test_old_worlds_are_dropped(self):
        ids = [self.post("/worlds", 201, seed=n)["id"] for n in range(simulation.MAX_WORLDS + 1)]
        self.assertEqual(len(simulation._worlds), simulation.MAX_WORLDS)
        self.post(f"/worlds/{ids[0]}/step", 404)

    def test_compare(self):
        rows = self.post("/compare", seed=1)["rows"]
        self.assertGreater(rows[0]["taken"], rows[2]["taken"])


if __name__ == "__main__":
    unittest.main()
