"""Serve the first-campaign policy with optional dated confirmations supplied by the caller."""
from datetime import date
from functools import lru_cache
import json
from typing import Literal

from fastapi import APIRouter, HTTPException
import joblib
import numpy as np
from pydantic import BaseModel, Field, model_validator

from phase1.prepare import EPOCH
from phase2.api import Identifier
from phase3.discovery import issue
from phase3.experiment import OUT
from phase3.trajectory import HISTORY, trajectory_inputs
from phase3.trajectory_api import TrajectoryBatch

router = APIRouter(prefix="/phase3/discovery",tags=["Phase 3 first-campaign discovery"])
Policy = Literal["tree_cycle","three_state","registry_phase2","registry_three_state"]


class Confirmation(BaseModel):
    recruitment_day: date
    available_on: date

    @model_validator(mode="after")
    def check_dates(self):
        if self.available_on < self.recruitment_day:
            raise ValueError("A confirmation cannot precede recruitment")
        return self


class DiscoveryBatch(TrajectoryBatch):
    confirmations: dict[Identifier,Confirmation] = Field(default_factory=dict,max_length=50000)


def known_cases(batch):
    return {p for p,case in batch.confirmations.items()
            if case.available_on <= batch.as_of and (batch.as_of-case.recruitment_day).days>7}


@lru_cache(maxsize=1)
def checkpoint():
    return joblib.load(OUT/"discovery-live.joblib")


def forecast(day,products,values,prior,cases,policy):
    package = checkpoint()
    queue = []
    if products:
        ranks = package["model"].rankings(day,products,values,
                                          include_three_state=policy in ("three_state","registry_three_state"))
        queue = [dict(product=products[i],rank=rank)
                 for i,rank in issue(day,products,ranks,prior,policy,cases)]
    return dict(as_of=date.fromordinal(EPOCH.toordinal()+day),trained_through=package["train_end"],
                policy=policy,eligible_products=len(products),
                known_cases_in_catalog=len(set(products)&cases) if policy.startswith("registry_") else 0,
                queue=queue)


@router.post("/score")
def score(batch: DiscoveryBatch, policy: Policy="three_state"):
    train_end = date.fromisoformat(checkpoint()["train_end"])
    if (batch.as_of-train_end).days<8:
        raise HTTPException(422,"The forecast must follow the training label window.")
    if any(stamp>=batch.as_of for stamp in batch.last_alerts.values()):
        raise HTTPException(422,"Prior alerts must precede the forecast date.")
    day = (batch.as_of-EPOCH).days
    rows = [((r.day-EPOCH).days,r.reviewer,r.product,r.stars) for r in batch.reviews
            if 0 <= (batch.as_of-r.day).days < HISTORY]
    products,values = trajectory_inputs(day,rows)
    prior = {p:(stamp-EPOCH).days for p,stamp in batch.last_alerts.items()}
    return dict(forecast(day,products,values,prior,known_cases(batch),policy),reviews_used=len(rows))


@router.get("/evaluation/{period}")
def evaluation(period: Literal["winter","development","may"]):
    return json.loads((OUT/f"discovery-{period}.json").read_text())


@router.get("/closing-replay")
def closing_replay(policy: Policy="three_state"):
    with np.load(OUT/"discovery-replay.npz",allow_pickle=False) as replay:
        products = replay["products"].tolist()
        cases = {p for p,known in zip(products,replay["cases"]) if known}
        return forecast(int(replay["day"]),products,replay["values"],
                        dict(zip(products,replay[policy].tolist())),cases,policy)

