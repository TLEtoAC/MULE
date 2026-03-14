# import pandas as pd
# import numpy as np
# import random
# from datetime import datetime, timedelta

# # -----------------------
# # CONFIGURATION
# # -----------------------

# NUM_ACCOUNTS = 5000
# TARGET_TXNS = 500000
# START_DATE = datetime(2024,1,1)
# DAYS = 180

# NORMAL_RATIO = 0.8

# accounts = [f"A{i:03d}" for i in range(NUM_ACCOUNTS)]

# normal_accounts = accounts[:int(NUM_ACCOUNTS*NORMAL_RATIO)]
# mule_accounts = accounts[int(NUM_ACCOUNTS*NORMAL_RATIO):]

# transactions = []

# # -----------------------
# # HELPER FUNCTIONS
# # -----------------------

# def random_timestamp(base_day):
#     return base_day + timedelta(
#         hours=random.randint(0,23),
#         minutes=random.randint(0,59),
#         seconds=random.randint(0,59)
#     )

# def rand_counterparty():
#     return f"C{random.randint(1,5000):04d}"

# # -----------------------
# # NORMAL ACCOUNT LOGIC
# # -----------------------

# for acc in normal_accounts:

#     counterparties = [rand_counterparty() for _ in range(random.randint(1,5))]

#     for week in range(DAYS//7):

#         weekly_txns = random.randint(3,10)

#         for _ in range(weekly_txns):

#             day = START_DATE + timedelta(days=week*7 + random.randint(0,6))

#             direction = random.choice(["in","out"])

#             amount = round(random.uniform(50,2000),2)

#             transactions.append([
#                 acc,
#                 random.choice(counterparties),
#                 direction,
#                 amount,
#                 random_timestamp(day).strftime("%Y-%m-%d %H:%M:%S"),
#                 "normal"
#             ])

# # -----------------------
# # MULE ACCOUNT LOGIC
# # -----------------------

# for acc in mule_accounts:

#     bursts = random.randint(2,4)

#     for _ in range(bursts):

#         burst_start = START_DATE + timedelta(days=random.randint(0,DAYS-5))

#         burst_txns = random.randint(20,60)

#         counterparties = [rand_counterparty() for _ in range(random.randint(10,40))]

#         inflow_count = burst_txns // 2

#         # INFLOW SPIKE
#         for _ in range(inflow_count):

#             day = burst_start + timedelta(days=random.randint(0,2))

#             amount = round(random.uniform(5000,20000),2)

#             transactions.append([
#                 acc,
#                 random.choice(counterparties),
#                 "in",
#                 amount,
#                 random_timestamp(day).strftime("%Y-%m-%d %H:%M:%S"),
#                 "mule"
#             ])

#         # RAPID OUTFLOW
#         for _ in range(burst_txns - inflow_count):

#             day = burst_start + timedelta(days=random.randint(1,3))

#             amount = round(random.uniform(4500,19000),2)

#             transactions.append([
#                 acc,
#                 random.choice(counterparties),
#                 "out",
#                 amount,
#                 random_timestamp(day).strftime("%Y-%m-%d %H:%M:%S"),
#                 "mule"
#             ])

# # -----------------------
# # CREATE DATAFRAME
# # -----------------------

# df = pd.DataFrame(
#     transactions,
#     columns=[
#         "account_id",
#         "counterparty",
#         "direction",
#         "amount",
#         "timestamp",
#         "label"
#     ]
# )

# # Shuffle rows
# df = df.sample(frac=1).reset_index(drop=True)

# # Adjust dataset size to target
# if len(df) > TARGET_TXNS:
#     df = df.iloc[:TARGET_TXNS]

# # Save dataset
# df.to_csv("synthetic_mule_transactions.csv", index=False)

# print("Dataset generated")
# print("Total transactions:", len(df))
# print(df.head())



#datagen 2 good confusion matrix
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






