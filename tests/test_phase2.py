import numpy as np
import torch
from phase2.experiment import ACTIVITY, GRAPH, Ranker, daily_inputs


def test_two_hop_timing_excludes_future_and_expired_edges():
    events = [(10,"a","P",5.),(12,"a","Q",4.),(13,"b","P",3.)]
    ids, values = daily_inputs(14,events)
    ids2, changed = daily_inputs(14,[(-14,"c","R",2.), *events, (15,"b","R",5.)])
    assert ids == ids2 == ["P","Q"]
    np.testing.assert_allclose(values, changed)
    graph = values[0,len(ACTIVITY):]
    assert graph[2] == .5 and graph[-1] == 1.


def test_model_margin_is_sum_of_independently_computed_branch_outputs():
    model = Ranker(("activity","graph"))
    values = torch.zeros(3,len(ACTIVITY)+len(GRAPH))
    terms = model.components(values)
    torch.testing.assert_close(model(values),terms["activity"]+terms["graph"])
    values[:,len(ACTIVITY):] = 2
    torch.testing.assert_close(model.components(values)["activity"],terms["activity"])

def test_saved_checkpoint_and_queue_have_expected_schema_and_contributions():
    import json
    from phase2.experiment import OUT

    checkpoint = torch.load(OUT/"two-branch.pt", weights_only=True)
    assert tuple(checkpoint["fields"]) == ACTIVITY + GRAPH
    report = json.loads((OUT/"development.json").read_text())
    model = Ranker(("activity","graph"))
    model.load_state_dict(checkpoint["state"])
    day = report["days"][-1]
    for row in day["contributions"]:
        assert abs(row["margin"] - row["activity"] - row["graph"]) < 1e-5
    assert checkpoint["trained_through"] == report["folds"][-1]["trained_through"]

def test_paired_comparison_reconciles_against_both_saved_models():
    import json
    from phase2.comparison import compare
    from phase2.review import OUT, render
    from phase1.rolling_uncertainty import summarize

    report = json.loads((OUT/"development.json").read_text())
    audit = compare(report)
    stats = audit["uncertainty"]
    assert (stats["both"], stats["method_only"], stats["reference_only"]) == (4, 9, 10)
    assert audit["shared_slots"] == 16 and audit["issued"] == 165
    assert len(audit["cases"]) + audit["neither"] == 390
    assert summarize(report) == report["uncertainty"]
    for case in audit["cases"]:
        for key, method in (("combined", "two_branch"), ("activity", "activity_only")):
            alert = case[key]
            if alert:
                row = next(r for r in report["days"] if r["day"] == alert["day"])
                assert row["queues"][method][alert["slot"]-1] == case["product"]
                assert 1 <= alert["lead"] <= 7
    assert render(report) == (OUT/"review.html").read_text(encoding="utf8")

def test_muted_graph_control_has_independent_cooldown_and_equal_workload():
    import json
    from datetime import date
    from phase2.review import OUT

    report = json.loads((OUT/"development.json").read_text())
    last = {}
    for row in report["days"]:
        stamp = date.fromisoformat(row["day"]).toordinal()
        queue = row["queues"]["muted_graph"]
        assert len(set(queue)) == len(queue) == 5
        for product in queue:
            assert stamp - last.get(product, 0) >= 7
            last[product] = stamp
    assert report["results"]["muted_graph"]["captured"] == 9

def test_batch_inference_routes_and_chronology():
    from fastapi.testclient import TestClient
    from app.main import app
    client = TestClient(app)
    assert "Phase 2 investigation queue" in client.get("/phase2/").text
    assert "Performance at equal workload" in client.get("/phase2/evaluation").text
    batch = dict(as_of="2020-04-17", reviews=[
        dict(day="2020-04-17", reviewer="shared", product=f"P{i}", stars=4) for i in range(7)])
    def post(data):
        return client.post("/phase2/forecast", json=data)
    initial = post(batch).json()
    assert initial["eligible_products"] == 7 and len(initial["queue"]) == 5
    product = initial["queue"][0]["product"]
    assert abs(initial["queue"][0]["score"] - initial["queue"][0]["activity"] -
               initial["queue"][0]["graph"]) < 1e-5
    later = dict(day="2020-04-18", reviewer="future", product="future", stars=1)
    stale = dict(later, day="2020-03-20")
    assert post(dict(batch,reviews=[later,stale,*reversed(batch["reviews"])] )).json() == initial
    assert post(dict(batch,reviews=[])).json()["queue"] == []
    recent = post(dict(batch,last_alerts={product:"2020-04-11"})).json()
    assert product not in [row["product"] for row in recent["queue"]]
    assert post(dict(batch,last_alerts={product:"2020-04-10"})).json() == initial
    assert post(dict(batch,as_of="2020-04-05")).status_code == 422
    assert post(dict(batch,last_alerts={product:"2020-04-17"})).status_code == 422

