"""Compare first-campaign policies under matched investigation capacity."""
import argparse
from datetime import date
import json
from pathlib import Path

import joblib
import numpy as np
import torch
from threadpoolctl import threadpool_limits

from phase1.campaign import START, iso
from phase1.early_warning import metrics
from phase1.prepare import EPOCH
from phase1.rolling_forecast import BLOCKS
from phase1.rolling_uncertainty import summarize
from phase2.decision_metrics import classification
from phase3.discovery import DiscoveryModel, POLICIES, issue, training_states
from phase3.experiment import MAY, OUT
from phase3.trajectory import HISTORY, trajectory_inputs
from phase3.trajectory_experiment import read_period, write_json


def evaluate(data,posts,blocks,start,period):
    span = range(blocks[0][0],blocks[-1][-1]+1)
    last = {k:{} for k in POLICIES}
    alerts = {k:[] for k in POLICIES}
    days,folds = [],[]
    if period in ("development","may"):
        previous = json.loads((OUT/f"{period}.json").read_text())
        expected = {r["day"]:r["queues"]["tree_cycle"] for r in previous["days"]}
    else:
        expected = {}
    for block in blocks:
        prior = range(start,block[0]-7)
        known = {p:d for p,d in posts.items() if d<block[0]}
        states = training_states(prior,data,known)
        raw = np.concatenate([data[d][1] for d in prior])
        model = DiscoveryModel.fit(data,prior,raw,states)
        folds.append(dict(first=iso(block[0]),last=iso(block[-1]),trained_through=iso(prior[-1]),
                          training_matured_through=iso(prior[-1]+7),
                          class_counts=np.bincount(states,minlength=3).tolist()))
        for d in block:
            products,values = data[d]
            rankings = model.rankings(d,products,values)
            cases = {p for p,stamp in posts.items() if stamp+7<d}
            queues = {}
            for policy in POLICIES:
                if period=="may" and d==span[-1]:
                    if policy==POLICIES[0]:
                        payload = dict(products=np.asarray(products),day=d,values=values,
                                       cases=np.asarray([p in cases for p in products]))
                    payload[policy] = np.asarray([last[policy].get(p,-100000) for p in products])
                queue = [products[i] for i,_ in issue(d,products,rankings,last[policy],policy,cases)]
                if len(set(queue))!=5:
                    raise ValueError("Investigation capacity differs")
                queues[policy] = queue
                alerts[policy].extend((d,p) for p in queue)
            if expected and queues["tree_cycle"] != expected[iso(d)]:
                raise ValueError(f"Phase 2 queue mismatch on {iso(d)}")
            days.append(dict(day=iso(d),queues=queues))
    report = dict(start=iso(span[0]),end=iso(span[-1]),days=days,folds=folds,
                  outcomes={p:iso(s) for p,s in posts.items() if span[0]<s<=span[-1]+7},
                  results={k:metrics(q,posts,span) for k,q in alerts.items()},
                  classification=classification(span,data,alerts,posts))
    report["comparisons"] = {k:summarize(report,reference=k) for k in ("tree_cycle","registry_phase2")}
    write_json(f"discovery-{period}.json",report)
    if period=="may":
        joblib.dump(dict(model=model,train_end=iso(prior[-1])),OUT/"discovery-live.joblib",compress=3)
        np.savez_compressed(OUT/"discovery-replay.npz",**payload)
    print(period,{k:v["captured"] for k,v in report["results"].items()},flush=True)


def run(archive,period):
    start = START
    if period=="winter":
        first = (date(2019,12,8)-EPOCH).days
        end = (date(2020,1,24)-EPOCH).days
        start = first-91
        blocks = [range(d,min(d+7,end+1)) for d in range(first,end+1,7)]
    elif period=="may":
        end = MAY+23
        blocks = [range(d,min(d+7,end+1)) for d in range(MAY,end+1,7)]
    else:
        blocks = BLOCKS
        end = blocks[-1][-1]
    daily,posts = read_period(archive,end,start,include_earlier_cases=True)
    data = {d:trajectory_inputs(d,(r for k in range(d-HISTORY+1,d+1) for r in daily[k]))
            for d in range(start,end+1)}
    evaluate(data,posts,blocks,start,period)


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive",type=Path)
    parser.add_argument("period",choices=("winter","may","development"))
    args=parser.parse_args()
    torch.set_num_threads(1)
    with threadpool_limits(limits=1):
        run(args.archive,args.period)

