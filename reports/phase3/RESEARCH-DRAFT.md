# Can temporal reviewer paths improve early warning of Amazon recruitment campaigns?

## Abstract

An e-commerce investigator can review only a fraction of the products that receive reviews each day. We evaluated whether a learned representation of time-stamped reviewer overlap could improve a five-product daily watchlist. A prespecified chronological comparison used 24 May 2020 forecast dates, 56,909 eligible product-days and 292 products with documented recruitment. The temporal path model and the incumbent three-model queue each captured 14 campaigns in 120 investigations. Nine captures overlapped. The paired difference in capture rate was 0.00 percentage points (seven-day block interval −1.29 to +1.25). The frozen temporal graph baseline captured three. The findings support testing network features against simple activity controls under equal workloads and constrain claims about the benefit of learned path representations.

## Background

Shared-reviewer networks can reveal structure among products linked to paid review activity. He and colleagues documented this association using externally observed purchases of reviews. The present question concerns advance warning relative to a recruitment record. Model assessment therefore requires a dated decision and a later observation. Temporal graph attention provides a reference architecture for learning from ordered interactions. Our TGAT comparator is the project's frozen implementation with decay weighting, which differs from the original functional time encoder. [He et al., PNAS, 2022](https://doi.org/10.1073/pnas.2211932119). [Xu et al., 2020](https://arxiv.org/abs/2002.07962).

## Methods

At the close of each UTC day we formed a bipartite graph over the preceding 28 days of Amazon reviews. Eligible products had at least one incident review. For each focal product, two-hop paths connected it to other products through individual reviewers. We kept at most 12 paths ordered by the number of reviewers supporting the partner, temporal gap and deterministic secondary keys. A learned transformation mapped gap, age, reviewer degree and shared support into eight-dimensional messages. A masked softmax weighted these messages. The ranking head received the pooled message and eight activity fields. Training used class-weighted binary cross-entropy on earlier product-days whose seven-day outcome window had elapsed.

We fixed the primary hypothesis, architectures and promotion rule before applying the evaluation to May. Independent daily queues shared five slots and a seven-day product cooldown. May 1–24 was split into four expanding-history blocks. Each model was refit using outcomes available strictly before its block. The main analysis counts distinct campaigns with a warning one to seven days before the recorded recruitment date. We calculated paired seven-day moving-block bootstrap intervals over recruitment dates, conditional on the fitted policies. The machine-readable reports contain the full daily decisions and fold cutoffs.

## Results

On 33 development dates, the incumbent captured 19 of 390 documented campaigns, the temporal encoder 12 and frozen TGAT four. On the May holdout the incumbent and temporal encoder each captured 14 of 292, with median lead times of four and five days among their respective captures. Each method matched 14 of 1,007 positive product-days, giving 11.67% precision, 1.39% recall and 2.48% F1. Their 98.07% accuracy fell below the 98.23% of an always-silent policy. The investigator budget and low event prevalence make accuracy a poor basis for choosing a queue.

Under matched optimization, activity alone captured 11 campaigns, activity plus aggregate graph fields 16, and the full path model 14. Removing path timing inputs yielded 12 and removing reviewer degree yielded 11. Phase 1 pointwise logistic captured 15, boosted trees ten and the frozen TGAT implementation three. The aggregate-graph control exceeded the incumbent by 0.68 percentage points, with a descriptive interval of −2.04 to +2.98 points. The study provides no independent selection cohort for promoting that control after inspecting these results.

## Discussion

Five campaigns unique to each primary queue show that similar aggregate metrics can conceal material differences in investigation decisions. Combining these discoveries retrospectively would exceed the prespecified decision policy. Seventy-five documented campaigns offered no eligible warning opportunity; even a perfect ranking of the available products could not capture them. Incomplete recruitment records prevent direct estimation of the proportion of innocent products among unmatched alerts. Day-level timestamps, one marketplace archive, a short holdout and few captures limit generalization. Establishing whether the complementary alerts can be exploited requires a separately trained and prospectively validated policy with the same investigation capacity.

## Reproducibility

### Subsequent first-campaign analysis

A second model separated upcoming, historical and unrecorded recruitment in its training targets and combined its ordering with the incumbent queue. A prespecified retrospective winter replay gave 12 captures versus nine for the incumbent in 240 investigations, with recall of 1.206% versus 0.905% and F1 of 1.943% versus 1.457%. The paired capture-rate interval included zero. The review-only model lost on March–April and May. A simulated case registry increased captures for the incumbent in all three periods, including 24 versus 14 in May. A separate trajectory fusion lost on the remaining six forward dates. The [full comparison](FIRST-CAMPAIGN-RESULTS.md) reports both information conditions and all evaluation periods.

### Original temporal path experiment

The protocol and model were committed separately before the May comparison. Seed 13, all input specifications, CPU runtime requirements, run commands and fold-level results are included in this branch. The archived development replay reproduces the served checkpoint. The accompanying technical report supplies the comparison table, exposure denominators and demonstration instructions. Author identities, venue formatting, dataset redistribution terms and co-author approval remain editorial tasks before submission.

