"""Post-fit visual evidence. No label, fitting or threshold selection is used here."""
from collections import defaultdict
from datetime import date
import hashlib
import json
from math import comb

import numpy as np

from product_benchmark.baseline import FIELDS
from product_benchmark.coordination import ALL_FIELDS, NETWORK, reference_links
from product_benchmark.history import EXTRA
from product_benchmark.lifecycle import LIFETIME


GROUPS = {
    "Recent activity": FIELDS[:7]+FIELDS[10:],
    "Recent ratings": FIELDS[7:10],
    "History and changes": EXTRA,
    "Reviewer overlap": NETWORK,
    "Lifetime history": LIFETIME,
}
ORDER = ALL_FIELDS + LIFETIME


def report_id(report):
    raw = json.dumps(report,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    return hashlib.sha256(raw).hexdigest()


def explain(model, x, background, expected):
    """Exact Shapley sum over all subsets of the feature groups, on the score scale."""
    fields = ORDER[:x.shape[1]]
    groups = {k:[fields.index(f) for f in v] for k,v in GROUPS.items() if set(v)<=set(fields)}
    if sorted(i for indices in groups.values() for i in indices)!=list(range(len(fields))):
        raise ValueError("Feature groups do not partition the scoring inputs")
    n = len(groups)
    values = np.empty((1<<n,len(x)))
    values[0] = model.predict_proba(background)[:,1].mean()
    values[-1] = model.predict_proba(x)[:,1]
    np.testing.assert_allclose(values[-1],expected,rtol=0,atol=1e-10)
    # Average over the same training rows for every subset and every product.
    for mask in range(1,(1<<n)-1):
        use = np.zeros(x.shape[1],dtype=bool)
        for j,indices in enumerate(groups.values()):
            if mask & (1<<j):
                use[indices] = True
        rows = np.where(use,x[:,None,:],background[None,:,:])
        v = model.predict_proba(rows.reshape(-1,len(fields)))[:,1]
        values[mask] = v.reshape(len(x),len(background)).mean(axis=1)
    effects = np.zeros((len(x),n))
    for j in range(n):
        for mask in range(1<<n):
            if not mask & (1<<j):
                weight = 1/(n*comb(n-1,mask.bit_count()))
                effects[:,j] += weight*(values[mask | (1<<j)]-values[mask])
    np.testing.assert_allclose(values[0]+effects.sum(axis=1),expected,rtol=0,atol=1e-10)
    return dict(base=round(float(values[0,0]),9),groups=list(groups),effects=effects.round(9).tolist())


def review_paths(cases, events, reference):
    """Only retain dated, observed two-hop paths, with reviewer aliases local to a case."""
    graphs = {}
    for cutoff in sorted({c["cutoff"] for c in cases}):
        end = date.fromisoformat(cutoff).toordinal()
        links = reference_links(end,(e for p in sorted(reference) for e in events[p]),reference)
        for c in cases:
            if c["cutoff"]!=cutoff:
                continue
            product = c["product"]
            latest = {}
            for d,user,_,_ in events[product]:
                if end-28<d<=end and user in links:
                    latest[user] = max(d,latest.get(user,d))
            paths = []
            support = defaultdict(set)
            for i,user in enumerate(sorted(latest),1):
                for partner,d in sorted(links[user].items()):
                    if partner!=product:
                        support[partner].add(i)
                        paths.append([i,partner,end-latest[user],end-d])
            f = c["features"]
            actual = (len({row[0] for row in paths}),len(support),max(map(len,support.values()),default=0))
            if actual!=(f["shared_reviewers"],f["distinct_partners"],f["max_shared_support"]):
                raise ValueError(f"Review paths disagree with saved inputs for {product}")
            if paths:
                graphs[product] = paths
    return graphs


def build_evidence(report, groups, events, models, widths):
    cases = report["cases"]
    inputs = np.array([[c["features"][f] for f in ORDER] for c in cases])
    training = sorted(groups["train"],key=lambda r:r.product)
    reference = {r.product for r in training}
    if len(reference)!=len(training) or not reference.isdisjoint(c["product"] for c in cases):
        raise ValueError("Expected distinct training products separate from validation")
    ids = np.random.default_rng(13).choice(len(training),size=32,replace=False)
    background = np.array([training[i].features for i in ids])
    explanations = {}
    for name,model in models.items():
        width = widths[name] if name in widths else model.n_features_in_
        expected = [c["scores"][name] for c in cases]
        explanations[name] = explain(model,inputs[:,:width],background[:,:width],expected)
    return dict(report_id=report_id(report),background=[training[i].product for i in ids],
                explanations=explanations,paths=review_paths(cases,events,reference))
