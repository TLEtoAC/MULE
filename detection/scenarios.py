"""Generate reproducible stress tests with overlapping behaviour across classes."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd


def generate(n, prevalence, seed, days=180):
    rng = np.random.default_rng(seed)
    count = round(n * prevalence)
    if not 0 < count < n or days < 30:
        raise ValueError("Use at least 30 days and enough accounts for both classes")
    labels = rng.permutation([1]*count + [0]*(n-count))
    # Scenario-specific population shifts apply to both classes.
    scale = rng.uniform(.5, 2)
    activity = rng.uniform(.65, 1.35)
    rows = []
    start = pd.Timestamp("2024-01-01")
    for i, label in enumerate(labels):
        owner = f"s{seed}_a{i}"
        group = i // 20
        profile = rng.choice(["salary", "merchant", "seasonal", "freelance",
                              "charity", "returning", "emergency"])
        center = rng.integers(10, days-10)
        rate = dict(merchant=2, charity=1.2, salary=.25).get(profile, .4)
        volume = scale * rng.lognormal(7, .9)
        pool = rng.integers(3, 22)
        # Some ordinary accounts relay funds too. Some positives show weak signals.
        relay = rng.random() < (.83 if label else .15)
        episodes = rng.integers(1, 7) if relay else 0
        events = [(center*86400 + rng.integers(86400), True, 1)]
        for day in rng.integers(0, days, size=2 + rng.poisson(days*activity*rate)):
            if profile == "seasonal" and abs(day-center) > 20 and rng.random() < .9:
                continue
            if profile == "returning" and days//4 < day < days*3//4:
                continue
            incoming = rng.random() < (.72 if profile in ("charity", "merchant") else .42)
            events.append((day*86400 + rng.integers(86400), incoming, rng.lognormal(0, 1)))
        if profile == "salary":
            events.extend((d*86400, True, 15) for d in range(0, days, 30))
        if profile == "emergency":
            events.extend((center*86400 + j*3600, True, 6) for j in range(6))
        for _ in range(episodes):
            t = rng.integers((days-3)*86400)
            amount = rng.lognormal(2, .9)
            events.append((t, True, amount))
            parts = rng.integers(1, 5)
            for fraction in rng.dirichlet(np.ones(parts)):
                events.append((t+rng.integers(60, 3*86400), False,
                               amount*fraction*rng.uniform(.8, 1.1)))
        for seconds, incoming, factor in events:
            cp = f"s{seed}_g{group}_p{rng.integers(pool)}"
            rows.append((owner, cp, "in" if incoming else "out", max(.01, round(volume*factor, 2)),
                         start + pd.Timedelta(seconds=int(seconds)), label))
    columns = ["account_id", "counterparty", "direction", "amount", "timestamp", "label"]
    return pd.DataFrame(rows, columns=columns).sort_values("timestamp", kind="stable")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--accounts", type=int, default=5000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--rates", nargs="+", type=float, default=[.2, .1, .05, .01, .001])
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    for i, rate in enumerate(args.rates):
        frame = generate(args.accounts, rate, args.seed+i)
        frame.to_csv(args.output / f"scenario-{args.seed+i}-{rate}.csv", index=False)
