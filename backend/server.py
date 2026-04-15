"""
Real Backend API Server for Transaction Analysis Pipeline
Serves actual results from MARKOV → BFS → BGLR2 pipeline
NO MOCK DATA - All responses come from real CSV/model files
"""

from flask import Flask, jsonify, request
from flask_cors import CORS
import pandas as pd
import numpy as np
import os
import sys
from datetime import datetime

import uuid
import threading
import subprocess
import json

app = Flask(__name__)
# Max upload size: 50MB (adjust as needed)
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024
CORS(app)

# File paths - relative to project root
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MARKOV_FILE = os.path.join(BASE_DIR, "markov_steady_states.csv")
BFS_PATHS_FILE = os.path.join(BASE_DIR, "bfs_transaction_paths.csv")
BFS_SUMMARY_FILE = os.path.join(BASE_DIR, "bfs_chain_summary.csv")
CHAIN_CLUSTERS_FILE = os.path.join(BASE_DIR, "results/chain_clusters.csv")
CONFIRMED_MULES_FILE = os.path.join(BASE_DIR, "results/confirmed_mule_chains.csv")

# Global data cache and job tracking
data_cache = {}
jobs = {}


def load_all_data():
    """Load all pipeline result files into memory"""
    try:
        print("Loading pipeline results...")
        
        # MARKOV results
        if os.path.exists(MARKOV_FILE):
            data_cache['markov'] = pd.read_csv(MARKOV_FILE)
            print(f"✓ Loaded {len(data_cache['markov'])} Markov steady states")
        else:
            raise FileNotFoundError(f"Markov file not found: {MARKOV_FILE}")
        
        # BFS results
        if os.path.exists(BFS_PATHS_FILE):
            data_cache['bfs_paths'] = pd.read_csv(BFS_PATHS_FILE)
            print(f"✓ Loaded {len(data_cache['bfs_paths'])} BFS transaction paths")
        else:
            raise FileNotFoundError(f"BFS paths file not found: {BFS_PATHS_FILE}")
        
        if os.path.exists(BFS_SUMMARY_FILE):
            data_cache['bfs_summary'] = pd.read_csv(BFS_SUMMARY_FILE)
            print(f"✓ Loaded {len(data_cache['bfs_summary'])} BFS chain summaries")
        else:
            raise FileNotFoundError(f"BFS summary file not found: {BFS_SUMMARY_FILE}")
        
        # BGLR2 results
        if os.path.exists(CHAIN_CLUSTERS_FILE):
            data_cache['clusters'] = pd.read_csv(CHAIN_CLUSTERS_FILE)
            print(f"✓ Loaded {len(data_cache['clusters'])} chain clusters")
        else:
            raise FileNotFoundError(f"Clusters file not found: {CHAIN_CLUSTERS_FILE}")
        
        if os.path.exists(CONFIRMED_MULES_FILE):
            data_cache['confirmed_mules'] = pd.read_csv(CONFIRMED_MULES_FILE)
            print(f"✓ Loaded {len(data_cache['confirmed_mules'])} confirmed mule chains")
        else:
            raise FileNotFoundError(f"Confirmed mules file not found: {CONFIRMED_MULES_FILE}")
        
        print("✓ All pipeline data loaded successfully\n")
        return True
        
        
    except Exception as e:
        print(f"✗ Error loading data: {str(e)}")
        return False


