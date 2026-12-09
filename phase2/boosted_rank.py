"""Train daily product preferences using only matured campaign observations."""
from collections import Counter

import numpy as np
from catboost import CatBoostRanker, Pool


def training_pairs(data, dates, labels):
    rng = np.random.default_rng(13)
    positives = []
    offset = 0
    for day in dates:
        products, rows = data[day]
        mask = labels[offset:offset+len(products)]
        positive = np.flatnonzero(mask)
        background = np.flatnonzero(~mask)
        # Input column 2 is log(1 + smoothed volume ratio).
        ordered = background[np.argsort(-rows[background, 2], kind="stable")]
        hard = ordered[:16]
        for i in positive:
            count = min(32-len(hard), len(ordered)-len(hard))
            sampled = rng.choice(ordered[len(hard):],size=count,replace=False)
            negatives = np.concatenate((hard,sampled))
            if len(negatives):
                positives.append((products[i], offset+i, negatives+offset))
        offset += len(products)
    if offset != len(labels) or not positives:
        raise ValueError("Expected aligned days with at least one within-day preference")
    frequencies = Counter(p for p,_,_ in positives)
    pairs, weights = [], []
    for product, winner, losers in positives:
        pairs.extend((winner,loser) for loser in losers)
        weights.extend([1/(frequencies[product]*len(losers))]*len(losers))
    weights = np.asarray(weights)
    return pairs,weights/weights.mean()


def fit_ranker(data, dates, raw, labels):
    pairs,weights = training_pairs(data,dates,labels)
    groups = np.repeat(list(dates), [len(data[d][0]) for d in dates])
    pool = Pool(raw,label=labels.astype(int),group_id=groups,pairs=pairs,pairs_weight=weights)
    model = CatBoostRanker(loss_function="PairLogit", iterations=80, depth=4,
                           learning_rate=.05, random_seed=13, thread_count=1,
                           allow_writing_files=False, verbose=False)
    return model.fit(pool)
