"""Recompute product-level scores from dated reviews, independently of archived predictions."""
import csv
from datetime import date
from functools import lru_cache
import logging
import pickle
from typing import Annotated

from fastapi import APIRouter,HTTPException
from fastapi.responses import FileResponse
import joblib
import numpy as np
from pydantic import BaseModel, Field, StringConstraints

from product_benchmark.baseline import ENDS,OUT,read_stage
from product_benchmark.coordination import ACTIVITY,ALL_FIELDS,VARIANTS,product_inputs,reference_links
from product_benchmark.lifecycle import LIFETIME,lifetime_inputs

router = APIRouter(prefix="/product-benchmark",tags=["Product detection"])


Identifier = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]


class Review(BaseModel):
    day: date
    reviewer: Identifier
    product: Identifier
    stars: float = Field(ge=1, le=5, allow_inf_nan=False)


class ProductBatch(BaseModel):
    product: Identifier
    as_of: date
    reviews: list[Review] = Field(max_length=150000)


@lru_cache(maxsize=1)
def deployment():
    try:
        report,manifest = read_stage(OUT,"coordination-validation.json")
        roles = {r["asin"]:r["split"] for r in csv.DictReader(manifest.decode().splitlines())}
        bundle = joblib.load(OUT/"coordination.joblib")
        if tuple(bundle["fields"])!=ALL_FIELDS+LIFETIME:
            raise ValueError("Saved feature order mismatch")
        widths = {name:len(ACTIVITY if name.endswith("activity") else ALL_FIELDS) for name in VARIANTS}
        widths.update(additive_graph=len(ALL_FIELDS),additive_lifetime=len(ALL_FIELDS+LIFETIME))
        if bundle["widths"]!=widths or set(bundle["models"])!=set(widths):
            raise ValueError("Saved scoring models do not match the product benchmark")
        thresholds = {name:{policy:report["methods"][name][policy]["calibration"]["threshold"]
                            for policy in ("high_recall","balanced_f1")} for name in widths}
        if bundle["thresholds"]!=thresholds:
            raise ValueError("Saved thresholds differ from the calibration report")
    except (OSError, KeyError, ValueError, TypeError, EOFError, pickle.UnpicklingError) as error:
        logging.getLogger(__name__).exception("Invalid Phase 1 scoring files")
        raise HTTPException(503,"Restore the matching Phase 1 cohort, validation report and scoring models, then retry.") from error
    return bundle,{p for p,r in roles.items() if r=="train"},{p for p,r in roles.items() if r=="test"}


@router.get("")
def dashboard():
    return FileResponse(OUT/"coordination-review.html",media_type="text/html",headers={"Cache-Control":"no-store"})


@router.get("/history")
def earlier_comparison():
    return FileResponse(OUT/"history-review.html",media_type="text/html")


@router.get("/example")
def example():
    return FileResponse(OUT/"product-example.json",media_type="application/json")


@router.post("/score")
def score_product(batch: ProductBatch):
    bundle,reference,held_out = deployment()
    if batch.product.upper() in held_out:
        raise HTTPException(422,"This product is reserved for the final evaluation.")
    if batch.as_of<=ENDS[5]:
        raise HTTPException(422,"The scoring date must follow threshold calibration.")
    end = batch.as_of.toordinal()
    rows = [(r.day.toordinal(),r.reviewer,r.product,r.stars) for r in batch.reviews if r.day<=batch.as_of]
    own = [r for r in rows if r[2]==batch.product]
    current = product_inputs(end,batch.product,own,reference_links(end,rows,reference))
    if current is None:
        raise HTTPException(422,"The focal product has no review in the 28-day window.")
    values = np.asarray(current+lifetime_inputs(end,own))
    predictions = {}
    for name,model in bundle["models"].items():
        margin = float(model.predict_proba(values[None,:bundle["widths"][name]])[0,1])
        predictions[name] = dict(score=margin,operating_points={
            k:dict(threshold=cut,flagged=margin>=cut) for k,cut in bundle["thresholds"][name].items()})
    return dict(product=batch.product,as_of=batch.as_of,features=dict(zip(bundle["fields"],values.tolist())),
                models=predictions)


@router.get("/replay")
def replay_product():
    batch = ProductBatch.model_validate_json((OUT/"product-example.json").read_bytes())
    return score_product(batch)
