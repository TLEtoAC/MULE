"""
match_timestamps.py
====================
Rescale & reformat the 'timestamp' column of one or more input CSVs so that
they match the time-range and format used in synthetic_mule_transactions_d2.csv.

What it does
------------
1. Reads the reference file (synthetic_mule_transactions_d2.csv) and extracts
   its [min_ts, max_ts] window.
2. For each input CSV it:
   a. Auto-detects the timestamp column (looks for a column named 'timestamp',
      case-insensitive; falls back to the first datetime-parseable column).
   b. Parses all timestamps (handles multiple common formats automatically).
   c. Linearly maps the input [min_ts, max_ts] -> reference [min_ts, max_ts]
      so the relative spacing between events is perfectly preserved.
   d. Writes the result to  <original_stem>_ts_matched.csv  in the same
      directory as the input file (use --inplace to overwrite instead).

Usage
-----
# One file
python match_timestamps.py synthetic_mule_transactions.csv

# Multiple files
python match_timestamps.py synthetic_mule_transactions.csv "synthetic_mule_transactions(small).csv"

# Custom reference file
python match_timestamps.py data.csv --ref path/to/reference.csv

# Overwrite in-place (no backup copy)
python match_timestamps.py data.csv --inplace

# Keep the original timestamp column alongside the new one
python match_timestamps.py data.csv --keep-original
"""

import argparse
import sys
from pathlib import Path

import pandas as pd


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

COMMON_FORMATS = [
    "%Y-%m-%d %H:%M:%S",   # 2023-01-01 00:00:00   (D2 format - target)
    "%Y-%m-%d %H:%M",       # 2023-01-01 00:00
    "%d/%m/%Y %H:%M:%S",    # 31/12/2024 23:21:00
    "%d/%m/%Y %H:%M",       # 31/12/2024 23:21      (input format observed)
    "%m/%d/%Y %H:%M:%S",    # 12/05/2025 05:43:00
    "%m/%d/%Y %H:%M",       # 12/05/2025 05:43
    "%Y/%m/%d %H:%M:%S",
    "%Y/%m/%d %H:%M",
    "%d-%m-%Y %H:%M:%S",
    "%d-%m-%Y %H:%M",
]


def parse_timestamps(series: pd.Series) -> pd.Series:
    """Try multiple datetime formats; raise if none work."""
    # Fast path - let pandas infer
    try:
        parsed = pd.to_datetime(series)
        if parsed.isna().sum() == 0:
            return parsed
    except Exception:
        pass

    # Explicit formats
    for fmt in COMMON_FORMATS:
        try:
            parsed = pd.to_datetime(series, format=fmt)
            if parsed.isna().sum() == 0:
                print(f"  Parsed with format: {fmt!r}")
                return parsed
        except Exception:
            continue

    # dayfirst / monthfirst fallbacks
    for dayfirst in (True, False):
        try:
            parsed = pd.to_datetime(series, dayfirst=dayfirst)
            if parsed.isna().sum() == 0:
                print(f"  Parsed with dayfirst={dayfirst}")
                return parsed
        except Exception:
            continue

    raise ValueError(
        f"Could not parse timestamps. Sample values:\n{series.head(5).to_string()}"
    )


def find_timestamp_column(df: pd.DataFrame) -> str:
    """Return the name of the timestamp column."""
    for col in df.columns:
        if col.strip().lower() == "timestamp":
            return col

    # Fallback: first column that looks like dates
    for col in df.columns:
        sample = df[col].dropna().head(5)
        try:
            pd.to_datetime(sample, infer_datetime_format=True)
            print(f"  No 'timestamp' column found; using '{col}' instead.")
            return col
        except Exception:
            continue

    raise ValueError(
        "No timestamp column found. Pass --ts-col <column_name> to specify one."
    )


