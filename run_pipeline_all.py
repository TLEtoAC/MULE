"""
run_pipeline_all.py — MULE Detection Master Pipeline
=====================================================
Orchestrates the three-stage MULE detection pipeline:

    Stage 1 : Markov Chain Analysis    (MARKOV/markov_2nd.py)
    Stage 2 : BFS Chain Tracer         (BFS/bfs2.py)
    Stage 3 : BGLR GNN + Scoring      (BGLR2/run_pipeline.py)
              3a. GraphSAGE embedding + clustering
              3b. Noise chain rescoring (Markov anomaly fallback)
              3c. Account-level verdict + full F2 evaluation

Outputs:
    markov_steady_states.csv          Stage 1 Markov scores
    bfs_transaction_paths.csv         Stage 2 BFS chain edges
    bfs_chain_summary.csv             Stage 2 BFS chain summaries
    results/confirmed_mule_chains.csv Stage 3 chain-level verdict
    results/account_verdicts.csv      Stage 3 account-level verdict
"""

import subprocess
import sys
import os


def run_script(script_path, args=None, cwd=None):
    if args is None:
        args = []

    cmd = [sys.executable, script_path] + args
    print(f"\nExecuting: {' '.join(cmd)}")
    print("-" * 60)

    try:
        process = subprocess.run(
            cmd,
            check=True,
            text=True,
            cwd=cwd,
        )
        print("-" * 60)
        print(f"✓ Completed: {os.path.basename(script_path)}\n")
    except subprocess.CalledProcessError as e:
        print("-" * 60)
        print(f"✗ Error in {script_path}  (exit code: {e.returncode})")
        sys.exit(e.returncode)


def main():
    import argparse
    parser = argparse.ArgumentParser(description="MULE Detection Master Pipeline")
    parser.add_argument("--input", required=True, help="Input transactions CSV file")
    args = parser.parse_args()

    print("=" * 60)
    print("    MULE CLASSIFICATION PIPELINE  (3 stages)")
    print("=" * 60)

    # Ensure we're in the project root
    script_dir = os.path.dirname(os.path.abspath(__file__))
    os.chdir(script_dir)

    input_csv = os.path.abspath(args.input)
    if not os.path.exists(input_csv):
        print(f"ERROR: Input CSV not found: {input_csv}")
        sys.exit(1)

    # ── Stage 1: Markov ──────────────────────────────────────────────────────
    print("\n=== STAGE 1: Markov Steady-State Computation ===")
    run_script(os.path.join("MARKOV", "markov_2nd.py"), ["--input", input_csv])

    # ── Stage 2: BFS Chain Tracer ─────────────────────────────────────────────
    print("\n=== STAGE 2: BFS Chain Tracer ===")
    run_script(os.path.join("BFS", "bfs2.py"), [input_csv])

    # Verify BFS outputs exist
    for f in ("bfs_transaction_paths.csv", "bfs_chain_summary.csv"):
        if not os.path.exists(f):
            print(f"ERROR: BFS output not found: {f}")
            sys.exit(1)

    # ── Stage 3: BGLR Pipeline ────────────────────────────────────────────────
    print("\n=== STAGE 3: BGLR GNN Pipeline ===")
    bglr_args = [
        "--tx_csv",       "bfs_transaction_paths.csv",
        "--summary_csv",  "bfs_chain_summary.csv",
        "--output_dir",   "results",
        "--epochs",       "100",
        "--method",       "hdbscan",
        "--noise_min_anomaly",      "0.30",
        "--noise_min_seed_density", "0.0",
        "--gt_csv",       input_csv,
        "--markov_csv",   "markov_steady_states.csv",
        "--beta",         "2.0",
    ]
    run_script(os.path.join("BGLR2", "run_pipeline.py"), bglr_args)

    print("=" * 60)
    print("    PIPELINE COMPLETED SUCCESSFULLY")
    print("=" * 60)
    print()
    print("  Key outputs:")
    print("    results/confirmed_mule_chains.csv  — chain-level BGLR verdict")
    print("    results/account_verdicts.csv       — account-level final verdict")
    print("    results/bglr_model.pt              — trained GNN")
    print("    results/embeddings.pt              — chain embeddings")


if __name__ == "__main__":
    main()
