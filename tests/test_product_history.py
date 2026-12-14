import json

import joblib
import numpy as np
import pytest
from fastapi.testclient import TestClient

from phase1.api import app
from product_benchmark.baseline import OUT
from product_benchmark.history import historical_inputs


def test_custom_run_cannot_fall_back_to_archived_inputs(tmp_path):
    from product_benchmark.history import run
    from product_benchmark.coordination_experiment import load_archive

    archive = tmp_path/"unused.zip"
    with pytest.raises(FileNotFoundError,match="preceding stages"):
        run(archive,tmp_path)
    (tmp_path/"validation.json").write_bytes((OUT/"validation.json").read_bytes())
    (tmp_path/"cohort.csv").write_bytes(b"changed")
    with pytest.raises(ValueError,match="Manifest checksum"):
        run(archive,tmp_path)
    (tmp_path/"cohort.csv").write_bytes((OUT/"cohort.csv").read_bytes())
    with pytest.raises(FileNotFoundError,match="baselines.joblib"):
        run(archive,tmp_path)
    (tmp_path/"history-validation.json").write_bytes((OUT/"history-validation.json").read_bytes())
    checkpoint = tmp_path/"different.pt"
    checkpoint.write_bytes(b"different checkpoint")
    with pytest.raises(ValueError,match="TGAT checkpoint"):
        load_archive(archive,tmp_path,checkpoint)


def test_historical_features_exclude_future_and_outside_window():
    rows = [(200,"u","a",5.),(172,"v","a",4.),(145,"w","a",3.),(89,"x","a",2.)]
    values = historical_inputs(200,rows)
    assert values[:4]==[2,0,1,111]
    assert historical_inputs(200,[*rows,(201,"future","a",1.),(88,"old","a",1.)])==values


def test_saved_history_scores_match_all_validation_products():
    report = json.loads((OUT/"history-validation.json").read_text())
    saved = joblib.load(OUT/"history.joblib")
    cases = report["cases"]
    x = [[c["features"][f] for f in saved["fields"]] for c in cases]
    np.testing.assert_allclose(saved["model"].predict_proba(x)[:,1],[c["scores"]["history_boosted"] for c in cases])
    assert "frozen tgat" in TestClient(app).get("/product-benchmark/history").text.lower()
