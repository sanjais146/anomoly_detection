"""Bounded temporal reviewer-product path encoder for daily campaign forecasts."""
from collections import Counter, defaultdict

import numpy as np
import torch
from torch import nn

from phase1.campaign import Window
from phase2.experiment import ACTIVITY, daily_inputs

CAP = 12
VARIANTS = ("paths", "activity", "summaries", "without_time", "without_degree")


def features(day, events):
    rows = sorted(row for row in events if day - 28 < row[0] <= day)
    products, fields = daily_inputs(day, rows)
    graph = Window(rows)
    paths = np.zeros((len(products), CAP, 4), dtype=np.float32)
    valid = np.zeros((len(products), CAP), dtype=bool)
    counts = Counter(row[2] for row in rows)
    for i, product in enumerate(products):
        partners = defaultdict(list)
        for user, stamp in graph.by_product[product].items():
            neighbors = graph.by_user[user]
            for partner, other_stamp in neighbors.items():
                if partner != product:
                    partners[partner].append((abs(stamp-other_stamp), day-stamp, len(neighbors)))
        candidates = sorted((-len(edges), gap, age, degree, partner)
                            for partner, edges in partners.items() for gap, age, degree in edges)
        for j, (negative_support, gap, age, degree, _) in enumerate(candidates[:CAP]):
            paths[i, j] = (gap / 27, age / 27, np.log1p(degree), np.log1p(-negative_support))
            valid[i, j] = True
    return products, fields, paths, valid, np.array([counts[p] for p in products])


class PathRanker(nn.Module):
    def __init__(self, variant):
        super().__init__()
        if variant not in VARIANTS:
            raise ValueError(variant)
        self.variant = variant
        self.use_paths = variant in ("paths", "without_time", "without_degree")
        width = 14 if variant == "summaries" else len(ACTIVITY)
        if self.use_paths:
            self.message = nn.Sequential(nn.Linear(4, 8), nn.ReLU())
            self.attention = nn.Linear(8, 1)
            width += 8
        self.head = nn.Sequential(nn.Linear(width, 12), nn.ReLU(), nn.Linear(12, 1))

    def forward(self, fields, paths, valid):
        x = fields if self.variant == "summaries" else fields[:, :len(ACTIVITY)]
        if self.use_paths:
            inputs = paths
            if self.variant in ("without_time", "without_degree"):
                inputs = paths.clone()
                if self.variant == "without_time":
                    inputs[:, :, :2] = 0
                else:
                    inputs[:, :, 2] = 0
            messages = self.message(inputs)
            logits = self.attention(messages).squeeze(-1).masked_fill(~valid, -1e9)
            weights = logits.softmax(-1) * valid
            pooled = (weights.unsqueeze(-1) * messages).sum(1)
            x = torch.cat((x, pooled), dim=1)
        return self.head(x).flatten()


def train(variant, fields, paths, valid, labels):
    torch.manual_seed(13)
    model = PathRanker(variant)
    optimizer = torch.optim.Adam(model.parameters(), lr=.003)
    criterion = nn.BCEWithLogitsLoss(pos_weight=(len(labels)-labels.sum())/labels.sum())
    for _ in range(6):
        for idx in torch.randperm(len(labels)).split(1024):
            optimizer.zero_grad()
            criterion(model(fields[idx], paths[idx], valid[idx]), labels[idx]).backward()
            optimizer.step()
    return model.eval()

