"""Check population-level selection and label-free inference for the generalist study."""
import unittest

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from detection.generalist_compare import select, summarize
from detection.generalist_features import episodes, features
from detection.generalist_study import cutoff, evaluate, experiments


def population_frame(seed):
    rng = np.random.default_rng(seed)
    groups = np.repeat([1, 2, 3], 20)
    labels = np.tile([0, 0, 0, 1], 15)
    labels[groups == 1] = 0  # Routing must handle a single-class specialist.
    data = dict(population=groups, label=labels)
    for prefix in ("history", "peer", "relay", "graph"):
        for i in range(3):
            data[f"{prefix}_{i}"] = rng.normal(size=len(groups)) + labels * .5
    for i in range(8):
        for j in range(5):
            values = rng.random(len(groups))
            values[np.arange(len(groups)) % 8 < i] = 0
            if i == 0:
                values[0] = 0  # No episodes for the first owner.
            data[f"bag_{i}_{j}"] = values
    return pd.DataFrame(data, index=rng.permutation(len(groups)) + seed * 100)


class GeneralistFeaturesTests(unittest.TestCase):
    def test_forwarding_window_and_peer_exclusion(self):
        events = pd.DataFrame([
            ("a", "shared", "in", 100, 0),
            ("a", "p", "out", 40, 1),
            ("a", "q", "out", 60, 2),
            ("b", "shared", "in", 100, 0),
            ("b", "r", "out", 100, 73),
        ], columns=["account_id", "counterparty", "direction", "amount", "timestamp"])
        events.timestamp = pd.to_datetime(events.timestamp, unit="h")
        self.assertEqual(episodes(events.iloc[:3])["relay_split_12"], 1)
        self.assertEqual(episodes(events.iloc[3:])["relay_count_72"], 0)
        x = features(events)
        self.assertEqual(x.loc["a", "graph_1_degree_max"], 1)
        self.assertEqual(x.loc["a", "graph_1_degree_mean"], 1 / 3)
        pd.testing.assert_frame_equal(x, features(events.assign(label=[0, 0, 0, 1, 1])))


class GeneralistModelsTests(unittest.TestCase):
    def test_inference_on_unlabeled_batches(self):
        train, meta = population_frame(1), population_frame(2)
        original = train.copy()
        batch = population_frame(3).iloc[:20].drop(columns=["population", "label"])
        names = []
        with threadpool_limits(1):
            for name, predict in experiments(train, meta, lambda: population_frame(4)):
                names.append(name)
                scores = np.asarray(predict(batch))
                self.assertEqual(scores.shape, (len(batch),), name)
                self.assertTrue(np.isfinite(scores).all(), name)
                self.assertTrue(((0 <= scores) & (scores <= 1)).all(), name)
                reordered = batch.iloc[::-1].reset_index(drop=True)
                np.testing.assert_allclose(scores, np.asarray(predict(reordered))[::-1],
                                           atol=1e-8, err_msg=name)
                unrelated = batch.assign(label=1, population=999)
                np.testing.assert_allclose(scores, predict(unrelated), err_msg=name)
        self.assertEqual(names, ["01_pooled", "02_router", "03_domain",
                                 "04_relay", "05_mil", "06_hard_negatives",
                                 "07_peer", "08_prior", "09_temporal_graph",
                                 "10_confidence", "11_stack", "12_adversarial"])
        pd.testing.assert_frame_equal(train, original)

    def test_cutoff_weights_populations_equally_and_includes_ties(self):
        calibration = pd.DataFrame({
            "population": [1, 1, 2, 2, 2, 2, 2],
            "label": [1, 0, 1, 1, 1, 1, 0],
            "score": [.95, .99, .8, .7, .6, .5, .8],
        }, index=np.arange(10, 17))

        def predict(frame):
            self.assertEqual(list(frame.columns), ["score"])
            self.assertTrue(frame.index.equals(pd.RangeIndex(len(frame))))
            return frame.score.to_numpy()

        # At .8 the small population has 100% recall and the large one 25%.
        # A pooled 55% target would lower the cutoff to .7 instead.
        threshold = cutoff(predict, calibration)
        self.assertEqual(threshold, .8)
        rows = list(evaluate("fixture", predict, threshold, calibration, "test"))
        self.assertEqual([row["recall"] for row in rows], [1., .25])
        self.assertEqual([row["fp"] for row in rows], [1, 1])
        self.assertEqual([row["fn"] for row in rows], [0, 3])


class GeneralistCompareTests(unittest.TestCase):
    def setUp(self):
        self.rows = pd.DataFrame([
            ("trivial", 1, .99, 0., .50, .01, 0, 1),
            ("trivial", 2, .98, 0., .50, .02, 0, 2),
            ("boundary", 1, .90, .40, .65, .4, 4, 3),
            ("boundary", 2, .80, .60, .70, .5, 5, 2),
            ("other", 1, .70, .80, .75, .6, 6, 1),
            ("other", 2, .80, .80, .80, .8, 7, 1),
        ], columns=["experiment", "population", "accuracy", "recall",
                    "balanced_accuracy", "ap", "fp", "fn"])

    def test_macro_recall_floor_and_counts(self):
        self.assertEqual(select(self.rows), "boundary")
        result = summarize(self.rows).loc["boundary"]
        self.assertAlmostEqual(result.accuracy, .85)
        self.assertAlmostEqual(result.recall, .50)
        self.assertAlmostEqual(result.ap, .45)
        self.assertEqual((result.fp, result.fn), (9, 5))

    def test_fallback_tie_and_empty(self):
        self.assertEqual(select(self.rows.assign(recall=.1)), "other")
        self.assertEqual(select(self.rows.assign(accuracy=.8)), "boundary")
        with self.assertRaises(ValueError):
            select(self.rows.iloc[:0])
