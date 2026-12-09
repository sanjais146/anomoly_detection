# Phase 2 review: forecasting Amazon recruitment campaigns

Open [the standalone demonstration](review.html) in a browser. Choose **Replay March 17**, compare the activity-only queue, then select **Reveal the following week**. Replaying the case hides the outcome again. Product B084FDPJG6 entered the combined queue seven days before its March 24 recruitment record. Each daily decision exposes the raw rank and both signed branch outputs. Totals are computed before rounding. No server, cloud account or retraining is needed to inspect this development replay.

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

## Paired comparison with activity alone

In the review page, open **Which warnings changed when reviewer evidence was included?** Expand a group to inspect the first qualifying date, queue slot and lead for each captured product. Of the 390 documented campaigns, the combined model alone caught nine, activity alone caught ten, both caught four and neither caught 367. The two policies selected the same product on the same decision day only 16 times across 165 slots each. A match ignores position within the daily top five. For example, the activity-only model warned about B083J36134 on March 18, two days before its documented recruitment post. The combined queue had no advance warning for that product.

The paired capture-rate difference for combined minus activity alone is -0.26 percentage points, with a 95% percentile interval of -1.77 to +1.72 points. This descriptive interval reuses the Phase 1 circular bootstrap with 2,000 paired resamples of seven-day recruitment-date blocks, including days with zero campaigns. It conditions on the issued queues. The two networks were fitted independently and have separate cooldown histories, so a changed alert cannot be attributed solely to one graph feature. All figures come from the frozen development predictions. Run python -m phase2.review to rebuild the display.

The post-hoc fixed-weight control keeps both fitted networks and preprocessing intact and ranks each product by the combined network's activity term alone. Its separate five-slot daily queue caught nine campaigns. Restoring the graph term raised capture by four campaigns (1.03 percentage points, paired 95% interval -0.86 to +3.79). The independently trained activity-only network caught 14. Muting an input at inference and training a model without that input answer different questions. All ten original detectors reproduced every archived queue and result when the eleventh control was added. The earlier report checksum above refers to the ten-detector checkpoint.
The extended checkpoint passed all 43 repository tests on the local CPU environment.

## Score a new batch in the application

Launch start-phase2.cmd from this checkout or run python -m uvicorn app.main:app --host 127.0.0.1 --port 8002. Open http://127.0.0.1:8002/phase2/ and select **Score April 17 reviews** or upload a JSON batch. POST /phase2/forecast accepts the same input. Include as_of (UTC date), reviews (day, reviewer, product, stars), and optionally last_alerts (product to its most recent prior alert date). The caller supplies the available catalog's reviews and alert history for each request. Missing alert history starts a fresh queue. The endpoint uses the final trained checkpoint and accepts decision dates from April 6, 2020. It filters to the 28-day window, reports coverage and returns up to five ranked investigations with separate activity and graph contributions.

A live HTTP replay of April 17 used 16,035 reviews across 2,237 products. All five selected products, their raw ranks and their ranking margins matched the archived experiment (score tolerance 0.00001). The full test suite passed 44 tests. These checks verify inference consistency; the development capture estimates are unchanged.

The combined launcher opens the existing dashboard at the Phase 2 forecasts tab. The closing-day replay uses a packaged 28-day batch with pseudonymous reviewer IDs and historical cooldown state. Rebuild this input with python -m phase2.package_replay PATH/TO/archive.zip.

## Alternating nominations and reciprocal ranks

The Phase 2 forecast tab now compares two additional methods. The live scoring panel defaults to alternating nominations. The API accepts policy=interleaved, reciprocal or two_branch on POST /phase2/forecast and /phase2/closing-replay. The default API policy remains two_branch for existing callers. For uploaded batches use the prior alerts from the selected policy. The individual score columns describe the two-branch network; the displayed rank follows the selected ordering.

In the 33-day development replay, alternating nominations from the independently fitted activity and combined models captured 18 of 390 documented campaigns (4.62%), compared with 14 (3.59%) for activity alone, 13 for the combined model and four for frozen TGAT. Each method issued 165 alerts. Alternating captured all 14 activity-only hits plus four additional campaigns. Median lead among captures was 2.5 days for both methods. The paired difference was +1.03 percentage points with a seven-day block 95% interval of 0.00 to +2.03. The reciprocal-rank method caught 12 campaigns (3.08%), with 3.5 days median lead and a difference from activity alone of -0.51 points (interval -1.77 to +0.76). May remains reserved. The estimates condition on this development cohort and its issued queues.

For the packaged April 17 replay, the application now reuses the immutable 28-day input features across requests, and performs fresh model inference and policy-specific queue allocation each time. On this CPU host the median time inside the combined-policy handler across 15 calls after one warm-up fell from 120.5 ms to 3.35 ms. This excludes startup, HTTP transport and rendering, and does not measure new uploaded batches.

