"""Regression checks for label maturity, queue continuity and the shipped lookup."""
from datetime import date
import hashlib
import json

import numpy as np
from fastapi.testclient import TestClient

from phase1.api import app
from phase1.rolling_forecast import OUTPUT, within_day_pairs

client = TestClient(app)


def test_within_day_rank_examples_never_cross_day_boundary():
    x = np.array([[1001.],[1000.],[3.],[15.]])
    delta, target = within_day_pairs(x,np.array([True,False,False,True]),[2,2])
    np.testing.assert_array_equal(delta.ravel(),[1,12,-1,-12])
    np.testing.assert_array_equal(target,[1,1,0,0])


def test_continuous_queue_accounting_and_final_period_comparators():
    report = json.loads(OUTPUT.read_text())
    digest = hashlib.sha256(json.dumps([(d["day"],d["queues"]) for d in report["days"]],
                                       sort_keys=True,separators=(",",":")).encode()).hexdigest()
    assert digest == report["queue_sha256"]
    for fold in report["folds"]:
        end = date.fromisoformat(fold["train_end"]).toordinal()
        assert end+7 == date.fromisoformat(fold["matured_through"]).toordinal()
        assert end+7 < date.fromisoformat(fold["start"]).toordinal()
    for method,result in report["results"].items():
        last,hits = {},{}
        for entry in report["days"]:
            day = date.fromisoformat(entry["day"]).toordinal()
            selected = entry["queues"][method]
            assert len(set(selected)) == len(selected) == report["budget"]
            for p in selected:
                assert day-last.get(p,0) >= report["cooldown"]
                last[p] = day
                if p in report["outcomes"]:
                    lead = date.fromisoformat(report["outcomes"][p]).toordinal()-day
                    if 1<=lead<=7:
                        hits.setdefault(p,lead)
        assert len(hits) == result["captured"]
        assert np.median(list(hits.values())) == result["median_lead"]
        assert result["captured"]+result["missed"] == len(report["outcomes"])
        assert result["alerts"] == report["budget"]*len(report["days"])
    frozen = json.loads((OUTPUT.parent/"early-warning.json").read_text())
    for method in ("volume","overlap","fusion","tgat"):
        assert report["april_reset"]["results"][method] == frozen["results"][method]


def test_rank_lookup_returns_history_only_through_request_day():
    report = json.loads(OUTPUT.read_text())
    for fold in report["folds"]:
        entry = next(d for d in report["days"] if d["day"]==fold["start"])
        for slot,p in enumerate(entry["queues"]["pairwise"],1):
            query = {"day":entry["day"],"product":p.lower()}
            response = client.get("/forecast/product",params=query)
            assert response.status_code==200
            body=response.json()
            exp=entry["explanations"][p]
            assert body["product"]==p and body["as_of"]==entry["day"]
            assert all(d["day"]<=entry["day"] for d in body["trace"])
            assert body["trace"][-1]["slot"]==slot
            assert body["trace"][-1]["rank"]==exp["rank"]
            assert abs(sum(body["evidence"]["contributions"].values())-exp["margin"])<1e-10
    missing = client.get("/forecast/product",params={"day":report["start"],"product":"UNKNOWN"}).json()
    assert missing["trace"]==[] and missing["evidence"] is None
    assert client.get("/forecast/product",params={"day":report["start"],"product":"  "}).status_code==422
    assert client.get("/forecast/product",params={"day":"2020-05-01","product":"UNKNOWN"}).status_code==422


def test_whole_candidate_index_matches_release_and_resampling():
    from phase1.verify_rolling import verify
    report = json.loads(OUTPUT.read_text())
    result = verify()
    assert result["candidate_rows"] == sum(d["risk_set"] for d in report["days"])
    assert result["queue_sha256"] == report["queue_sha256"]


def test_recent_alert_is_blocked_across_a_refit_boundary():
    report = json.loads(OUTPUT.read_text())
    boundary=report["folds"][1]["start"]
    i=next(i for i,d in enumerate(report["days"]) if d["day"]==boundary)
    prior=report["days"][i-1]
    for p in prior["queues"]["pairwise"]:
        r=client.get("/forecast/product",params={"product":p,"day":boundary}).json()
        if r["evidence"]:
            assert r["trace"][-1]["cooldown"] and r["trace"][-1]["slot"] is None
            break
    else:
        raise AssertionError("No previous alert eligible on this boundary")


def test_csv_download_keeps_outcomes_opt_in():
    import csv
    import io
    original = client.get("/forecast/ledger.csv")
    scored = client.get("/forecast/ledger.csv?outcomes=true")
    assert original.status_code==scored.status_code==200
    assert "attachment" in original.headers["content-disposition"]
    reader = csv.DictReader(io.StringIO(original.text))
    predictions = list(reader)
    assert "lead_days" not in reader.fieldnames
    evaluated = list(csv.DictReader(io.StringIO(scored.text)))
    assert len(predictions)==len(evaluated)==33*7*5
    folds = json.loads(OUTPUT.read_text())["folds"]
    for forecast,review in zip(predictions,evaluated):
        assert all(review[k]==v for k,v in forecast.items())
        cutoff = next(f["train_end"] for f in folds if f["start"]<=forecast["forecast_day"]<=f["end"])
        assert forecast["trained_through"] == (cutoff if forecast["detector"] in ("pointwise","pairwise","boosted") else "")
        if review["lead_days"]:
            assert 1<=int(review["lead_days"])<=7 and review["recorded_post_within_horizon"]>review["forecast_day"]
        else:
            assert review["recorded_post_within_horizon"]==""
