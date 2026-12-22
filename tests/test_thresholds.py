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
