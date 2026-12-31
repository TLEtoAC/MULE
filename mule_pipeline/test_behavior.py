import numpy as np
import pandas as pd

from mule_pipeline.behavior import analyze


def _score(rows, ids=("a",)):
    return analyze(pd.DataFrame(rows, columns=["src", "dst", "amount", "time"]),
                   pd.Index(ids, name="owner"))


def test_no_history_or_only_self_transfers():
    for rows in ([], [("a", "a", 10, 1)]):
        result = _score(rows)
        assert result.at["a", "role_name"] == "unknown"
        assert result.at["a", "benign_name"] == "unresolved"
        assert (result.select_dtypes("number") == 0).all().all()


def test_conduit_and_accumulator_with_external_parties():
    result = _score([("p", "a", 10, 0), ("a", "q", 10, 1), ("p", "b", 50, 2)],
                    ("b", "a", "c"))
    assert result.index.tolist() == ["b", "a", "c"]
    assert result.role_name.tolist() == ["accumulator", "conduit", "unknown"]
    assert result.role_conduit.tolist() == [0., 1., 0.]
    assert result.at["b", "temporal_quality"] == 0


def test_missing_endpoints_do_not_create_shared_contacts():
    result = _score([("", "a", np.nan, np.nan), ("a", "", np.nan, np.nan)])
    assert result.at["a", "role_reciprocity_benign"] == 0
    assert result.at["a", "role_quality"] == 0
    assert result.at["a", "benign_score"] == 0
    assert result.at["a", "temporal_quality"] == 0


def test_multi_scale_role_change_and_scale_invariance():
    rows = ([("p", "a", 10, i) for i in range(16)]
            + [("a", str(i), 100, 16 + i * .1) for i in range(16)])
    result = _score(rows)
    assert result.at["a", "temporal_role_shift"] > .8
    assert result.at["a", "temporal_change_support"] > .99
    assert result.at["a", "temporal_value_shift"] > .6
    assert result.at["a", "temporal_new_contacts"] > .7
    assert result.at["a", "temporal_activation"] > 0
    changed_units = _score([(s, d, v * 50, t * 60 + 1000) for s, d, v, t in rows])
    pd.testing.assert_frame_equal(result, changed_units, atol=1e-7)


def test_recurring_exchanges_and_tied_times():
    rows = [(s, d, 100, t) for t in range(12)
            for s, d in [("a", "b"), ("b", "a")]]
    result = _score(rows)
    assert result.at["a", "benign_name"] == "mutual exchange"
    assert result.at["a", "benign_score"] > .8
    assert result.at["a", "role_cadence_benign"] > .8
    assert result.at["a", "role_conduit"] == 0
    assert result.at["a", "temporal_role_shift"] == 0
    assert result.at["a", "temporal_change_support"] == 0
    pd.testing.assert_frame_equal(result, _score(rows[::-1]))
    simultaneous = _score([(s, d, v, 0.) for s, d, v, t in rows])
    assert simultaneous.at["a", "temporal_quality"] == 0
    assert simultaneous.at["a", "role_cadence_benign"] == 0


def test_subsetting_accounts_does_not_change_individual_evidence():
    rows = [("e", "x", 2, 3), ("e", "x", 2, 4), ("e", "x", 2, 5),
            ("a", "x", 10, 7), ("x", "a", 10, 8), ("a", "y", 3, 9)]
    subset = _score(rows)
    full = _score(rows, ("x", "e", "y", "a"))
    pd.testing.assert_frame_equal(subset, full.loc[["a"]])
