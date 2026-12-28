"""Head-to-head selection of direct statement models and prior score combinations."""
from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
import pandas as pd
import torch
from sklearn.ensemble import HistGradientBoostingClassifier, ExtraTreesClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from detection.deep_data import prepare
from detection.deep_study import combine, FAMILIES, fit, metrics, threshold
from detection.relay_likelihood import _statistics
from detection.relay_study import BASE, CUTOFF, evaluate, intervals, likelihood, setup


def direct(folder,method):
    train = pd.read_pickle(folder/'train.pkl')
    events = pd.concat([pd.read_pickle(folder/f'{k}_events.pkl') for k in
                        ['train','meta','cal','dev','hidden']],ignore_index=True)
    if method=='reverse':
        # Contrast chronological evidence with an equally active reversed history.
        ids, forward = _statistics(events.sort_values(['account_id','timestamp'], kind='stable'))
        events.timestamp = pd.Timestamp('2024-01-01') - (events.timestamp-pd.Timestamp('2024-01-01'))
        reverse_ids, backward = _statistics(events.sort_values(['account_id','timestamp'],kind='stable'))
        assert ids.equals(reverse_ids)
        x = np.column_stack([forward,backward,forward-backward])
        idx = ids.get_indexer(train.index)
        models = dict(contrast_forest=ExtraTreesClassifier(n_estimators=150,min_samples_leaf=25,random_state=42),
                      contrast_boost=HistGradientBoostingClassifier(max_iter=65,max_leaf_nodes=6,
                         l2_regularization=5,random_state=42),
                      contrast_linear=make_pipeline(StandardScaler(),LogisticRegression(C=.1)))
        scores = pd.DataFrame({name:m.fit(x[idx],train.label).predict_proba(x)[:,1]
                               for name,m in models.items()},index=ids)
    else:
        build = import_module('detection.relay_'+method).build
        scores = pd.DataFrame(dict(build(events,train.index,train.label)))
    scores.to_pickle(folder/f'{method}.pkl')


def search(folder,output):
    p,y,g,ix = combine(folder)
    p = p.join(pd.read_pickle(folder/'likelihood.pkl'))
    with TemporaryDirectory() as tmp:
        incumbent = evaluate(p,y,g,ix,Path(tmp))
    cal,dev,meta = (ix[k] for k in ['cal','dev','meta'])
    scores = pd.concat([pd.read_pickle(folder/f'{k}.pkl') for k in ['direct','sets','reverse']],axis=1).loc[p.index]
    if not np.isfinite(scores.to_numpy()).all():
        raise ValueError("Non-finite direct scores")
    for c in (.01,.1,1.):
        for block in ('direct','combined'):
            inputs = scores if block=='direct' else scores.join(p[['lrburst_likelihood','28_burst','all_finance']])
            learner = make_pipeline(StandardScaler(),LogisticRegression(C=c))
            learner.fit(inputs.loc[meta],y.loc[meta])
            p[f'{block}_{c}'] = learner.predict_proba(inputs)[:,1]
    candidates = pd.concat([scores,p.filter(regex='^(direct_|combined_)')],axis=1)
    def z(v):
        return (v-v.loc[cal].mean())/v.loc[cal].std()
    records = [incumbent]
    positive = y.loc[cal].eq(1)
    weights = 1/g.loc[cal][positive].groupby(g).transform('size')
    dev_y = y.loc[dev]
    mass = 1/g.loc[dev].groupby([g.loc[dev],dev_y]).transform('size')
    def compare(stage,frame):
        for name,values in frame.items():
            p[name] = values
            ordered = values.loc[weights.index].sort_values(ascending=False)
            cum = weights.loc[ordered.index].cumsum()
            for goal in [.62,.64,.66,.68,.70,.72]:
                t = ordered.iloc[np.searchsorted(cum,goal*cum.iloc[-1])]
                correct = values.loc[dev].ge(t).eq(dev_y)
                a = correct.mean()
                r = (mass*correct*dev_y).sum()/g.loc[dev].nunique()
                b = (mass*correct).sum()/mass.sum()
                records.append(dict(stage=stage,name=name,cutoff=t,accuracy=a,recall=r,balanced=b,
                                    eligible=r>=incumbent['recall'] and b>=.75 and a>=incumbent['accuracy']))
        winner = max((r for r in records if r['eligible']),key=lambda r:r['accuracy'])
        print(stage,winner,flush=True)
        return winner
    best = compare(6,candidates)
    for stage,fracs in [(7,[.1,.25,.5]),(8,[.03,.06,.12]),(9,[.01,.02])]:
        prev = z(p[best['name']])
        blends = {f'{stage}_{k}_{w}':(1-w)*prev+w*z(v) for k,v in candidates.items() for w in fracs}
        best = compare(stage,blends)
        p = p.copy()
    pd.DataFrame(records).to_csv(output/'final_selection.csv',index=False)
    return p,y,g,ix,best


def final_score(p,g,cal):
    """Apply the locked blend to base scores. cal indexes the fixed calibration accounts."""
    def z(v):
        return (v-v.loc[cal].mean())/v.loc[cal].std()
    s = z(.75*z(p[BASE])+.25*z(p.lrburst_calibrated))
    adjusted = s + .25*(s.groupby(g).transform('mean')-s.loc[cal].mean())
    return .95*z(adjusted)+.05*z(p['29_burst_stack'])


def report(folder,output):
    p,y,g,ix,best = search(folder,output)
    final = final_score(p,g,ix['cal'])
    np.testing.assert_allclose(final,p[best['name']],atol=1e-8)
    ids = ix['hidden']
    rows = []
    for model,v,t in [(BASE,p[BASE],CUTOFF),('refined',final,best['cutoff'])]:
        m = metrics(v.loc[ids],y.loc[ids],g.loc[ids],t)
        rows.append(m.assign(model=model,cutoff=t))
        print(model,m[['accuracy','recall','balanced']].mean(),m.iloc[:,:4].sum())
    pd.concat(rows).to_csv(output/'final_results.csv')
    print(intervals(*rows))


if __name__=='__main__':
    torch.set_num_threads(1)
    with TemporaryDirectory() as tmp, threadpool_limits(1):
        folder = Path(tmp)
        setup(folder,hidden=(95000,60))
        for family in FAMILIES:
            fit(folder,family)
        likelihood(folder)
        for method in ('direct','sets','reverse'):
            direct(folder,method)
        report(folder,Path(__file__).parent)
