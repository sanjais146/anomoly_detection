"""Build a disjoint product cohort and evaluate calibration-locked Phase 1 baselines."""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import date, timedelta
import hashlib
import io
import json
from pathlib import Path
import zipfile

import joblib
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, confusion_matrix, precision_recall_curve
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from phase1.prepare import CAMPAIGN_HASH
from product_benchmark.review import build_review

OUT = Path(__file__).resolve().parents[1]/"reports/product_phase1"
ENDS = tuple(date(2020,6,12)-timedelta(days=28*i) for i in reversed(range(10)))
SPLITS = ("train",)*4 + ("calibrate",)*2 + ("validation",)*2 + ("test",)*2
FIELDS = ("reviews", "reviewers", "active_days", "days_since_review", "last_week_count",
          "previous_week_count", "weekly_ratio", "mean_rating", "five_star_share",
          "low_rating_share", "peak_day_share")


def read_stage(directory, report_name):
    """Use one run's cohort and metadata together, including for custom --out runs."""
    try:
        report = json.loads((directory/report_name).read_bytes())
        manifest = (directory/"cohort.csv").read_bytes()
    except FileNotFoundError as error:
        raise FileNotFoundError(
            f"Missing {error.filename}. Run the preceding stages with the same --out directory."
        ) from error
    if hashlib.sha256(manifest).hexdigest()!=report["manifest_sha256"]:
        raise ValueError("Manifest checksum mismatch")
    return report,manifest


def window(product):
    digest = hashlib.sha256(("product-v1|"+product).encode()).digest()
    return int.from_bytes(digest[:8],"big") % len(ENDS)


def inputs(end, reviews):
    rows = [(stamp,user,stars) for stamp,user,stars in reviews if 0 <= (end-stamp).days < 28]
    if not rows:
        return None
    ages = Counter((end-stamp).days for stamp,_,_ in rows)
    week = sum(n for age,n in ages.items() if age < 7)
    previous = sum(n for age,n in ages.items() if 7 <= age < 14)
    stars = np.array([v for _,_,v in rows])
    return [len(rows),len({u for _,u,_ in rows}),len(ages),min(ages),week,previous,
            (1+week)/(1+previous),float(stars.mean()),float((stars==5).mean()),
            float((stars<=2).mean()),max(ages.values())/len(rows)]


def cohort(path):
    with path.open("rb") as f:
        if hashlib.file_digest(f,"sha256").hexdigest()!=CAMPAIGN_HASH:
            raise ValueError("Campaign archive checksum differs")
    reviews,labels = defaultdict(list),{}
    with zipfile.ZipFile(path) as archive:
        with io.TextIOWrapper(archive.open("public_reviews_dataset_cleaned.csv"),
                              encoding="utf-8-sig",newline="") as stream:
            for r in csv.DictReader(stream):
                p = r["asin"]
                pair = r["fake_review_product"],r["fake_review_campaign_start_date"]
                if pair[0] not in ("True","False") or labels.setdefault(p,pair)!=pair:
                    raise ValueError("Unexpected product labels")
                stamp = date.fromisoformat(r["review_date"])
                if 0 <= (ENDS[window(p)]-stamp).days < 28:
                    reviews[p].append((stamp,r["reviewer_id"],float(r["review_rating"])))
    counts = Counter()
    manifest,rows = [],defaultdict(list)
    for p,(flag,record) in sorted(labels.items()):
        idx = window(p)
        split,end = SPLITS[idx],ENDS[idx]
        counts["source_products"]+=1
        if flag=="True" and not record:
            counts["undated_positive_excluded"]+=1
            continue
        x = inputs(end,reviews[p])
        if x is None:
            counts["inactive_excluded"]+=1
            continue
        manifest.append([p,end.isoformat(),split])
        if split!="test":
            y = int(bool(record) and 0 <= (end-date.fromisoformat(record)).days < 28)
            rows[split].append((p,end.isoformat(),x,y))
    return manifest,rows,dict(counts)


