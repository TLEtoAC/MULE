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

    def setUp(self):
        self.events = pd.DataFrame(dict(
            account_id=["a", "a", "b"], amount=[10, 1, 1], direction=["in", "out", "in"],
            timestamp=pd.to_datetime(["2024-01-01", "2024-01-04", "2024-01-06"])))
        self.data = sm.matrices(self.events, {"D": [5, 5, 2], "W": [5, 5, 2]})
        self.frames = sm.matrix_frames(self.data)

    def test_distinct_matrices(self):
        self.assertEqual(self.frames["duration"].at["a", "daily_duration_5_1"], 2)
        self.assertEqual(self.frames["support"].at["a", "daily_support_5_1"], 1)
        self.assertEqual(self.frames["support"].loc["b"].sum(), 0)
        p = self.frames["transition"].to_numpy().reshape(-1, 5)
        np.testing.assert_allclose(p.sum(axis=1), 1)
        self.assertEqual(sm.daily(self.frames).shape, (2, 25))
        self.assertEqual(sm.supported(self.frames).shape, (2, 100))

    def test_training_only_priors_and_selection(self):
        reference = sm.prior(self.frames, ["a"])
        self.assertEqual(sm.bayesian(self.frames, reference).at["b", "daily_duration_5_1"], 2)
        np.testing.assert_allclose(sm.relative(self.frames, reference).loc["b"], 0)
        self.assertEqual(sm.frequent(self.frames, ["b"]), [])
        self.assertEqual(len(sm.frequent(self.frames, ["a"])), 2)
        np.testing.assert_allclose(sm.prior(self.frames, ["b"]), 1)

    def test_distributions_and_endpoint(self):
        x = sm.distributions(self.data)
        self.assertEqual(x.at["a", "daily_run_5_median"], 2)
        terminal = sm.censored(self.data, self.events, "2024-01-07")
        self.assertEqual(terminal.at["a", "daily_open_5"], 3)
        self.assertEqual(terminal.at["a", "weekly_active_censored"], 1)
        with self.assertRaises(ValueError):
            sm.censored(self.data, self.events, "2024-01-05")

    def test_frozen_features(self):
        for name in sm.EXPERIMENTS:
            settings = {}
            args = (name, self.frames, self.data, self.events, settings)
            fitted = sm.features(*args, train=["a"])
            replay = sm.features(*args)
            pd.testing.assert_frame_equal(fitted, replay)
            self.assertTrue(np.isfinite(fitted.to_numpy()).all())

    def test_unlabelled_replay(self):
        from detection.scenarios import generate
        from detection.fusion import detect
        frame = generate(40, .25, 73, 40)
        events = frame.drop(columns="label")
        y = frame.groupby("account_id").label.first()
        bundle, _, _, verdict, _, _ = detect(events, y, epochs=1, stage1_phase=2,
                                            duration_variant="relative")
        replay = detect(events, bundle=bundle)[3]
        np.testing.assert_allclose(verdict.risk_score, replay.risk_score)

    def test_combination_identity_and_missing_exits(self):
        settings = {}
        train = ["a"]
        reference = sm.prior(self.frames, train)
        combined = sm.combination("combined", self.frames, settings, train)
        keys = sm.frequent(self.frames, train)
        pd.testing.assert_frame_equal(combined, sm.relative(self.frames, reference)[keys])
        for name in ("normalized", "selected-normalized", "combined", "combined-weak"):
            x = sm.combination(name, self.frames, {}, train)
            np.testing.assert_allclose(x.loc["b"], 0)
        # New target durations cannot affect selection or source priors.
        changed = {k: v.copy() for k, v in self.frames.items()}
        changed["duration"].at["a", "daily_duration_5_1"] = 8
        expected = np.log((8 + 5*2) / 6 / 2)
        replay = sm.combination("combined", changed, settings, None)
        self.assertAlmostEqual(replay.at["a", "daily_duration_5_1"], expected)
        self.assertListEqual(list(replay), keys)
        extra = sm.combination("combined-support", changed, settings, None)
        self.assertAlmostEqual(extra.at["a", "daily_support_5_1"], np.log(2))

    def test_calendar_and_strength_variants(self):
        changed = {k: v.copy() for k, v in self.frames.items()}
        changed["duration"].at["b", "daily_duration_5_1"] = 7
        changed["support"].at["b", "daily_support_5_1"] = 1
        def score(name):
            return sm.combination(name, changed, {}, ["a"]).at["b", "daily_duration_5_1"]
        self.assertGreater(score("combined-weak"), score("combined"))
        self.assertGreater(score("combined"), score("combined-strong"))
        self.assertEqual(score("combined"), score("combined-daily"))
        self.assertTrue(sm.combination("combined-weekly", changed, {}, ["a"]).empty)
