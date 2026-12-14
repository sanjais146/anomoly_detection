import numpy as np
import torch
from fastapi.testclient import TestClient
from phase1.api import app,load,EPOCH
from datetime import date
from phase1.history import Index,pairs
from phase1.model import IndexedTGAT,score

def test_neighborhood_cutoff_excludes_same_day_and_future_from_both_hops(monkeypatch):
    from phase1 import dashboard
    events = [(1,"alice","target",5),(2,"alice","earlier",5),
              (3,"alice","tied",5),(3,"bob","target",5),(4,"alice","later",5)]
    monkeypatch.setattr(dashboard,"load",lambda:(events,Index(events),None,None))
    client=TestClient(app)
    def ids(before):
        args={"product":"target"}
        if before:
            args["before"]=before
        return {n["id"] for n in client.get("/neighborhood",params=args).json()["nodes"]}
    assert ids("1970-01-04")=={"p:target","u:alice","p:earlier"}
    assert ids("1970-01-02")==set()
    assert ids(None)=={"p:target","u:alice","p:earlier","p:tied","p:later","u:bob"}

def test_future_and_tied_rows_cannot_change_prior_features():
    hist=[(1,"a","p",5),(1,"b","q",4),(2,"b","p",3)]
    base=Index(hist).tensor(3,"a","p")
    extended=Index(hist+[(3,"a","p",1),(4,"a","q",5)])
    np.testing.assert_equal(base,extended.tensor(3,"a","p"))
    assert not np.array_equal(base,extended.tensor(4,"a","p"))
    assert np.array_equal(Index(hist[::-1]).tensor(3,"a","p"),base)

def test_candidate_prefix_and_saturation():
    h=[(1,"a","p",5),(1,"b","q",3),(2,"c","p",2),(3,"c","q",4)]
    for policy in ["uniform","degree_matched"]:
        assert list(pairs(h,policy))==[(2,"c","p","q")]
        assert [r for r in pairs(h+[(4,"z","r",5)],policy) if r[0]<4]==list(pairs(h,policy))

def test_indexed_matches_upstream_attention_on_common_history():
    torch.manual_seed(13)
    m=IndexedTGAT(16,16)
    events=[(1,"target","other",4),(2,"peer","item",3)]
    x=torch.from_numpy(Index(events).tensor(4,"target","item"))
    u=torch.stack([x[0,0,:16],x[1,1,:16]])
    p=torch.stack([x[1,0,:16],x[0,1,:16]])
    s,_,_=m(torch.tensor([0]),torch.tensor([0]),torch.tensor([4*86400]),torch.tensor([[0,1],[1,0]]),torch.tensor([[86400.],[2*86400.]]),u,p)
    torch.testing.assert_close(m.logits(x[None]),s)

def test_http_parity_abstention_and_boundaries():
    client=TestClient(app)
    assert client.get("/").status_code==200
    assert client.get("/health").json()["status"]=="ready"
    q=client.get("/example").json()
    r=client.post("/score",json=q).json()
    events,index,m,pt=load()
    d=(date.fromisoformat(q["day"])-EPOCH).days
    x=torch.from_numpy(index.tensor(d,q["reviewer"],q["product"])[None])
    assert abs(r["score"]-score(m,x)[0])<1e-6 and r["prior_reviewer_reviews"]>0
    assert client.post("/score",json=dict(q,product="unseen")).json()["status"]=="unseen_product"
    assert client.post("/score",json=dict(q,day="1990-01-01")).status_code==422
    assert client.get("/results").json()["input_sha256"]==pt["sha256"]

def test_combined_dashboard_and_optional_payment_model(monkeypatch):
    import app.main as legacy
    client=TestClient(legacy.app)
    assert "Amazon review replay" in client.get("/").text
    monkeypatch.setattr(legacy,"get_predictor",lambda: None)
    result=client.post("/predict/ieee",json={"TransactionAmt":10,"ProductCD":"W","card1":1})
    assert result.status_code==503
def test_double_matching_requires_similar_recency_and_degree():
    from phase1.stress_test import matched_pairs
    history = [(1, "a", "stale", 5), (8, "b", "target", 4),
               (8, "c", "control", 3), (8, "d", "popular", 4),
               (8, "e", "popular", 5), (9, "new", "target", 4)]
    pairs = list(matched_pairs(history))
    assert pairs == [(9, "new", "target", "control")]
    later = history + [(10, "new", "control", 5)]
    assert [row for row in matched_pairs(later) if row[0] <= 9] == pairs


def test_stress_report_is_served_inside_dashboard():
    client = TestClient(app)
    dashboard = client.get("/")
    assert "Matched-product stress test" in dashboard.text
    report = client.get("/assets/phase1/stress-test.json").json()
    assert {row["cohort"] for row in report} == {"electronics", "february"}
    for cohort in report:
        assert cohort["metrics"]["all"]["review_pairs"] == cohort["eligible_pairs"]
        assert cohort["eligible_pairs"] <= cohort["known_product_test_reviews"]

def test_phase1_pages_exclude_later_stage_experiments():
    from app.main import app as combined_app

    client = TestClient(app)
    for path in ("/", "/product-benchmark"):
        page = client.get(path)
        page.raise_for_status()
        assert page.headers["cache-control"] == "no-store"
        assert "Phase 1 · Amazon reviews" in page.text
        assert "Seven-day watchlist" in page.text
        for fragment in ("#phase3", "#campaign-forecast", "First-campaign discovery",
                         "phase1/phase2.js", "phase1/phase3.js", "phase1/trajectory.js"):
            assert fragment not in page.text

    mounted = TestClient(combined_app)
    for path in ("/", "/product-benchmark"):
        response = mounted.get("/phase1" + path)
        response.raise_for_status()
        assert response.text == client.get(path).text
    assert client.get("/phase2/").status_code == 404
    assert client.get("/phase3/").status_code == 404
