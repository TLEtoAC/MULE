import unittest

import numpy as np

from detection.thresholds import bounded_otsu, choose


class BoundedOtsuTests(unittest.TestCase):
    def test_fallback(self):
        for p in [np.full(100, 0.2), np.full(100, 0.8), np.linspace(0.1, 0.2, 29)]:
            self.assertEqual(bounded_otsu(p), 0.5)

    def test_extremes(self):
        low = np.tile([0.15, 0.17, 0.18, 0.2, 0.21, 0.23], 5)
        high = np.tile([0.85, 0.87, 0.88, 0.90, 0.92, 0.95], 5)
        self.assertEqual(bounded_otsu(low), 0.485)
        self.assertEqual(bounded_otsu(high), 0.655)
        self.assertFalse((low >= bounded_otsu(low)).any())
        self.assertTrue((high >= bounded_otsu(high)).all())

    def test_mixed(self):
        scores = np.tile([0.1, 0.2, 0.8, 0.9], 10)
        t, _ = choose(dict(scores=scores, original=0.5), "otsu")
        self.assertEqual(bounded_otsu(scores), t)

    def test_invalid_bounds(self):
        with self.assertRaises(ValueError):
            bounded_otsu([0.1, 0.2], 0.8, 0.9)

    def test_bounds_selection_and_ties(self):
        from detection.otsu_calibration import optimize

        batch = [
            (1, 50, np.array([0.4, 0.6]), np.array([0, 1]), 0.2),
            (2, 50, np.array([0.4, 0.65]), np.array([0, 1]), 0.9),
        ]
        grid = optimize(batch, [0.45, 0.63])
        best = grid.iloc[0]
        self.assertEqual(best.errors, 0)
        self.assertAlmostEqual(best.lower, 0.405)
        self.assertAlmostEqual(best.upper, 0.65)
        self.assertTrue((grid.lower <= 0.45).all() and (grid.upper >= 0.63).all())
