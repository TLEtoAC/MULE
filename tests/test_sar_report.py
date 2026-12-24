import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("sar_report", Path(__file__).resolve().parents[1] / "SAR/report.py")
report = importlib.util.module_from_spec(spec)
spec.loader.exec_module(report)


class PatternTests(unittest.TestCase):
    def test_labels(self):
        for answer, label in (("Layering", "Layering"), ("**smurfing**\n", "Smurfing"), ("LowRisk", "LowRisk"),
                              ("Low Risk", "LowRisk"), ("Layering or Smurfing", "LowRisk"), ("", "LowRisk")):
            self.assertEqual(report.pattern(answer), label)

    def test_each_label_searches_for_its_own_rules(self):
        self.assertEqual(len({report.legal_query(p) for p in ("Layering", "Smurfing", "LowRisk")}), 3)
