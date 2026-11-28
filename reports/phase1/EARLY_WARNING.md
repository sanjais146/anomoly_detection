# Seven-day recruitment watchlist

At the end of each replay day, the trained model ranks products reviewed at least once in the trailing 28 days. Five products enter the queue, with a seven-day cooldown. A warning gets credit when a documented recruitment post follows one to seven days later. The administrative clock is the UTC review date. True availability, seller intent and campaign inception were not observed.

## Training protocol

The checksum-verified archive and archived February TGAT checkpoint are shared with the campaign study. The target for each product-day is presence of a recorded recruitment post during the following week. Other product-days supply background examples; their safety or legitimacy is unknown. The learned score orders products by resemblance to future recorded cases and should not be interpreted as a calibrated fraud probability. No product IDs or recruitment dates enter the feature matrix. IDs establish histories and reproducible tie ordering.

The candidate gradient-boosted trees used 32 or 64 iterations and nine features: review count over seven days, count over the preceding week, smoothed volume ratio, recent mean rating, fraction of five-star reviews, recency, distinct reviewers, maximum shared reviewers, and adjusted overlap. End-of-day features can include reviews posted on that day. Queue evidence shows observed activity and the strongest adjusted-overlap partner where available. These are contextual observations, not feature attributions.

Training decision dates were March 1–16, 2020 (36,805 product-days, 271 positive rows). Validation used March 24–29. The label windows in each split mature before the next decision period. Both tree sizes caught one validation campaign, so the smaller model was retained. Daily forecasts for April 6–17 were evaluated against recruitment records through April 24. These dates form a chronological holdout for the fitted ranker within the previously studied development cohort. May remains reserved.

## Development results

Each method issued 60 alerts over 12 days. The denominator is 221 distinct products with a recorded recruitment date inside at least one forecast horizon. Products with boundary dates have fewer forecast opportunities. The seven-day cooldown restarts at each evaluation split. A model receives credit once per product, with lead time measured from its earliest correct alert.

| Watchlist | Captured | Missed | Median days in advance among hits |
|---|---:|---:|---:|
| Review-volume ratio | 6 | 215 | 4.5 |
| Equal-weight volume and overlap rank fusion | 5 | 216 | 2 |
| Trained gradient-boosted model | 3 | 218 | 4 |
| Adjusted reviewer overlap | 3 | 218 | 3 |
| Latest available TGAT score | 1 | 220 | 3 |

The volume ratio compares consecutive seven-day windows with one added to each count. Fusion averages their volume and overlap rank positions. TGAT uses the latest available daily mean since March 1 within the 28-day window; unavailable scores rank last. Models share the candidate set, deterministic ties, budget and cooldown policy. Capture here is distinct from Phase 1's earlier post-recruitment detection task. Few hits, overlapping horizons and the selected product population limit comparisons. This experiment supports feasibility of advance alerts; volume remains the leading comparator.

## Demonstrate and reproduce

Open Seven-day watchlist from the dashboard, select a date and inspect ranks, dated activity and review counts. Click Reveal next seven days to see dated recruitment matches and the labeled products missed by that day's queue. Changing date hides the outcomes again. Outcomes are bundled separately from watchlist rows for a retrospective demonstration. This is a historical replay with precomputed predictions.

Run from the repository root using the pinned Phase 1 environment:

    python -m phase1.early_warning path/to/campaigns.zip
    python -m pytest tests -q

The command regenerates the trusted local fitted estimator in reports/phase1/early-warning.joblib and the dashboard forecasts in frontend/phase1/early-warning.json. The preceding coverage study is reproducible using python -m phase1.early_warning_coverage with the same archive.

Of the 221 labeled products, 172 were present in at least one eligible risk set in the week before recruitment. In the demo, select April 10, 2020: B082W5V95W appears on the watchlist and its recorded post is dated April 15. This is one of three correct alerts across all 60 slots. Two independent training runs reproduced identical forecast JSON (SHA-256 2a55c20d3cb2666788210af36aab642904b5ea16781bbc53e9af82bde82080d6).
