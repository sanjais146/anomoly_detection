"""Select a nomination schedule and evaluate binary decisions on the eligible catalog."""
from phase1.early_warning import lead

SCHEDULES = {"tree_cycle": (0,1,0,1,2), "tree_first": (2,0,1,2,0),
             "balanced_cycle": (0,2,1,0,2)}


def choose_schedule(start, alerts, known_posts):
    hits = {name:sum(bool(lead(day, p, known_posts)) for day,p in alerts.get(name, ())
                     if day+7 < start) for name in SCHEDULES}
    return max(hits, key=hits.get), hits


def confusion(tp, predicted, positives, total):
    fp = predicted-tp
    fn = positives-tp
    tn = total-positives-fp
    if min(tp, fp, fn, tn) < 0 or total <= 0:
        raise ValueError("Invalid confusion counts")
    return dict(tp=tp,fp=fp,tn=tn,fn=fn,accuracy=(tp+tn)/total,
                precision=tp/predicted if predicted else 0.,
                recall=tp/positives if positives else 0.,
                f1=2*tp/(predicted+positives) if predicted+positives else 0.)


def classification(span, data, alerts, posts):
    total = sum(len(data[d][0]) for d in span)
    positives = sum(bool(lead(d,p,posts)) for d in span for p in data[d][0])
    rows = {name:confusion(sum(bool(lead(d,p,posts)) for d,p in queue),
                           len(queue), positives,total) for name,queue in alerts.items()}
    rows["no_alerts"] = confusion(0,0,positives,total)
    return dict(product_days=total, labeled_positive_days=positives, methods=rows)