def run_pipeline_thread(job_id, filename):
    print(f"Starting pipeline thread for job {job_id}")
    jobs[job_id] = {
        'status': 'running',
        'currentStage': 'markov',
        'startTime': int(datetime.now().timestamp() * 1000),
        'stages': {
            'markov': {'status': 'running', 'progress': 0, 'message': 'Initializing run...', 'startTime': int(datetime.now().timestamp() * 1000), 'endTime': None},
            'bfs': {'status': 'pending', 'progress': 0, 'message': 'Waiting...', 'startTime': None, 'endTime': None},
            'bglr': {'status': 'pending', 'progress': 0, 'message': 'Waiting...', 'startTime': None, 'endTime': None}
        },
        'error': None
    }
    
    try:
        process = subprocess.Popen(
            [sys.executable, 'run_pipeline_all.py'], 
            cwd=BASE_DIR,
            stdout=subprocess.PIPE, 
            stderr=subprocess.STDOUT, 
            text=True,
            bufsize=1
        )
        
        current_stage = 'markov'
        
        for line in iter(process.stdout.readline, ''):
            line = line.strip()
            if not line:
                continue
            print(f"[JOB {job_id}] {line}")
            
            if "STEP 1: Running Markov Steady-State Computation" in line:
                current_stage = 'markov'
                jobs[job_id]['currentStage'] = 'markov'
                jobs[job_id]['stages']['markov']['status'] = 'running'
                jobs[job_id]['stages']['markov']['message'] = 'Running markov_2nd.py'
                
            elif "STEP 2: Running BFS Chain Tracer" in line:
                current_stage = 'bfs'
                jobs[job_id]['currentStage'] = 'bfs'
                jobs[job_id]['stages']['markov']['status'] = 'complete'
                jobs[job_id]['stages']['markov']['progress'] = 100
                jobs[job_id]['stages']['markov']['endTime'] = int(datetime.now().timestamp() * 1000)
                jobs[job_id]['stages']['markov']['message'] = 'Markov states saved'
                
                jobs[job_id]['stages']['bfs']['status'] = 'running'
                jobs[job_id]['stages']['bfs']['startTime'] = int(datetime.now().timestamp() * 1000)
                jobs[job_id]['stages']['bfs']['message'] = 'Tracing multi-hop structures...'
                
            elif "STEP 3: Running BGLR Pipeline" in line:
                current_stage = 'bglr'
                jobs[job_id]['currentStage'] = 'bglr'
                jobs[job_id]['stages']['bfs']['status'] = 'complete'
                jobs[job_id]['stages']['bfs']['progress'] = 100
                jobs[job_id]['stages']['bfs']['endTime'] = int(datetime.now().timestamp() * 1000)
                jobs[job_id]['stages']['bfs']['message'] = 'Chains established'
                
                jobs[job_id]['stages']['bglr']['status'] = 'running'
                jobs[job_id]['stages']['bglr']['startTime'] = int(datetime.now().timestamp() * 1000)
                jobs[job_id]['stages']['bglr']['message'] = 'Initializing GNN...'
                
            elif "PIPELINE COMPLETED SUCCESSFULLY" in line:
                pass
            
            elif "Executing" in line or "Saved" in line or "Epoch" in line:
                # Add a few percent of progress loosely
                jobs[job_id]['stages'][current_stage]['progress'] = min(99, jobs[job_id]['stages'][current_stage]['progress'] + 5)
                jobs[job_id]['stages'][current_stage]['message'] = line[:80]
                
        process.wait()
        
        if process.returncode == 0:
            jobs[job_id]['status'] = 'complete'
            jobs[job_id]['stages']['bglr']['status'] = 'complete'
            jobs[job_id]['stages']['bglr']['progress'] = 100
            jobs[job_id]['stages']['bglr']['endTime'] = int(datetime.now().timestamp() * 1000)
            jobs[job_id]['stages']['bglr']['message'] = 'Classification successful'
            
            # Reload data into memory so subsequent views fetch fresh data
            load_all_data()
        else:
            jobs[job_id]['status'] = 'error'
            jobs[job_id]['error'] = f"Pipeline script crashed with exit code {process.returncode}"
            
    except Exception as e:
        jobs[job_id]['status'] = 'error'
        jobs[job_id]['error'] = f"Python execution error: {str(e)}"


@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({
        'status': 'ok',
        'data_loaded': len(data_cache) > 0,
        'files': {
            'markov': len(data_cache.get('markov', [])),
            'bfs_paths': len(data_cache.get('bfs_paths', [])),
            'bfs_summary': len(data_cache.get('bfs_summary', [])),
            'clusters': len(data_cache.get('clusters', [])),
            'confirmed_mules': len(data_cache.get('confirmed_mules', []))
        }
    })


