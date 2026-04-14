#!/bin/bash

# Exit immediately if a command exits with a non-zero status
set -e

echo "========================================"
echo "    MULE CLASSIFICATION PIPELINE"
echo "========================================"

# Make sure we are in the project root directory where the data file is located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" &> /dev/null && pwd)"
cd "$SCRIPT_DIR"

if [ ! -f "synthetic_mule_transactions.csv" ]; then
    echo "Error: synthetic_mule_transactions.csv not found in the root directory."
    exit 1
fi

echo ""
echo "=== STEP 1: Running Markov Steady-State Computation ==="
echo "Executing MARKOV/markov_2nd.py..."
python3 MARKOV/markov_2nd.py

echo ""
echo "=== STEP 2: Running BFS Chain Tracer ==="
echo "Executing BFS/bfs2.py..."
python3 BFS/bfs2.py

echo ""
echo "=== STEP 3: Running BGLR Pipeline ==="
echo "Executing BGLR2/run_pipeline.py..."
python3 BGLR2/run_pipeline.py \
    --tx_csv bfs_transaction_paths.csv \
    --summary_csv bfs_chain_summary.csv \
    --output_dir results/ \
    --epochs 100 \
    --method hdbscan

echo ""
echo "========================================"
echo "    PIPELINE COMPLETED SUCCESSFULLY"
echo "========================================"
