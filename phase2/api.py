"""Serve the final Phase 2 checkpoint on caller-supplied Amazon review batches."""
import joblib
import gzip
import json
from dataclasses import dataclass, replace
from datetime import date
from functools import lru_cache
from typing import Annotated, Literal

import numpy as np
import torch
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, RedirectResponse
from pydantic import BaseModel, Field, StringConstraints

from phase1.prepare import EPOCH, ROOT
from phase1.early_warning import order_products, product_ties
from phase1.rolling_forecast import allocate
from phase2.decision_metrics import SCHEDULES
from phase2.capacity import BUDGETS, POLICIES
from phase2.consensus import consensus_orders, nominations, eligible_nominations
from catboost import CatBoostRanker
from phase2.experiment import ACTIVITY, GRAPH, OUT, Ranker, daily_inputs

router = APIRouter(prefix="/phase2", tags=["Phase 2"])
Identifier = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]


class Review(BaseModel):
    day: date
    reviewer: Identifier
    product: Identifier
    stars: float = Field(ge=1, le=5, allow_inf_nan=False)


class Batch(BaseModel):
    as_of: date
    reviews: list[Review] = Field(max_length=50000)
    last_alerts: dict[Identifier, date] = Field(default_factory=dict, max_length=50000)


@lru_cache(maxsize=1)
def load_ranker():
    checkpoint = torch.load(OUT/"two-branch.pt", map_location="cpu", weights_only=True)
    if tuple(checkpoint["fields"]) != ACTIVITY + GRAPH:
        raise ValueError("Checkpoint feature order differs from the runtime")
    model = Ranker(("activity", "graph"))
    model.load_state_dict(checkpoint["state"])
    return model.eval(), checkpoint


@router.get("/", include_in_schema=False)
def workspace():
    return RedirectResponse("/phase1/#campaign-forecast")


@router.get("/evaluation", include_in_schema=False)
def evaluation():
    return FileResponse(OUT/"review.html")


@dataclass(frozen=True)
class PreparedDay:
    as_of: date
    review_count: int
    ties: list[bytes]
    products: list[str]
    values: np.ndarray
    prior: dict[str, int]


def prepare_day(batch: Batch):
    _, checkpoint = load_ranker()
    train_day = date.fromisoformat(checkpoint["trained_through"])
    if (batch.as_of - train_day).days < 8:
        raise HTTPException(422, "Forecast date must follow the checkpoint's seven-day label window.")
    if any(stamp >= batch.as_of for stamp in batch.last_alerts.values()):
        raise HTTPException(422, "Prior alert dates must precede the forecast date.")
    day = (batch.as_of - EPOCH).days
    rows = sorted(((r.day-EPOCH).days, r.reviewer, r.product, r.stars)
                  for r in batch.reviews if 0 <= (batch.as_of-r.day).days < 28)
    products, values = daily_inputs(day, rows) if rows else ([], np.empty((0, len(ACTIVITY)+len(GRAPH))))
    prior = {p:(stamp-EPOCH).days for p,stamp in batch.last_alerts.items()}
    return PreparedDay(batch.as_of,len(rows),product_ties(day, products),products,values,prior)


Policy = Literal["activity_only", "two_branch", "interleaved", "reciprocal", "daily_tree", "tree_cycle", "eligible_cycle", "adaptive_cycle", "tree_first", "balanced_cycle", "density", "density_cycle"]


@lru_cache(maxsize=1)
def activity_model():
    model = Ranker(("activity",))
    model.load_state_dict(torch.load(OUT/"activity-only.pt", map_location="cpu", weights_only=True))
    return model.eval()


@lru_cache(maxsize=1)
def daily_ranker():
    model = CatBoostRanker()
    model.load_model(str(OUT/"daily-ranker.cbm"))
    return model


@lru_cache(maxsize=1)
def density_model():
    return joblib.load(OUT/"density.joblib")


def validate_budget(policy, budget):
    if budget not in BUDGETS:
        raise HTTPException(422, "Daily slots must be 1, 3, 5 or 10.")
    if budget != 5 and policy not in POLICIES:
        raise HTTPException(422, "Variable capacity is supported for three-model nominations and activity only.")


