"""Compare historical activity and frozen TGAT transfer on the fixed product cohort."""
import argparse
from collections import defaultdict
import csv
from datetime import date
import hashlib
import io
import json
from pathlib import Path
import zipfile

import joblib
import numpy as np
import torch
from sklearn.base import clone
from threadpoolctl import threadpool_limits

from phase1.history import Index
from phase1.model import IndexedTGAT, score
from phase1.prepare import CAMPAIGN_HASH, ROOT
from product_benchmark.baseline import OUT, ENDS, FIELDS, inputs, metrics, read_stage, threshold
from product_benchmark.review import build_review

EXTRA = ("reviews_29_56","reviews_57_84","reviews_85_112","observed_age_112",
         "log_volume_change","rating_change")


def historical_inputs(end, rows):
    prior = [(end-d,r) for d,_,_,r in rows if 0<=end-d<112]
    counts = [sum(lo<=a<lo+28 for a,_ in prior) for lo in (0,28,56,84)]
    recent = [r for a,r in prior if a<28]
    past = [r for a,r in prior if a>=28]
    change = np.mean(recent)-np.mean(past) if past else 0.
    return [*counts[1:],max(a for a,_ in prior),np.log((1+counts[0])/(1+sum(counts[1:])/3)),float(change)]


def temporal_scores(events, targets, end, model):
    index = Index(events)
    batch = [e for e in events if e[2] in targets and end-28<e[0]<=end]
    scores = defaultdict(list)
    for offset in range(0,len(batch),256):
        chunk = batch[offset:offset+256]
        values = np.stack([index.tensor(d,u,p) for d,u,p,_ in chunk])
        for (_,_,p,_),s in zip(chunk,score(model,torch.from_numpy(values))):
            scores[p].append(float(s))
    return {p:float(np.mean(group)) for p,group in scores.items()}


def paired_interval(y,old,new):
    rng = np.random.default_rng(13)
    groups = [np.flatnonzero(y==k) for k in (0,1)]
    idx = np.concatenate([rng.choice(g,(2000,len(g)),replace=True) for g in groups],axis=1)
    def f1(flags):
        return 2*(flags[idx]*y[idx]).sum(1)/(y.sum()+flags[idx].sum(1))
    return np.quantile(f1(new)-f1(old),[.025,.975]).tolist()


def run(path,out):
    base,manifest = read_stage(out,"validation.json")
    control = joblib.load(out/"baselines.joblib")["models"]["boosted"]
    with path.open("rb") as stream:
        if hashlib.file_digest(stream,"sha256").hexdigest()!=CAMPAIGN_HASH:
            raise ValueError("Archive checksum mismatch")
    products = {r["asin"]:(date.fromisoformat(r["cutoff"]),r["split"])
                for r in csv.DictReader(manifest.decode().splitlines()) if r["split"]!="test"}
    events,posts = [],{}
    first,last = ENDS[0].toordinal()-111, max(d for d,_ in products.values()).toordinal()
    with zipfile.ZipFile(path) as archive:
        with io.TextIOWrapper(archive.open("public_reviews_dataset_cleaned.csv"),encoding="utf-8-sig") as stream:
            for r in csv.DictReader(stream):
                p = r["asin"]
                if p not in products:
                    continue
                stamp = date.fromisoformat(r["review_date"]).toordinal()
                if first<=stamp<=last:
                    events.append((stamp,r["reviewer_id"],p,float(r["review_rating"])))
                posts[p] = r["fake_review_campaign_start_date"]
    model = IndexedTGAT(16,16)
    checkpoint = ROOT/"reports/phase1/electronics.pt"
    model.load_state_dict(torch.load(checkpoint,map_location="cpu",weights_only=True)["state"])
    model.eval()
    grouped = defaultdict(list)
    for cutoff in sorted({d for d,_ in products.values()}):
        end = cutoff.toordinal()
        targets = {p for p,(d,_) in products.items() if d==cutoff}
        history = sorted(e for e in events if end-112<e[0]<=end and products[e[2]][0]<=cutoff)
        transfer = temporal_scores(history,targets,end,model)
        histories = defaultdict(list)
        for row in history:
            if row[2] in targets:
                histories[row[2]].append(row)
        for p in sorted(targets):
            rows = histories[p]
            original = inputs(cutoff,[(date.fromordinal(d),u,r) for d,u,_,r in rows])
            x = original+historical_inputs(end,rows)
            y = int(bool(posts[p]) and 0<=end-date.fromisoformat(posts[p]).toordinal()<28)
            grouped[products[p][1]].append((p,x,y,transfer[p]))
    for group in grouped.values():
        group.sort()
    x,y,tgat = {},{},{}
    for role,group in grouped.items():
        x[role] = np.asarray([r[1] for r in group])
        y[role] = np.asarray([r[2] for r in group])
        tgat[role] = np.asarray([r[3] for r in group])
    new = clone(control).fit(x["train"],y["train"])
    pred = new.predict_proba(x["validation"])[:,1]
    cut = threshold(y["calibrate"],new.predict_proba(x["calibrate"])[:,1])
    tcut = threshold(y["calibrate"],tgat["calibrate"])
    old_scores = control.predict_proba(x["validation"][:,:len(FIELDS)])[:,1]
    cases = sorted(base["cases"],key=lambda c:c["product"])
    if [c["product"] for c in cases]!=[r[0] for r in grouped["validation"]]:
        raise ValueError("Validation population mismatch")
    np.testing.assert_array_equal([c["recorded"] for c in cases],y["validation"])
    np.testing.assert_allclose(old_scores,[c["scores"]["boosted"] for c in cases],atol=1e-12,rtol=0)
    for i,c in enumerate(cases):
        c["features"].update(zip(EXTRA,x["validation"][i,len(FIELDS):]))
        c["scores"].update(history_boosted=float(pred[i]),frozen_tgat=float(tgat["validation"][i]))
    labels = y["validation"]
    results = base["results"]
    old_cut = results["boosted"]["threshold"]
    for name,scores,c in (("history_boosted",pred,cut),("frozen_tgat",tgat["validation"],tcut)):
        results[name] = metrics(labels,scores,c)
    base["paired_history_minus_boosted_f1_interval"] = paired_interval(labels,old_scores>=old_cut,pred>=cut)
    base["by_date"] = {}
    for stamp in sorted({c["cutoff"] for c in cases}):
        mask = np.asarray([c["cutoff"]==stamp for c in cases])
        base["by_date"][stamp] = {k:metrics(labels[mask],s[mask],c) for k,s,c in
                                   (("boosted",old_scores,old_cut),("history_boosted",pred,cut),("frozen_tgat",tgat["validation"],tcut))}
    base["checkpoint_sha256"] = hashlib.sha256(checkpoint.read_bytes()).hexdigest()
    out.mkdir(parents=True,exist_ok=True)
    joblib.dump(dict(model=new,fields=FIELDS+EXTRA,threshold=cut),out/"history.joblib",compress=3)
    (out/"history-validation.json").write_text(json.dumps(base,sort_keys=True,indent=1,allow_nan=False),encoding="utf8")
    build_review(base,out/"history-review.html")
    print({k:(round(v["f1"],4),round(v["average_precision"],4)) for k,v in results.items()})


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive",type=Path)
    parser.add_argument("--out",type=Path,default=OUT,help="Run directory containing the baseline stage")
    args = parser.parse_args()
    torch.set_num_threads(1)
    with threadpool_limits(limits=1):
        run(args.archive,args.out)
