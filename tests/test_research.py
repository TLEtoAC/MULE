import unittest
import pandas as pd
from detection.audit import network_split, audit


def sample():
    data = [(str(i), f"ext{i//2}", "in", pd.Timestamp("2024-01-01"), i + 1)
            for i in range(24)]
    return (pd.DataFrame(data, columns=["account_id", "counterparty", "direction", "timestamp", "amount"]),
            pd.Series([0, 1]*12, index=list(map(str, range(24)))))


class AuditTests(unittest.TestCase):
    def test_network(self):
        e, y = sample()
        a, b = network_split(e, y)
        self.assertFalse(set(e[e.account_id.isin(a)].counterparty) &
                         set(e[e.account_id.isin(b)].counterparty))
        e["counterparty"] = "shared"
        with self.assertRaises(ValueError):
            network_split(e, y)

    def test_eight_ablation_groups(self):
        report = audit(*sample(), "network", epochs=1)
        self.assertEqual(len(report["results"]), 8)
        self.assertEqual(len(report["importance"]), 66)


class AdaptiveTests(unittest.TestCase):
    def test_no_future_in_personal_history(self):
        import numpy as np
        from detection.adaptive import adaptive_limits
        x = np.array([[5, 2, 1]]*8)
        a = adaptive_limits(x, [100, 100, 10], None, (7, 30, 90))
        x[-1] = [99999, 999, 20]
        b = adaptive_limits(x, [100, 100, 10], None, (7, 30, 90))
        np.testing.assert_array_equal(a, b)
        self.assertEqual(a[0, 0], 100)
        self.assertLess(a[0, -1], 100)

    def test_legacy_thresholds_and_peer_replay(self):
        from detection.behaviour import behaviour
        e, y = sample()
        rows = [e.assign(timestamp=e.timestamp + pd.Timedelta(days=i)) for i in range(8)]
        frame = pd.concat(rows)
        for adaptive in (False, True):
            features, limits = behaviour(frame, y.index, adaptive=adaptive)
            self.assertEqual("D_peers" in limits, adaptive)
            self.assertTrue(features.equals(behaviour(frame, limits=limits)[0]))


class ScenarioTests(unittest.TestCase):
    def test_seed_prevalence_and_schema(self):
        from detection.scenarios import generate
        frame = generate(50, .1, 99, days=30)
        self.assertTrue(frame.equals(generate(50, .1, 99, days=30)))
        self.assertEqual(frame.account_id.nunique(), 50)
        self.assertEqual(frame.groupby("account_id").label.first().sum(), 5)
        self.assertEqual(frame.groupby("account_id").label.nunique().max(), 1)
        self.assertTrue(frame.timestamp.is_monotonic_increasing)
        self.assertTrue((frame.amount > 0).all())
        self.assertFalse(set(frame.account_id) & set(generate(50, .1, 100).account_id))


def cohorts():
    from detection.scenarios import generate
    result = {}
    for i in range(3):
        frame = generate(30, .3, i, 30)
        result[str(i)] = frame.drop(columns="label"), frame.groupby("account_id").label.first()
    return result


class CohortTests(unittest.TestCase):
    def test_reject_overlap(self):
        from detection.cohorts import audit_sources
        inputs = cohorts()
        audit_sources(inputs)
        inputs["copy"] = inputs["0"]
        with self.assertRaisesRegex(ValueError, "share"):
            audit_sources(inputs)
        e, y = inputs["0"]
        inputs["copy"] = e.assign(account_id="prefix"+e.account_id, counterparty="prefix"+e.counterparty), y
        with self.assertRaisesRegex(ValueError, "duplicate"):
            audit_sources(inputs)

    def test_whole_file_and_replay(self):
        from detection.cohorts import experiment, train
        from detection.fusion import detect
        inputs = cohorts()
        report = experiment(inputs, epochs=1)
        self.assertEqual(len(report), 3)
        for fold in report.values():
            self.assertEqual(fold["evaluation"]["graph"]["held_out"]["accounts"], 30)
        target, _ = inputs.pop("0")
        bundle = train(inputs, epochs=1)
        self.assertEqual(len(detect(target, bundle=bundle)[3]), 30)


class ClassifierTests(unittest.TestCase):
    def test_forest_replay_and_external_isolation(self):
        from detection.cohorts import compare
        from detection.fusion import detect
        inputs = cohorts()
        e, y = inputs.pop("0")
        bundle, report = compare(inputs, 1, ("logistic", "forest"), (e, y))
        self.assertEqual(len(report), 6)
        self.assertEqual(set(report["graph:forest"]["validation"]), {"1", "2"})
        bundle["choice"] = "graph:forest"
        result = detect(e, bundle=bundle)[3]
        self.assertIn("global_feature_1", result)
        self.assertNotIn("contribution_1", result)
