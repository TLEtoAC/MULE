"""Evaluation and review sampling. Scoring never imports outcomes."""
import numpy as np
import pandas as pd
from sklearn.metrics import (average_precision_score, confusion_matrix,
                             precision_recall_curve, roc_auc_score, roc_curve)


def labels_for(frame, owner, label):
    rows = frame[[owner, label]].copy()
    rows.columns = ["account", "label"]
    rows["account"] = rows.account.astype("string").str.strip()
    values = rows.label.astype("string").str.lower().str.strip().replace("", pd.NA)
    y = values.map({"mule":1, "normal":0, "true":1, "false":0, "1":1, "0":0, "1.0":1, "0.0":0})
    if (values.notna() & y.isna()).any():
        raise ValueError("Review outcomes must be binary or missing")
    known = y.groupby(rows.account)
    if (known.nunique()>1).any():
        raise ValueError("Inconsistent outcomes for one owner")
    return known.first().dropna().astype(int)


def evaluate(verdict, labels):
    y = labels.reindex(verdict.index).dropna().astype(int)
    if y.empty:
        return None
    v = verdict.loc[y.index]
    s = v.risk_score
    tn, fp, fn, tp = map(int, confusion_matrix(y, v.bglr_pred, labels=[0,1]).ravel())

    def ratio(a,b):
        return float(a/b) if b else None

    result = dict(accounts=len(y), tp=tp, fp=fp, fn=fn, tn=tn,
                  accuracy=ratio(tp+tn,len(y)), precision=ratio(tp,tp+fp),
                  recall=ratio(tp,tp+fn), specificity=ratio(tn,tn+fp), npv=ratio(tn,tn+fn),
                  f1=ratio(2*tp,2*tp+fp+fn), f2=ratio(5*tp,5*tp+fp+4*fn),
                  prevalence=float(y.mean()), alert_rate=float(v.bglr_pred.mean()),
                  fpr=ratio(fp,fp+tn), fnr=ratio(fn,fn+tp),
                  brier=float(((y-s)**2).mean()),
                  abstentions=int(v.decision.eq("insufficient visibility").sum()))
    if y.nunique()==2:
        result["average_precision"] = float(average_precision_score(y,s))
        result["roc_auc"] = float(roc_auc_score(y,s))
        result["balanced_accuracy"] = (result["recall"]+result["specificity"])/2
        fpr, tpr, _ = roc_curve(y,s)
        p, r, _ = precision_recall_curve(y,s)
        for key, a, b in (("roc", fpr, tpr), ("pr", r, p)):
            display = np.linspace(0, len(a)-1, min(300,len(a)), dtype=int)
            result[key] = np.column_stack((a[display],b[display])).tolist()
        result["recall_at_fpr"] = {str(x):float(tpr[fpr<=x].max()) for x in (.001,.01,.05)}
    bands = pd.DataFrame({"score":s,"label":y}).groupby(np.minimum((10*s).astype(int),9))
    result["calibration"] = [[float(g.score.mean()),float(g.label.mean()),len(g)]
                             for _,g in bands]
    result["recall_by_role"] = {k:float(g.bglr_pred.mean())
                                for k,g in v.loc[y.eq(1)].groupby("role")}
    return result


def review_queue(v, count, seed):
    if count < 0:
        raise ValueError("Review sample size cannot be negative")
    rest = v[~v.bglr_pred]
    random = rest.sample(n=min(len(rest), (count+1)//2), random_state=seed)
    targeted = rest.drop(random.index).copy()
    targeted["priority"] = targeted.network_lead + targeted.unusual + targeted.risk_score
    targeted = targeted.nlargest(count-len(random), "priority")
    return pd.concat([random.assign(reason="random audit"),
                      targeted.assign(reason="exploration")])[["reason", "risk_score", "decision"]]
