import unittest
import pandas as pd
from detection.audit import network_split, audit


def sample():
    data = [(str(i), f"ext{i//2}", "in", pd.Timestamp("2024-01-01"), i + 1)
            for i in range(24)]
    return (pd.DataFrame(data, columns=["account_id", "counterparty", "direction", "timestamp", "amount"]),
            pd.Series([0, 1]*12, index=list(map(str, range(24)))))


class AuditTests(unittest.TestCase):
    def test_network(self):
        e, y = sample()
        a, b = network_split(e, y)
        self.assertFalse(set(e[e.account_id.isin(a)].counterparty) &
                         set(e[e.account_id.isin(b)].counterparty))
        e["counterparty"] = "shared"
        with self.assertRaises(ValueError):
            network_split(e, y)

    def test_eight_ablation_groups(self):
        report = audit(*sample(), "network", epochs=1)
        self.assertEqual(len(report["results"]), 8)
        self.assertEqual(len(report["importance"]), 66)
