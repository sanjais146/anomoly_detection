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
