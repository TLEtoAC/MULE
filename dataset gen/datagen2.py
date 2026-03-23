import pandas as pd
import numpy as np
import random
from datetime import datetime, timedelta

# -----------------------
# CONFIGURATION
# -----------------------

NUM_ACCOUNTS = 5000
TARGET_TXNS = 50000

START_DATE = datetime(2024,1,1)
DAYS = 180

NORMAL_RATIO = 0.8

# Split control
NORMAL_TXN_TARGET = int(TARGET_TXNS * 0.6)
MULE_TXN_TARGET   = int(TARGET_TXNS * 0.3)
CHAIN_TXN_TARGET  = TARGET_TXNS - (NORMAL_TXN_TARGET + MULE_TXN_TARGET)

# Chain params
NUM_MULE_CHAINS = 80
CHAIN_MIN_LEN = 3
CHAIN_MAX_LEN = 6

accounts = [f"A{i:03d}" for i in range(NUM_ACCOUNTS)]

normal_accounts = accounts[:int(NUM_ACCOUNTS*NORMAL_RATIO)]
mule_accounts   = accounts[int(NUM_ACCOUNTS*NORMAL_RATIO):]

transactions = []

# -----------------------
# HELPERS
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
# NORMAL TRANSACTIONS
# -----------------------

while len(transactions) < NORMAL_TXN_TARGET:

    acc = random.choice(normal_accounts)

    counterparties = [rand_counterparty() for _ in range(random.randint(1,5))]

    day = START_DATE + timedelta(days=random.randint(0, DAYS-1))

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
# MULE BURST TRANSACTIONS
# -----------------------

while len(transactions) < (NORMAL_TXN_TARGET + MULE_TXN_TARGET):

    acc = random.choice(mule_accounts)

    burst_start = START_DATE + timedelta(days=random.randint(0,DAYS-5))

    counterparties = [rand_counterparty() for _ in range(random.randint(10,40))]

    # one mini burst at a time
    for _ in range(random.randint(5,15)):

        direction = random.choice(["in","out"])

        if direction == "in":
            amount = round(random.uniform(5000,20000),2)
            day = burst_start + timedelta(days=random.randint(0,2))
        else:
            amount = round(random.uniform(4500,19000),2)
            day = burst_start + timedelta(days=random.randint(1,3))

        transactions.append([
            acc,
            random.choice(counterparties),
            direction,
            amount,
            random_timestamp(day).strftime("%Y-%m-%d %H:%M:%S"),
            "mule"
        ])

        if len(transactions) >= (NORMAL_TXN_TARGET + MULE_TXN_TARGET):
            break

# -----------------------
# MULE CHAINS (CRITICAL)
# -----------------------

chain_txns = 0

while chain_txns < CHAIN_TXN_TARGET:

    chain_len = random.randint(CHAIN_MIN_LEN, CHAIN_MAX_LEN)
    chain = random.sample(mule_accounts, chain_len)

    chain_start = START_DATE + timedelta(days=random.randint(0, DAYS - 10))

    for i in range(len(chain) - 1):

        sender = chain[i]
        receiver = chain[i+1]

        hop_day = chain_start + timedelta(days=i * random.randint(1,2))

        for _ in range(random.randint(1,3)):

            decay = 0.85 ** i
            amount = round(random.uniform(8000,25000) * decay, 2)

            tx_time = random_timestamp(hop_day)

            # sender -> receiver
            transactions.append([
                sender,
                receiver,
                "out",
                amount,
                tx_time.strftime("%Y-%m-%d %H:%M:%S"),
                "mule"
            ])

            # receiver -> sender (inflow record)
            transactions.append([
                receiver,
                sender,
                "in",
                amount,
                tx_time.strftime("%Y-%m-%d %H:%M:%S"),
                "mule"
            ])

            chain_txns += 2

            if chain_txns >= CHAIN_TXN_TARGET:
                break

        if chain_txns >= CHAIN_TXN_TARGET:
            break

# -----------------------
# FINAL DATAFRAME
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

# Shuffle
df = df.sample(frac=1, random_state=42).reset_index(drop=True)

# Safety cap (should already be near 50K)
df = df.iloc[:TARGET_TXNS]

# Save
df.to_csv("synthetic_mule_transactions_50k.csv", index=False)

print("Dataset generated")
print("Total transactions:", len(df))
print(df['label'].value_counts())
print(df.head())