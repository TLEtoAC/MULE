import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd
from flask import Flask

from backend import holds
from backend.aml import _runs, aml
from backend.security import _save, accounts, issue, protect
from detection.aml import alerts, tier
from detection.temporal import TemporalGraph
from detection.tracing import trace


def events(rows):
    """Rows are (payer, payee, amount, time), written as the payer's statement."""
    return pd.DataFrame([dict(account_id=a, counterparty=b, direction="out", amount=float(x),
                              timestamp=pd.Timestamp(t)) for a, b, x, t in rows]).sort_values(
        "timestamp", kind="stable").reset_index(drop=True)


CHAIN = [("Victim", "M1", 100_000, "2026-12-01 10:00"), ("M1", "M2", 95_000, "2026-12-01 11:00"),
         ("M2", "M3", 60_000, "2026-12-01 12:00"), ("M2", "Shop", 20_000, "2026-12-01 13:00")]


def verdicts(scores):
    return pd.DataFrame(dict(risk_score=scores, bglr_pred={k: v >= .5 for k, v in scores.items()})).rename_axis("account_id")


class TraceTests(unittest.TestCase):
    def run_trace(self, rows, count=1, known=("Victim", "M1", "M2")):
        graph = TemporalGraph(events(rows))
        return trace(graph, "Victim", [e.event for e in graph.sent["Victim"][:count]], known)

    def test_every_rupee_is_accounted_for(self):
        result = self.run_trace(CHAIN)
        left = {a["account_id"]: a["remaining"] for a in result["accounts"]}
        self.assertEqual(left, {"M1": 5_000, "M2": 15_000, "M3": 60_000, "Shop": 20_000})
        self.assertEqual(result["in_bank"] + result["other_banks"] + result["returned"], result["lost"])

    def test_action_depends_on_bank(self):
        actions = {a["account_id"]: a["action"] for a in self.run_trace(CHAIN)["accounts"]}
        self.assertEqual(actions["M2"], "review_hold")
        self.assertEqual(actions["M3"], "refer_bank")

    def test_earlier_spending_is_not_traced(self):
        result = self.run_trace([("M1", "Shop", 50_000, "2026-11-30")] + CHAIN[:1])
        self.assertEqual([a["account_id"] for a in result["accounts"]], ["M1"])

    def test_refund_and_loop_conserve_money(self):
        result = self.run_trace(CHAIN[:2] + [("M2", "M1", 95_000, "2026-12-01 12:00"),
                                             ("M1", "Victim", 40_000, "2026-12-01 13:00")])
        self.assertEqual(result["returned"], 40_000)
        self.assertEqual(result["in_bank"], 60_000)

    def test_only_the_victims_payments_can_start_a_trace(self):
        graph = TemporalGraph(events(CHAIN))
        for chosen in ([], [graph.sent["M1"][0].event], [999]):
            with self.assertRaises(ValueError):
                trace(graph, "Victim", chosen)


class AlertTests(unittest.TestCase):
    def found(self, rows, scores):
        table = events(rows)
        return {a["account_id"]: a for a in alerts(table, TemporalGraph(table), verdicts(scores))}

    def test_layering_marks_relays_only(self):
        rows = [("A", "B", 50_000, "2026-01-01 10:00"), ("B", "C", 49_000, "2026-01-01 12:00"),
                ("C", "D", 48_000, "2026-01-01 15:00")]
        found = self.found(rows, dict(A=.1, B=.9, C=.1))
        self.assertNotIn("A", found)
        self.assertEqual((found["B"]["tier"], found["C"]["tier"]), ("high", "watch"))
        self.assertTrue(found["B"]["hold_review"])
        self.assertFalse(found["C"]["hold_review"])

    def test_circular_flow_needs_another_account(self):
        loop = [("A", "B", 50_000, "2026-01-01"), ("B", "C", 49_000, "2026-01-02"), ("C", "A", 48_000, "2026-01-03")]
        self.assertIn("circular_flow", self.found(loop, dict(A=.1))["A"]["patterns"])
        refund = [("A", "B", 50_000, "2026-01-01"), ("B", "A", 50_000, "2026-01-02")]
        self.assertEqual(self.found(refund, dict(A=.1)), {})

    def test_tiers(self):
        self.assertEqual([tier(True, ["x"]), tier(True, []), tier(False, ["x", "y"]), tier(False, ["x"]),
                          tier(False, [])], ["high", "medium", "medium", "watch", None])


