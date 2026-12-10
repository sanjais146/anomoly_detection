"""Forecast recruitment from short-term activity relative to 84-day product histories."""
from collections import Counter, defaultdict

import numpy as np
from scipy.stats import rankdata
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
import torch

from phase2.boosted_rank import fit_ranker
from phase2.experiment import daily_inputs
from phase3.experiment import scales, standardize
from phase3.neighborhood import train

CANDIDATES = ("summaries", "trajectory_logistic", "trajectory_tree", "trajectory_fusion")
HISTORY = 84
FIELDS = ("observed_span", "recent_3", "previous_3", "recent_14", "previous_14",
          "days_29_to_56", "days_57_to_84", "short_acceleration", "month_acceleration",
          "active_days_28", "active_days_84", "peak_day_share", "negative_share_7",
          "negative_share_28", "five_star_change", "rating_change", "recent_share_84")


def trajectory_inputs(day, events):
    rows = sorted(r for r in events if day-HISTORY < r[0] <= day)
    if not any(r[0] > day-28 for r in rows):
        return [], np.empty((0,14+len(FIELDS)),dtype=np.float32)
    products, base = daily_inputs(day,rows)
    histories = defaultdict(list)
    for stamp,_,product,stars in rows:
        histories[product].append((day-stamp,stars))
    extra = []
    for p in products:
        reviews = histories[p]
        ages = Counter(age for age,_ in reviews)
        counts = [sum(count for age,count in ages.items() if lo <= age < hi)
                  for lo,hi in ((0,3),(3,6),(0,14),(14,28),(28,56),(56,84))]
        a,b,c,d,e,f = counts
        recent = [stars for age,stars in reviews if age < 7]
        previous = [stars for age,stars in reviews if 7 <= age < 28]
        month = recent+previous
        def low(values):
            return sum(v<=2 for v in values)/len(values) if values else np.nan
        def five(values):
            return sum(v==5 for v in values)/len(values) if values else np.nan
        rating_change = np.mean(recent)-np.mean(previous) if recent and previous else np.nan
        extra.append([np.log1p(max(ages)), *np.log1p(counts),
                      np.log((1+a)/(1+b)),np.log((1+c+d)/(1+e)),sum(k<28 for k in ages),
                      len(ages),max(n for k,n in ages.items() if k<28)/len(month),
                      low(recent),low(month),five(recent)-five(previous),rating_change,
                      len(month)/len(reviews)])
    return products,np.column_stack((base,extra)).astype(np.float32)


def fit_candidates(data, prior, raw, y, names):
    models = {}
    if "summaries" in names:
        constants = scales(raw[:,:14])
        x = standardize(raw[:,:14],constants)
        # The aggregate branch ignores path tensors. Training indexes these placeholders.
        dummy = torch.empty((len(y),0))
        models["summaries"] = (train("summaries",x,dummy,dummy,torch.from_numpy(y.astype("float32"))),
                               constants)
    if "trajectory_logistic" in names or "trajectory_fusion" in names:
        logistic = make_pipeline(SimpleImputer(strategy="median",keep_empty_features=True),
                                 StandardScaler(),LogisticRegression(C=1,class_weight="balanced",max_iter=500))
        models["trajectory_logistic"] = logistic.fit(raw,y)
    if "trajectory_tree" in names or "trajectory_fusion" in names:
        models["trajectory_tree"] = fit_ranker(data,prior,raw,y)
    return models


def predict(models, raw, names):
    scores = {}
    if "summaries" in models:
        model,constants = models["summaries"]
        with torch.inference_mode():
            scores["summaries"] = model(standardize(raw[:,:14],constants),None,None).numpy()
    if "trajectory_logistic" in models:
        scores["trajectory_logistic"] = models["trajectory_logistic"].decision_function(raw)
    if "trajectory_tree" in models:
        scores["trajectory_tree"] = models["trajectory_tree"].predict(raw,thread_count=1)
    if "trajectory_fusion" in names:
        scores["trajectory_fusion"] = (rankdata(scores["trajectory_tree"])+
                                       rankdata(scores["trajectory_logistic"]))/(2*len(raw))
    return {name:scores[name] for name in names}

