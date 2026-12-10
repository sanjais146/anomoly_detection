"""Serve the fixed-budget comparison and the selected trajectory forecast."""
from datetime import date
from functools import lru_cache
import json
from typing import Literal

from fastapi import APIRouter, HTTPException
import joblib
import numpy as np
from pydantic import Field

from phase1.early_warning import order_products
from phase1.prepare import EPOCH
from phase1.rolling_forecast import allocate
from phase2.api import Batch, Review
from phase3.experiment import OUT
from phase3.trajectory import HISTORY, predict, trajectory_inputs

router = APIRouter(prefix="/phase3/trajectory",tags=["Phase 3 fixed-budget forecast"])


class TrajectoryBatch(Batch):
    reviews: list[Review] = Field(max_length=150000)


@router.get("/evaluation/{period}")
def evaluation(period: Literal["fresh","historical","development","may"]):
    if period in ("fresh","historical"):
        return json.loads((OUT/f"trajectory-{period}.json").read_text())
    selection = json.loads((OUT/"trajectory-selection.json").read_text())
    return dict(selection["periods"][period],selected=selection["selected"])


@lru_cache(maxsize=1)
def checkpoint():
    return joblib.load(OUT/"trajectory-live.joblib")


def issue(day,products,values,prior,package):
    policy = package["policy"]
    queue = []
    if products:
        scores = predict(package["models"],values,(policy,))[policy]
        order = order_products(day,products,scores)
        queue = [dict(product=products[i],rank=rank,score=float(scores[i]))
                 for i,rank in allocate(day,products,order,prior)]
    return dict(as_of=date.fromordinal(EPOCH.toordinal()+day),policy=policy,
                trained_through=package["train_end"],eligible_products=len(products),queue=queue)


@router.post("/score")
def score(batch: TrajectoryBatch):
    package = checkpoint()
    train_end = date.fromisoformat(package["train_end"])
    if (batch.as_of-train_end).days < 8:
        raise HTTPException(422,"The forecast must follow the training label window.")
    if any(stamp >= batch.as_of for stamp in batch.last_alerts.values()):
        raise HTTPException(422,"Prior alerts must precede the forecast date.")
    day = (batch.as_of-EPOCH).days
    rows = [((r.day-EPOCH).days,r.reviewer,r.product,r.stars) for r in batch.reviews
            if 0 <= (batch.as_of-r.day).days < HISTORY]
    products,values = trajectory_inputs(day,rows)
    prior = {p:(stamp-EPOCH).days for p,stamp in batch.last_alerts.items()}
    return dict(issue(day,products,values,prior,package),reviews_used=len(rows))


@router.get("/closing-replay")
def closing_replay():
    with np.load(OUT/"trajectory-replay.npz",allow_pickle=False) as replay:
        products = replay["products"].tolist()
        return issue(int(replay["day"]),products,replay["values"],
                     dict(zip(products,replay["previous"].tolist())),checkpoint())

