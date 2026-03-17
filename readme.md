# MULE Classification Pipeline

This repository contains an end-to-end pipeline for detecting and classifying mule accounts and transaction chains in financial networks. The pipeline processes raw transactions, identifies suspicious nodes using Markov models, traces transaction networks using Deep BFS, and confirms illicit chains using a Graph Neural Network (GNN).

## Main Files in the Pipeline

1. **`MULE/MARKOV/markow_2nd.py`**
   - **Purpose:** Computes per-account Markov steady-state vectors to assign an anomaly score to each account based on weekly transaction behaviors (e.g., sudden inflows, sudden outflows, dormant periods).
   - **Input:** `synthetic_mule_transactions.csv`
   - **Output:** `markov_steady_states.csv`

2. **`MULE/BFS/bfs2.py`**
   - **Purpose:** Traces transaction sequences starting from highly anomalous nodes (seeds). It builds an N-hop directed transaction graph to discover multi-step money laundering chains.
   - **Inputs:** `synthetic_mule_transactions.csv`, `markov_steady_states.csv`
   - **Outputs:**
     - `bfs_transaction_paths.csv` (Detailed node-to-node edge paths)
     - `bfs_chain_summary.csv` (High-level metrics per discovered chain)
     - `bfs_evaluation.txt` (Evaluation report logic)

3. **`MULE/BGLR2/run_pipeline.py`**
   - **Purpose:** Uses Graph Neural Networks (GNNs) with Bootstrap Graph Latent Representation (BGLR) to extract features, train on the chains, cluster them, and apply mule scoring to confirm illicit chains.
   - **Inputs:** `bfs_transaction_paths.csv`, `bfs_chain_summary.csv`
   - **Outputs (in `results/` directory by default):**
     - `scalers.pkl` (Feature normalization scalers)
     - `bglr_model.pt` (Trained GNN model parameters)
     - `embeddings.pt` (Graph embeddings)
     - `chain_clusters.csv` (Clustering results for each chain)
     - `confirmed_mule_chains.csv` (Final list of chains classified as true mules)

## How to Run the Entire Pipeline

You can run the full pipeline automatically using the provided orchestrator scripts. Both scripts execute the 3 stages in sequence. 

Ensure `synthetic_mule_transactions.csv` is present in the root `MULE/` directory before starting.

**Option 1: Python Runner (Recommended)**
```bash
python run_pipeline_all.py
```

**Option 2: Bash Runner**
```bash
bash run_pipeline.sh
```

Alternatively, you can run each step manually:

1. **Step 1: Markov Steady-State Computation**
   ```bash
   python MARKOV/markow_2nd.py
   ```
2. **Step 2: N-Hop Deep BFS Tracer**
   ```bash
   python BFS/bfs2.py
   ```
3. **Step 3: BGLR GNN Pipeline**
   ```bash
   python BGLR2/run_pipeline.py \
       --tx_csv bfs_transaction_paths.csv \
       --summary_csv bfs_chain_summary.csv \
       --output_dir results/ \
       --epochs 100 \
       --method hdbscan
   ```

## Datasets Generated

Throughout the pipeline, several datasets are predictably generated across stages:

- **`markov_steady_states.csv`**: Contains account IDs, their ground-truth labels (if available), state probabilities (`pi_S1` through `pi_S5`), and an `anomaly_score`.
- **`bfs_transaction_paths.csv`**: A granular edge list of transaction hops within each identified chain. Includes source, destination, roles, elapsed time, transaction amounts, and anomaly scores.
- **`bfs_chain_summary.csv`**: Aggregated statistics for each chain, such as total flow amount, transaction counts, depth, execution time span, and proportion of known/suspected mule nodes within the chain.
- **`results/chain_clusters.csv`**: Maps `chain_id` from the BFS step to learned `cluster_label` outputs from HDBSCAN/K-Means techniques representing distinct structural/behavioral patterns.
- **`results/confirmed_mule_chains.csv`**: The master final output containing the chains explicitly marked with `confirmed_mule_chain = 1` based on the GMM threshold logic.
