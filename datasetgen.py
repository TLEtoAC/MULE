import pandas as pd
import numpy as np
import random
from datetime import datetime, timedelta

# -----------------------
# CONFIGURATION
# -----------------------

NUM_ACCOUNTS = 5000
TARGET_TXNS = 500000
START_DATE = datetime(2024,1,1)
DAYS = 180

NORMAL_RATIO = 0.8

# Mule-to-mule chain parameters
NUM_MULE_CHAINS      = 120   # number of explicit mule relay chains
CHAIN_MIN_LEN        = 3     # minimum hops in a chain (nodes)
CHAIN_MAX_LEN        = 6     # maximum hops in a chain (nodes)
RELAY_BURSTS_MIN     = 2     # relay bursts per hop
RELAY_BURSTS_MAX     = 4

accounts = [f"A{i:03d}" for i in range(NUM_ACCOUNTS)]

normal_accounts = accounts[:int(NUM_ACCOUNTS*NORMAL_RATIO)]
mule_accounts   = accounts[int(NUM_ACCOUNTS*NORMAL_RATIO):]

transactions = []

# -----------------------
# HELPER FUNCTIONS
# -----------------------

def random_timestamp(base_day):
    return base_day + timedelta(
        hours=random.randint(0,23),
        minutes=random.randint(0,59),
        seconds=random.randint(0,59)
    )

def rand_counterparty():
    return f"C{random.randint(1,5000):04d}"

# -----------------------
# NORMAL ACCOUNT LOGIC
# -----------------------

for acc in normal_accounts:

    counterparties = [rand_counterparty() for _ in range(random.randint(1,5))]

    for week in range(DAYS//7):

        weekly_txns = random.randint(3,10)

        for _ in range(weekly_txns):

            day = START_DATE + timedelta(days=week*7 + random.randint(0,6))

            direction = random.choice(["in","out"])

            amount = round(random.uniform(50,2000),2)

            transactions.append([
                acc,
                random.choice(counterparties),
                direction,
                amount,
                random_timestamp(day).strftime("%Y-%m-%d %H:%M:%S"),
                "normal"
            ])

# -----------------------
# MULE ACCOUNT LOGIC  (burst inflow / outflow with external counterparties)
# -----------------------

for acc in mule_accounts:

    bursts = random.randint(2,4)

    for _ in range(bursts):

        burst_start = START_DATE + timedelta(days=random.randint(0,DAYS-5))

        burst_txns = random.randint(20,60)

        counterparties = [rand_counterparty() for _ in range(random.randint(10,40))]

        inflow_count = burst_txns // 2

        # INFLOW SPIKE  (external → mule)
        for _ in range(inflow_count):

            day = burst_start + timedelta(days=random.randint(0,2))

            amount = round(random.uniform(5000,20000),2)

            transactions.append([
                acc,
                random.choice(counterparties),
                "in",
                amount,
                random_timestamp(day).strftime("%Y-%m-%d %H:%M:%S"),
                "mule"
            ])

        # RAPID OUTFLOW  (mule → external)
        for _ in range(burst_txns - inflow_count):

            day = burst_start + timedelta(days=random.randint(1,3))

            amount = round(random.uniform(4500,19000),2)

            transactions.append([
                acc,
                random.choice(counterparties),
                "out",
                amount,
                random_timestamp(day).strftime("%Y-%m-%d %H:%M:%S"),
                "mule"
            ])

# -----------------------
# MULE-TO-MULE CHAIN LOGIC
# Generates layered relay chains: mule_A → mule_B → mule_C → ...
# Each hop is recorded as an "out" transaction from sender mule to
# receiver mule (counterparty = receiver's account_id).
# This creates directed mule→mule edges that BFS will traverse and
# BGRL will see as internal chain structure.
# -----------------------

random.shuffle(mule_accounts)      # randomise assignment to chains
pool = list(mule_accounts)         # working copy

for chain_idx in range(NUM_MULE_CHAINS):

    # Pick chain length and participants (allow overlap across chains)
    chain_len = random.randint(CHAIN_MIN_LEN, CHAIN_MAX_LEN)
    chain = random.sample(mule_accounts, min(chain_len, len(mule_accounts)))

    # Chain anchor time — spread chains across the date range
    chain_start = START_DATE + timedelta(days=random.randint(0, DAYS - 15))

    # Walk along hops: chain[i] → chain[i+1]
    for hop_idx in range(len(chain) - 1):
        sender   = chain[hop_idx]
        receiver = chain[hop_idx + 1]

        # Money moves 1–3 days later per hop (temporal ordering)
        hop_day = chain_start + timedelta(days=hop_idx * random.randint(1, 3))

        relay_bursts = random.randint(RELAY_BURSTS_MIN, RELAY_BURSTS_MAX)

        for burst in range(relay_bursts):
            # Slightly vary the day within the burst window
            tx_day = hop_day + timedelta(days=burst)

            # Amount decays slightly down the chain (layering behaviour)
            decay = 0.85 ** hop_idx
            amount = round(random.uniform(8000, 25000) * decay, 2)

            # sender mule sends "out"  →  counterparty = receiver mule account
            transactions.append([
                sender,
                receiver,       # ← another mule account, not a C#### external
                "out",
                amount,
                random_timestamp(tx_day).strftime("%Y-%m-%d %H:%M:%S"),
                "mule"
            ])

            # receiver records the corresponding "in" from the sender
            transactions.append([
                receiver,
                sender,         # ← sender mule as the counterparty
                "in",
                amount,
                random_timestamp(tx_day).strftime("%Y-%m-%d %H:%M:%S"),
                "mule"
            ])

# -----------------------
# CREATE DATAFRAME
# -----------------------

df = pd.DataFrame(
    transactions,
    columns=[
        "account_id",
        "counterparty",
        "direction",
        "amount",
        "timestamp",
        "label"
    ]
)

# Shuffle rows
df = df.sample(frac=1).reset_index(drop=True)

# Adjust dataset size to target
if len(df) > TARGET_TXNS:
    df = df.iloc[:TARGET_TXNS]

# Save dataset
df.to_csv("synthetic_mule_transactions.csv", index=False)

print("Dataset generated")
print("Total transactions:", len(df))
print(df.head())