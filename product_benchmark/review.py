"""Self-contained validation replay; no server, network or test predictions."""
import json


def build_review(report,path):
    rows = "".join(f"<tr><th>{name.replace('_',' ')}</th><td>{m['tp']+m['fp']}</td><td>{m['tp']}</td><td>{m['fp']}</td><td>{m['fn']}</td>"
                   f"<td>{m['precision']:.1%}</td><td>{m['recall']:.1%}</td><td>{m['f1']:.1%}</td>"
                   f"<td>{m['average_precision']:.1%}</td></tr>" for name,m in report["results"].items())
    path.write_text("""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Product recruitment benchmark</title>
<style>*{box-sizing:border-box}body{font:16px/1.6 system-ui;margin:auto;padding:clamp(18px,5vw,60px);max-width:900px;color:#183833;background:#f6f7f4}
h1{font:clamp(32px,5vw,52px)/1.1 Georgia,serif}section{background:white;padding:22px;margin:20px 0;border:1px solid #cad6d0;border-radius:9px;overflow:auto}
table{border-collapse:collapse;width:100%}th,td{padding:8px;text-align:left;border-bottom:1px solid #dfe7e3}button,select{font:inherit;padding:6px 12px}button{color:white;background:#125747;border:0;border-radius:4px}</style>
<main><h1>Product recruitment benchmark</h1><p>One decision per product. Detect a documented recruitment post in the 28 days ending on its assigned cutoff.</p>
<section><h2>Validation results</h2><p>""" + f"{report['positives']['validation']} recorded events among {report['split_counts']['validation']} active validation products." +
""" Thresholds were set on earlier calibration products. FP counts products flagged without a matching record.</p><table><thead><tr><th>Baseline</th><th>Flagged</th><th>TP</th><th>FP</th><th>FN</th><th>Precision</th><th>Recall</th><th>F1</th><th>AP</th></tr></thead><tbody>""" +rows+
"""</tbody></table></section><section><h2>Review a product decision</h2><label>Product <select id="products"></select></label><p id="facts"></p><p id="model"></p>
<button id="reveal">Reveal recorded outcome</button><p aria-live="polite" id="outcome"></p></section></main>
<script>const data="""+json.dumps(report).replace("<","\\u003c")+""";
const el=id=>document.getElementById(id), sel=el('products');
data.cases.forEach((r,i)=>sel.add(new Option(r.product,i)));
function show(){const r=data.cases[Number(sel.value)],f=r.features;
el('facts').textContent=r.cutoff+' · '+f.reviews+' reviews · '+f.reviewers+' reviewers · mean rating '+f.mean_rating.toFixed(2);
el('model').textContent=Object.keys(r.scores).filter(k=>k!=='always_positive').map(k=>k.replaceAll('_',' ')+' score '+r.scores[k].toFixed(3)+' / cutoff '+data.results[k].threshold.toFixed(3)+' / '+(r.scores[k]>=data.results[k].threshold?'flagged':'below cutoff')).join('  |  ');
el('outcome').textContent='';}sel.onchange=show;show();
el('reveal').onclick=()=>{el('outcome').textContent=data.cases[Number(sel.value)].recorded?'Recruitment recorded in this window.':'No recruitment recorded in this window. Underlying status is unverified.'};</script></html>""",encoding="utf8")
