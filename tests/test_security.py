import sqlite3
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from flask import Flask, jsonify

from backend import security

PASSWORD = "correct horse battery"


class SecurityTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = Path(self.folder.name)
        for store in (security._sessions, security._failures, security._used_codes):
            store.clear()
        self.secret = security.add_account(self.root, "Ana", "analyst", PASSWORD)
        security.add_account(self.root, "Bo", "approver", PASSWORD, totp=False)
        app = Flask(__name__)
        app.config["AML_DATA"] = self.root
        security.protect(app)
        for path in ("/health", "/public/x", "/publicity", "/workspace/1"):
            app.add_url_rule(path, path, lambda: jsonify(ok=True))
        self.client = app.test_client()

    def tearDown(self):
        self.folder.cleanup()

    def login(self, name="Bo", password=PASSWORD, code=""):
        return self.client.post("/auth/login", json=dict(name=name, password=password, code=code))

    def get(self, path, token=None):
        return self.client.get(path, headers={"Authorization": f"Bearer {token}"} if token else {}).status_code

    def test_closed_unless_listed(self):
        self.assertEqual([self.get(p) for p in ("/health", "/public/x")], [200, 200])
        self.assertEqual([self.get(p) for p in ("/publicity", "/workspace/1", "/new", "/auth/me")], [401] * 4)
        self.assertEqual(self.get("/workspace/1", "forged"), 401)

    def test_login_and_logout(self):
        token = self.login().json["token"]
        self.assertEqual(self.get("/workspace/1", token), 200)
        self.client.post("/auth/logout", headers={"Authorization": f"Bearer {token}"})
        self.assertEqual(self.get("/workspace/1", token), 401)

    def test_one_time_code(self):
        # RFC 6238 test vector, last six digits.
        self.assertEqual(security.totp("GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ", 59 // 30), "287082")
        code = security.totp(self.secret, int(time.time()) // 30)
        self.assertEqual(self.login("Ana").status_code, 401)
        self.assertEqual(self.login("Ana", code=code).status_code, 200)
        self.assertEqual(self.login("Ana", code=code).status_code, 401)  # a code works once

    def test_lockout(self):
        for _ in range(security.MAX_FAILURES):
            self.assertEqual(self.login(password="wrong").status_code, 401)
        self.assertEqual(self.login().status_code, 429)

    def test_unknown_and_wrong_look_the_same(self):
        self.assertEqual(self.login("Nobody").json, self.login("Bo", "wrong").json)
        self.assertEqual(self.client.post("/auth/login", json=[1]).status_code, 401)

    def test_session_expires(self):
        token = self.login().json["token"]
        start = time.monotonic()
        with mock.patch.object(security.time, "monotonic", return_value=start + security.IDLE + 5):
            self.assertEqual(self.get("/workspace/1", token), 401)

    def test_removed_staff_lose_access(self):
        token = self.login().json["token"]
        security._save(self.root, {k: v for k, v in security.accounts(self.root).items() if k != "Bo"})
        self.assertEqual(self.get("/workspace/1", token), 401)

    def test_passwords_are_hashed_and_checked(self):
        self.assertNotIn(PASSWORD, (self.root / "staff.json").read_text())
        for name, password in (("Cy", "short"), ("bo", PASSWORD), ("Cy", "cy-long-enough-password")):
            with self.assertRaises(ValueError):
                security.add_account(self.root, name, "analyst", password)

    def test_access_log_is_append_only(self):
        self.get("/workspace/1", self.login().json["token"])
        connection = sqlite3.connect(self.root / "access.db")
        rows = connection.execute("select staff, event, detail from access_log").fetchall()
        self.assertEqual(rows, [("Bo", "login", None), ("Bo", "GET", "/workspace/1")])
        with self.assertRaises(sqlite3.IntegrityError):
            connection.execute("delete from access_log")
        connection.close()

    def test_headers(self):
        headers = self.client.get("/health").headers
        self.assertEqual((headers["Cache-Control"], headers["X-Frame-Options"]), ("no-store", "DENY"))


class ServerTests(unittest.TestCase):
    def test_every_bank_endpoint_is_closed(self):
        from backend.server import app
        client = app.test_client()
        for rule in app.url_map.iter_rules():
            if rule.rule in security.OPEN or rule.rule.startswith(security.OPEN_PREFIXES):
                continue
            path = rule.rule.replace("<int:chain_id>", "1")
            method = "POST" if "POST" in rule.methods else "GET"
            self.assertEqual(client.open(path, method=method).status_code, 401, path)

    def test_other_websites_are_refused(self):
        from backend.server import app
        def allowed(origin):
            return app.test_client().get("/health", headers={"Origin": origin}).headers.get("Access-Control-Allow-Origin")
        self.assertEqual(allowed("http://localhost:5173"), "http://localhost:5173")
        self.assertIsNone(allowed("https://evil.example"))


if __name__ == "__main__":
    unittest.main()
