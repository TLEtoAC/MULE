import numpy as np
import pandas as pd
import pytest

from .gnn import analyze

torch = pytest.importorskip("torch")


def _history():
    return pd.DataFrame([(str(i), str((i+1) % 8), float(k)) for i in range(8)
                         for k in range(10)], columns=["src", "dst", "time"])


def test_forecast_tied_clocks_and_unsupported_endpoints():
    frame = _history()
    accounts = pd.Index(["1", "3", "absent"])
    assert not analyze(frame.assign(time=0.), accounts).to_numpy().any()
    assert not analyze(frame.assign(time=np.nan), accounts).to_numpy().any()
    assert not analyze(frame.assign(dst=""), accounts).to_numpy().any()
    assert not analyze(frame[frame.src == "1"], accounts).to_numpy().any()


def test_holdout_changes_do_not_update_other_embeddings():
    frame = _history()
    accounts = pd.Index(["0", "1", "2", "absent"])
    before = torch.random.get_rng_state()
    result = analyze(frame, accounts)
    assert torch.equal(before, torch.random.get_rng_state())
    assert (result.iloc[:3].link_quality > 0).all()
    assert result.loc["absent"].sum() == 0
    assert result.ge(0).all().all() and result.le(1).all().all()
    pd.testing.assert_frame_equal(result, analyze(frame.sample(frac=1., random_state=4), accounts),
                                  check_exact=True)
    frame.loc[(frame.time >= 8) & (frame.src == "1"), "dst"] = "4"
    changed = analyze(frame, accounts)
    assert changed.at["0", "link_surprise"] == result.at["0", "link_surprise"]
    assert changed.at["1", "link_surprise"] > result.at["1", "link_surprise"]
