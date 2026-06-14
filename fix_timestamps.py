"""
fix_timestamps.py
Strips microseconds from the 'timestamp' column of latest_dataset.csv
so it matches the format used in synthetic_mule_transactions_d2.csv
i.e.  2023-01-01 01:07:09.954071  →  2023-01-01 01:07:09
"""

import pandas as pd

INPUT  = "latest_dataset.csv"
OUTPUT = "latest_dataset.csv"          # overwrite in-place; change if you want a backup

df = pd.read_csv(INPUT)

# Parse with microseconds, then format without them
df["timestamp"] = (
    pd.to_datetime(df["timestamp"])
    .dt.strftime("%Y-%m-%d %H:%M:%S")
)

df.to_csv(OUTPUT, index=False)
print(f"Done — timestamps fixed in '{OUTPUT}'")
print(df["timestamp"].head(3).to_string(index=False))
