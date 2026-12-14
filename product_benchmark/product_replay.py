"""Package only the dated inputs needed to rerun one public validation example."""
from datetime import date
import json

from product_benchmark.coordination import ACTIVITY


def package_example(out,validation,catalog,events):
    last = max(r.end for r in validation)
    candidates = [r for r in validation if r.end==last]
    focal = next((r for r in candidates if r.features[len(ACTIVITY)]>0),candidates[0])
    history = [e for e in events[focal.product] if e[0]<=last]
    active = {u for d,u,_,_ in history if d>last-28}
    for p,(_,role) in catalog.items():
        if role=="train":
            history.extend(e for e in events[p] if e[1] in active and last-28<e[0]<=last)
    aliases = {u:f"reviewer-{i}" for i,u in enumerate(sorted({u for _,u,_,_ in history}))}
    payload = dict(product=focal.product,as_of=date.fromordinal(last).isoformat(),reviews=[
        dict(day=date.fromordinal(d).isoformat(),reviewer=aliases[u],product=p,stars=r)
        for d,u,p,r in sorted(history)])
    (out/"product-example.json").write_text(json.dumps(payload,separators=(",",":")),encoding="utf8")
