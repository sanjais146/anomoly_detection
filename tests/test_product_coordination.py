import csv
import json

from fastapi.testclient import TestClient
import numpy as np

from phase1.api import app
from product_benchmark.baseline import OUT
from product_benchmark.coordination import (
    ACTIVITY, fixed_slots, product_inputs, recall_threshold, reference_links, training_weights,
)
from product_benchmark.coordination_experiment import Example
from product_benchmark.lifecycle import lifetime_inputs

client = TestClient(app)


def test_reference_is_temporal_and_excludes_self_and_nontraining_partners():
    end = 800000
    rows = [(end,"u","a",5.),(end-3,"u","b",4.),(end-1,"v","a",4.),(end,"v","b",5.),
            (end-2,"v","c",3.),(end,"v","ignored",2.)]
    reference = {"a","b","c"}
    expected = [2,1.,2,2,1,1.,1.5]
    dirty = rows+[(end+1,"u","c",5.),(end-28,"u","c",5.)]
    values = product_inputs(end,"a",dirty,reference_links(end,dirty,reference))
    np.testing.assert_allclose(values[len(ACTIVITY):],expected)
    assert lifetime_inputs(end,rows)==lifetime_inputs(end,rows+[(end+1,"u","a",1.)])


def test_hard_weighting_is_local_to_training_date_and_bucket():
    def row(p,d,positive,stars=5):
        x = [2.,0,0,0,0,0,0,stars]
        return Example(p,d,x,positive)
    rows = [row("a",1,1),row("b",1,0),row("b",2,0),row("c",1,0,1)]
    w = training_weights(rows,True)
    assert w[1]==2*w[2] and w[0]==w[1] and w[0]==w[3]


def test_budget_ties_and_calibration_rule():
    flags = fixed_slots(["z","a","b","y","x"],["1","1","1","2","2"],[0]*5,3)
    assert flags.tolist()==[False,True,True,False,True]
    y = np.array([0,0,1,1,1,1,1])
    scores = np.array([.2,.4,.3,.6,.7,.8,.9])
    assert recall_threshold(y,scores)==.6


def test_every_packaged_score_replays_from_raw_reviews_and_survives_future_rows():
    fixture = client.get("/product-benchmark/example").json()
    result = client.get("/product-benchmark/replay")
    result.raise_for_status()
    saved = json.loads((OUT/"coordination-validation.json").read_text())
    row = next(c for c in saved["cases"] if c["product"]==fixture["product"])
    actual = result.json()
    assert set(actual["features"])==set(row["features"])
    for k,v in actual["features"].items():
        np.testing.assert_allclose(v,row["features"][k])
    for name,model in actual["models"].items():
        np.testing.assert_allclose(model["score"],row["scores"][name],atol=1e-10)
    fixture["reviews"].append(dict(day="2020-05-01",product=fixture["product"],reviewer="future",stars=1))
    assert client.post("/product-benchmark/score",json=fixture).json()==actual


def test_reserved_and_ineligible_scoring_requests_are_rejected():
    with (OUT/"cohort.csv").open() as stream:
        reserved = next(r["asin"] for r in csv.DictReader(stream) if r["split"]=="test")
    batch = dict(as_of="2020-04-17",product=reserved,reviews=[])
    assert "reserved" in client.post("/product-benchmark/score",json=batch).json()["detail"]
    batch["product"]=reserved.lower()
    assert "reserved" in client.post("/product-benchmark/score",json=batch).json()["detail"]
    batch["product"]="unseen"
    assert client.post("/product-benchmark/score",json=batch).status_code==422
    batch["as_of"]="2019-10-01"
    assert "calibration" in client.post("/product-benchmark/score",json=batch).json()["detail"]


def test_live_scoring_rejects_changed_cohort_and_calibration(tmp_path,monkeypatch):
    from product_benchmark import api

    report = json.loads((OUT/"coordination-validation.json").read_bytes())
    (tmp_path/"coordination-validation.json").write_text(json.dumps(report))
    (tmp_path/"cohort.csv").write_bytes((OUT/"cohort.csv").read_bytes().replace(b",test",b",train",1))
    (tmp_path/"coordination.joblib").write_bytes((OUT/"coordination.joblib").read_bytes())
    monkeypatch.setattr(api,"OUT",tmp_path)
    api.deployment.cache_clear()
    fixture = json.loads((OUT/"product-example.json").read_bytes())
    assert client.post("/product-benchmark/score",json=fixture).status_code==503
    (tmp_path/"cohort.csv").write_bytes((OUT/"cohort.csv").read_bytes())
    report["methods"]["hard_graph"]["high_recall"]["calibration"]["threshold"]+=.01
    (tmp_path/"coordination-validation.json").write_text(json.dumps(report))
    assert client.post("/product-benchmark/score",json=fixture).status_code==503


def test_report_matches_raw_decisions_for_every_method():
    report = json.loads((OUT/"coordination-validation.json").read_text())
    cases = report["cases"]
    assert len({r["product"] for r in cases})==len(cases)==452
    from product_benchmark.api import deployment
    bundle,_,reserved = deployment()
    assert reserved.isdisjoint(r["product"] for r in cases)
    features = np.asarray([[r["features"][key] for key in bundle["fields"]] for r in cases])
    for name,model in bundle["models"].items():
        scores = model.predict_proba(features[:,:bundle["widths"][name]])[:,1]
        np.testing.assert_allclose(scores,[r["scores"][name] for r in cases],rtol=0,atol=1e-10)
    for name,record in report["methods"].items():
        for policy in ("balanced_f1","high_recall"):
            v = record[policy]["validation"]
            flags = [r for r in cases if r["scores"][name]>=v["threshold"]]
            tp = sum(r["recorded"] for r in flags)
            assert (len(flags),tp)==(v["flags"],v["tp"])
            assert abs(2*tp/(len(flags)+42)-v["f1"])<1e-12
            if policy=="high_recall":
                assert record[policy]["calibration"]["recall"]>=.8
        for b in (27,232):
            selected = fixed_slots([r["product"] for r in cases],[r["cutoff"] for r in cases],
                                   [r["scores"][name] for r in cases],b)
            assert selected.sum()==b
            assert sum(r["recorded"] for r,flag in zip(cases,selected) if flag)==record["at_capacity"][str(b)]
