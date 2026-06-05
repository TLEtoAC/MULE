import sqlite3
import os

db_path = os.path.join(os.path.dirname(__file__), '..', '..', '..', 'web', 'src', 'features', 'banks', 'bank_section', 'data', 'sbi', 'sbi_mule.db')
conn = sqlite3.connect(db_path)
conn.row_factory = sqlite3.Row
c = conn.cursor()

tables = c.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
print("Tables:", [t[0] for t in tables])

r = c.execute("SELECT * FROM accounts LIMIT 1").fetchone()
print("\nacc cols:", list(r.keys()))
print(dict(r))

r2 = c.execute("SELECT * FROM risk_scores LIMIT 1").fetchone()
print("\nrisk cols:", list(r2.keys()))
print(dict(r2))

r3 = c.execute("SELECT * FROM transactions LIMIT 1").fetchone()
print("\ntx cols:", list(r3.keys()))
print(dict(r3))

print("\nTotal accounts:", c.execute("SELECT COUNT(*) FROM accounts").fetchone()[0])
print("Total risk_scores:", c.execute("SELECT COUNT(*) FROM risk_scores").fetchone()[0])
print("Total transactions:", c.execute("SELECT COUNT(*) FROM transactions").fetchone()[0])
print("Mule count:", c.execute("SELECT COUNT(*) FROM risk_scores WHERE is_mule=1").fetchone()[0])

conn.close()
