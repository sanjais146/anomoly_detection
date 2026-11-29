# Phase 1 rolling forecast protocol

Recorded before running this comparison. The April development results from earlier releases are already known. May remains reserved for the approved later phase.

## Question

Does learning to order products within each daily review queue improve advance campaign capture over the existing review-volume ratio? The comparison also includes equal-weight volume/overlap rank fusion, the adjusted-overlap rule, the latest prior TGAT score, a pointwise logistic classifier and a refitted 32-iteration version of the existing boosted classifier.

## Design

* Decision blocks start March 16, March 23, March 30 and April 6, 2020. The first three blocks span seven days each. The final block ends April 17 to allow seven label days through April 24.
* Expanding training begins March 1 and ends eight days before each block starts. Every training label window ends before the first evaluation decision. Product IDs only establish histories. Labels encode recorded future recruitment and other rows remain unverified.
* Use the original nine as-of features and the 28-day candidate set. For linear models, log-transform nonnegative count, ratio and recency inputs, median-impute missing ratings using training observations, include rating availability, and standardize using training rows. Fit both linear controls with fixed L2 regularization, C=1. The pointwise classifier uses balanced class weights. The pairwise ranker compares each positive product-day with up to 32 uniformly sampled same-day background products. Sample with fixed seed 1409 and train balanced positive and reversed differences without an intercept.
* Use the original frozen five-slot budget, seven-day cooldown, deterministic tie-break and inclusive one-to-seven-day advance window. Maintain cooldown across refits for the continuous stream. For a secondary comparison with the previous release, restart cooldown at the April 6 boundary.
* Primary measurements are distinct full-period campaigns captured, total misses, issued alerts, and median lead among hits. Report the eligible campaign count and date-block results. A campaign with multiple opportunities counts once across the full stream. Block totals must not be added. Treat all results as exploratory developmental evidence.
* Preserve historical models and reports. The new comparator is selected for evaluation before running the protocol. Report it even if simpler scores win.
