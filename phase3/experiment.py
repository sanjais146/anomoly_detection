"""Reproduce daily, point-in-time Phase 3 comparisons from the pinned Amazon archive."""
import argparse
from collections import defaultdict
import csv
from datetime import date
import hashlib
import io
import json
from pathlib import Path
from time import perf_counter
import zipfile

import numpy as np
import torch
from threadpoolctl import threadpool_limits

from phase1.campaign import START, iso, read_archive
from phase1.early_warning import lead, make_snapshots, metrics, order_products
from phase1.prepare import ROOT, EPOCH, CAMPAIGN_HASH
from phase1.rolling_forecast import BLOCKS, allocate, fit_block, score_day
from phase1.rolling_uncertainty import summarize
from phase2.boosted_rank import fit_ranker
from phase2.consensus import nominate
from phase2.decision_metrics import classification, SCHEDULES
from phase2.experiment import fit
from phase3.neighborhood import features, train, VARIANTS

OUT = ROOT / "reports/phase3"
MAY = (date(2020,5,1)-EPOCH).days


def may_archive(path):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream,"sha256").hexdigest() != CAMPAIGN_HASH:
            raise ValueError("Unexpected archive")
    events, posts = [], {}
    review_dates, campaign_dates = set(), set()
    with zipfile.ZipFile(path) as archive:
        with io.TextIOWrapper(archive.open("public_reviews_dataset_cleaned.csv"),
                              encoding="utf-8-sig", newline="") as stream:
            for row in csv.DictReader(stream):
                day = (date.fromisoformat(row["review_date"])-EPOCH).days
                if START-29 <= day < MAY+24:
                    events.append((day,row["reviewer_id"],row["asin"],float(row["review_rating"])))
                review_dates.add(day)
                stamp = row["fake_review_campaign_start_date"]
                if stamp:
                    post = (date.fromisoformat(stamp)-EPOCH).days
                    campaign_dates.add(post)
                    if START <= post <= MAY+30:
                        previous = posts.setdefault(row["asin"],post)
                        if previous != post:
                            raise ValueError("Ambiguous recruitment date for a product")
    if max(campaign_dates) < MAY+30 or not set(range(MAY,MAY+24)) <= review_dates:
        raise ValueError("Archive does not support the prespecified May observation period")
    return sorted(events), posts


def scales(raw):
    median = np.nanmedian(raw,axis=0)
    filled = np.where(np.isfinite(raw),raw,median)
    mean = filled.mean(axis=0,dtype=np.float64)
    scale = filled.std(axis=0,dtype=np.float64)
    scale[scale == 0] = 1
    return median, mean, scale


def standardize(raw, constants):
    median,mean,scale = constants
    return torch.from_numpy(((np.where(np.isfinite(raw),raw,median)-mean)/scale).astype("float32"))


