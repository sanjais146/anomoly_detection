"""Post-fit audit of the immutable Phase 1 April watchlist."""
import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

import joblib
import numpy as np
import torch
from threadpoolctl import threadpool_limits

from phase1.early_warning import (BUDGET, COOLDOWN, FEATURES, METHODS, ROOT, TEST,
                                  iso, lead, make_snapshots, order_products, read_archive, replay)

BASE = ROOT / "frontend/phase1/early-warning.json"
OUTPUT = ROOT / "frontend/phase1/forecast-audit.json"
GROUPS = ("volume", "ratings", "coordination")


def neutral_reference(row, group):
    """Replace one evidence family with a specified scenario for local sensitivity."""
    changed = row.copy()
    if group == "volume":
        changed[0], changed[2] = row[1], 1.0
    elif group == "ratings":
        changed[[3, 4]] = np.nan
    elif group == "coordination":
        changed[[7, 8]] = 0.0
    else:
        raise ValueError(group)
    return changed


def random_benchmark(snapshots, posts, trials=500, seed=1409):
    rng = np.random.default_rng(seed)
    results = []
    for _ in range(trials):
        past, hits = {}, set()
        for day in TEST:
            products = snapshots[day][0]
            # Uniform random order. Cooldown is maintained separately for each trial.
            selected = 0
            for i in rng.permutation(len(products)):
                p = products[i]
                if day-past.get(p, -100000) < COOLDOWN:
                    continue
                past[p] = day
                if lead(day,p,posts):
                    hits.add(p)
                selected += 1
                if selected == BUDGET:
                    break
        results.append(len(hits))
    return dict(trials=trials,seed=seed,histogram=dict(sorted(Counter(results).items())),
                mean=float(np.mean(results)),median=float(np.median(results)),
                central_range=np.quantile(results,[.025,.975],method="nearest").tolist())


def audit(archive):
    baseline = json.loads(BASE.read_text())
    events, posts = read_archive(archive)
    snapshots = make_snapshots(events)
    checkpoint = joblib.load(ROOT/"reports/phase1/early-warning.joblib")
    if tuple(checkpoint["features"]) != FEATURES:
        raise ValueError("Checkpoint feature schema mismatch")
    model = checkpoint["model"]
    alerts, days = replay(model,snapshots,TEST)
    if days != baseline["days"]:
        raise ValueError("Replay differs from the frozen release")
    ledger = {m:defaultdict(list) for m in METHODS}
    first = {m:{} for m in METHODS}
    for m in METHODS:
        for day,p in alerts[m]:
            ledger[m][iso(day)].append(p)
            if lead(day,p,posts):
                first[m].setdefault(p,iso(day))
    cases = {}
    best_rank = {}
    histories = defaultdict(list)
    for day, frozen in zip(TEST,days):
        products, x, _, _ = snapshots[day]
        ix = {p:i for i,p in enumerate(products)}
        scores = model.predict_proba(x)[:,1]
        for rank,i in enumerate(order_products(day,products,scores),1):
            p = products[i]
            if lead(day,p,posts):
                best_rank[p] = min(rank,best_rank.get(p,rank))
        for p in products:
            i = ix[p]
            histories[p].append([iso(day),int(x[i,0]),int(x[i,1]),int(x[i,7])])
        evidence = {}
        for row in frozen["queue"]:
            p = row["product"]
            i = ix[p]
            changes = np.stack([neutral_reference(x[i],k) for k in GROUPS])
            shifted = model.predict_proba(changes)[:,1]
            evidence[p] = dict(score=float(scores[i]),
                               scenarios=dict(zip(GROUPS,shifted.tolist())),
                               history=list(histories[p]),
                               methods=[m for m in METHODS if p in ledger[m][iso(day)]])
        cases[iso(day)] = evidence
    missed = baseline["outcomes"].keys()-first["learned"].keys()
    buckets = Counter()
    for p in missed:
        rank = best_rank.get(p)
        if rank is None:
            buckets["outside_risk_set"] += 1
        elif rank <= BUDGET:
            buckets["top_five_on_cooldown"] += 1
        elif rank <= 25:
            buckets["rank_6_to_25"] += 1
        else:
            buckets["below_top_25"] += 1
    return dict(cases=cases,ledger=ledger,first_warnings=first,misses=buckets,
                random=random_benchmark(snapshots,posts))


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("archive",type=Path)
    torch.set_num_threads(1)
    with threadpool_limits(limits=1):
        result=audit(parser.parse_args().archive)
    OUTPUT.write_text(json.dumps(result,separators=(",",":"),allow_nan=False),encoding="utf8")
    print(json.dumps(result["random"]))
