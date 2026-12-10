"""Run selection first, then the single frozen June outcome comparison."""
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
from threadpoolctl import threadpool_limits

from phase1.campaign import START, iso
from phase1.early_warning import lead, metrics, order_products
from phase1.prepare import CAMPAIGN_HASH, EPOCH
from phase1.rolling_forecast import BLOCKS, allocate
from phase1.rolling_uncertainty import summarize
from phase2.boosted_rank import fit_ranker
from phase2.consensus import nominate
from phase2.decision_metrics import classification, SCHEDULES
from phase2.experiment import fit
from phase3.experiment import MAY, OUT, scales, standardize
from phase3.trajectory import CANDIDATES, HISTORY, fit_candidates, predict, trajectory_inputs

FRESH = MAY + 30
BASE = "tree_cycle"


def read_period(archive, end, start=START, include_earlier_cases=False):
    with archive.open("rb") as stream:
        if hashlib.file_digest(stream,"sha256").hexdigest() != CAMPAIGN_HASH:
            raise ValueError("Unexpected archive checksum")
    daily, posts = defaultdict(list), {}
    last_post = None
    earliest, latest = iso(start), iso(end+7)
    with zipfile.ZipFile(archive) as z:
        with io.TextIOWrapper(z.open("public_reviews_dataset_cleaned.csv"),
                              encoding="utf-8-sig",newline="") as stream:
            for row in csv.DictReader(stream):
                stamp = (date.fromisoformat(row["review_date"])-EPOCH).days
                if start-HISTORY < stamp <= end:
                    daily[stamp].append((stamp,row["reviewer_id"],row["asin"],float(row["review_rating"])))
                record = row["fake_review_campaign_start_date"]
                if record:
                    last_post = max(last_post or record,record)
                    if record <= latest and (include_earlier_cases or earliest <= record):
                        d = (date.fromisoformat(record)-EPOCH).days
                        if posts.setdefault(row["asin"],d) != d:
                            raise ValueError("Inconsistent recruitment record")
    if last_post is None or last_post < latest:
        raise ValueError("Incomplete outcome window")
    return daily,posts


def incumbent(data, prior, raw, labels):
    base = np.ascontiguousarray(raw[:,:14])
    constants = scales(base)
    fields = standardize(base,constants)
    y = torch.from_numpy(labels.astype("float32"))
    return (fit(fields,y,("activity",)),fit(fields,y,("activity","graph")),
            fit_ranker(data,prior,base,labels),constants)


def incumbent_order(day,products,raw,models):
    activity,combined,tree,constants = models
    base = np.ascontiguousarray(raw[:,:14])
    fields = standardize(base,constants)
    with torch.inference_mode():
        scores = [activity(fields).numpy(),combined(fields).numpy(),tree.predict(base,thread_count=1)]
    return nominate([order_products(day,products,v) for v in scores],SCHEDULES[BASE])


def write_json(name,value):
    (OUT/name).write_text(json.dumps(value,allow_nan=False,sort_keys=True,indent=1))


