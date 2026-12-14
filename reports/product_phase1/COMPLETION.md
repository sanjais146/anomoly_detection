# Phase 1 product benchmark review

## Decision

Keep the historical activity tree available for high-recall review. Applying its recall-oriented calibration threshold produced 37 matches and 203 unmatched flags on 452 validation products, compared with the original tree's 35 matches and 197 unmatched flags. The new primary candidate failed its promotion rule. Hard-background weighting reached 90.48% recall but precision fell to 10.13%. None of the evaluated model/threshold combinations achieved 80% precision, recall and F1 simultaneously.

At the F1-oriented threshold the additive coordination control reached 33.33% F1 with 13 true matches, 23 unmatched flags, and 29 misses. The prior 112-day tree reached 26.09% with 9 true matches, 18 unmatched flags, and 33 misses. The higher F1 is exploratory. Against the original boosted tree (25.55% F1), the descriptive paired product bootstrap interval for the F1 difference was −4.81 to +20.37 percentage points. No threshold was set on validation. The best observed control was identified after comparing models. Treat the 445 reserved products as a one-time final evaluation in a later phase.

## Study design and implementation

The product experiments were developed on product-phase-1-baseline. This standalone release packages their Phase 1 functionality on phase-1-baseline. Original product protocol c5b046c fixed the cohort; b0b8b4b fixed the coordination study and 26a2c9c fixed the lifetime sensitivity. Active products in disjoint training, calibration, validation and reserved groups number 736, 427, 452 and 445. Calibration contains 22 recorded positives; validation contains 42. The first observed recruitment date is the outcome. Upstream product classifications and review removals are excluded as predictors. See the [original audit](README.md) and [dataset documentation](https://bretthollenbeck.com/fake-reviews-data/).

A training-only change adds examples for active windows across the four training cutoffs. The 736 training ASINs provide 2,458 rows covering 62 distinct products with dated positives, up from 25 in the original single-window training set. Normalize contributions by training windows per product before class balancing. No new ASINs or calibration/validation products enter supervised training. Training catalog membership is retrospectively curated and is not a random marketplace sample.

Graph summaries use public reviewer links to the 736 reference products, excluding self-links. They measure reviewer overlap, partner breadth, shared support, proximity of review dates and degree-adjusted support. The CatBoost comparisons isolate training expansion, the addition of graph features, and weighting of volume/rating-matched background examples. The additive controls use spline-transformed graph and activity features and optionally append observed lifetime measurements. The latter did not improve average precision (23.44% versus 25.73% for its matched control). Reference catalog selection and the source's incomplete review capture can affect all results.

## Matched investigation capacity

Each ranking received the same total slots split across the two decision dates in proportion to the eligible catalog. These budgets are specific to product classification, separate from the earlier daily campaign-forecasting study.

| Validation policy | Matches / 27 slots | Matches / 232 slots | Average precision |
|---|---:|---:|---:|
| Frozen Electronics TGAT transfer | 2 | 21 | 9.03% |
| Original boosted activity tree | 6 | 35 | 22.03% |
| 112-day history tree | 8 | 36 | 25.75% |
| Expanded CatBoost, activity only | 8 | 36 | 25.82% |
| Expanded CatBoost, coordination | 9 | 34 | 27.94% |
| Expanded CatBoost, hard backgrounds | 10 | 33 | 23.77% |
| Additive coordination | 9 | 34 | 25.73% |

The hard-background model provided four additional matches relative to the original boosted tree at 27 slots, but lost two matches at 232. The broad-ranking AP and narrow-budget results therefore answer different operational questions. The original TGAT architecture here uses frozen Electronics weights aggregated at the product level. GNN-EADD used different labels and graph relations; a direct claim of superiority remains unsupported.

## Error audit

Of the original boosted tree's 197 unmatched flags, 53 had a first record before the target window, 62 had a later record, and 82 had no record. A record outside the window receives zero credit for this task. Later dates enter the retrospective error audit only. The hard-background candidate flagged all 89 products in the 10+ review stratum at its recall-oriented cutoff, matching 9. This limits its usefulness for reducing common high-volume false alarms. Source labels do not establish the innocence of every unmatched product. The two validation dates also differ in prevalence (11/218 and 31/234).

## Review procedure

1. Open coordination-review.html directly for the offline results or run start-product-phase1.cmd and visit http://127.0.0.1:8011/product-benchmark.
2. Compare precision, recall and confusion counts at both calibration rules. Switch the capacity from 27 to 232; observe the change in ranking utility.
3. Select a model and product, inspect the dated features and decision, then reveal the observed outcome. The page includes false flags and missed cases.
4. In the live application, run the packaged raw case B0000631ZM. Its reviewer aliases preserve connections. The service reconstructs the features from dated inputs and executes the saved models. Upload a JSON file following the example schema to score another product. Product history must be supplied through the cutoff and include applicable training-reference reviews for shared reviewers; missing history changes results. The upload limit is 150,000 reviews. The service rejects reserved target ASINs and dates on or before the last calibration cutoff.
5. Standalone routes are /product-benchmark, /product-benchmark/example, /product-benchmark/replay, and POST /product-benchmark/score. Prefix them with /phase1 in the combined app. The offline page displays archived predictions and has no upload dependency.

## Interactive review evidence

The [review walkthrough](../../README.md#answering-examiner-questions) covers the nine interactive question topics. The underlying study and thresholds are unchanged. The coordination runner writes `score-evidence.json` and embeds it in the standalone HTML. A SHA-256 digest ties the evidence to its validation report. Only validation products can be selected. The search maps keywords to prepared views and cannot answer arbitrary questions.

For nine tabular models, the explanation starts at the mean score of 32 training products drawn without replacement using seed 13 from the sorted original training rows. Each feature group contributes its average marginal change across all possible group orderings. The calculation evaluates every subset, replacing absent groups with inputs from the same background row before averaging predictions. The contributions plus the starting score reproduce each of the 4,068 validation scores up to rounding. They explain the fitted scoring function relative to this sample. They cannot identify causes of recruitment, and combining groups can produce unusual feature combinations. Frozen TGAT and the flag-all rule display their scoring logic without invented contributions.

For 86 products, dated paths connect reviewers to other products in the training catalog. Both reviews on a path are within the 28-day decision window. Each date is the latest observed review for that link. Reviewer aliases are local to the selected product. The graph shows available evidence even if the selected model does not use it. The display identifies the models that use reviewer overlap. No link proves coordination.

## Reviewer investigation

The [reviewer demonstration](../../README.md#investigating-one-reviewer) uses the Electronics interaction study. It does not change product predictions, thresholds or training. The local endpoint `GET /reviewer?reviewer=A3P9WO6BXBSM54` accepts a full ID and returns dated ratings, earlier review counts, decisions and dated links to other reviewers on the same products. Of 19,236 reviewer IDs, 18,682 occur once. The archive ends on 22 July 2014. Any apparent inactivity outside the sample is unknown.

The timeline uses the verified seed 13 TGAT checkpoint and its existing validation threshold. Only interactions from 26 December 2013 onward with earlier product history receive replay scores. Earlier events remain visible as history. All history counts and model inputs exclude the selected UTC day and later days. The current rating is displayed as context. The network initially shows the full archive, including later links, and can be restricted to the focal interaction and strictly earlier links. Network filters never change the replay.

For each score, the dashboard holds both endpoint activity summaries fixed and masks the reviewer and product neighbor messages separately and together. For each side, its displayed change is the average marginal score change when those messages are restored first and when restored last. The two changes plus the summary-only score recover the original output up to rounding. These figures describe model sensitivity to removing groups of inputs. They give no causal evidence about the person. An interaction flag is a prompt for review.

Run `python -m phase1.verify_reviewers` for the full archive audit. The 20,000 reviews comprise 16,999 history records, 192 evaluation records for unseen products, 2,508 scores below threshold and 301 flags. These counts describe replay coverage and decisions. There are no individual fraud labels from which to calculate precision for those flags.

## Reproduce

From the branch root, install requirements-phase1.txt and supply the external campaign ZIP matching the original checksum. All three runs below use a single CPU thread.

    python -m product_benchmark.baseline PATH_TO_ARCHIVE
    python -m product_benchmark.history PATH_TO_ARCHIVE
    python -m product_benchmark.coordination_experiment PATH_TO_ARCHIVE
    python -m pytest tests -q

For an isolated run, append `--out PATH_TO_RUN` to all three product commands, using the same empty directory for the run. The history and coordination stages read their prerequisites from that directory. They previously read the packaged artifacts even when writes went to a different directory. The default directory remains `reports/product_phase1`.

The final runner validates the input checksum, frozen manifest, TGAT checkpoint used for the saved validation scores, validation identities and original baseline scores. It writes coordination-validation.json, coordination.joblib, product-example.json and coordination-review.html. The JSON includes both thresholds and achieved metrics, per-date and volume breakdowns, matched budgets, every validation decision, and uncertainty conditional on the fitted models and observed class counts. Product resampling does not remove dependence between products sharing reviewers or the same two calendar cutoffs.

The full development checkout ran 89 repository tests with Playwright and Chromium installed. The browser tests skip if either dependency is missing. They cover bookmarked pages, compact settings, case navigation, offline controls, keyboard navigation, the presentation view, question search, reviewer lookup, network filtering and recovery after a failed scoring request. Other tests check the graph dates, score contributions and agreement between the bundled HTML and its source.

The scoring service checks the cohort checksum, model names, input layout and calibration thresholds on first use. It rejects reserved target IDs regardless of letter case. Restart the service after replacing the model files. All six deployed models reproduced their 452 saved validation scores. The product benchmark kept the 445 reserved products out of evaluation.

The separate interaction study was rerun on both Electronics and February 2020 with seeds 13, 37 and 73. Candidate hashes, metrics and served model weights matched the saved runs. The archived predecessor cannot be retrained exactly from this repository. The [interaction audit](../phase1/REVIEW.md) describes the missing original inputs and the old threshold-selection problem. The rolling campaign check (`python -m phase1.verify_rolling`) reproduced the queue for 33 days, 74,620 candidate rows and seven detectors.

Browser checks matched the displayed precision, recall, F1 and flag counts to the saved decisions for all 11 models under both calibration rules. The live replay reproduced all six deployed models' scores on the packaged case. The final validation JSON, raw replay input and HTML matched byte for byte across independent CPU runs. The optional PDF renderer uses ReportLab. Run `python -m product_benchmark.review_pdf` from an environment with that package. The PDF is already included.

## Next phase gate

Phase 1 establishes usable baselines and a repeatable error audit. Chasing the same validation scores risks overfitting them. Phase 2 should prioritize stronger, independent product labels and evaluate a product-trained temporal model against these controls. The 80% precision/recall/F1 target remains an objective. No Phase 2 architecture was implemented here.
