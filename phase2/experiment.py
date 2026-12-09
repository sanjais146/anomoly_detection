"""Two-branch product-day forecast. Run as python -m phase2.experiment ARCHIVE."""
import argparse
from collections import defaultdict
import json
from pathlib import Path

import numpy as np
import torch
from torch import nn

from phase2.capacity import CapacityReplay
from phase2.consensus import consensus_orders, nominate, eligible_nominations
import joblib
from phase2.local_density import LocalDensity
from phase2.decision_metrics import SCHEDULES, choose_schedule, classification
from phase2.boosted_rank import fit_ranker
from phase1.campaign import START, Window, iso, read_archive
from phase1.early_warning import snapshot, lead, metrics, order_products
from phase1.forecast_api import candidate_index
from phase1.prepare import ROOT
from phase1.rolling_forecast import BLOCKS, allocate
from phase1.rolling_uncertainty import summarize

OUT = ROOT / "reports/phase2"
ACTIVITY = ("week_reviews", "previous_week_reviews", "volume_ratio", "mean_stars",
            "five_star_share", "recency", "distinct_reviewers", "rating_available")
GRAPH = ("raw_overlap", "adjusted_overlap", "cross_product_reviewer_fraction",
         "distinct_partners", "mean_other_products", "close_link_fraction")
VARIANTS = {"two_branch": ("activity", "graph"), "activity_only": ("activity",),
            "graph_only": ("graph",)}


def daily_inputs(day, events):
    rows = [r for r in events if day - 28 < r[0] <= day]
    products, x, _ = snapshot(day, rows)
    graph = Window(rows)
    extra = []
    for product in products:
        users = graph.by_product[product]
        partners = set()
        cross_users = paths = close = 0
        for user, stamp in users.items():
            others = graph.by_user[user]
            cross_users += len(others) > 1
            paths += len(others) - 1
            for partner, other_stamp in others.items():
                if partner != product:
                    partners.add(partner)
                    close += abs(stamp - other_stamp) <= 3
        extra.append((cross_users / len(users), len(partners), paths / len(users),
                      close / max(1, paths)))
    activity = np.column_stack((x[:, :7], np.isfinite(x[:, 3])))
    activity[:, [0, 1, 2, 5, 6]] = np.log1p(activity[:, [0, 1, 2, 5, 6]])
    network = np.column_stack((x[:, 7:9], extra))
    network[:, [0, 1, 3, 4]] = np.log1p(network[:, [0, 1, 3, 4]])
    return products, np.column_stack((activity, network)).astype("float32")


class Ranker(nn.Module):
    def __init__(self, branches):
        super().__init__()
        widths = {"activity": len(ACTIVITY), "graph": len(GRAPH)}
        self.encoders = nn.ModuleDict({
            name: nn.Sequential(nn.Linear(widths[name], 12), nn.ReLU(), nn.Linear(12, 1))
            for name in branches
        })

    def components(self, x):
        views = {"activity": x[:, :len(ACTIVITY)], "graph": x[:, len(ACTIVITY):]}
        return {name: layer(views[name]).flatten() for name, layer in self.encoders.items()}

    def forward(self, x):
        return sum(self.components(x).values())


def fit(x, y, branches):
    torch.manual_seed(13)
    model = Ranker(branches)
    optimizer = torch.optim.Adam(model.parameters(), lr=.003)
    loss = nn.BCEWithLogitsLoss(pos_weight=(len(y) - y.sum()) / y.sum())
    for _ in range(6):
        for idx in torch.randperm(len(y)).split(1024):
            optimizer.zero_grad()
            loss(model(x[idx]), y[idx]).backward()
            optimizer.step()
    return model.eval()


