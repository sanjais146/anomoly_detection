"""Offline consistency check for every shipped rolling-evaluation product-day."""
import hashlib
import json

import numpy as np

from phase1.forecast_api import candidate_index
from phase1.rolling_forecast import BUDGET, COOLDOWN, OUTPUT
from phase1.rolling_uncertainty import OUTPUT as UNCERTAINTY, summarize


def require(condition,message):
    if not condition:
        raise ValueError(message)


def verify():
    columns,report = candidate_index()
    queue_records = [(d["day"],d["queues"]) for d in report["days"]]
    encoded = json.dumps(queue_records,sort_keys=True,separators=(",",":")).encode()
    require(hashlib.sha256(encoded).hexdigest()==report["queue_sha256"],"Queue digest mismatch")
    require(columns["dates"].tolist()==[d["day"] for d in report["days"]],"Index dates differ from release")
    require(int(columns["offsets"][-1])==len(columns["catalog_id"]),"Incomplete candidate index")
    past = {}
    for i,d in enumerate(report["days"]):
        start,end = map(int,columns["offsets"][i:i+2])
        ids = columns["catalog_id"][start:end]
        require(end-start==d["risk_set"] and np.all(np.diff(ids)>0),"Invalid daily candidate set")
        products = columns["catalog"][ids]
        ranks = columns["rank"][start:end]
        ranking = np.argsort(ranks)
        require(np.array_equal(ranks[ranking],np.arange(1,len(ids)+1)),"Invalid rank permutation")
        blocked = columns["blocked"][start:end]
        expected_blocks = [i-past.get(p,-100000)<COOLDOWN for p in products]
        require(np.array_equal(blocked,expected_blocks),"Cooldown mismatch")
        values = columns["contribution"][start:end].sum(axis=1)
        require(np.all(np.isfinite(values)) and np.all(np.diff(values[ranking])<=1e-10),
                "Linear score contributions disagree with candidate ordering")
        selected = products[ranking[~blocked[ranking]][:BUDGET]].tolist()
        require(selected==d["queues"]["pairwise"],"Candidate index does not reproduce issued alerts")
        past.update(dict.fromkeys(selected,i))
    fresh = summarize(report)
    require(fresh==json.loads(UNCERTAINTY.read_text()),"Paired analysis differs from saved results")
    return dict(decision_days=len(report["days"]),candidate_rows=len(columns["rank"]),
                distinct_products=len(columns["catalog"]),detectors=len(report["results"]),
                queue_sha256=report["queue_sha256"],report=OUTPUT.name)


if __name__=="__main__":
    print(json.dumps(verify(),indent=2))
