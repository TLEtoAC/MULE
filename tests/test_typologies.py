import unittest

import pandas as pd

from detection.typologies import NONE, classify


def statement(rows, account="A"):
    return pd.DataFrame([dict(account_id=account, counterparty=c, direction=d, amount=a,
                              timestamp=pd.Timestamp(t)) for c, d, a, t in rows])


class TypologyTests(unittest.TestCase):
    def test_pass_through(self):
        rows = []
        for day in range(1, 5):
            rows += [(f"S{day}", "in", 10_000, f"2024-01-0{day} 10:00"),
                     ("X", "out", 9_900, f"2024-01-0{day} 14:00")]
        result = classify(statement(rows))
        self.assertEqual(result.loc["A", "mule_type"], "Pass-through mule")

    def test_salary_account_is_not_flagged(self):
        rows = [("Employer", "in", 52_345, f"2024-0{m}-01") for m in range(1, 7)]
        rows += [(f"Shop{m}", "out", 1_234 + m, f"2024-0{m}-15") for m in range(1, 7)]
        result = classify(statement(rows))
        self.assertEqual(result.loc["A", "mule_type"], NONE)
        self.assertEqual(result.loc["A", "typologies"], [])

    def test_collector_and_structuring(self):
        rows = [(f"S{i}", "in", 48_500, f"2024-02-{i + 1:02d}") for i in range(9)]
        result = classify(statement(rows))
        self.assertIn("collector", result.loc["A", "typologies"])
        self.assertIn("structuring", result.loc["A", "typologies"])

    def test_distributor(self):
        rows = [("Boss", "in", 100_000, "2024-03-01")]
        rows += [(f"R{i}", "out", 11_000, f"2024-03-02 {i:02d}:00") for i in range(9)]
        self.assertIn("distributor", classify(statement(rows)).loc["A", "typologies"])

    def test_round_tripping(self):
        rows = [("P", "out", 5_000, "2024-01-01"), ("P", "in", 5_000, "2024-01-05"),
                ("Q", "out", 7_000, "2024-01-02"), ("Q", "in", 7_000, "2024-01-06")]
        self.assertIn("round_tripping", classify(statement(rows)).loc["A", "typologies"])

    def test_sleeper_account(self):
        rows = [("Old", "in", 500, "2023-01-01")]
        rows += [(f"N{i}", "in", 2_500, f"2023-06-0{i % 5 + 1}") for i in range(10)]
        self.assertIn("dormant_activation", classify(statement(rows)).loc["A", "typologies"])

    def test_new_account_needs_opening_date(self):
        rows = [(f"N{i}", "in", 101, f"2024-01-{i % 28 + 1:02d}") for i in range(20)]
        events = statement(rows)
        self.assertNotIn("new_account_velocity", classify(events).loc["A", "typologies"])
        found = classify(events, opening_dates={"A": "2024-01-01"})
        self.assertIn("new_account_velocity", found.loc["A", "typologies"])


if __name__ == "__main__":
    unittest.main()
