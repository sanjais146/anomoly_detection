"""As-of product histories for the frozen, continuously replayed pairwise ranker."""
from datetime import date
from functools import lru_cache
import csv
import io
import json

import numpy as np
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response

from phase1.prepare import ROOT

router = APIRouter()


@lru_cache(maxsize=1)
def candidate_index():
    with np.load(ROOT/"data/phase1/forecast-candidates.npz",allow_pickle=False) as packed:
        columns = {name:packed[name] for name in packed.files}
    report = json.loads((ROOT/"frontend/phase1/rolling-forecast.json").read_text())
    if columns["queue_sha256"].item() != report["queue_sha256"]:
        raise RuntimeError("Forecast candidate index and released queue differ")
    return columns,report


def product_history(product, as_of):
    columns,report = candidate_index()
    dates = columns["dates"].tolist()
    if as_of not in dates:
        raise HTTPException(422,"Choose a rolling forecast date from "+dates[0]+" through "+dates[-1]+".")
    catalog = columns["catalog"]
    product_id = int(catalog.searchsorted(product))
    known = product_id < len(catalog) and catalog[product_id] == product
    trace = []
    evidence = None
    if known:
        for i,stamp in enumerate(dates[:dates.index(as_of)+1]):
            start,end = map(int,columns["offsets"][i:i+2])
            ids = columns["catalog_id"][start:end]
            j = int(ids.searchsorted(product_id))
            if j == len(ids) or ids[j] != product_id:
                continue
            position = start+j
            queue = report["days"][i]["queues"]["pairwise"]
            slot = queue.index(product)+1 if product in queue else None
            rank = int(columns["rank"][position])
            blocked = bool(columns["blocked"][position])
            trace.append(dict(day=stamp,rank=rank,candidates=end-start,slot=slot,cooldown=blocked))
            if stamp == as_of:
                raw = columns["features"][position]
                names = report["features"]
                evidence = dict(features=dict(zip(names[:-1],[None if np.isnan(v) else float(v) for v in raw])),
                                contributions=dict(zip(names,columns["contribution"][position].tolist())))
    return dict(product=product,as_of=as_of,trace=trace,evidence=evidence)


@router.get("/forecast/product")
def forecast_product(day:date,product:str=Query(min_length=1,max_length=64)):
    asin = product.strip().upper()
    if not asin:
        raise HTTPException(422,"Enter a product ASIN.")
    return product_history(asin,day.isoformat())


@router.get("/forecast/ledger.csv",response_class=Response)
def forecast_ledger(outcomes:bool=False):
    _,report = candidate_index()
    text = io.StringIO(newline="")
    writer = csv.writer(text)
    fields = ["forecast_day","trained_through","detector","slot","asin"]
    if outcomes:
        fields.extend(["recorded_post_within_horizon","lead_days"])
    writer.writerow(fields)
    for day in report["days"]:
        cutoff = next(f["train_end"] for f in report["folds"] if f["start"]<=day["day"]<=f["end"])
        as_of = date.fromisoformat(day["day"])
        for method,queue in day["queues"].items():
            for slot,product in enumerate(queue,1):
                trained_through = cutoff if method in ("pairwise","pointwise","boosted") else ""
                row = [day["day"],trained_through,method,slot,product]
                if outcomes:
                    stamp = report["outcomes"].get(product)
                    lead = (date.fromisoformat(stamp)-as_of).days if stamp else 0
                    row.extend([stamp,lead] if 1<=lead<=7 else ["",""])
                writer.writerow(row)
    name = "rolling-evaluation" if outcomes else "rolling-predictions"
    return Response(text.getvalue(),media_type="text/csv",headers={
        "Content-Disposition":f'attachment; filename="{name}.csv"'})
