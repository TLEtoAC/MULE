"""
DETECTRA Enhanced Dataset Generator v2
Generates synthetic_mule_transactions.csv, accounts.csv, mule_chains.csv, sar_reports.csv
with all required columns for the enhanced platform.
"""
import pandas as pd
import numpy as np
import random
import os
from datetime import datetime, timedelta

# Always write output to project root (one level up from this script)
OUT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

random.seed(42)
np.random.seed(42)

# ── Config ────────────────────────────────────────────────────────────────────
NUM_ACCOUNTS   = 5000
TARGET_TXNS    = 500000
START_DATE     = datetime(2024, 1, 1)
DAYS           = 180
NORMAL_RATIO   = 0.8
NUM_MULE_CHAINS = 120
CHAIN_MIN_LEN  = 3
CHAIN_MAX_LEN  = 6

# ── Indian banking reference data ─────────────────────────────────────────────
BANKS = [
    "State Bank of India", "HDFC Bank", "ICICI Bank", "Axis Bank",
    "Punjab National Bank", "Bank of Baroda", "Canara Bank", "Kotak Mahindra Bank",
    "IndusInd Bank", "Yes Bank"
]
CITIES = [
    "Mumbai", "Delhi", "Bengaluru", "Chennai", "Hyderabad",
    "Kolkata", "Pune", "Ahmedabad", "Jaipur", "Lucknow",
    "Surat", "Nagpur", "Indore", "Bhopal", "Patna"
]
BRANCHES = ["Main Branch", "City Branch", "Commercial Branch", "Industrial Branch", "Suburban Branch"]
KYC_STATUSES = ["Full KYC", "Partial KYC", "Pending KYC", "KYC Expired"]
TYPOLOGIES = ["fan-in", "fan-out", "layering", "rapid-pass-through", "circular-flow"]
SUSPICION_REASONS = [
    "Rapid fund movement with no business justification",
    "Multiple small transactions below reporting threshold",
    "Funds received from high-risk jurisdiction",
    "Unusual transaction velocity for account profile",
    "Circular fund flow detected",
    "Structuring pattern to avoid CTR",
    "Dormant account suddenly active with large flows",
    "Multiple counterparties in short time window",
]
RBI_RULES = [
    "PMLA 2002 Sec 12 - Reporting obligation",
    "RBI Master Direction 2016 - KYC norms",
    "FIU-IND CTR threshold ₹10L",
    "FATF Recommendation 16 - Wire transfers",
    "RBI Circular DBR.AML.BC 2019 - Structuring",
    "PMLA Rule 3 - Suspicious transaction reporting",
]
CASE_STATUSES = ["open", "under_review", "escalated", "closed"]
ALERT_SEVERITIES = ["low", "medium", "high", "critical"]
RISK_LEVELS = ["low", "medium", "high", "critical"]

accounts_list = [f"A{i:04d}" for i in range(NUM_ACCOUNTS)]
normal_accounts = accounts_list[:int(NUM_ACCOUNTS * NORMAL_RATIO)]
mule_accounts   = accounts_list[int(NUM_ACCOUNTS * NORMAL_RATIO):]

# Assign bank/branch/city per account
account_meta = {}
for acc in accounts_list:
    account_meta[acc] = {
        "bank_name":   random.choice(BANKS),
        "branch_name": random.choice(BRANCHES),
        "city":        random.choice(CITIES),
        "kyc_status":  random.choice(KYC_STATUSES) if acc in mule_accounts else random.choices(KYC_STATUSES, weights=[70, 15, 10, 5])[0],
        "account_open_date": (START_DATE - timedelta(days=random.randint(30, 1800))).strftime("%Y-%m-%d"),
    }

def random_timestamp(base_day):
    return base_day + timedelta(hours=random.randint(0,23), minutes=random.randint(0,59), seconds=random.randint(0,59))

def rand_counterparty():
    return f"C{random.randint(1,5000):04d}"

