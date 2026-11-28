# Amazon campaign investigations

The March–April 2020 development replay makes one decision per active product after the end of each UTC day. The target is a product with a documented recruitment post in the source campaign release. The release identifies recruited products. Shared reviewers alone cannot establish reviewer intent.

## Measured results

Each detector allocated five slots per day over 61 days, with a seven-day product cooldown. Capture counts each product once for an alert on the post date or the following six days. All 423 products with recorded starts from March 1 through April 24 enter the denominator, including those without an eligible review in their detection window.

| Detector | Captured | Missed | Capture rate | Median days among captures |
|---|---:|---:|---:|---:|
| Volume burst | 25 | 398 | 5.91% | 3 |
| Raw overlap | 14 | 409 | 3.31% | 5 |
| Adjusted overlap | 12 | 411 | 2.84% | 5 |
| Aggregated TGAT | 5 | 418 | 1.18% | 2 |

## Ranking and evidence

Every method ranks the same daily risk set of products with activity that day and product history before that day. All ranking features are computed as of the alert. A SHA-256 tie break over the date index and ASIN makes ties reproducible. A full budget can include zero-signal products.

* Volume burst divides today's review count by one plus the mean daily count in the preceding 27 days.
* Raw overlap ranks the largest count of distinct shared reviewers with another product in the trailing 28 days.
* Adjusted overlap considers pairs with at least two shared reviewers. A reviewer touching d distinct products contributes 1/(d−1). For products with degrees a and b, the approximate expected weighted overlap under random stub matching is a b M / [E(E−1)], where E is the total distinct link count and M sums reviewer degrees over reviewers with degree above one. Ranking takes the largest positive excess divided by the square root of one plus its expectation. This heuristic score has no probability interpretation.
* TGAT averages same-day interaction anomaly scores using the frozen February seed checkpoint. Each interaction uses history strictly before its day. Daily aggregation aligns the decision time with the other detectors.

The dashboard lists the dates of each contributing review link. Removing the largest-weight reviewer deletes their links across the window, recomputes graph degrees and the expectation, and reselects the best partner. The displayed graph retains the original alert for reference.

## Demonstration and reproduction

Start the combined application using the README. Open Campaign Investigations, select a date and product, inspect dated links, and remove the strongest reviewer. The replay works offline. To regenerate with the checksum-verified original campaign ZIP, run:

    python -m phase1.campaign public_reviews_dataset_cleaned.csv_.zip
    python -m pytest tests -q

This development cohort is selected by the source release. Absent campaign labels cannot establish false positives. The current score misses most labeled campaigns and underperforms both volume and raw overlap. Detection delay is conditional on capture and cannot independently compare speed. March and April have been used for development. Later outcomes remain reserved for prospective comparison. The next research question is whether coordination adds incremental capture to volume under the same budget.

## Coverage and complementarity

Of 423 labeled campaigns, 275 had at least one eligible product-day during the seven-day horizon before budget and cooldown. The other 148 had no opportunity to enter any queue under the common activity and prior-history rules. Volume and adjusted overlap captured four of the same campaigns. Volume alone captured 21 and adjusted overlap alone captured eight. All 12 adjusted-overlap captures had a positive score. Combining two complete queues would change the workload, so the union is descriptive only.

## Investigator capacity and missed campaigns

The expanded replay varies the available slots per day. Each detector and capacity maintains its own alert history and seven-day cooldown. Changing the capacity can change tomorrow's queue. The inspected product cases on the dashboard use the original five-slot setting.

| Slots/day | Adjusted overlap | Raw overlap | Volume burst | Aggregated TGAT |
|---:|---:|---:|---:|---:|
| 1 | 3 | 4 | 7 | 2 |
| 3 | 9 | 8 | 15 | 3 |
| 5 | 12 | 14 | 25 | 5 |
| 10 | 32 | 27 | 36 | 10 |
| 20 | 46 | 53 | 58 | 27 |

Entries count captured campaigns among the same 423 development labels. The capacity sweep is descriptive. Five slots remains the reference workload for the proposed prospective comparison.

At five slots, the adjusted coordination detector missed 411 campaigns. Of these, 139 had no review during the seven-day horizon and nine had reviews only on a first-seen product day. Another 232 entered the risk set but never earned a positive coordination score. The remaining 31 produced a positive score but received no alert within the horizon under ranking and cooldown. These categories partition the misses. Among eligible misses, lack of positive shared-reviewer evidence was more common than failure to select an available positive signal.
