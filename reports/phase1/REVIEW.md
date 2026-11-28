# Phase 1 academic review

## Outcome

The reviewer–product baseline now trains and serves from source-verified Amazon events. Corrected TGAT performs best on the easier uniform construction. Product recency alone leads on the harder Electronics comparison. The second cohort is close to chance under that harder policy. These results motivate a separate campaign-level target and establish recency as a required comparator.

## Historical reproduction

The exact original training command failed at the missing pipeline.features.amazon_graph_builder import in fdac653. The original feature tables, ID assignment, masks and sampled evaluation pairs are unavailable. The recovered raw prefix matches the reported counts of 19,236 reviewers and 2,012 products. The saved matrix [[1349,651],[340,1660]] reproduces F1 0.770123 arithmetically. The old evaluator tuned its threshold on the test labels and excluded all-time observed pairs from sampling. No clean improvement over the archived F1 can be inferred. The archived IEEE-CIS E10 result measures labeled payment fraud and is outside these comparisons.

The old demo used hashed IDs and empty histories. Its 20,000 records share zero reviewer-product-time triples with the verified raw prefix. Only 564 source reviews have a strictly earlier reviewer event. Inspecting the archived weights gives separate reviewer and product half-lives of 1.65 and 26.16 days. The upstream-weights comparison below uses those frozen parameters with the reconstructed features; its input distribution differs from the unknown original.

## Architecture and evaluation

The timestamp index stores each reviewer and product history. Binary search excludes the entire target day. The most recent eight edges per side contribute to the attention layer. Equal-day ties at the cap follow stable event order. Each 16-component endpoint feature vector contains a bias, log prior count, log recency and age, a history flag, five rolling count features, five rating-histogram components from recent history and a support fraction. Historical neighbor features use the snapshot before the neighbor event. No learned, hashed, or future-built ID embeddings are used. Missing reviewer history maps to a shared prior.

The original user/product Q/K/V projections, residuals, dot decoder, softplus decay and BCE plus margin loss are retained. Fitted weights use Adam at 0.003, batches of 256 paired examples, six epochs, fixed CPU seeds 13/37/73 and validation-AP checkpoint selection. Seed 13 was designated for serving. Validation alone selects each method’s F1 threshold separately for each candidate policy.

Each observed review of an already-seen product receives one comparison product drawn from the catalog visible before that day. Exclude the reviewer’s previous products and simultaneous observed products. Uniform sampling and matched sampling use a fixed seed of 1409. Matching uses log2 prior product-count buckets with nearest available bucket fallback. A sampled product may be reviewed later. Known same-day positives are used solely to define the evaluation and training labels. All algorithms share identical pairs within each policy. Static logistic regression sees only the two prior endpoint counts. The edge-memory control is degenerate when no pair repeats.

## Experimental results

AP designates average precision for the sampled alternative class. Chance AP is 0.50 at the fixed 1:1 ratio. Each cell gives AP / AUROC / validation-threshold F1. TGAT results are means across training seeds, with the AP range reported separately.

| Cohort and sampling | Popularity | Recency | Fixed upstream weights on new features | Corrected TGAT | TGAT AP range |
|---|---:|---:|---:|---:|---:|
| electronics · uniform | 0.893 / 0.917 / 0.849 | 0.929 / 0.935 / 0.872 | 0.883 / 0.914 / 0.866 | 0.943 / 0.950 / 0.895 | 0.943–0.944 |
| electronics · degree_matched | 0.507 / 0.514 / 0.667 | 0.724 / 0.705 / 0.674 | 0.696 / 0.716 / 0.692 | 0.681 / 0.674 / 0.684 | 0.675–0.693 |
| february · uniform | 0.737 / 0.773 / 0.735 | 0.668 / 0.692 / 0.683 | 0.664 / 0.704 / 0.713 | 0.750 / 0.778 / 0.736 | 0.749–0.752 |
| february · degree_matched | 0.506 / 0.509 / 0.667 | 0.509 / 0.512 / 0.667 | 0.513 / 0.522 / 0.661 | 0.520 / 0.525 / 0.670 | 0.519–0.522 |

Both complete three-seed training runs were repeated for each cohort. Every reported metric, validation threshold, confusion matrix and subgroup result matched exactly on this host. The JSON files additionally contain static logistic and edge-memory results, new/returning reviewer slices, observed-edge alert rates, and MRR with two candidates and averaged tie credit. The seed ranges describe optimization variability only.

| Cohort | First validation / test UTC day | Train / validation / test reviews | Test pairs | Excluded first-seen-product test reviews | Second run CPU wall time |
|---|---|---|---:|---:|---:|
| electronics | 2013-04-02 / 2013-12-26 | 13995 / 3004 / 3001 | 2809 | 192 | 14.16 s |
| february | 2020-02-21 / 2020-02-25 | 12830 / 2571 / 3354 | 3259 | 95 | 10.43 s |

## Interpretation and limitations

The raw-file prefix was selected before chronological splitting. February is a distinct, selected Amazon product cohort with a short observation period and no January history. It was retrained separately. This comparison measures sensitivity across cohorts and sampling policies; it cannot establish cross-platform accuracy or transfer of the Electronics weights. Neither split has confirmed review-level fraud labels. The archived comparison may overlap the upstream training events. A lower alert score describes a more expected review under the fitted link experiment.

Histories use review day as a proxy for availability. The replay is read-only and handles delayed ingestion through a rebuilt sorted snapshot. Production event arrival times, live catalog availability, investigation outcomes and budget costs were not observed. The first-seen-product abstention narrows the benchmark population. A full chronological index exists in memory; every model read uses a strictly earlier prefix. The offline runner materializes evaluation tensors and is sized for these cohorts. A production deployment would require streaming batches and separate late-event handling.

