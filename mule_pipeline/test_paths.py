"""Chronological investigation examples must be real, strictly ordered and bounded."""

import numpy as np
import pandas as pd

from mule_pipeline.paths import trace


def _events(rows):
    return pd.DataFrame(rows, columns=["src", "dst", "amount", "time"])


def test_trace_preserves_amounts_and_strict_time_order():
    tx = _events([("a", "b", 10, 1), ("b", "c", 9, 2), ("c", "d", 8, 3),
                  ("d", "e", 7, 4), ("e", "f", 7, 5), ("z", "c", 8, 3)])
    anchors = pd.Index(["c"])
    chain = trace(tx.iloc[::-1], anchors)
    assert chain.step.tolist() == [1, 2, 3, 4]
    assert chain.src.tolist() == ["a", "b", "c", "d"]
    assert chain.dst.tolist() == ["b", "c", "d", "e"]
    assert chain.total_amount.tolist() == [10., 9., 8., 7.]
    assert chain.first_tx_time.iloc[0] == "1970-01-01T00:00:01+00:00"
    assert chain.first_tx_time.is_monotonic_increasing
    pd.testing.assert_frame_equal(chain, trace(tx, anchors))


def test_missing_endpoints_or_time_or_amount_and_ties_produce_no_path():
    tx = _events([("x", "a", 10, 1), ("a", "b", 10, 1),
                  ("a", "", 10, 2), ("a", "y", 10, np.nan),
                  ("a", "y", np.nan, 2), ("a", "a", 10, 3)])
    for events in (tx, tx.iloc[:0]):
        result = trace(events, pd.Index(["a"]))
        assert result.empty
        assert result.columns.tolist() == [
            "chain_id", "step", "first_tx_time", "src", "dst", "total_amount",
        ]


def test_duplicate_chains_and_high_degree_anchor_are_bounded():
    tx = _events([("a", "b", 5, 1), ("b", "c", 5, 2), ("c", "d", 5, 3)])
    assert len(trace(tx, pd.Index(["b", "c"]))) == 3
    assert trace(tx, pd.Index(["d"])).empty
    assert trace(tx, pd.Index([])).empty
    hub = _events([(str(i), "hub", 5, i) for i in range(1000)] +
                  [("hub", str(i), 5, 1000 + i) for i in range(1000)])
    assert len(trace(hub, pd.Index(["hub"]))) == 2
