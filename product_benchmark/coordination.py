"""Product activity and shared-reviewer baselines with a fixed training-only reference catalog."""
from collections import Counter, defaultdict
from datetime import date
import math

import numpy as np
from sklearn.metrics import precision_recall_curve

from product_benchmark.baseline import FIELDS, inputs
from product_benchmark.history import EXTRA, historical_inputs

NETWORK = ("shared_reviewers", "shared_fraction", "distinct_partners", "max_shared_support",
           "multi_reviewer_partners", "close_path_share", "max_adjusted_support")
ACTIVITY = FIELDS + EXTRA
ALL_FIELDS = ACTIVITY + NETWORK
VARIANTS = ("single_activity","expanded_activity","expanded_graph","hard_graph")


def reference_links(end, events, reference):
    links = defaultdict(dict)
    for d,user,p,_ in events:
        if end-28 < d <= end and p in reference:
            others = links[user]
            others[p] = max(d,others.get(p,d))
    return links


def product_inputs(end, product, rows, links):
    history = [r for r in rows if r[2]==product and end-112 < r[0] <= end]
    day = date.fromordinal(end)
    base = inputs(day,[(date.fromordinal(d),u,r) for d,u,_,r in history])
    if base is None:
        return None
    latest = {}
    for d,u,_,_ in history:
        if end-28 < d:
            latest[u] = max(d,latest.get(u,d))
    support = Counter()
    adjusted = Counter()
    repeats = close = paths = 0
    for user,stamp in latest.items():
        partners = links.get(user,{})
        degree = len(partners)-int(product in partners)
        if degree:
            repeats += 1
            paths += degree
            for p,other_stamp in partners.items():
                if p!=product:
                    support[p] += 1
                    adjusted[p] += 1/degree
                    close += abs(stamp-other_stamp)<=3
    network = [repeats,repeats/len(latest),len(support),max(support.values(),default=0),
               sum(n>=2 for n in support.values()),close/max(1,paths),max(adjusted.values(),default=0)]
    return base + historical_inputs(end,history) + network


def recall_threshold(labels,scores):
    precision,recall,cuts = precision_recall_curve(labels,scores)
    idx = max((i for i in range(len(cuts)) if recall[i]>=.8),
              key=lambda i:(precision[i],recall[i],cuts[i]))
    return float(cuts[idx])


def fixed_slots(products,dates,scores,budget):
    counts = Counter(dates)
    if budget < 0 or budget > len(products):
        raise ValueError("Budget outside eligible population")
    quotas = {d:budget*n//len(products) for d,n in counts.items()}
    remainder = budget-sum(quotas.values())
    priority = sorted(counts,key=lambda d:(-(budget*counts[d]%len(products)),d))
    for d in priority[:remainder]:
        quotas[d]+=1
    selected = np.zeros(len(products),dtype=bool)
    for d in quotas:
        order = sorted((i for i,stamp in enumerate(dates) if stamp==d),
                       key=lambda i:(-scores[i],products[i]))
        selected[order[:quotas[d]]] = True
    return selected


def training_weights(rows,hard):
    frequencies = Counter(r.product for r in rows)
    def bucket(r):
        return r.end,math.floor(math.log2(r.features[0])),round(2*r.features[7])
    bins = {bucket(r) for r in rows if r.label}
    weights = [((2 if hard and not r.label and bucket(r) in bins else 1)/frequencies[r.product])
               for r in rows]
    return np.array(weights)/np.mean(weights)
