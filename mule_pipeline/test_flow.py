"""Invariant tests for flow reconstruction and within-owner controls."""

import numpy as np
import pandas as pd

from mule_pipeline.flow import _transport, analyze


def _events(rows):
    return pd.DataFrame(rows, columns=["src", "dst", "amount", "time"])


def test_order_uncertainty_and_unobserved_accounts():
    events = _events([("x", "a", 10, 1), ("a", "b", 10, 1),
                      ("b", "y", 10, 0), ("x", "x", 8, 2),
                      ("b", "", 10, np.nan), ("a", "b", np.nan, 3)])
    accounts = pd.Index(["b", "x", "a", "absent"], name="account")
    result = analyze(events, accounts)
    assert result.index.equals(accounts)
    assert (result == 0).all().all()


def test_multihop_outside_target_set_and_missing_endpoint():
    events = _events([("", "a", 100, 1), ("a", "b", 90, 2),
                      ("b", "", 80, 3)])
    score = analyze(events, pd.Index(["a"])).loc["a"]
    assert 0 < score.flow_continuity < 1
    assert 0 < score.flow_forwarding <= 0.9
    assert score.dependency_quality == 0
    unrelated = analyze(events.iloc[:2], pd.Index(["a"])).loc["a"]
    assert unrelated.flow_continuity == 0


def test_capacity_constraints_and_broad_fan_in():
    credit = np.r_[np.ones(20), 0., 0.]
    debit = np.r_[np.zeros(20), 19., 50.]
    rows = _transport(np.zeros(22, dtype=int), np.arange(22.), credit,
                      debit, np.array([1.]))
    assert np.all(rows[0] <= credit + 1e-12)
    assert np.all(rows[1] <= debit + 1e-12)
    assert np.all(rows[0, :20] > 0)
    np.testing.assert_allclose(rows[0].sum(), rows[1].sum())


def test_unknown_events_lower_coverage_without_imputation():
    events = _events([("x", "a", 10, 1), ("a", "y", 10, 2),
                      ("a", "z", np.nan, 3), ("a", "z", 10, np.nan)])
    accounts = pd.Index(["a"])
    complete = analyze(events.iloc[:2], accounts).loc["a"]
    partial = analyze(events, accounts).loc["a"]
    assert partial.flow_quality == complete.flow_quality / 2
    assert partial.flow_forwarding == complete.flow_forwarding


def test_dependency_matching_and_invariance():
    rows = []
    for i in range(20):
        rows.extend([("x", "a", 10, 4 * i), ("a", "y", 10, 4 * i + 1),
                     ("a", "z", .05, 4 * i + 2), ("a", "w", .05, 4 * i + 3)])
    events = _events(rows)
    accounts = pd.Index(["a", "x"])
    result = analyze(events, accounts)
    assert result.at["a", "dependency_quality"] > 0
    assert result.at["a", "dependency_lift"] > .25
    assert result.at["x", "dependency_quality"] == 0
    events["amount"] *= 1e5
    events["time"] = events["time"] * 60 + 1000
    changed = analyze(events.sample(frac=1, random_state=42), accounts)
    np.testing.assert_allclose(changed, result, atol=1e-8)


def test_ties_and_all_missing():
    events = _events([("x", "a", 2, 0), ("a", "y", 2, 1),
                      ("a", "w", 3, 1), ("y", "a", 3, 1)])
    accounts = pd.Index(["a", "w", "x"])
    pd.testing.assert_frame_equal(analyze(events, accounts), analyze(events[::-1], accounts))
    assert (analyze(events.assign(time=np.nan), accounts) == 0).all().all()
    assert (analyze(events.iloc[:0], accounts) == 0).all().all()
