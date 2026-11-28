"""Frozen TGAT stress test against a trained product-only comparator."""
import hashlib
import json
import random
from collections import Counter, defaultdict
from itertools import groupby

import numpy as np
import torch
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import average_precision_score

from phase1.experiment import RESULTS, masks, prepare
from phase1.history import Index, read_events
from phase1.model import IndexedTGAT, score
from phase1.prepare import ROOT


def matched_pairs(events):
    """Only retain pairs with matching log2 degree and elapsed-day buckets."""
    rng = random.Random(1409)
    counts, latest, prior = Counter(), {}, defaultdict(set)
    for day, group in groupby(events, key=lambda row: row[0]):
        batch = list(group)
        pools = defaultdict(list)
        group_for = {}
        for product in sorted(counts):
            key = counts[product].bit_length(), (day - latest[product]).bit_length()
            group_for[product] = key
            pools[key].append(product)
        today = defaultdict(set)
        for _, user, product, _ in batch:
            today[user].add(product)
        for _, user, product, _ in batch:
            if product in group_for:
                excluded = prior[user] | today[user]
                eligible = [p for p in pools[group_for[product]] if p not in excluded]
                if eligible:
                    yield day, user, product, rng.choice(eligible)
        for _, user, product, _ in batch:
            counts[product] += 1
            latest[product] = day
            prior[user].add(product)


def paired_interval(labels, first, second, days, origin):
    blocks = (days - origin) // 7
    groups = [np.flatnonzero(blocks == b) for b in np.unique(blocks)]
    if len(groups) < 8:
        return {"weeks": len(groups), "interval": None}
    rng = np.random.default_rng(2881)
    differences = []
    for _ in range(500):
        idx = np.concatenate([groups[i] for i in rng.integers(len(groups), size=len(groups))])
        differences.append(average_precision_score(labels[idx], first[idx]) -
                           average_precision_score(labels[idx], second[idx]))
    return {"weeks": len(groups), "interval": np.quantile(differences, [.025,.975]).tolist()}


def audit(name):
    path = ROOT / "data/phase1" / (name + ".csv")
    events = read_events(path)
    index = Index(events)
    benchmark = json.loads((RESULTS / (name + ".json")).read_text())
    checkpoint = torch.load(RESULTS / (name + ".pt"), weights_only=True)
    assert hashlib.sha256(path.read_bytes()).hexdigest() == checkpoint["sha256"]
    bounds = benchmark["day_boundaries"]
    keys, features = prepare(events, index, "uniform")
    train, _, _ = masks(keys, bounds)
    labels = np.arange(len(features)) % 2
    product_model = HistGradientBoostingClassifier(max_iter=80, max_leaf_nodes=15, random_state=13)
    product_model.fit(features[train, 1, 0, :16].numpy(), labels[train])
    del features
    model = IndexedTGAT(16,16)
    model.load_state_dict(checkpoint["state"])
    rows = [r for r in matched_pairs(events) if r[0] >= bounds[1]]
    x = torch.from_numpy(np.stack([index.tensor(d,u,item) for d,u,p,n in rows for item in (p,n)]))
    y = np.arange(len(x)) % 2
    scores = score(model.eval(), x)
    product_scores = product_model.predict_proba(x[:,1,0,:16].numpy())[:,1]
    recency = x[:,1,0,2].numpy()
    cold = x.clone()
    # Match History.features for a genuinely unseen reviewer and mask all neighbors.
    cold[:,0,:,:16] = 0
    cold[:,0,0,0] = 1
    cold[:,0,:,16] = -1
    removed = score(model, cold)
    days = np.repeat([r[0] for r in rows], 2)
    metrics = {}
    for key, mask in {"all": np.ones(len(x), bool), "returning_reviewer": x[:,0,0,1].numpy()>0}.items():
        metrics[key] = {"review_pairs":int(mask.sum()//2)}
        if mask.any():
            for label, values in [("tgat",scores),("product_only",product_scores),("recency",recency),("masked_reviewer",removed)]:
                metrics[key][label] = float(average_precision_score(y[mask],values[mask]))
    return {"cohort":name,"known_product_test_reviews":benchmark["counts"]["test"]["eligible_pairs"],
            "eligible_pairs":len(rows),"metrics":metrics,
            "tgat_minus_product_only_ap":paired_interval(y,scores,product_scores,days,bounds[1]),
            "candidate_sha256":hashlib.sha256(json.dumps(rows,separators=(",",":")).encode()).hexdigest()}


if __name__ == "__main__":
    torch.set_num_threads(1)
    data = [audit(name) for name in ("electronics","february")]
    (ROOT / "frontend/phase1/stress-test.json").write_text(json.dumps(data, indent=2)+"\n")
    print(json.dumps(data, indent=2))
