"""Regression checks for label-free routing and the installed frozen bundle."""

from io import BytesIO
from pathlib import Path
import unittest
import joblib
import numpy as np
import pandas as pd
import torch
from threadpoolctl import threadpool_limits

from detection.evaluation import transactions
from detection.fusion import detect
from detection.routing import envelope, route, signature
from detection.scenarios import generate


class RoutingTests(unittest.TestCase):
    def test_profile_ignores_labels_and_identifiers(self):
        batch = generate(100, 0.1, 77123, 60)
        bounds = envelope([signature(batch)])
        renamed = batch.assign(
            account_id="other" + batch.account_id,
            counterparty="other" + batch.counterparty,
            label=1 - batch.label,
        )
        self.assertEqual(route(renamed, bounds)[0], "experiment_32")
        dense = renamed.assign(counterparty=renamed.account_id)
        self.assertEqual(route(dense, bounds)[0], "original_ensemble")
        self.assertEqual(route(batch.iloc[:10], bounds)[0], "legacy")

    def test_incompatible_policies_fail_before_scoring(self):
        with self.assertRaisesRegex(ValueError, "frozen expert"):
            detect(None, bundle={"router": {}}, method="gmm")

    def test_frozen_original_matches_research_vote(self):
        from detection.routing import fit_original, predict_original
        from detection.search_models import vote_refinements
        from detection.search_features import augment

        train = generate(60, 0.2, 88012, 60)
        test = generate(40, 0.1, 88013, 60).drop(columns="label")
        labels = train.groupby("account_id").label.first()
        source = train.groupby("account_id")[["amount"]].mean()
        target = test.groupby("account_id")[["amount"]].mean()
        a, b = source.rename(columns={"amount": "extra"}), target.rename(columns={"amount": "extra"})
        with threadpool_limits(1):
            state = fit_original(train, labels, source, a)
            scores, cutoff = predict_original(state, test, target, b)
            history, query = augment(train, labels, {"t": test})
            predictions = vote_refinements(
                source.join(a).join(history), labels, {"t": target.join(b).join(query["t"])}
            )
            ref = next(p["t"] for name, p in predictions if name == "vote_k5_leaf1_w20")
        np.testing.assert_allclose(scores, ref)
        from detection.thresholds import choose
        raw, _ = choose(dict(scores=ref, original=.5), "otsu")
        self.assertEqual(cutoff, np.clip(raw, .485, .655))


ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "results/routed.joblib"


@unittest.skipUnless(MODEL.exists(), "Build the trusted D2 routing bundle for integration tests")
class InstalledTests(unittest.TestCase):
    def test_experiment32_and_legacy(self):
        bundle = joblib.load(MODEL)
        batch = generate(250, 0.1, 95001, 120)
        events, labels = transactions(BytesIO(batch.to_csv(index=False).encode()))
        with threadpool_limits(1):
            result = detect(events, bundle=bundle)[3]
            legacy = detect(events, bundle=bundle, routing="legacy")[3]
            original = detect(events, bundle={k: v for k, v in bundle.items() if k != "router"})[3]
        pd.testing.assert_frame_equal(legacy, original)
        self.assertEqual(set(result.model), {"experiment_32"})
        self.assertFalse("feature_1" in result)
        saved = pd.read_csv(ROOT / "detection/final_results.csv")
        row = saved[(saved.population == 95001) & (saved.model == "32_vote75")].iloc[0]
        pred = result.bglr_pred
        self.assertEqual((pred & labels.eq(0)).sum(), row.fp)
        self.assertEqual((~pred & labels.eq(1)).sum(), row.fn)
