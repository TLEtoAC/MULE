import io
import sqlite3
import tempfile
import unittest
from pathlib import Path

from flask import Flask

from backend.consumer import name_check, parse_identifier, public, redact


class HelperTests(unittest.TestCase):
    def test_identifiers(self):
        self.assertEqual(parse_identifier("Rahul.K@okaxis"), ("upi", "rahul.k@okaxis"))
        self.assertEqual(parse_identifier("+91 98765 43210"), ("phone", "9876543210"))
        self.assertEqual(parse_identifier("123456789012"), ("account", "123456789012"))
        self.assertEqual(parse_identifier("https://Bit.ly/x")[0], "link")
        self.assertEqual(parse_identifier("hello"), (None, None))

    def test_redaction(self):
        text = redact("Call me on 98765 43210 or mail a@b.com")
        self.assertNotIn("98765", text)
        self.assertNotIn("a@b.com", text)

    def test_names(self):
        self.assertEqual(name_check("Rahul Kumar", "RAHUL KUMAR")["result"], "match")
        self.assertEqual(name_check("Electricity Board", "Rahul Kumar")["result"], "mismatch")
        self.assertEqual(name_check("Rahul Kumar", "Rahul K")["result"], "partial")


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        app = Flask(__name__)
        app.config.update(CONSUMER_DATA=self.folder.name, CONSUMER_HASH_KEY="test", CONSUMER_RATE_LIMIT=False)
        app.register_blueprint(public)
        self.client = app.test_client()

    def tearDown(self):
        self.folder.cleanup()

    def report(self, **extra):
        body = {**dict(identifier="scam@ybl", category="job", consent=True, description="Paid 5000"), **extra}
        return self.client.post("/public/reports", json=body)

    def test_report_needs_consent(self):
        self.assertEqual(self.report(consent=False).status_code, 400)

    def test_lookup_counts_reports_and_never_says_safe(self):
        self.assertEqual(self.client.post("/public/check-payee", json=dict(identifier="scam@ybl")).json["level"],
                         "no_reports")
        for _ in range(3):
            self.assertEqual(self.report().status_code, 201)
        result = self.client.post("/public/check-payee", json=dict(identifier="SCAM@ybl")).json
        self.assertEqual((result["level"], result["reports"]), ("caution", 3))
        self.assertGreater(result["coolingOffSeconds"], 0)

    def test_identifiers_are_hashed_and_reports_erasable(self):
        created = self.report().json
        connection = sqlite3.connect(Path(self.folder.name) / "consumer.db")
        raw = connection.execute("select * from reports").fetchall()
        connection.close()
        self.assertNotIn("scam@ybl", str(raw))
        wrong = self.client.delete(f"/public/reports/{created['id']}", json=dict(deleteToken="x"))
        self.assertEqual(wrong.status_code, 404)
        ok = self.client.delete(f"/public/reports/{created['id']}", json=dict(deleteToken=created["deleteToken"]))
        self.assertTrue(ok.json["deleted"])

    def test_dispute_is_shown(self):
        self.report()
        self.client.post("/public/disputes", json=dict(identifier="scam@ybl", reason="My account", consent=True))
        self.assertTrue(self.client.post("/public/check-payee", json=dict(identifier="scam@ybl")).json["disputed"])

    def test_message_checks(self):
        scam = self.client.post("/public/check-message", json=dict(
            text="Your KYC expires today. Share OTP urgently at http://sbi-kyc-update.xyz")).json
        self.assertEqual(scam["verdict"], "likely_scam")
        self.assertEqual(scam["links"][0]["level"], "likely_scam")
        mule = self.client.post("/public/check-message", json=dict(text="Earn ₹2000 weekly, just lend your bank account")).json
        self.assertIn("mule_recruitment", [s["id"] for s in mule["signs"]])
        bare = self.client.post("/public/check-message", json=dict(text="Account will be blocked, update KYC at bit.ly/x")).json
        self.assertEqual(bare["verdict"], "likely_scam")
        plain = self.client.post("/public/check-message", json=dict(text="See you at dinner tonight")).json
        self.assertEqual(plain["verdict"], "no_known_signs")

    def test_official_link(self):
        self.assertEqual(self.client.post("/public/check-link", json=dict(url="https://onlinesbi.sbi")).json["level"],
                         "no_known_signs")

    def test_statement_check_is_not_stored(self):
        lines = ["Date,Narration,Amount,Type"]
        for day in range(1, 8):
            lines.append(f"0{day}/02/2024,Friend{day},1000,CR")
        for day in range(1, 6):
            lines += [f"0{day}/01/2024,Stranger{day},10000,CR", f"0{day}/01/2024,Handler,9900,DR"]
        for month in range(1, 5):
            lines.append(f"05/0{month}/2024,Netflix,649,DR")
        data = dict(file=(io.BytesIO("\n".join(lines).encode()), "me.csv"))
        result = self.client.post("/public/statement-check", data=data, content_type="multipart/form-data").json
        self.assertFalse(result["stored"])
        self.assertIn("Pass-through mule", [w["pattern"] for w in result["warnings"]])
        self.assertEqual(result["recurring"][0]["counterparty"], "Netflix")

    def test_recovery_tracker(self):
        created = self.client.post("/public/recovery", json=dict(amount=5000, consent=True)).json
        token = created["token"]
        updated = self.client.post(f"/public/recovery/{token}/events",
                                   json=dict(step="called_1930", complaintNumber="ACK123")).json
        self.assertEqual(updated["complaintNumber"], "ACK123")
        self.assertTrue(updated["steps"][0]["done"])
        self.assertTrue(self.client.delete(f"/public/recovery/{token}").json["deleted"])
        self.assertEqual(self.client.get(f"/public/recovery/{token}").status_code, 404)

    def test_quiz(self):
        self.assertEqual(len(self.client.get("/public/quiz").json["questions"]), 3)


if __name__ == "__main__":
    unittest.main()
