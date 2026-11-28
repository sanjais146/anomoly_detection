"""Measure development-cohort visibility before documented recruitment."""
import argparse
import json
from collections import defaultdict
from pathlib import Path

from phase1.campaign import read_archive


def coverage(events, posts):
    reviews = defaultdict(list)
    for day, _, product, _ in events:
        reviews[product].append(day)
    counts = {}
    for lead in (1, 3, 7):
        visible = active = 0
        for product, post in posts.items():
            cutoff = post - lead
            days = reviews[product]
            visible += any(day <= cutoff for day in days)
            active += any(cutoff - 6 <= day <= cutoff for day in days)
        counts[lead] = {"previously_seen": visible, "review_in_trailing_week": active}
    return {"labeled_products": len(posts), "review_history_start": "2020-02-01",
            "development_posts": ["2020-03-01", "2020-04-24"], "days_before_post": counts}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    print(json.dumps(coverage(*read_archive(parser.parse_args().archive)), indent=2))
