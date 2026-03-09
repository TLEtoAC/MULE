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

accounts = [f"A{i:03d}" for i in range(NUM_ACCOUNTS)]

normal_accounts = accounts[:int(NUM_ACCOUNTS*NORMAL_RATIO)]
mule_accounts = accounts[int(NUM_ACCOUNTS*NORMAL_RATIO):]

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
# MULE ACCOUNT LOGIC
# -----------------------

for acc in mule_accounts:

    bursts = random.randint(2,4)

    for _ in range(bursts):

        burst_start = START_DATE + timedelta(days=random.randint(0,DAYS-5))

        burst_txns = random.randint(20,60)

        counterparties = [rand_counterparty() for _ in range(random.randint(10,40))]

        inflow_count = burst_txns // 2

        # INFLOW SPIKE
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

        # RAPID OUTFLOW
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