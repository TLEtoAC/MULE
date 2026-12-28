"""Six independent sequence experiments. Use at most the last 64 events per owner."""
import numpy as np
import pandas as pd
import torch
from sklearn.ensemble import ExtraTreesClassifier
from torch import nn


def _sequences(events):
    frame = events.sort_values("timestamp", kind="stable").groupby("account_id").tail(64)
    group = frame.groupby("account_id", sort=False)
    ids = group.size().index
    i = group.ngroup().to_numpy()
    j = group.cumcount().to_numpy()
    delta = group.timestamp.diff().dt.total_seconds().fillna(0).to_numpy() / 3600
    direction = frame.direction.eq("in").to_numpy().astype(int)
    log_value = np.log1p(frame.amount) - np.log1p(group.amount.transform("median"))
    log_value = log_value.to_numpy()
    s = direction * 2 + (log_value > 1.3)
    state = np.full((len(ids), 64), 4, dtype=int)
    state[i, j] = s
    hours = np.zeros(state.shape)
    hours[i, j] = delta
    values = np.zeros((*state.shape, 6), dtype=np.float32)
    values[i, j] = np.column_stack((2*direction-1, log_value, np.log1p(delta)/4,
                                    (2*direction-1)*log_value, j/64, np.ones(len(i))))
    return ids, state, hours, values


def _hmm(x, fit, params=None, export=None):
    """Two hidden states with categorical emissions, fitted by scaled Baum-Welch."""
    def normalize(a):
        return a / a.sum(axis=-1, keepdims=True)

    transition = np.array([[.93, .07], [.30, .70]])
    emission = np.array([[.44, .06, .44, .06], [.50, .15, .10, .25]])
    initial = np.array([.8, .2])
    if params is not None:
        transition, emission, initial = params
    for step in range(6 if params is not None else 0, 7):
        obs = (x if step == 6 else x[fit]).T
        likelihood = np.vstack([emission.T, np.ones(2)])[obs]
        alpha = np.empty_like(likelihood)
        logp = np.zeros(obs.shape[1])
        for t, prob in enumerate(likelihood):
            a = (initial if t == 0 else alpha[t-1] @ transition) * prob
            z = a.sum(axis=1)
            alpha[t] = a / z[:, None]
            logp += np.log(z)
        if step == 6:
            if export is not None:
                export.append((transition, emission, initial))
            return logp
        counts = np.ones((2, 2))
        symbols = np.ones((2, 4))
        beta = np.ones_like(alpha[0])
        for t in reversed(range(len(obs))):
            gamma = normalize(alpha[t] * beta)
            for k in range(2):
                symbols[k] += np.bincount(obs[t], weights=gamma[:, k], minlength=5)[:4]
            if t:
                b = likelihood[t] * beta
                back = b @ transition.T
                scale = (back * alpha[t-1]).sum(axis=1)
                counts += transition * (alpha[t-1].T @ (b * ((obs[t] != 4)/scale)[:, None]))
                beta = normalize(back)
        initial = normalize(1 + gamma.sum(axis=0))
        transition, emission = normalize(counts), normalize(symbols)