#datagen 3 include 5 network patterns, better for bfs and bglr 
# import pandas as pd
# import numpy as np
# import random
# from datetime import datetime, timedelta

# # -----------------------
# # CONFIGURATION
# # -----------------------

# NUM_ACCOUNTS = 5000
# TARGET_TXNS  = 500000
# START_DATE   = datetime(2024, 1, 1)
# DAYS         = 180

# NORMAL_RATIO = 0.60   # 60% normal, 40% mule

# # Original chain parameters (kept from your code)
# NUM_MULE_CHAINS  = 120
# CHAIN_MIN_LEN    = 3
# CHAIN_MAX_LEN    = 6
# RELAY_BURSTS_MIN = 2
# RELAY_BURSTS_MAX = 4

# # New pattern instances — how many of each pattern to generate
# PATTERN_INSTANCES = {
#     "chain"     : 80,
#     "fan"       : 60,
#     "ring"      : 50,
#     "funnel"    : 60,
#     "bipartite" : 40,
# }

# random.seed(42)
# np.random.seed(42)

# # -----------------------
# # ACCOUNTS
# # -----------------------

# accounts        = [f"A{i:04d}" for i in range(NUM_ACCOUNTS)]
# normal_accounts = accounts[:int(NUM_ACCOUNTS * NORMAL_RATIO)]
# mule_accounts   = accounts[int(NUM_ACCOUNTS * NORMAL_RATIO):]
# mule_set        = set(mule_accounts)

# transactions = []

# # -----------------------
# # HELPER FUNCTIONS
# # -----------------------

# def random_timestamp(base_day):
#     return base_day + timedelta(
#         hours=random.randint(0, 23),
#         minutes=random.randint(0, 59),
#         seconds=random.randint(0, 59)
#     )

# def rand_counterparty():
#     return f"C{random.randint(1, 5000):04d}"

# def add_txn(account_id, counterparty, direction, amount, timestamp, label):
#     transactions.append([
#         account_id,
#         counterparty,
#         direction,
#         round(amount, 2),
#         timestamp.strftime("%Y-%m-%d %H:%M:%S"),
#         label
#     ])

# # -----------------------
# # NORMAL ACCOUNT LOGIC
# # (identical to your original)
# # -----------------------

# print("Generating normal account transactions...")

# for acc in normal_accounts:

#     counterparties = [rand_counterparty() for _ in range(random.randint(1, 5))]

#     for week in range(DAYS // 7):

#         weekly_txns = random.randint(3, 10)

#         for _ in range(weekly_txns):

#             day       = START_DATE + timedelta(days=week * 7 + random.randint(0, 6))
#             direction = random.choice(["in", "out"])
#             amount    = round(random.uniform(50, 2000), 2)

#             transactions.append([
#                 acc,
#                 random.choice(counterparties),
#                 direction,
#                 amount,
#                 random_timestamp(day).strftime("%Y-%m-%d %H:%M:%S"),
#                 "normal"
#             ])

# # -----------------------
# # ORIGINAL MULE BURST LOGIC
# # (identical to your original — inflow spike + rapid outflow with externals)
# # -----------------------

# print("Generating mule burst transactions (original logic)...")

# for acc in mule_accounts:

#     bursts = random.randint(2, 4)

#     for _ in range(bursts):

#         burst_start    = START_DATE + timedelta(days=random.randint(0, DAYS - 5))
#         burst_txns     = random.randint(20, 60)
#         counterparties = [rand_counterparty() for _ in range(random.randint(10, 40))]
#         inflow_count   = burst_txns // 2

#         # INFLOW SPIKE
#         for _ in range(inflow_count):
#             day    = burst_start + timedelta(days=random.randint(0, 2))
#             amount = round(random.uniform(5000, 20000), 2)
#             transactions.append([
#                 acc, random.choice(counterparties), "in", amount,
#                 random_timestamp(day).strftime("%Y-%m-%d %H:%M:%S"), "mule"
#             ])

