"""Census of documented campaign dates and observable reviewer recurrence."""
import argparse
import csv
import io
import json
import zipfile
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

def census(path):
    posts={}
    events=defaultdict(list)
    with zipfile.ZipFile(path) as z:
        name=next(n for n in z.namelist() if n.lower().endswith(".csv") and not n.startswith("__"))
        with io.TextIOWrapper(z.open(name),encoding="utf-8-sig",newline="") as f:
            for row in csv.DictReader(f):
                p=row["asin"]
                day=date.fromisoformat(row["review_date"])
                events[row["reviewer_id"]].append((day,p))
                if row["fake_review_campaign_start_date"]:
                    d=date.fromisoformat(row["fake_review_campaign_start_date"])
                    if posts.setdefault(p,d)!=d:
                        raise ValueError("Conflicting recruitment date")
    monthly=Counter(d.strftime("%Y-%m") for d in posts.values())
    reviewed=set()
    overlap=set()
    for history in events.values():
        seen={}
        for day,p in sorted(history):
            if p in posts and 0<=(day-posts[p]).days<7:
                reviewed.add(p)
                if any(v!=p and t<day for v,t in seen.items()):
                    overlap.add(p)
            seen.setdefault(p,day)
    return {"dated_products":len(posts),"monthly":dict(sorted(monthly.items())),"review_day_0_to_6":len(reviewed),"prior_cross_product_reviewer_day_0_to_6":len(overlap)}
if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("archive")
    print(json.dumps(census(parser.parse_args().archive),indent=2))
