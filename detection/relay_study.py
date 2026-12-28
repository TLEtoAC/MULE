"""Further refinements against a frozen Experiment 32 with fresh paired tests."""
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd
import torch
from threadpoolctl import threadpool_limits
from detection.deep_study import combine, fit, FAMILIES, metrics, threshold
from detection.deep_data import prepare, SPLITS

BASE = '32_vote75'
CUTOFF = .23345296006138277


def setup(folder,hidden=(91000,48)):
    prepare(folder, {**SPLITS,'hidden':hidden,'previous':(74000,24)})
    for suffix in ('.pkl','_events.pkl'):
        parts = [pd.read_pickle(folder/(k+suffix)) for k in ('dev','previous')]
        pd.concat(parts,ignore_index='events' in suffix).to_pickle(folder/('dev'+suffix))


def likelihood(folder):
    from detection.relay_likelihood import build
    train = pd.read_pickle(folder/'train.pkl')
    events = pd.concat([pd.read_pickle(folder/f'{k}_events.pkl') for k in list(SPLITS)[:-1]],
                       ignore_index=True)
    scores = pd.DataFrame(dict(build(events,train.index,train.label)))
    scores.to_pickle(folder/'likelihood.pkl')


def evaluate(p,y,g,ix,output):
    cal,dev = ix['cal'],ix['dev']
    records = []
    base = metrics(p.loc[dev,BASE],y.loc[dev],g.loc[dev],CUTOFF)
    def assess(stage,name,score,t):
        m = metrics(score.loc[dev],y.loc[dev],g.loc[dev],t)
        a,r,b = m[['accuracy','recall','balanced']].mean()
        records.append(dict(stage=stage,name=name,cutoff=t,accuracy=a,recall=r,balanced=b,
                            eligible=r>=max(.6,base.recall.mean()) and b>=.75 and a>=base.accuracy.mean()))
    assess(0,BASE,p[BASE],CUTOFF)
    def check(stage, candidates):
        for name,score in candidates.items():
            if not np.isfinite(score).all():
                raise ValueError(name)
            p[name] = score
            for goal in np.arange(60,77,2):
                t = threshold(score.loc[cal], y.loc[cal], g.loc[cal], goal/100)
                assess(stage,name,score,t)
        valid = [row for row in records if row['eligible']]
        best = max(valid,key=lambda row:row['accuracy']) if valid else records[0]
        print(stage,best,flush=True)
        return best
    from detection.relay_pool import build
    meta = ix['meta']
    check(1,dict(p.filter(regex='^lrburst_').items()))
    pools = dict(build(p,meta,y.loc[meta]))
    best = check(2,pools)
    def scale(s):
        return (s-s.loc[cal].mean())/max(s.loc[cal].std(),1e-8)
    def blends(name,others,weights):
        return {f'{name}+{k}@{w}': (1-w)*scale(p[name])+w*scale(p[k])
                for k in others if k!=name for w in weights}
    best = check(3,blends(best['name'],[BASE,'28_burst','all_finance','lrburst_calibrated'],[.1,.25,.5]))
    score = scale(p[best['name']])
    # Batch shifts use only the distribution of scores, never the population label rate.
    shifts = score.groupby(g).transform('mean')-score.loc[cal].mean()
    best = check(4,{f'shift_{w}': score+w*shifts for w in [-.5,-.25,.25,.5,1,1.5]})
    best = check(5,blends(best['name'],['31_compact','29_burst_stack','lrburst_likelihood'],[.05,.15,.3]))
    pd.DataFrame(records).to_csv(output/'relay_selection.csv',index=False)
    return best


def report(folder,output):
    p,y,g,ix = combine(folder)
    p = p.join(pd.read_pickle(folder/'likelihood.pkl'))
    best = evaluate(p,y,g,ix,output)
    ids = ix['hidden']
    results = []
    for name,t in [(BASE,CUTOFF),(best['name'],best['cutoff'])]:
        m = metrics(p.loc[ids,name],y.loc[ids],g.loc[ids],t)
        results.append(m.assign(model=name,cutoff=t))
        print(name,m[['accuracy','recall','balanced']].mean(),m.iloc[:,:4].sum())
    pd.concat(results).to_csv(output/'relay_results.csv')
    print(intervals(*results))


def intervals(base,candidate):
    # Sample complete populations in pairs, stratifying by prevalence and horizon.
    delta = candidate[['accuracy','recall','balanced']]-base[['accuracy','recall','balanced']]
    rng = np.random.default_rng(42)
    samples = np.hstack([rng.choice(idx,(10000,len(idx))) for idx in
                         delta.groupby(delta.index%6).indices.values()])
    means = delta.to_numpy()[samples].mean(1)
    return pd.DataFrame(np.quantile(means,[.025,.975],axis=0),columns=delta.columns)


if __name__=='__main__':
    torch.set_num_threads(1)
    with TemporaryDirectory() as tmp, threadpool_limits(1):
        folder = Path(tmp)
        setup(folder)
        for family in FAMILIES:
            fit(folder,family)
        likelihood(folder)
        report(folder,Path(__file__).parent)