#         # RAPID OUTFLOW
#         for _ in range(burst_txns - inflow_count):
#             day    = burst_start + timedelta(days=random.randint(1, 3))
#             amount = round(random.uniform(4500, 19000), 2)
#             transactions.append([
#                 acc, random.choice(counterparties), "out", amount,
#                 random_timestamp(day).strftime("%Y-%m-%d %H:%M:%S"), "mule"
#             ])

# # -----------------------
# # ORIGINAL MULE-TO-MULE CHAIN LOGIC
# # (identical to your original — linear relay chains)
# # -----------------------

# print("Generating mule-to-mule relay chains (original logic)...")

# random.shuffle(mule_accounts)

# for chain_idx in range(NUM_MULE_CHAINS):

#     chain_len   = random.randint(CHAIN_MIN_LEN, CHAIN_MAX_LEN)
#     chain       = random.sample(mule_accounts, min(chain_len, len(mule_accounts)))
#     chain_start = START_DATE + timedelta(days=random.randint(0, DAYS - 15))

#     for hop_idx in range(len(chain) - 1):
#         sender       = chain[hop_idx]
#         receiver     = chain[hop_idx + 1]
#         hop_day      = chain_start + timedelta(days=hop_idx * random.randint(1, 3))
#         relay_bursts = random.randint(RELAY_BURSTS_MIN, RELAY_BURSTS_MAX)

#         for burst in range(relay_bursts):
#             tx_day = hop_day + timedelta(days=burst)
#             decay  = 0.85 ** hop_idx
#             amount = round(random.uniform(8000, 25000) * decay, 2)

#             transactions.append([
#                 sender, receiver, "out", amount,
#                 random_timestamp(tx_day).strftime("%Y-%m-%d %H:%M:%S"), "mule"
#             ])
#             transactions.append([
#                 receiver, sender, "in", amount,
#                 random_timestamp(tx_day).strftime("%Y-%m-%d %H:%M:%S"), "mule"
#             ])


# # =================================================
# # NEW: 5 NETWORK PATTERN FUNCTIONS
# # Each pattern generates mule-to-mule transactions
# # reflecting real-world money mule network structures.
# # These complement the original chain logic above by
# # adding diverse topologies (fan, ring, funnel, bipartite).
# # =================================================

# def build_chain(mule_pool, burst_start):
#     """
#     A → B → C → D → External
#     Classic layering — money passed down a linear chain.
#     Amount decays at each hop (fees/skimming).
#     """
#     depth = random.randint(3, 6)
#     chain = random.sample(mule_pool, min(depth, len(mule_pool)))
#     if len(chain) < 2:
#         return

#     amount = random.uniform(8000, 25000)

#     # External → first mule
#     add_txn(chain[0], rand_counterparty(), "in", amount,
#             random_timestamp(burst_start), "mule")

#     # Each mule forwards to next
#     for i in range(len(chain) - 1):
#         amount   = amount * random.uniform(0.85, 0.97)
#         out_time = random_timestamp(burst_start + timedelta(days=i + 1))
#         in_time  = random_timestamp(burst_start + timedelta(days=i + 1))
#         add_txn(chain[i],   chain[i+1], "out", amount, out_time, "mule")
#         add_txn(chain[i+1], chain[i],   "in",  amount, in_time,  "mule")

#     # Last mule → external sink
#     add_txn(chain[-1], rand_counterparty(), "out",
#             amount * random.uniform(0.85, 0.97),
#             random_timestamp(burst_start + timedelta(days=len(chain))), "mule")


# def build_fan(mule_pool, burst_start):
#     """
#     Hub → M1, M2, M3 → External
#     Smurfing — large amount split into smaller ones across multiple mules.
#     """
#     n_receivers = random.randint(2, 5)
#     if len(mule_pool) < n_receivers + 1:
#         return

