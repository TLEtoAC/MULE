#!/usr/bin/env python3
"""
run.py — Entry point for Spiral Tracking System
=================================================
Run this script from the project root:

    python Spiral_Tracking/run.py --tx_csv synthetic_mule_transactions_d2.csv

Pipeline:
    1. Run MARKOV/markov_2nd.py (train mode) on the given transactions CSV
       → generates markov_steady_states.csv
    2. Use the freshly generated steady states to run spiral BFS traversal
       → prints spiral verdicts + accuracy
"""

import sys
import os
import argparse
import subprocess

# Ensure the Spiral_Tracking directory is on the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# Ensure the project root is on the path so we can import MARKOV.markov_2nd
sys.path.insert(0, _PROJECT_ROOT)

def run_markov(tx_csv: str, output_csv: str, model_path: str):
    """
    Run MARKOV/markov_2nd.py directly by importing its train function
    to generate fresh markov_steady_states.csv from the given transactions CSV.
    """
    print("=" * 70)
    print("  STEP 1: Running Markov Chain Analysis (Direct Import)")
    print("=" * 70)
    print(f"  Input CSV  : {tx_csv}")
    print(f"  Output CSV : {output_csv}")
    print(f"  Model path : {model_path}")
    print()

    # Import the train function directly from markov_2nd.py
    try:
        from MARKOV.markov_2nd import train
    except ImportError as e:
        print(f"\n  ERROR: Failed to import MARKOV.markov_2nd: {e}")
        sys.exit(1)

    # Run the training pipeline
    train(tx_csv, model_path, output_csv)

    print(f"\n  ✓ Markov steady states generated: {output_csv}")


def run_spiral(tx_csv: str):
    """
    Run the spiral BFS traversal using the freshly generated
    markov_steady_states.csv and the given transactions CSV.
    """
    print()
    print("=" * 70)
    print("  STEP 2: Running Spiral BFS Traversal")
    print("=" * 70)
    print()

    # Force markov_checker to reload from the fresh CSV
    import markov_checker
    markov_checker._markov_df = None
    markov_checker._mule_set = None
    markov_checker._threshold = None

    # Import and update graph_builder to use the provided CSV
    import graph_builder
    graph_builder.TRANSACTIONS_CSV = os.path.join(_PROJECT_ROOT, tx_csv)

    from spiral_tracker import run_spiral_tracking
    run_spiral_tracking()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Spiral Tracking Pipeline: Markov → BFS Spiral Traversal"
    )
    parser.add_argument(
        "--tx_csv",
        default="synthetic_mule_transactions_d2.csv",
        help="Path to the synthetic transactions CSV (relative to project root). "
             "Default: synthetic_mule_transactions_d2.csv"
    )
    args = parser.parse_args()

    tx_csv_path = os.path.join(_PROJECT_ROOT, args.tx_csv)
    if not os.path.exists(tx_csv_path):
        print(f"ERROR: Transaction CSV not found: {tx_csv_path}")
        sys.exit(1)

    markov_output = os.path.join(_PROJECT_ROOT, "markov_steady_states.csv")
    model_output = os.path.join(_PROJECT_ROOT, "mule_markov_model.pkl")

    # Step 1: Run Markov chain analysis
    run_markov(args.tx_csv, markov_output, model_output)

    # Step 2: Run spiral BFS traversal with fresh steady states
    run_spiral(args.tx_csv)
