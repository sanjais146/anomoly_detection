from datetime import date
import json

import numpy as np
from fastapi.testclient import TestClient

from phase1.api import app
from phase3.discovery import issue, training_states
from phase3.discovery_api import DiscoveryBatch, known_cases
from phase3.experiment import OUT


def test_registry_visibility_requires_both_confirmation_and_delay():
    batch = DiscoveryBatch(as_of="2020-05-20",reviews=[],confirmations={
        "known":{"recruitment_day":"2020-05-12","available_on":"2020-05-20"},
        "future":{"recruitment_day":"2020-05-01","available_on":"2020-05-21"},
        "recent":{"recruitment_day":"2020-05-13","available_on":"2020-05-13"}})
    assert known_cases(batch)=={"known"}


def test_registry_filters_only_registry_policies_and_cooldown_still_applies():
    products = list("abcdefgh")
    ranks = [list(range(8))]*2
    last = {"c":99}
    select = lambda policy: [products[i] for i,_ in issue(100,products,ranks,last.copy(),policy,{"a"})]
    assert select("tree_cycle")==select("three_state")==list("abdef")
    assert select("registry_phase2")==select("registry_three_state")==list("bdefg")


def test_labels_separate_already_recruited_from_later_recruitment():
    states = training_states([100],{100:(list("abcde"),)},{"a":100,"b":101,"c":107,"d":108})
    np.testing.assert_equal(states,[2,1,1,0,0])


def test_packaged_models_reproduce_all_final_queues():
    client = TestClient(app)
    for prefix,period in (("discovery","may"),("trajectory","fresh")):
        report = client.get(f"/phase3/{prefix}/evaluation/{period}").json()
        policies = report["results"] if prefix=="discovery" else [report["selected"]]
        for policy in policies:
            response = client.get(f"/phase3/{prefix}/closing-replay",params={"policy":policy})
            response.raise_for_status()
            assert [r["product"] for r in response.json()["queue"]]==report["days"][-1]["queues"][policy]


def test_unseen_batch_uses_only_caller_confirmations_and_eligible_reviews():
    client = TestClient(app)
    batch = dict(as_of="2020-06-01",reviews=[
        dict(day="2020-05-31",reviewer="u",product="a",stars=5),
        dict(day="2020-06-02",reviewer="v",product="future",stars=4)],
        confirmations={"a":{"recruitment_day":"2020-05-01","available_on":"2020-06-01"}})
    call = lambda policy: client.post("/phase3/discovery/score",json=batch,params={"policy":policy}).json()
    assert [r["product"] for r in call("three_state")["queue"]]==["a"]
    assert call("registry_three_state")["queue"]==[]
    batch["confirmations"]={}
    assert [r["product"] for r in call("registry_three_state")["queue"]]==["a"]


def test_archived_discovery_queues_obey_budget_cooldown_and_metric_definitions():
    for period in ("winter","may","development"):
        report = json.loads((OUT/f"discovery-{period}.json").read_text())
        for policy,summary in report["results"].items():
            previous,hits = {},set()
            positives = 0
            for row in report["days"]:
                day = date.fromisoformat(row["day"]).toordinal()
                queue = row["queues"][policy]
                assert len(set(queue)) == len(queue) == 5
                for product in queue:
                    assert day-previous.get(product,-100000) >= 7
                    previous[product] = day
                    record = report["outcomes"].get(product)
                    if record and 1 <= date.fromisoformat(record).toordinal()-day <= 7:
                        hits.add(product)
                        positives += 1
            assert len(hits) == summary["captured"]
            assert summary["alerts"] == 5*len(report["days"])
            c = report["classification"]
            m = c["methods"][policy]
            assert m["tp"] == positives
            assert m["recall"] == positives/c["labeled_positive_days"]
            assert m["f1"] == 2*positives/(summary["alerts"]+c["labeled_positive_days"])

