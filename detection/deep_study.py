"""Extended experiments, with population-disjoint selection and a single locked comparison."""
from pathlib import Path
import numpy as np
import pandas as pd
import torch
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from threadpoolctl import threadpool_limits
from detection.deep_data import SPLITS, prepare
from detection.generalist_models import _mil, _table


def read(folder):
    keys = list(SPLITS)[:-1]
    parts = {k: pd.read_pickle(folder/f'{k}.pkl') for k in keys}
    data = pd.concat(parts.values(), verify_integrity=True)
    ix = {k: v.index for k,v in parts.items()}
    return data.drop(columns=['label','population']), data.label, data.population, ix


def financial(x, train, y, export=None):
    base = list(x.filter(regex='^(history|relay|graph)_'))
    target = x.loc[train].assign(label=y)
    reference = _table(target, base, export=export, key="reference")
    yield 'reference', pd.Series(reference(x),index=x.index)
    for name, prefix in [('07_matching','flow_'),('08_transport','ot_'),
                         ('10_survival','survival_'),('11_relative','relative_')]:
        pred = _table(target, base+list(x.filter(regex='^'+prefix)), export=export, key=name)
        yield name, pd.Series(pred(x),index=x.index)
        if name=='08_transport':
            yield '09_episode_mil', pd.Series(_mil(target,pred,export)(x),index=x.index)
    yield 'all_finance', pd.Series(_table(target,base+list(x.filter(regex='^(flow|ot|survival|relative)_')),export=export,key='all_finance')(x),index=x.index)


def fit(folder, family):
    x,y,g,ix = read(folder)
    train = ix['train']
    labels = y.loc[train]
    if family=='finance':
        iterator = financial(x,train,labels)
    elif family=='robust':
        from detection.deep_robust import build
        aux = pd.read_pickle(folder/'aux.pkl')
        iterator = build(x,train,labels,g.loc[train],(aux[x.columns],aux.label))
    else:
        from importlib import import_module
        events = pd.concat([pd.read_pickle(folder/f'{k}_events.pkl') for k in ix],ignore_index=True)
        iterator = import_module('detection.deep_'+family).build(events,train,labels)
    scores = {}
    for name,p in iterator:
        scores[name] = p.loc[x.index]
        if not scores[name].between(0,1).all():
            raise ValueError(name)
        print(name,flush=True)
    pd.DataFrame(scores).to_pickle(folder/f'scores_{family}.pkl')


FAMILIES = ['sequence','finance','graph','robust','burst']


def combine(folder, export=None):
    x,y,g,ix = read(folder)
    p = pd.concat([pd.read_pickle(folder/f'scores_{f}.pkl') for f in FAMILIES],axis=1)
    return stack_scores(p,x,y,g,ix,export)


def stack_scores(p,x,y,g,ix,export=None):
    meta = ix['meta']
    base = p.drop(columns=['reference','28_burst'])

    def stack(frame,c=0.1,weight=None):
        model = make_pipeline(StandardScaler(),LogisticRegression(C=c,class_weight=weight))
        model.fit(frame.loc[meta],y.loc[meta])
        if export is not None and weight is None:
            export.setdefault("stacks", []).append(model)
        return model.predict_proba(frame)[:,1]

    p['23_stack'] = stack(base)
    # Route by activity, using per-stratum validation losses to weight experts.
    activity = x.history_activity
    weights = np.zeros(len(x))
    for mask in [activity<40,activity>=40]:
        ids = meta[mask.loc[meta]]
        loss = base.loc[ids].sub(y.loc[ids],axis=0).pow(2).mean()
        weights[mask] = np.average(base.loc[mask],axis=1,weights=np.exp(-150*loss))
    p['24_mixture'] = weights
    p['25_cost'] = stack(base,weight={0:1,1:4})
    # A group-specific boundary offset from the unlabelled batch median.
    p['26_adaptive'] = p['23_stack'] - .5*p['23_stack'].groupby(g).transform('median')
    p['27_combined'] = p[['23_stack','24_mixture','all_finance']].mean(axis=1)
    # Cross-fit the intermediate stack on disjoint meta populations.
    from sklearn.model_selection import GroupKFold
    cross = p[['28_burst','23_stack','all_finance','16_temporal_motifs']].copy()
    for a,b in GroupKFold(4).split(meta,groups=g.loc[meta]):
        learner = make_pipeline(StandardScaler(),LogisticRegression(C=.1))
        learner.fit(base.loc[meta[a]],y.loc[meta[a]])
        cross.loc[meta[b],'23_stack'] = learner.predict_proba(base.loc[meta[b]])[:,1]
    p['29_burst_stack'] = stack(cross)
    for k in [20,40,60,80]:
        p[f'30_blend{k}'] = (k*p['28_burst']+(100-k)*p['all_finance'])/100
    p['31_compact'] = stack(p[['28_burst','all_finance','20_curriculum','14_temporal']])
    for k in (25,50,75):
        p[f'32_vote{k}'] = (k*p['31_compact']+(100-k)*p['29_burst_stack'])/100
    return p,y,g,ix