#     members   = random.sample(mule_pool, n_receivers + 1)
#     hub       = members[0]
#     receivers = members[1:]

#     total_amount = random.uniform(20000, 80000)

#     # External → hub
#     add_txn(hub, rand_counterparty(), "in", total_amount,
#             random_timestamp(burst_start), "mule")

#     # Hub splits to receivers
#     splits = np.random.dirichlet(np.ones(n_receivers)) * total_amount
#     for i, recv in enumerate(receivers):
#         amt      = float(splits[i]) * random.uniform(0.88, 0.97)
#         out_time = random_timestamp(burst_start + timedelta(days=random.randint(0, 2)))
#         in_time  = random_timestamp(burst_start + timedelta(days=random.randint(0, 2)))
#         add_txn(hub,  recv, "out", amt, out_time, "mule")
#         add_txn(recv, hub,  "in",  amt, in_time,  "mule")

#         # Each receiver → external
#         add_txn(recv, rand_counterparty(), "out",
#                 amt * random.uniform(0.88, 0.97),
#                 random_timestamp(burst_start + timedelta(days=random.randint(2, 4))),
#                 "mule")


# def build_ring(mule_pool, burst_start):
#     """
#     A → B → C → A (cycles multiple times then exits)
#     Cycling to obscure the money trail.
#     """
#     size = random.randint(3, 5)
#     if len(mule_pool) < size:
#         return

#     ring     = random.sample(mule_pool, size)
#     amount   = random.uniform(10000, 40000)
#     n_cycles = random.randint(2, 4)

#     for cycle in range(n_cycles):
#         for i in range(len(ring)):
#             nxt      = ring[(i + 1) % len(ring)]
#             amount   = amount * random.uniform(0.90, 0.98)
#             out_time = random_timestamp(burst_start + timedelta(days=cycle * 3 + i))
#             in_time  = random_timestamp(burst_start + timedelta(days=cycle * 3 + i))
#             add_txn(ring[i], nxt,     "out", amount, out_time, "mule")
#             add_txn(nxt,     ring[i], "in",  amount, in_time,  "mule")

#     # Exit to external after cycling
#     exit_node = random.choice(ring)
#     add_txn(exit_node, rand_counterparty(), "out",
#             amount * 0.9,
#             random_timestamp(burst_start + timedelta(days=n_cycles * 3 + 1)),
#             "mule")


# def build_funnel(mule_pool, burst_start):
#     """
#     M1, M2, M3 → Aggregator → External
#     Aggregation — multiple mules collect funds then funnel into one aggregator.
#     """
#     n_senders = random.randint(2, 5)
#     if len(mule_pool) < n_senders + 1:
#         return

#     members    = random.sample(mule_pool, n_senders + 1)
#     aggregator = members[0]
#     senders    = members[1:]
#     total      = 0

#     for sender in senders:
#         amt    = random.uniform(5000, 20000)
#         total += amt
#         in_time  = random_timestamp(burst_start)
#         out_time = random_timestamp(burst_start + timedelta(days=random.randint(0, 2)))
#         in_time2 = random_timestamp(burst_start + timedelta(days=random.randint(0, 2)))

#         # External → sender mule
#         add_txn(sender, rand_counterparty(), "in", amt, in_time, "mule")
#         # Sender → aggregator
#         fwd = amt * random.uniform(0.90, 0.97)
#         add_txn(sender,     aggregator, "out", fwd, out_time, "mule")
#         add_txn(aggregator, sender,     "in",  fwd, in_time2, "mule")

#     # Aggregator → external
#     add_txn(aggregator, rand_counterparty(), "out",
#             total * random.uniform(0.85, 0.95),
#             random_timestamp(burst_start + timedelta(days=random.randint(3, 5))),
#             "mule")


