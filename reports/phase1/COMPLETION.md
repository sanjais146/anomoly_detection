# Phase 1 completion record

The local release is tagged `v0.3.3-phase1-final` on `phase-1-baseline`. The bundle includes the upstream branch at `fdac653`, the three earlier Phase 1 checkpoints and the final release.

## What the system can demonstrate

The interaction scorer reconstructs dated reviewer and product histories, excludes same-day inputs and serves the fitted TGAT checkpoint. The evaluation uses chronological splits, validation-selected thresholds, a prior-visible product catalog, simple comparators and three training seeds. The separate product investigation view ranks daily alerts, shows dated shared-reviewer links and recomputes the winning partner after reviewer removal. Data preparation checks the source archive fingerprints. The campaign review runs on CPU with five alerts per day.

## Findings

| Evaluation | Result | Implication |
|---|---|---|
| Archived Electronics sampled-link task | Stored counts reproduce F1 0.7701. The original trainer imports a missing feature builder. | Exact upstream retraining remains unreproducible with the published files. |
| Reconstructed Electronics sampled-link task | Corrected TGAT AP 0.943 on uniform alternatives and 0.681 on popularity-matched alternatives. Recency alone reached 0.724 on the latter. | Candidate choice materially affects the result. |
| Electronics matched for popularity and recency | TGAT AP 0.522 and product-only tree AP 0.534. | Product-side signals are a necessary comparator. |
| Amazon campaign development replay | Among 423 recruitment-labeled campaigns, volume caught 25, raw overlap 14, adjusted overlap 12 and aggregated TGAT five. | Volume is the leading individual baseline for product investigations. |
| Campaign coverage | 275 campaigns had eligible review activity. Eight were caught by adjusted overlap alone relative to volume, four by both and 21 by volume alone. | Coordination supplies complementary evidence. Its incremental value with a shared five-slot queue remains an open test. |

Both full campaign replays regenerated the same artifact bytes from the checked source archive. The interaction training repeatability, architecture audit, mathematical assumptions, literature survey and runtime measurements are in the [interaction study](REVIEW.md). The [campaign report](CAMPAIGNS.md) specifies the daily risk set, scoring rule, label window, dates and budget. The [demo guide](../../README.md) includes installation and regeneration commands.

## Limitations and next decision

A recruitment label identifies a product and start date. It cannot verify every review or establish that an unlabeled product is honest. The full-cohort denominator includes 148 campaigns that the risk set could never surface during their horizon. Capture and conditional detection delay are development measurements. Journal-level novelty and generalization remain open.

For Phase 2 approval, use a product-day ranker combining within-day volume-burst rank and degree-adjusted overlap rank. Select a single mixing weight through chronological development folds using matured labels, then freeze it before evaluating a later period. Use five slots in one queue, a seven-day cooldown and identical risk sets. Compare against volume, raw overlap, adjusted overlap and aggregated TGAT. Report paired differences in seven-day capture, misses, first-alert delay, eligible-case coverage and calendar-block uncertainty. The strongest competing signal is volume. A more complex learned encoder would need evidence of improvement over this inexpensive ranker. Phase 3 would address robustness, ablations, workload and the final paper after approval.

## Final verification

All 26 repository tests passed on the release workspace. Two independent campaign replays produced SHA-256 `c3c54fd10667e5d6ebc0f7362761f31272eb76636c1fe447486ee31636bfac8d` for the published JSON. Local HTTP checks loaded the campaign dashboard and its diagnostics, and submitted the supplied example to the interaction scoring endpoint successfully.

## Expanded Phase 1 checkpoint

The subsequent scope expansion adds five independently replayed daily capacities and a breakdown of missed campaigns to the Campaign Investigations dashboard. Volume ranked first at each measured capacity. Of the 263 eligible campaigns missed by the five-slot adjusted overlap queue, 232 never produced a positive coordination score. See the [capacity study](CAMPAIGNS.md#investigator-capacity-and-missed-campaigns) for the complete matrix, definitions and interpretation. The expanded checkpoint is `v0.3.4-capacity`. The verification hash above refers to the earlier five-slot release.

## Seven-day early-warning extension

Checkpoint `v0.3.7-early-warning` adds a trained product-day watchlist, a fixed-budget forecast replay, and retrospective outcome reveal. The model caught three of 221 recruitment-labeled products in advance; volume caught six. The [experiment report](EARLY_WARNING.md) records the training protocol, earlier-history coverage, all comparison methods, and a dated demonstration.
