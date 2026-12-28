"""Leakage and alignment checks for the accuracy experiments."""
import unittest

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from detection.search_features import augment
from detection.search_models import candidates, final_refinements, refinements, tight_refinements


def sample():
    rows = []
    for i in range(12):
        owner = f"owner{i}"
        for j in range(1 if i == 0 else 6):
            rows.append((owner, f"payee{j % (i % 4 + 1)}", "in" if j % 3 else "out",
                         float(i * j), pd.Timestamp("2024-01-01") + pd.Timedelta(hours=j*(i+1))))
    events = pd.DataFrame(rows, columns=["account_id", "counterparty", "direction", "amount", "timestamp"])
    y = pd.Series([i % 2 for i in range(12)], index=[f"owner{i}" for i in range(12)])
    return events, y


class AccuracySearchTests(unittest.TestCase):
    def test_leave_one_out_and_unseen_labels(self):
        e, y = sample()
        train, test = y.iloc[:9], e[e.account_id.isin(y.index[9:])].copy()
        first, targets = augment(e, train, {"held": test})
        changed = train.copy()
        changed.iloc[3] = 1 - changed.iloc[3]
        second, _ = augment(e, changed, {})
        pd.testing.assert_series_equal(first.iloc[3], second.iloc[3])
        test["label"] = 1
        other, scored = augment(e[e.account_id.isin(train.index)], train, {"held": test})
        pd.testing.assert_frame_equal(first, other)
        pd.testing.assert_frame_equal(targets["held"], scored["held"])
        self.assertTrue(first.index.equals(train.index))
        self.assertTrue(np.isfinite(first.to_numpy()).all())

    def test_identifiers_do_not_encode_risk(self):
        events, y = sample()
        renamed = events.assign(account_id="anon-" + events.account_id,
                                counterparty="other-" + events.counterparty)
        _, result = augment(events, y, {"a": events, "b": renamed})
        np.testing.assert_allclose(result["a"].to_numpy(), result["b"].to_numpy())

    def test_models_keep_target_rows_and_reject_misaligned_training(self):
        events, y = sample()
        x, _ = augment(events, y, {})
        with self.assertRaises(ValueError):
            next(candidates(x, y.iloc[::-1], {"a": x}))
        targets = {"one": x.iloc[:3], "two": x.iloc[2::-1, ::-1]}
        with threadpool_limits(1):
            names = set()
            families = (candidates, refinements, final_refinements, tight_refinements)
            for name, scores in (pair for family in families for pair in family(x, y, targets)):
                self.assertNotIn(name, names)
                names.add(name)
                self.assertEqual(set(scores), set(targets))
                self.assertEqual(scores["one"].shape, (3,))
                self.assertTrue(np.all((scores["one"] >= 0) & (scores["one"] <= 1)))
                np.testing.assert_allclose(scores["one"], scores["two"][::-1], atol=1e-8)
            self.assertTrue(names)

    def test_vote_control_and_frozen_recipe(self):
        from detection.search_models import cross_refinements, vote_refinements

        events, y = sample()
        x, _ = augment(events, y, {})
        x["base"] = np.arange(len(x))
        targets = {"one": x.iloc[:4], "two": x.iloc[3::-1, ::-1]}
        with threadpool_limits(1):
            previous = dict(cross_refinements(x, y, targets))
            votes = dict(vote_refinements(x, y, targets))
        np.testing.assert_allclose(votes["vote_k5_leaf2_w25"]["one"],
                                   previous["cross_new5_extra_25"]["one"])
        winner = votes["vote_k5_leaf1_w20"]
        np.testing.assert_allclose(winner["one"], winner["two"][::-1])

    def test_ranking_requires_complete_development_results(self):
        from detection.accuracy_search import FILES, leaderboard

        rows = pd.DataFrame([dict(round=1, recipe="example", source=a, target=b, cohort="audit",
                                  fp=2, fn=1, accuracy=.8, recall=.9, brier=.1)
                             for a in FILES for b in FILES if a != b])
        self.assertEqual(leaderboard(rows).iloc[0].fp, 12)
        for bad in [rows.iloc[1:], rows.assign(cohort="reserved"), rows.assign(target="D2")]:
            with self.assertRaises(ValueError):
                leaderboard(bad)