class CalendarTests(unittest.TestCase):
    def test_working_days(self):
        # 12 December 2026 is a second Saturday. 19 December is a third Saturday, a working day.
        self.assertEqual(holds.add_working(date(2026, 12, 11), 1), date(2026, 12, 14))
        self.assertEqual(holds.add_working(date(2026, 12, 18), 1), date(2026, 12, 19))
        self.assertEqual(holds.five_years(date(2028, 2, 29)), date(2033, 3, 1))


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        root = Path(self.folder.name)
        events(CHAIN).to_csv(root / "in.csv", index=False)
        verdicts(dict(Victim=.1, M1=.9, M2=.8)).to_csv(root / "account_verdicts.csv")
        self.at = datetime(2026, 12, 7, 10, tzinfo=holds.IST)
        app = Flask(__name__)
        app.config.update(AML_DATA=root, AML_CLOCK=lambda: self.at,
                          RESOLVE_RUN=lambda run: (root / "in.csv", root) if run == "r" else None)
        protect(app)
        app.register_blueprint(aml)
        self.tokens = {}
        people = dict(a=("Ana", "analyst"), b=("Bo", "approver"), c=("Cy", "approver"))
        _save(root, {name: dict(role=role, password="unused", totp=None) for name, role in people.values()})
        for key, (name, _) in people.items():
            self.tokens[key] = {"Authorization": "Bearer " + issue(name, accounts(root)[name])}
        self.client = app.test_client()
        _runs.clear()

    def tearDown(self):
        self.folder.cleanup()

    def post(self, path, key="a", code=None, **body):
        response = self.client.post("/aml" + path, json=body, headers=self.tokens[key])
        if code:
            self.assertEqual(response.status_code, code, response.json)
        return response.json

    def propose(self, code=201, key="a", **changes):
        return self.post("/cases", key, code, **{**dict(
            run="r", account="M1", scope="amount", amount=5000, reason="Traced from a reported fraud payment",
            customerReason="A credit on 1 December is disputed as fraud"), **changes})

    def held(self):
        case = self.propose()["id"]
        self.post(f"/cases/{case}/approve", "b", 200, note="Agreed")
        self.post(f"/cases/{case}/place", "a", 200, note="CBS-1")
        return case

    def referred(self):
        case = self.held()
        self.post(f"/cases/{case}/notify", "a", 200, note="SMS sent")
        self.at += timedelta(days=8)
        self.post(f"/cases/{case}/refer", "b", 200, note="FIR reference 1")
        return case

    def test_sign_in_required(self):
        for path in ("/aml/runs/r/alerts", "/aml/cases"):
            self.assertEqual(self.client.get(path).status_code, 401)
            self.assertEqual(self.client.get(path, headers={"Authorization": "Bearer é"}).status_code, 401)

    def test_alerts_and_trace(self):
        got = self.client.get("/aml/runs/r/alerts", headers=self.tokens["a"]).json
        self.assertEqual(got["alerts"][0]["account_id"], "M1")
        paid = self.client.get("/aml/runs/r/payments?account=Victim", headers=self.tokens["a"]).json["payments"]
        result = self.post("/runs/r/trace", code=200, account="Victim", events=[paid[0]["event"]])
        self.assertEqual((result["in_bank"], result["other_banks"]), (20_000, 80_000))
        self.post("/runs/r/trace", code=400, account="Victim", events=["1"])
        self.post("/runs/missing/trace", code=404, account="Victim", events=[1])

    def test_proposal_rules(self):
        self.propose(400, account="M3")                                        # another bank's account
        self.propose(400, amount=0)
        self.propose(400, scope="account")                                     # reason too short for a full hold
        self.propose(400, customerReason="We filed an STR about this account")  # tipping off
        self.propose(201)
        self.propose(409)

    def test_second_senior_officer_must_approve(self):
        case = self.propose(key="b")["id"]
        self.post(f"/cases/{case}/approve", "a", 403, note="Agreed")
        self.post(f"/cases/{case}/approve", "b", 403, note="Agreed")
        self.post(f"/cases/{case}/place", "a", 409, note="CBS-1")
        self.post(f"/cases/{case}/approve", "c", 200, note="Agreed")

    def test_customer_gets_seven_days_before_referral(self):
        case = self.held()
        self.post(f"/cases/{case}/refer", "b", 409, note="Too early")
        self.post(f"/cases/{case}/notify", "a", 200, note="SMS sent")
        self.at += timedelta(days=7)
        self.post(f"/cases/{case}/refer", "b", 409, note="Still day seven")
        self.at += timedelta(days=1)
        self.post(f"/cases/{case}/refer", "b", 200, note="No reply")

    def test_reply_allows_early_decision_and_sets_deadline(self):
        case = self.held()
        self.post(f"/cases/{case}/notify", "a", 200, note="SMS sent")
        got = self.post(f"/cases/{case}/explain", "a", 200, note="Invoice supplied")
        self.assertEqual(got["tasks"][0]["due"], "2026-12-14")
        got = self.post(f"/cases/{case}/release", "b", 200, note="Genuine sale")
        self.assertEqual((got["status"], got["tasks"][0]["rule"][:5]), ("released", "68(3)"))

    def test_hold_lapses_on_day_31_only_after_due_diligence(self):
        case = self.referred()
        self.post(f"/cases/{case}/edd", "a", 200, note="Checked", outcome="satisfactory")
        def rules():
            got = self.client.get(f"/aml/cases/{case}", headers=self.tokens["a"]).json
            return " ".join(t["task"] for t in got["tasks"])
        self.at += timedelta(days=30)
        self.assertNotIn("remove the hold today", rules())
        self.at += timedelta(days=1)
        self.assertIn("remove the hold today", rules())
        self.post(f"/cases/{case}/edd", "a", 200, note="New facts", outcome="unsatisfactory")
        self.assertIn("Hold continues", rules())

    def test_direction_blocks_bank_release(self):
        case = self.held()
        self.post(f"/cases/{case}/direction", "b", 200, note="Police order 7", outcome="continue")
        self.post(f"/cases/{case}/release", "b", 409, note="Changed our mind")
        got = self.post(f"/cases/{case}/direction", "b", 200, note="Court order 9", outcome="release")
        self.assertEqual(got["status"], "released")

    def test_notice_and_str(self):
        case = self.held()
        self.post(f"/cases/{case}/str_filed", "a", 409, note="Batch 4")
        got = self.post(f"/cases/{case}/suspicion", "a", 200, note="Principal officer satisfied")
        self.assertEqual([t["due"] for t in got["tasks"] if "STR" in t["task"]], ["2026-12-16"])
        self.assertIsNone(holds.TIPPING_OFF.search(got["notice"]))
        self.assertIn("7 calendar days", got["notice"])
        self.assertEqual(got["retain_until"], "2031-12-07")

    def test_audit_cannot_be_changed(self):
        import sqlite3
        case = self.held()
        got = self.client.get(f"/aml/cases/{case}", headers=self.tokens["a"]).json
        self.assertEqual([a["action"] for a in got["audit"]], ["propose", "approve", "place"])
        connection = sqlite3.connect(Path(self.folder.name) / "aml.db")
        for statement in ("delete from audit", "update audit set staff = 'x'"):
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(statement)
        connection.close()


if __name__ == "__main__":
    unittest.main()
