"""Extract minimal event streams. Model inputs never read campaign labels."""
import argparse
import csv
import gzip
import hashlib
import io
import json
import zipfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "phase1"
RAW_HASH = "980d172a2d8803fc8b1e7053cd7cad02e3d16437c02be8938a9a02dabd88d996"
CAMPAIGN_HASH = "d8021fa8adb8664324eee2645d14a740e182ec778ef2be423f804a5fa4c5e7a8"
EPOCH = date(1970, 1, 1)

def extract(electronics, campaign):
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    digest = hashlib.sha256()
    with gzip.open(electronics, "rb") as stream:
        for _ in range(20000):
            line = stream.readline()
            digest.update(line)
            r = json.loads(line)
            rows.append((r["unixReviewTime"] // 86400, r["reviewerID"], r["asin"], r["overall"]))
    if digest.hexdigest() != RAW_HASH:
        raise ValueError("Unexpected Electronics archive prefix")
    write("electronics", rows)
    if campaign:
        if hashlib.sha256(Path(campaign).read_bytes()).hexdigest() != CAMPAIGN_HASH:
            raise ValueError("Unexpected campaign archive")
        rows = []
        with zipfile.ZipFile(campaign) as archive:
            name = next(n for n in archive.namelist() if n.lower().endswith(".csv") and not n.startswith("__"))
            with io.TextIOWrapper(archive.open(name), encoding="utf-8-sig", newline="") as stream:
                for r in csv.DictReader(stream):
                    if "2020-02-01" <= r["review_date"] < "2020-03-01":
                        day = (date.fromisoformat(r["review_date"]) - EPOCH).days
                        rows.append((day, r["reviewer_id"], r["asin"], float(r["review_rating"])))
        write("february", rows)

def write(name, rows):
    path = OUT / (name + ".csv")
    with path.open("w", newline="", encoding="utf8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["day", "reviewer", "product", "rating"])
        writer.writerows(sorted(rows))
    print(name, len(rows), hashlib.sha256(path.read_bytes()).hexdigest())

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("electronics")
    parser.add_argument("--campaign")
    args = parser.parse_args()
    extract(args.electronics, args.campaign)
