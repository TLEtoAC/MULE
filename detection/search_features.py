"""Behavioural search block. No account or counterparty identities are model inputs."""
import numpy as np
import pandas as pd


def _history(frame):
    amount = frame.amount.to_numpy(dtype=float)
    incoming = frame.direction.eq("in").to_numpy()
    ids, partners = pd.factorize(frame.counterparty)
    n = len(ids)
    counts = np.bincount(ids)
    mass = counts/n
    log_amount = np.log1p(amount)
    timestamps = frame.timestamp.to_numpy(dtype="datetime64[s]").astype(float)
    gaps = np.diff(timestamps)/3600
    span = timestamps[-1] - timestamps[0]
    left, right = amount[:-1], amount[1:]
    similarity = np.minimum(left, right) / np.maximum(.01, np.maximum(left, right))
    forwards = incoming[:-1] & ~incoming[1:] & (gaps > 0)
    total = amount.sum()
    seen = np.zeros(n, dtype=bool)
    seen[np.unique(ids, return_index=True)[1]] = True
    mid = n//2
    earlier, later = set(ids[:mid]), set(ids[mid:])
    q10, med, q90 = np.quantile(log_amount, [.1, .5, .9])
    # Direction transitions, elapsed time and amount similarity form 24 categories.
    direction = incoming[:-1].astype(int)*2 + incoming[1:].astype(int)
    categories = direction*6 + np.searchsorted([6, 48], gaps)*2 + (similarity >= .8)
    transitions = np.bincount(categories[gaps > 0], minlength=24)
    triples = np.bincount((direction[:-1]*2 + incoming[2:])[(gaps[:-1]>0) & (gaps[1:]>0)], minlength=8)
    values = dict(
        partner_fraction=len(partners)/n,
        single_partner_payments=np.count_nonzero(counts == 1)/n,
        max_partner_fraction=mass.max(),
        partner_collision=mass @ mass,
        partner_retention=len(earlier & later)/max(1, len(earlier)),
        later_new_fraction=seen[mid:].mean(),
        novel_amount_fraction=amount[seen].sum()/max(.01, total),
        amount_q10=q10, amount_med=med, amount_q90=q90,
        amount_width=q90-q10, amount_log_sd=log_amount.std(),
        amount_peak=amount.max()/max(.01, total),
        credit_value_share=amount[incoming].sum()/max(.01, total),
        history_span=np.log1p(span/3600),
        short_pair_fraction=np.count_nonzero((gaps > 0) & (gaps <= 6))/max(1, n-1),
        repeated_amount=np.count_nonzero(similarity > .95)/max(1, n-1),
        rapid_new_pair=np.count_nonzero(forwards & (gaps <= 48) & seen[1:])/max(1, incoming.sum()),
        relative_gap=np.median(gaps)*(n-1)*3600/max(1, span) if gaps.size else 0,
        direction_switch=np.count_nonzero(incoming[1:] != incoming[:-1])/max(1, n-1))
    for key, mask in (("credit", incoming), ("debit", ~incoming)):
        values[key + "_diversity"] = np.unique(ids[mask]).size/max(1, mask.sum())
    return values, transitions, triples


def _extract(events):
    groups = events.sort_values("timestamp", kind="stable").groupby("account_id")
    rows, pairs, triples = zip(*(_history(frame) for _, frame in groups))
    index = pd.Index(list(groups.groups), name="account_id")
    return pd.DataFrame(rows, index=index), np.vstack(pairs), np.vstack(triples)


def _profiles(counts):
    # Cap the influence of long histories on each class distribution.
    return counts / np.maximum(1, counts.sum(axis=1, keepdims=True))


def _likelihood(counts, reference, labels=None):
    rates = _profiles(counts)
    estimates = []
    for label, aggregate in enumerate(reference):
        total = aggregate + np.zeros_like(rates)
        if labels is not None:
            total -= rates * (labels == label)[:, None]
        prior = total + 1.
        estimates.append(prior/prior.sum(axis=1, keepdims=True))
    return (rates * np.log(estimates[1]/estimates[0])).sum(axis=1)


def augment(events, train_y, targets, export=None):
    """Fit using source owners only. Refit inside each fold for validation."""
    train = _extract(events[events.account_id.isin(train_y.index)])
    labels = train_y.loc[train[0].index].to_numpy()
    reference = []
    for counts in train[1:]:
        rates = _profiles(counts)
        reference.append([rates[labels == i].sum(axis=0) for i in (0, 1)])

    if export is not None:
        export["reference"] = reference
    return transform(train, reference, labels).loc[train_y.index], {
        k: transform(_extract(table), reference) for k, table in targets.items()}


def transform(data, reference, own_labels=None):
    frame = data[0]
    for name, counts, ref in zip(("pair_llr", "triple_llr"), data[1:], reference):
        frame[name] = _likelihood(counts, ref, own_labels)
    return frame.add_prefix("history_")