def _statistics(state, hours, values):
    n = len(state)
    valid = state < 4
    lengths = valid.sum(1)
    counts = np.zeros((n, 16, 4))
    i, t = np.nonzero(valid[:, 2:])
    np.add.at(counts, (i, 4*state[i, t]+state[i, t+1], state[i, t+2]), 1)
    higher = (counts+.1)/(counts.sum(2, keepdims=True)+.4)
    yield "02_order2", np.column_stack((higher.reshape(n, -1), lengths))

    # Estimate generator rates from elapsed exposure, counting only state jumps.
    i, t = np.nonzero(valid[:, 1:])
    jumps = np.zeros((n, 4, 4))
    exposure = np.zeros((n, 4))
    a, b = state[i, t], state[i, t+1]
    np.add.at(exposure, (i, a), hours[i, t+1])
    np.add.at(jumps, (i, a, b), (a != b).astype(float))
    rates = jumps / (1 + exposure[:, :, None])
    yield "03_ctmc", np.column_stack((rates.reshape(n, -1), exposure, lengths))

    # Multivariate change-point scan over every feasible split in each account.
    features = values[:, :, :4].astype(float)
    means = features.sum(axis=1) / lengths[:, None]
    cusum = np.cumsum((features-means[:, None, :])*valid[:, :, None], axis=1)
    k = np.arange(1, 65)
    residual = lengths[:, None] - k
    scan = np.abs(cusum) / np.sqrt(np.maximum(1, k*residual/lengths[:, None]))[:, :, None]
    scan[(k < 2) | (residual < 2)] = 0
    yield "04_change", np.column_stack((scan.max(1), scan.argmax(1)/lengths[:, None], means))


class _Sequence(nn.Module):
    def __init__(self, attention):
        super().__init__()
        self.project = nn.Linear(6, 16)
        self.attention = attention
        if attention:
            self.body = nn.TransformerEncoderLayer(16, 2, dim_feedforward=32, batch_first=True)
        else:
            self.body = nn.Sequential(*[
                layer for d in (1, 2, 4) for layer in
                (nn.Conv1d(16, 16, 3, padding=d, dilation=d), nn.ReLU())])
        self.out = nn.Linear(32, 1)

    def forward(self, x):
        mask = x[:, :, -1] == 0
        z = self.project(x)
        if self.attention:
            z = self.body(z, src_key_padding_mask=mask)
        else:
            z = self.body(z.transpose(1, 2)).transpose(1, 2)
        peak = z.masked_fill(mask[:, :, None], -torch.inf).amax(1)
        avg = z.masked_fill(mask[:, :, None], 0).sum(1) / (~mask).sum(1, keepdim=True)
        return self.out(torch.cat([peak, avg], dim=1)).flatten()


def _neural(values, positions, labels, attention, export=None):
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(42)
        net = _Sequence(attention)
        optimizer = torch.optim.AdamW(net.parameters(), lr=.003)
        x, y = torch.from_numpy(values), torch.tensor(labels, dtype=torch.float32)
        criterion = nn.BCEWithLogitsLoss(pos_weight=(1-y).sum()/y.sum())
        for _ in range(6):
            for ix in torch.randperm(len(y)).split(128):
                optimizer.zero_grad()
                loss = criterion(net(x[positions[ix.numpy()]]), y[ix])
                loss.backward()
                optimizer.step()
        net.eval()
        if export is not None:
            export["06_transformer" if attention else "05_tcn"] = net
        with torch.no_grad():
            return torch.cat([net(b).sigmoid() for b in x.split(256)]).numpy()


def build(events, train, labels, export=None):
    """Yield experiment name and risk score Series. Training scores are in-sample."""
    ids, state, hours, values = _sequences(events)
    idx = ids.get_indexer(train)
    y = labels.loc[train].to_numpy(dtype=int)
    if (idx < 0).any() or not train.is_unique or set(y) != {0, 1}:
        raise ValueError("Expected unique observed training owners from both classes")
    params = []
    if export is not None:
        export["01_hmm"] = params
    ll = [_hmm(state, idx[y == c], export=params) for c in (0, 1)]
    p = 1 / (1 + np.exp(np.clip(ll[0] - ll[1], -50, 50)))
    yield "01_hmm", pd.Series(p, index=ids)
    for name, x in _statistics(state, hours, values):
        model = ExtraTreesClassifier(n_estimators=96, min_samples_leaf=4, random_state=42)
        model.fit(x[idx], y)
        if export is not None:
            export[name] = model
        yield name, pd.Series(model.predict_proba(x)[:, 1], index=ids)
    for name, attention in [("05_tcn", False), ("06_transformer", True)]:
        yield name, pd.Series(_neural(values, idx, y, attention, export), index=ids)
