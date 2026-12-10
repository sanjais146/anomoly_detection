# E-commerce anomaly detection · Phase 3

Run `start-phase3.cmd` and open [Phase 3 campaign discovery](http://127.0.0.1:8003/phase1/#phase3). Compare investigation queues at five alerts per day, reveal subsequent recruitment records, and run the saved model. The [fixed-budget experimental report](reports/phase3/FIRST-CAMPAIGN-RESULTS.md) explains the winter result, the May comparison, and the optional case registry.

Run **start-phase2.cmd** on Windows and open http://127.0.0.1:8002/phase2/ to score a JSON batch with the saved two-branch network. The page links to the historical evaluation and Phase 1 dashboard.

Phase 2: open the [campaign forecast demonstration](reports/phase2/review.html) locally or read the [experiment and reproduction guide](reports/phase2/README.md).

This version scores an Amazon reviewer–product link using earlier review history. Use the tagged Phase 1 release for review. The upstream application and its historical metrics are preserved at `baseline/upstream-fdac653`. The Phase 1 dashboard also exposes the upstream application at `/legacy` when using the combined entry point.

## Phase 1 review

On Windows, run `start-phase1.cmd` from this checkout and keep its terminal open during the demo. The launcher sets its own working directory and looks for an environment that can import the app. On other platforms use the Uvicorn command below.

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

### Restore the Git checkpoint

```sh
git clone -b phase-1-baseline phase1-review.bundle review
cd review
git checkout v0.3.10-phase1-review
```

If Git LFS attempts network access for the historical IEEE-CIS CatBoost weights, set `GIT_LFS_SKIP_SMUDGE=1` before cloning. The Phase 1 experiment and its Amazon checkpoint do not depend on those weights.
