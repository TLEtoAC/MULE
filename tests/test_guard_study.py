import unittest

import pandas as pd

from detection.guard_study import flags, optimize, stability
from detection.temporal import TemporalGraph


class GuardStudyTests(unittest.TestCase):
    def test_source_constraint_and_candidate_boundary(self):
        frame = pd.DataFrame(dict(seed=[True, True, False, False],
                                  candidate=[True, True, True, False],
                                  verify=[.7, .15, .95, 1.]))
        y = pd.Series([1, 0, 1, 1])
        neighbor, seed = optimize(y, frame, .8)
        self.assertLessEqual(seed, neighbor)
        self.assertEqual(flags(frame, neighbor, seed).tolist(), [True, False, True, False])

    def test_guard_preserves_lower_threshold_for_seeds(self):
        frame = pd.DataFrame(dict(seed=[True, False], candidate=[True, True], verify=[.1, .1]))
        self.assertEqual(flags(frame, .8, .08).tolist(), [True, False])

    def test_recurrence_requires_same_partner(self):
        events = pd.DataFrame(dict(account_id=["a"]*3, counterparty=["b", "b", "c"],
                                   direction=["in"]*3, amount=[100]*3,
                                   timestamp=pd.date_range("2025-01-01", periods=3, freq="30D")))
        row = stability(TemporalGraph(events), ["a"]).loc["a"]
        self.assertEqual(row.monthly_in, 1/3)
        self.assertEqual(row.long_in, 2/3)
        self.assertEqual(row.monthly_out, 0)

    def test_combined_recovery_needs_both_scores_and_candidate(self):
        from detection.guard_study import combined_score
        f = pd.DataFrame(dict(seed=[False]*4, candidate=[True, True, True, False],
                              hard_score=[.1]*4, stability_score=[.2]*4,
                              candidate_score=[.9, .7, .9, .9], weighted=[.9, .9, .7, .9]))
        f["combined"] = combined_score(f, .8)
        self.assertEqual(flags(f, .8, .08, "combined").tolist(), [True, False, False, False])
