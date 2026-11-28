import json
from datetime import date

import numpy as np

from phase1.early_warning import ROOT, TRAIN, VALID, TEST, lead, metrics, snapshot


def test_forecast_horizon_and_label_maturity():
    posts = {"today":10, "tomorrow":11, "end":17, "late":18}
    assert [lead(10,p,posts) for p in posts] == [None,1,7,None]
    assert TRAIN[-1]+7 < VALID[0] and VALID[-1]+7 < TEST[0]
    assert metrics([(10,"end"),(11,"end")],posts,range(10,12)) == {
        "campaigns":3,"captured":1,"missed":2,"median_lead":7,"alerts":2}


def test_snapshot_excludes_future_and_expired_edges():
    rows = [(9,"u","p",4),(10,"v","p",5)]
    first = snapshot(10,rows)
    changed = snapshot(10,[(-18,"a","expired",1),*rows,(11,"v","future",3)])
    assert first[0] == changed[0] == ["p"]
    np.testing.assert_equal(first[1],changed[1])
    assert first[2] == changed[2]


def test_saved_watchlist_outcomes_and_budget():
    path = ROOT/"frontend/phase1/early-warning.json"
    data = json.loads(path.read_text())
    posts = {p:date.fromisoformat(stamp).toordinal() for p,stamp in data["outcomes"].items()}
    alerts, last = [], {}
    for d in data["days"]:
        day = date.fromisoformat(d["day"]).toordinal()
        assert len(d["queue"]) == 5
        for q in d["queue"]:
            p = q["product"]
            assert day-last.get(p,0) >= 7
            assert q["last_review"] <= d["day"]
            last[p] = day
            alerts.append((day,p))
    bounds = [date.fromisoformat(s).toordinal() for s in data["test"]]
    assert metrics(alerts,posts,range(bounds[0],bounds[1]+1)) == data["results"]["learned"]
    assert len(posts) == data["results"]["learned"]["campaigns"]


def test_forecast_audit_matches_frozen_ledgers_and_outcomes():
    base = ROOT/"frontend/phase1"
    audit = json.loads((base/"forecast-audit.json").read_text())
    frozen = json.loads((base/"early-warning.json").read_text())
    for name, days in audit["ledger"].items():
        first = {}
        last = {}
        for stamp, products in sorted(days.items()):
            day = date.fromisoformat(stamp).toordinal()
            assert len(set(products)) == len(products) == 5
            for p in products:
                assert day-last.get(p,0) >= 7
                last[p] = day
                if p in frozen["outcomes"] and 1 <= date.fromisoformat(frozen["outcomes"][p]).toordinal()-day <= 7:
                    first.setdefault(p,stamp)
        assert first == audit["first_warnings"][name]
        assert len(first) == frozen["results"][name]["captured"]
    assert sum(audit["misses"].values()) == frozen["results"]["learned"]["missed"]
    assert audit["misses"]["outside_risk_set"] == len(frozen["outcomes"])-frozen["eligible_campaigns"]
    for d in frozen["days"]:
        assert audit["ledger"]["learned"][d["day"]] == [q["product"] for q in d["queue"]]
        for q in d["queue"]:
            case = audit["cases"][d["day"]][q["product"]]
            assert case["history"][-1][:3] == [d["day"],q["recent"],q["previous"]]
            assert all(row[0] <= d["day"] for row in case["history"])
            if not q["shared"]:
                assert case["score"] == case["scenarios"]["coordination"]
    distribution = audit["random"]
    assert sum(distribution["histogram"].values()) == distribution["trials"]
    assert sum(int(k)*v for k,v in distribution["histogram"].items())/distribution["trials"] == distribution["mean"]
