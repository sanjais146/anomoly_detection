"""Descriptive paired uncertainty and opportunity sensitivity on frozen queues."""
import argparse
from datetime import date
import json
from pathlib import Path

import numpy as np

from phase1.prepare import ROOT

SOURCE = ROOT/"frontend/phase1/rolling-forecast.json"
OUTPUT = ROOT/"frontend/phase1/rolling-uncertainty.json"


def summarize(report, seed=1409, replicates=2000, reference="volume"):
    to_day = lambda s: date.fromisoformat(s).toordinal()
    posts = {p:to_day(stamp) for p,stamp in report["outcomes"].items()}
    start,end = to_day(report["start"]),to_day(report["end"])
    calendar = np.arange(start+1,end+8)
    post_counts = np.zeros(len(calendar),dtype=int)
    for post in posts.values():
        post_counts[post-calendar[0]]+=1
    hits = {m:{} for m in report["results"]}
    for row in report["days"]:
        day = to_day(row["day"])
        for m,queue in row["queues"].items():
            for p in queue:
                if 1 <= posts.get(p,day)-day <= 7:
                    hits[m].setdefault(p,day)
    # Paired circular moving-block bootstrap of recruitment days. Campaigns on
    # the same day move together; each sampled day repeats its original hits.
    rng = np.random.default_rng(seed)
    block_length = 7
    n = len(calendar)
    starts = rng.integers(n,size=(replicates,(n+block_length-1)//block_length))
    indices = ((starts[:,:,None]+np.arange(block_length))%n).reshape(replicates,-1)[:,:n]
    denominators = post_counts[indices].sum(axis=1)
    nonempty = denominators>0
    full = {p for p,d in posts.items() if start <= d-7 and d-1 <= end}
    ref = hits[reference].keys()
    stats = {}
    reference_only_key = "volume_only" if reference == "volume" else "reference_only"
    for m,matches in hits.items():
        if len(matches)!=report["results"][m]["captured"]:
            raise ValueError("Saved outcomes and issued alerts disagree")
        chosen = matches.keys()
        diffs = np.zeros(n,dtype=int)
        for p in chosen-ref:
            diffs[posts[p]-calendar[0]]+=1
        for p in ref-chosen:
            diffs[posts[p]-calendar[0]]-=1
        gains = 100*diffs[indices[nonempty]].sum(axis=1)/denominators[nonempty]
        stats[m] = dict(both=len(chosen&ref),method_only=len(chosen-ref),
                        **{reference_only_key:len(ref-chosen)},
                        difference_pp=100*(len(chosen)-len(ref))/len(posts),
                        interval_pp=np.quantile(gains,[.025,.975]).tolist(),
                        full_window_hits=len(chosen & full))
    return dict(reference=reference,replicates=replicates,seed=seed,block_length=block_length,
                recruitment_days=n,nonempty_replicates=int(nonempty.sum()),
                campaigns=len(posts),full_window_campaigns=len(full),methods=stats)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--report",type=Path,default=SOURCE)
    result = summarize(json.loads(parser.parse_args().report.read_text()))
    OUTPUT.write_text(json.dumps(result,indent=2),encoding="utf8")
    print(json.dumps(result,indent=2))
