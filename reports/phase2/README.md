# Phase 2 review: forecasting Amazon recruitment campaigns

Open [the standalone demonstration](review.html) in a browser. Compare the detectors, expand March 17, and reveal the following week. Product B084FDPJG6 entered the combined queue seven days before its March 24 recruitment record. Each daily decision exposes the raw rank and both signed branch outputs. Totals are computed before rounding. No server, cloud account or retraining is needed to inspect this development replay.

## Architecture

A product is eligible at the close of a UTC day if it has a review in the previous 28 days including today. A product-day has two representations. Recent activity uses counts from consecutive weeks, their smoothed ratio, rating level, five-star share, recency, reviewer count and rating availability. The other branch uses a bipartite graph built from the same dated reviews. Each reviewer-product link retains its most recent date in the window. The graph features are maximum raw overlap, degree-adjusted overlap, the fraction of reviewers active on other products, distinct partner count, mean other products per reviewer, and the fraction of two-hop paths whose review dates are within three days. Each branch learns a 12-unit hidden representation and outputs a scalar. Their sum orders the daily queue. These are summary features over the graph; the model learns their combination. Each branch is also retrained independently to test its contribution.

## Measured result

Ten methods each issued 165 alerts over 33 dates for the same 74,620 eligible product-days. There were 390 documented campaigns, including 80 with no eligible forecast opportunity. The combined ranker captured 13, activity alone 14, and graph alone 10. Phase 1 pointwise logistic and boosted trees captured 12 each, pairwise logistic 11, equal-weight fusion 10, volume seven, adjusted overlap five and frozen TGAT four. The combined ranker missed 377 campaigns and its median lead among captures was four days.

The combined model and activity-only control caught four of the same campaigns. Nine were unique to the combined queue and ten were unique to activity alone. Compared with volume, the combined model gained 1.54 percentage points in capture, with a paired seven-day block bootstrap interval from -0.73 to +4.72 points. March and April were used during development. Missing recruitment labels constrain precision estimates. Performance on a fresh cohort and a reliable benefit from adding graph features remain open questions.

## Reproduction and artifacts

From the Phase 2 checkout in the Phase 1 CPU environment:

    python -m phase2.experiment PATH/TO/public_reviews_dataset_cleaned.csv_.zip
    python -m phase2.review
    python -m pytest tests -q

The archive checksum, daily product identities and all seven baseline result records are checked. The runner fits three models at each of four cutoffs. It writes development.json with predictions, metrics, cutoffs and paired uncertainty, and two-branch.pt with the final fold's combined weights and preprocessing statistics. The training specification is in PROTOCOL.md at commit f8f6737. The original checkpoint is preserved on phase-1-baseline. The next decision is whether to carry both activity-only and combined rankings into a locked later-period comparison. May has been reserved; a Phase 3 evaluation requires separate approval.

Two full training runs produced byte-identical development reports on the local CPU, SHA-256 5e481056222a4d8014aa5232399417a110c12a93192c97e75c2c63724bce3404. Reloading the saved weights and preprocessing statistics reproduced the five closing-day alert margins from the original review data.
The full local regression suite passed 41 tests. The review page includes 33 daily queues and 33 corresponding outcome panels.
