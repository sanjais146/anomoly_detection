# Rolling forecast evaluation

The 33-day replay evaluates weekly refitting and pairwise ranking on the Amazon campaign development cohort. The team fixed the split, objective, baselines and budget in commit `31cad8b` before running the comparison. April outcomes had already been examined during earlier Phase 1 experiments. May is reserved for later validation. [Recorded protocol](ROLLING_PROTOCOL.md)

## Primary result

Between March 16 and April 17, 2020, each method issued five alerts per day. A correct warning precedes the first documented recruitment post by one to seven days. Of 390 labeled products, 310 appeared in an eligible set within that horizon. The other 80 count as misses. Each product counts once across the stream. The seven-day cooldown carries forward when weights are refitted.

| Detector | Distinct captures | Misses | Capture among all 390 | Median lead among captures |
|---|---:|---:|---:|---:|
| Pointwise logistic | 12 | 378 | 3.08% | 3 days |
| Refit boosted trees | 12 | 378 | 3.08% | 2.5 days |
| Pairwise logistic | 11 | 379 | 2.82% | 2 days |
| Equal-weight rank fusion | 10 | 380 | 2.56% | 3.5 days |
| Volume ratio | 7 | 383 | 1.79% | 3 days |
| Adjusted overlap | 5 | 385 | 1.28% | 6 days |
| Latest TGAT score | 4 | 386 | 1.03% | 2.5 days |

The pointwise model and TGAT captured one product in common. Eleven products had an advance warning only from the pointwise model, three only from TGAT, and 375 from neither. In **Rolling evaluation**, open **Which campaigns did the upgrade catch?** to inspect the products and replay each detector's first qualifying daily queue. This comparison covers the full 33-day stream. It uses the same archived predictions as the table above.

The new pairwise objective minimizes logistic loss on the difference between two standardized product feature vectors observed on the same day. Each positive product-day is compared with up to 32 background products. Products without a recorded recruitment post are unverified. A linear score has a per-feature explanation: multiplying each standardized input by its fitted coefficient gives its exact signed contribution to the margin. Neither the margin nor those contributions estimate fraud probability or reviewer intent.

## Chronological evaluation

| Decision block | Last training decision | Training rows | Positive rows | Sampled pairs | Pairwise hits | Pointwise hits | Boosted hits | Volume hits |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Mar 16–22 | Mar 8 | 18,216 | 85 | 2,720 | 2 | 2 | 1 | 0 |
| Mar 23–29 | Mar 15 | 34,488 | 237 | 7,584 | 0 | 0 | 1 | 0 |
| Mar 30–Apr 5 | Mar 22 | 50,676 | 487 | 15,584 | 2 | 3 | 3 | 1 |
| Apr 6–17 | Mar 29 | 66,671 | 850 | 27,200 | 7 | 7 | 7 | 6 |

Training labels mature through the day before the next block starts. Imputation and scaling are fitted only on each block's training examples. The TGAT checkpoint remains frozen from February. The three weekly blocks have 35 slots each and the final twelve-day block has 60. Full-stream counts deduplicate outcomes across overlapping block horizons.

In both CSV exports, `trained_through` gives the last training **decision date** for the pointwise, pairwise and boosted models. The labels for those decisions mature seven days later. The field is empty for the three fixed ranking rules and the frozen TGAT comparator, since they receive no rolling refit. The product lookup always reports the pairwise model’s rank and contributions, regardless of the detector selected in the daily queue.

**Comparison with the archived April replay.** With the cooldown reset on April 6, refitted boosted trees and pointwise logistic each captured eight campaigns, pairwise logistic seven, volume six, fusion five, overlap three and TGAT one. The four fixed comparators reproduce the archived results exactly. The original boosted checkpoint caught three. The training period differs, so this comparison alone cannot identify which feature or training decision produced the gain.

## Paired uncertainty and completeness of follow-up

After the primary run, we measured capture overlap and uncertainty against the volume baseline. Pairwise ranking and volume caught one product in common. Pairwise alone caught ten, and volume alone caught six. The paired capture-rate difference was +1.03 percentage points. A circular bootstrap of seven-day recruitment-date blocks gave a 95% percentile interval of −0.53 to +2.60 points. The pointwise difference was +1.28 points (−0.32 to +2.90). The boosted difference was also +1.28 points (−0.80 to +3.36).

The calculation uses 2,000 seeded paired samples over 39 calendar days. It conditions on the issued queues, includes days without recruitment posts and repeats products on resampled recruitment days. It cannot quantify uncertainty from new training data, missing campaign labels, shared reviewers across blocks or deployment on another population. A restricted analysis retains 312 campaigns with all seven calendar decision dates present. Pairwise caught nine, pointwise ten, boosted eleven and volume seven in that subset. The gains are exploratory.

## Reproduction and review

With the source ZIP, run:

    python -m phase1.rolling_forecast public_reviews_dataset_cleaned.csv_.zip
    python -m phase1.rolling_uncertainty
    python -m phase1.verify_rolling

Without the ZIP, the last command checks the packaged report, per-product index, complete ordered rankings, cooldown states, all issued pairwise queues, score decompositions and paired statistics. The shipped index contains 74,620 product-days across 2,701 products. It packs raw features, exact linear contributions and the daily eligible catalog in a compressed NumPy file. Lookup uses binary search on the per-day product IDs; future rows are excluded.

In **Rolling evaluation**, compare All 33 forecast dates with an individual block. Choose April 9 and inspect B083BC2VWW. It ranked fifth, entered slot three, and its recorded recruitment post followed on April 14. Use the ASIN lookup to inspect other eligible products, including products outside the five slots. Switch the detector to compare daily allocations and reveal outcomes. The product-lookup API takes a historical date and ASIN at `GET /phase1/forecast/product` in the combined application.

The reproducible queue digest is `5c041a2bd237c156bb09dab538eea9820d34f4b5b894ef74ce7dfaf4d3afd82a`. The fixed cohort, incomplete labels and small number of captures do not support a general superiority claim. The original Phase 1 baselines remain available under their release tags.
