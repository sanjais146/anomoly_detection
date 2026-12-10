from datetime import date,timedelta
from functools import lru_cache
import hashlib
import json
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel,Field
import torch
from phase1.history import Index,EMPTY,read_events
from phase1.model import IndexedTGAT,score
from phase1.prepare import ROOT,EPOCH

app=FastAPI(title="Amazon review baseline",version="0.3")

class Query(BaseModel):
    reviewer: str=Field(min_length=1,max_length=150)
    product: str=Field(min_length=1,max_length=150)
    day: date

@lru_cache(maxsize=1)
def load():
    input_path=ROOT/"data/phase1/electronics.csv"
    pt=torch.load(ROOT/"reports/phase1/electronics.pt",weights_only=True,map_location="cpu")
    if hashlib.sha256(input_path.read_bytes()).hexdigest()!=pt["sha256"]:
        raise RuntimeError("Event history does not match the checkpoint")
    model=IndexedTGAT(16,16)
    model.load_state_dict(pt["state"])
    events=read_events(input_path)
    return events,Index(events),model.eval(),pt

@app.get("/health")
def health():
    load()
    return {"status":"ready","cohort":"electronics","seed":13}

@app.get("/results")
def results(cohort: str = "electronics"):
    if cohort not in ("electronics", "february"):
        raise HTTPException(404, "Unknown cohort")
    return json.loads((ROOT/"reports/phase1"/(cohort+".json")).read_text())

@app.get("/example")
def example():
    events,index,_,pt=load()
    for day,u,p,_ in events:
        if day>=pt["first_test_day"] and index.users[u].prefix(day) and index.products[p].prefix(day):
            return {"day":EPOCH+timedelta(days=day),"reviewer":u,"product":p}

@app.post("/score")
def predict(q:Query):
    events,index,model,pt=load()
    day=(q.day-EPOCH).days
    if not pt["first_test_day"]<=day<=events[-1][0]:
        raise HTTPException(422,"Choose a day inside the held-out replay period.")
    u=index.users.get(q.reviewer,EMPTY).prefix(day)
    p=index.products.get(q.product,EMPTY).prefix(day)
    response={"prior_reviewer_reviews":u,"prior_product_reviews":p,"threshold":pt["threshold"],"as_of":q.day}
    if not p:
        return dict(response,status="unseen_product",score=None,alert=None)
    x=torch.from_numpy(index.tensor(day,q.reviewer,q.product)[None])
    value=float(score(model,x)[0])
    return dict(response,status="scored",score=value,alert=value>=pt["threshold"])

@app.get("/",response_class=HTMLResponse)
def dashboard():
    return (ROOT/"frontend/phase1/index.html").read_text(encoding="utf8")

from phase1.dashboard import router as dashboard_router
app.include_router(dashboard_router)
app.mount("/assets", StaticFiles(directory=ROOT/"frontend"), name="dashboard_assets")

from phase1.forecast_api import router as forecast_router
app.include_router(forecast_router)

# Make Phase 2 available from both the standalone and combined dashboard.
from phase2.api import router as campaign_forecast_router
app.include_router(campaign_forecast_router)

from phase3.api import router as validation_router
app.include_router(validation_router)

from phase3.trajectory_api import router as trajectory_router
app.include_router(trajectory_router)

from phase3.discovery_api import router as discovery_router
app.include_router(discovery_router)
