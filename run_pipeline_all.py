import subprocess
import sys
import os

def run_script(script_path, args=None):
    if args is None:
        args = []
    
    cmd = [sys.executable, script_path] + args
    print(f"\nExecuting: {' '.join(cmd)}")
    print("-" * 50)
    
    try:
        # Run the process and stream output to console
        process = subprocess.run(
            cmd,
            check=True,
            text=True
        )
        print("-" * 50)
        print(f"Successfully completed: {script_path}\n")
    except subprocess.CalledProcessError as e:
        print("-" * 50)
        print(f"Error executing {script_path}. Exit code: {e.returncode}")
        sys.exit(e.returncode)

def main():
    print("=" * 50)
    print("    MULE CLASSIFICATION PIPELINE")
    print("=" * 50)

    # Ensure we're in the right directory
    script_dir = os.path.dirname(os.path.abspath(__file__))
    os.chdir(script_dir)

    if not os.path.exists("synthetic_mule_transactions2.csv"):
        print("Error: synthetic_mule_transactions2.csv not found in the root directory.")
        sys.exit(1)

    print("\n=== STEP 1: Running Markov Steady-State Computation ===")
    run_script(os.path.join("MARKOV", "markov_2nd.py"))

    print("\n=== STEP 2: Running BFS Chain Tracer ===")
    run_script(os.path.join("BFS", "bfs2.py"))

    print("\n=== STEP 3: Running BGLR Pipeline ===")
    bglr_args = [
        "--tx_csv", "bfs_transaction_paths.csv",
        "--summary_csv", "bfs_chain_summary.csv",
        "--output_dir", "results/",
        "--epochs", "100",
        "--method", "hdbscan"
    ]
    run_script(os.path.join("BGLR2", "run_pipeline.py"), bglr_args)

    print("\n=== STEP 4: Running Spiral Tracking Verdict System ===")
    run_script(os.path.join("Spiral_Tracking", "run.py"))

    print("=" * 50)
    print("    PIPELINE COMPLETED SUCCESSFULLY")
    print("=" * 50)

if __name__ == "__main__":
    main()
