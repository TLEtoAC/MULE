import unittest

import numpy as np
import pandas as pd

from detection import stage1 as s


class StageOneTests(unittest.TestCase):
    def test_order_and_ties(self):
        frame = pd.DataFrame(dict(account_id=["a"] * 4, amount=[100, 95, 100, 95],
                                  direction=["in", "out"] * 2,
                                  timestamp=pd.to_datetime([0, 1, 2, 2], unit="h")))
        row = s.event_features(frame).loc["a"]
        self.assertEqual(row.forward_1h, .5)
        self.assertEqual(row.similar_forward, .5)
        self.assertEqual(s.event_features(frame.iloc[:1]).loc["a"].forward_1h, 0)

    def test_training_only_selection(self):
        self.assertEqual(len(s.remaining_tpm(np.ones((2, 3)), [2]*3)), 18)
        x = pd.DataFrame(dict(signal=[0, 1, 0, 1, 100], flat=[0, 0, 0, 0, 100]))
        self.assertEqual(s.select_transitions(x, pd.Series([0, 1, 0, 1])), ["signal"])
