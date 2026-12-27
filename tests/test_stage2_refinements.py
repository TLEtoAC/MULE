import unittest

import numpy as np
import pandas as pd

from detection.stage2_refinements import matched_errors, reliability
from detection.temporal import TemporalGraph


class TargetedTests(unittest.TestCase):
    def test_matched_recall_keeps_ties(self):
        truth = np.array([1, 0, 1, 0])
        scores = np.array([.8, .8, .8, .1])
        self.assertEqual(matched_errors(truth, scores, 1), (1, 2))
        self.assertEqual(matched_errors(truth, scores, 0), (0, 0))

    def test_reliability_needs_two_directions(self):
        events = pd.DataFrame(dict(account_id=["a"]*10, counterparty=["b"]*5+["c"]*5,
                                   direction=["in"]*5+["out"]*5, amount=[1]*10,
                                   timestamp=pd.date_range("2025-01-01", periods=10)))
        np.testing.assert_allclose(reliability(TemporalGraph(events), ["a", "b", "c"]), [.5, 0, 0])
