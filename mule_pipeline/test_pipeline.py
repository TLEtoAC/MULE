import json
import numpy as np
import pandas as pd
import pytest

from . import run, fit_review_model
from .schema import normalize, timestamps
from .evaluation import evaluate
from .validation import replay, ablate


def history():
    rows = []
    for i in range(12):
        rows += [(f"sender{i}", "relay", 100, i*10), ("relay", "sink", 99, i*10+1)]
        rows += [("pair", "friend", 50, i*10), ("friend", "pair", 50, i*10+1)]
    return pd.DataFrame(rows, columns=["src","dst","amount","time"])


def test_repeatability_and_review():
    frame = history()
    frame["label"] = frame.src.eq("relay").astype(int)
    a = run(frame, label="label", label_owner="src", budget=2, audit_size=3)
    frame["label"] = 1-frame.label
    b = run(frame.sample(frac=1, random_state=3), workers=1, budget=2)
    pd.testing.assert_frame_equal(a.verdicts,b.verdicts)
    assert a.verdicts.loc["relay","bglr_pred"]
    assert not b.verdicts.loc[["pair","friend"],"bglr_pred"].any()
    assert a.verdicts.loc["relay","risk_score"] > a.verdicts.loc["pair","risk_score"]
    assert len(a.audit_queue)==3 and not a.audit_queue.index.isin(a.verdicts.index[a.verdicts.bglr_pred]).any()
    assert a.report["evaluation"]["MANTA"]["uploaded"]["tp"] == 1
    assert not a.paths.empty
    json.dumps(a.report,allow_nan=False)


def test_mirrors_owners_and_cutoff():
    e = pd.DataFrame({"account_id":["001","002","001","002","003"],"counterparty":["002","001","002","001","x"],
        "direction":["out","in","out","in","out"],"time":[1,1,1,1,10],"amount":[2]*5})
    s = normalize(e,as_of="1970-01-01T00:00:02Z",mirrored=True)
    assert list(s.accounts)==["001","002"] and len(s.events)==2
    assert len(normalize(e).events)==5
    a = run(e,as_of="1970-01-01T00:00:02Z",mirrored=True)
    b = run(e.iloc[:4],mirrored=True)
    pd.testing.assert_frame_equal(a.verdicts,b.verdicts)


def test_missing_and_conflicts():
    raw = pd.DataFrame({"account_id":["007"], "direction":["in"]})
    r = run(raw)
    assert r.verdicts.loc["007","decision"]=="insufficient visibility"
    assert not r.verdicts.bglr_pred.any()
    assert r.features.flow_quality.eq(0).all()
    with pytest.raises(ValueError,match="direction"):
        run(raw.assign(direction="maybe"))
    with pytest.raises(ValueError,match="currency"):
        run(history().assign(currency=["X","Y"]*24))
    with pytest.raises(ValueError,match="Conflicting"):
        run(history().assign(transaction_id="a"))
    with pytest.raises(ValueError,match="Ambiguous"):
        run(history().assign(sender="x"))


def test_time_units():
    a = timestamps(pd.Series(["2024-01-01T00:00:00Z","1704067200","1704067200000",
                              "1704067200000000","1704067200000000000","bad"]))
    assert a.iloc[:-1].eq(1704067200).all() and np.isnan(a.iloc[-1])


def test_feedback_modes():
    base = run(history(), threshold=.7)
    x = base.fusion.reset_index()
    x["outcome"] = (x.account_id=="relay").astype(float)
    early = x.assign(period="1968-01-01",account_id="old-"+x.account_id)
    late = x.assign(period="1969-01-01")
    for pu in [False,True]:
        if pu:
            early.loc[early.outcome==0,"outcome"]=np.nan
        model = fit_review_model(pd.concat([early,late]), positive_only=pu)
        r = run(history(), model=json.loads(json.dumps(model)),budget=1)
        assert r.verdicts.bglr_pred.sum()<=1
        assert evaluate(r.verdicts, pd.Series({"relay":1}))["specificity"] is None
    with pytest.raises(ValueError,match="independent"):
        fit_review_model(pd.concat([late.assign(period="1968-01-01"), late]))


def test_replay_and_ablations():
    y = pd.Series({"relay":1,"friend":0,"future":1})
    points = replay(history(),{"1970-01-01T00:00:50Z":y, "1970-01-01T00:02:00Z":y})
    assert points[0]["outside_visibility"] == 1
    assert points[1]["new_owners"] is None
    assert "flow" in points[1]["score_drift"]
    result = run(history())
    tests = ablate(result,y)
    assert set(tests) == set(result.evidence) | {"full"}
    assert tests["full"]["accounts"] == 2


def test_widespread_structures_are_not_an_alert_quota():
    rng = np.random.default_rng(17)
    n = 3000
    frame = pd.DataFrame({"src":rng.integers(0,300,n),"dst":rng.integers(0,300,n),
                          "time":np.arange(n),"amount":rng.lognormal(2,1,n)})
    result = run(frame)
    # Smoke guard against the whole background being promoted to high risk.
    assert result.verdicts.bglr_pred.mean() < .1
    assert not run(history(),budget=0).verdicts.bglr_pred.any()


def test_single_owner_with_external_parties():
    result = run(history(), owners=["relay"])
    assert result.verdicts.index.tolist() == ["relay"]
    assert result.verdicts.loc["relay","bglr_pred"]
    assert not run(history(), owners=["friend"]).verdicts.bglr_pred.any()
