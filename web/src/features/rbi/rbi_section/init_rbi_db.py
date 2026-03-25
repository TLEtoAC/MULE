import sqlite3
import os
import json
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), 'data', 'rbi.db')

def init_db():
    if not os.path.exists(os.path.dirname(DB_PATH)):
        os.makedirs(os.path.dirname(DB_PATH))

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # 1. Global Policies Table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS global_policies (
        id TEXT PRIMARY KEY,
        name TEXT,
        description TEXT,
        status TEXT, -- Draft, Active, Retired
        created_at TIMESTAMP,
        updated_at TIMESTAMP
    )
    ''')

    # 2. STR Reports Table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS str_reports (
        id TEXT PRIMARY KEY,
        bank_id TEXT,
        account_id TEXT,
        reason TEXT,
        priority TEXT, -- Low, High, Critical
        fiu_filed_at TIMESTAMP,
        status TEXT, -- Received, Reviewed, Filed
        created_at TIMESTAMP
    )
    ''')

    # 3. System Audit Table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS system_audit_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        action TEXT,
        actor TEXT,
        bank_id TEXT,
        details TEXT,
        timestamp TIMESTAMP
    )
    ''')

    # 4. Bank Entities Table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS bank_entities (
        id TEXT PRIMARY KEY,
        name TEXT,
        compliance_score REAL,
        last_audit_date DATE,
        status TEXT
    )
    ''')

    # 5. Directives Table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS directives (
        id TEXT PRIMARY KEY,
        bank_id TEXT NOT NULL,
        subject TEXT NOT NULL,
        body TEXT NOT NULL,
        priority TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'Sent',
        sent_at TIMESTAMP NOT NULL,
        acknowledged_at TIMESTAMP,
        due_date DATE NOT NULL
    )
    ''')

    # 6. Escalations Table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS escalations (
        id TEXT PRIMARY KEY,
        bank_id TEXT NOT NULL,
        account_id TEXT NOT NULL,
        case_summary TEXT NOT NULL,
        severity TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'Open',
        assigned_officer TEXT NOT NULL,
        escalated_at TIMESTAMP NOT NULL,
        resolved_at TIMESTAMP,
        resolution_notes TEXT,
        source_case_id TEXT
    )
    ''')

    # SEED DATA
    policies = [
        ('POL-001', 'High-Velocity Threshold', 'Flag accounts with >10 transactions in 1 hour across all banks.', 'Active', datetime.now(), datetime.now()),
        ('POL-002', 'Inter-Bank Mule Hop', 'Detect Axis -> SBI -> HDFC chain within 48 hours.', 'Active', datetime.now(), datetime.now()),
        ('POL-003', 'Low-Balance Sudden Inflow', 'Flag dormant accounts receiving >1L in a single day.', 'Draft', datetime.now(), datetime.now()),
    ]
    cursor.executemany("INSERT OR REPLACE INTO global_policies VALUES (?,?,?,?,?,?)", policies)

    banks = [
        ('axis', 'Axis Bank', 88.5, '2024-03-24', 'online'),
        ('bom', 'Bank of Maharashtra', 92.0, '2024-03-24', 'online'),
        ('hdfc', 'HDFC Bank', 85.2, '2024-03-24', 'online'),
        ('pnb', 'Punjab National Bank', 79.8, '2024-03-24', 'online'),
        ('sbi', 'State Bank of India', 94.6, '2024-03-24', 'online'),
    ]
    cursor.executemany("INSERT OR REPLACE INTO bank_entities VALUES (?,?,?,?,?)", banks)

    conn.commit()
    conn.close()
    print(f"RBI Database initialized at {DB_PATH}")

if __name__ == '__main__':
    init_db()