def run(path, period):
    started = perf_counter()
    development = period == "development"
    blocks = BLOCKS if development else [range(d,min(d+7,MAY+24)) for d in range(MAY,MAY+24,7)]
    events,posts = read_archive(path) if development else may_archive(path)
    span = range(blocks[0][0],blocks[-1][-1]+1)
    daily = defaultdict(list)
    for event in events:
        daily[event[0]].append(event)
    days = range(START,span[-1]+1)
    data = {d:features(d,(e for k in range(d-27,d+1) for e in daily[k])) for d in days}
    base = {d:item[:2] for d,item in data.items()}
    if development:
        archive = json.loads((ROOT/"reports/phase2/development.json").read_text())
        archived_days = {r["day"]:r["queues"] for r in archive["days"]}
    else:
        original = make_snapshots(events,days)
    alerts, cooldown = defaultdict(list), defaultdict(dict)
    rows, folds, latency = [], [], []
    OUT.mkdir(exist_ok=True)
    for block in blocks:
        prior = range(START,block[0]-7)
        known = {p:s for p,s in posts.items() if s < block[0]}
        labels = torch.tensor([bool(lead(d,p,known)) for d in prior for p in data[d][0]],
                              dtype=torch.float32)
        raw = np.concatenate([data[d][1] for d in prior])
        constants = scales(raw)
        fields = standardize(raw,constants)
        paths, masks = [torch.from_numpy(np.concatenate([data[d][i] for d in prior])) for i in (2,3)]
        models = {v:train(v,fields,paths,masks,labels) for v in VARIANTS}
        if not development:
            trees = fit_ranker(base,prior,raw,labels.numpy().astype(bool))
            activity = fit(fields,labels,("activity",))
            combined = fit(fields,labels,("activity","graph"))
            originals,_ = fit_block(original,known,block[0])
        folds.append(dict(first=iso(block[0]),last=iso(block[-1]),train_end=iso(prior[-1]),
                          matured_through=iso(prior[-1]+7),training_rows=len(labels)))
        for d in block:
            products,values,edges,mask,counts = data[d]
            x = standardize(values,constants)
            inputs = x,torch.from_numpy(edges),torch.from_numpy(mask)
            orders = {}
            with torch.inference_mode():
                for name,model in models.items():
                    before = perf_counter()
                    scores = model(*inputs).numpy()
                    orders[name] = order_products(d,products,scores)
                    if name == "paths":
                        latency.append(1000*(perf_counter()-before))
                if not development:
                    p,old_scores,_ = score_day(originals,original[d])
                    if p != products:
                        raise ValueError("Baseline eligibility differs")
                    for name in ("tgat","pointwise","boosted"):
                        orders[name] = order_products(d,p,old_scores[name])
                    streams = [order_products(d,p,model(x).numpy()) for model in (activity,combined)]
                    streams.append(order_products(d,p,trees.predict(values,thread_count=1)))
                    orders["tree_cycle"] = nominate(streams,SCHEDULES["tree_cycle"])
            queues = {}
            for name,order in orders.items():
                queues[name] = [products[i] for i,_ in allocate(d,products,order,cooldown[name])]
            if development:
                for name in ("tree_cycle","pointwise","boosted","tgat"):
                    queues[name] = archived_days[iso(d)][name]
            for name,queue in queues.items():
                alerts[name].extend((d,p) for p in queue)
            evidence = {}
            lookup = {p:i for i,p in enumerate(products)}
            for p in set(queues["paths"]+queues["tree_cycle"]):
                i = lookup[p]
                evidence[p] = dict(reviews=int(counts[i]),paths_used=int(mask[i].sum()),
                                   highest_shared_count=int(round(np.expm1(edges[i,0,3]))),
                                   days_to_record=lead(d,p,posts))
            rows.append(dict(day=iso(d),queues=queues,evidence=evidence))
    targets = {p:iso(s) for p,s in posts.items() if span[0] < s <= span[-1]+7}
    report = dict(start=iso(span[0]),end=iso(span[-1]),outcomes=targets,days=rows,folds=folds,
                  archive_sha256=CAMPAIGN_HASH,results={k:metrics(q,posts,span) for k,q in alerts.items()})
    report["classification"] = classification(span,data,alerts,posts)
    report["uncertainty"] = summarize(report,reference="tree_cycle")
    eligible = {p for d in span for p in data[d][0] if lead(d,p,posts)}
    report["eligible_campaigns"] = len(eligible)
    low = {d:([p for p,n in zip(data[d][0],data[d][4]) if n<=2],) for d in span}
    low_ids = {d:set(low[d][0]) for d in span}
    report["low_history"] = classification(span,low,{k:[(d,p) for d,p in q if p in low_ids[d]]
                                                       for k,q in alerts.items()},posts)
    checkpoint = dict(state=models["paths"].state_dict(),constants=[torch.tensor(v) for v in constants],
                      training_end=folds[-1]["train_end"],variant="paths")
    torch.save(checkpoint,OUT/f"{period}.pt")
    destination = OUT/f"{period}.json"
    destination.write_text(json.dumps(report,indent=1,allow_nan=False,sort_keys=True))
    print(period, {k:v["captured"] for k,v in report["results"].items()}, flush=True)
    print(f"Total {perf_counter()-started:.1f}s; median path inference and ranking {np.median(latency):.1f} ms")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive",type=Path)
    parser.add_argument("period",choices=("development","may"))
    args = parser.parse_args()
    torch.set_num_threads(1)
    with threadpool_limits(limits=1):
        run(args.archive,args.period)

