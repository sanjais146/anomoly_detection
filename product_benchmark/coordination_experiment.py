"""Fit bounded Phase 1 challengers and audit thresholds and equal-workload rankings."""
import argparse
from collections import defaultdict
import csv
from dataclasses import dataclass
from datetime import date
import hashlib
import io
import json
from pathlib import Path
import zipfile

from catboost import CatBoostClassifier
import joblib
import numpy as np
import torch
from threadpoolctl import threadpool_limits

from phase1.prepare import CAMPAIGN_HASH,ROOT
from phase1.model import IndexedTGAT
from product_benchmark.baseline import ENDS,OUT,metrics,read_stage,threshold
from product_benchmark.history import paired_interval,temporal_scores
from product_benchmark.coordination import (
    ACTIVITY,ALL_FIELDS,VARIANTS,fixed_slots,product_inputs,recall_threshold,reference_links,training_weights,
)
from product_benchmark.coordination_review import build_review
from product_benchmark.review_evidence import build_evidence
from product_benchmark.lifecycle import LIFETIME,fit_additive,lifetime_inputs


@dataclass
class Example:
    product: str
    end: int
    features: list
    label: int


def load_archive(path,out,checkpoint):
    base,raw = read_stage(out,"history-validation.json")
    if hashlib.sha256(checkpoint.read_bytes()).hexdigest()!=base["checkpoint_sha256"]:
        raise ValueError("TGAT checkpoint changed. Rerun the history stage before calibration.")
    with path.open("rb") as stream:
        if hashlib.file_digest(stream,"sha256").hexdigest()!=CAMPAIGN_HASH:
            raise ValueError("Archive checksum mismatch")
    catalog = {r["asin"]:(date.fromisoformat(r["cutoff"]).toordinal(),r["split"])
               for r in csv.DictReader(raw.decode().splitlines()) if r["split"]!="test"}
    hi = max(d for d,_ in catalog.values())
    by_product,posts = defaultdict(list),{}
    with zipfile.ZipFile(path) as archive:
        with io.TextIOWrapper(archive.open("public_reviews_dataset_cleaned.csv"),
                              encoding="utf-8-sig",newline="") as stream:
            for r in csv.DictReader(stream):
                p = r["asin"]
                if p in catalog:
                    d = date.fromisoformat(r["review_date"]).toordinal()
                    if d<=hi:
                        by_product[p].append((d,r["reviewer_id"],p,float(r["review_rating"])))
                    record = r["fake_review_campaign_start_date"]
                    if record:
                        posts[p] = date.fromisoformat(record).toordinal()
    return catalog,by_product,posts,base


def examples(catalog,events,posts):
    reference = {p for p,(_,split) in catalog.items() if split=="train"}
    groups = defaultdict(list)
    for cutoff in ENDS[:8]:
        end = cutoff.toordinal()
        links = reference_links(end,(r for p in sorted(reference) for r in events[p]),reference)
        for p,(assigned,split) in catalog.items():
            expanding = split=="train" and cutoff<=ENDS[3]
            if assigned!=end and not expanding:
                continue
            x = product_inputs(end,p,events[p],links)
            if x is None:
                continue
            x.extend(lifetime_inputs(end,events[p]))
            row = Example(p,end,x,int(p in posts and 0<=end-posts[p]<28))
            if expanding:
                groups["expanded"].append(row)
            if assigned==end:
                groups[split].append(row)
    for rows in groups.values():
        rows.sort(key=lambda r:(r.product,r.end))
    return groups


def evaluate(labels,scores,cut):
    m = metrics(labels,scores,cut)
    return dict(m,flags=m["tp"]+m["fp"])


def breakdown(labels,flags,key):
    out = {}
    for value in sorted(set(key)):
        mask = np.array([k==value for k in key])
        a,b = labels[mask],flags[mask]
        out[str(value)] = dict(products=len(a),positives=int(a.sum()),matched=int(a[b].sum()),
                               unmatched=int((1-a[b]).sum()),missed=int(a[~b].sum()))
    return out


