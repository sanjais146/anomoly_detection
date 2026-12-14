"""Phase 1 Electronics reviewer history, replay and temporal safeguards."""
import pytest
from fastapi.testclient import TestClient

from phase1.api import app, load
from phase1.dashboard import iso


client = TestClient(app)


def profile(identifier):
    response = client.get("/reviewer", params={"reviewer": identifier})
    assert response.status_code == 200
    return response.json()


def test_lookup_and_explanation_match_interaction_scorer():
    user = profile("  a3p9wo6bxbsm54 ")
    assert user["reviewer"] == "A3P9WO6BXBSM54"
    assert [r["decision"] for r in user["reviews"]] == ["Flagged", "Below threshold"]
    for r in user["reviews"]:
        replay = client.post("/score", json=dict(reviewer=user["reviewer"],
                                                product=r["product"], day=r["day"])).json()
        assert r["score"] == pytest.approx(replay["score"], abs=1e-6)
        assert user["threshold"] == replay["threshold"]
        assert (r["decision"] == "Flagged") == replay["alert"]
        assert r["prior_product"] == replay["prior_product_reviews"]
        assert r["prior_reviewer"] == replay["prior_reviewer_reviews"]
        assert sum(r["attention"].values()) == pytest.approx(r["score"], abs=1e-6)
    assert user["reviews"][0]["attention"]["reviewer_effect"] == 0
    assert abs(user["reviews"][1]["attention"]["product_effect"]) > 0


def test_shared_products_match_archive_and_same_day_reviews_are_excluded():
    user = profile("A2HDTOF8222KN3")
    events, _, _, _ = load()
    reviews = user["reviews"]
    assert [(r["day"], r["product"], r["rating"]) for r in reviews] == [
        (iso(day), product, stars) for day, reviewer, product, stars in events
        if reviewer == user["reviewer"]]
    assert [r["prior_reviewer"] for r in reviews] == [0, 1, 2, 2]
    assert reviews[2]["day"] == reviews[3]["day"]
    for r in reviews[:2]:
        assert r["decision"] == "History only"
        assert r["score"] is None and r["attention"] is None
    products = {r["product"] for r in reviews}
    links = [(c["reviewer"], c["product"], c["day"]) for c in user["connections"]]
    assert sorted(links) == sorted((u, p, iso(d)) for d, u, p, _ in events
                                   if u != user["reviewer"] and p in products)
    assert len({p for u, p, _ in links if u == "A1QVS34FWGRAVG"}) == 2


def test_cold_product_stays_unscored_and_missing_reviewer_is_not_a_match():
    rows = profile("A3E7PG9CHDBICA")["reviews"]
    assert {r["decision"] for r in rows} == {"Flagged", "Below threshold", "Unseen product"}
    assert all(r["prior_reviewer"] == 0 for r in rows)
    unseen = next(r for r in rows if r["decision"] == "Unseen product")
    assert unseen["score"] is None and unseen["attention"] is None
    assert unseen["last_product_day"] is None
    for key in ["A3E7PG9", "R1", "B083DL9WTK"]:
        assert client.get("/reviewer", params={"reviewer": key}).status_code == 404
    assert client.get("/reviewer?reviewer=").status_code == 422
