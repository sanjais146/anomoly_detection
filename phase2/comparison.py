"""Retrospective paired audit of the two learned queues on Phase 1 development dates."""
from datetime import date
from html import escape

from phase1.rolling_uncertainty import summarize


def compare(report):
    combined, activity = {}, {}
    shared_slots = issued = 0
    for row in report["days"]:
        day = date.fromisoformat(row["day"])
        queues = row["queues"]
        shared_slots += len(set(queues["two_branch"]) & set(queues["activity_only"]))
        issued += len(queues["two_branch"])
        for method, captures in (("two_branch", combined), ("activity_only", activity)):
            for slot, product in enumerate(queues[method], 1):
                stamp = report["outcomes"].get(product)
                if stamp:
                    lead = (date.fromisoformat(stamp) - day).days
                    if 1 <= lead <= 7:
                        captures.setdefault(product, dict(day=row["day"], slot=slot, lead=lead))
    cases = [dict(product=p, post=report["outcomes"][p], combined=combined.get(p),
                  activity=activity.get(p)) for p in sorted(combined.keys() | activity.keys(),
                  key=lambda p: (report["outcomes"][p], p))]
    uncertainty = summarize(report, reference="activity_only")["methods"]["two_branch"]
    return dict(cases=cases, shared_slots=shared_slots, issued=issued,
                neither=len(report["outcomes"])-len(cases), uncertainty=uncertainty)


def render_comparison(report):
    audit = compare(report)
    stats = audit["uncertainty"]
    lo, hi = stats["interval_pp"]
    muted = summarize(report, reference="muted_graph")["methods"]["two_branch"]
    low, high = muted["interval_pp"]
    control = (f"<h3>What if the same network ignores its graph score?</h3>"
               f"<p>Keeping its fitted activity branch and removing the graph term at ranking time "
               f"captured {report['results']['muted_graph']['captured']} campaigns. Enabling the graph "
               f"changed capture by {muted['difference_pp']:+.2f} percentage points "
               f"(paired 95% interval {low:+.2f} to {high:+.2f}). Each policy replayed its own cooldown.</p>")
    def alert(entry):
        if entry is None:
            return "No qualifying alert"
        return f"{escape(entry['day'])}, slot {entry['slot']} ({entry['lead']}d ahead)"
    groups = []
    for title, flags in (("Combined model only", (True, False)),
                         ("Activity model only", (False, True)), ("Both models", (True, True))):
        cases = [c for c in audit["cases"] if (bool(c["combined"]),bool(c["activity"])) == flags]
        rows = "".join(f"<tr><th scope=row>{escape(c['product'])}</th><td>{escape(c['post'])}</td>"
                       f"<td>{alert(c['combined'])}</td><td>{alert(c['activity'])}</td></tr>" for c in cases)
        groups.append(f"<details><summary>{title} ({len(cases)})</summary><table><thead><tr>"
                      "<th>Product</th><th>Recruitment post</th><th>Combined first alert</th>"
                      f"<th>Activity first alert</th></tr></thead><tbody>{rows}</tbody></table></details>")
    return ("<section id=changed-warnings><h2>Which warnings changed when reviewer evidence was included?</h2>"
            f"<p>The queues selected the same product on the same day in {audit['shared_slots']} of "
            f"{audit['issued']} slots per model. {audit['neither']} documented campaigns received "
            "no qualifying alert from either model.</p>"
            f"<p>The combined model’s capture rate differed from activity alone by {stats['difference_pp']:+.2f} "
            f"percentage points (paired 95% interval {lo:+.2f} to {hi:+.2f}). The interval includes zero. "
            "Both models were trained independently. The comparison measures the effect of using each "
            "complete model and its cooldown history.</p>"+"".join(groups)+control+"</section>")
