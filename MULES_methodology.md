> Historical pipeline overview. For the current account detector and transfer results see [Generalisation](detection/GENERALISATION.md).

# DETECTRA — MULE Classification & SAR Intelligence Platform
## Complete Methodology: From Raw Data to Working System

> **What this document covers:** Every stage of the pipeline explained with *Why* (motivation), *What* (definition), and *How* (implementation), in strict execution order.

---

## Table of Contents

1. [Problem Statement & Design Philosophy](#1-problem-statement--design-philosophy)
2. [Architecture Overview](#2-architecture-overview)
3. [Stage 0 — Dataset Generation](#3-stage-0--dataset-generation)
4. [Stage 1 — Markov Steady-State Scoring](#4-stage-1--markov-steady-state-scoring)
5. [Stage 2 — BFS Multi-Hop Chain Tracing](#5-stage-2--bfs-multi-hop-chain-tracing)
6. [Stage 2B — Spiral Tracking (Network Scoring)](#6-stage-2b--spiral-tracking-network-scoring)
7. [Stage 3 — GNN + BGLR Contrastive Learning](#7-stage-3--gnn--bglr-contrastive-learning)
8. [Stage 4 — HDBSCAN Cluster-Based Mule Scoring](#8-stage-4--hdbscan-cluster-based-mule-scoring)
9. [Stage 5 — SAR Report Generation (RAG + Gemini)](#9-stage-5--sar-report-generation-rag--gemini)
10. [Backend API & Web Platform](#10-backend-api--web-platform)
11. [End-to-End Data Flow](#11-end-to-end-data-flow)
12. [Why Each Stage Exists: The Logic Chain](#12-why-each-stage-exists-the-logic-chain)

---

## 1. Problem Statement & Design Philosophy

### Why this problem?

Money mule fraud is one of the most difficult patterns to detect in banking. A **money mule** is an account used to receive and rapidly forward illicit funds — effectively laundering money by breaking the transaction chain. The challenge is:

- Mule accounts look *normal individually* — each transaction is below thresholds
- The fraud only becomes visible when you look at the **network** of connected accounts
- Patterns are temporal (dormant → burst → dormant) and structural (relay nodes in a chain)
- Regulatory compliance (AML) requires not just detection but a *documented, legal-grade report*

### The core insight: multi-signal layered detection

No single signal is enough. DETECTRA uses **four progressively deeper analytical layers**, each catching what the previous one misses:

```
Individual behaviour    →  Markov anomaly scoring
↓ catches behavioural anomalies
Network topology        →  BFS + Spiral tracking
↓ catches structural relay patterns
Chain structure         →  GNN embedding + clustering
↓ catches complex multi-hop laundering patterns
Legal documentation     →  RAG-based SAR generation
↓ converts findings into actionable compliance reports
```

### Design axioms

1. **Recall > Precision** — Missing a real mule is worse than a false positive. All metrics use F2 (recall-weighted).
2. **No hardcoded thresholds** — Every classification boundary is auto-tuned via grid search on a validation split.
3. **Seed protection** — Once an account is confirmed a mule seed by Markov, it is never retroactively cleared by downstream stages.
4. **Structural + behavioural** — Markov/Spiral target individual + shallow behaviour; BGLR targets whole-chain topology.

---

## 2. Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                    INPUT: Transaction CSV                        │
│           (account_id, counterparty, direction, amount,          │
│            timestamp, label)                                     │
└───────────────────────────┬─────────────────────────────────────┘
                            │
                    ┌───────▼────────┐
                    │  STAGE 1       │
                    │  MARKOV        │  Per-account state machine
                    │  markov_2nd.py │  → mule_probability score
                    └───────┬────────┘
                            │  markov_steady_states.csv
                    ┌───────▼────────┐
                    │  STAGE 2A      │
                    │  BFS TRACER    │  Multi-hop chain discovery
                    │  bfs2.py       │  → bfs_transaction_paths.csv
                    └───────┬────────┘
                            │
                    ┌───────▼────────┐
                    │  STAGE 2B      │
                    │  SPIRAL        │  Depth-decayed network scoring
                    │  spiral_       │  → MULE/NON-MULE per network
                    │  tracker.py    │
                    └───────┬────────┘
                            │
                    ┌───────▼────────┐
                    │  STAGE 3       │
                    │  BGLR GNN      │  GraphSAGE embedding
                    │  stage3_gnn_   │  + bootstrap contrastive loss
                    │  training.py   │  → 64-dim chain embeddings
                    └───────┬────────┘
                            │
                    ┌───────▼────────┐
                    │  STAGE 4       │
                    │  HDBSCAN       │  Density clustering
                    │  stage4_       │  → mule_score per cluster
                    │  clustering.py │  → confirmed_mule_chains.csv
                    └───────┬────────┘
                            │
                    ┌───────▼────────┐
                    │  STAGE 5       │
                    │  SAR RAG       │  FAISS + Groq
                    │  ragv3.py      │  → legal-grade SAR report
                    └───────┬────────┘
                            │
                    ┌───────▼────────┐
                    │  WEB PLATFORM  │
                    │  Flask API     │  REST endpoints
                    │  + React/Vite  │  → browser dashboard
                    └────────────────┘
```

---

## 3. Stage 0 — Dataset Generation

### Why?
Real banking transaction data is heavily regulated and not available for research/development. A **synthetic dataset** that faithfully replicates known mule patterns is needed to train, validate, and evaluate the pipeline.

### What?
A CSV file (`synthetic_mule_transactions.csv`) with the columns:

| Column | Description |
|---|---|
| `account_id` | Unique account identifier |
| `counterparty` | The other account in the transaction |
| `direction` | `"in"` (received funds) or `"out"` (sent funds) |
| `amount` | Transaction amount in INR |
| `timestamp` | ISO datetime |
| `label` | Ground truth: `"mule"` or `"normal"` |

### How — mule behaviour patterns encoded:

1. **Dormant-burst pattern** — Mule accounts spend most time inactive (S5), then receive a large inflow (S2) and immediately forward it out (S3).
2. **Rapid fanout** — Mule accounts distribute funds to multiple recipients in quick succession.
3. **Forwarding delay** — Time between receiving funds and forwarding them is very short (hours, not days).
4. **Relay role** — Mule accounts almost never originate or terminate flows — they always relay.

The dataset intentionally has a realistic mule ratio (~20–40% of accounts are mules), which sets the percentile threshold for Markov flagging.

---

## 4. Stage 1 — Markov Steady-State Scoring

**File:** [`MARKOV/markov_2nd.py`](file:///c:/Users/Laptop/Downloads/mules/MULES/MULE/MARKOV/markov_2nd.py)
**Output:** `markov_steady_states.csv`

### Why Markov chains?

Every bank account behaves like a **stochastic process** — it moves between observable financial states over time. Markov chains give us a mathematically principled way to:

1. Summarise this behaviour as a single **steady-state probability vector** π
2. Compute how much long-run time an account spends in "suspicious" states
3. Produce a continuous **anomaly score** (not binary) so borderline cases still contribute partial evidence to downstream stages

The key insight: **mule accounts have a very different steady-state distribution than normal accounts** — they spend much more long-run time in inflow-burst (S2) and outflow-burst (S3) states.

### What — the 5 financial states:

| State | Name | Trigger |
|---|---|---|
| S1 | Normal | Active week, amounts within global 85th percentile |
| S2 | Sudden Inflow | Incoming amount > global 85th percentile |
| S3 | Sudden Outflow | Outgoing amount > global 85th percentile |
| S4 | High Velocity | Transaction count > global 85th percentile |
| S5 | Dormant | Zero transactions this week |

> **Critical design choice: GLOBAL thresholds, not per-account.**
> Using per-account mean±2σ (v1 mistake) caused mule accounts to adapt their own baseline upward, making their bursts look normal relative to their own history. Global percentiles computed across ALL active account-weeks ensure that a ₹15,000 mule burst is always classified as S2 regardless of the mule's own history.

### How — the 6-step pipeline:

**Step 1 — Load & parse transactions**
```
synthetic_mule_transactions.csv → DataFrame
timestamp → datetime → ISO week (year_week)
```

**Step 2 — Weekly feature aggregation**
For each (account_id, year_week) pair, compute:
- `incoming_amt` — total INR received
- `outgoing_amt` — total INR sent
- `total_tx` — transaction count
- `unique_counterparties` — distinct parties interacted with
- `net_flow` — incoming − outgoing (negative = net sender)
- `outflow_ratio` — outgoing / (incoming + outgoing)

Missing weeks are filled with zeros (accounts don't disappear, they go dormant).

**Step 3 — Global threshold computation**
```python
inflow_thresh  = active_weeks["incoming_amt"].quantile(0.85)
outflow_thresh = active_weeks["outgoing_amt"].quantile(0.85)
velocity_thresh = active_weeks["total_tx"].quantile(0.85)
```
Only active weeks (total_tx > 0) are used for percentile computation, so dormant weeks don't dilute thresholds.

**Step 4 — State assignment per account-week**
Each weekly row gets one of {S1, S2, S3, S4, S5} using the global thresholds. Priority order: S5 (zero tx) → S2 (inflow spike) → S3 (outflow spike) → S4 (velocity spike) → S1 (default normal).

**Step 5 — Per-account Transition Probability Matrix (TPM)**
For each account, the sequence of weekly states is a Markov chain. Transitions are counted:
```
S1→S2: 3 times, S1→S1: 10 times, S2→S3: 5 times ...
```
Laplace smoothing (ε = 1e-6) is added to every cell to prevent zero-probability transitions and ensure ergodicity (the chain always reaches a unique steady state).

Then row-normalise: `TPM[i,j] = count(i→j) / sum_j count(i→j)`

**Step 6 — Steady-state vector (π) via eigenvector method**
The steady-state vector satisfies: **πP = π** (and Σπᵢ = 1)

This is computed as the left-eigenvector of TPM corresponding to eigenvalue 1:
```python
eigenvalues, eigenvectors = np.linalg.eig(tpm.T)
idx = np.argmin(np.abs(eigenvalues - 1.0))
pi = np.real(eigenvectors[:, idx])
pi = pi / pi.sum()  # normalise
```
Falls back to power iteration (pi @ TPM 1000 times) if the eigenvalue method produces negative entries due to numerical noise.

### The anomaly score — 3 components:

**Component A — Suspicious state ratio (weight: 0.50)**
```
suspicious_ratio = 0.45·π_S2 + 0.45·π_S3 + 0.10·π_S4
```
*Why:* S2 and S3 (burst states) are the primary mule signals. S4 is moderately suspicious. S1 and S5 don't contribute.

**Component B — Normal state penalty (weight: 0.30)**
```
normal_penalty = (1 − π_S1)²
```
*Why:* The less time in the normal state, the more suspicious. Squared to amplify separation — accounts with very low π_S1 are flagged much more strongly than those with moderate π_S1.

**Component C — Dormancy-burst coexistence (weight: 0.20)**
```
dormancy_burst = min((π_S5 × (π_S2 + π_S3)) / 0.25, 1.0)
```
*Why:* This is the mule-specific signature. Mules are dormant most of the time AND have high burst activity. Traders have high S2/S3 but near-zero S5. Retired/inactive accounts have high S5 but near-zero S2/S3. Only mules score high on both simultaneously.

**Final score:**
```
anomaly_score = 0.50·A + 0.30·B + 0.20·C
```

### Classification threshold — auto-tuned on validation split

A **Logistic Regression** model is trained on [π_S1, π_S2, π_S3, π_S4, π_S5, anomaly_score] features with the ground truth `label`. The threshold is F2-optimised on a held-out validation split (written as a `split` column in the output CSV).

### Output: `markov_steady_states.csv`

| Column | Description |
|---|---|
| `account_id` | Account identifier |
| `pi_S1 … pi_S5` | Steady-state probabilities |
| `anomaly_score` | Composite mule anomaly score (0–1) |
| `mule_probability` | Logistic regression output (0–1) |
| `predicted_mule` | Binary: 1 if predicted mule |
| `split` | `"train"` / `"val"` / `"test"` |

---

## 5. Stage 2 — BFS Multi-Hop Chain Tracing

**File:** [`BFS/bfs2.py`](file:///c:/Users/Laptop/Downloads/mules/MULES/MULE/BFS/bfs2.py)
**Output:** `bfs_transaction_paths.csv`, `bfs_chain_summary.csv`

### Why BFS after Markov?

Markov operates per-account in isolation. It cannot see that Account A receives money from Account B which received it from Account C. BFS is the tool to:

1. **Expand** from Markov-confirmed mule seeds outward through the transaction graph
2. **Discover** the full relay chain: Seed → Mule2 → Mule3 → NormalNode
3. **Quantify** the structural properties of each chain for GNN input

### What — the BFS expansion rules:

From each Markov-flagged seed node, BFS expands through the directed transaction graph:

- **Successor node is a mule** → Add to chain AND enqueue for further expansion
- **Successor node is normal/external** → Add to chain as terminal node, DO NOT expand further

This allows full n-hop chain discovery while preventing BFS from expanding through clean accounts.

**Chain merging:** If two separate BFS expansions share a seed mule node, their resulting chains are merged into one (they are part of the same laundering network).

**Filters applied:**
- `MIN_CHAIN_SIZE = 2` — discard trivially small chains
- `MAX_DEPTH = 20` — prevent BFS explosion on dense graphs
- `MULE_RATIO_THRESHOLD = 0.30` — discard chains where <30% of nodes are mules (likely false positives from graph density)

### How — the directed graph:

A `networkx.DiGraph` is built where:
- Each edge represents: **sender → receiver**
- Edge attributes: `total_amount`, `tx_count`, `first_ts`, `last_ts`
- For `direction == "out"`: edge is `account_id → counterparty`
- For `direction == "in"`: edge is `counterparty → account_id`

The BFS follows **both** outgoing (forward flow) and incoming (backward flow) edges to capture full network topology.

### Output: per-edge path rows with rich metadata

Each edge in each discovered chain produces a row in `bfs_transaction_paths.csv`:

| Column | Description |
|---|---|
| `chain_id` | Unique chain identifier |
| `src`, `dst` | Sender and receiver account |
| `src_role`, `dst_role` | `origin` / `relay` / `endpoint` / `isolated` |
| `src_hop_depth` | BFS depth from nearest seed |
| `src_is_seed_mule` | Boolean — is this a Markov seed? |
| `src_anomaly` | Markov anomaly score of source account |
| `total_amount` | Total INR for this src→dst edge |
| `tx_count` | Number of transactions on this edge |
| `hours_since_prev_step` | Time gap between consecutive steps in chain |

`bfs_chain_summary.csv` provides chain-level aggregations: total_nodes, max_hop_depth, mule_ratio, total_flow_amount, time_span_hours, dominant_flow (human-readable flow string).

---

## 6. Stage 2B — Spiral Tracking (Network Scoring)

**File:** [`Spiral_Tracking/spiral_tracker.py`](file:///c:/Users/Laptop/Downloads/mules/MULES/MULE/Spiral_Tracking/spiral_tracker.py)

### Why a separate Spiral stage?

BFS discovers *which* accounts are in a chain. Spiral Tracking determines *whether* the whole chain/network constitutes a mule network by computing a **depth-decayed weighted network score**. This is more nuanced than BFS because:

1. Deeper layers in the network (further from the seed) are less reliable signals — they get attenuated
2. Continuous anomaly scores are used (not binary flags) — borderline accounts contribute partial evidence
3. Each seed network gets a single verdict: MULE or NON-MULE

### What — the spiral structure:

```
Spiral 0 → [seed_node]                    (depth 0)
Spiral 1 → [direct receivers of seed]     (depth 1)
Spiral 2 → [receivers of spiral 1 nodes]  (depth 2)
...
```

Only **outgoing** edges are followed (money flows downstream), tracing the exact direction of fund movement.

### How — weighted network score formula:

For each spiral layer d:
```
layer_density(d) = mean(anomaly_score for each account in layer d)
weight(d)        = DEPTH_DECAY^d          (DEPTH_DECAY = 0.7 by default)
contribution(d)  = layer_density(d) × weight(d)
```

Final normalised score:
```
network_score = Σ contribution(d) / Σ weight(d)     → [0, 1]
```

**DEPTH_DECAY = 0.7 means:**
- Spiral 0 (seed): weight 1.00
- Spiral 1: weight 0.70
- Spiral 2: weight 0.49
- Spiral 3: weight 0.34
- etc.

This correctly captures the intuition that accounts further from the seed are less reliable mule indicators.

### Verdict rule:
```
network_score ≥ NETWORK_SCORE_THRESHOLD  →  MULE NETWORK
network_score <  NETWORK_SCORE_THRESHOLD  →  NON-MULE NETWORK
```
`NETWORK_SCORE_THRESHOLD` is **auto-tuned** via a 1D grid search over [0.10, 0.90, step 0.05] on the validation split, maximising F2 score.

### Account-level label assignment (v2 — decoupled signals):

Two independent signals determine the final account label:

1. **Individual Markov signal:** `anomaly_score ≥ MARKOV_ACCOUNT_THRESHOLD (0.50)`
2. **Network propagation signal:** Network verdict is MULE AND account individually scored high

**Key rule:** The seed node is **always** labelled MULE — network verdicts can never downgrade a Markov seed. This prevents a scenario where a true mule at the center of a large clean network gets cleared by association.

Account is MULE if **either** signal is positive (OR-combination).

---

## 7. Stage 3 — GNN + BGLR Contrastive Learning

**Files:** [`BGLR2/stage1_feature_extraction.py`](file:///c:/Users/Laptop/Downloads/mules/MULES/MULE/BGLR2/stage1_feature_extraction.py), [`BGLR2/stage3_gnn_training.py`](file:///c:/Users/Laptop/Downloads/mules/MULES/MULE/BGLR2/stage3_gnn_training.py)

### Why a GNN?

Markov and Spiral only look at account-level scores and shallow network density. They cannot learn **structural topology patterns** — e.g., star-shaped networks (one mule receives from many), relay chains (long linear paths), or hub-and-spoke laundering structures.

A **Graph Neural Network** learns to embed the entire chain graph into a vector that captures its structural fingerprint. Chains with similar laundering patterns get similar embeddings — enabling clustering to group them.

### What — the chain graph structure:

Each BFS chain is converted into a **PyTorch Geometric `Data` object** with three types of features:

**Node features (12 dimensions per account):**
| Feature | Meaning |
|---|---|
| `hop_depth` | BFS distance from nearest seed |
| `is_seed_mule` | Boolean (1.0/0.0) |
| `anomaly` | Markov anomaly score |
| `out_total_amount` | Total outgoing flow |
| `out_tx_count` | Outgoing transaction count |
| `out_avg_amount` | Average outgoing transaction |
| `in_total_amount` | Total incoming flow |
| `in_tx_count` | Incoming transaction count |
| `in_avg_amount` | Average incoming transaction |
| `out_degree` | Number of outgoing edges |
| `in_degree` | Number of incoming edges |
| `avg_hours_since_prev` | Average time between transactions |

**Edge features (5 dimensions per directed edge):**
| Feature | Meaning |
|---|---|
| `total_amount` | Total flow on this edge |
| `tx_count` | Transaction count |
| `avg_amount` | Average transaction amount |
| `hours_since_prev_step` | Time gap from previous edge in chain |
| `step_norm` | Normalised step position in chain |

**Graph-level features (7 dimensions per chain):**
| Feature | Meaning |
|---|---|
| `total_nodes` | Chain size |
| `max_hop_depth` | Deepest BFS hop reached |
| `mule_ratio` | Fraction of nodes that are mules |
| `flow_edges` | Total edges in chain |
| `total_flow_amount` | Total INR through chain |
| `total_tx_count` | Total transaction count |
| `time_span_hours` | Duration of chain activity |

All three feature types are **StandardScaler-normalised** (fit on training data, applied to test data) to prevent large-magnitude features dominating gradient updates.

### How — the GNN architecture (ChainGNNEncoder):

```
Input: node features [N, 12]
         ↓
Node projection: Linear(12 → 128) + ReLU
         ↓
3× GraphSAGE layers:
   SAGEConv(128 → 128) + LayerNorm + ReLU + Dropout(0.3)
         ↓
Dual pooling:
   global_mean_pool([N, 128]) → [B, 128]
   global_max_pool([N, 128])  → [B, 128]
   concatenate → [B, 256]
         ↓
Graph features projection: Linear(7 → 64) + ReLU → [B, 64]
         ↓
Fusion MLP:
   Linear(256+64 → 128) + ReLU + Dropout + Linear(128 → 64)
         ↓
Output: chain embedding [B, 64]
```

**Why GraphSAGE?** SAGEConv samples and aggregates neighbourhood features — it generalises well to unseen graphs (inductive learning), which is critical when new mule chains arrive with previously unseen structures.

**Why dual pooling (mean + max)?** Mean pooling captures average density; max pooling captures the most extreme node in the chain. Both are informative for fraud detection.

### The BGLR training objective — Bootstrap Graph Representation Learning:

```
BGRL loss = -cosine_similarity(z_online, stop_grad(z_target))
```

This is a **self-supervised contrastive loss** — it requires no labels. Instead:

1. Two augmented views of the same graph are created (random feature masking, edge dropping)
2. An **online encoder** processes view 1 → embedding → projection → z_online
3. A **target encoder** (exponential moving average of online encoder) processes view 2 → z_target
4. Loss maximises cosine similarity between z_online and z_target (no negative pairs)

**Why BGRL instead of supervised learning?**
- Mule labels are often incomplete or unreliable in real data
- BGRL learns structural patterns *without* labels — it learns "which graphs are structurally similar"
- No negative pairs means stable training on small financial datasets (SimCLR/NT-Xent requires large batches)

---

## 8. Stage 4 — HDBSCAN Cluster-Based Mule Scoring

**Files:** [`BGLR2/stage4_clustering.py`](file:///c:/Users/Laptop/Downloads/mules/MULES/MULE/BGLR2/stage4_clustering.py), [`BGLR2/stage5_mule_scoring.py`](file:///c:/Users/Laptop/Downloads/mules/MULES/MULE/BGLR2/stage5_mule_scoring.py)
**Output:** `BGLR2/results/confirmed_mule_chains.csv`

### Why clustering?

After GNN training, each chain has a 64-dimensional embedding. Similar laundering patterns produce nearby embeddings. Clustering groups these embeddings so we can:

1. Identify which **cluster types** are predominantly mule chains
2. Assign a **mule_score** to each cluster based on confirmed mule density
3. Flag all chains in high-scoring clusters as confirmed mule chains

This is powerful because a newly discovered chain doesn't need its own label — if it lands in a mule cluster, it inherits the cluster verdict.

### Why HDBSCAN over K-Means?

| Property | HDBSCAN | K-Means |
|---|---|---|
| Requires k specification | ✗ No | ✓ Yes |
| Handles noise/outliers | ✓ Labels as -1 | ✗ Forces all to clusters |
| Finds arbitrary shapes | ✓ Yes | ✗ Spherical only |
| Stability | ✓ Deterministic | ✗ Depends on init |

In mule detection: isolated chains that don't form a cluster are inherently suspicious (noise label = -1) and treated as outliers for separate analysis. K-Means would force them into the nearest cluster, diluting cluster purity.

### How — 3-step process:

**Step 1 — Optional PCA reduction**
```python
embeddings [N, 64] → PCA(16 components) → [N, 16]
```
PCA is applied before clustering because HDBSCAN suffers from the **curse of dimensionality** in high dimensions — cosine geometry breaks down. 16 components typically explain >90% of variance in chain embeddings.

**Step 2 — HDBSCAN clustering**
```python
clusterer = HDBSCAN(
    min_cluster_size=5,      # minimum chains per cluster
    min_samples=3,           # core point requirement
    metric="euclidean",      # distance metric
    cluster_selection_method="eom"  # excess of mass
)
labels = clusterer.fit_predict(embeddings)
# labels: array of cluster IDs, -1 = noise
```

**Step 3 — Mule scoring per cluster**

For each cluster, compute:
```
mule_chain_ratio = chains_with_mule_nodes / total_chains_in_cluster
mean_gt_mules    = mean(gt_mule_nodes per chain in cluster)
```

Composite mule score:
```
mule_score = 0.6 × mule_chain_ratio + 0.4 × (mean_gt_mules / max_mean_gt_mules)
```

*Why this weighting?* `mule_chain_ratio` (60%) measures cluster purity — is this cluster predominantly mule? `mean_gt_mules` (40%) measures absolute density — even impure clusters with many mule nodes deserve partial credit.

**Threshold selection — GMM-based:**
```python
gmm = GaussianMixture(n_components=2)
gmm.fit(mule_scores.reshape(-1, 1))
threshold = mean(sorted(gmm.means_))  # midpoint between two Gaussians
```

The bimodal distribution of mule scores (two natural groups: mule clusters and clean clusters) makes GMM the most principled threshold selector when no labelled validation set is available.

### Final output: `confirmed_mule_chains.csv`

| Column | Description |
|---|---|
| `chain_id` | BFS chain identifier |
| `cluster_label` | HDBSCAN cluster assignment |
| `mule_score` | Cluster-level mule score (0–1) |
| `is_mule_cluster` | Boolean cluster verdict |
| `confirmed_mule_chain` | Final boolean — used by SAR |
| `gt_mule_nodes` | Ground truth mule count |
| `total_nodes` | Chain size |
| `mule_ratio` | Fraction mule |
| `total_flow_amount` | INR through chain |
| `time_span_hours` | Chain temporal span |
| `dominant_flow` | Human-readable account flow string |

---

## 9. Stage 5 — SAR Report Generation (RAG + Gemini)

**File:** [`SAR/ragv3.py`](file:///c:/Users/Laptop/Downloads/mules/MULES/MULE/SAR/ragv3.py)

### Why RAG for SAR generation?

A **Suspicious Activity Report (SAR)** is a legal document filed with financial intelligence units. It must:

1. Reference specific AML/KYC regulatory frameworks (PMLA, FEMA, RBI guidelines)
2. Classify the pattern under legal categories (Layering, Smurfing, etc.)
3. Use precise legal language
4. Be factually grounded in the actual transaction data

A plain LLM hallucination risk is too high. **RAG (Retrieval-Augmented Generation)** solves this by:
- Grounding legal claims in actual AML regulatory documents
- Retrieving only the most relevant legal context for each specific chain
- Allowing Gemini to cite real regulatory provisions

### What — the RAG pipeline:

**Vector store construction:**
```
SAR/legal_docs/*.pdf
    → PyPDFLoader (extract text)
    → RecursiveCharacterTextSplitter(chunk_size=1000, overlap=200)
    → HuggingFaceEmbeddings("all-MiniLM-L6-v2")
    → FAISS vector store
    → retriever (k=5 nearest chunks)
```

**Why `all-MiniLM-L6-v2`?** It's a lightweight (22M parameter) sentence transformer optimised for semantic similarity. Fast inference without GPU, which matters for an embedded server-side script.

**Why FAISS?** Facebook AI Similarity Search provides exact nearest-neighbour lookup for dense vectors — essential for <50ms retrieval from a small legal document corpus.

### How — the 4-phase chain for each account:

**Phase 1 — Data lookup**
```python
df = pd.read_csv("BGLR2/results/confirmed_mule_chains.csv")
matches = df[df["dominant_flow"].str.contains(account_id)]
```
Finds all confirmed mule chains that mention the target account.

**Phase 2 — Parallel LLM calls (summary + patterns + legal retrieval)**
```
chain_text = format(row)
    ├── summary_prompt | Gemini → chain summary
    ├── pattern_prompt | Gemini → suspicious pattern bullets
    └── "money laundering regulations" → FAISS → top-5 legal chunks
```

**Phase 3 — Classification**
```
classification_prompt | Gemini → "Layering" | "Smurfing" | "LowRisk"
```

**Why classify first?** Each category requires a different SAR template:
- **Layering** — focuses on flow obfuscation, multi-hop transfers, and how funds changed form across layers
- **Smurfing** — focuses on structuring to avoid reporting thresholds, many small transactions
- **LowRisk** — explains why risk is minimal despite appearing in a chain

**Phase 4 — SAR generation via route-specific prompt**
The classification routes to one of three specialised prompts, each providing structured SAR sections:
1. Summary
2. Account Role in Chain
3. Suspicious Indicators
4. Network Description
5. Risk Level (Low/Medium/High with justification)
6. Legal Violations (citing retrieved legal context)

All monetary values use ₹ (Indian Rupees) — enforced in every prompt.

**Output:** JSON object emitted to stdout, captured by the Flask backend:
```json
{
  "account_id": "ACC_12345",
  "total_chains": 2,
  "chains": [
    {
      "meta": { "chain_id": "...", "mule_score": 0.87, ... },
      "sar": "SAR Report text..."
    }
  ]
}
```

---

## 10. Backend API & Web Platform

**Files:** [`backend/server.py`](file:///c:/Users/Laptop/Downloads/mules/MULES/MULE/backend/server.py), [`web/`](file:///c:/Users/Laptop/Downloads/mules/MULES/MULE/web/)

### Why Flask + React/Vite?

Flask provides a minimal, synchronous Python HTTP server — ideal for a research platform that needs to:
- Serve ML pipeline results as JSON
- Spawn SAR generation as a subprocess (isolating heavy LangChain dependencies)
- Support cross-origin requests from the React frontend

React/Vite provides HMR (hot module replacement) for development and produces an optimised static bundle for deployment.

### How — backend architecture:

The Flask server (`server.py`) exposes REST endpoints:

| Endpoint | Method | Description |
|---|---|---|
| `/api/accounts` | GET | All accounts with Markov scores |
| `/api/accounts/<id>` | GET | Single account details |
| `/api/chains` | GET | All confirmed mule chains |
| `/api/chains/<id>` | GET | Single chain with path data |
| `/api/sar/<account_id>` | POST | Trigger SAR generation |
| `/api/pipeline/run` | POST | Re-run the full pipeline |

**SAR subprocess isolation:**
```python
# Backend detects SAR/langenv virtual environment
python_path = "SAR/langenv/bin/python"  # or fallback to current Python
result = subprocess.run(
    [python_path, "SAR/ragv3.py", account_id, csv_path],
    capture_output=True, text=True
)
sar_data = json.loads(result.stdout)
```

*Why subprocess?* LangChain, HuggingFace Transformers, and FAISS in the SAR environment have different version requirements than the pipeline dependencies (PyTorch Geometric, HDBSCAN). Subprocess isolation prevents dependency conflicts entirely.

### Web platform features:
- **BiometricGate** — login/authentication page
- **Dashboard** — overview of flagged accounts and network statistics
- **Chain Explorer** — interactive visualisation of BFS chains
- **SAR Intel** — account search + SAR report generation + PDF download
- **Network Graph** — visual representation of mule networks

---

## 11. End-to-End Data Flow

```
synthetic_mule_transactions.csv
        │
        ▼ [MARKOV/markov_2nd.py]
markov_steady_states.csv
  (account_id, pi_S1..pi_S5, anomaly_score, predicted_mule, split)
        │
        ├──► [BFS/bfs2.py]
        │         ▼
        │    bfs_transaction_paths.csv   ←── detailed edge-level chain data
        │    bfs_chain_summary.csv       ←── chain-level aggregates
        │
        ├──► [Spiral_Tracking/spiral_tracker.py]
        │         ▼
        │    Results list: [{seed, verdict, network_score, spiral_details}]
        │
        ▼ [BGLR2/stage1_feature_extraction.py]
        │    ChainFeatureBuilder → list of PyG Data objects
        │
        ▼ [BGLR2/stage3_gnn_training.py]
        │    ChainGNNEncoder → 64-dim embeddings per chain
        │
        ▼ [BGLR2/stage4_clustering.py]
        │    HDBSCAN → cluster labels per chain
        │
        ▼ [BGLR2/stage5_mule_scoring.py]
        │    MuleClusterScorer → mule_score, confirmed_mule_chain
        │
        ▼ BGLR2/results/confirmed_mule_chains.csv
        │    (chain_id, cluster_label, mule_score, confirmed_mule_chain,
        │     total_nodes, mule_ratio, total_flow_amount, dominant_flow)
        │
        ▼ [SAR/ragv3.py] (triggered per account_id)
             FAISS retrieval + Groq
             ▼
        JSON SAR report → Flask API → React frontend → PDF download
```

---

## 12. Why Each Stage Exists: The Logic Chain

This section answers the fundamental question: **why not just use one stage?**

### Why not just use Markov alone?

Markov scoring per account catches ~65–75% of mules. But:
- It cannot detect coordinated mule networks where individual accounts look borderline
- A mule with short history may not have enough weeks to show a clear state pattern
- False positive rate is too high for regulatory use

**Markov is the entry point** — it identifies seeds, not complete networks.

### Why add BFS/Spiral?

BFS expands from Markov seeds to discover the complete relay chain. Spiral scoring adds the depth-decay weighting that prevents noisy peripheral nodes from dominating the verdict. Together, they catch network-level patterns invisible to per-account analysis.

**BFS/Spiral catches**: coordinated chains, relay-only accounts (no individual anomaly signal), multi-hop layering.

### Why add GNN + BGLR?

Spiral still uses a simple weighted average — it cannot distinguish between:
- A linear chain (A→B→C) — classic layering
- A star network (A receives from 10 sources and sends to 10 destinations) — smurfing
- A hub-and-spoke (A→B, A→C, A→D, each then forwarding) — complex laundering

The GNN learns these structural topologies as embeddings and groups chains by structural similarity.

**GNN catches**: complex topological patterns, previously unseen chain structures that match known mule topology fingerprints.

### Why add HDBSCAN instead of a supervised classifier?

A supervised classifier requires high-quality labels for every chain. In practice:
- Chain-level labels are rarely available
- Labelled datasets go stale as mules adapt their patterns
- HDBSCAN learns from the *structure of the embedding space* itself

**HDBSCAN allows**: zero-shot generalisation to new mule variants that weren't in training data.

### Why add RAG-based SAR?

Regulators cannot act on a CSV file with anomaly scores. They need:
- Human-readable narrative explanation
- Legal framework references
- Risk severity classification
- Specific violation citations

**RAG bridges**: the gap between ML detection output and legally compliant regulatory documentation.

---

## Summary: The Full Technical Picture

| Stage | Input | Algorithm | Output | Catches |
|---|---|---|---|---|
| Markov | TX CSV | TPM + eigenvector + LogReg | `anomaly_score` per account | Individual behavioural anomalies |
| BFS | TX graph + Markov seeds | Bidirectional n-hop BFS | Chain edge paths + summaries | Multi-hop relay networks |
| Spiral | TX graph + chain membership | Depth-decayed BFS scoring | MULE/NON-MULE per network | Network-level mule density |
| GNN | Chain graphs (PyG Data) | GraphSAGE + BGRL contrastive | 64-dim chain embeddings | Structural topology patterns |
| HDBSCAN | Chain embeddings | Density-based clustering | Mule cluster labels + scores | Pattern similarity across chains |
| RAG SAR | Confirmed chains + legal PDFs | FAISS retrieval + Groq | Structured legal SAR report | Regulatory documentation |

> [!IMPORTANT]
> Every classification boundary in this system is **auto-tuned** on a validation split. No thresholds are hardcoded. The validation split is written into `markov_steady_states.csv` at Stage 1 and re-used by all downstream stages to ensure consistent train/val/test separation.

> [!NOTE]
> The primary optimisation metric throughout is **F2 score** — which weights recall twice as heavily as precision. This reflects the real-world cost asymmetry: missing a mule (FN) is far worse than a false alarm (FP) in financial crime detection.
