# First-campaign discovery at five investigations per day

## Measured result

On the December 8, 2019–January 24, 2020 retrospective validation, the Phase 3 three-state model caught **12 of 236 documented campaigns**, up from **9** for Phase 2. Each issued 240 alerts across 100,745 eligible product-days, including 995 positive product-days. Product-day recall rose from 0.905% to 1.206% and F1 from 1.457% to 1.943%. This is a 33.3% relative increase on all three endpoints at fixed workload. Neither policy used a case registry in this comparison.

| Period and policy | Captures | Investigations | Product-day recall | Product-day F1 |
|---|---:|---:|---:|---:|
| Winter, Phase 2 | 9 | 240 | 0.905% | 1.457% |
| Winter, Phase 3 three-state | 12 | 240 | 1.206% | 1.943% |
| Winter, Phase 2 with registry | 11 | 240 | 1.106% | 1.781% |
| Winter, Phase 3 three-state with registry | 13 | 240 | 1.307% | 2.105% |
| March–April, Phase 2 | 19 | 165 | 1.031% | 1.893% |
| March–April, Phase 3 three-state | 13 | 165 | 0.706% | 1.295% |
| March–April, Phase 2 with registry | 21 | 165 | 1.140% | 2.093% |
| March–April, Phase 3 three-state with registry | 21 | 165 | 1.140% | 2.093% |
| May, Phase 2 | 14 | 120 | 1.390% | 2.484% |
| May, Phase 3 three-state | 12 | 120 | 1.192% | 2.130% |
| May, Phase 2 with registry | 24 | 120 | 2.383% | 4.259% |
| May, Phase 3 three-state with registry | 20 | 120 | 1.986% | 3.549% |

Each product can have one recorded recruitment date. With a seven-day warning horizon and seven-day cooldown, two alerts for the same product cannot both receive credit for that date. As a result, captured campaigns and matched alert-days coincide. At fixed capacity, recall and F1 both increase with that same numerator. The three endpoints should be interpreted together.

## What changed

The original Phase 2 queue combines two independently fitted neural networks with a daily boosted ranker. The new model learns three training states: an upcoming recruitment within seven days, an already-recorded recruitment, and remaining background. A 120-tree multiclass classifier uses the Phase 2 activity and graph fields plus 17 trajectory measurements from up to 84 days of reviews. It ranks by the impending-state score. The daily allocator alternates three nominations from this ordering with two from Phase 2 before enforcing the cooldown. Customers of the live API supply review times, ratings and identifiers used to build histories. Recruitment labels are training targets. They are excluded from model inputs.

A separate operational improvement uses confirmed cases to route investigations toward first recruitment. In the replay, 65 of Phase 2's 120 May alerts referred to products with a recruitment date more than a week in the past. The simulated registry makes a product available for exclusion on the eighth day after its recruitment record. Actual reporting delays and registry completeness are unknown. For live requests, the service uses only confirmations supplied by the caller, with an explicit availability date. The same eligibility window, budget, cooldown and metric denominators apply to each policy. A registry changes which candidates consume the five slots.

## Strength of evidence

The winter specification and code were frozen before reading its new discovery queues. The model design used later development data, making winter a retrospective test of transfer to another calendar period. The winter reviews-only gain was 1.27 percentage points of campaign capture rate. The paired 95% seven-day block interval was −0.88 to +3.50 points and includes zero. Holding registry access constant, winter captures rose from 11 to 13, while May captures fell from 24 to 20. This does not establish a consistently superior learned ranker.

The registry upgrade applied to the incumbent increased captures in all three first-campaign comparisons. March–April and May were exploratory. A simulated registry does not establish operational effectiveness until investigators can provide dated, sufficiently complete confirmations. Unmatched alerts are unverified. These experiments assess the first observed recruitment within this archive; repeat-campaign detection requires a different label set.

## Previous challengers

The original temporal path model tied Phase 2 at 14 captures on May. An independently trained aggregate-graph control captured 16. The subsequent 84-day rank fusion was selected before looking at the remaining complete forward outcome window. On May 31–June 5 it caught 2 of 64 campaigns in 30 alerts versus 3 for Phase 2. It had 1.786% recall and 2.817% F1 versus 2.679% and 4.225%. It also lost the November 2019 stress test, 8 versus 9 in 150 alerts. The three-state policies have no fresh June result. The dashboard retains the complete trajectory comparisons.

## Demonstration

Run `start-phase3.cmd` from the Phase 3 checkout. Open `http://127.0.0.1:8003/phase1/#phase3`. Select the winter validation and December 17. Product B07T97HC2R appears in the three-state queue; its recruitment follows on December 19. Reveal the following week. Switch to the registry comparison to compare the two models with the same case access. Switch to May to see where the simpler queue performed better. The saved-model replay recomputes all scores on the May 24 eligible catalog, then applies that policy's own alert history.

For a new batch, POST to `/phase1/phase3/discovery/score?policy=three_state`. Use up to 84 days of time-stamped reviews and prior alert dates. The catalog includes products active within 28 days. For registry policies, add a `confirmations` map keyed by product, each containing ISO `recruitment_day` and `available_on`. The service ignores confirmations unavailable by the forecast date and those within seven days of recruitment. The fitted checkpoint last trained on decision dates through May 14. Valid forecast dates begin May 22. The June 5 replay uses the separately saved trajectory challenger.

## Reproduction

From this checkout, install the pinned Phase 1 requirements and supply the original ZIP with SHA-256 `d8021fa8adb8664324eee2645d14a740e182ec778ef2be423f804a5fa4c5e7a8`. Run the following commands on CPU.

    python -m phase3.trajectory_experiment PATH_TO_ARCHIVE selection
    python -m phase3.trajectory_experiment PATH_TO_ARCHIVE fresh
    python -m phase3.trajectory_experiment PATH_TO_ARCHIVE historical
    python -m phase3.discovery_experiment PATH_TO_ARCHIVE development
    python -m phase3.discovery_experiment PATH_TO_ARCHIVE may
    python -m phase3.discovery_experiment PATH_TO_ARCHIVE winter
    python -m pytest tests -q

Every March–April and May incumbent queue is checked against the original Phase 2 predictions. The packaged discovery reports include every queue, fold, mature-label cutoff, confusion count and paired comparison. A second CPU run reproduced the winter report byte for byte. Its Windows SHA-256 is `168f6c3609bf2eaec56da2eabf80f4bade075dbf8ae30e11f559ced9c9c0dd51` with CRLF line endings. Local Git may normalize line endings on other platforms.

All 63 regression tests passed from the attached checkout. A real browser connected to the local HTTP service and exercised the dated winter queues, outcome reveal, registry comparison, study switch and saved-model scoring.
