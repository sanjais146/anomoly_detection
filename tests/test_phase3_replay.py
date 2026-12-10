import gzip
import json

from fastapi.testclient import TestClient

from phase1.api import app
from phase1.prepare import ROOT


def test_served_checkpoint_reproduces_its_final_development_queue():
    client = TestClient(app)
    response = client.get("/phase3/evaluation/development")
    response.raise_for_status()
    days = response.json()["days"]
    with gzip.open(ROOT/"reports/phase2/closing-batch.json.gz","rt") as stream:
        batch = json.load(stream)
    assert batch["as_of"] == days[-1]["day"]
    batch["last_alerts"] = {p:r["day"] for r in days[:-1] for p in r["queues"]["paths"]}
    response = client.post("/phase3/score",json=batch)
    response.raise_for_status()
    assert [r["product"] for r in response.json()["queue"]] == days[-1]["queues"]["paths"]


def test_score_date_guards_and_empty_batch():
    client = TestClient(app)
    batch = dict(as_of="2020-05-10",reviews=[],last_alerts={})
    assert client.post("/phase3/score",json=batch).json()["queue"] == []
    assert client.post("/phase3/score",json=dict(batch,as_of="2020-03-01")).status_code == 422
    assert client.post("/phase3/score",json=dict(batch,last_alerts={"p":batch["as_of"]})).status_code == 422

