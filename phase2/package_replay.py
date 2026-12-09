"""Package a reproducible April 17 input batch for dashboard inference."""
import argparse
import gzip
import json
from pathlib import Path

from phase1.campaign import iso, read_archive
from phase2.experiment import BLOCKS, OUT

FILE = OUT/"closing-batch.json.gz"


def build(archive):
    day = BLOCKS[-1][-1]
    events,_ = read_archive(archive)
    report = json.loads((OUT/"development.json").read_text())
    prior = {p:row["day"] for row in report["days"] if row["day"] < iso(day)
             for p in row["queues"]["two_branch"]}
    rows = [e for e in events if day-28 < e[0] <= day]
    # Preserve distinct reviewer links and deterministic lexicographic order.
    ids = {user:f"R{i:05d}" for i,user in enumerate(sorted({r[1] for r in rows}))}
    batch = dict(as_of=iso(day),last_alerts=prior,reviews=[
        dict(day=iso(d),reviewer=ids[u],product=p,stars=s) for d,u,p,s in rows])
    FILE.write_bytes(gzip.compress(json.dumps(batch,separators=(",",":")).encode(),mtime=0))


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive",type=Path)
    build(parser.parse_args().archive)
