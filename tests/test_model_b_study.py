import unittest
import numpy as np
from detection.model_b_study import CUTOFF, POLICIES, calibrate, cutoff, population


class ModelBThresholdTests(unittest.TestCase):
    def test_fixed_fallback(self):
        for name in POLICIES:
            for p in [np.full(40, 0.2), np.linspace(0, 1, 29)]:
                self.assertEqual(cutoff(name, p, (0.2, 0.3)), CUTOFF)

    def test_policies(self):
        p = np.repeat([0.7, 0.9], 20)
        self.assertAlmostEqual(cutoff("B2_otsu", p), 0.8)
        self.assertEqual(cutoff("B3_bounded", p), 0.35)
        self.assertEqual(cutoff("B4_optimized", p, (0.2, 0.26)), 0.26)
        self.assertAlmostEqual(cutoff("B5_blend", p), (0.8 + CUTOFF) / 2)
        self.assertAlmostEqual(cutoff("B6_asymmetric", p), CUTOFF + 0.015)
        self.assertAlmostEqual(cutoff("B7_confidence", p), 0.35)
        self.assertLess(cutoff("B7_confidence", np.r_[np.full(39, 0.7), 0.9]), 0.25)

    def test_calibration_only(self):
        p = np.linspace(0.1, 0.3, 100)
        y = (p > 0.22).astype(int)
        cal = ("calibration", 1, p, y)
        first = calibrate([cal, ("fresh", 2, p, 1 - y)])
        self.assertTrue(first.equals(calibrate([cal])))
        best = first.iloc[0]
        t = cutoff("B4_optimized", p, (best.lower, best.upper))
        self.assertEqual(best.errors, ((p >= t) != y).sum())

    def test_prevalence(self):
        for rate in (0, 1, 5, 10, 20, 50, 90, 100):
            labels = population(45678, rate, 60).groupby("account_id").label.first()
            self.assertEqual(len(labels), 200)
            self.assertEqual(labels.sum(), 2 * rate)
