import csv
import json

import numpy as np

from product_benchmark.baseline import OUT
from product_benchmark.review_evidence import explain,report_id


def test_groups_split_an_interaction_equally():
    # One activity feature and one rating feature interact. Neither matters alone.
    class Interaction:
        def predict_proba(self,rows):
            score=rows[:,0]*rows[:,7]
            return np.column_stack((1-score,score))

    actual=explain(Interaction(),np.ones((1,11)),np.zeros((2,11)),[1.])
    assert actual["base"]==0
    assert actual["groups"]==["Recent activity","Recent ratings"]
    assert actual["effects"]==[[.5,.5]]


def test_score_explanations_reconstruct_every_tabular_prediction():
    doc=json.loads((OUT/"coordination-validation.json").read_bytes())
    evidence=json.loads((OUT/"score-evidence.json").read_bytes())
    assert evidence["report_id"]==report_id(doc)
    with (OUT/"cohort.csv").open() as stream:
        training={r["asin"] for r in csv.DictReader(stream) if r["split"]=="train"}
    assert len(set(evidence["background"]))==32
    assert set(evidence["background"])<=training
    assert set(evidence["explanations"])==set(doc["methods"])-{"frozen_tgat","always_positive"}
    for name,info in evidence["explanations"].items():
        actual=info["base"]+np.array(info["effects"]).sum(axis=1)
        expected=[c["scores"][name] for c in doc["cases"]]
        np.testing.assert_allclose(actual,expected,atol=4e-9,rtol=0)


def test_review_paths_only_show_dated_training_neighbors():
    doc=json.loads((OUT/"coordination-validation.json").read_bytes())
    paths=json.loads((OUT/"score-evidence.json").read_bytes())["paths"]
    with (OUT/"cohort.csv").open() as stream:
        training={r["asin"] for r in csv.DictReader(stream) if r["split"]=="train"}
    assert set(paths)=={c["product"] for c in doc["cases"] if c["features"]["shared_reviewers"]}
    for c in doc["cases"]:
        rows=paths.get(c["product"],[])
        assert len({u for u,_,_,_ in rows})==c["features"]["shared_reviewers"]
        assert len({p for _,p,_,_ in rows})==c["features"]["distinct_partners"]
        assert all(isinstance(u,int) and p in training and 0<=a<28 and 0<=b<28 for u,p,a,b in rows)
        if rows:
            close=sum(abs(a-b)<=3 for _,_,a,b in rows)
            np.testing.assert_allclose(close/len(rows),c["features"]["close_path_share"])
