import unittest
import numpy as np
import pandas as pd
from detection.population import profile


class PopulationTests(unittest.TestCase):
    def test_short_history(self):
        events = pd.DataFrame(dict(account_id=["a"], amount=[5.],
                                   timestamp=pd.to_datetime(["2024-01-01"])))
        base = pd.DataFrame({p + k: [v] for p in ("", "daily_")
                             for k, v in [("periods", 1)] + [(f"pi_S{i}", .2) for i in range(1, 6)]})
        result = profile(events, base, pd.DataFrame(dict(max_depth=[1])), [.3])
        self.assertTrue(np.isfinite(list(result.values())).all())
        self.assertEqual(result["daily_uniform"], 1)
        self.assertEqual(result["single_period"], 1)
        self.assertEqual(result["score_mean"], .3)


class CutoffTests(unittest.TestCase):
    def test_two_groups(self):
        from detection.thresholds import choose
        snap = dict(scores=np.r_[np.linspace(.1, .2, 100), np.linspace(.8, .9, 100)], original=.7)
        for method in ("otsu", "gmm"):
            t, fallback = choose(snap, method)
            self.assertIsNone(fallback)
            self.assertTrue(.2 < t < .8)
        self.assertTrue(.85 < choose(snap, "percentile")[0] < .9)
        self.assertTrue(.88 < choose(snap, "evt")[0] < .91)

    def test_constant_fallback(self):
        from detection.thresholds import METHODS, choose
        for method in METHODS:
            self.assertEqual(choose(dict(scores=np.ones(100), original=.6), method)[0], .6)