def run(path,out):
    checkpoint = ROOT/"reports/phase1/electronics.pt"
    catalog,events,posts,base = load_archive(path,out,checkpoint)
    groups = examples(catalog,events,posts)
    y = {k:np.array([r.label for r in v]) for k,v in groups.items()}
    x = {k:np.array([r.features for r in v]) for k,v in groups.items()}
    cal,val = "calibrate","validation"
    products = [r.product for r in groups[val]]
    dates = [date.fromordinal(r.end).isoformat() for r in groups[val]]
    original_cases = sorted(base["cases"],key=lambda c:c["product"])
    if products!=[c["product"] for c in original_cases]:
        raise ValueError("Product identities differ from frozen validation cohort")
    np.testing.assert_array_equal(y[val],[c["recorded"] for c in original_cases])
    baseline = joblib.load(out/"baselines.joblib")
    historical = joblib.load(out/"history.joblib")
    pred = {}
    for name,model in {**baseline["models"],"history_boosted":historical["model"]}.items():
        pred[name] = {s:model.predict_proba(x[s][:,:model.n_features_in_])[:,1] for s in (cal,val)}
        np.testing.assert_allclose(pred[name][val],[c["scores"][name] for c in original_cases],atol=1e-12)
    frozen = IndexedTGAT(16,16)
    frozen.load_state_dict(torch.load(checkpoint,map_location="cpu",
                                      weights_only=True)["state"])
    frozen.eval()
    transfer = {}
    for d in sorted({r.end for r in groups[cal]}):
        targets = {r.product for r in groups[cal] if r.end==d}
        graph = sorted(e for p,(assigned,_) in catalog.items() if assigned<=d
                       for e in events[p] if d-112<e[0]<=d)
        transfer.update(temporal_scores(graph,targets,d,frozen))
    pred["frozen_tgat"] = {cal:np.array([transfer[r.product] for r in groups[cal]]),
                           val:np.array([c["scores"]["frozen_tgat"] for c in original_cases])}
    pred["always_positive"] = {s:np.ones(len(y[s])) for s in (cal,val)}
    out.mkdir(parents=True,exist_ok=True)
    models = {}
    for name in VARIANTS:
        s = "train" if name=="single_activity" else "expanded"
        width = len(ACTIVITY) if name.endswith("activity") else len(ALL_FIELDS)
        model = CatBoostClassifier(iterations=180,depth=4,learning_rate=.04,auto_class_weights="Balanced",
                                   verbose=False,allow_writing_files=False,random_seed=13,thread_count=1)
        model.fit(x[s][:,:width],y[s],sample_weight=training_weights(groups[s],name=="hard_graph"))
        pred[name] = {k:model.predict_proba(x[k][:,:width],thread_count=1)[:,1] for k in (cal,val)}
        models[name] = model
    widths = {k:len(ACTIVITY) if k.endswith("activity") else len(ALL_FIELDS) for k in models}
    for name,width in (("additive_graph",len(ALL_FIELDS)),("additive_lifetime",len(ALL_FIELDS+LIFETIME))):
        model = fit_additive(x["expanded"][:,:width],y["expanded"],training_weights(groups["expanded"],False))
        pred[name] = {k:model.predict_proba(x[k][:,:width])[:,1] for k in (cal,val)}
        models[name] = model
        widths[name] = width
    methods = {}
    incumbent = np.array([c["scores"]["boosted"]>=base["results"]["boosted"]["threshold"]
                          for c in original_cases])
    for name,scores in pred.items():
        results = {}
        for policy,fn in (("high_recall",recall_threshold),("balanced_f1",threshold)):
            cut = fn(y[cal],scores[cal])
            flags = scores[val]>=cut
            unmatched = [r for r,flag in zip(groups[val],flags) if flag and not r.label]
            prior_cases = sum(r.product in posts and posts[r.product]<=r.end-28 for r in unmatched)
            later_cases = sum(r.product in posts and posts[r.product]>r.end for r in unmatched)
            results[policy] = dict(validation=evaluate(y[val],scores[val],cut),
                                   calibration=evaluate(y[cal],scores[cal],cut),
                                   calibration_by_date=breakdown(y[cal],scores[cal]>=cut,
                                       [date.fromordinal(r.end).isoformat() for r in groups[cal]]),
                                   by_date=breakdown(y[val],flags,dates),
                                   unmatched_outcomes=dict(earlier_record=prior_cases,later_record=later_cases,
                                                           no_record=len(unmatched)-prior_cases-later_cases),
                                   by_volume=breakdown(y[val],flags,["1–2" if n<=2 else "3–9" if n<=9
                                                                    else "10+" for n in x[val][:,0]]),
                                   f1_difference_interval_vs_original=paired_interval(y[val],incumbent,flags))
        results["at_capacity"] = {str(b):int(y[val][fixed_slots(products,dates,scores[val],b)].sum())
                                  for b in (27,232)}
        methods[name] = results
    cases = [dict(product=p,cutoff=d,recorded=int(y[val][i]),features=dict(zip(ALL_FIELDS+LIFETIME,x[val][i])),
                  scores={name:float(scores[val][i]) for name,scores in pred.items()})
             for i,(p,d) in enumerate(zip(products,dates))]
    report = dict(manifest_sha256=base["manifest_sha256"],methods=methods,cases=cases,
                  original_thresholds={k:v["threshold"] for k,v in base["results"].items()},
                  support={k:dict(rows=len(rows),products=len({r.product for r in rows}),
                                  positive_products=len({r.product for r in rows if r.label}))
                           for k,rows in groups.items()})
    (out/"coordination-validation.json").write_text(json.dumps(report,sort_keys=True,indent=1,allow_nan=False),
                                                    encoding="utf8")
    joblib.dump(dict(models=models,fields=ALL_FIELDS+LIFETIME,widths=widths,thresholds={k:{s:methods[k][s]["validation"]["threshold"]
                for s in ("high_recall","balanced_f1")} for k in models}),out/"coordination.joblib",compress=3)
    evidence = build_evidence(report,groups,events,
                              {**baseline["models"],"history_boosted":historical["model"],**models},widths)
    (out/"score-evidence.json").write_text(json.dumps(evidence,sort_keys=True,allow_nan=False),encoding="utf8")
    build_review(report,out/"coordination-review.html",evidence)
    from product_benchmark.product_replay import package_example
    package_example(out,groups[val],catalog,events)
    print(report["support"])
    for k,v in methods.items():
        m = v["high_recall"]["validation"]
        print(k, m["tp"],m["fp"],round(m["recall"],3),round(m["f1"],3),round(m["average_precision"],3),
              v["at_capacity"])


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive",type=Path)
    parser.add_argument("--out",type=Path,default=OUT,help="Run directory containing the baseline and history stages")
    args = parser.parse_args()
    torch.set_num_threads(1)
    with threadpool_limits(limits=1):
        run(args.archive,args.out)
