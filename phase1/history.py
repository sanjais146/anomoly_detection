import bisect
import csv
import math
import random
from collections import defaultdict
from itertools import groupby
import numpy as np

K = 8

def read_events(path):
    with open(path, newline="", encoding="utf8") as f:
        return sorted((int(r["day"]), r["reviewer"], r["product"], float(r["rating"])) for r in csv.DictReader(f))

class History:
    def __init__(self):
        self.times = []
        self.rows = []

    def prefix(self, day):
        return bisect.bisect_left(self.times, day)

    def features(self, day):
        n = self.prefix(day)
        x = np.zeros(16, dtype=np.float32)
        x[0] = 1
        if n:
            x[1:5] = (math.log1p(n), math.log1p(day-self.times[n-1]), math.log1p(day-self.times[0]), 1)
            for i, w in enumerate((1, 7, 30, 90, 365), 5):
                x[i] = math.log1p(n - bisect.bisect_left(self.times, day-w, 0, n))
            recent = self.rows[max(0,n-K):n]
            for _, rating in recent:
                x[9+int(rating)] += 1 / len(recent)
            x[15] = len(recent)/K
        return x

EMPTY = History()

class Index:
    def __init__(self, events):
        self.users = defaultdict(History)
        self.products = defaultdict(History)
        for day,u,p,r in sorted(events):
            for hist,other in ((self.users[u],p),(self.products[p],u)):
                hist.times.append(day)
                hist.rows.append((other,r))

    def tensor(self, day, u, p):
        # Each side has one target row followed by up to K neighbors.
        x = np.zeros((2,K+1,17), dtype=np.float32)
        x[:,:,16] = -1
        for side, entity, own, opposite in ((0,u,self.users,self.products),(1,p,self.products,self.users)):
            h = own.get(entity, EMPTY)
            n = h.prefix(day)
            x[side,0,:16] = h.features(day)
            for j,i in enumerate(range(max(0,n-K),n),1):
                other,_ = h.rows[i]
                stamp = h.times[i]
                x[side,j,:16] = opposite[other].features(stamp)
                x[side,j,16] = day-stamp
        return x

def pairs(events, policy):
    """Exact candidate pools by prior degree. Held-out labels only identify positives."""
    rng = random.Random(1409)
    counts = defaultdict(int)
    seen = defaultdict(set)
    for day, group in groupby(events, key=lambda e:e[0]):
        batch = list(group)
        catalog = sorted(counts)
        buckets = defaultdict(list)
        for p in catalog:
            buckets[counts[p].bit_length()].append(p)
        simultaneous = defaultdict(set)
        for _,u,p,_ in batch:
            simultaneous[u].add(p)
        for _,u,p,_ in batch:
            if p not in counts:
                continue
            exclude = seen.get(u,set()) | simultaneous[u]
            pools = [catalog] if policy=="uniform" else [buckets[b] for b in sorted(buckets,key=lambda b:(abs(b-counts[p].bit_length()),b))]
            for pool in pools:
                # Uniform conditional sampling with bounded fallback.
                neg = next((v for v in (rng.choice(pool) for _ in range(8)) if v not in exclude),None)
                if neg is None:
                    eligible = [v for v in pool if v not in exclude]
                    if eligible:
                        neg = rng.choice(eligible)
                if neg is not None:
                    yield day,u,p,neg
                    break
        for _,u,p,_ in batch:
            counts[p]+=1
            seen[u].add(p)
