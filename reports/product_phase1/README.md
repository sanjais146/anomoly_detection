# Product recruitment benchmark — first review

The [Phase 1 completion report](COMPLETION.md) adds the expanded training comparison, equal-workload diagnostics, raw-review scoring and validation error audit. The initial benchmark and historical activity comparison follow below.

## Research question

At the end of an assigned 28-day window, can review activity identify products with a documented first recruitment post during that window? Detection permits evidence up to the decision date, including reviews after the post. This differs from forecasting next week's campaign under five investigation slots. It also differs from GNN-EADD's anomalous-product labels and seller graph. No numerical improvement over that paper follows from this experiment.

## Cohort and label audit

The March 2026 public Amazon release contains 3,389 distinct ASINs. Of these, 1,449 have a dated recruitment and a positive product flag, 45 have a positive flag without a date, and 1,895 have a false flag without a date. The source identifies the date as the first observed recruitment post, and the flag as a prior model's classification. The release does not establish verified absence of fraud for every false-flag product or provide a product-level sampling probability. Historical data collection and removal of rows with missing labels or review IDs can affect observed activity. Measured precision applies to this sampled archive. [Dataset documentation](https://bretthollenbeck.com/fake-reviews-data/)

A fixed hash assigns each ASIN a date before examining the target. Excluding 45 undated positives and 1,284 other products without reviews in the assigned window leaves 2,060 distinct active products. All 11 predictors use review dates, ratings and reviewer counts. The public case registry, upstream classification, reviewer labels, removals, text and identifiers do not enter the models. The protocol was committed at c5b046c before training.

| Role | Products | Recorded in window | Cutoff range |
|---|---:|---:|---|
| Training | 736 | 25 | Oct 4–Dec 27, 2019 |
| Threshold calibration | 427 | 22 | Jan 24–Feb 21, 2020 |
| Validation | 452 | 42 | Mar 20–Apr 17, 2020 |
| Reserved test | 445 | Withheld | May 15–Jun 12, 2020 |

The runner never generates test predictions or test-label summaries. The input archive contains public outcomes and dates previously used by the forecasting project, so this reservation is specific to this product benchmark.

## Validation results

| Baseline | Precision | Recall | Positive F1 | Average precision | TP / FP / FN / TN |
|---|---:|---:|---:|---:|---|
| Always positive | 9.29% | 100% | 17.00% | 9.29% | 42 / 410 / 0 / 0 |
| Logistic regression | 7.69% | 2.38% | 3.64% | 21.52% | 1 / 12 / 41 / 398 |
| Boosted trees | 15.09% | 83.33% | 25.55% | 22.03% | 35 / 197 / 7 / 213 |

Boosted trees gained 8.55 percentage points of F1 over always-positive at the cost of 197 unmatched flags. The descriptive stratified bootstrap interval for boosted F1 is 22.22–29.21%, conditional on these validation products, class counts, fitted model and threshold. Shared reviewers and calendar windows can induce dependence. Logistic regression ranked products above chance by average precision, yet its calibration cutoff of 0.904 transferred poorly. Only 25 positive products supported training and 22 supported threshold selection. The validation results do not justify an 80% performance claim.

## Demonstration and reproduction

Open review.html in a browser or visit product-benchmark from the local dashboard. Select B019M576XW, inspect the March 20 features and trained decisions, then reveal the outcome. The case selector includes all 452 validation products. Changing the selection hides the outcome again.

Install requirements-phase1.txt in the project Python environment and run from the branch root:

    python -m product_benchmark.baseline PATH_TO_CAMPAIGNS_ZIP
    python -m pytest tests -q

The runner verifies the source ZIP checksum, writes the ASIN cutoff manifest, trains and saves the baselines and thresholds, and rebuilds the report and offline demonstration. A second CPU run reproduced cohort.csv, validation.json and review.html byte for byte. All 65 repository tests passed. The offline case switch, reveal and outcome reset were also verified in a browser.

## Phase 2 decision

### Phase 1 historical activity comparison

The follow-up protocol at 9a77a64 retained the split and added 84 days of earlier product activity. Apply `python -m product_benchmark.history PATH_TO_CAMPAIGNS_ZIP` after the original baseline command to reproduce [the extended review](history-review.html), model and report. The same archive, fitted original tree and cohort manifest are required. All 452 original validation labels and tree scores were verified. No reserved test product was scored.

| Validation baseline | Flagged | Matched | Precision | Recall | F1 | Average precision |
|---|---:|---:|---:|---:|---:|---:|
| Original product tree | 232 | 35 | 15.09% | 83.33% | 25.55% | 22.03% |
| Tree with preceding activity | 27 | 9 | 33.33% | 21.43% | 26.09% | 25.75% |
| Frozen Electronics TGAT, mean interaction score | 308 | 27 | 8.77% | 64.29% | 15.43% | 9.03% |

The history tree met the prespecified F1 and average precision criterion on development validation. Its stricter operating point avoided 179 unmatched alerts and lost 26 true detections. The paired F1 change was +0.54 percentage points with a descriptive 95% interval of −12.64 to +13.58 points. March F1 rose from 16.3% to 18.2%; April fell from 33.1% to 29.8%. A reliable F1 gain is unproven. Retain both operating points for review. Background products with no matching record remain unverified.

The frozen TGAT reference transfers a recovered Electronics encoder to a different product outcome. It is a reference for cross-task reuse, not a product-supervised TGAT or a replication of GNN-EADD. All three methods had thresholds chosen on the same earlier calibration products, with no equal-alert constraint. The higher average precision indicates improved ranking across thresholds for the history tree on this validation cohort.

### Next architecture decision

Keep the test cohort reserved. Before increasing model complexity, estimate training and calibration support for additional independently documented recruitment cases and investigate the validation false alarms. Compare an activity-only control with shared-reviewer summaries on the frozen cohort. Approval is required before implementing the proposed graph architecture. A separate independent labeled product dataset would be needed to establish generalization beyond this archive.