## Next architecture decision

Recommend a bounded two-hop product-day ranker for Phase 2. Count recurring distinct reviewers across recent products; compare overlap to a background matched for product popularity and reviewer activity within earlier time blocks. Compare the statistical score alone, the corrected TGAT alone, their fusion, volume bursts, recency and an as-of shared-reviewer network classifier. Start on CPU. The fusion earns inclusion only if it improves campaign capture or workload at a fixed budget.

The Feasibility JSON counts 1,449 directly dated products. Of these, 946 have a review on days 0–6 and 618 have one by a reviewer observed previously on another product. Later recruitment evidence cannot be a model feature. A missing post leaves the product unverified. Reserve a final campaign period before development, with a seven-day maturity gap; freeze the daily alert budget, product cooldown and risk set on earlier periods. A provisional May test has 323 dated campaigns before exclusions, giving about ±5.5 percentage points for a single recall estimate at 50% under independence. Shared reviewers and dates reduce effective sample size. Use paired calendar-block uncertainty and report full-cohort misses alongside observable cases. June is incomplete and small. Report lag relative to the first observed recruiting post.

## Literature and scope

Xu et al. provide the temporal attention reference; the upstream model substitutes exponential decay for the original functional time encoding. Poursafaei et al. motivate the sampling sensitivity and edge-memory control. [TGAT](https://arxiv.org/abs/2002.07962) · [Dynamic link evaluation](https://papers.nips.cc/paper_files/paper/2022/hash/d49042a5d49818711c401d34172f9900-Abstract-Datasets_and_Benchmarks.html)

He et al. establish a product-level shared-reviewer classifier with external campaign evidence. FRAUDAR downweights high-degree objects. Temporal co-review group detection and lightweight public-trace search already exist. TSL-GFDN also incorporates windowed temporal structure. The proposed empirical contribution is timely capture at equal workload under prospective replay. Publication remains contingent on a meaningful result against the closest methods. [He et al.](https://doi.org/10.1073/pnas.2211932119) · [FRAUDAR](https://www.kdd.org/kdd2016/papers/files/rfp0110-hooiA.pdf) · [Temporal group detection](https://doi.org/10.1016/j.ipm.2025.104177) · [Public-trace working paper](https://publictraces.net/research/) · [TSL-GFDN](https://doi.org/10.1007/s40747-026-02553-4)

## Demonstration and version history

Use the [demonstration and data reconstruction guide](../../README.md). The historical branch baseline/upstream-fdac653 preserves the original source. The Phase 1 branch is phase-1-baseline, tagged v0.3-baseline. The product-day architecture and Phase 2 work await approval.

## Validation record

All 21 active tests passed on the reviewed CPU environment, including the original 16 application tests. New checks cover tied and future timestamps, sampling with an exhausted catalog, equivalence to the original attention calculation on a common graph, API/offline parity, date limits, unseen products and the optional payment model. The combined service previously attempted to load Git LFS pointer text as CatBoost weights. Its health route now tolerates missing optional weights and the payment endpoint returns HTTP 503 in that state.

A live Uvicorn process served the main dashboard, an example and 100 sequential replay requests over localhost. Median request latency was 2.87 ms and p95 was 24.93 ms on this host. Peak process working set was 292.46 MiB. This profile reuses a single warm query and does not estimate concurrent production capacity. The JSON records the measured request, threshold, history counts and response. Training used one CPU thread. Google Colab execution was not tested.

## Expanded Phase 1 experiment

The Model Performance screen includes a frozen-checkpoint stress test. Each alternative product must be in the same base-two buckets for both prior review count and days since its last review. Exclude products reviewed by that reviewer previously or on the same day. Exclude a pair when no eligible match exists. Training data, weights and validation decisions from the previous benchmark remain fixed. A new gradient-boosted tree sees only the 16 product-side summary features and trains on the same uniform training construction. It receives no reviewer IDs or neighbor tensors. The masked condition replaces the reviewer-side input with the unseen-reviewer representation at inference. Product-side neighbors retain their historical features.

| Cohort | Eligible / previous known-product test pairs | TGAT AP | Product-only AP | TGAT AP with reviewer masked |
|---|---:|---:|---:|---:|
| Electronics | 2,431 / 2,809 | 0.5217 | 0.5342 | 0.5215 |
| February | 3,175 / 3,259 | 0.5169 | 0.5077 | 0.5041 |

For Electronics the TGAT minus product-only difference was −0.0125 AP. A paired bootstrap over 30 anchored seven-day blocks (500 replicates, fixed seed) gave a 95% percentile interval of −0.0159 to −0.0087. This interval conditions on the observed cohort, checkpoint and sampled alternatives. The February test window spans only one such block, so a time-block interval is unavailable.

Of 253 February matched pairs with returning reviewers, TGAT achieved 0.643 AP, dropping to 0.508 when the reviewer side was masked. Electronics had only 37 such pairs. These are exploratory subgroups. Masking tests dependence on inputs and does not identify a causal effect or a fraud label. The stricter matching both changes the candidate distribution and removes unmatched observations, so differences from the former benchmark cannot be assigned solely to matching difficulty.

Reproduce with `python -m phase1.stress_test`. The machine-readable dashboard artifact includes candidate fingerprints, sample sizes and all comparator values. [Stress-test results](../../frontend/phase1/stress-test.json)

The expanded checkpoint is v0.3.1-stress. All 23 active tests passed. A second full audit produced a byte-identical result file.
