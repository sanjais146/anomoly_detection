"""First-recruitment ranking and independent optional case-registry filtering."""
from dataclasses import dataclass

from catboost import CatBoostClassifier
import numpy as np

from phase1.early_warning import lead, order_products
from phase1.rolling_forecast import allocate
from phase2.consensus import nominate
from phase3.trajectory_experiment import incumbent, incumbent_order

POLICIES = ("tree_cycle","three_state","registry_phase2","registry_three_state")
CYCLE = (0,1,0,1,0)


def training_states(prior,data,known):
    return np.asarray([1 if lead(d,p,known) else 2 if p in known and known[p] <= d else 0
                       for d in prior for p in data[d][0]],dtype=np.int64)


@dataclass
class DiscoveryModel:
    phase2: tuple
    classifier: CatBoostClassifier

    @classmethod
    def fit(cls,data,prior,raw,states):
        base = incumbent(data,prior,raw,states==1)
        model = CatBoostClassifier(iterations=120,depth=4,learning_rate=.05,random_seed=13,
                                   loss_function="MultiClass",class_weights=[1,12,2],thread_count=1,
                                   allow_writing_files=False,verbose=False)
        model.fit(raw,states)
        return cls(base,model)

    def rankings(self,day,products,values,*,include_three_state=True):
        original = incumbent_order(day,products,values,self.phase2)
        if not include_three_state:
            return original, ()
        scores = self.classifier.predict_proba(values,thread_count=1)[:,1]
        onset = order_products(day,products,scores)
        return original,nominate((onset,original),CYCLE)


def issue(day,products,rankings,last,policy,known_cases):
    if policy not in POLICIES:
        raise ValueError(f"Unknown discovery policy {policy}")
    ranking = rankings[int(policy in ("three_state","registry_three_state"))]
    if policy.startswith("registry_"):
        ranking = (i for i in ranking if products[i] not in known_cases)
    return allocate(day,products,ranking,last)

