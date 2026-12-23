import unittest

import numpy as np
import pandas as pd

from detection import semimarkov as sm


class DurationTests(unittest.TestCase):
    def test_exit_support_and_censoring(self):
        d, n, lengths, origins, age = sm.runs(np.array([0, 0, 1, 0, 1, 1, 1]))
        self.assertEqual(n[0, 1], 2)
        self.assertEqual(d[0, 1], 1.5)
        self.assertEqual(n.sum(), 3)
        self.assertEqual(age, 3)
        self.assertFalse(sm.runs(np.array([4]))[1].any())
