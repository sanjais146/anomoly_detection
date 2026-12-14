import csv
from datetime import date, timedelta
import hashlib
import json
import joblib
import numpy as np
from fastapi.testclient import TestClient

from phase1.api import app
from product_benchmark.baseline import ENDS, FIELDS, OUT, SPLITS, inputs, window


def test_asof_inclusion_and_future_invariance():
    d = date(2020,1,1)
    rows = [(d,"a",5.),(d-timedelta(days=27),"b",3.)]
    result = inputs(d,rows)
    assert result[:4]==[2,2,2,0]
    assert inputs(d,rows+[(d+timedelta(days=1),"c",1.),(d-timedelta(days=28),"d",2.)])==result
    assert inputs(d,[]) is None


def test_manifest_disjointness_and_saved_predictions():
    report = json.loads((OUT/"validation.json").read_text())
    manifest = OUT/"cohort.csv"
    assert hashlib.sha256(manifest.read_bytes()).hexdigest()==report["manifest_sha256"]
    with manifest.open() as f:
        rows = list(csv.DictReader(f))
    assert len({r["asin"] for r in rows})==len(rows)
    for r in rows:
        i = window(r["asin"])
        assert (r["cutoff"],r["split"])==(ENDS[i].isoformat(),SPLITS[i])
    assert {r["asin"] for r in rows if r["split"]=="validation"}=={r["product"] for r in report["cases"]}
    saved = joblib.load(OUT/"baselines.joblib")
    x = np.asarray([[c["features"][k] for k in FIELDS] for c in report["cases"]])
    for name,model in saved["models"].items():
        np.testing.assert_allclose(model.predict_proba(x)[:,1],[c["scores"][name] for c in report["cases"]])
    response = TestClient(app).get("/product-benchmark")
    assert response.status_code==200 and "Reveal recorded outcome" in response.text
