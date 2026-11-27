"""Run the fixed Phase 1 experiment from the project root."""
import argparse
import copy
import hashlib
import json
import platform
import time
from pathlib import Path
import numpy as np
import sklearn
import torch
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score, precision_recall_curve, confusion_matrix
from phase1.history import K, Index, pairs, read_events
from phase1.model import IndexedTGAT, score
from phase1.prepare import ROOT

RESULTS = ROOT / "reports" / "phase1"
SEEDS = (13,37,73)

def prepare(events,index,policy):
    keys=list(pairs(events,policy))
    tensor=np.empty((2*len(keys),2,K+1,17),dtype=np.float32)
    for i,(day,u,p,neg) in enumerate(keys):
        tensor[2*i]=index.tensor(day,u,p)
        tensor[2*i+1]=index.tensor(day,u,neg)
    return keys,torch.from_numpy(tensor)

def masks(keys,bounds):
    days=np.repeat([k[0] for k in keys],2)
    return days<bounds[0], (days>=bounds[0])&(days<bounds[1]), days>=bounds[1]

def metrics(target,scores,threshold):
    tn,fp,fn,tp=map(int,confusion_matrix(target,scores>=threshold,labels=[0,1]).ravel())
    return dict(ap=float(average_precision_score(target,scores)),auc=float(roc_auc_score(target,scores)),f1=2*tp/max(1,2*tp+fp+fn),observed_alert_rate=fp/(fp+tn),matrix=[[tn,fp],[fn,tp]])

def threshold_on_val(y,s):
    pr,re,thresholds=precision_recall_curve(y,s)
    values=2*pr[:-1]*re[:-1]/np.maximum(pr[:-1]+re[:-1],1e-12)
    return float(thresholds[np.argmax(values)])

def evaluate(s,keys,bounds,x):
    _,val,test=masks(keys,bounds)
    y=np.arange(len(s))%2
    threshold=threshold_on_val(y[val],s[val])
    result=metrics(y[test],s[test],threshold)
    result["threshold"]=threshold
    pair=s[test].reshape(-1,2)
    result["two_candidate_mrr"]=float(np.mean(np.where(pair[:,0]<pair[:,1],1,np.where(pair[:,0]==pair[:,1],.75,.5))))
    slices={}
    for name,select in [("new_reviewer",x[:,0,0,1].numpy()==0),("returning_reviewer",x[:,0,0,1].numpy()>0)]:
        mask=select & test
        if mask.any():
            slices[name]={"pairs":int(mask.sum()//2),**metrics(y[mask],s[mask],threshold)}
    result["slices"]=slices
    return result

def degree(x):
    return x[:,1,0,1].numpy()

def fit(x,train,val,seed):
    torch.manual_seed(seed)
    model=IndexedTGAT(16,16)
    opt=torch.optim.Adam(model.parameters(),lr=.003)
    train_rows=np.flatnonzero(train)[::2]
    vx=x[val]
    vy=np.arange(len(vx))%2
    best=-1
    for epoch in range(6):
        for ix in np.array_split(np.random.default_rng(seed+epoch).permutation(train_rows),int(np.ceil(len(train_rows)/256))):
            a=model.logits(x[ix])
            b=model.logits(x[ix+1])
            recon=(torch.nn.functional.softplus(-a).mean()+torch.nn.functional.softplus(b).mean())/2
            loss=(recon+(1-a+b).relu().mean())/2
            opt.zero_grad()
            loss.backward()
            opt.step()
        ap=average_precision_score(vy,score(model,vx))
        if ap>best:
            best=ap
            state=copy.deepcopy(model.state_dict())
    model.load_state_dict(state)
    return model

def run(name):
    started=time.perf_counter()
    path=ROOT/"data"/"phase1"/(name+".csv")
    events=read_events(path)
    bounds=[events[int(len(events)*q)][0] for q in (.70,.85)]
    index=Index(events)
    data={policy:prepare(events,index,policy) for policy in ("uniform","degree_matched")}
    keys,x=data["uniform"]
    train,val,test=masks(keys,bounds)
    y=np.arange(len(x))%2
    static=LogisticRegression(random_state=13).fit(x[train,:,0,1].numpy(),y[train])
    report={"cohort":name,"input_sha256":hashlib.sha256(path.read_bytes()).hexdigest(),"events":len(events),"day_boundaries":bounds,"counts":{},"results":{}}
    for part,m,lo,hi in zip(("train","validation","test"),(train,val,test),(-float("inf"),*bounds),(*bounds,float("inf"))):
        ev=[e for e in events if lo<=e[0]<hi]
        report["counts"][part]={"events":len(ev),"eligible_pairs":int(m.sum()//2),"first_seen_product_events":sum(index.products[e[2]].prefix(e[0])==0 for e in ev)}
    old=IndexedTGAT(16,16)
    old.load_state_dict(torch.load(ROOT/"models/amazon_tgat.pt",weights_only=True))
    for policy,(k,t) in data.items():
        outputs={"popularity":-degree(t),"recency":t[:,1,0,2].numpy(),"edge_memory":np.array([int(any(q==v for q,r in index.users[u].rows[:index.users[u].prefix(d)])) for d,u,p,n in k for v in (p,n)])*-1,"static_logistic":static.predict_proba(t[:,:,0,1].numpy())[:,1],"upstream_weights_reconstructed_inputs":score(old,t)}
        report.setdefault("candidate_sha256",{})[policy]=hashlib.sha256(json.dumps(k,separators=(",",":")).encode()).hexdigest()
        report["results"][policy]={n:evaluate(s,k,bounds,t) for n,s in outputs.items()}
    for seed in SEEDS:
        model=fit(x,train,val,seed)
        for policy,(k,t) in data.items():
            values=evaluate(score(model,t),k,bounds,t)
            report["results"][policy][f"tgat_{seed}"]=values
        if seed==SEEDS[0]:
            torch.save(dict(state=model.state_dict(),threshold=report["results"]["uniform"][f"tgat_{seed}"]["threshold"],first_test_day=bounds[1],sha256=report["input_sha256"]),RESULTS/(name+".pt"))
    report["runtime_seconds"]=round(time.perf_counter()-started,2)
    report["environment"]={"python":platform.python_version(),"torch":torch.__version__,"sklearn":sklearn.__version__,"numpy":np.__version__,"threads":1,"device":"CPU"}
    (RESULTS/(name+".json")).write_text(json.dumps(report,indent=2))
    print(name,report["counts"],report["runtime_seconds"],flush=True)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("cohort",choices=["electronics","february"])
    args=parser.parse_args()
    RESULTS.mkdir(parents=True,exist_ok=True)
    torch.set_num_threads(1)
    run(args.cohort)