def threshold(labels,scores):
    p,r,t = precision_recall_curve(labels,scores)
    f = 2*p[:-1]*r[:-1]/np.maximum(p[:-1]+r[:-1],1e-15)
    return float(t[np.flatnonzero(np.isclose(f,f.max(),atol=1e-14,rtol=0))[-1]])


def metrics(labels,scores,cut):
    decisions = scores >= cut
    tn,fp,fn,tp = map(int,confusion_matrix(labels,decisions,labels=[0,1]).ravel())
    def f1(hits,false):
        return 2*hits/(tp+fn+hits+false)
    rng = np.random.default_rng(13)
    # Sampling decisions with replacement in each label stratum is binomial.
    pos = rng.binomial(tp+fn,tp/(tp+fn),2000)
    neg = rng.binomial(tn+fp,fp/(tn+fp),2000)
    return dict(tp=tp,fp=fp,fn=fn,tn=tn,precision=tp/max(1,tp+fp),recall=tp/(tp+fn),
                f1=f1(tp,fp),average_precision=float(average_precision_score(labels,scores)),
                f1_interval=np.quantile(f1(pos,neg),[.025,.975]).tolist(),threshold=cut)


def run(path,out):
    manifest,rows,flow = cohort(path)
    out.mkdir(parents=True,exist_ok=True)
    raw = ("asin,cutoff,split\n"+"".join(",".join(r)+"\n" for r in manifest)).encode()
    (out/"cohort.csv").write_bytes(raw)
    x,y = {},{}
    for split in ("train","calibrate","validation"):
        x[split] = np.asarray([r[2] for r in rows[split]])
        y[split] = np.asarray([r[3] for r in rows[split]])
        if len(np.unique(y[split]))!=2:
            raise ValueError(f"Both classes required in {split}")
    models = {"logistic":make_pipeline(SimpleImputer(strategy="median"),StandardScaler(),
              LogisticRegression(C=1,class_weight="balanced",max_iter=500)),
              "boosted":HistGradientBoostingClassifier(max_iter=60,max_leaf_nodes=7,min_samples_leaf=15,
              learning_rate=.05,class_weight="balanced",early_stopping=False,random_state=13)}
    report = dict(flow=flow,archive_sha256=CAMPAIGN_HASH,manifest_sha256=hashlib.sha256(raw).hexdigest(),
                  split_counts=dict(Counter(r[2] for r in manifest)),positives={k:int(v.sum()) for k,v in y.items()},
                  results={},cases=[])
    predictions = {"always_positive":np.ones(len(y["validation"]))}
    cuts = {"always_positive":1.0}
    for name,model in models.items():
        model.fit(x["train"],y["train"])
        cuts[name] = threshold(y["calibrate"],model.predict_proba(x["calibrate"])[:,1])
        predictions[name] = model.predict_proba(x["validation"])[:,1]
    for name,scores in predictions.items():
        report["results"][name]=metrics(y["validation"],scores,cuts[name])
    for i,(p,cutoff,features,label) in enumerate(rows["validation"]):
        report["cases"].append(dict(product=p,cutoff=cutoff,features=dict(zip(FIELDS,features)),
                                    recorded=label,scores={k:float(v[i]) for k,v in predictions.items()}))
    joblib.dump(dict(models=models,thresholds=cuts,fields=FIELDS),out/"baselines.joblib",compress=3)
    (out/"validation.json").write_text(json.dumps(report,sort_keys=True,indent=1,allow_nan=False),encoding="utf8")
    # Render in the canonical order used when rebuilding from the saved report.
    build_review(json.loads((out/"validation.json").read_bytes()),out/"review.html")
    print(json.dumps({k:v for k,v in report.items() if k!="cases"},indent=1))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive",type=Path)
    parser.add_argument("--out",type=Path,default=OUT)
    args=parser.parse_args()
    with threadpool_limits(limits=1):
        run(args.archive,args.out)
