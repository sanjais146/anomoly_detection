# Forecasting Amazon review recruitment under a five-investigation budget

The [first-campaign discovery report](FIRST-CAMPAIGN-RESULTS.md) describes the subsequent implementation, validation results, unsuccessful trajectory experiment and live endpoints. The original temporal path experiment follows below.

## Review conclusion

The Phase 3 temporal path model tied the incumbent on the May holdout. Both captured 14 of 292 documented campaigns. Nine captures were common to both models and each caught five additional campaigns. Keep the Phase 2 nomination policy as the default. Use the Phase 3 dashboard to examine disagreement and evidence.

## Investigation task

At the close of a UTC day, score each product reviewed in the trailing 28 days. Issue up to five investigations and suppress repeat alerts for seven days per policy. A capture requires a documented recruitment post one to seven days after the alert. The denominator includes documented campaigns with no eligible forecast opportunity. An alert with no matching post is unverified. An undated or unobserved campaign cannot supply a verified negative.

## Model and comparison

The encoder constructs product–reviewer–product paths from the latest dated link for each reviewer and product. Up to 12 paths enter a learned message and attention pool. The message sees review gap, age, reviewer degree and number of shared reviewers for that partner. Masked padding contributes zero. Combine the pooled representation with eight Phase 2 activity measurements. Train using weighted binary cross-entropy; the decision policy ranks scores within each day. Scores are uncalibrated. Product identifiers determine ties but are excluded from the learned inputs.

The Phase 2 comparator uses two independently trained networks plus a within-day boosted ranker. Phase 1 contributes pointwise logistic, boosted and frozen TGAT controls. All methods get the same daily candidates and budget. Source checksum, training embargo, candidate construction, tie handling, cooldown, and refit dates are recorded in the protocol, code and result files. March–April was reused during earlier development. The prespecified May evaluation used four weekly refits with only matured labels and empty initial queue histories.

## Experimental results

| Daily policy | Development captures / 390 | May captures / 292 |
|---|---:|---:|
| Frozen TGAT | 4 | 3 |
| Phase 1 pointwise logistic | 12 | 15 |
| Phase 1 boosted | 12 | 10 |
| Phase 2 three-model nominations | 19 | 14 |
| Phase 3 activity only | 14 | 11 |
| Phase 3 activity and aggregate graph fields | 15 | 16 |
| Temporal paths without time inputs | 13 | 12 |
| Temporal paths without degree input | 11 | 11 |
| Full temporal path encoder | 12 | 14 |

On May 1–24 each policy issued 120 alerts across 56,909 eligible product-days. There were 1,007 positive product-days. For the full encoder, precision was 11.67%, recall 1.39%, F1 2.48%, and accuracy 98.07%. The Phase 2 incumbent had the same counts and metrics. An always-silent policy achieved 98.23% accuracy with zero recall. Median advance among captures was five days for the encoder and four for the incumbent. Different captured products contribute to these medians.

The paired difference in capture rate was 0.00 percentage points with a descriptive 95% seven-day block bootstrap interval of −1.29 to +1.25 points. Seventy-five campaigns had no eligible opportunity, leaving 217 reachable under our rules. The encoder captured 14 of those 217. On the 19,381 low-history product-days (at most two trailing reviews), it issued 35 alerts, matched five of 344 positive product-days and had 1.45% recall. The incumbent matched four in 29 alerts. The aggregate-graph control's 16 captures warrant a future independent test. Selecting that control as a winner on May would reuse the holdout.

## Review demonstration

1. Run `start-phase3.cmd` and open `http://127.0.0.1:8003/phase1/#phase3`.
2. Choose May 7. Find B07YXRXX86 in the path model’s queue. It had seven observed reviews and 12 retained paths. Reveal the following week to see its recruitment record seven days later. Change the date to hide outcomes again.
3. Switch to March–April to compare development behavior. The Phase 2 forecasts tab retains the incumbent's live workflow.
4. To score new reviews with the challenger, use `POST /phase1/phase3/score` with the Phase 2 batch schema. The served checkpoint is the last **development** fold. May replay scores come from that period's four separate fold fits. Submit prior alerts to maintain cooldown across requests.

## Reproduction

From the checkout, install `requirements-phase1.txt` into the project Python environment. Provide the campaign archive matching the checksum in PROTOCOL.md's accompanying JSON reports. Use one CPU thread as set by the module entry point.

    python -m phase3.experiment PATH_TO_ARCHIVE development
    python -m phase3.experiment PATH_TO_ARCHIVE may
    python -m pytest tests -q

The packaged JSON files include dated queues, model comparisons, confusion counts, recruitment dates, opportunity coverage, folds and bootstrap statistics. The archive is external. Rerunning May should reproduce a fixed experiment; changing the policy after seeing May needs a new independent cohort.

## Limits and next evidence

The initial single-thread development run took 31.5 seconds and May took 106.8 seconds on this Windows host. Median May neural inference plus daily sorting took 5.6 ms after feature construction. A separate development process peaked at 485 MiB. These timings exclude dashboard network transfer. A fresh development run produced byte-identical JSON after deterministic key serialization. The regression suite passed 55 tests, including replay of the saved challenger through the scoring endpoint.

The data describe one Amazon cohort and one recruitment-record source. True onset, complete fraud labels, and human adjudications are unavailable. Nearer-than-forecast timestamps can only be resolved to the day. The time-input ablation retains the original path-selection policy, which uses timing to break support ties. Capacity limits candidate coverage, and reviewer overlap may reflect ordinary shopping. Independent replication and investigator-confirmed labels are the next steps before any claim of operational superiority.

