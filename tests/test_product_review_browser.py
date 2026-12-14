"""Exercise navigation in the generated report when Playwright Chromium is installed."""
import json
import re

import pytest

from product_benchmark.baseline import OUT
from product_benchmark.coordination_review import build_review


def test_bundled_dashboard_matches_source_and_predictions(tmp_path):
    generated = tmp_path/"dashboard.html"
    build_review(json.loads((OUT/"coordination-validation.json").read_bytes()),generated,
                 json.loads((OUT/"score-evidence.json").read_bytes()))
    assert generated.read_text(encoding="utf8")==(OUT/"coordination-review.html").read_text(encoding="utf8")


@pytest.fixture
def browser_page(tmp_path, monkeypatch):
    playwright = pytest.importorskip("playwright.sync_api")
    monkeypatch.chdir(tmp_path)
    with playwright.sync_playwright() as driver:
        try:
            browser = driver.chromium.launch()
        except playwright.Error as error:
            if "Executable doesn't exist" in str(error):
                pytest.skip("Install Playwright Chromium to run the browser check")
            raise
        try:
            yield browser.new_page(),playwright.expect
        finally:
            browser.close()


def test_offline_case_navigation_preserves_workload_and_available_controls(browser_page):
    page,expect = browser_page
    page.goto((OUT / "coordination-review.html").as_uri())
    page.locator("#model").select_option("additive_graph")
    expect(page.locator('nav a[data-page="live"]')).to_be_hidden()
    page.get_by_role("link", name="Investigation capacity").click()
    page.locator("#budget").select_option("232")
    page.get_by_role("link", name="Product explorer", exact=True).first.click()
    case_link = page.locator("#queue tbody a").first
    product = case_link.inner_text()
    case_link.click()
    expect(page).to_have_url(re.compile(r"#decision\?"))
    page.reload()
    expect(page.locator("#budget")).to_have_value("232")
    expect(page.locator("#facts")).to_contain_text(product)
    skip = page.get_by_role("link", name="Skip to page content")
    skip.focus()
    skip.press("Enter")
    expect(page.locator("#screen-title")).to_be_focused()
    expect(page.locator("#decision")).to_be_visible()


def test_bookmarks_keep_model_context_visible(browser_page):
    page,expect = browser_page
    url=(OUT/"coordination-review.html").as_uri()
    for view in ("overview","simulation","workload","explorer","decision","diagnostics","protocol"):
        page.goto(url+"#"+view)
        page.reload()
        expect(page.locator("#"+view)).to_be_visible()
        expect(page.locator("#screen-title")).to_be_in_viewport()
    page.set_viewport_size({"width":375,"height":810})
    page.goto(url+"#overview?model=additive_graph&rule=balanced_f1")
    expect(page.locator("#active-rule")).to_have_text("Additive · coordination · Highest calibration F1")
    expect(page.locator("#model")).to_be_hidden()
    page.locator("#settings-toggle").click()
    expect(page.locator("#model")).to_be_visible()


def test_live_service_failure_clears_stale_scores_and_allows_retry(browser_page):
    from fastapi.testclient import TestClient
    from phase1.api import app

    page,expect = browser_page
    url="http://127.0.0.1:8011/product-benchmark"
    page.route(url,lambda route:route.fulfill(path=str(OUT/"coordination-review.html")))
    result = TestClient(app).get("/product-benchmark/replay").json()
    page.route(url+"/replay",lambda route:route.fulfill(json=result))
    page.goto(url+"#live")
    for failure,message in [(lambda route:route.abort(),"Could not reach"),
                            (lambda route:route.fulfill(json={}),"incomplete")]:
        page.locator("#rerun").click()
        expect(page.locator("#live-models tbody tr")).to_have_count(6)
        page.route(url+"/replay",failure,times=1)
        page.locator("#rerun").click()
        expect(page.locator("#live-result")).to_contain_text(message)
        expect(page.locator("#live-models tbody tr")).to_have_count(0)


def test_review_questions_link_real_cases_and_explain_scores(browser_page):
    page,expect=browser_page
    page.goto((OUT/"coordination-review.html").as_uri()+"#decision?product=B083DL9WTK")
    page.locator("#explain-score").click()
    expect(page.locator("#qa-summary")).to_contain_text("B083DL9WTK")
    expect(page.locator(".effects button")).to_have_count(3)
    page.locator("#present").click()
    expect(page.locator(".sidebar")).to_be_hidden()
    page.locator('[data-topic="graph"]').click()
    expect(page.locator(".qa-network button")).to_have_count(18)
    page.get_by_role("button",name="R3",exact=True).click()
    expect(page.locator(".qa-detail")).to_contain_text("R3 reviewed B083DL9WTK on 2020-02-22")
    page.keyboard.press("Escape")
    expect(page.locator(".sidebar")).to_be_visible()
    page.reload()
    expect(page.locator(".qa-network button")).to_have_count(18)
    page.locator("#ask-text").fill("Show a false negative")
    page.locator("#ask-text").press("Enter")
    expect(page.locator('[data-group="fn"]')).to_have_attribute("aria-pressed","true")
    page.locator(".qa-examples a").click()
    expect(page.locator("#alert")).to_have_text("Below threshold")
    page.locator("#reveal").click()
    expect(page.locator("#outcome")).to_contain_text("A first recruitment post was recorded")