@app.route('/api/upload', methods=['POST'])
def upload_csv():
    """Receive CSV upload and start processing"""
    try:
        if 'file' not in request.files:
            return jsonify({'error': 'No file part in request'}), 400
        file = request.files['file']
        if file.filename == '':
            return jsonify({'error': 'No selected file'}), 400
            
        if not file.filename.endswith('.csv'):
            return jsonify({'error': 'File must be CSV'}), 400
            
        # Save to the root directory
        save_path = os.path.join(BASE_DIR, "synthetic_mule_transactions.csv")
        file.save(save_path)
        
        # Start a thread to trace progress
        job_id = str(uuid.uuid4())
        thread = threading.Thread(target=run_pipeline_thread, args=(job_id, file.filename))
        thread.daemon = True
        thread.start()
        
        return jsonify({
            'jobId': job_id,
            'status': 'queued',
            'message': 'Upload successful, pipeline running...'
        }), 202
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/status/<job_id>', methods=['GET'])
def get_status(job_id):
    """Get the current running status of a pipeline job"""
    if job_id not in jobs:
        # If it's the old 'real-pipeline-results' stub or missing
        if job_id == 'real-pipeline-results':
            return jsonify({'status': 'complete'})
        return jsonify({'error': 'Job ID not found'}), 404
        
    job = jobs[job_id]
    return jsonify({
        'jobId': job_id,
        'status': job['status'],
        'currentStage': job['currentStage'],
        'stages': job['stages'],
        'error': job.get('error')
    })


