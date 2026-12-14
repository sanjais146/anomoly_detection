"""Build the standalone Phase 1 product review from its archived validation report."""
import base64
import json
from pathlib import Path
from product_benchmark.review_evidence import report_id


def build_review(report, path, evidence=None):
    if evidence is None:
        evidence = json.loads((path.parent/"score-evidence.json").read_bytes())
    if evidence["report_id"]!=report_id(report):
        raise ValueError("The visual evidence belongs to a different validation run")
    template = Path(__file__).with_suffix(".html").read_text(encoding="utf8")
    frontend = Path(__file__).resolve().parents[1] / "frontend"
    dashboard = (frontend / "phase1/index.html").read_text(encoding="utf8")
    content = '<div class="content-scroll">'
    shell = dashboard[dashboard.index('<div class="app-container">'):dashboard.index(content) + len(content)]
    shell = shell.replace('href="#', 'href="./#').replace('href="./product-benchmark#', 'href="#')
    shell = shell.replace("Connecting…", "Validation archive").replace("Amazon review research", "Product baselines and TGAT")
    shell = shell.replace('href="./#dataset">Review explorer', 'href="#explorer">Product explorer')
    shell = shell.replace("Amazon review replay &amp; campaign investigations", "Phase 1 · Product recruitment detection")
    shared_styles = (frontend / "style.css").read_text(encoding="utf8")
    shared_styles += (frontend / "phase1/dashboard.css").read_text(encoding="utf8")
    icons = base64.b64encode((frontend / "phase1/vendor/fa-solid.woff2").read_bytes()).decode("ascii")
    shared_styles = shared_styles.replace("url(vendor/fa-solid.woff2)", f"url(data:font/woff2;base64,{icons})")
    payload = json.dumps(report, sort_keys=True).replace("<", "\\u003c")
    visuals = Path(__file__).with_name("review_visuals.js").read_text(encoding="utf8")
    page = template.replace("__SHARED_SHELL__", shell).replace("__SHELL_STYLES__", shared_styles)
    for ext in ("css","js"):
        content = Path(__file__).with_name("questions."+ext).read_text(encoding="utf8")
        page = page.replace("__QUESTIONS_"+ext.upper()+"__",content)
    page = page.replace("__CASE_DATA__",json.dumps(evidence,sort_keys=True).replace("<", "\\u003c"))
    page = page.replace("__VISUALS__", visuals).replace("__REPORT_DATA__", payload)
    path.write_text("\n".join(line.rstrip() for line in page.splitlines()) + "\n", encoding="utf8")
