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

    def test_nine_states_and_prior(self):
        x = np.array([[0,0,1],[2,0,1],[0,2,1],[0,0,2],[0,0,0],
                      [2,2,1],[2,0,2],[0,2,2],[2,2,2]])
        seq = s.expanded_states(x, [1,1,1])
        np.testing.assert_array_equal(seq, np.arange(9))
        prior = s.population_prior([seq])
        row = s.expanded_features(seq[:1], prior)
        self.assertAlmostEqual(row["nine_p12"], prior[0,1])
        pi = np.array(list(row.values())[:9])
        np.testing.assert_allclose(pi @ prior, pi)
        self.assertAlmostEqual(pi.sum(), 1)

    def test_duration_by_destination(self):
        d = s.duration_matrix(np.array([0, 0, 1, 0, 1, 1, 1, 0, 0]))
        self.assertEqual(d[0, 1], 1.5)
        self.assertEqual(d[1, 0], 2)
        self.assertEqual(np.count_nonzero(d), 2)
        self.assertFalse(s.duration_matrix(np.array([4])).any())

    def test_clusters_and_sparse_fallback(self):
        from detection.cluster_calibration import ClusterCalibration
        x = pd.DataFrame({"group": np.repeat([0., 1.], 60)})
        scores = np.tile(np.linspace(.01, .99, 60), 2)
        y = np.r_[scores[:60] > .2, scores[60:] > .8].astype(int)
        for method in ("soft", "blend", "kmeans"):
            fitted = ClusterCalibration(method).fit(x, scores, y)
            result = fitted.predict(x, scores)
            self.assertTrue(np.all((result >= 0) & (result <= 1)))
            self.assertGreater(result[30], result[90])
        small = ClusterCalibration("blend").fit(x[:30], scores[:30], y[:30])
        self.assertIsNone(small.cluster)

    def test_pipeline_replay(self):
        from detection.scenarios import generate
        from detection.fusion import detect
        frame = generate(40, .25, 131, 35)
        events = frame.drop(columns="label")
        labels = frame.groupby("account_id").label.first()
        bundle, _, features, verdict, _, _ = detect(events, labels, epochs=1, stage1_phase=5)
        replay = detect(events, bundle=bundle)[3]
        np.testing.assert_allclose(verdict.risk_score, replay.risk_score)
        self.assertEqual(features.filter(regex="_duration_").shape[1], 162)
        self.assertTrue((replay.bglr_pred == (replay.risk_score >= replay.threshold)).all())
