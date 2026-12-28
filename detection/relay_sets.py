"""End-to-end multiple-instance classification of sets of receipt-centred events."""
import numpy as np
import pandas as pd
import torch
from torch import nn
from torch.nn import functional as F


def _bags(events, limit=24):
    """Retain the largest receipts per owner and describe subsequent debit activity."""
    frame = events.sort_values(["account_id", "timestamp"], kind="stable")
    groups = frame.groupby("account_id", sort=False)
    ids = groups.size().index
    owners = groups.ngroup().to_numpy()
    amount = np.maximum(frame.amount.to_numpy(dtype=float), .01)
    times = frame.timestamp.to_numpy(dtype="datetime64[s]").astype(float)/3600
    median = np.maximum(groups.amount.median().to_numpy(), .01)
    span = (groups.timestamp.max()-groups.timestamp.min()).dt.total_seconds().to_numpy()/3600
    credit = frame.direction.eq("in").to_numpy()
    debit = np.flatnonzero(~credit)
    rates = (np.bincount(owners[debit], minlength=len(ids))+1)/(span+96)
    bags = np.zeros((len(ids), limit, 17), dtype=np.float32)
    receipts = np.flatnonzero(credit)
    if not len(receipts):
        return ids, bags
    order = np.lexsort((-amount[receipts], owners[receipts]))
    receipts = receipts[order]
    pos = np.arange(len(receipts))
    starts = np.r_[True, np.diff(owners[receipts]) != 0]
    rank = pos - np.maximum.accumulate(pos*starts)
    keep = rank < limit
    receipts, rank = receipts[keep], rank[keep]
    for begin in range(0, len(receipts), 20000):
        ix = receipts[begin:begin+20000]
        who, col = owners[ix], rank[begin:begin+20000]
        bags[who, col, :3] = np.column_stack([
            np.log(amount[ix]/median[who]).clip(-5, 5), np.log1p(rates[who]*72), np.ones(len(ix))])
        if not len(debit):
            continue
        j = np.searchsorted(debit, ix)[:, None] + np.arange(8)
        after = debit[np.minimum(j, len(debit)-1)]
        delay = times[after]-times[ix, None]
        valid = (j < len(debit)) & (owners[after] == who[:, None]) & (delay > 0)
        ratio = amount[after]/amount[ix, None]
        features = []
        for hours in (24, 72):
            mask = valid & (delay <= hours)
            values = np.where(mask, ratio, 0)
            count = mask.sum(axis=1)
            mass = values.sum(axis=1)
            match = np.exp(-np.abs(np.log(np.maximum(.0001, values.cumsum(axis=1))/.97))*6)
            features.extend([np.log1p(count), np.log1p(mass).clip(max=5),
                             (count-hours*rates[who])/np.sqrt(1+hours*rates[who]),
                             np.where(mask, match, 0).max(axis=1),
                             (values**2).sum(axis=1)/np.maximum(.0001, mass**2),
                             np.where(mask, delay/hours, 1).min(axis=1),
                             np.where(mask, delay/hours, 0).max(axis=1)])
        bags[who, col, 3:] = np.column_stack(features)
    return ids, bags


class _SetModel(nn.Module):
    def __init__(self, attention):
        super().__init__()
        self.encode = nn.Sequential(nn.Linear(17, 32), nn.SiLU(), nn.Linear(32, 16), nn.SiLU())
        self.attend = nn.Linear(16, 1) if attention else None
        self.out = nn.Sequential(nn.Linear(33, 16), nn.SiLU(), nn.Dropout(.15), nn.Linear(16, 1))

    def forward(self, x):
        present = x[:, :, 2:3]
        h = self.encode(x)
        count = present.sum(1)
        if self.attend is None:
            pooled = (h*present).sum(1)/count.clamp_min(1).sqrt()
        else:
            weight = self.attend(h).masked_fill(present == 0, -1e6).softmax(1)
            pooled = (weight*h*present).sum(1)
        peak = h.masked_fill(present == 0, -1e6).amax(1)
        peak = torch.where(count > 0, peak, torch.zeros_like(peak))
        return self.out(torch.cat([pooled, peak, count.log1p()], 1)).flatten()


def build(events, train, labels):
    ids, bags = _bags(events)
    idx = ids.get_indexer(train)
    y = torch.tensor(labels.loc[train].to_numpy(), dtype=torch.float32)
    if (idx < 0).any() or not 0 < y.sum() < len(y):
        raise ValueError("Expected observed training owners with both labels")
    x = torch.from_numpy(bags)
    training = x[idx]
    for attention, name in [(False, "set_deepsets"), (True, "set_attention")]:
        with torch.random.fork_rng(devices=[]):
            torch.manual_seed(72)
            model = _SetModel(attention)
            opt = torch.optim.AdamW(model.parameters(), lr=.004)
            weight = (len(y)-y.sum())/y.sum()
            for _ in range(16):
                model.train()
                for i in torch.randperm(len(y)).split(192):
                    loss = F.binary_cross_entropy_with_logits(model(training[i]), y[i], pos_weight=weight)
                    opt.zero_grad()
                    loss.backward()
                    opt.step()
            model.eval()
            with torch.no_grad():
                scores = torch.cat([model(block).sigmoid() for block in x.split(512)]).numpy()
        yield name, pd.Series(scores, index=ids)