def score_day(prepared: PreparedDay, policy: Policy = "two_branch", budget: int = 5):
    model, checkpoint = load_ranker()
    products, values = prepared.products, prepared.values
    result = dict(as_of=prepared.as_of, trained_through=date.fromisoformat(checkpoint["trained_through"]),
                  reviews_used=prepared.review_count, eligible_products=len(products), queue=[])
    if not products:
        return result
    day = (prepared.as_of-EPOCH).days
    filled = np.where(np.isfinite(values), values, checkpoint["median"].numpy())
    scaled = ((filled-checkpoint["mean"].numpy())/checkpoint["scale"].numpy()).astype("float32")
    with torch.inference_mode():
        terms = model.components(torch.from_numpy(scaled))
        scores = (terms["activity"]+terms["graph"]).numpy()
    combined_order = order_products(day,products,scores,prepared.ties)
    order = combined_order
    schedule = final_schedule() if policy == "adaptive_cycle" else policy
    if schedule in ("density","density_cycle"):
        density_order = order_products(day,products,density_model().score(scaled),prepared.ties)
        order = density_order
    if schedule in (*SCHEDULES,"daily_tree","eligible_cycle","density_cycle"):
        tree_order = order_products(day, products, daily_ranker().predict(values,thread_count=1),prepared.ties)
        order = tree_order
    if schedule in (*SCHEDULES,"activity_only","interleaved","reciprocal","eligible_cycle","density_cycle"):
        with torch.inference_mode():
            activity_scores = activity_model()(torch.from_numpy(scaled)).numpy()
        activity_order = order_products(day, products, activity_scores,prepared.ties)
        if schedule == "activity_only":
            order = activity_order
        elif schedule == "density_cycle":
            order = nominations((activity_order,combined_order,tree_order,density_order),(0,1,3,1,2))
        elif schedule in (*SCHEDULES,"eligible_cycle"):
            order = nominations((activity_order,combined_order,tree_order),
                                SCHEDULES["tree_cycle" if policy == "eligible_cycle" else schedule])
        else:
            order = consensus_orders(day,products,activity_order,combined_order)[policy]
    source_details = {}
    if policy == "eligible_cycle":
        eligible = eligible_nominations(day,products,dict(activity_only=activity_order,
            two_branch=combined_order,daily_tree=tree_order),prepared.prior)
        raw_rank = {i:rank for rank,i in enumerate(order,1)}
        chosen = [(i,raw_rank[i]) for i,_,_ in eligible]
        source_details = {i:dict(nominator=name,source_rank=rank) for i,name,rank in eligible}
    else:
        chosen = allocate(day, products, order, prepared.prior.copy(),budget=budget)
    result["queue"] = [dict(slot=slot, product=products[i], rank=rank, score=float(scores[i]),
                            activity=float(terms["activity"][i]), graph=float(terms["graph"][i]), **source_details.get(i,{}))
                       for slot,(i,rank) in enumerate(chosen,1)]
    return result


@router.post("/forecast")
def forecast(batch: Batch, policy: Policy = "two_branch", budget: int = 5):
    validate_budget(policy,budget)
    return score_day(prepare_day(batch), policy,budget)


@router.get("/development")
def development():
    return FileResponse(OUT/"development.json", media_type="application/json")


@lru_cache(maxsize=1)
def closing_inputs():
    with gzip.open(OUT/"closing-batch.json.gz", "rb") as source:
        return prepare_day(Batch.model_validate_json(source.read()))


@router.post("/closing-replay")
def closing_replay(policy: Policy = "two_branch", budget: int = 5):
    validate_budget(policy,budget)
    prepared = closing_inputs()
    if policy != "two_branch":
        prepared = replace(prepared, prior=closing_prior(policy,budget))
    return score_day(prepared, policy,budget)


@lru_cache(maxsize=24)
def closing_prior(policy: Policy, budget: int = 5):
    report = json.loads((OUT/"development.json").read_text())
    return {p:(date.fromisoformat(row["day"])-EPOCH).days for row in report["days"][:-1]
            for p in (row["queues"] if budget == 5 else row["capacity_queues"][str(budget)])[policy]}


@lru_cache(maxsize=1)
def final_schedule():
    report = json.loads((OUT/"development.json").read_text())
    final = report["folds"][-1]
    if final["trained_through"] != load_ranker()[1]["trained_through"]:
        raise ValueError("Adaptive schedule and checkpoint cutoffs differ")
    return final["schedule"]
