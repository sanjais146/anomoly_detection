"""Serve the frozen research comparisons and score new review batches."""
from datetime import date
from functools import lru_cache
from typing import Literal

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
import torch

from phase1.early_warning import order_products
from phase1.prepare import EPOCH
from phase1.rolling_forecast import allocate
from phase2.api import Batch
from phase3.experiment import OUT, standardize
from phase3.neighborhood import PathRanker, features

router = APIRouter(prefix="/phase3",tags=["Phase 3"])


@router.get("/evaluation/{period}")
def evaluation(period: Literal["development","may"]):
    path = OUT/f"{period}.json"
    if not path.exists():
        raise HTTPException(404,"This evaluation has not been packaged.")
    return FileResponse(path,media_type="application/json")


@lru_cache(maxsize=1)
def load_challenger():
    package = torch.load(OUT/"development.pt",map_location="cpu",weights_only=True)
    model = PathRanker(package["variant"])
    model.load_state_dict(package["state"])
    return model.eval(), [t.numpy() for t in package["constants"]], date.fromisoformat(package["training_end"])


@router.post("/score")
def score(batch: Batch):
    model,constants,training_end = load_challenger()
    if (batch.as_of-training_end).days < 8:
        raise HTTPException(422,"The forecast must follow the training label window.")
    if any(d >= batch.as_of for d in batch.last_alerts.values()):
        raise HTTPException(422,"Prior alerts must precede the forecast date.")
    day = (batch.as_of-EPOCH).days
    rows = [((r.day-EPOCH).days,r.reviewer,r.product,r.stars) for r in batch.reviews
            if 0 <= (batch.as_of-r.day).days < 28]
    result = dict(as_of=batch.as_of, training_end=training_end, reviews_used=len(rows), queue=[])
    if rows:
        products,values,paths,mask,counts = features(day,rows)
        with torch.inference_mode():
            scores = model(standardize(values,constants),torch.from_numpy(paths),torch.from_numpy(mask)).numpy()
        order = order_products(day,products,scores)
        last = {p:(d-EPOCH).days for p,d in batch.last_alerts.items()}
        result["queue"] = [dict(product=products[i],rank=rank,margin=float(scores[i]),
                                paths_used=int(mask[i].sum()),reviews=int(counts[i]))
                           for i,rank in allocate(day,products,order,last)]
    return result

