"""Expanding-window seven-day forecast comparison on Amazon development dates."""
import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path

import joblib
import numpy as np
import torch
from scipy.stats import rankdata
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from phase1.early_warning import (
    BUDGET, COOLDOWN, FEATURES, ROOT, START, TEST, iso, lead, make_snapshots,
    metrics, order_products, read_archive,
)

BLOCKS = tuple(range(START+a, START+b) for a,b in ((15,22),(22,29),(29,36),(36,48)))
METHODS = ("pairwise", "pointwise", "boosted", "volume", "overlap", "fusion", "tgat")
LINEAR_FEATURES = (*FEATURES, "rating_available")
OUTPUT = ROOT / "frontend/phase1/rolling-forecast.json"
CANDIDATES = ROOT / "data/phase1/forecast-candidates.npz"


def linear_inputs(x):
    """Produce ten continuous/indicator inputs without using outcomes."""
    values = x.copy()
    for i in (0,1,2,5,6,7,8):
        values[:,i] = np.log1p(values[:,i])
    return np.column_stack((values,np.isfinite(x[:,3])))


def within_day_pairs(transformed, labels, sizes, seed=1409):
    rng = np.random.default_rng(seed)
    differences = []
    offset = 0
    for size in sizes:
        day_y = labels[offset:offset+size]
        day_x = transformed[offset:offset+size]
        background = np.flatnonzero(~day_y)
        if len(background):
            for i in np.flatnonzero(day_y):
                sampled = rng.choice(background,min(32,len(background)),replace=False)
                differences.append(day_x[i]-day_x[sampled])
        offset += size
    if offset != len(labels) or not differences:
        raise ValueError("Training requires complete day groups and within-day contrasts")
    delta = np.concatenate(differences)
    return np.concatenate((delta,-delta)), np.repeat([1,0],len(delta))