# def build_bipartite(mule_pool, burst_start):
#     """
#     Layer1 mules receive → forward to Layer2 mules → exit to external.
#     Two-tier layered network separating collection and distribution.
#     """
#     n_l1 = random.randint(2, 3)
#     n_l2 = random.randint(2, 3)
#     if len(mule_pool) < n_l1 + n_l2:
#         return

#     members = random.sample(mule_pool, n_l1 + n_l2)
#     layer1  = members[:n_l1]
#     layer2  = members[n_l1:]

#     # External → Layer1
#     for m in layer1:
#         amt     = random.uniform(8000, 20000)
#         in_time = random_timestamp(burst_start)
#         add_txn(m, rand_counterparty(), "in", amt, in_time, "mule")

#         # Layer1 → random subset of Layer2
#         targets = random.sample(layer2, random.randint(1, len(layer2)))
#         splits  = np.random.dirichlet(np.ones(len(targets))) * amt
#         for j, t in enumerate(targets):
#             fwd_amt  = float(splits[j]) * random.uniform(0.88, 0.97)
#             out_time = random_timestamp(burst_start + timedelta(days=random.randint(1, 3)))
#             in_time2 = random_timestamp(burst_start + timedelta(days=random.randint(1, 3)))
#             add_txn(m, t, "out", fwd_amt, out_time, "mule")
#             add_txn(t, m, "in",  fwd_amt, in_time2, "mule")

#     # Layer2 → External
#     for m in layer2:
#         amt      = random.uniform(5000, 18000)
#         out_time = random_timestamp(burst_start + timedelta(days=random.randint(3, 6)))
#         add_txn(m, rand_counterparty(), "out", amt, out_time, "mule")


# # -----------------------
# # GENERATE ALL PATTERN INSTANCES
# # -----------------------

# pattern_funcs = {
#     "chain"     : build_chain,
#     "fan"       : build_fan,
#     "ring"      : build_ring,
#     "funnel"    : build_funnel,
#     "bipartite" : build_bipartite,
# }

# print("Generating structured mule network patterns...")
# pattern_counts = {p: 0 for p in pattern_funcs}

# for pattern_name, n_instances in PATTERN_INSTANCES.items():
#     fn = pattern_funcs[pattern_name]
#     for _ in range(n_instances):
#         group_size  = random.randint(4, 10)
#         group       = random.sample(mule_accounts, min(group_size, len(mule_accounts)))
#         burst_start = START_DATE + timedelta(days=random.randint(0, DAYS - 10))
#         fn(group, burst_start)
#         pattern_counts[pattern_name] += 1

# # -----------------------
# # CREATE DATAFRAME
# # -----------------------

# df = pd.DataFrame(
#     transactions,
#     columns=["account_id", "counterparty", "direction", "amount", "timestamp", "label"]
# )

# df = df.sample(frac=1).reset_index(drop=True)

# if len(df) > TARGET_TXNS:
#     df = df.iloc[:TARGET_TXNS]

# df.to_csv("synthetic_mule_transactions.csv", index=False)

# # -----------------------
# # SUMMARY
# # -----------------------

# print("\n=== Dataset Generation Summary ===")
# print(f"Total transactions  : {len(df):,}")
# print(f"Normal accounts     : {len(normal_accounts):,}  ({100*NORMAL_RATIO:.0f}%)")
# print(f"Mule accounts       : {len(mule_accounts):,}  ({100*(1-NORMAL_RATIO):.0f}%)")

# print(f"\nOriginal relay chains generated : {NUM_MULE_CHAINS}")
# print(f"\nNew pattern instances generated:")
# for p, count in pattern_counts.items():
#     print(f"  {p:<12} : {count}")

# mule_txns = df[df["label"] == "mule"]
# m2m       = mule_txns[mule_txns["counterparty"].isin(mule_set)]
# print(f"\nMule-to-mule transactions : {len(m2m):,}  ← must be > 0 for BFS to work")
# print(f"\nLabel distribution:")
# print(df["label"].value_counts())
# print(f"\nSaved → synthetic_mule_transactions.csv")