def run(archive):
    columns, reference = candidate_index()
    events, posts = read_archive(archive)
    daily_events = defaultdict(list)
    for event in events:
        daily_events[event[0]].append(event)
    days = range(START, BLOCKS[-1][-1] + 1)
    data = {d: daily_inputs(d, [row for k in range(d-27, d+1) for row in daily_events[k]])
            for d in days}
    last = {name: {} for name in (*VARIANTS, "muted_graph", "reciprocal", "interleaved", "daily_tree", *SCHEDULES, "adaptive_cycle", "density", "density_cycle", "eligible_cycle")}
    alerts = defaultdict(list)
    capacity = CapacityReplay()
    records, folds = [], []
    for block in BLOCKS:
        training = range(START, block[0]-7)
        raw = np.concatenate([data[d][1] for d in training])
        median = np.nanmedian(raw, axis=0)
        filled = np.where(np.isfinite(raw), raw, median)
        mean, scale = filled.mean(axis=0, dtype=np.float64), filled.std(axis=0, dtype=np.float64)
        scale[scale == 0] = 1
        def transform(values):
            clean = np.where(np.isfinite(values), values, median)
            return torch.from_numpy(((clean-mean)/scale).astype("float32"))
        known = {p: stamp for p, stamp in posts.items() if stamp < block[0]}
        schedule, matured_hits = choose_schedule(block[0],alerts,known)
        y = torch.tensor([bool(lead(d,p,known)) for d in training for p in data[d][0]],
                         dtype=torch.float32)
        ranker = fit_ranker(data,training,raw,y.numpy().astype(bool))
        x = transform(raw)
        density = LocalDensity(x.numpy(),y.numpy().astype(bool))
        models = {name: fit(x, y, branches) for name, branches in VARIANTS.items()}
        folds.append(dict(first=iso(block[0]), last=iso(block[-1]), trained_through=iso(training[-1]),
                          rows=len(y), positives=int(y.sum())))
        folds[-1].update(schedule=schedule, matured_schedule_hits=matured_hits)
        for d in block:
            index = len(records)
            baseline = reference["days"][index]
            products, values = data[d]
            a,b = columns["offsets"][index:index+2]
            expected = columns["catalog"][columns["catalog_id"][a:b]].tolist()
            if iso(d) != baseline["day"] or products != expected:
                raise ValueError("Phase 2 candidate population differs from Phase 1")
            queues = dict(baseline["queues"])
            orders = {}
            contributions = []
            with torch.no_grad():
                for name, model in models.items():
                    terms = model.components(transform(values))
                    scores = sum(terms.values()).numpy()
                    orders[name] = order_products(d,products,scores)
                    selected = allocate(d, products, orders[name], last[name])
                    queues[name] = [products[i] for i,_ in selected]
                    if name == "two_branch":
                        muted_order = order_products(d, products, terms["activity"].numpy())
                        muted = allocate(d, products, muted_order, last["muted_graph"])
                        queues["muted_graph"] = [products[i] for i, _ in muted]
                        contributions = [dict(product=products[i],rank=rank,margin=float(scores[i]),
                                              **{k:float(v[i]) for k,v in terms.items()})
                                         for i,rank in selected]
            policies = consensus_orders(d, products, orders["activity_only"], orders["two_branch"])
            policies["daily_tree"] = order_products(d, products, ranker.predict(values,thread_count=1))
            streams = (orders["activity_only"],orders["two_branch"],policies["daily_tree"])
            for name, cycle in SCHEDULES.items():
                policies[name] = nominate(streams,cycle)
            policies["adaptive_cycle"] = policies[schedule]
            policies["density"] = order_products(d,products,density.score(transform(values).numpy()))
            policies["density_cycle"] = nominate((*streams,policies["density"]),(0,1,3,1,2))
            for name, order in policies.items():
                selected = allocate(d,products,order,last[name])
                queues[name] = [products[i] for i,_ in selected]
            nominations = eligible_nominations(d,products,dict(activity_only=orders["activity_only"],
                two_branch=orders["two_branch"],daily_tree=policies["daily_tree"]),last["eligible_cycle"])
            queues["eligible_cycle"] = [products[i] for i,_,_ in nominations]
            last["eligible_cycle"].update(dict.fromkeys(queues["eligible_cycle"],d))
            sources = [dict(product=products[i],nominator=name,source_rank=rank) for i,name,rank in nominations]
            workload_queues = capacity.issue(d,products,dict(tree_cycle=policies["tree_cycle"],
                                                           activity_only=orders["activity_only"]))
            if any(queue != queues[name] for name,queue in workload_queues["5"].items()):
                raise ValueError("Five-slot capacity replay diverged from reference policy")
            for name,queue in queues.items():
                alerts[name].extend((d,p) for p in queue)
            records.append(dict(day=iso(d), queues=queues, contributions=contributions, nominations=sources, capacity_queues=workload_queues))
    span = range(BLOCKS[0][0], BLOCKS[-1][-1]+1)
    results = {n:metrics(queue,posts,span) for n,queue in alerts.items()}
    if any(results[n] != original for n,original in reference["results"].items()):
        raise ValueError("Archived baseline mismatch")
    report = dict(start=reference["start"],end=reference["end"],outcomes=reference["outcomes"],
                  days=records,results=results,folds=folds,eligible=reference["eligible"],
                  reference_digest=reference["queue_sha256"])
    report["classification"] = classification(span,data,alerts,posts)
    report["capacity"] = capacity.summary(span,posts,report["classification"])
    report["uncertainty"] = summarize(report)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT/"development.json").write_text(json.dumps(report,allow_nan=False,indent=1))
    torch.save(dict(state=models["two_branch"].state_dict(),fields=ACTIVITY+GRAPH,
                    median=torch.tensor(median), mean=torch.tensor(mean),scale=torch.tensor(scale),
                    trained_through=folds[-1]["trained_through"]), OUT/"two-branch.pt")
    torch.save(models["activity_only"].state_dict(), OUT/"activity-only.pt")
    joblib.dump(density, OUT/"density.joblib",compress=3)
    ranker.save_model(str(OUT/"daily-ranker.cbm"))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    torch.set_num_threads(1)
    print(json.dumps(run(parser.parse_args().archive)["results"],indent=2))
