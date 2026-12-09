"""Serve the final Phase 2 checkpoint on caller-supplied Amazon review batches."""
import gzip
from datetime import date
from functools import lru_cache
from typing import Annotated

import numpy as np
import torch
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, RedirectResponse
from pydantic import BaseModel, Field, StringConstraints

from phase1.prepare import EPOCH, ROOT
from phase1.early_warning import order_products
from phase1.rolling_forecast import allocate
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


@router.post("/forecast")
def forecast(batch: Batch):
    model, checkpoint = load_ranker()
    train_day = date.fromisoformat(checkpoint["trained_through"])
    if (batch.as_of - train_day).days < 8:
        raise HTTPException(422, "Forecast date must follow the checkpoint's seven-day label window.")
    if any(stamp >= batch.as_of for stamp in batch.last_alerts.values()):
        raise HTTPException(422, "Prior alert dates must precede the forecast date.")
    day = (batch.as_of - EPOCH).days
    rows = sorted(((r.day-EPOCH).days, r.reviewer, r.product, r.stars)
                  for r in batch.reviews if 0 <= (batch.as_of-r.day).days < 28)
    result = dict(as_of=batch.as_of, trained_through=train_day, reviews_used=len(rows),
                  eligible_products=0, queue=[])
    if not rows:
        return result
    products, values = daily_inputs(day, rows)
    filled = np.where(np.isfinite(values), values, checkpoint["median"].numpy())
    scaled = ((filled-checkpoint["mean"].numpy())/checkpoint["scale"].numpy()).astype("float32")
    with torch.inference_mode():
        terms = model.components(torch.from_numpy(scaled))
        scores = (terms["activity"]+terms["graph"]).numpy()
    prior = {p:(stamp-EPOCH).days for p,stamp in batch.last_alerts.items()}
    chosen = allocate(day, products, order_products(day,products,scores), prior)
    result["eligible_products"] = len(products)
    result["queue"] = [dict(slot=slot, product=products[i], rank=rank, score=float(scores[i]),
                            activity=float(terms["activity"][i]), graph=float(terms["graph"][i]))
                       for slot,(i,rank) in enumerate(chosen,1)]
    return result


@router.get("/development")
def development():
    return FileResponse(OUT/"development.json", media_type="application/json")


@router.post("/closing-replay")
def closing_replay():
    with gzip.open(OUT/"closing-batch.json.gz", "rb") as source:
        return forecast(Batch.model_validate_json(source.read()))
