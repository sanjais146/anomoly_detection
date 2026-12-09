"""Build the portable Phase 2 review page from the saved experiment."""
from datetime import date
from html import escape
import json
from phase1.prepare import ROOT
from phase2.comparison import render_comparison

OUT = ROOT / "reports/phase2"
NAMES = {"density":"Local density", "density_cycle":"Four-model nominations", "adaptive_cycle":"Matured-label schedule","tree_first":"Tree-first schedule","balanced_cycle":"Balanced schedule", "eligible_cycle":"Cooldown-aware nominations", "tree_cycle":"Three-model nominations", "daily_tree":"Within-day boosted ranker", "interleaved":"Alternating nominations", "reciprocal":"Reciprocal-rank fusion", "two_branch":"Activity + reviewer graph", "activity_only":"Activity only",
         "muted_graph":"Combined weights, graph score muted",
         "graph_only":"Reviewer graph only", "pairwise":"Phase 1 pairwise logistic",
         "pointwise":"Phase 1 pointwise logistic", "boosted":"Phase 1 boosted trees",
         "volume":"Review volume", "overlap":"Adjusted overlap", "fusion":"Equal-weight fusion",
         "tgat":"Frozen TGAT"}


def render(report):
    result = []
    for name in NAMES:
        m = report["results"][name]
        u = report["uncertainty"]["methods"][name]
        lo,hi = u["interval_pp"]
        result.append(f"<tr><th scope=row>{NAMES[name]}</th><td>{m['captured']}</td>"
                      f"<td>{m['missed']}</td><td>{m['median_lead']}</td>"
                      f"<td>{u['difference_pp']:+.2f} [{lo:+.2f}, {hi:+.2f}]</td></tr>")
    def day_panel(row):
        entries = []
        for slot, entry in enumerate(row["contributions"], 1):
            entries.append(f"<tr><th scope=row>{slot}</th><td>{escape(entry['product'])}</td>"+
                "".join(f"<td>{entry[key]:.3f}</td>" for key in ("activity","graph","margin"))+
                f"<td>{entry['rank']}</td></tr>")
        activity_queue = "".join(f"<li>{escape(p)}</li>" for p in row["queues"]["activity_only"])
        hits = []
        day = date.fromisoformat(row["day"])
        for entry in row["contributions"]:
            product = entry["product"]
            stamp = report["outcomes"].get(product)
            if stamp and 1 <= (date.fromisoformat(stamp) - day).days <= 7:
                hits.append(f"{escape(product)} on {escape(stamp)}")
        followup = "; ".join(hits) if hits else "No documented recruitment match in these five slots."
        return (f"<details id='day-{escape(row['day'])}'><summary>{escape(row['day'])}</summary><table><thead><tr>"
                "<th>Slot</th><th>Product</th><th>Activity</th><th>Graph</th><th>Total</th><th>Raw rank</th>"
                "</tr></thead><tbody>"+"".join(entries)+f"</tbody></table><details><summary>Compare activity-only queue</summary><ol>{activity_queue}</ol></details>"
                f"<details><summary>Reveal the following week</summary><p>Combined queue: {followup}</p></details></details>")
    return """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Phase 2 | Amazon campaign forecasts</title><style>
*{box-sizing:border-box}body{max-width:980px;margin:auto;padding:40px 20px;color:#193531;background:#fafcf9;font:16px/1.55 system-ui}h1{font: bold clamp(2em,5vw,3.4em)/1.1 Georgia}h2{margin:1.5em 0 .3em}th,td{padding:8px;text-align:left;border-bottom:1px solid #c7d5d0}th{font-weight:600}thead{background:#e0ede6}table{width:100%;font-variant-numeric:tabular-nums}summary{cursor:pointer;padding:8px 0;color:#075747}.scroll,details{overflow:auto}p{max-width:76ch}nav{display:flex;flex-wrap:wrap;gap:.6em}nav a{color:#075747;border:1px solid #86aba0;border-radius:5px;padding:.4em .8em}nav a:hover,nav a:focus-visible{background:#e0ede6}details:target{outline:2px solid #529380;outline-offset:2px}details[id]{padding:0 .4em}ol{font-variant-numeric:tabular-nums}</style>
<main><h1>Phase 2 campaign forecasts</h1><p>Amazon development replay, March 16 to April 17, 2020. Each detector could investigate five products per day. An alert earns credit if recruitment was documented one to seven days later.</p>
<nav aria-label="Review walkthrough"><a href="#performance">Compare results</a><a href="#day-2020-03-17">Replay March 17</a><a href="#changed-warnings">Inspect changed warnings</a></nav>
<h2 id="performance">Performance at equal workload</h2><p>390 documented campaigns, including 80 without an eligible forecast opportunity. Lead time is the median among captures. The last column shows the capture-rate difference from volume in percentage points with its paired 95% block interval.</p>
<div class="scroll"><table><thead><tr><th>Detector</th><th>Captured</th><th>Missed</th><th>Lead (days)</th><th>Difference [95% interval]</th></tr></thead><tbody>"""+"".join(result)+"""</tbody></table></div>
"""+render_comparison(report)+"""
<h2>Inspect the combined model's queue</h2><p>Open a decision date to see the five selected products in slot order. The two learned branch outputs sum to the ranking margin before rounding. A seven-day cooldown can move a lower-ranked product into the queue. Scores describe the model's ranking, and do not measure seller intent.</p>"""+ "".join(day_panel(d) for d in report["days"])+"""</main><script>
function openDecision(hash) {
    const panel = document.getElementById(hash.slice(1));
    if (panel && panel.matches("details[id]")) {
        panel.open = true;
        panel.querySelectorAll("details").forEach(item => { item.open = false; });
    }
}
document.querySelector("nav").addEventListener("click", event => {
    const link = event.target.closest("a");
    if (link) openDecision(link.hash);
});
window.addEventListener("hashchange", () => openDecision(location.hash));
openDecision(location.hash);
</script></html>"""


if __name__ == "__main__":
    (OUT/"review.html").write_text(render(json.loads((OUT/"development.json").read_text())),encoding="utf8")
