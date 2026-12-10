import numpy as np

from phase3.trajectory import FIELDS, trajectory_inputs
from phase3.trajectory_experiment import choose
from phase3.trajectory import CANDIDATES


def test_84_day_history_changes_context_without_expanding_eligible_catalog():
    today = 200
    rows = [(today,"u","a",5.),(today-28,"v","a",2.),(today-83,"v","a",4.),
            (today-5,"w","b",4.),(today-31,"x","c",3.)]
    products,values = trajectory_inputs(today,rows)
    assert products == ["a","b"]
    assert values.shape == (2,14+len(FIELDS))
    assert np.isclose(values[0,14+FIELDS.index("observed_span")],np.log1p(83))
    assert np.isclose(values[0,14+FIELDS.index("recent_share_84")],1/3)
    _,again = trajectory_inputs(today,[*reversed(rows),(today+1,"y","a",1.),(today-84,"y","a",1.)])
    np.testing.assert_equal(values,again)
    assert not trajectory_inputs(today,[(today-28,"v","c",2.)])[0]


def test_selection_maximizes_worst_period_gain_and_ties_in_list_order():
    def make(counts):
        return {"results":{k:{"captured":n} for k,n in zip(("tree_cycle",*CANDIDATES),counts)}}
    reports = [make((10,30,12,12,11)),make((10,9,12,12,13))]
    assert choose(reports) == "trajectory_logistic"

