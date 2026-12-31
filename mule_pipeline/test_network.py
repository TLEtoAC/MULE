import numpy as np
import pandas as pd

from .network import analyze, propagate


def _events(*rows):
    return pd.DataFrame(rows, columns=["src", "dst", "time"]).assign(amount=1.)


def test_unknown_endpoints_and_missing_times_are_not_edges_or_clocks():
    events = _events(("a", "", 1), ("", "b", 2), ("b", "b", 3), ("c", "d", np.nan))
    owners = pd.Index(["a", "b", "c", "d", "absent"])
    view = analyze(events, owners)
    assert view.index.equals(owners) and np.isfinite(view).all().all()
    assert not view.loc[["a", "b", "absent"]].to_numpy().any()
    assert not view.graph_ordered_bridge.any()
    assert not propagate(events, pd.Series([1., 0., 1., 0., 0.], index=owners)).any()
    assert not analyze(events.iloc[:0], owners).to_numpy().any()


def test_role_order_direction_and_devices():
    events = _events(("outside", "bridge", 1), ("bridge", "other", 2),
                     ("refund", "store", 3), ("store", "refund", 4))
    events["device"] = ["d", "d", None, None]
    view = analyze(events, pd.Index(["bridge", "store"]))
    assert view.loc["bridge", "graph_ordered_bridge"] == 1.
    assert view.loc["bridge", "coordination_device"] == 1.
    assert view.loc["store", "graph_ordered_bridge"] == 0.
    assert view.loc["store", "coordination_device"] == 0.


def test_repeated_rare_overlap_and_parallel_activity():
    rows = [(f"a{i}", f"p{i}-{k}", 10_000*i + 10*k)
            for i in range(30) for k in range(8)]
    rows += [(f"b{i}", f"p{i}-{k}", 10_000*i + 10*k)
             for i in range(30) for k in range(8)]
    view = analyze(_events(*rows), pd.Index(["a1", "b1"]))
    assert (view.coordination_shared_partners > .99).all()
    assert (view.coordination_synchrony > .99).all()
    hub = _events(*[(f"a{i}", "public", k) for i in range(100) for k in range(6)])
    assert not analyze(hub, pd.Index(["a1", "a2"])).coordination_shared_partners.any()


def test_path_decay_and_order():
    scores = pd.Series({"a": .99, "b": .25, "c": .1})
    forward = _events(("a", "b", 1), ("b", "c", 2))
    tied = forward.assign(time=1.)
    reversed_time = forward.assign(time=[2., 1.])
    leads = propagate(forward, scores)
    assert leads["a"] == 0.
    assert 0 < leads["c"] < leads["b"] < 1
    assert leads["c"] > propagate(tied, scores)["c"]
    assert propagate(tied, scores)["c"] == propagate(reversed_time, scores)["c"]
    assert propagate(forward, scores[::-1]).sort_index().equals(leads)
    # Unknown intermediaries can carry a path but cannot become output rows.
    indirect = propagate(forward, scores[["a", "c"]] * [1., 0.])
    assert indirect.index.tolist() == ["a", "c"] and indirect["c"] > 0.


def test_device_evidence_survives_missing_destination():
    events = _events(("a", "", 1), ("b", "", 3)).assign(device="same")
    result = analyze(events, pd.Index(["a", "b"]))
    assert not result.graph_quality.any()
    assert (result.coordination_quality > 0).all()
    assert (result.coordination_device == 1.).all()