def test_integrated_dashboard_rebuilds_closing_queue():
    from fastapi.testclient import TestClient
    from app.main import app
    client = TestClient(app)
    entry = client.get("/phase2/", follow_redirects=False)
    assert entry.headers["location"] == "/phase1/#campaign-forecast"
    assert "Score April 17 reviews" in client.get("/phase1/").text
    archive = client.get("/phase1/phase2/development").json()["days"][-1]
    response = client.post("/phase1/phase2/closing-replay")
    response.raise_for_status()
    live = response.json()
    assert (live["reviews_used"], live["eligible_products"]) == (16035, 2237)
    for got, expected in zip(live["queue"], archive["contributions"], strict=True):
        assert (got["product"], got["rank"]) == (expected["product"], expected["rank"])
        assert abs(got["score"]-expected["margin"]) < 1e-5

def test_consensus_order_alternates_distinct_nominations():
    from phase2.consensus import consensus_orders
    products = list("ABCDE")
    orders = consensus_orders(1, products, [0,1,2,3,4], [0,4,3,2,1])
    assert orders["interleaved"] == [0,4,1,3,2]
    assert sorted(orders["reciprocal"]) == list(range(5))
    assert orders["reciprocal"][0] == 0


def test_live_consensus_replays_its_own_archived_cooldown():
    from fastapi.testclient import TestClient
    from app.main import app
    client = TestClient(app)
    ledger = client.get("/phase1/phase2/development").json()
    for method in ("interleaved", "reciprocal", "tree_cycle", "daily_tree", "eligible_cycle", "adaptive_cycle", "tree_first", "balanced_cycle", "density", "density_cycle"):
        endpoint = f"/phase1/phase2/closing-replay?policy={method}"
        first = client.post(endpoint)
        first.raise_for_status()
        assert first.json() == client.post(endpoint).json()
        assert [r["product"] for r in first.json()["queue"]] == ledger["days"][-1]["queues"][method]
    assert client.post("/phase1/phase2/closing-replay?policy=unknown").status_code == 422

def test_boosted_pairs_share_dates_and_balance_repeated_positive_products():
    from phase2.boosted_rank import training_pairs
    products = ["positive", "other", "background"]
    data = {day:(products,np.zeros((3,14))) for day in [1,2]}
    labels = np.array([1,1,0,1,0,0], dtype=bool)
    pairs,weights = training_pairs(data,[1,2],labels)
    mass = {"positive":0., "other":0.}
    for (winner,loser),weight in zip(pairs, weights, strict=True):
        assert winner//3 == loser//3 and labels[winner] and not labels[loser]
        mass[products[winner%3]] += weight
    assert np.isclose(mass["positive"],mass["other"])

def test_cooldown_is_checked_before_each_nominator_spends_its_turn():
    from phase2.consensus import eligible_nominations
    products = list("ABCDEFG")
    orders = dict(activity_only=list(range(7)), two_branch=[0,4,3,2,1,5,6],
                  daily_tree=[6,5,4,3,2,1,0])
    selected = eligible_nominations(20,products,orders,dict(A=14,B=13))
    assert selected == [(1,"activity_only",2),(4,"two_branch",2),(2,"activity_only",3),
                        (3,"two_branch",3),(6,"daily_tree",1)]
    assert eligible_nominations(20,products,orders,dict.fromkeys(products,19)) == []

def test_metrics_and_matured_schedule_cutoff():
    from phase2.decision_metrics import confusion, choose_schedule
    metrics = confusion(2,5,4,10)
    assert (metrics["tp"],metrics["fp"],metrics["tn"],metrics["fn"]) == (2,3,3,2)
    assert np.isclose(metrics["f1"],4/9) and metrics["accuracy"] == metrics["recall"] == .5
    queues = {"tree_first":[(3,"x")]}
    assert choose_schedule(10,queues,{"x":9})[0] == "tree_cycle"
    assert choose_schedule(11,queues,{"x":9})[0] == "tree_first"

def test_capacity_endpoints_use_matching_cooldown_histories():
    from fastapi.testclient import TestClient
    from app.main import app
    client = TestClient(app)
    report = client.get("/phase1/phase2/development").json()
    for budget, policies in report["capacity"].items():
        for policy, metrics in policies.items():
            route = f"/phase1/phase2/closing-replay?policy={policy}&budget={budget}"
            response = client.post(route)
            response.raise_for_status()
            assert [r["product"] for r in response.json()["queue"]] == report["days"][-1]["capacity_queues"][budget][policy]
            assert metrics["alerts"] == len(report["days"])*int(budget)
            if budget == "5":
                assert metrics["f1"] == report["classification"]["methods"][policy]["f1"]
    assert client.post("/phase1/phase2/closing-replay?policy=tree_cycle&budget=0").status_code == 422
    assert client.post("/phase1/phase2/closing-replay?policy=daily_tree&budget=10").status_code == 422
