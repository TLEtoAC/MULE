import sqlite3
import tempfile
import unittest
from pathlib import Path

from flask import Flask

from backend.consumer import public, scan_message
from backend.scam_guard import CASES, SITUATIONS, STAGES, guard

GENUINE = [
    "123456 is your OTP for Rs 500 at a shop. Do not share your OTP with anyone.",
    "Never share your OTP, PIN or CVV. Our staff will never ask for your password.",
    "Aapka OTP 4821 hai. Kisi ko na batayein, OTP kisi ke saath share na karein.",
    "आपका ओटीपी 4821 है। किसी को न बताएं।",
    "Your current account statement for November is ready.",
    "Your refund has been approved and you will receive Rs 499 in 3 days.",
    "To receive your shipping updates reply YES",
    "Rs 2,000 debited from a/c XX1234 to Ravi. Avl bal Rs 8,500.",
    "Your parcel will be delivered today between 2 and 4 pm.",
    "Have you seen that viral video? So funny",
    "Please give your account number to the salary team.",
]
SCAMS = [
    "OTP batao warna khata band ho jayega", "ओटीपी बताओ वरना खाता बंद हो जाएगा",
    "Do not share this OTP with anyone except our bank officer. Tell me the OTP",
    "Never tell anyone about this call. Send the OTP now",
    "Pay 18% tax to withdraw your profit", "To withdraw your balance please deposit a fee of 5000",
    "Dial *401*9876543210# to keep your SIM active", "Transfer your savings to the RBI verification account",
    "Your video will go viral in one hour. Pay 10000", "Savings account chahiye kiraye par, account kit do",
    "Receive money from clients and then forward it to our vendor", "Install this APK: update.apk",
    "Urgent: mummy this is my new number, send money",
    "Do not tell anyone and send me the OTP now",
]


class GuardTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.app = Flask(__name__)
        self.app.config.update(CONSUMER_DATA=self.folder.name, CONSUMER_HASH_KEY="test", CONSUMER_RATE_LIMIT=False)
        self.app.register_blueprint(public)
        self.app.register_blueprint(guard)
        self.client = self.app.test_client()

    def tearDown(self):
        self.folder.cleanup()

    def check(self, **body):
        return self.client.post("/public/scam-check", json=body)

    def test_genuine_messages_raise_no_alarm(self):
        with self.app.app_context():
            for text in GENUINE:
                self.assertEqual(scan_message(text)["verdict"], "no_known_signs", text)

    def test_scam_messages_are_caught(self):
        with self.app.app_context():
            for text in SCAMS:
                self.assertEqual(scan_message(text)["verdict"], "likely_scam", text)
            # One weak sign alone asks the user to be careful, not to panic.
            self.assertEqual(scan_message("Like videos and earn daily income 3000")["verdict"], "suspicious")

    def test_situations_decide(self):
        for key, (_, _, strong, mule) in SITUATIONS.items():
            result = self.check(situations=[key]).json
            self.assertEqual((result["decision"], result["muleRisk"]), ("stop" if strong else "verify", mule), key)
        self.assertEqual(self.check(situations=["pressure", "new_number"]).json["decision"], "stop")

    def test_every_stage_has_its_own_steps(self):
        steps = [tuple(self.check(situations=["pressure"], stage=s).json["steps"]) for s in STAGES]
        self.assertEqual(len(set(steps)), len(STAGES))
        self.assertTrue(self.check(stage="received").json["muleRisk"])

    def test_payee_signals(self):
        self.assertEqual(self.check(payee=dict(identifier="ravi@okaxis")).json["decision"], "no_signs")
        self.assertEqual(self.check(payee=dict(identifier="ravi@okaxis", expectedName="Electricity Board",
                                               payeeName="Ravi K")).json["decision"], "verify")
        for _ in range(3):
            self.client.post("/public/reports", json=dict(identifier="bad@ybl", category="job", consent=True))
        self.assertEqual(self.check(payee=dict(identifier="bad@ybl")).json["decision"], "stop")

    def test_bad_input(self):
        self.assertEqual(self.check().status_code, 400)
        self.assertEqual(self.check(payee=dict(identifier="???")).status_code, 400)
        self.assertEqual(self.check(situations=[{}, "nope"], stage=[], payee="x", text="hello").status_code, 200)

    def test_demo_cases_match_the_live_checks_and_store_nothing(self):
        listed = self.client.get("/public/demo-cases").json
        self.assertEqual([c["id"] for c in listed], list(CASES))
        for case in listed:
            result = self.client.get(f"/public/demo-cases/{case['id']}").json
            genuine = case["id"] == "genuine-bank-sms"
            self.assertEqual(result["check"]["decision"], "no_signs" if genuine else "stop", case["id"])
            self.assertLess(case["answer"], len(case["options"]))
            # The message alone must also be judged correctly, without the ticked situations.
            alone = self.client.post("/public/check-message", json=dict(text=case["text"])).json["verdict"]
            self.assertEqual(alone, "no_known_signs" if genuine else "likely_scam", case["id"])
        mule = self.client.get("/public/demo-cases/forward-money-job").json["statement"]
        self.assertIn("Pass-through mule", [w["pattern"] for w in mule["warnings"]])
        self.assertEqual(self.client.get("/public/demo-cases/genuine-bank-sms").json["statement"]["warnings"], [])
        self.assertEqual(self.client.get("/public/demo-cases/x").status_code, 404)
        connection = sqlite3.connect(Path(self.folder.name) / "consumer.db")
        self.assertEqual(connection.execute("select count(*) from reports").fetchone()[0], 0)
        connection.close()


if __name__ == "__main__":
    unittest.main()
