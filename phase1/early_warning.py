"""Prospective seven-day recruitment watchlists on the March-April development cohort."""
import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path
from statistics import median

import joblib
import numpy as np
import torch
from scipy.stats import rankdata
from sklearn.ensemble import HistGradientBoostingClassifier
from threadpoolctl import threadpool_limits

from phase1.campaign import BUDGET, COOLDOWN, ROOT, START, Window, iso, read_archive, tgat_daily

FEATURES = ("seven_day_reviews", "previous_week_reviews", "volume_ratio", "mean_stars",
            "five_star_share", "days_since_review", "distinct_reviewers", "raw_overlap",
            "adjusted_overlap")
TRAIN = range(START, START+16)
VALID = range(START+23, START+29)
TEST = range(START+36, START+48)
METHODS = ("learned", "volume", "overlap", "fusion", "tgat")


def snapshot(day, rows):
    rows = [r for r in rows if day-28 < r[0] <= day]
    history = defaultdict(list)
    window = Window(rows)
    for event in rows:
        history[event[2]].append(event)
    products = sorted(history)
    features, partners = [], []
    for p in products:
        reviews = history[p]
        recent = [r for r in reviews if day-7 < r[0] <= day]
        previous = sum(day-14 < r[0] <= day-7 for r in reviews)
        stars = [r[3] for r in recent]
        raw, best = window.inspect(p)
        features.append([len(recent), previous, (1+len(recent))/(1+previous),
                         np.mean(stars) if stars else np.nan,
                         np.mean(np.array(stars)==5) if stars else np.nan,
                         day-max(r[0] for r in reviews), len(window.by_product[p]),
                         raw, best["score"] if best else 0.])
        partners.append(best["partner"] if best else None)
    return products, np.asarray(features), partners


def lead(day, product, posts):
    delta = posts.get(product, day)-day
    return delta if 1 <= delta <= 7 else None


def product_ties(day, products):
    return [hashlib.sha256(f"{day}|{p}".encode()).digest() for p in products]


def order_products(day, products, scores, ties=None):
    if ties is None:
        ties = product_ties(day, products)
    return sorted(range(len(products)),key=lambda i:(-scores[i],ties[i]))


def replay(model, snapshots, dates):
    past = {m:{} for m in METHODS}
    alerts = {m:[] for m in METHODS}
    watchlists = []
    previous_ranks = {}
    for day in dates:
        products, x, partners, tgat = snapshots[day]
        volumes, overlap = x[:,2], x[:,8]
        scores = dict(learned=model.predict_proba(x)[:,1], volume=volumes, overlap=overlap,
                      fusion=(rankdata(volumes)+rankdata(overlap))/2, tgat=tgat)
        queue = []
        for method, values in scores.items():
            order = order_products(day,products,values)
            selected = 0
            for rank, i in enumerate(order,1):
                p = products[i]
                if day-past[method].get(p,-100000) < COOLDOWN:
                    continue
                past[method][p] = day
                alerts[method].append((day,p))
                if method == "learned":
                    queue.append(dict(product=p,rank=rank,previous_rank=previous_ranks.get(p),
                                      last_review=iso(day-int(x[i,5])),recent=int(x[i,0]),
                                      previous=int(x[i,1]),shared=int(x[i,7]),partner=partners[i]))
                selected += 1
                if selected == BUDGET:
                    break
            if method == "learned":
                previous_ranks = {products[i]:rank for rank,i in enumerate(order,1)}
        watchlists.append(dict(day=iso(day),as_of_plus_seven=iso(day+7),queue=queue))
    return alerts, watchlists


def metrics(alerts, posts, dates):
    targets = {p for p,start in posts.items() if dates[0] < start <= dates[-1]+7}
    hits = {}
    for day,p in alerts:
        advance = lead(day,p,posts)
        if advance:
            hits[p] = max(advance,hits.get(p,0))
    return dict(campaigns=len(targets),captured=len(hits),missed=len(targets)-len(hits),
                median_lead=median(hits.values()) if hits else None,alerts=len(alerts))


def make_snapshots(events, dates=None):
    if dates is None:
        dates = (*TRAIN, *VALID, *TEST)
    requested = set(dates)
    last_day = max(requested)
    daily = defaultdict(list)
    for row in events:
        daily[row[0]].append(row)
    tgat = tgat_daily([e for e in events if e[0]<=last_day])
    latest, snapshots = {}, {}
    for day in range(START,last_day+1):
        for p in {r[2] for r in daily[day]}:
            if (day,p) in tgat:
                latest[p] = (day,tgat[day,p])
        if day not in requested:
            continue
        rows = [e for d in range(day-27, day+1) for e in daily[d]]
        products,x,partners = snapshot(day,rows)
        tg_scores = [latest[p][1] if p in latest and latest[p][0]>day-28 else -1 for p in products]
        snapshots[day] = products,x,partners,tg_scores

    return snapshots


def run(archive):
    events, posts = read_archive(archive)
    snapshots = make_snapshots(events)
    x = np.concatenate([snapshots[d][1] for d in TRAIN])
    y = [bool(lead(d,p,posts)) for d in TRAIN for p in snapshots[d][0]]
    candidates = []
    for iterations in (32,64):
        model = HistGradientBoostingClassifier(max_iter=iterations,max_leaf_nodes=7,
                    learning_rate=.06,min_samples_leaf=40,l2_regularization=2,
                    early_stopping=False,random_state=13).fit(x,y)
        alerts,_ = replay(model,snapshots,VALID)
        candidates.append((metrics(alerts["learned"],posts,VALID)["captured"],model))
    _, model = max(candidates,key=lambda c:c[0])
    alerts,days = replay(model,snapshots,TEST)
    outcomes = {p:iso(start) for p,start in sorted(posts.items())
                if TEST[0] < start <= TEST[-1]+7}
    reachable = {p for day in TEST for p in snapshots[day][0] if lead(day,p,posts)}
    artifact = dict(features=FEATURES,eligible_campaigns=len(reachable),train=[iso(TRAIN[0]),iso(TRAIN[-1])],
                    validation=[iso(VALID[0]),iso(VALID[-1])],test=[iso(TEST[0]),iso(TEST[-1])],
                    training_rows=len(y),positive_rows=sum(y),iterations=model.max_iter,
                    validation_captures={m.max_iter:n for n,m in candidates},
                    results={m:metrics(a,posts,TEST) for m,a in alerts.items()},
                    days=days,outcomes=outcomes)
    joblib.dump(dict(model=model,features=FEATURES),ROOT/"reports/phase1/early-warning.joblib",compress=3)
    (ROOT/"frontend/phase1/early-warning.json").write_text(json.dumps(artifact,indent=2),encoding="utf8")
    return artifact


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive",type=Path)
    torch.set_num_threads(1)
    with threadpool_limits(limits=1):
        result = run(parser.parse_args().archive)
    print(json.dumps(result["results"],indent=2))