@app.route('/api/process', methods=['POST'])
def process_csv():
    """
    Process CSV endpoint - returns REAL pipeline results
    After the pipeline completes on an upload, this serves the results.
    """
    try:
        if not data_cache:
            return jsonify({'error': 'Pipeline data not loaded'}), 500
        
        # Get all confirmed mule chains
        confirmed_df = data_cache['confirmed_mules']
        bfs_summary = data_cache['bfs_summary']
        bfs_paths = data_cache['bfs_paths']
        markov = data_cache['markov']
        clusters = data_cache['clusters']
        
        # Build nodes from BFS paths
        nodes_dict = {}
        
        for _, row in bfs_paths.iterrows():
            chain_id = int(row['chain_id'])
            
            # Source node
            src_id = str(row['src'])
            if src_id not in nodes_dict:
                nodes_dict[src_id] = {
                    'id': src_id,
                    'label': row['src_gt_label'],
                    'anomalyScore': float(row['src_anomaly']),
                    'isSeedMule': bool(row['src_is_seed_mule']),
                    'role': row['src_role'],
                    'hopDepth': int(row['src_hop_depth']),
                    'chains': set()
                }
            nodes_dict[src_id]['chains'].add(chain_id)
            
            # Destination node
            dst_id = str(row['dst'])
            if dst_id not in nodes_dict:
                nodes_dict[dst_id] = {
                    'id': dst_id,
                    'label': row['dst_gt_label'],
                    'anomalyScore': float(row['dst_anomaly']),
                    'isSeedMule': bool(row['dst_is_seed_mule']),
                    'role': row['dst_role'],
                    'hopDepth': int(row['dst_hop_depth']),
                    'chains': set()
                }
            nodes_dict[dst_id]['chains'].add(chain_id)
        
        # Convert nodes to list
        nodes = []
        for node_id, node_data in nodes_dict.items():
            node_data['chains'] = list(node_data['chains'])
            nodes.append(node_data)
        
        # Build edges from BFS paths
        edges = []
        for _, row in bfs_paths.iterrows():
            edges.append({
                'source': str(row['src']),
                'target': str(row['dst']),
                'amount': float(row['total_amount']),
                'txCount': int(row['tx_count']),
                'avgAmount': float(row['avg_amount']),
                'chainId': int(row['chain_id']),
                'step': int(row['step']),
                'firstTxTime': str(row['first_tx_time']),
                'lastTxTime': str(row['last_tx_time']),
                'hoursSincePrev': float(row['hours_since_prev_step']) if pd.notna(row['hours_since_prev_step']) else None
            })
        
        # Build chains metadata
        chains = []
        for _, row in confirmed_df.iterrows():
            chain_id = int(row['chain_id'])
            
            # Get cluster info
            cluster_row = clusters[clusters['chain_id'] == chain_id].iloc[0] if len(clusters[clusters['chain_id'] == chain_id]) > 0 else None
            
            chains.append({
                'chainId': chain_id,
                'clusterLabel': int(row['cluster_label']),
                'muleScore': float(row['mule_score']),
                'isMuleCluster': bool(row['is_mule_cluster']),
                'confirmedMuleChain': bool(row['confirmed_mule_chain']),
                'gtMuleNodes': int(row['gt_mule_nodes']),
                'totalNodes': int(row['total_nodes']),
                'muleRatio': float(row['mule_ratio']),
                'totalFlowAmount': float(row['total_flow_amount']),
                'timeSpanHours': float(row['time_span_hours']),
                'dominantFlow': str(row['dominant_flow'])
            })
        
        # Pipeline metadata
        metadata = {
            'totalAccounts': len(markov),
            'totalChains': len(bfs_summary),
            'confirmedMuleChains': int(confirmed_df['confirmed_mule_chain'].sum()),
            'totalNodes': len(nodes),
            'totalEdges': len(edges),
            'stages': {
                'markov': {
                    'accounts': len(markov),
                    'muleAccounts': int(markov[markov['label'] == 'mule'].shape[0]) if 'label' in markov.columns else 0,
                    'normalAccounts': int(markov[markov['label'] == 'normal'].shape[0]) if 'label' in markov.columns else 0
                },
                'bfs': {
                    'chains': len(bfs_summary),
                    'totalPaths': len(bfs_paths),
                    'avgChainSize': float(bfs_summary['total_nodes'].mean()),
                    'maxHopDepth': int(bfs_summary['max_hop_depth'].max())
                },
                'bglr': {
                    'clusters': int(clusters['cluster_label'].nunique()),
                    'confirmedMules': int(confirmed_df['confirmed_mule_chain'].sum()),
                    'avgMuleScore': float(confirmed_df['mule_score'].mean())
                }
            }
        }
        
        return jsonify({
            'nodes': nodes,
            'edges': edges,
            'chains': chains,
            'metadata': metadata
        })
        
    except Exception as e:
        print(f"Error processing: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@app.route('/api/chain/<int:chain_id>', methods=['GET'])
def get_chain_details(chain_id):
    """Get detailed information for a specific chain"""
    try:
        if not data_cache:
            return jsonify({'error': 'Pipeline data not loaded'}), 500
        
        # Get chain summary
        summary = data_cache['bfs_summary']
        chain_summary = summary[summary['chain_id'] == chain_id]
        
        if len(chain_summary) == 0:
            return jsonify({'error': f'Chain {chain_id} not found'}), 404
        
        chain_row = chain_summary.iloc[0]
        
        # Get chain paths
        paths = data_cache['bfs_paths']
        chain_paths = paths[paths['chain_id'] == chain_id].sort_values('step')
        
        # Get cluster info
        clusters = data_cache['clusters']
        cluster_info = clusters[clusters['chain_id'] == chain_id]
        
        # Get confirmed mule info
        confirmed = data_cache['confirmed_mules']
        mule_info = confirmed[confirmed['chain_id'] == chain_id]
        
        # Build response
        response = {
            'chainId': chain_id,
            'summary': {
                'totalNodes': int(chain_row['total_nodes']),
                'maxHopDepth': int(chain_row['max_hop_depth']),
                'internalNodes': int(chain_row['internal_nodes']),
                'externalNodes': int(chain_row['external_nodes']),
                'seedMuleNodes': int(chain_row['seed_mule_nodes']),
                'gtMuleNodes': int(chain_row['gt_mule_nodes']),
                'muleRatio': float(chain_row['mule_ratio']),
                'flowEdges': int(chain_row['flow_edges']),
                'totalFlowAmount': float(chain_row['total_flow_amount']),
                'totalTxCount': int(chain_row['total_tx_count']),
                'chainStartTime': str(chain_row['chain_start_time']),
                'chainEndTime': str(chain_row['chain_end_time']),
                'timeSpanHours': float(chain_row['time_span_hours']),
                'dominantFlow': str(chain_row['dominant_flow'])
            },
            'paths': [],
            'cluster': None,
            'muleClassification': None
        }
        
        # Add paths
        for _, path_row in chain_paths.iterrows():
            response['paths'].append({
                'step': int(path_row['step']),
                'source': str(path_row['src']),
                'target': str(path_row['dst']),
                'srcRole': path_row['src_role'],
                'dstRole': path_row['dst_role'],
                'srcHopDepth': int(path_row['src_hop_depth']),
                'dstHopDepth': int(path_row['dst_hop_depth']),
                'srcIsSeedMule': bool(path_row['src_is_seed_mule']),
                'dstIsSeedMule': bool(path_row['dst_is_seed_mule']),
                'srcGtLabel': path_row['src_gt_label'],
                'dstGtLabel': path_row['dst_gt_label'],
                'srcAnomaly': float(path_row['src_anomaly']),
                'dstAnomaly': float(path_row['dst_anomaly']),
                'totalAmount': float(path_row['total_amount']),
                'txCount': int(path_row['tx_count']),
                'avgAmount': float(path_row['avg_amount']),
                'firstTxTime': str(path_row['first_tx_time']),
                'lastTxTime': str(path_row['last_tx_time']),
                'hoursSincePrev': float(path_row['hours_since_prev_step']) if pd.notna(path_row['hours_since_prev_step']) else None
            })
        
        # Add cluster info
        if len(cluster_info) > 0:
            cluster_row = cluster_info.iloc[0]
            response['cluster'] = {
                'clusterLabel': int(cluster_row['cluster_label']),
                'gtMuleNodes': int(cluster_row['gt_mule_nodes']),
                'embeddings': [float(cluster_row[f'emb_{i}']) for i in range(8) if f'emb_{i}' in cluster_row]
            }
        
        # Add mule classification
        if len(mule_info) > 0:
            mule_row = mule_info.iloc[0]
            response['muleClassification'] = {
                'muleScore': float(mule_row['mule_score']),
                'isMuleCluster': bool(mule_row['is_mule_cluster']),
                'confirmedMuleChain': bool(mule_row['confirmed_mule_chain'])
            }
        
        return jsonify(response)
        
    except Exception as e:
        print(f"Error getting chain details: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@app.route('/api/account/<account_id>', methods=['GET'])
def get_account_details(account_id):
    """Get Markov steady state details for a specific account"""
    try:
        if not data_cache:
            return jsonify({'error': 'Pipeline data not loaded'}), 500
        
        markov = data_cache['markov']
        account_data = markov[markov['account_id'] == account_id]
        
        if len(account_data) == 0:
            return jsonify({'error': f'Account {account_id} not found'}), 404
        
        row = account_data.iloc[0]
        
        response = {
            'accountId': account_id,
            'label': str(row['label']),
            'steadyState': {
                'pi_S1': float(row['pi_S1']),
                'pi_S2': float(row['pi_S2']),
                'pi_S3': float(row['pi_S3']),
                'pi_S4': float(row['pi_S4']),
                'pi_S5': float(row['pi_S5'])
            },
            'anomalyScore': 1.0 - float(row['pi_S1']),  # Computed as 1 - pi_S1
            'stateInterpretation': {
                'S1': 'Normal activity',
                'S2': 'Sudden inflow',
                'S3': 'Sudden outflow',
                'S4': 'High velocity',
                'S5': 'Dormant'
            }
        }
        
        return jsonify(response)
        
    except Exception as e:
        print(f"Error getting account details: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@app.route('/api/statistics', methods=['GET'])
def get_statistics():
    """Get overall pipeline statistics"""
    try:
        if not data_cache:
            return jsonify({'error': 'Pipeline data not loaded'}), 500
        
        markov = data_cache['markov']
        bfs_summary = data_cache['bfs_summary']
        confirmed = data_cache['confirmed_mules']
        clusters = data_cache['clusters']
        
        stats = {
            'markov': {
                'totalAccounts': len(markov),
                'muleAccounts': int(markov[markov['label'] == 'mule'].shape[0]) if 'label' in markov.columns else 0,
                'normalAccounts': int(markov[markov['label'] == 'normal'].shape[0]) if 'label' in markov.columns else 0,
                'avgAnomalyScore': float((1.0 - markov['pi_S1']).mean()),
                'stateDistribution': {
                    'S1_avg': float(markov['pi_S1'].mean()),
                    'S2_avg': float(markov['pi_S2'].mean()),
                    'S3_avg': float(markov['pi_S3'].mean()),
                    'S4_avg': float(markov['pi_S4'].mean()),
                    'S5_avg': float(markov['pi_S5'].mean())
                }
            },
            'bfs': {
                'totalChains': len(bfs_summary),
                'avgChainSize': float(bfs_summary['total_nodes'].mean()),
                'maxChainSize': int(bfs_summary['total_nodes'].max()),
                'minChainSize': int(bfs_summary['total_nodes'].min()),
                'avgHopDepth': float(bfs_summary['max_hop_depth'].mean()),
                'maxHopDepth': int(bfs_summary['max_hop_depth'].max()),
                'totalFlowAmount': float(bfs_summary['total_flow_amount'].sum()),
                'avgMuleRatio': float(bfs_summary['mule_ratio'].mean())
            },
            'bglr': {
                'totalClusters': int(clusters['cluster_label'].nunique()),
                'confirmedMuleChains': int(confirmed['confirmed_mule_chain'].sum()),
                'avgMuleScore': float(confirmed['mule_score'].mean()),
                'muleChainRatio': float(confirmed['confirmed_mule_chain'].sum() / len(confirmed))
            }
        }
        
        return jsonify(stats)
        
    except Exception as e:
        print(f"Error getting statistics: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500



# ─── SAR Investigation ────────────────────────────────────────────────────────

SAR_DIR    = os.path.join(BASE_DIR, "SAR")
SAR_SCRIPT = os.path.join(SAR_DIR, "ragv3.py")
# Read directly from BGLR2 output – no file copying
BGLR2_CONFIRMED_MULES = os.path.join(BASE_DIR, "BGLR2", "results", "confirmed_mule_chains.csv")

sar_jobs = {}

def run_sar_thread(job_id, account_id):
    """Background thread: stream ragv3.py output to terminal in real time."""
    sar_jobs[job_id] = {
        'status': 'running',
        'output': None,
        'error': None,
        'account_id': account_id
    }

    sep = "=" * 70
    print(f"\n{sep}")
    print(f"  [SAR] Job started  : {job_id}")
    print(f"  [SAR] Account ID   : {account_id}")
    print(f"  [SAR] CSV source   : {BGLR2_CONFIRMED_MULES}")
    print(f"{sep}\n")

    try:
        # Prefer the SAR langenv python; fall back to current interpreter
        sar_python = os.path.join(SAR_DIR, "langenv", "bin", "python")
        if not os.path.exists(sar_python):
            sar_python = sys.executable
        print(f"  [SAR] Using python : {sar_python}")
        print(f"  [SAR] Script       : {SAR_SCRIPT}")
        print(f"  [SAR] Launching ragv3.py …\n")

        # Stream stdout + stderr together so we see everything live
        process = subprocess.Popen(
            [sar_python, SAR_SCRIPT, account_id, BGLR2_CONFIRMED_MULES],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,   # merge stderr → stdout
            text=True,
            bufsize=1                   # line-buffered
        )

        collected_lines = []
        json_line = None

        for raw_line in iter(process.stdout.readline, ''):
            line = raw_line.rstrip()
            print(f"  [SAR] {line}")          # live terminal echo

            stripped = line.strip()
            if stripped:
                collected_lines.append(stripped)
                # Capture the last JSON object emitted (our structured output)
                if stripped.startswith('{'):
                    json_line = stripped

        process.wait()
        print(f"\n  [SAR] Process exited with code {process.returncode}")

        if process.returncode != 0:
            stderr_hint = collected_lines[-5:] if collected_lines else ["(no output)"]
            err_msg = " | ".join(stderr_hint)
            print(f"  [SAR] ✗ Error: {err_msg}\n")
            sar_jobs[job_id]['status'] = 'error'
            sar_jobs[job_id]['error'] = err_msg
            return

        if json_line is None:
            print(f"  [SAR] ✗ No JSON output found in ragv3.py stdout\n")
            sar_jobs[job_id]['status'] = 'error'
            sar_jobs[job_id]['error'] = "No JSON output from ragv3.py"
            return

        parsed = json.loads(json_line)
        if 'error' in parsed:
            print(f"  [SAR] ✗ ragv3.py returned error: {parsed['error']}\n")
            sar_jobs[job_id]['status'] = 'error'
            sar_jobs[job_id]['error'] = parsed['error']
        else:
            chain_count = parsed.get('total_chains', '?')
            print(f"  [SAR] ✓ Complete — {chain_count} chain(s) generated for {account_id}")
            print(f"{sep}\n")
            sar_jobs[job_id]['status'] = 'complete'
            sar_jobs[job_id]['output'] = parsed

    except Exception as e:
        print(f"  [SAR] ✗ Exception: {e}\n")
        sar_jobs[job_id]['status'] = 'error'
        sar_jobs[job_id]['error'] = str(e)



@app.route('/api/sar/generate', methods=['POST'])
def sar_generate():
    """Start a SAR generation job for 'accountId'."""
    try:
        body = request.get_json(force=True, silent=True) or {}
        account_id = (body.get('accountId') or '').strip()
        if not account_id:
            return jsonify({'error': 'accountId is required'}), 400

        if not os.path.exists(BGLR2_CONFIRMED_MULES):
            return jsonify({'error': 'BGLR2 results not found – run the pipeline first'}), 400

        job_id = str(uuid.uuid4())
        thread = threading.Thread(target=run_sar_thread, args=(job_id, account_id), daemon=True)
        thread.start()

        return jsonify({'jobId': job_id, 'status': 'running'}), 202
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/sar/status/<job_id>', methods=['GET'])
def sar_status(job_id):
    """Poll the status of a SAR generation job."""
    if job_id not in sar_jobs:
        return jsonify({'error': 'SAR job not found'}), 404
    job = sar_jobs[job_id]
    return jsonify({
        'jobId': job_id,
        'status': job['status'],
        'accountId': job.get('account_id'),
        'output': job.get('output'),
        'error': job.get('error')
    })


@app.errorhandler(404)
def not_found(e):
    return jsonify({'error': 'Endpoint not found'}), 404


@app.errorhandler(500)
def internal_error(e):
    return jsonify({'error': 'Internal server error'}), 500


if __name__ == '__main__':
    print("=" * 60)
    print("  MULE Transaction Analysis - Real Backend API")
    print("=" * 60)
    print()
    #1
    # Load data on startup
    if not load_all_data():
        print("\n✗ Failed to load pipeline data. Exiting.")
        sys.exit(1)
    
    print("Starting Flask server on http://localhost:5001")
    print("API Endpoints:")
    print("  GET  /api/health          - Health check")
    print("  POST /api/process         - Get pipeline results")
    print("  GET  /api/chain/<id>      - Get chain details")
    print("  GET  /api/account/<id>    - Get account Markov data")
    print("  GET  /api/statistics      - Get pipeline statistics")
    print()
    
    app.run(host='0.0.0.0', port=5001, debug=True)
