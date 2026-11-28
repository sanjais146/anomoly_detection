import json
from datetime import date

from phase1.campaign import OUTPUT, Window, evaluate


def test_degree_adjustment_and_removal():
    events = [(1, u, p, 5) for u in ("a", "b", "c") for p in ("x", "y")]
    events.extend([(2, "c", "z", 4), (3, "a", "x", 4)])
    w = Window(events)
    raw, best = w.inspect("x")
    assert raw == 3 and best["weighted"] == 2.5
    evidence = w.evidence("x", best)
    rebuilt = Window([event for event in events if event[1] != "a"])
    assert evidence["without_score"] == rebuilt.inspect("x")[1]["score"]
    assert len(evidence["reviewers"]) == 3


def test_detection_horizon_and_misses():
    result = evaluate([(9,"a"),(17,"a"),(16,"b"),(10,"c")],dict.fromkeys("abcd",10))
    assert (result["captured"],result["missed"],result["median_detected_delay"]) == (2,2,3)


def test_release_budget_cooldown_and_evidence_dates():
    replay = json.loads(OUTPUT.read_text())
    last = {}
    for d in replay["days"]:
        day = date.fromisoformat(d["day"]).toordinal()
        assert len(d["queue"]) == replay["budget"]
        for item in d["queue"]:
            p = item["product"]
            assert day-last.get(p,0) >= replay["cooldown"]
            last[p] = day
            if item["evidence"]:
                for r in item["evidence"]["reviewers"]:
                    for stamp in (r["focal_day"],r["partner_day"]):
                        assert 0 <= day-date.fromisoformat(stamp).toordinal() < replay["window"]
    assert all(r["alerts"] == len(replay["days"])*replay["budget"] for r in replay["results"].values())


def test_capacity_replays_and_missed_campaign_partition():
    replay = json.loads(OUTPUT.read_text())
    standard = replay["results"]["adjusted_overlap"]
    assert replay["workload"][str(replay["budget"])] == replay["results"]
    assert sum(replay["miss_reasons"].values()) == standard["missed"]
    for slots, methods in replay["workload"].items():
        for r in methods.values():
            assert r["alerts"] <= int(slots) * len(replay["days"])
            assert r["captured"] + r["missed"] == standard["campaigns"]