def run_period(data,posts,blocks,names,archived=None,save_model=False,train_start=START):
    span = range(blocks[0][0],blocks[-1][-1]+1)
    cooldown, alerts = defaultdict(dict), defaultdict(list)
    days,folds = [],[]
    for block in blocks:
        prior = range(train_start,block[0]-7)
        known = {p:s for p,s in posts.items() if s<block[0]}
        labels = np.array([bool(lead(d,p,known)) for d in prior for p in data[d][0]])
        raw = np.concatenate([data[d][1] for d in prior])
        models = fit_candidates(data,prior,raw,labels,names)
        original = incumbent(data,prior,raw,labels)
        folds.append(dict(first=iso(block[0]),last=iso(block[-1]),train_end=iso(prior[-1]),
                          last_mature_label=iso(prior[-1]+7)))
        for d in block:
            products,values = data[d]
            scores = predict(models,values,names)
            orders = {k:order_products(d,products,v) for k,v in scores.items()}
            orders[BASE] = incumbent_order(d,products,values,original)
            queues = {}
            for name,order in orders.items():
                if save_model and d == span[-1] and name == names[0]:
                    np.savez_compressed(OUT/"trajectory-replay.npz",day=d,products=products,
                                        values=values,previous=np.asarray([
                                            cooldown[name].get(p,-100000) for p in products]))
                selected = allocate(d,products,order,cooldown[name])
                queue = [products[i] for i,_ in selected]
                if len(set(queue)) != 5:
                    raise ValueError("Each queue must contain five distinct eligible products")
                queues[name] = queue
                alerts[name].extend((d,p) for p in queue)
            if archived and queues[BASE] != archived[iso(d)][BASE]:
                raise ValueError(f"Phase 2 benchmark diverged on {iso(d)}")
            if archived and queues["summaries"] != archived[iso(d)]["summaries"]:
                raise ValueError(f"Aggregate-graph control diverged on {iso(d)}")
            days.append(dict(day=iso(d),queues=queues))
    report = dict(start=iso(span[0]),end=iso(span[-1]),folds=folds,days=days,
                  outcomes={p:iso(s) for p,s in posts.items() if span[0]<s<=span[-1]+7},
                  results={k:metrics(q,posts,span) for k,q in alerts.items()},
                  classification=classification(span,data,alerts,posts))
    report["uncertainty"] = summarize(report,reference=BASE)
    if save_model:
        joblib.dump(dict(policy=names[0],models=models,train_end=folds[-1]["train_end"]),
                    OUT/"trajectory-live.joblib",compress=3)
    return report


def choose(selection):
    def gain(name, report):
        return report["results"][name]["captured"]-report["results"][BASE]["captured"]
    def key(name):
        lifts = [gain(name,r) for r in selection]
        return min(lifts),sum(lifts)
    return max(CANDIDATES,key=key)


def run(archive,mode):
    evaluating = mode != "selection"
    if evaluating:
        selected = json.loads((OUT/"trajectory-selection.json").read_text())["selected"]
        if selected not in CANDIDATES:
            raise ValueError("Unknown selected model")
    start = START
    end = MAY+23
    if mode == "fresh":
        blocks = [range(FRESH,FRESH+6)]
        end = blocks[-1][-1]
    elif mode == "historical":
        first = (date(2019,11,1)-EPOCH).days
        start,end = first-91,first+29
        blocks = [range(d,min(d+7,end+1)) for d in range(first,end+1,7)]
    daily,posts = read_period(archive,end,start)
    data = {d:trajectory_inputs(d,(r for k in range(d-HISTORY+1,d+1) for r in daily[k]))
            for d in range(start,end+1)}
    if evaluating:
        report = run_period(data,posts,blocks,(selected,),save_model=(mode=="fresh"),train_start=start)
        report["selected"] = selected
        write_json(f"trajectory-{mode}.json",report)
        print(mode,report["results"],flush=True)
    else:
        results = {}
        for period,blocks in (("development",BLOCKS),("may",[range(d,min(d+7,end+1)) for d in range(MAY,end+1,7)])):
            existing = json.loads((OUT/f"{period}.json").read_text())
            archived = {row["day"]:row["queues"] for row in existing["days"]}
            report = run_period(data,posts,blocks,CANDIDATES,archived)
            results[period] = report
            print(period,{k:r["captured"] for k,r in report["results"].items()},flush=True)
        selected = choose(results.values())
        write_json("trajectory-selection.json",dict(selected=selected,periods=results))
        print("selected",selected,flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive",type=Path)
    parser.add_argument("mode",choices=("selection","fresh","historical"))
    args = parser.parse_args()
    torch.set_num_threads(1)
    with threadpool_limits(limits=1):
        run(args.archive,args.mode)

