import unittest

import pandas as pd

from detection import stage2
from detection.temporal import Transfer


def edge(hour, amount, idx, src="a", dst="b"):
    return Transfer(pd.Timestamp("2024-01-01") + pd.Timedelta(hours=hour), src, dst, amount, idx)


class FlowTests(unittest.TestCase):
    def test_amount_matching(self):
        receipts = [edge(0, 100, 0), edge(1, 50, 1)]
        paid = [edge(2, 49, 2), edge(3, 98, 3)]
        self.assertAlmostEqual(stage2.matching(receipts, paid)["amount_similarity"], .98)
        self.assertEqual(stage2.matching(receipts, [edge(0, 100, 2), edge(50, 50, 3)])["paired_fraction"], 0)
