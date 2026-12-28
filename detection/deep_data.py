"""Independent population splits and financial features for the extended study."""
from pathlib import Path
import numpy as np
import pandas as pd
from detection.generalist_features import features
from detection.scenarios import generate

SPLITS = dict(train=(61000,18), meta=(71000,12), cal=(72000,12),
              dev=(73000,12), hidden=(74000,24), aux=(75000,6))


def alternate(seed, i):
    """Independent renewal-process simulator with recurring bills and relay bursts."""
    rng = np.random.default_rng(seed)
    out = []
    for j in range(250):
        owner = f"alt{seed}_{j}"
        label = int(rng.random() < [.05, .15, .25][i%3])
        scale = rng.lognormal(7, .8)
        times = np.cumsum(rng.exponential(rng.uniform(.6, 4), 240))
        rows = [(t, rng.random()<.45, rng.gamma(2,.5)) for t in times if t<90]
        rows.extend((t, False, 2.) for t in range(5,90,14))
        if rng.random() < (.8 if label else .18):
            for _ in range(1+rng.poisson(2)):
                t, amount = rng.uniform(0,85), rng.uniform(2,14)
                rows.append((t,True,amount))
                for f in rng.dirichlet(np.ones(rng.integers(1,6))):
                    rows.append((t+rng.uniform(.01,4),False,f*amount*.96))
        for t, inc, value in rows:
            out.append((owner, f"p{seed}_{j//15}_{rng.integers(16)}", "in" if inc else "out",
                        max(.01,round(value*scale,2)), t, label))
    df = pd.DataFrame(out,columns=['account_id','counterparty','direction','amount','timestamp','label'])
    df.timestamp = pd.to_datetime(df.timestamp, unit='D', origin='2024-01-01')
    return df.sort_values('timestamp',kind='stable')


def financial(g):
    a = g.amount.to_numpy()
    t = g.timestamp.to_numpy(dtype='datetime64[s]').astype(float)/3600
    inc = g.direction.eq('in').to_numpy()
    v, w = a[inc], a[~inc]
    u, z = t[inc], t[~inc]
    med = np.median(a)
    result = dict(relative_log_peak=np.log(a.max()/med), relative_out=w.sum()/a.sum(),
                  relative_vol=np.std(a)/med, relative_credit=v.max(initial=0)/med)
    # Greedy allocation without spending a debit twice. Right-censor unspent receipts.
    remaining = w.copy()
    durations, observed, fractions = [], [], []
    for value, start in zip(v,u):
        left = value
        end = min(t[-1]-start,72)
        for j in range(z.searchsorted(start,side='right'), z.searchsorted(start+72,side='right')):
            take = min(remaining[j],left)
            remaining[j] -= take
            left -= take
            if left <= .15*value:
                end = z[j]-start
                break
        durations.append(end)
        observed.append(left <= .15*value)
        fractions.append(1-left/value)
    result.update(flow_turnover=sum(v*np.array(fractions))/a.sum(),
                  flow_large=sum((v>4*med)&np.array(observed,dtype=bool)))
    d, obs = np.array(durations), np.array(observed,dtype=bool)
    for h in [12,36,72]:
        result[f'survival_{h}'] = np.prod([1-((d==s)&obs).sum()/(d>=s).sum()
                                             for s in np.unique(d[obs & (d<=h)])])
    lag = z[None,:]-u[:,None]
    valid = (lag>0)&(lag<=72)
    # Entropic partial transport via dummy source and sink for unmatched value.
    kernel = np.ones((len(v)+1,len(w)+1))*.04
    kernel[:-1,:-1] = np.where(valid,np.exp(-np.abs(lag)/36),0)
    kernel[-1,-1] = 1.
    src, dst = np.r_[v,w.sum()], np.r_[w,v.sum()]
    b = np.ones(len(dst))
    for _ in range(16):
        l = src/np.maximum(kernel@b,1e-12)
        b = dst/np.maximum(kernel.T@l,1e-12)
    plan = (l[:,None]*kernel*b)[:-1,:-1]
    result.update(ot_mass=plan.sum()/a.sum(), ot_speed=(plan*lag).sum()/a.sum(),
                  ot_large=plan[v>4*med].sum()/a.sum())
    # Evidence for a large receipt followed by a burst of smaller transfers.
    matched = valid@w
    ratio = matched/np.maximum(v,.01)
    score = np.minimum(ratio,1/np.maximum(.001,ratio))*np.log1p(v/med)
    result.update(flow_burst=score.max(initial=0), flow_strength=(score**3).sum(),
                  flow_repeats=(score>1.4).sum(), flow_fanout=valid.sum(1)[score>1.4].sum())
    return result


def prepare(folder, splits=SPLITS):
    folder.mkdir(parents=True,exist_ok=True)
    for name,(seed,count) in splits.items():
        chunks, tables = [], []
        for i in range(count):
            df = alternate(seed+i,i) if name=='aux' else generate(250,[.02,.1,.2][i%3],seed+i,[60,120][i%2])
            e = df.drop(columns='label')
            chunks.append(e)
            x = features(e).join(pd.DataFrame.from_dict({k: financial(g) for k,g in e.groupby('account_id')},orient='index'))
            tables.append(x.assign(label=df.groupby('account_id').label.first(),population=seed+i))
        pd.concat(chunks,ignore_index=True).to_pickle(folder/f'{name}_events.pkl')
        pd.concat(tables).to_pickle(folder/f'{name}.pkl')
        print(name,flush=True)
