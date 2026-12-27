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

    def test_partial_allocation(self):
        receipts = [edge(0, 100, 0), edge(1, 50, 1, "c")]
        paid = [edge(2, 40, 2), edge(3, 120, 3, dst="d")]
        self.assertEqual(sum(x[-1] for x in stage2.allocate(receipts, paid)), 150)
        self.assertEqual(stage2.split_merge(receipts, paid), dict(split_rate=.5, merge_rate=.5))

    def test_window_boundaries(self):
        x = stage2.windows([edge(0, 100, 0)], [edge(1, 30, 1), edge(168, 70, 2)])
        self.assertEqual(x["passed_30m"], 0)
        self.assertEqual(x["passed_60m"], .3)
        self.assertEqual(x["passed_10080m"], 1)

    def test_retention_excludes_truncated_receipt(self):
        x = stage2.retention([edge(0, 100, 0), edge(48, 50, 2)], [edge(1, 98, 1)])
        self.assertAlmostEqual(x["retained_mean"], .02)
        self.assertEqual(x["near_complete"], 1)
        self.assertEqual(x["retention_coverage"], .5)

    def test_counterparty_concentration(self):
        x = stage2.concentration([], [edge(1, 90, 1), edge(2, 10, 2, dst="c")])
        self.assertEqual(x["out_amount_top"], .9)
        self.assertEqual(x["out_count_top"], .5)
        self.assertEqual(x["in_count_entropy"], 0)

    def test_timed_triangle(self):
        from detection.temporal import TemporalGraph
        def count(last):
            e = pd.DataFrame(dict(account_id=list("abc"), counterparty=list("bca"),
                                  amount=[10]*3, direction=["out"]*3,
                                  timestamp=pd.to_datetime(["2024-01-01", "2024-01-02", last])))
            return stage2.motifs(TemporalGraph(e), "a")["closed_triangles"]
        self.assertGreater(count("2024-01-03"), 0)
        self.assertEqual(count("2024-01-02"), 0)

    def test_peer_reference_excludes_holdout(self):
        from detection.temporal import TemporalGraph
        from detection.threshold_study import sample
        e, y = sample(19, 30, .2, 30)
        graphs = {"s": TemporalGraph(e)}
        flows = {"s": graphs["s"].features(y.index)}
        def first():
            return stage2.peer_features(graphs, flows, "s", y.index[:-1])["s"].iloc[0]
        before = first()
        flows["s"].iloc[-1] = 999
        pd.testing.assert_series_equal(before, first())

    def test_filter_preserves_original_and_rejects_duplicates(self):
        x = pd.DataFrame(dict(base=[1, 2, 3], constant=[1]*3, reverse=[3, 2, 1], extra=[2, 1, 2]))
        self.assertEqual(stage2.nonredundant(x, ["base"]), ["base", "extra"])
