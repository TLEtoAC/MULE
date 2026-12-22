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


class LearnedTests(unittest.TestCase):
    def test_population_and_shift(self):
        from detection.learn_cutoff import fit
        from detection.thresholds import choose
        scores = pd.Series(np.linspace(.1, .9, 50))
        histories = [(dict(profile=dict(volume=i), scores=scores, original=.7),
                      (scores > .35).astype(int)) for i in range(6)]
        policy = fit(histories)
        snap = dict(histories[0][0], policy=policy)
        cutoff, reason = choose(snap, "learned")
        self.assertIsNone(reason)
        self.assertAlmostEqual(cutoff, scores[scores > .35].min())
        snap["profile"] = dict(volume=100)
        self.assertEqual(choose(snap, "learned")[0], .7)
        with self.assertRaises(ValueError):
            choose(histories[0][0], "learned")

    def test_truth_cannot_affect_unlabelled_methods(self):
        from detection.compare_thresholds import compare
        scores = pd.Series(np.linspace(0, 1, 100))
        snap = dict(scores=scores, original=.6)
        truth = (scores > .5).astype(int)
        a = compare(snap, truth)
        b = compare(snap, 1 - truth)
        self.assertEqual([r["cutoff"] for r in a], [r["cutoff"] for r in b])
        zero = compare(snap, truth*0)
        self.assertEqual(zero[0]["fp"], 40)
        self.assertNotIn("recall", zero[0])

    def test_hybrid_weights_follow_population_support(self):
        from detection.learn_cutoff import fit
        from detection.thresholds import choose
        scores = pd.Series(np.r_[np.linspace(.1, .2, 50), np.linspace(.8, .9, 50)])
        histories = [(dict(profile=dict(volume=i), scores=scores, original=.7),
                      (scores > .5).astype(int)) for i in range(6)]
        policy = fit(histories)
        for volume in (0, 100):
            snap = dict(histories[0][0], profile=dict(volume=volume), policy=policy)
            details = {}
            t, reason = choose(snap, "hybrid", details)
            w = details["weights"]
            self.assertIsNone(reason)
            self.assertAlmostEqual(sum(w.values()), 1)
            self.assertGreater(w["gmm"], 0)
            self.assertEqual(w["learned"] > 0, volume == 0)
            self.assertAlmostEqual(t, w["fixed"]*.7 + w["gmm"]*details["gmm_cutoff"]
                                   + w["learned"]*(details["learned_cutoff"] or 0))