## Within-day boosted ranker and three-model nominations

The new PairLogit model learns which product to prioritize on a given day by comparing documented upcoming campaigns with high-volume and randomly sampled backgrounds from the same day. The five-turn nomination cycle adds that model to the existing activity and combined networks. Cooldown is applied after ranking and can change which nominators supply the issued slots.

The tree alone caught 16 of 390 campaigns with a median lead of 3.5 days among hits. The three-model queue caught 19 (4.87%) with a median lead of three days. The previous two-model queue caught 18 (4.62%) with a median lead of 2.5 days. All issued 165 alerts. The new queue shared 16 captures with the previous queue, gained three and lost two. The paired capture-rate difference was +0.26 percentage points, 95% seven-day block interval -0.78 to +1.15. The standalone tree's difference was -0.51 points, interval -1.91 to +0.83. Median lead compares different captured sets. March and April have been repeatedly explored; May is still reserved.

Use Three-model nominations in the Phase 2 forecast tab for the new live default. The API supports policy=tree_cycle and policy=daily_tree, and retains its existing two_branch default. For uploaded batches supply prior alerts from the same policy. The score columns describe the combined neural network; queue positions follow the selected algorithm. Run the same phase2.experiment and phase2.review commands above to regenerate the saved model, forecasts and review.

## Cooldown-aware nomination audit

Checking cooldown inside each model's nomination turn produced 16 captures and a 2.5-day median lead, versus 19 and three days for the original three-model policy. The queues shared 15 captures; the new policy gained one and lost four. Its paired capture difference was -0.77 percentage points (95% seven-day block interval -1.93 to +0.33). Both issued 165 alerts. The existing three-model policy remains the live default. Select Cooldown-aware nominations to inspect each slot's nominator and its individual source rank. Reveal the following week to compare both displayed queues against recorded outcomes.

The live three-model handler now stops producing nominations as soon as allocation fills the queue. The day-specific tie keys are shared across model rankings and reusable for the packaged replay. On this CPU host, median handler time over 101 warm April 17 calls with one PyTorch thread fell from 13.52 ms to 5.65 ms. This measurement excludes network and rendering, uses the cached April input, and does not estimate production throughput.

## Alert classification metrics

Every eligible product on every forecast day is one decision. Alerted products are predicted positive. The target is a documented recruitment post one to seven days later. Missing records count as negative for this benchmark and remain unverified in reality. Across 74,620 product-days there were 1,842 positive product-days and 165 alert slots per policy. The three-model policy delivered TP 19, FP 146, TN 72,632 and FN 1,823. F1 was 1.893%, accuracy 97.361%, precision 11.515% and recall 1.031%. Campaign-level capture was 19/390 (4.87%), a distinct measure. A policy issuing no alerts had 97.531% accuracy and zero recall. Even 165 correct slots could cover at most 8.96% of the 1,842 positive product-days.

The label-matured selector tied the incumbent at 19 hits; tree-first and balanced fixed schedules reached 15 and 17. The local-density model caught 10; the four-model cycle caught 18, including five missed by the incumbent and missing six it had caught. The four-model cycle had 1.794% F1, 97.359% accuracy and 0.977% recall. The paired difference in campaign capture was -0.26 percentage points (95% seven-day block interval -1.05 to +0.53). Neither challenger qualified for promotion. May remains reserved.

The dashboard shows F1, accuracy, recall and four confusion counts for the selected comparator, the incumbent and a no-alert policy. Live batch inference supports the fixed and adaptive schedules and the local-density policies. The adaptive schedule uses the last fitted checkpoint's fold decision when serving new batches. The development ledger includes fold-by-fold matured hit counts and the selected schedules.

## How investigation capacity changes outcomes

Open Investigation capacity on the Phase 2 forecast tab. Select a daily budget to compare activity alone with three-model nominations, then inspect the two queues for the displayed date. Each budget gets its own cooldown history. The live panel and the forecast and closing-replay endpoints support budget=1, 3, 5 or 10 for policy=activity_only and tree_cycle. Supply prior alert dates from the same policy and capacity for new review batches. Other methods retain five slots per day.

| Daily slots | Investigations | Three-model captures | Activity-only captures | Three-model F1 | Three-model product-day recall | Three-model accuracy |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 33 | 2 | 2 | 0.213% | 0.109% | 97.493% |
| 3 | 99 | 11 | 12 | 1.133% | 0.597% | 97.428% |
| 5 | 165 | 19 | 14 | 1.893% | 1.031% | 97.361% |
| 10 | 330 | 25 | 20 | 2.302% | 1.357% | 97.156% |

All comparisons cover the same 33 development dates, 390 campaign records and 74,620 eligible product-days. Doubling daily capacity from five to ten yielded six additional captures in aggregate at 165 additional investigations. This is a workload tradeoff; it does not establish a better five-slot model. Missing recruitment records remain unverified. May is still reserved.
