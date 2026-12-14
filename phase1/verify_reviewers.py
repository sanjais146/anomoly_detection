"""Reconcile every Electronics reviewer profile with the archive and live TGAT scorer."""
from bisect import bisect_left
from collections import Counter, defaultdict
import json

import torch

from phase1.api import Query, load, predict
from phase1.dashboard import iso, reviewer_profile


def verify():
    events, _, _, checkpoint = load()
    by_user, by_product = defaultdict(list), defaultdict(list)
    for day, reviewer, product, rating in events:
        by_user[reviewer].append((day, product, rating))
        by_product[product].append(day)
    counts = Counter()
    worst_error = 0.0
    for reviewer, records in by_user.items():
        profile = reviewer_profile(reviewer)
        if len(profile["connections"]) != sum(len(by_product[p]) - 1 for _, p, _ in records):
            raise ValueError(f"Unexpected number of co-review links for {reviewer}")
        for (day, product, rating), row in zip(records, profile["reviews"], strict=True):
            product_days = by_product[product]
            prior = bisect_left(product_days, day)
            expected = dict(day=iso(day), product=product, rating=rating, prior_product=prior,
                            prior_reviewer=sum(d < day for d, _, _ in records),
                            last_product_day=iso(product_days[prior-1]) if prior else None)
            if any(row[key] != value for key, value in expected.items()):
                raise ValueError(f"Review or temporal history mismatch for {reviewer} on {iso(day)}")
            counts[row["decision"]] += 1
            if day < checkpoint["first_test_day"] or not prior:
                label = "History only" if day < checkpoint["first_test_day"] else "Unseen product"
                if row["decision"] != label or row["score"] is not None or row["attention"] is not None:
                    raise ValueError(f"Invalid unscored event for {reviewer} on {iso(day)}")
                continue
            live = predict(Query(reviewer=reviewer, product=product, day=iso(day)))
            decision = "Flagged" if live["alert"] else "Below threshold"
            error = max(abs(row["score"] - live["score"]),
                        abs(row["score"] - sum(row["attention"].values())))
            if row["decision"] != decision or not error <= 1e-6:
                raise ValueError(f"Replay or explanation mismatch for {reviewer} on {iso(day)}")
            worst_error = max(worst_error, error)
    return dict(reviewers=len(by_user), reviews=len(events), decisions=counts, max_error=worst_error)


if __name__ == "__main__":
    torch.set_num_threads(1)
    print(json.dumps(verify(), indent=2))