def linear_rescale(
    ts: pd.Series,
    src_min: pd.Timestamp,
    src_max: pd.Timestamp,
    dst_min: pd.Timestamp,
    dst_max: pd.Timestamp,
) -> pd.Series:
    """
    Linearly map ts from [src_min, src_max] -> [dst_min, dst_max].
    Preserves relative spacing between events.
    """
    src_span = (src_max - src_min).total_seconds()
    dst_span = (dst_max - dst_min).total_seconds()

    if src_span == 0:
        # All timestamps identical -> place them all at dst_min
        return pd.Series([dst_min] * len(ts), index=ts.index)

    offsets_sec = (ts - src_min).dt.total_seconds()
    scaled_sec = offsets_sec * (dst_span / src_span)
    return dst_min + pd.to_timedelta(scaled_sec, unit="s")


# ---------------------------------------------------------------------------
# Core processing
# ---------------------------------------------------------------------------

def load_reference(ref_path: Path):
    """Return (min_ts, max_ts) from the reference CSV."""
    print(f"\nLoading reference file: {ref_path.name}")
    df = pd.read_csv(ref_path)
    col = find_timestamp_column(df)
    ts = parse_timestamps(df[col])
    ref_min, ref_max = ts.min(), ts.max()
    print(f"  Reference range: {ref_min}  ->  {ref_max}")
    return ref_min, ref_max


def process_file(
    input_path: Path,
    ref_min: pd.Timestamp,
    ref_max: pd.Timestamp,
    inplace: bool,
    keep_original: bool,
    ts_col,
) -> None:
    print(f"\nProcessing: {input_path.name}")
    df = pd.read_csv(input_path)

    # Identify timestamp column
    col = ts_col if ts_col else find_timestamp_column(df)
    if col not in df.columns:
        print(f"  Column '{col}' not found. Skipping.")
        return

    # Parse
    ts_parsed = parse_timestamps(df[col])
    src_min, src_max = ts_parsed.min(), ts_parsed.max()
    print(f"  Input range  : {src_min}  ->  {src_max}")

    # Rescale
    ts_rescaled = linear_rescale(ts_parsed, src_min, src_max, ref_min, ref_max)

    # Format to match D2 (YYYY-MM-DD HH:MM:SS)
    ts_formatted = ts_rescaled.dt.strftime("%Y-%m-%d %H:%M:%S")

    # Optionally keep the original column
    if keep_original:
        df[f"{col}_original"] = df[col]

    df[col] = ts_formatted

    # Determine output path
    if inplace:
        output_path = input_path
    else:
        output_path = input_path.with_name(f"{input_path.stem}_ts_matched{input_path.suffix}")

    df.to_csv(output_path, index=False)
    print(f"  Saved -> {output_path.name}")
    print(f"    New range: {ts_formatted.min()}  ->  {ts_formatted.max()}")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Rescale timestamps in input CSV(s) to match synthetic_mule_transactions_d2.csv",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        "inputs",
        nargs="+",
        metavar="INPUT_CSV",
        help="One or more CSV files whose timestamps should be matched.",
    )
    parser.add_argument(
        "--ref",
        default="synthetic_mule_transactions_d2.csv",
        metavar="REFERENCE_CSV",
        help="Reference CSV file (default: synthetic_mule_transactions_d2.csv).",
    )
    parser.add_argument(
        "--inplace",
        action="store_true",
        help="Overwrite the input file instead of creating a new *_ts_matched.csv.",
    )
    parser.add_argument(
        "--keep-original",
        action="store_true",
        help="Retain the original timestamp as a new column '<col>_original'.",
    )
    parser.add_argument(
        "--ts-col",
        default=None,
        metavar="COLUMN",
        help="Name of the timestamp column to use (auto-detected if omitted).",
    )

    args = parser.parse_args()

    ref_path = Path(args.ref)
    if not ref_path.exists():
        print(f"Reference file not found: {ref_path}", file=sys.stderr)
        sys.exit(1)

    ref_min, ref_max = load_reference(ref_path)

    for inp in args.inputs:
        p = Path(inp)
        if not p.exists():
            print(f"  File not found, skipping: {p}", file=sys.stderr)
            continue
        try:
            process_file(
                input_path=p,
                ref_min=ref_min,
                ref_max=ref_max,
                inplace=args.inplace,
                keep_original=args.keep_original,
                ts_col=args.ts_col,
            )
        except Exception as exc:
            print(f"  Error processing {p.name}: {exc}", file=sys.stderr)

    print("\nDone.")


if __name__ == "__main__":
    main()