def metrics(p,y,g,t):
    pred = p.ge(t)
    return pd.DataFrame(dict(tp=pred & y.eq(1), fp=pred & y.eq(0),
                             tn=~pred & y.eq(0), fn=~pred & y.eq(1))).groupby(g).sum().assign(
        accuracy=lambda a:(a.tp+a.tn)/(a.tp+a.tn+a.fp+a.fn),
        recall=lambda a:a.tp/(a.tp+a.fn),
        balanced=lambda a:(a.recall+a.tn/(a.tn+a.fp))/2)


def threshold(p,y,g,target):
    positive = p[y==1].sort_values(ascending=False)
    weights = 1/g.loc[positive.index].groupby(g).transform('size')
    return positive.iloc[np.searchsorted(weights.cumsum(), target*weights.sum())]


def selection(p,y,g,ix):
    cal, dev = ix['cal'], ix['dev']
    records = []
    for name in p:
        for goal in ([None] if name=='reference' else [.58,.60,.62,.64,.66,.68,.70]):
            t = .25 if goal is None else threshold(p.loc[cal,name],y.loc[cal],g.loc[cal],goal)
            m = metrics(p.loc[dev,name],y.loc[dev],g.loc[dev],t)
            records.append(dict(name=name,threshold=t,goal=goal,**m[['accuracy','recall','balanced']].mean()))
    results = pd.DataFrame(records)
    results['floor'] = (results[['accuracy','recall','balanced']]/[.85,.60,.75]).min(axis=1).clip(upper=1)
    return results.sort_values(['floor','accuracy'],ascending=False,kind='stable')


def report(folder, output):
    p,y,g,ix = combine(folder)
    leaderboard = selection(p,y,g,ix)
    leaderboard.to_csv(output/'deep_selection.csv',index=False)
    winner = leaderboard.iloc[0]
    print(winner)
    rows = []
    for split in ['dev','hidden']:
        ids = ix[split]
        for name,t in [('reference',.25),(winner['name'],winner.threshold)]:
            result = metrics(p.loc[ids,name],y.loc[ids],g.loc[ids],t)
            rows.append(result.assign(model=name,split=split,cutoff=t))
    results = pd.concat(rows)
    results.to_csv(output/'deep_results.csv')
    print(results.groupby(['split','model']).agg(dict(accuracy='mean',recall='mean',balanced='mean',
                                                       tp='sum',fp='sum',fn='sum',tn='sum')).to_string())


if __name__=='__main__':
    from tempfile import TemporaryDirectory
    torch.set_num_threads(1)
    with TemporaryDirectory() as tmp, threadpool_limits(1):
        folder = Path(tmp)
        prepare(folder)
        for family in FAMILIES:
            fit(folder,family)
        report(folder,Path(__file__).parent)
