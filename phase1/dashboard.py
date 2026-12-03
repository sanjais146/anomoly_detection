"""Read-only dashboard views derived from the verified Phase 1 replay."""
from collections import Counter
from datetime import date, timedelta
from functools import lru_cache

import numpy as np
import torch
from fastapi import APIRouter, Query
from phase1.api import load
from phase1.prepare import EPOCH
from phase1.model import score

router = APIRouter()


def iso(day):
    return (EPOCH + timedelta(days=day)).isoformat()


@lru_cache(maxsize=1)
def replay():
    events, index, model, checkpoint = load()
    rows, tensors, positions = [], [], []

    def flush():
        if tensors:
            values = score(model, torch.from_numpy(np.stack(tensors)))
            for position, value in zip(positions, values):
                rows[position]["score"] = float(value)
                rows[position]["decision"] = "Flagged" if value >= checkpoint["threshold"] else "Below threshold"
            tensors.clear()
            positions.clear()

    for day, reviewer, product, rating in events:
        if day < checkpoint["first_test_day"]:
            continue
        known = index.products[product].prefix(day)
        rows.append(dict(day=iso(day), reviewer=reviewer, product=product, rating=rating,
                         score=None, decision="Unseen product"))
        if known:
            positions.append(len(rows)-1)
            tensors.append(index.tensor(day, reviewer, product))
            if len(tensors) == 256:
                flush()
    flush()
    return list(reversed(rows))


@router.get("/summary")
@lru_cache(maxsize=1)
def summary():
    events, index, _, pt = load()
    rows = replay()
    decisions = Counter(r["decision"] for r in rows)
    timeline = Counter(iso(day)[:7] for day, *_ in events)
    ratings = Counter(int(r) for *_, r in events)
    bins = [0]*10
    for row in rows:
        if row["score"] is not None:
            bins[min(9, int(row["score"]*10))] += 1
    return dict(events=len(events), users=len(index.users), products=len(index.products),
                timeline=sorted(timeline.items()), ratings=[ratings[i] for i in range(1,6)],
                bins=bins, decisions=decisions, held_out=len(rows), threshold=pt["threshold"],
                archive_start=iso(events[0][0]), start=iso(pt["first_test_day"]), end=iso(events[-1][0]))


@router.get("/reviews")
def reviews(search: str="", decision: str="", page: int=Query(1, ge=1)):
    needle=search.strip().lower()
    rows=[r for r in replay() if (not decision or r["decision"]==decision)
          and any(needle in r[k].lower() for k in ("reviewer","product","day"))]
    offset=(page-1)*15
    return dict(rows=rows[offset:offset+15],total=len(rows),page=page)


@router.get("/neighborhood")
def neighborhood(product: str, before: date | None = None):
    events, index, _, _=load()
    history=index.products.get(product)
    cutoff = (before-EPOCH).days if before else events[-1][0]+1
    end = history.prefix(cutoff) if history else 0
    as_of = iso(min(cutoff-1,events[-1][0])) if cutoff > (date.min-EPOCH).days else None
    if not end:
        return {"nodes":[], "edges":[], "as_of":as_of}
    nodes={"p:"+product:dict(id="p:"+product,label=product,group="product")}
    edges={}
    for reviewer,_ in history.rows[max(0,end-20):end]:
        uid="u:"+reviewer
        nodes[uid]=dict(id=uid,label=reviewer,group="reviewer")
        reviewer_history = index.users[reviewer]
        n = reviewer_history.prefix(cutoff)
        for other,_ in reviewer_history.rows[max(0,n-4):n]+[(product,0)]:
            pid="p:"+other
            nodes[pid]=dict(id=pid,label=other,group="product")
            edges[(uid,pid)]={"from":uid,"to":pid}
    return dict(nodes=list(nodes.values()),edges=list(edges.values()),as_of=as_of)
