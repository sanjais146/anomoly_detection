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

