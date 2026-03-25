"""
Database Initialization Script for Bank Section
Imports from Data/Engineered/<BANK>_Engineered.csv (full dataset)
and Data/FinalRiskScores/Customer_Risk_Report.csv
"""
import sqlite3
import json
import os
import sys
import hashlib
import pandas as pd
from datetime import datetime

BANK_SECTION_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(BANK_SECTION_DIR)
CONFIG_DIR = os.path.join(BANK_SECTION_DIR, "config", "banks")
DATA_DIR = os.path.join(BANK_SECTION_DIR, "data")

BANK_NAME_MAP = {
    "sbi": "SBI",
    "hdfc": "HDFC",
    "axis": "AXIS",
    "pnb": "PNB",
    "bom": "BOM",
}


def get_all_bank_configs():
    configs = []
    for fname in os.listdir(CONFIG_DIR):
        if fname.endswith(".json"):
            with open(os.path.join(CONFIG_DIR, fname), "r") as f:
                configs.append(json.load(f))
    return configs


def create_schema(conn):
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS accounts (
            account_id TEXT PRIMARY KEY,
            customer_id TEXT,
            name TEXT,
            phone_number TEXT,
            account_type TEXT,
            account_status TEXT,
            balance_after REAL,
            branch_code TEXT,
            risk_score REAL,
            risk_category TEXT,
            dob TEXT,
            gender TEXT,
            occupation TEXT,
            income REAL,
            address_city TEXT,
            address_state TEXT,
            email TEXT,
            pan TEXT,
            aadhaar TEXT,
            account_opening_date TEXT,
            last_transaction_date TEXT,
            branch_location TEXT,
            kyc_level TEXT,
            aml_risk_score REAL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS risk_scores (
            account_id TEXT PRIMARY KEY,
            source_bank TEXT,
            risk_score REAL,
            risk_tier TEXT,
            primary_reason TEXT,
            is_mule INTEGER,
            community_id INTEGER,
            total_debit REAL,
            net_flow REAL,
            FOREIGN KEY (account_id) REFERENCES accounts(account_id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS transactions (
            tx_id INTEGER PRIMARY KEY AUTOINCREMENT,
            account_id TEXT,
            transaction_id TEXT,
            counterparty TEXT,
            direction TEXT,
            amount REAL,
            timestamp TEXT,
            label TEXT,
            payment_system TEXT,
            txn_type TEXT,
            purpose_code TEXT,
            location TEXT,
            FOREIGN KEY (account_id) REFERENCES accounts(account_id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS cases (
            case_id INTEGER PRIMARY KEY AUTOINCREMENT,
            account_id TEXT,
            chain_id INTEGER,
            status TEXT DEFAULT 'new',
            severity TEXT DEFAULT 'medium',
            assigned_to TEXT,
            created_at TEXT,
            updated_at TEXT,
            notes TEXT,
            typology TEXT,
            total_amount REAL,
            FOREIGN KEY (account_id) REFERENCES accounts(account_id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS alerts (
            alert_id INTEGER PRIMARY KEY AUTOINCREMENT,
            account_id TEXT,
            alert_type TEXT,
            severity TEXT DEFAULT 'medium',
            message TEXT,
            is_read INTEGER DEFAULT 0,
            created_at TEXT,
            risk_magnitude REAL DEFAULT 0,
            FOREIGN KEY (account_id) REFERENCES accounts(account_id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS notifications (
            notif_id INTEGER PRIMARY KEY AUTOINCREMENT,
            type TEXT,
            title TEXT,
            message TEXT,
            severity TEXT DEFAULT 'info',
            is_read INTEGER DEFAULT 0,
            created_at TEXT,
            related_case_id INTEGER,
            related_account_id TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS custom_rules (
            rule_id INTEGER PRIMARY KEY AUTOINCREMENT,
            rule_name TEXT,
            field TEXT,
            operator TEXT,
            threshold REAL,
            severity TEXT DEFAULT 'high',
            is_active INTEGER DEFAULT 1,
            created_by TEXT,
            created_at TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS analyst_feedback (
            feedback_id INTEGER PRIMARY KEY AUTOINCREMENT,
            account_id TEXT,
            alert_id INTEGER,
            case_id INTEGER,
            verdict TEXT,
            comment TEXT,
            analyst_name TEXT,
            created_at TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS audit_log (
            log_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_email TEXT,
            action TEXT,
            target_type TEXT,
            target_id TEXT,
            details TEXT,
            ip_address TEXT,
            timestamp TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE,
            password_hash TEXT,
            name TEXT,
            role TEXT DEFAULT 'analyst',
            is_active INTEGER DEFAULT 1,
            created_at TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS rbi_directives (
            id TEXT PRIMARY KEY,
            subject TEXT NOT NULL,
            body TEXT,
            priority TEXT DEFAULT 'Medium',
            due_date TEXT,
            status TEXT DEFAULT 'Sent',
            sent_at TEXT,
            acknowledged_at TEXT
        )
    """)

    conn.commit()


def import_from_engineered(conn, bank_id, chunksize=100000):
    """
    Single-pass import: accounts (deduplicated) + transactions from Engineered CSV.
    Uses pandas to_sql for bulk inserts — much faster than row-by-row.
    """
    bank_upper = BANK_NAME_MAP[bank_id]
    eng_path = os.path.join(PROJECT_ROOT, "Data", "Engineered", f"{bank_upper}_Engineered.csv")

    if not os.path.exists(eng_path):
        print(f"  ⚠ Engineered CSV not found: {eng_path}")
        return 0, 0

    ACCOUNT_COLS = [
        "AccountID", "CustomerID", "Name", "PhoneNumber", "AccountType",
        "AccountStatus", "BalanceAfter", "BranchCode", "RiskScore", "RiskCategory",
        "DOB", "Gender", "Occupation", "Income", "Address_City", "Address_State",
        "Email", "PAN", "Aadhaar", "AccountOpeningDate", "LastTransactionDate",
        "BranchLocation", "KYCLevel", "AML_RiskScore"
    ]
    TX_COLS = [
        "AccountID", "transaction_id", "CounterpartyAccount", "TxnType",
        "Amount", "transaction_timestamp", "Label", "payment_system",
        "PurposeCode", "Location"
    ]

    acc_frames = []
    tx_count = 0

    print(f"  [pass] Reading CSV in chunks of {chunksize:,}...")
    for i, chunk in enumerate(pd.read_csv(eng_path, chunksize=chunksize, low_memory=False)):
        # Fix BOM gender column whitespace
        chunk.columns = [c.strip() for c in chunk.columns]

        # ── Accounts (first occurrence per AccountID) ──
        acc_sub = chunk[[c for c in ACCOUNT_COLS if c in chunk.columns]].copy()
        acc_sub = acc_sub.drop_duplicates(subset=["AccountID"])
        acc_frames.append(acc_sub)

        # ── Transactions ──
        tx_sub = chunk[[c for c in TX_COLS if c in chunk.columns]].copy()
        tx_sub["direction"] = tx_sub["TxnType"].apply(
            lambda x: "in" if str(x).strip().lower() in ("credit", "cr", "in") else "out"
        )
        tx_sub = tx_sub.rename(columns={
            "AccountID": "account_id",
            "transaction_id": "transaction_id",
            "CounterpartyAccount": "counterparty",
            "Amount": "amount",
            "transaction_timestamp": "timestamp",
            "Label": "label",
            "payment_system": "payment_system",
            "TxnType": "txn_type",
            "PurposeCode": "purpose_code",
            "Location": "location",
        })
        tx_sub.to_sql("transactions", conn, if_exists="append", index=False)
        tx_count += len(tx_sub)
        print(f"    chunk {i+1}: {tx_count:,} transactions imported")

    # ── Deduplicate accounts across all chunks ──
    print(f"  [accounts] Deduplicating...")
    all_acc = pd.concat(acc_frames, ignore_index=True)
    all_acc = all_acc.drop_duplicates(subset=["AccountID"], keep="first")
    all_acc = all_acc.rename(columns={
        "AccountID": "account_id", "CustomerID": "customer_id", "Name": "name",
        "PhoneNumber": "phone_number", "AccountType": "account_type",
        "AccountStatus": "account_status", "BalanceAfter": "balance_after",
        "BranchCode": "branch_code", "RiskScore": "risk_score",
        "RiskCategory": "risk_category", "DOB": "dob", "Gender": "gender",
        "Occupation": "occupation", "Income": "income",
        "Address_City": "address_city", "Address_State": "address_state",
        "Email": "email", "PAN": "pan", "Aadhaar": "aadhaar",
        "AccountOpeningDate": "account_opening_date",
        "LastTransactionDate": "last_transaction_date",
        "BranchLocation": "branch_location", "KYCLevel": "kyc_level",
        "AML_RiskScore": "aml_risk_score",
    })
    all_acc.to_sql("accounts", conn, if_exists="replace", index=False)
    acc_count = len(all_acc)
    print(f"  [accounts] {acc_count:,} unique accounts imported")

    return acc_count, tx_count


def import_risk_scores(conn, bank_id):
    risk_path = os.path.join(PROJECT_ROOT, "Data", "FinalRiskScores", "Customer_Risk_Report.csv")
    if not os.path.exists(risk_path):
        print(f"  ⚠ Risk report not found")
        return 0

    df = pd.read_csv(risk_path)
    bank_upper = BANK_NAME_MAP[bank_id]
    filtered = df[df["Source_Bank"].str.upper() == bank_upper]

    col_map = {
        "AccountID": "account_id",
        "Source_Bank": "source_bank",
        "Risk_Score": "risk_score",
        "Risk_Tier": "risk_tier",
        "Primary_Reason": "primary_reason",
        "is_mule": "is_mule",
        "Community_ID": "community_id",
        "Total_Debit": "total_debit",
        "Net_Flow": "net_flow",
    }
    filtered = filtered.rename(columns=col_map)
    filtered = filtered[[c for c in col_map.values() if c in filtered.columns]]
    filtered.to_sql("risk_scores", conn, if_exists="replace", index=False)
    return len(filtered)


def generate_alerts(conn, config):
    cursor = conn.cursor()
    now = datetime.now().isoformat()
    threshold = config["default_thresholds"]["high_value_tx"]

    # Clear old alerts
    cursor.execute("DELETE FROM alerts")

    # Mule alerts from risk_scores
    cursor.execute("""
        INSERT INTO alerts (account_id, alert_type, severity, message, created_at, risk_magnitude)
        SELECT r.account_id, 'high_risk_mule', 'critical',
               'Account flagged as potential mule (Risk Score: ' || ROUND(r.risk_score, 2) ||
               ', Reason: ' || COALESCE(r.primary_reason, 'N/A') || ')',
               ?, r.risk_score
        FROM risk_scores r WHERE r.is_mule = 1
    """, (now,))

    # High-value transaction alerts
    cursor.execute(f"""
        INSERT INTO alerts (account_id, alert_type, severity, message, created_at, risk_magnitude)
        SELECT t.account_id, 'high_value_tx', 'high',
               'High-value transaction of ₹' || CAST(ROUND(t.amount, 2) AS TEXT) || ' detected',
               ?, t.amount
        FROM transactions t WHERE t.amount >= ?
    """, (now, threshold))

    conn.commit()
    cursor.execute("SELECT COUNT(*) FROM alerts")
    return cursor.fetchone()[0]


def create_default_users(conn, bank_id):
    now = datetime.now().isoformat()
    users = [
        (f"admin@{bank_id}.detectra.in",
         hashlib.sha256(f"admin_{bank_id}_2024".encode()).hexdigest(),
         f"{bank_id.upper()} Admin", "admin"),
        (f"analyst@{bank_id}.detectra.in",
         hashlib.sha256(f"analyst_{bank_id}_2024".encode()).hexdigest(),
         f"{bank_id.upper()} Analyst", "analyst"),
        (f"supervisor@{bank_id}.detectra.in",
         hashlib.sha256(f"supervisor_{bank_id}_2024".encode()).hexdigest(),
         f"{bank_id.upper()} Supervisor", "supervisor"),
    ]
    for email, pw_hash, name, role in users:
        try:
            conn.execute(
                "INSERT INTO users (email, password_hash, name, role, is_active, created_at) VALUES (?,?,?,?,1,?)",
                (email, pw_hash, name, role, now)
            )
        except Exception:
            pass
    conn.commit()


def init_bank(config):
    bank_id = config["bank_id"]
    display = config["display_name"]
    db_abs_path = os.path.join(BANK_SECTION_DIR, config["db_path"])
    os.makedirs(os.path.dirname(db_abs_path), exist_ok=True)

    print(f"\n{'='*60}")
    print(f"  Initializing: {display} ({bank_id})")
    print(f"  Database: {db_abs_path}")
    print(f"{'='*60}")

    # Wipe and recreate
    if os.path.exists(db_abs_path):
        os.remove(db_abs_path)
        print(f"  ✓ Old database removed")

    conn = sqlite3.connect(db_abs_path)

    print("  [1/5] Creating schema...")
    create_schema(conn)

    print("  [2/5] Importing accounts + transactions from Engineered CSV...")
    acc_count, tx_count = import_from_engineered(conn, bank_id)
    print(f"        → {acc_count:,} accounts, {tx_count:,} transactions")

    print("  [3/5] Importing risk scores...")
    risk_count = import_risk_scores(conn, bank_id)
    print(f"        → {risk_count:,} risk records")

    print("  [4/5] Generating alerts...")
    alert_count = generate_alerts(conn, config)
    print(f"        → {alert_count:,} alerts generated")

    print("  [5/5] Creating default users...")
    create_default_users(conn, bank_id)
    print(f"        → admin / analyst / supervisor users created")

    conn.close()
    print(f"\n  ✓ {display} complete!\n")


def main():
    print("\n" + "=" * 60)
    print("  DETECTRA BANK SECTION - DATABASE INITIALIZATION")
    print("=" * 60)

    # Allow targeting a single bank: python init_db.py sbi
    target = sys.argv[1].lower() if len(sys.argv) > 1 else None

    configs = get_all_bank_configs()
    if not configs:
        print("No bank configurations found!")
        sys.exit(1)

    if target:
        configs = [c for c in configs if c["bank_id"] == target]
        if not configs:
            print(f"Bank '{target}' not found. Available: {[c['bank_id'] for c in get_all_bank_configs()]}")
            sys.exit(1)

    print(f"\nInitializing {len(configs)} bank(s):")
    for c in configs:
        print(f"  • {c['display_name']} ({c['bank_id']})")

    for config in configs:
        init_bank(config)

    print("\n" + "=" * 60)
    print("  ALL BANKS INITIALIZED SUCCESSFULLY")
    print("=" * 60)
    print("\nDefault credentials:")
    for c in configs:
        bid = c["bank_id"]
        print(f"  {c['display_name']}:")
        print(f"    admin@{bid}.detectra.in    / admin_{bid}_2024")
        print(f"    analyst@{bid}.detectra.in  / analyst_{bid}_2024")
    print()


if __name__ == "__main__":
    main()