def test_review_threshold_is_local_and_search_handles_unknowns(browser_page):
    page,expect=browser_page
    page.goto((OUT/"coordination-review.html").as_uri()+"#questions?topic=threshold")
    page.locator("#qa-slider").press("Home")
    expect(page.locator("#qa-visual .qa-stats strong").first).to_have_text("0")
    page.locator('[data-topic="metrics"]').click()
    expect(page.locator("#qa-summary")).to_contain_text("240 alerts")
    page.locator("#ask-text").fill("How do you calculate accuracy?")
    page.locator("#ask-text").press("Enter")
    expect(page.locator(".qa-detail")).to_contain_text("(37 + 207) / 452")
    page.locator("#ask-text").fill("What is the weather?")
    page.locator("#ask-text").press("Enter")
    expect(page.locator("#ask-note")).to_contain_text("No matching topic")
    page.locator('[data-topic="why"]').click()
    page.locator("#model").select_option("frozen_tgat")
    expect(page.locator(".effects")).to_have_count(0)
    expect(page.locator("#qa-visual")).to_contain_text("no per-feature breakdown")
    page.locator("#ask-text").fill("ADXWFVYNHNDHA")
    page.locator("#ask-text").press("Enter")
    expect(page.locator("#ask-note")).to_contain_text("local Phase 1 server")


def test_reviewer_lookup_replay_shared_products_and_recovery(browser_page):
    from fastapi.testclient import TestClient
    from phase1.api import app

    page, expect = browser_page
    origin = "http://127.0.0.1:8011"
    client = TestClient(app)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))

    def local_service(route):
        request = route.request
        response = client.request(request.method, request.url.removeprefix(origin),
                                  content=request.post_data_buffer,
                                  headers={"Content-Type": "application/json"})
        route.fulfill(status=response.status_code, body=response.content,
                      content_type=response.headers.get("content-type"))

    page.route(origin + "/**", local_service)
    find = page.locator
    page.goto(origin + "/product-benchmark#questions")
    find("#ask-text").fill("Show reviewer A3P9WO6BXBSM54")
    find("#ask-text").press("Enter")
    expect(find("#rv-report")).to_be_visible(timeout=15000)
    expect(find(".rv-score strong")).to_have_text("0.8889")
    find("#rv-decision summary").click()
    expect(find("#rv-decision details")).to_contain_text("Product-side messages")
    find(".rv-event").last.click()
    expect(find(".rv-score strong")).to_have_text("0.0313")
    page.reload()
    expect(find("#rv-decision")).to_contain_text("Below threshold")
    page.get_by_role("button", name="Replay score").click()
    expect(find("#answer .score")).to_have_text("0.0313")
    find('[data-tab="reviewer"]').click()
    expect(find(".rv-score strong")).to_have_text("0.0313")
    find('[data-reviewer="A2HDTOF8222KN3"]').click()
    expect(find(".rv-dates")).to_have_count(2)
    expect(find(".rv-map .rv-related")).to_have_count(2)
    find("#rv-network .rv-actions button").last.click()
    expect(find("#rv-network .rv-actions")).to_contain_text("7–12")
    find("#rv-scope").select_option("before")
    expect(find("#rv-product option")).to_have_count(4)  # All, two earlier and selected.
    expect(find("#rv-product")).not_to_contain_text("B000001OKH")
    find(".rv-event").first.click()
    expect(find("#rv-decision")).to_contain_text("History only")
    expect(find(".rv-score")).to_have_count(0)
    expect(find("#rv-product option")).to_have_count(2)
    find("#rv-id").fill("R1")
    expect(find("#rv-report")).to_be_hidden()
    find("#rv-id").press("Enter")
    expect(find("#rv-status")).to_contain_text("No matching Electronics reviewer")
    find('[data-reviewer="A3E7PG9CHDBICA"]').click()
    expect(find("#rv-table")).to_contain_text("Unseen product")
    find("#rv-id").fill("A1ISUNUWG0K02V")
    find("#rv-id").press("Enter")
    expect(find(".rv-record")).to_have_count(8)
    expect(find(".rv-legend")).to_be_hidden()
    find(".rv-record").first.click()
    expect(find(".rv-record").first).to_have_attribute("aria-pressed","true")
    expect(find("#rv-decision")).to_contain_text("History only")
    page.set_viewport_size({"width": 375, "height": 800})
    assert find(".content-scroll").evaluate("e => e.scrollWidth <= e.clientWidth")
    expect(find("#error")).to_be_empty()
    assert not errors