transactions = []

# ── Normal accounts ───────────────────────────────────────────────────────────
for acc in normal_accounts:
    counterparties = [rand_counterparty() for _ in range(random.randint(1,5))]
    for week in range(DAYS//7):
        for _ in range(random.randint(3,10)):
            day = START_DATE + timedelta(days=week*7 + random.randint(0,6))
            direction = random.choice(["in","out"])
            amount = round(random.uniform(50,2000),2)
            anomaly = round(random.uniform(0.0, 0.25), 4)
            transactions.append({
                "account_id": acc,
                "counterparty": random.choice(counterparties),
                "direction": direction,
                "amount": amount,
                "timestamp": random_timestamp(day).strftime("%Y-%m-%d %H:%M:%S"),
                "label": "normal",
                "from_bank_name": account_meta[acc]["bank_name"],
                "to_bank_name": random.choice(BANKS),
                "from_branch_name": account_meta[acc]["branch_name"],
                "to_branch_name": random.choice(BRANCHES),
                "from_city": account_meta[acc]["city"],
                "to_city": random.choice(CITIES),
                "from_kyc_status": account_meta[acc]["kyc_status"],
                "to_kyc_status": random.choice(KYC_STATUSES),
                "from_account_open_date": account_meta[acc]["account_open_date"],
                "to_account_open_date": (START_DATE - timedelta(days=random.randint(30,1800))).strftime("%Y-%m-%d"),
                "chain_id": None,
                "chain_position": None,
                "anomaly_score": anomaly,
                "graph_risk_score": round(random.uniform(0.0, 0.2), 4),
                "final_risk_score": round(anomaly * 0.5, 4),
                "risk_level": "low",
                "suspicion_reason": None,
                "rbi_rule_triggered": None,
                "case_status": None,
                "alert_severity": None,
            })

# ── Mule accounts ─────────────────────────────────────────────────────────────
chain_counter = 1
mule_chain_records = []

for acc in mule_accounts:
    for _ in range(random.randint(2,4)):
        burst_start = START_DATE + timedelta(days=random.randint(0, DAYS-5))
        burst_txns  = random.randint(20,60)
        counterparties = [rand_counterparty() for _ in range(random.randint(10,40))]
        inflow_count = burst_txns // 2
        anomaly = round(random.uniform(0.6, 0.95), 4)
        graph_risk = round(random.uniform(0.5, 0.9), 4)
        final_risk = round((anomaly + graph_risk) / 2, 4)
        risk_level = "critical" if final_risk > 0.8 else "high" if final_risk > 0.6 else "medium"
        suspicion = random.choice(SUSPICION_REASONS)
        rbi_rule  = random.choice(RBI_RULES)
        case_st   = random.choice(CASE_STATUSES)
        severity  = "critical" if final_risk > 0.8 else "high" if final_risk > 0.6 else "medium"

        for i in range(inflow_count):
            day = burst_start + timedelta(days=random.randint(0,2))
            transactions.append({
                "account_id": acc,
                "counterparty": random.choice(counterparties),
                "direction": "in",
                "amount": round(random.uniform(5000,20000),2),
                "timestamp": random_timestamp(day).strftime("%Y-%m-%d %H:%M:%S"),
                "label": "mule",
                "from_bank_name": random.choice(BANKS),
                "to_bank_name": account_meta[acc]["bank_name"],
                "from_branch_name": random.choice(BRANCHES),
                "to_branch_name": account_meta[acc]["branch_name"],
                "from_city": random.choice(CITIES),
                "to_city": account_meta[acc]["city"],
                "from_kyc_status": random.choice(KYC_STATUSES),
                "to_kyc_status": account_meta[acc]["kyc_status"],
                "from_account_open_date": (START_DATE - timedelta(days=random.randint(30,1800))).strftime("%Y-%m-%d"),
                "to_account_open_date": account_meta[acc]["account_open_date"],
                "chain_id": chain_counter,
                "chain_position": i,
                "anomaly_score": anomaly,
                "graph_risk_score": graph_risk,
                "final_risk_score": final_risk,
                "risk_level": risk_level,
                "suspicion_reason": suspicion,
                "rbi_rule_triggered": rbi_rule,
                "case_status": case_st,
                "alert_severity": severity,
            })

        for i in range(burst_txns - inflow_count):
            day = burst_start + timedelta(days=random.randint(1,3))
            transactions.append({
                "account_id": acc,
                "counterparty": random.choice(counterparties),
                "direction": "out",
                "amount": round(random.uniform(4500,19000),2),
                "timestamp": random_timestamp(day).strftime("%Y-%m-%d %H:%M:%S"),
                "label": "mule",
                "from_bank_name": account_meta[acc]["bank_name"],
                "to_bank_name": random.choice(BANKS),
                "from_branch_name": account_meta[acc]["branch_name"],
                "to_branch_name": random.choice(BRANCHES),
                "from_city": account_meta[acc]["city"],
                "to_city": random.choice(CITIES),
                "from_kyc_status": account_meta[acc]["kyc_status"],
                "to_kyc_status": random.choice(KYC_STATUSES),
                "from_account_open_date": account_meta[acc]["account_open_date"],
                "to_account_open_date": (START_DATE - timedelta(days=random.randint(30,1800))).strftime("%Y-%m-%d"),
                "chain_id": chain_counter,
                "chain_position": inflow_count + i,
                "anomaly_score": anomaly,
                "graph_risk_score": graph_risk,
                "final_risk_score": final_risk,
                "risk_level": risk_level,
                "suspicion_reason": suspicion,
                "rbi_rule_triggered": rbi_rule,
                "case_status": case_st,
                "alert_severity": severity,
            })
        chain_counter += 1

# ── Mule-to-mule chains ───────────────────────────────────────────────────────
random.shuffle(mule_accounts)
for chain_idx in range(NUM_MULE_CHAINS):
    chain_len   = random.randint(CHAIN_MIN_LEN, CHAIN_MAX_LEN)
    chain       = random.sample(mule_accounts, min(chain_len, len(mule_accounts)))
    chain_start = START_DATE + timedelta(days=random.randint(0, DAYS-15))
    typology    = random.choice(TYPOLOGIES)
    total_amount = 0

    for hop_idx in range(len(chain)-1):
        sender   = chain[hop_idx]
        receiver = chain[hop_idx+1]
        hop_day  = chain_start + timedelta(days=hop_idx * random.randint(1,3))
        decay    = 0.85 ** hop_idx
        amount   = round(random.uniform(8000,25000) * decay, 2)
        total_amount += amount
        anomaly  = round(random.uniform(0.7, 0.98), 4)
        graph_risk = round(random.uniform(0.65, 0.95), 4)
        final_risk = round((anomaly + graph_risk) / 2, 4)
        risk_level = "critical" if final_risk > 0.8 else "high"
        suspicion  = random.choice(SUSPICION_REASONS)
        rbi_rule   = random.choice(RBI_RULES)
        case_st    = random.choice(CASE_STATUSES)
        severity   = "critical" if final_risk > 0.8 else "high"

        for burst in range(random.randint(2,4)):
            tx_day = hop_day + timedelta(days=burst)
            for direction, src, dst in [("out", sender, receiver), ("in", receiver, sender)]:
                transactions.append({
                    "account_id": src,
                    "counterparty": dst,
                    "direction": direction,
                    "amount": amount,
                    "timestamp": random_timestamp(tx_day).strftime("%Y-%m-%d %H:%M:%S"),
                    "label": "mule",
                    "from_bank_name": account_meta[src]["bank_name"],
                    "to_bank_name": account_meta[dst]["bank_name"],
                    "from_branch_name": account_meta[src]["branch_name"],
                    "to_branch_name": account_meta[dst]["branch_name"],
                    "from_city": account_meta[src]["city"],
                    "to_city": account_meta[dst]["city"],
                    "from_kyc_status": account_meta[src]["kyc_status"],
                    "to_kyc_status": account_meta[dst]["kyc_status"],
                    "from_account_open_date": account_meta[src]["account_open_date"],
                    "to_account_open_date": account_meta[dst]["account_open_date"],
                    "chain_id": chain_counter + chain_idx,
                    "chain_position": hop_idx,
                    "anomaly_score": anomaly,
                    "graph_risk_score": graph_risk,
                    "final_risk_score": final_risk,
                    "risk_level": risk_level,
                    "suspicion_reason": suspicion,
                    "rbi_rule_triggered": rbi_rule,
                    "case_status": case_st,
                    "alert_severity": severity,
                })

    # Record mule chain
    linked_banks = list(set([account_meta[a]["bank_name"] for a in chain]))
    mule_chain_records.append({
        "chain_id": chain_counter + chain_idx,
        "entry_account": chain[0],
        "exit_account": chain[-1],
        "chain_length": len(chain),
        "total_amount": round(total_amount, 2),
        "chain_risk_score": round(random.uniform(0.7, 0.99), 4),
        "typology": typology,
        "linked_banks": "|".join(linked_banks),
        "case_status": random.choice(CASE_STATUSES),
    })

# ── Build DataFrames ──────────────────────────────────────────────────────────
df = pd.DataFrame(transactions)
df = df.sample(frac=1).reset_index(drop=True)
if len(df) > TARGET_TXNS:
    df = df.iloc[:TARGET_TXNS]
df.to_csv(os.path.join(OUT_DIR, "synthetic_mule_transactions.csv"), index=False)
print(f"✓ transactions: {len(df):,} rows")

# accounts.csv
accounts_df = pd.DataFrame([
    {
        "account_id": acc,
        "label": "mule" if acc in mule_accounts else "normal",
        "bank_name": account_meta[acc]["bank_name"],
        "branch_name": account_meta[acc]["branch_name"],
        "city": account_meta[acc]["city"],
        "kyc_status": account_meta[acc]["kyc_status"],
        "account_open_date": account_meta[acc]["account_open_date"],
        "risk_level": random.choice(["high","critical"]) if acc in mule_accounts else "low",
        "is_flagged": acc in mule_accounts,
    }
    for acc in accounts_list
])
accounts_df.to_csv(os.path.join(OUT_DIR, "accounts.csv"), index=False)
print(f"✓ accounts: {len(accounts_df):,} rows")

# mule_chains.csv
mule_chains_df = pd.DataFrame(mule_chain_records)
mule_chains_df.to_csv(os.path.join(OUT_DIR, "mule_chains.csv"), index=False)
print(f"✓ mule_chains: {len(mule_chains_df):,} rows")

# sar_reports.csv
sar_records = []
for i, chain in enumerate(mule_chain_records[:50]):
    sar_records.append({
        "sar_id": f"SAR-{2024}-{i+1:04d}",
        "chain_id": chain["chain_id"],
        "account_id": chain["entry_account"],
        "report_reason": random.choice(SUSPICION_REASONS),
        "severity": "critical" if chain["chain_risk_score"] > 0.85 else "high" if chain["chain_risk_score"] > 0.7 else "medium",
        "status": random.choice(["draft","submitted","acknowledged","closed"]),
        "generated_date": (START_DATE + timedelta(days=random.randint(90,180))).strftime("%Y-%m-%d"),
        "rbi_rule_triggered": random.choice(RBI_RULES),
        "total_amount": chain["total_amount"],
        "typology": chain["typology"],
    })
sar_df = pd.DataFrame(sar_records)
sar_df.to_csv(os.path.join(OUT_DIR, "sar_reports.csv"), index=False)
print(f"✓ sar_reports: {len(sar_df):,} rows")
print(f"\nDataset generation complete. Files written to: {OUT_DIR}")
