"""Additive product-history controls for the fixed validation experiment."""
from datetime import date

import numpy as np
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.feature_selection import VarianceThreshold
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import SplineTransformer, StandardScaler

LIFETIME = ("log_observed_age","log_lifetime_reviews","log_reviews_before_112","log_active_months")


def lifetime_inputs(end,rows):
    stamps = [d for d,_,_,_ in rows if d<=end]
    if not stamps:
        raise ValueError("A focal product requires dated history")
    months = {(date.fromordinal(d).year,date.fromordinal(d).month) for d in set(stamps)}
    return np.log1p([end-min(stamps),len(stamps),sum(d<=end-112 for d in stamps),len(months)]).tolist()


class TrainingClipper(TransformerMixin,BaseEstimator):
    def fit(self,x,y=None):
        self.bounds_ = np.percentile(x,[1,99],axis=0)
        return self

    def transform(self,x):
        return np.clip(x,*self.bounds_)


def fit_additive(x,y,weights):
    model = make_pipeline(TrainingClipper(),VarianceThreshold(),
                          SplineTransformer(n_knots=4,degree=3,knots="uniform",include_bias=False),
                          StandardScaler(),LogisticRegression(C=.1,class_weight="balanced",max_iter=1000))
    return model.fit(x,y,logisticregression__sample_weight=weights)
