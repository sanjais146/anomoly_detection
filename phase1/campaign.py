"""Daily Amazon campaign benchmark. Evidence and outcomes meet only in evaluation."""
import argparse
import csv
import hashlib
import io
import json
import math
import zipfile
from collections import Counter, defaultdict
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
from statistics import mean, median

import numpy as np
import torch

from phase1.history import Index
from phase1.model import IndexedTGAT, score
from phase1.prepare import CAMPAIGN_HASH, EPOCH, ROOT

START = (date(2020, 3, 1) - EPOCH).days
STOP = (date(2020, 5, 1) - EPOCH).days  # exclusive
WINDOW, BUDGET, COOLDOWN = 28, 5, 7
METHODS = ("adjusted_overlap", "raw_overlap", "volume_burst", "tgat")
BUDGETS = (1, 3, BUDGET, 10, 20)
OUTPUT = ROOT / "frontend/phase1/campaign-replay.json"


@lru_cache(maxsize=4096)
def reviewer_alias(user):
    return hashlib.sha256(user.encode()).hexdigest()[:16]


def iso(day):
    return (EPOCH + timedelta(days=day)).isoformat()


def read_archive(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != CAMPAIGN_HASH:
        raise ValueError("Unexpected campaign archive checksum")
    events, posts = [], {}
    with zipfile.ZipFile(path) as archive:
        name = next(n for n in archive.namelist() if n.endswith(".csv") and not n.startswith("__"))
        with io.TextIOWrapper(archive.open(name), encoding="utf-8-sig", newline="") as stream:
            for row in csv.DictReader(stream):
                day = (date.fromisoformat(row["review_date"]) - EPOCH).days
                if (date(2020, 2, 1) - EPOCH).days <= day < STOP:
                    events.append((day, row["reviewer_id"], row["asin"], float(row["review_rating"])))
                # Evaluation labels only. Includes campaigns without observable reviews.
                stamp = row["fake_review_campaign_start_date"]
                if stamp and iso(START) <= stamp <= iso(STOP - 7):
                    posts[row["asin"]] = (date.fromisoformat(stamp) - EPOCH).days
    return sorted(events), posts


class Window:
    """Distinct reviewer-product links in the trailing window, with review dates."""
    def __init__(self, events):
        self.by_user = defaultdict(dict)
        self.by_product = defaultdict(dict)
        for day, user, product, _ in events:
            self.by_user[user][product] = day
            self.by_product[product][user] = day
        self.links = sum(map(len, self.by_user.values()))
        # Sum w_u d_u(d_u-1), with w_u = 1/(d_u-1) for repeat reviewers.
        self.mass = sum(len(v) for v in self.by_user.values() if len(v) > 1)

    def inspect(self, product, omit=None):
        candidates = defaultdict(list)
        removed = self.by_user.get(omit, {})
        n = self.links - len(removed)
        mass = self.mass - (len(removed) if len(removed) > 1 else 0)
        degree = len(self.by_product[product]) - int(product in removed)
        for user in self.by_product[product]:
            if user == omit:
                continue
            for other in self.by_user[user]:
                if other != product:
                    candidates[other].append(user)
        best, raw = None, 0
        for other, users in sorted(candidates.items()):
            raw = max(raw, len(users))
            if len(users) < 2:
                continue
            weighted = sum(1/(len(self.by_user[u])-1) for u in users)
            other_degree = len(self.by_product[other]) - int(other in removed)
            expected = degree * other_degree * mass / max(1, n*(n-1))
            residual = max(0., weighted-expected) / math.sqrt(1+expected)
            if best is None or residual > best["score"]:
                best = dict(partner=other, score=residual, weighted=weighted,
                            expected=expected, users=users)
        return raw, best

    def evidence(self, product, best):
        if best is None:
            return None
        partner = best["partner"]
        ordered = sorted(best["users"], key=lambda u:(len(self.by_user[u]), u))
        _, without = self.inspect(product, omit=ordered[0])
        return dict(partner=partner, expected=best["expected"], weighted=best["weighted"],
                    reviewers=[dict(id=reviewer_alias(u), focal_day=iso(self.by_user[u][product]),
                                    partner_day=iso(self.by_user[u][partner]),
                                    weight=1/(len(self.by_user[u])-1)) for u in ordered],
                    omitted=reviewer_alias(ordered[0]), without_score=without["score"] if without else 0.,
                    without_partner=without["partner"] if without else None)


def tgat_daily(events):
    checkpoint = torch.load(ROOT/"reports/phase1/february.pt", weights_only=True)
    model = IndexedTGAT(16,16)
    model.load_state_dict(checkpoint["state"])
    model.eval()
    index = Index(events)
    output = defaultdict(list)
    eligible = [e for e in events if e[0]>=START and index.products[e[2]].prefix(e[0])]
    for offset in range(0,len(eligible),256):
        batch = eligible[offset:offset+256]
        x = torch.from_numpy(np.stack([index.tensor(d,u,p) for d,u,p,_ in batch]))
        for (d,_,p,_), value in zip(batch, score(model,x)):
            output[d,p].append(float(value))
    return {key:mean(values) for key,values in output.items()}


def captured_delays(alerts, posts):
    hits = {}
    for day, product in alerts:
        start = posts.get(product)
        if start is not None and start <= day < start + 7:
            delay = day - start
            hits[product] = min(hits.get(product, delay), delay)
    return hits


def evaluate(alerts, posts):
    hits = captured_delays(alerts, posts).values()
    return dict(campaigns=len(posts), captured=len(hits), missed=len(posts)-len(hits),
                capture_rate=len(hits)/len(posts), median_detected_delay=median(hits) if hits else None,
                alerts=len(alerts), distinct_alerted_products=len({p for _,p in alerts}))


def run(path):
    events, posts = read_archive(path)
    by_day = defaultdict(list)
    for row in events:
        by_day[row[0]].append(row)
    tgat = tgat_daily(events)
    past = {(k,m):{} for k in BUDGETS for m in METHODS}
    selections = {(k,m):[] for k in BUDGETS for m in METHODS}
    positive_days = []
    first, daily = {}, []
    for day in range(START,STOP):
        history = [e for d in range(day-WINDOW+1,day+1) for e in by_day[d]]
        window = Window(history)
        counts = Counter(e[2] for e in by_day[day])
        totals = Counter(e[2] for e in history)
        # Common risk set: active today with a score from strictly prior product history.
        risk = sorted(p for p in counts if (day,p) in tgat)
        values, details = {}, {}
        for p in risk:
            raw,best = window.inspect(p)
            adjusted = best["score"] if best else 0.
            if adjusted > 0:
                first.setdefault(p,day)
                positive_days.append((day,p))
            values[p] = dict(adjusted_overlap=adjusted, raw_overlap=raw,
                             volume_burst=counts[p]/(1+(totals[p]-counts[p])/(WINDOW-1)),
                             tgat=tgat[day,p])
            details[p] = best
        queue = []
        for method in METHODS:
            ranked = sorted(risk, key=lambda p:(-values[p][method],hashlib.sha256(f"{day}|{p}".encode()).digest()))
            for capacity in BUDGETS:
                key = capacity, method
                allowed = [p for p in ranked if day-past[key].get(p,-100000)>=COOLDOWN]
                for p in allowed[:capacity]:
                    past[key][p]=day
                    selections[key].append((day,p))
                    if key == (BUDGET,"adjusted_overlap"):
                        queue.append(dict(product=p,score=values[p][method],reviews_today=counts[p],
                                          first_signal=iso(first[p]) if p in first else None,
                                          evidence=window.evidence(p,details[p])))
        daily.append(dict(day=iso(day),risk_set=len(risk),queue=queue))
    alerts = {m:selections[BUDGET,m] for m in METHODS}
    volume = captured_delays(alerts["volume_burst"], posts).keys()
    overlap = captured_delays(alerts["adjusted_overlap"], posts).keys()
    eligible = captured_delays(tgat.keys(), posts)
    active = captured_delays(((day,p) for day,_,p,_ in events), posts).keys()
    positive = captured_delays(positive_days, posts).keys()
    missed = posts.keys() - overlap
    miss_reasons = dict(no_reviews=len(missed-active), no_prior_product=len((missed & active)-eligible.keys()),
                        no_positive_overlap=len((missed & eligible.keys())-positive),
                        positive_unselected=len(missed & positive))
    workload = {k:{m:evaluate(selections[k,m],posts) for m in METHODS} for k in BUDGETS}
    positive_alerts = [(date.fromisoformat(d["day"]).toordinal() - EPOCH.toordinal(), item["product"])
                       for d in daily for item in d["queue"] if item["score"] > 0]
    diagnostics = dict(eligible_campaigns=len(eligible), both=len(volume & overlap),
                       volume_only=len(volume - overlap), overlap_only=len(overlap - volume),
                       positive_overlap_captures=len(captured_delays(positive_alerts, posts)))
    return dict(start=iso(START),end=iso(STOP-1),last_eligible_post=iso(STOP-7),
                diagnostics=diagnostics, workload=workload, miss_reasons=miss_reasons,
                budget=BUDGET,cooldown=COOLDOWN,window=WINDOW,
                results={m:evaluate(alerts[m],posts) for m in METHODS},days=daily)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("archive",type=Path)
    args=parser.parse_args()
    torch.set_num_threads(1)
    result=run(args.archive)
    temporary=OUTPUT.with_suffix(".tmp")
    temporary.write_text(json.dumps(result,separators=(",",":")),encoding="utf8")
    temporary.replace(OUTPUT)
    print(json.dumps(result["results"],indent=2))