def fit_block(snapshots,posts,start):
    training = range(START,start-7)
    inputs = [snapshots[d][1] for d in training]
    x = np.concatenate(inputs)
    y = np.asarray([lead(d,p,posts) is not None for d in training for p in snapshots[d][0]])
    transform = make_pipeline(SimpleImputer(strategy="median",keep_empty_features=True),StandardScaler())
    z = transform.fit_transform(linear_inputs(x))
    delta, direction = within_day_pairs(z,y,list(map(len,inputs)))
    pairwise = LogisticRegression(C=1,fit_intercept=False,max_iter=500).fit(delta,direction)
    pointwise = LogisticRegression(C=1,class_weight="balanced",max_iter=500).fit(z,y)
    boosted = HistGradientBoostingClassifier(max_iter=32,max_leaf_nodes=7,learning_rate=.06,
                    min_samples_leaf=40,l2_regularization=2,early_stopping=False,
                    random_state=13).fit(x,y)
    models = dict(transform=transform,pairwise=pairwise,pointwise=pointwise,boosted=boosted)
    details = dict(train_start=iso(training[0]),train_end=iso(training[-1]),
                   matured_through=iso(training[-1]+7),rows=len(x),positive_rows=int(y.sum()),
                   training_pairs=len(direction)//2)
    return models,details


def score_day(models,snapshot):
    products,x,_,tg_scores = snapshot
    z = models["transform"].transform(linear_inputs(x))
    scores = dict(pairwise=models["pairwise"].decision_function(z),
                  pointwise=models["pointwise"].decision_function(z),
                  boosted=models["boosted"].predict_proba(x)[:,1],
                  volume=x[:,2],overlap=x[:,8],fusion=(rankdata(x[:,2])+rankdata(x[:,8]))/2,
                  tgat=tg_scores)
    # Contributions add to the zero-intercept linear rank margin. They are
    # expressed relative to the fitted average standardized input.
    contribution = z*models["pairwise"].coef_[0]
    return products,scores,contribution


def allocate(day,products,ranking,last,budget=BUDGET):
    selected = []
    for position,i in enumerate(ranking,1):
        p = products[i]
        if day-last.get(p,-100000) >= COOLDOWN:
            selected.append((i,position))
            last[p] = day
            if len(selected) == budget:
                break
    return selected


def freeze_predictions(snapshots,posts):
    daily, folds = [], []
    last = {m:{} for m in METHODS}
    april_last = {m:{} for m in METHODS}
    april_alerts = defaultdict(list)
    alerts = defaultdict(list)
    catalog = sorted({p for block in BLOCKS for day in block for p in snapshots[day][0]})
    catalog_ids = {p:i for i,p in enumerate(catalog)}
    candidate_days = []
    offsets = [0]
    columns = defaultdict(list)
    for block in BLOCKS:
        # Only matured labels are available to the estimator.
        available_posts = {p:d for p,d in posts.items() if d < block[0]}
        models,details = fit_block(snapshots,available_posts,block[0])
        details.update(start=iso(block[0]),end=iso(block[-1]))
        for day in block:
            products,scores,contribution = score_day(models,snapshots[day])
            queues, explanations = {},{}
            for method,values in scores.items():
                order = order_products(day,products,values)
                if method == "pairwise":
                    ranks = np.empty(len(products),dtype=np.int32)
                    ranks[order] = np.arange(1,len(products)+1)
                    candidate_days.append(iso(day))
                    offsets.append(offsets[-1]+len(products))
                    columns["catalog_id"].append(np.array([catalog_ids[p] for p in products],dtype=np.int32))
                    columns["rank"].append(ranks)
                    columns["blocked"].append(np.array([day-last[method].get(p,-100000)<COOLDOWN for p in products]))
                    columns["contribution"].append(contribution)
                    columns["features"].append(snapshots[day][1])
                selection = allocate(day,products,order,last[method])
                queues[method] = [products[i] for i,_ in selection]
                alerts[method].extend((day,p) for p in queues[method])
                if method == "pairwise":
                    for i,rank in selection:
                        explanations[products[i]] = dict(rank=rank,margin=float(values[i]),
                                                         contributions=contribution[i].tolist())
                if day in TEST:
                    reset = allocate(day,products,order,april_last[method])
                    april_alerts[method].extend((day,products[i]) for i,_ in reset)
            daily.append(dict(day=iso(day),risk_set=len(products),queues=queues,
                              explanations=explanations))
        folds.append(details)
    candidates = dict(catalog=catalog,dates=candidate_days,offsets=offsets,
                      **{k:np.concatenate(v) for k,v in columns.items()})
    return daily,folds,alerts,april_alerts,models,candidates


def evaluate_period(alerts,posts,dates,snapshots):
    reachable = {p for d in dates for p in snapshots[d][0] if lead(d,p,posts)}
    results = {m:metrics([(d,p) for d,p in alerts[m] if d in dates],posts,dates) for m in METHODS}
    return dict(eligible=len(reachable),results=results)


def run(archive):
    events,posts = read_archive(archive)
    snapshots = make_snapshots(events,range(START,TEST[-1]+1))
    daily,folds,alerts,april_alerts,models,candidates = freeze_predictions(snapshots,posts)
    span = range(BLOCKS[0][0],BLOCKS[-1][-1]+1)
    for block,fold in zip(BLOCKS,folds):
        fold.update(evaluate_period(alerts,posts,block,snapshots))
    outcome_dates = {p:iso(d) for p,d in sorted(posts.items()) if span[0]<d<=span[-1]+7}
    payload = dict(start=iso(span[0]),end=iso(span[-1]),features=LINEAR_FEATURES,
                   budget=BUDGET,cooldown=COOLDOWN,folds=folds,days=daily,outcomes=outcome_dates,
                   april_reset=evaluate_period(april_alerts,posts,TEST,snapshots),
                   **evaluate_period(alerts,posts,span,snapshots))
    payload["queue_sha256"] = hashlib.sha256(json.dumps(
        [(d["day"],d["queues"]) for d in daily],sort_keys=True,separators=(",",":")).encode()).hexdigest()
    OUTPUT.write_text(json.dumps(payload,separators=(",",":"),allow_nan=False),encoding="utf8")
    np.savez_compressed(CANDIDATES,queue_sha256=payload["queue_sha256"],**candidates)
    joblib.dump(dict(models=models,features=LINEAR_FEATURES,trained_through=folds[-1]["train_end"]),
                ROOT/"reports/phase1/rolling-models.joblib",compress=3)
    return payload


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive",type=Path)
    torch.set_num_threads(1)
    with threadpool_limits(limits=1):
        result = run(parser.parse_args().archive)
    print(json.dumps(result["results"],indent=2))
