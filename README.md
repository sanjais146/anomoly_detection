# Phase 1 review · Detecting recruitment in Amazon product reviews

The Phase 1 product benchmark asks whether a product's review activity identifies a first documented recruitment post in the 28 days ending on the decision date. It compares 11 methods on 452 validation products, 42 of which have a matching record. An unmatched alert means the archive has no matching record in that window.

## Start the review

On Windows run **[start-product-phase1.cmd](start-product-phase1.cmd)** in this checkout. Wait for Uvicorn to report startup, then open the [Phase 1 dashboard](http://127.0.0.1:8011/product-benchmark). Keep the terminal open for live scoring. A fresh environment needs Python 3.14 and the packages in `requirements-phase1.txt`. To run without the Windows launcher, use `python -m uvicorn phase1.api:app --host 127.0.0.1 --port 8011` from this directory.

The [offline dashboard](reports/product_phase1/coordination-review.html) includes saved scores, model comparisons and case evidence. Live uploads and replay require the server. The [review PDF](reports/product_phase1/Phase-1-Product-Review.pdf) and [experimental report](reports/product_phase1/COMPLETION.md) document the study.

## Five-minute walkthrough

1. Open **Model overview**. Choose **Additive · coordination** and **Highest calibration F1**. Of 36 flags, 13 matched recorded recruitment. The model missed 29 of 42 recorded cases, giving 33.33% F1. The original product tree reached 25.55%. The paired uncertainty interval for the difference includes zero.
2. Open **Investigation capacity**. Switch between 27 and 232 total investigation slots to see how many recorded cases each ranking catches at equal workload.
3. Open **Decision evidence** with the same model and rule. Select **B07L4L5KQH** (detected) and then **B019M576XW** (missed). For each, compare its score with the threshold before revealing its recorded outcome.
4. Open **Live scoring** and run the packaged case to recompute predictions from dated reviews. This panel reports the weighted CatBoost score. It uses a different model from the additive case walkthrough.

## Investigating one reviewer

Use the running [Reviewer lookup](http://127.0.0.1:8011/#reviewer). Paste a full Electronics reviewer ID, choose an example, or select a reviewer in **Review explorer**. The online **Review Q&A** search also accepts these IDs. A bookmark keeps the selected reviewer and product.

| Question | Demonstration |
| --- | --- |
| Why did one reviewer receive different decisions? | Open [A3P9WO6BXBSM54](http://127.0.0.1:8011/#reviewer?id=A3P9WO6BXBSM54). Select each point to compare 0.8889 and 0.0313 with the 0.4214 threshold. Expand **What changed the score?** and use **Replay score** to reproduce the decision. |
| Who reviewed the same products? | Choose [A2HDTOF8222KN3](http://127.0.0.1:8011/#reviewer?id=A2HDTOF8222KN3). Select a connected reviewer for the two sets of dates. Choose **Before selected review** to remove later and same-day links, keeping the selected interaction in view. |
| Why is a score missing? | Choose [A3E7PG9CHDBICA](http://127.0.0.1:8011/#reviewer?id=A3E7PG9CHDBICA). One product had no earlier reviews. All three interactions occurred on the same day, so none could use the other two as history. |

The local Electronics sample contains 20,000 reviews from 19,236 reviewers. Only 554 reviewers have multiple reviews here. The lookup covers the available sample, not a reviewer's entire Amazon account. TGAT scores individual interactions. Shared products alone cannot establish coordinated fraud. Aliases like R1 in the product benchmark are local to a product case and cannot be used as Electronics reviewer IDs.

## Answering examiner questions

Open [Review Q&A](http://127.0.0.1:8011/product-benchmark#questions) and choose **Present**. Press `/` to search the nine topics and `Esc` to exit presentation mode. This local search uses keywords and validation product IDs. The offline dashboard contains the same product evidence. Reviewer lookup and live replay need the local server.

| Examiner question | Show this |
|---|---|
| How does the algorithm work? | Choose **Pipeline**. Select each step from feature extraction through calibration and validation. |
| Why did this product trigger an alert? | Enter **B00003008E** with History tree and the high-recall rule. Select the feature bars to inspect the counts behind the score. |
| Can you show a real reviewer connection? | Open [the graph for B083DL9WTK](http://127.0.0.1:8011/product-benchmark#questions?topic=graph&model=expanded_graph&product=B083DL9WTK). Select R3 or a partner product to see the review dates. |
| What improved over TGAT? | Choose **TGAT comparison**. Compare precision and recall, then check how many cases each method finds with identical investigation budgets. |
| Why is precision low? | Choose **Metrics** and select precision. Switch to recall, F1 or accuracy to see each calculation. |
| Can you show a mistake? | Type **false negative**. Inspect a missed case, compare its score with the cutoff and reveal the record. |
| What if we change the threshold? | Choose **Threshold**. Move the slider and reset it. The simulation cannot overwrite the calibrated results. |
| What if the team has fewer slots? | Choose **Capacity**. Compare 27 and 232 total slots across the two validation dates. |
| Did the model use future reviews? | Choose **Data leakage**. Select the dated windows, then explain the separate training, calibration, validation and reserved products. |

## Get the standalone Phase 1 release

```powershell
git clone --single-branch --branch phase-1-baseline https://github.com/sanjais146/anomoly_detection.git phase1-review
cd phase1-review
.\start-product-phase1.cmd
```

The [project review and viva guide](reports/product_phase1/Phase-1-Project-Review-and-Viva.pdf) includes a five-minute demonstration. The reviewed source checkpoint is `c5f13eb`. This release keeps the product models, dashboard, reviewer lookup, interaction replay and early campaign experiments together on the original Phase 1 history. It excludes later-stage forecasting and discovery modules. The product scoring service defines its own review input schema.

The historical interaction study scores an Amazon reviewer–product link using earlier review history. The upstream application and its historical metrics are preserved at commit `fdac653`. The Phase 1 dashboard also exposes the upstream application at `/legacy` when using the combined entry point.

## Earlier interaction and campaign review

Both Phase 1 Windows launchers open the same service on port 8011. Its sidebar includes the original watchlist, campaign benchmark, and TGAT research tools. The following commands are for the separate combined application.

Start the combined app from this checkout with `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`. Open [Rolling evaluation](http://127.0.0.1:8000/phase1/#rolling-forecast). Select April 9 and product B083BC2VWW to inspect the fitted rank margin and reveal the April 14 recruitment post. Compare models over all 33 forecast dates or inspect an individual weekly refit. For an offline consistency check, run `python -m phase1.verify_rolling`.

The [Phase 1 completion record](reports/phase1/COMPLETION.md) links the original audit, literature survey, results and next-phase proposal. The [rolling forecast report](reports/phase1/ROLLING_EVALUATION.md) covers new training, comparative results, uncertainty, limitations and reproduction.

## Seven-day early warning

Open the [historical watchlist](http://127.0.0.1:8000/phase1/#early-warning), select a prediction date, inspect model sensitivity or compare detector queues, then reveal the next seven days. The [training and evaluation report](reports/phase1/EARLY_WARNING.md) documents the fitted model, development split and baseline results.

## Campaign investigation demo

Run `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000` and open [Investigation queue](http://127.0.0.1:8000/phase1/#campaigns). Select an alert to inspect dated reviewer links and the score after removing one reviewer. See the [campaign benchmark](reports/phase1/CAMPAIGNS.md) for measured results and regeneration instructions.

## Academic demonstration

From the repository root, use a Python environment with the tested packages. The recorded environment is Windows x64, Python 3.14.7, CPU. The event streams, seed-13 checkpoint and measured results are included. No external data download or tunnel is required for local replay.

```sh
python -m pip install -r requirements-phase1.txt
python -m uvicorn phase1.api:app --host 127.0.0.1 --port 8000
```

1. Open the standalone service at http://127.0.0.1:8000/ and select **Investigation queue**. Choose March 1 and product B07M6R3CPB. Inspect its shared reviewers and remove the strongest contributor. Open **Campaign benchmark** and change Daily alert slots to compare campaign capture across investigator capacities. Inspect the reasons the five-slot queue missed campaigns.
2. In **Score interaction**, load an example and score it. Change the product ID to an unseen value to demonstrate abstention.
3. In **TGAT evaluation**, switch the candidate policy and cohort. Compare the change in average precision with the product-matched stress test.
4. Use the [final Phase 1 review](reports/phase1/COMPLETION.md) for limitations, measured results and the Phase 2 proposal.

## Reproduce the experiments

```sh
python -m src.train_amazon_tgat
python -m phase1.experiment february
python -m phase1.stress_test
python -m pytest tests -q
```

The first two commands train three seeds per cohort and write results to `reports/phase1/`. The stress test scores fixed checkpoints and writes its dashboard artifact. The final command runs the test suite. Re-running the experiments overwrites the derived reports and fitted phase checkpoints. The upstream checkpoint stays in `models/`. For the combined FastAPI service use `python -m uvicorn app.main:app`; its root opens the Phase 1 demo. The Colab notebook can check out the supplied Git bundle using the Files panel.

### Rebuild the two data inputs

Download the [McAuley Electronics raw gzip](https://snap.stanford.edu/data/amazon/productGraph/categoryFiles/reviews_Electronics.json.gz) and the March 2026 CSV ZIP from the [Amazon campaign data release](https://bretthollenbeck.com/fake-reviews-data/). Run:

```sh
python -m phase1.prepare reviews_Electronics.json.gz --campaign public_reviews_dataset_cleaned.csv_.zip
python -m phase1.campaign_census public_reviews_dataset_cleaned.csv_.zip
```

Preparation checks the SHA-256 of the first 20,000 raw Electronics lines and the full campaign ZIP. It writes four columns per event and sorts by UTC day and IDs. The second cohort comprises all reviews dated February 2020 in the cleaned release. It starts with an empty history. Campaign evidence is used by the separate descriptive census and product campaign benchmark. The original dashboard JSON is excluded from both experiments.

### Restore the earlier interaction and campaign checkpoint

```sh
git clone -b phase-1-baseline phase1-review.bundle review
cd review
git checkout v0.3.10-phase1-review
```

If Git LFS attempts network access for the historical IEEE-CIS CatBoost weights, set `GIT_LFS_SKIP_SMUDGE=1` before cloning. The Phase 1 experiment and its Amazon checkpoint do not depend on those weights.
