import sqlite3
import os

db_path = os.path.join(os.path.dirname(__file__), '..', '..', '..', 'web', 'src', 'features', 'banks', 'bank_section', 'data', 'sbi', 'sbi_mule.db')
conn = sqlite3.connect(db_path)
conn.row_factory = sqlite3.Row
c = conn.cursor()

for t in ['alerts', 'notifications', 'custom_rules', 'cases']:
    r = c.execute(f"PRAGMA table_info({t})").fetchall()
    print(t, [x['name'] for x in r])

conn.close()
