# Phase 2 development protocol

Use the checksum-verified Amazon campaign archive. Reuse Phase 1's March 16-April 17 forecast dates, four expanding training folds, 28-day active catalog, five daily alerts, seven-day cooldown, deterministic tie ordering and seven-day recruitment outcome. Fit scalers on training decisions only. The latest training decision is eight days before a fold starts. Never input recruitment dates, IDs or future activity to the network.

Train a small additive two-branch neural ranker. One branch encodes recent activity and rating history. The other encodes a product's two-hop reviewer neighborhood, including overlap, reviewer breadth and timing of linked reviews. Each branch outputs a signed scalar. Fit the full network jointly using class-balanced binary cross-entropy on product-days. Train separate activity-only and graph-only networks on the same folds. Fix seed 13, hidden width 12, six epochs, Adam at 0.003 and batch size 1024 before inspecting results. No outcome-driven model selection.

Use unique campaigns warned about one to seven days in advance as the primary outcome. Compare all seven archived queues and the two ablations, holding workload fixed. Report misses, conditional median lead and paired calendar-block uncertainty against volume. April has been explored. Leave May sealed for a separately approved validation protocol.

## Phase 2 ranking extension

Before evaluating the extension, fix two policies combining the independently fitted activity and combined models. Reciprocal-rank fusion adds 1/(10 + rank) from each full daily ranking. Balanced interleaving alternates nominations, starting with the activity model and skipping duplicates. Both use their own seven-day cooldown and five slots. Compare against 14 captures from activity alone across the existing 33 development dates. Report both outcomes, block uncertainty against activity, and median lead among captures. These dates are exploratory. Keep May reserved.

Also measure median wall time for 15 repeated closing-day requests in one CPU process after one warm-up. Cache only the historical feature matrix and alert history for the packaged date. Every request still runs the model and allocates its queue. Check that rankings and scores agree with the archived results.

## Within-day boosted ranking experiment

Compare a new CatBoost PairLogit ranker with the 18-capture alternating policy. In each chronological fold, build comparisons only within matured training days. Pair each labeled positive with up to 32 unverified products: up to 16 high-volume-ratio backgrounds and a uniform draw for the remaining slots. Weight each product's positive rows inversely by its number of positive training days so a single recruitment record does not dominate the loss. Use 80 trees, depth 4, learning rate 0.05, CPU seed 13. Fit on the existing 14 as-of features. No product IDs or recruitment dates enter the features.

Test two queues before looking at their results: the tree alone, and a five-turn nomination cycle (activity, combined, activity, combined, tree) that skips already nominated products. Preserve the original common cooldown allocation. Primary metric is distinct captures out of 390 at 165 alerts, secondary metric is median lead among hits. Compare paired seven-day block intervals against alternating nominations. Keep the established live default unless primary capture strictly improves; show both alternatives regardless. No May data.

## Cooldown-aware nominations

Hold the trained models, cycle (activity, combined, activity, combined, tree), tie ordering, budget and dates fixed. On each turn skip products already chosen today or alerted by this policy in the preceding six days before consuming the turn. Stop after five eligible nominations or exhaustion. Record the selecting model and its rank before filtering. Compare distinct captures and median lead to the previous 19-capture tree_cycle policy; report a paired seven-day block interval and case overlap. Change the live default only for a strict increase in total captures. This is an exploratory development-cohort test. Keep May reserved.

## Label-matured nomination schedule and classification metrics

Treat each eligible product on each forecast date as one binary decision. A positive label requires a recorded recruitment post 1-7 days later. A positive prediction is an issued investigation slot. Include every eligible product-day. Report TP, FP, TN, FN, precision, F1, accuracy and recall. Unrecorded outcomes are unverified. Also report unique captures over all 390 campaigns. Keep the same five alerts per day, calendar and seven-day cooldown. Include an always-negative diagnostic.

Before evaluating, specify three nomination schedules over the existing activity (A), combined (C) and daily tree (T) models. Incumbent A,C,A,C,T; tree-first T,A,C,T,A; balanced A,T,C,A,T. Replay each separately. At each fold start, select the schedule with most correct alert-days on earlier forecast dates whose full seven-day horizon ended strictly before the start. All schedules share workload and label population, so maximizing TP also maximizes F1, accuracy and recall here. Break ties in listed order; cold start uses incumbent. Maintain an independent cooldown for the selected policy across switches. Primary challenger is this adaptive policy. Report all fixed schedules as exploratory controls and retain the incumbent if adaptive F1 fails to improve. No tuning on May.

### Follow-up after the adaptive schedule tied

Test a local-density classifier separately. Use the existing fold-standardized inputs, retain all matured positive rows and draw up to four times as many uniform background rows without replacement (seed 13). Compare distances to the eighth nearest positive and eighth nearest background neighbor, scaled by the class sample sizes. Rank by log density ratio up to a constant; no product identity or future label enters the features. Test it alone and as a replacement for the second activity nomination in A,C,A,C,T (new cycle A,C,L,C,T). No further tuning on these dates. Promote the four-model policy only if F1, recall and accuracy all strictly exceed the incumbent; report all outcomes.

## Phase 2 investigation capacity

Run independent chronological queues at 1, 3, 5 and 10 daily slots for both the three-model policy and the independently fitted activity-only network. Preserve each queue's own seven-day cooldown across fold refits. Use the same candidate sets, models, outcome windows and development dates. Report investigations, campaign captures, precision, product-day recall, F1 and accuracy. Cross-budget differences measure a change in workload. Compare algorithms only at equal capacity. The five-slot default remains fixed and May remains reserved.
