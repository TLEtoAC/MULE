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
from dotenv import load_dotenv

import uuid
import threading
import subprocess
import json
import re

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), '.env'))

app = Flask(__name__)
# Max upload size: 50MB (adjust as needed)
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024
CORS(app)

# File paths - relative to project root
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Engineered dataset paths
ENGINEERED_DIR = os.path.join(BASE_DIR, "Data", "Engineered")
ENGINEERED_BANKS = {
    'SBI':  os.path.join(ENGINEERED_DIR, "SBI_Engineered.csv"),
    'BOM':  os.path.join(ENGINEERED_DIR, "BOM_Engineered.csv"),
    'HDFC': os.path.join(ENGINEERED_DIR, "HDFC_Engineered.csv"),
    'PNB':  os.path.join(ENGINEERED_DIR, "PNB_Engineered.csv"),
    'AXIS': os.path.join(ENGINEERED_DIR, "AXIS_Engineered.csv"),
}
MARKOV_FILE = os.path.join(BASE_DIR, "markov_steady_states.csv")
BFS_PATHS_FILE = os.path.join(BASE_DIR, "bfs_transaction_paths.csv")
BFS_SUMMARY_FILE = os.path.join(BASE_DIR, "bfs_chain_summary.csv")
CHAIN_CLUSTERS_FILE = os.path.join(BASE_DIR, "results/chain_clusters.csv")
CONFIRMED_MULES_FILE = os.path.join(BASE_DIR, "results/confirmed_mule_chains.csv")
ACCOUNTS_FILE = os.path.join(BASE_DIR, "accounts.csv")
MULE_CHAINS_FILE = os.path.join(BASE_DIR, "mule_chains.csv")
SAR_REPORTS_FILE = os.path.join(BASE_DIR, "sar_reports.csv")
TRANSACTIONS_FILE = os.path.join(BASE_DIR, "synthetic_mule_transactions.csv")
SAR_LEGAL_DOCS_DIR = os.path.join(BASE_DIR, "SAR", "legal_docs")

GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")

# Global data cache and job tracking
data_cache = {
    'markov': pd.DataFrame(),
    'bfs_paths': pd.DataFrame(),
    'bfs_summary': pd.DataFrame(),
    'clusters': pd.DataFrame(),
    'confirmed_mules': pd.DataFrame(),
    'accounts': pd.DataFrame(),
    'mule_chains': pd.DataFrame(),
    'sar_reports': pd.DataFrame(),
    'transactions': pd.DataFrame(),
    'engineered': pd.DataFrame()
}
jobs = {}

# Status of heavy background data loading
engineered_data_status = 'pending'  # pending, loading, complete, error
engineered_data_error = None


def load_critical_data():
    """Load small core result files synchronously."""
    print("\n[STARTUP] Loading critical pipeline results...")
    
    for attr, path, label in [
        ('markov',          MARKOV_FILE,         'Markov steady states'),
        ('bfs_paths',       BFS_PATHS_FILE,      'BFS transaction paths'),
        ('bfs_summary',     BFS_SUMMARY_FILE,    'BFS chain summaries'),
        ('clusters',        CHAIN_CLUSTERS_FILE, 'chain clusters'),
        ('confirmed_mules', CONFIRMED_MULES_FILE,'confirmed mule chains'),
        ('accounts',        ACCOUNTS_FILE,       'accounts'),
        ('mule_chains',     MULE_CHAINS_FILE,    'mule chains'),
        ('sar_reports',     SAR_REPORTS_FILE,    'SAR reports'),
        ('transactions',    TRANSACTIONS_FILE,   'transactions')
    ]:
        if os.path.exists(path):
            try:
                data_cache[attr] = pd.read_csv(path)
                print(f"  [OK] {label}: {len(data_cache[attr])} rows")
            except Exception as e:
                print(f"  [ERR] Failed to load {label}: {e}")
        else:
            print(f"  [SKIP] {label} not found (will generate on first upload)")

    print("[STARTUP] Critical data ready.\n")
    return True

def load_engineered_data_thread():
    """Background thread to load massive engineered datasets (~3GB+)."""
    global engineered_data_status, engineered_data_error
    
    print("[BG-LOAD] Starting background load of engineered bank datasets...")
    engineered_data_status = 'loading'
    
    try:
        eng_frames = []
        for bank_key, path in ENGINEERED_BANKS.items():
            if os.path.exists(path):
                try:
                    print(f"[BG-LOAD] Reading {bank_key} dataset (limited to 100k rows)...")
                    df = pd.read_csv(path, low_memory=False, nrows=100000)
                    df['_bank'] = bank_key
                    eng_frames.append(df)
                    print(f"[BG-LOAD] Loaded {bank_key} ({len(df)} rows)")
                except Exception as ex:
                    print(f"[BG-LOAD] [WARN] Could not load {bank_key}: {ex}")
        
        if eng_frames:
            print("[BG-LOAD] Concatenating datasets...")
            data_cache['engineered'] = pd.concat(eng_frames, ignore_index=True)
            print(f"[BG-LOAD] [OK] Background load complete: {len(data_cache['engineered'])} rows total.")
            engineered_data_status = 'complete'
        else:
            print("[BG-LOAD] No engineered datasets found.")
            engineered_data_status = 'complete'
            
    except Exception as e:
        engineered_data_error = str(e)
        engineered_data_status = 'error'
        print(f"[BG-LOAD] [ERROR] Background load failed: {e}")

def load_all_data():
    """Legacy wrapper - now just loads critical data."""
    return load_critical_data()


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
        
        collected_output = []
        for line in iter(process.stdout.readline, ''):
            line = line.strip()
            if not line:
                continue
            
            # Keep a buffer of the last 20 lines for debugging errors
            collected_output.append(line)
            if len(collected_output) > 20:
                collected_output.pop(0)
            
            print(f"[JOB {job_id}] {line}")
            
            if "STEP 1: Running Markov Steady-State Computation" in line:
                current_stage = 'markov'
                jobs[job_id]['currentStage'] = 'markov'
                jobs[job_id]['stages']['markov']['status'] = 'running'
                jobs[job_id]['stages']['markov']['message'] = 'Running markow_2nd.py'
                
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
            # Capture the last bits of output which usually contain the Python traceback
            error_output = "\n".join(collected_output)
            jobs[job_id]['error'] = f"Pipeline script crashed (Code {process.returncode}). Output:\n{error_output}"
            print(f"[JOB {job_id}] ERROR: {jobs[job_id]['error']}")
            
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
        confirmed_df = data_cache.get('confirmed_mules', pd.DataFrame())
        if confirmed_df.empty:
            return jsonify({'error': 'Pipeline results not available yet. Please upload a CSV file first to run the pipeline.'}), 503

        # Get all confirmed mule chains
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
def _get_sar_csv():
    """Resolve the confirmed_mule_chains.csv path at call time (pipeline may have just run)."""
    primary  = os.path.join(BASE_DIR, "results", "confirmed_mule_chains.csv")
    fallback = os.path.join(BASE_DIR, "BGLR2", "results", "confirmed_mule_chains.csv")
    return primary if os.path.exists(primary) else fallback

sar_jobs = {}

def run_sar_thread(job_id, account_id, sar_csv=None):
    """Background thread: stream ragv3.py output to terminal in real time."""
    if sar_csv is None:
        sar_csv = _get_sar_csv()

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
    print(f"  [SAR] CSV source   : {sar_csv}")
    print(f"{sep}\n")

    try:
        # ragv3.py uses Groq via stdlib urllib — same Python as backend
        sar_python = sys.executable
        print(f"  [SAR] Using python : {sar_python}")
        print(f"  [SAR] Script       : {SAR_SCRIPT}")
        print(f"  [SAR] Launching ragv3.py …\n")

        process = subprocess.Popen(
            [sar_python, SAR_SCRIPT, account_id, sar_csv],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1
        )

        collected_lines = []
        json_line = None

        for raw_line in iter(process.stdout.readline, ''):
            line = raw_line.rstrip()
            print(f"  [SAR] {line}")

            stripped = line.strip()
            if stripped:
                collected_lines.append(stripped)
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

        sar_csv = _get_sar_csv()
        if not os.path.exists(sar_csv):
            return jsonify({'error': 'Pipeline results not found. Please run Upload & Analyze first.'}), 400

        job_id = str(uuid.uuid4())
        thread = threading.Thread(target=run_sar_thread, args=(job_id, account_id, sar_csv), daemon=True)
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



# ─── Banks API ────────────────────────────────────────────────────────────────

def _get_bank_data(bank_name=None):
    """Helper: return transactions/accounts filtered by bank."""
    tx = data_cache.get('transactions', pd.DataFrame())
    acc = data_cache.get('accounts', pd.DataFrame())
    chains = data_cache.get('mule_chains', pd.DataFrame())
    if bank_name and bank_name != 'all':
        if not tx.empty and 'from_bank_name' in tx.columns:
            tx = tx[tx['from_bank_name'] == bank_name]
        if not acc.empty and 'bank_name' in acc.columns:
            acc = acc[acc['bank_name'] == bank_name]
    return tx, acc, chains

@app.route('/api/banks/list', methods=['GET'])
def banks_list():
    acc = data_cache.get('accounts', pd.DataFrame())
    if acc.empty or 'bank_name' not in acc.columns:
        return jsonify({'banks': []})
    banks = sorted(acc['bank_name'].dropna().unique().tolist())
    return jsonify({'banks': banks})

@app.route('/api/banks/<bank_name>/summary', methods=['GET'])
def bank_summary(bank_name):
    try:
        tx, acc, chains = _get_bank_data(bank_name)
        flagged_acc = acc[acc['is_flagged'] == True] if not acc.empty and 'is_flagged' in acc.columns else pd.DataFrame()
        mule_tx = tx[tx['label'] == 'mule'] if not tx.empty and 'label' in tx.columns else pd.DataFrame()
        
        # Compliance score: 100 - (flagged_ratio * 100)
        compliance = 100.0
        if not acc.empty:
            compliance = round(100 - (len(flagged_acc) / max(len(acc), 1)) * 100, 1)

        return jsonify({
            'bankName': bank_name,
            'totalAccounts': len(acc),
            'flaggedMuleAccounts': len(flagged_acc),
            'suspiciousTransactionVolume': float(mule_tx['amount'].sum()) if not mule_tx.empty and 'amount' in mule_tx.columns else 0,
            'openCases': int((acc['risk_level'].isin(['high','critical'])).sum()) if not acc.empty and 'risk_level' in acc.columns else 0,
            'complianceScore': compliance,
            'branches': sorted(acc['branch_name'].dropna().unique().tolist()) if not acc.empty and 'branch_name' in acc.columns else [],
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/banks/<bank_name>/exposure', methods=['GET'])
def bank_exposure(bank_name):
    try:
        tx, acc, chains = _get_bank_data(bank_name)
        mule_tx = tx[tx['label'] == 'mule'] if not tx.empty and 'label' in tx.columns else pd.DataFrame()

        # Entry vs exit role
        entry_count = 0
        exit_count = 0
        if not mule_tx.empty and 'from_bank_name' in mule_tx.columns and 'to_bank_name' in mule_tx.columns:
            entry_count = int((mule_tx['to_bank_name'] == bank_name).sum())
            exit_count  = int((mule_tx['from_bank_name'] == bank_name).sum())

        # Top risky branches
        risky_branches = []
        if not acc.empty and 'branch_name' in acc.columns and 'is_flagged' in acc.columns:
            branch_risk = acc[acc['is_flagged'] == True].groupby('branch_name').size().sort_values(ascending=False).head(5)
            risky_branches = [{'branch': b, 'flaggedAccounts': int(c)} for b, c in branch_risk.items()]

        # Top counterpart banks
        counterpart_banks = []
        if not mule_tx.empty and 'to_bank_name' in mule_tx.columns:
            cp = mule_tx[mule_tx['from_bank_name'] == bank_name]['to_bank_name'].value_counts().head(5)
            counterpart_banks = [{'bank': b, 'txCount': int(c)} for b, c in cp.items()]

        return jsonify({
            'entryPointCount': entry_count,
            'exitPointCount': exit_count,
            'riskyBranches': risky_branches,
            'counterpartBanks': counterpart_banks,
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/banks/<bank_name>/trend', methods=['GET'])
def bank_trend(bank_name):
    try:
        tx, acc, _ = _get_bank_data(bank_name)
        if tx.empty or 'timestamp' not in tx.columns:
            return jsonify({'trend': []})
        mule_tx = tx[tx['label'] == 'mule'] if 'label' in tx.columns else tx
        mule_tx = mule_tx.copy()
        mule_tx['month'] = pd.to_datetime(mule_tx['timestamp'], errors='coerce').dt.to_period('M').astype(str)
        trend = mule_tx.groupby('month').agg(count=('amount','count'), volume=('amount','sum')).reset_index()
        return jsonify({'trend': trend.to_dict(orient='records')})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ─── Network API ──────────────────────────────────────────────────────────────

@app.route('/api/network/chains', methods=['GET'])
def network_chains():
    try:
        chains = data_cache.get('mule_chains', pd.DataFrame())
        confirmed = data_cache.get('confirmed_mules', pd.DataFrame())
        if chains.empty:
            # Fall back to confirmed_mules
            if confirmed.empty:
                return jsonify({'chains': []})
            result = confirmed.head(100).to_dict(orient='records')
            return jsonify({'chains': result})
        return jsonify({'chains': chains.head(200).fillna('').to_dict(orient='records')})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/network/chains/<int:chain_id>', methods=['GET'])
def network_chain_detail(chain_id):
    try:
        bfs_paths = data_cache.get('bfs_paths', pd.DataFrame())
        bfs_summary = data_cache.get('bfs_summary', pd.DataFrame())
        confirmed = data_cache.get('confirmed_mules', pd.DataFrame())
        mule_chains = data_cache.get('mule_chains', pd.DataFrame())
        tx = data_cache.get('transactions', pd.DataFrame())

        chain_paths = bfs_paths[bfs_paths['chain_id'] == chain_id] if not bfs_paths.empty else pd.DataFrame()
        chain_summary = bfs_summary[bfs_summary['chain_id'] == chain_id].iloc[0].to_dict() if not bfs_summary.empty and len(bfs_summary[bfs_summary['chain_id'] == chain_id]) > 0 else {}
        mule_info = confirmed[confirmed['chain_id'] == chain_id].iloc[0].to_dict() if not confirmed.empty and len(confirmed[confirmed['chain_id'] == chain_id]) > 0 else {}
        chain_meta = mule_chains[mule_chains['chain_id'] == chain_id].iloc[0].to_dict() if not mule_chains.empty and len(mule_chains[mule_chains['chain_id'] == chain_id]) > 0 else {}

        # Get enriched tx data for this chain
        chain_tx = []
        if not tx.empty and 'chain_id' in tx.columns:
            chain_tx = tx[tx['chain_id'] == chain_id][['account_id','counterparty','amount','timestamp','from_bank_name','to_bank_name','from_city','to_city','suspicion_reason','rbi_rule_triggered','risk_level']].head(50).fillna('').to_dict(orient='records')

        return jsonify({
            'chainId': chain_id,
            'summary': {k: (v.item() if hasattr(v, 'item') else v) for k, v in chain_summary.items()},
            'muleInfo': {k: (v.item() if hasattr(v, 'item') else v) for k, v in mule_info.items()},
            'chainMeta': {k: (v.item() if hasattr(v, 'item') else v) for k, v in chain_meta.items()},
            'paths': chain_paths.fillna('').to_dict(orient='records') if not chain_paths.empty else [],
            'transactions': chain_tx,
        })
    except Exception as e:
        import traceback; traceback.print_exc()
        return jsonify({'error': str(e)}), 500

@app.route('/api/network/typologies', methods=['GET'])
def network_typologies():
    try:
        chains = data_cache.get('mule_chains', pd.DataFrame())
        if chains.empty or 'typology' not in chains.columns:
            return jsonify({'typologies': []})
        counts = chains['typology'].value_counts().to_dict()
        return jsonify({'typologies': [{'name': k, 'count': v} for k, v in counts.items()]})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ─── Enforcement API ──────────────────────────────────────────────────────────

@app.route('/api/enforcement/cases', methods=['GET'])
def enforcement_cases():
    try:
        tx = data_cache.get('transactions', pd.DataFrame())
        chains = data_cache.get('mule_chains', pd.DataFrame())
        status_filter = request.args.get('status')
        severity_filter = request.args.get('severity')

        if not chains.empty and 'case_status' in chains.columns:
            df = chains.copy()
        elif not tx.empty and 'case_status' in tx.columns:
            df = tx.drop_duplicates(subset=['chain_id']).dropna(subset=['chain_id'])
        else:
            return jsonify({'cases': []})

        if status_filter:
            df = df[df['case_status'] == status_filter]
        if severity_filter and 'alert_severity' in df.columns:
            df = df[df['alert_severity'] == severity_filter]

        cases = df.head(100).fillna('').to_dict(orient='records')
        return jsonify({'cases': cases, 'total': len(df)})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/enforcement/sar-queue', methods=['GET'])
def enforcement_sar_queue():
    try:
        sar = data_cache.get('sar_reports', pd.DataFrame())
        if sar.empty:
            return jsonify({'queue': []})
        return jsonify({'queue': sar.fillna('').to_dict(orient='records'), 'total': len(sar)})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/enforcement/cases/<chain_id>', methods=['GET'])
def enforcement_case_detail(chain_id):
    try:
        tx = data_cache.get('transactions', pd.DataFrame())
        chains = data_cache.get('mule_chains', pd.DataFrame())
        sar = data_cache.get('sar_reports', pd.DataFrame())

        try:
            cid = int(chain_id)
        except:
            cid = chain_id

        chain_info = {}
        if not chains.empty and 'chain_id' in chains.columns:
            rows = chains[chains['chain_id'] == cid]
            if not rows.empty:
                chain_info = rows.iloc[0].fillna('').to_dict()

        chain_tx = []
        if not tx.empty and 'chain_id' in tx.columns:
            chain_tx = tx[tx['chain_id'] == cid].head(30).fillna('').to_dict(orient='records')

        sar_info = {}
        if not sar.empty and 'chain_id' in sar.columns:
            rows = sar[sar['chain_id'] == cid]
            if not rows.empty:
                sar_info = rows.iloc[0].fillna('').to_dict()

        return jsonify({'chainId': chain_id, 'chainInfo': chain_info, 'transactions': chain_tx, 'sarInfo': sar_info})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/enforcement/generate-summary', methods=['POST'])
def enforcement_generate_summary():
    """Groq-powered case summary generation."""
    try:
        body = request.get_json(force=True, silent=True) or {}
        case_data = body.get('caseData', {})
        if not GROQ_API_KEY:
            return jsonify({'error': 'GROQ_API_KEY not configured'}), 400

        import urllib.request
        prompt = f"""You are an AML investigator. Based on the following case data, write a concise formal investigator summary (max 150 words):

Chain ID: {case_data.get('chain_id', 'N/A')}
Typology: {case_data.get('typology', 'N/A')}
Total Amount: ₹{case_data.get('total_amount', 0):,.0f}
Chain Length: {case_data.get('chain_length', 'N/A')} accounts
Linked Banks: {case_data.get('linked_banks', 'N/A')}
Case Status: {case_data.get('case_status', 'N/A')}
Risk Score: {case_data.get('chain_risk_score', 'N/A')}

Write a formal, factual summary suitable for FIU-IND submission. Do not speculate beyond the data."""

        payload = json.dumps({
            "model": "llama-3.1-8b-instant",
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 300,
            "temperature": 0.3
        }).encode()

        req = urllib.request.Request(
            "https://api.groq.com/openai/v1/chat/completions",
            data=payload,
            headers={"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            result = json.loads(resp.read())
        text = result['choices'][0]['message']['content'].strip()
        return jsonify({'summary': text})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/enforcement/generate-escalation', methods=['POST'])
def enforcement_generate_escalation():
    """Groq-powered escalation note."""
    try:
        body = request.get_json(force=True, silent=True) or {}
        case_data = body.get('caseData', {})
        if not GROQ_API_KEY:
            return jsonify({'error': 'GROQ_API_KEY not configured'}), 400

        import urllib.request
        prompt = f"""You are a senior AML compliance officer. Write a brief escalation note (max 100 words) for the following case to be sent to FIU-IND:

Chain ID: {case_data.get('chain_id', 'N/A')}
Risk Score: {case_data.get('chain_risk_score', 'N/A')}
Typology: {case_data.get('typology', 'N/A')}
Total Amount: ₹{case_data.get('total_amount', 0):,.0f}
Linked Banks: {case_data.get('linked_banks', 'N/A')}

Be formal, concise, and factual."""

        payload = json.dumps({
            "model": "llama-3.1-8b-instant",
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 200,
            "temperature": 0.2
        }).encode()

        req = urllib.request.Request(
            "https://api.groq.com/openai/v1/chat/completions",
            data=payload,
            headers={"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            result = json.loads(resp.read())
        text = result['choices'][0]['message']['content'].strip()
        return jsonify({'escalation': text})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ─── RBI Brain API ────────────────────────────────────────────────────────────

def _list_legal_docs():
    docs = []
    if not os.path.exists(SAR_LEGAL_DOCS_DIR):
        return docs
    for fname in os.listdir(SAR_LEGAL_DOCS_DIR):
        if fname.endswith('.pdf'):
            docs.append({
                'filename': fname,
                'title': fname.replace('.pdf','').replace('_',' ').replace('-',' '),
                'category': 'AML/KYC' if 'KYC' in fname.upper() or 'AML' in fname.upper() else 'Regulatory',
                'path': os.path.join(SAR_LEGAL_DOCS_DIR, fname)
            })
    return docs

@app.route('/api/rbi/docs', methods=['GET'])
def rbi_docs():
    return jsonify({'docs': _list_legal_docs()})

@app.route('/api/rbi/compliance-score', methods=['GET'])
def rbi_compliance_score():
    try:
        acc = data_cache.get('accounts', pd.DataFrame())
        tx = data_cache.get('transactions', pd.DataFrame())
        chains = data_cache.get('mule_chains', pd.DataFrame())

        global_score = 85.0
        bank_scores = []

        if not acc.empty and 'bank_name' in acc.columns and 'is_flagged' in acc.columns:
            for bank, grp in acc.groupby('bank_name'):
                flagged = grp['is_flagged'].sum()
                score = round(100 - (flagged / max(len(grp), 1)) * 100, 1)
                bank_scores.append({'bank': bank, 'score': score, 'flaggedAccounts': int(flagged), 'totalAccounts': len(grp)})
            if bank_scores:
                global_score = round(sum(b['score'] for b in bank_scores) / len(bank_scores), 1)

        return jsonify({'globalScore': global_score, 'bankScores': sorted(bank_scores, key=lambda x: x['score'])})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/rbi/threshold-alerts', methods=['GET'])
def rbi_threshold_alerts():
    try:
        tx = data_cache.get('transactions', pd.DataFrame())
        alerts = []
        if tx.empty or 'amount' not in tx.columns:
            return jsonify({'alerts': alerts})

        # Near-threshold structuring (₹9L–₹10L)
        near_threshold = tx[(tx['amount'] >= 900000) & (tx['amount'] < 1000000)]
        if len(near_threshold) > 0:
            alerts.append({'type': 'structuring', 'description': f'{len(near_threshold)} transactions near ₹10L CTR threshold', 'count': len(near_threshold), 'severity': 'high'})

        # Large suspicious (>₹10L mule)
        large_mule = tx[(tx['amount'] >= 1000000) & (tx.get('label', pd.Series()) == 'mule')] if 'label' in tx.columns else pd.DataFrame()
        if len(large_mule) > 0:
            alerts.append({'type': 'large_suspicious', 'description': f'{len(large_mule)} mule transactions above ₹10L', 'count': len(large_mule), 'severity': 'critical'})

        # Rapid layered transfers (high velocity)
        if 'timestamp' in tx.columns and 'account_id' in tx.columns:
            tx2 = tx.copy()
            tx2['ts'] = pd.to_datetime(tx2['timestamp'], errors='coerce')
            velocity = tx2.groupby('account_id').apply(lambda g: len(g[g['ts'].dt.date == g['ts'].dt.date.mode()[0]]) if len(g) > 0 else 0)
            high_vel = (velocity > 20).sum()
            if high_vel > 0:
                alerts.append({'type': 'high_velocity', 'description': f'{int(high_vel)} accounts with >20 transactions in a single day', 'count': int(high_vel), 'severity': 'high'})

        return jsonify({'alerts': alerts})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/rbi/ask', methods=['POST'])
def rbi_ask():
    """Groq-powered compliance Q&A grounded in local legal docs."""
    try:
        body = request.get_json(force=True, silent=True) or {}
        question = (body.get('question') or '').strip()
        if not question:
            return jsonify({'error': 'question is required'}), 400
        if not GROQ_API_KEY:
            return jsonify({'error': 'GROQ_API_KEY not configured'}), 400

        # Build context from doc filenames (lightweight — no PDF parsing needed)
        docs = _list_legal_docs()
        doc_context = "\n".join([f"- {d['title']} ({d['category']})" for d in docs])

        import urllib.request
        prompt = f"""You are an RBI/AML compliance expert. Answer the following question based ONLY on Indian AML/KYC regulatory context. Be concise (max 150 words). Do not speculate.

Available regulatory documents:
{doc_context}

Question: {question}

Answer:"""

        payload = json.dumps({
            "model": "llama-3.1-8b-instant",
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 300,
            "temperature": 0.2
        }).encode()

        req = urllib.request.Request(
            "https://api.groq.com/openai/v1/chat/completions",
            data=payload,
            headers={"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            result = json.loads(resp.read())
        answer = result['choices'][0]['message']['content'].strip()
        return jsonify({'answer': answer, 'sources': [d['title'] for d in docs[:3]]})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/rbi/rule-map', methods=['POST'])
def rbi_rule_map():
    """Map a flagged chain/account to triggered RBI rules."""
    try:
        body = request.get_json(force=True, silent=True) or {}
        chain_id = body.get('chainId')
        tx = data_cache.get('transactions', pd.DataFrame())
        rules = []
        if not tx.empty and chain_id and 'chain_id' in tx.columns and 'rbi_rule_triggered' in tx.columns:
            chain_tx = tx[tx['chain_id'] == int(chain_id)]
            triggered = chain_tx['rbi_rule_triggered'].dropna().unique().tolist()
            for rule in triggered:
                rules.append({'rule': rule, 'interpretation': f'This chain triggered: {rule}', 'severity': 'high'})
        return jsonify({'rules': rules})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ─── User API ─────────────────────────────────────────────────────────────────

@app.route('/api/user/scan-transaction', methods=['POST'])
def user_scan_transaction():
    try:
        body = request.get_json(force=True, silent=True) or {}
        amount = float(body.get('amount', 0))
        account = str(body.get('account', ''))
        tx_type = str(body.get('txType', 'transfer'))

        risk_level = 'low'
        patterns = []
        recommendation = 'Transaction appears normal.'

        if amount >= 900000:
            risk_level = 'high'
            patterns.append('Near or above ₹10L CTR threshold')
            recommendation = 'This transaction may trigger a Cash Transaction Report (CTR) under PMLA 2002.'

        if amount >= 500000 and tx_type in ['transfer', 'wire']:
            risk_level = 'medium' if risk_level == 'low' else risk_level
            patterns.append('Large wire transfer')

        # Check if account is flagged
        acc_df = data_cache.get('accounts', pd.DataFrame())
        if not acc_df.empty and 'account_id' in acc_df.columns and account:
            match = acc_df[acc_df['account_id'] == account]
            if not match.empty and match.iloc[0].get('is_flagged', False):
                risk_level = 'critical'
                patterns.append('Account is flagged as suspected mule')
                recommendation = 'This account is flagged in the DETECTRA system. Do not proceed without compliance review.'

        return jsonify({'riskLevel': risk_level, 'patterns': patterns, 'recommendation': recommendation, 'shouldReport': risk_level in ['high','critical']})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/user/alerts', methods=['GET'])
def user_alerts():
    try:
        tx = data_cache.get('transactions', pd.DataFrame())
        if tx.empty or 'label' not in tx.columns:
            return jsonify({'alerts': []})
        mule_tx = tx[tx['label'] == 'mule'].head(20)
        alerts = []
        for _, row in mule_tx.iterrows():
            alerts.append({
                'type': 'suspicious_transaction',
                'account': str(row.get('account_id','')),
                'amount': float(row.get('amount', 0)),
                'timestamp': str(row.get('timestamp','')),
                'reason': str(row.get('suspicion_reason', 'Suspicious pattern detected')),
                'severity': str(row.get('alert_severity', 'medium')),
            })
        return jsonify({'alerts': alerts})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.errorhandler(404)
def not_found(e):
    return jsonify({'error': 'Endpoint not found'}), 404


# ─── Engineered Dataset Helpers ───────────────────────────────────────────────

def _eng():
    return data_cache.get('engineered', pd.DataFrame())

def _clean(val):
    """Convert numpy types to Python native for JSON serialisation."""
    if hasattr(val, 'item'):
        return val.item()
    if isinstance(val, float) and (np.isnan(val) or np.isinf(val)):
        return None
    return val

def _row_to_dict(row):
    return {k: _clean(v) for k, v in row.items()}


# ─── Enforcement: User Login ──────────────────────────────────────────────────

@app.route('/api/enforcement/user-login', methods=['POST'])
def enforcement_user_login():
    """Verify Aadhaar + AccountID and return masked profile."""
    try:
        body = request.get_json(force=True, silent=True) or {}
        account_id = str(body.get('accountId', '')).strip()
        aadhaar_raw = str(body.get('aadhaar', '')).strip().replace(' ', '')

        if not account_id or not aadhaar_raw:
            return jsonify({'error': 'accountId and aadhaar are required'}), 400

        eng = _eng()
        if eng.empty:
            return jsonify({'error': 'Dataset not loaded'}), 500

        # Normalise Aadhaar column (may have spaces)
        eng['_aadhaar_norm'] = eng['Aadhaar'].astype(str).str.replace(' ', '', regex=False)

        match = eng[
            (eng['AccountID'].astype(str).str.strip() == account_id) &
            (eng['_aadhaar_norm'] == aadhaar_raw)
        ]

        if match.empty:
            return jsonify({'error': 'No account found. Please check your Account ID and Aadhaar number.'}), 404

        row = match.iloc[0]

        # Mask sensitive fields
        name = str(row.get('Name', ''))
        phone = str(row.get('PhoneNumber', ''))
        masked_phone = phone[:4] + '****' + phone[-2:] if len(phone) >= 6 else phone
        aadhaar_disp = '****  ****  ' + aadhaar_raw[-4:] if len(aadhaar_raw) >= 4 else '****'

        return jsonify({
            'accountId': account_id,
            'name': name,
            'maskedPhone': masked_phone,
            'maskedAadhaar': aadhaar_disp,
            'bank': str(row.get('_bank', '')),
            'accountType': str(row.get('AccountType', '')),
            'accountStatus': str(row.get('AccountStatus', '')),
            'branchCode': str(row.get('BranchCode', '')),
            'city': str(row.get('Address_City', '')),
            'riskCategory': str(row.get('RiskCategory', '')),
            'kycLevel': str(row.get('KYCLevel', '')),
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/enforcement/user-profile/<account_id>', methods=['GET'])
def enforcement_user_profile(account_id):
    """Full risk profile + recent transactions for a verified account."""
    try:
        eng = _eng()
        if eng.empty:
            return jsonify({'error': 'Dataset not loaded'}), 500

        rows = eng[eng['AccountID'].astype(str).str.strip() == account_id]
        if rows.empty:
            return jsonify({'error': 'Account not found'}), 404

        # Account meta (first row)
        meta = rows.iloc[0]

        # Transaction history (all rows for this account, sorted by timestamp)
        tx_cols = ['transaction_id', 'transaction_timestamp', 'Amount', 'TxnType',
                   'payment_system', 'sender_bank_code', 'RiskCategory', 'utr_number']
        tx_cols_present = [c for c in tx_cols if c in rows.columns]
        transactions = rows[tx_cols_present].sort_values(
            'transaction_timestamp', ascending=False
        ).head(30).fillna('').to_dict(orient='records')

        # Risk stats
        risk_cat = str(meta.get('RiskCategory', 'Low'))
        total_tx = len(rows)
        total_debit = float(rows[rows['TxnType'] == 'Debit']['Amount'].sum()) if 'TxnType' in rows.columns and 'Amount' in rows.columns else 0
        total_credit = float(rows[rows['TxnType'] == 'Credit']['Amount'].sum()) if 'TxnType' in rows.columns and 'Amount' in rows.columns else 0

        # Alerts: high-risk transactions
        alerts = []
        if 'Amount' in rows.columns:
            high_val = rows[rows['Amount'] >= 500000]
            for _, r in high_val.head(5).iterrows():
                alerts.append({
                    'type': 'large_transaction',
                    'amount': float(r['Amount']),
                    'timestamp': str(r.get('transaction_timestamp', '')),
                    'severity': 'critical' if float(r['Amount']) >= 1000000 else 'high',
                    'message': f"Transaction of ₹{float(r['Amount']):,.0f} detected"
                })

        # SAR deadline: if risk is High/Critical, SAR due within 7 days of last tx
        sar_deadline = None
        sar_days_left = None
        if risk_cat.lower() in ('high', 'critical', 'medium risk', 'high risk'):
            last_tx_date = str(meta.get('LastTransactionDate', ''))
            if last_tx_date:
                try:
                    from datetime import timedelta
                    last_dt = datetime.strptime(last_tx_date[:10], '%Y-%m-%d')
                    deadline_dt = last_dt + timedelta(days=7)
                    sar_deadline = deadline_dt.strftime('%Y-%m-%d')
                    sar_days_left = (deadline_dt - datetime.now()).days
                except Exception:
                    pass

        return jsonify({
            'accountId': account_id,
            'name': str(meta.get('Name', '')),
            'bank': str(meta.get('_bank', '')),
            'accountType': str(meta.get('AccountType', '')),
            'accountStatus': str(meta.get('AccountStatus', '')),
            'branchCode': str(meta.get('BranchCode', '')),
            'city': str(meta.get('Address_City', '')),
            'state': str(meta.get('Address_State', '')),
            'riskCategory': risk_cat,
            'kycLevel': str(meta.get('KYCLevel', '')),
            'kycRefreshDue': str(meta.get('KYC_RefreshDue', '')),
            'income': _clean(meta.get('Income')),
            'occupation': str(meta.get('Occupation', '')),
            'accountOpenDate': str(meta.get('AccountOpeningDate', '')),
            'lastTransactionDate': str(meta.get('LastTransactionDate', '')),
            'totalTransactions': total_tx,
            'totalDebit': round(total_debit, 2),
            'totalCredit': round(total_credit, 2),
            'netFlow': round(total_credit - total_debit, 2),
            'transactions': transactions,
            'alerts': alerts,
            'sarDeadline': sar_deadline,
            'sarDaysLeft': sar_days_left,
        })
    except Exception as e:
        import traceback; traceback.print_exc()
        return jsonify({'error': str(e)}), 500


# ─── Network: Graph Data ──────────────────────────────────────────────────────

@app.route('/api/network/graph-data', methods=['GET'])
def network_graph_data():
    """Force-graph nodes and edges from engineered dataset."""
    try:
        eng = _eng()
        if eng.empty:
            return jsonify({'nodes': [], 'edges': []})

        limit = int(request.args.get('limit', 300))
        bank_filter = request.args.get('bank', '')

        df = eng.copy()
        if bank_filter:
            df = df[df['_bank'] == bank_filter.upper()]

        # Sample for performance
        df = df.head(limit)

        # Build nodes from AccountID
        node_map = {}
        for _, row in df.iterrows():
            aid = str(row['AccountID'])
            if aid not in node_map:
                risk = str(row.get('RiskCategory', 'Low')).lower()
                node_map[aid] = {
                    'id': aid,
                    'name': str(row.get('Name', aid)),
                    'bank': str(row.get('_bank', '')),
                    'city': str(row.get('Address_City', '')),
                    'risk': risk,
                    'riskScore': _clean(row.get('RiskScore', 0)) or 0,
                    'accountType': str(row.get('AccountType', '')),
                    'isFlagged': risk in ('high', 'high risk', 'critical'),
                }

        # Build edges from sender → receiver columns
        edges = []
        seen_edges = set()
        src_col = 'sender_bank_code' if 'sender_bank_code' in df.columns else None
        rcv_col = None
        for c in df.columns:
            if 'receiver' in c.lower() and 'bank' in c.lower():
                rcv_col = c
                break

        if src_col and rcv_col:
            for _, row in df.iterrows():
                src = str(row['AccountID'])
                dst_bank = str(row.get(rcv_col, ''))
                # Find a node in that bank to connect to
                bank_nodes = [n for n in node_map if node_map[n]['bank'] == dst_bank]
                if bank_nodes:
                    dst = bank_nodes[0]
                    key = f"{src}_{dst}"
                    if key not in seen_edges and src != dst:
                        seen_edges.add(key)
                        edges.append({
                            'source': src,
                            'target': dst,
                            'amount': _clean(row.get('Amount', 0)) or 0,
                            'txType': str(row.get('TxnType', '')),
                        })

        return jsonify({'nodes': list(node_map.values()), 'edges': edges[:500]})
    except Exception as e:
        import traceback; traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@app.route('/api/network/cross-bank-flow', methods=['GET'])
def network_cross_bank_flow():
    """Sankey data: money flow between banks."""
    try:
        eng = _eng()
        if eng.empty:
            return jsonify({'nodes': [], 'links': []})

        src_col = 'sender_bank_code'
        rcv_col = None
        for c in eng.columns:
            if 'receiver' in c.lower() and 'bank' in c.lower():
                rcv_col = c
                break

        if not src_col or not rcv_col or src_col not in eng.columns:
            return jsonify({'nodes': [], 'links': []})

        flow = eng.groupby([src_col, rcv_col])['Amount'].agg(['sum', 'count']).reset_index()
        flow.columns = ['source', 'target', 'volume', 'count']
        flow = flow[flow['source'] != flow['target']].sort_values('volume', ascending=False).head(30)

        all_banks = list(set(flow['source'].tolist() + flow['target'].tolist()))
        bank_idx = {b: i for i, b in enumerate(all_banks)}

        links = []
        for _, r in flow.iterrows():
            links.append({
                'source': bank_idx[r['source']],
                'target': bank_idx[r['target']],
                'value': float(r['volume']),
                'count': int(r['count']),
                'sourceBank': r['source'],
                'targetBank': r['target'],
            })

        return jsonify({
            'nodes': [{'id': i, 'name': b} for b, i in bank_idx.items()],
            'links': links,
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/network/velocity-heatmap', methods=['GET'])
def network_velocity_heatmap():
    """Transaction count by day-of-week × hour for heatmap."""
    try:
        eng = _eng()
        if eng.empty or 'transaction_timestamp' not in eng.columns:
            return jsonify({'data': []})

        df = eng[['transaction_timestamp', 'Amount', '_bank']].copy()
        df['ts'] = pd.to_datetime(df['transaction_timestamp'], errors='coerce')
        df = df.dropna(subset=['ts'])
        df['hour'] = df['ts'].dt.hour
        df['dow'] = df['ts'].dt.dayofweek  # 0=Mon

        heat = df.groupby(['dow', 'hour']).agg(count=('Amount', 'count'), volume=('Amount', 'sum')).reset_index()
        result = heat.to_dict(orient='records')
        for r in result:
            r['count'] = int(r['count'])
            r['volume'] = float(r['volume'])

        return jsonify({'data': result})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/network/path-finder', methods=['POST'])
def network_path_finder():
    """BFS path between two account IDs through transaction edges."""
    try:
        body = request.get_json(force=True, silent=True) or {}
        src = str(body.get('source', '')).strip()
        dst = str(body.get('target', '')).strip()
        if not src or not dst:
            return jsonify({'error': 'source and target accountIds required'}), 400

        eng = _eng()
        if eng.empty:
            return jsonify({'paths': [], 'found': False})

        # Build adjacency from sender → receiver account columns
        rcv_acc_col = None
        for c in eng.columns:
            if 'receiver' in c.lower() and 'account' in c.lower():
                rcv_acc_col = c
                break

        if not rcv_acc_col:
            return jsonify({'paths': [], 'found': False, 'message': 'No receiver account column found'})

        adj = {}
        for _, row in eng.iterrows():
            s = str(row['AccountID'])
            t = str(row.get(rcv_acc_col, ''))
            if s and t and s != t:
                adj.setdefault(s, set()).add(t)

        # BFS
        from collections import deque
        queue = deque([[src]])
        visited = {src}
        paths_found = []
        max_depth = 5

        while queue and len(paths_found) < 3:
            path = queue.popleft()
            node = path[-1]
            if node == dst:
                paths_found.append(path)
                continue
            if len(path) >= max_depth:
                continue
            for neighbor in adj.get(node, []):
                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.append(path + [neighbor])

        return jsonify({
            'found': len(paths_found) > 0,
            'paths': paths_found,
            'hops': [len(p) - 1 for p in paths_found],
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/network/account-deepdive/<account_id>', methods=['GET'])
def network_account_deepdive(account_id):
    """360° account profile for node click in graph."""
    try:
        eng = _eng()
        if eng.empty:
            return jsonify({'error': 'Dataset not loaded'}), 500

        rows = eng[eng['AccountID'].astype(str).str.strip() == account_id]
        if rows.empty:
            return jsonify({'error': 'Account not found'}), 404

        meta = rows.iloc[0]
        total_debit = float(rows[rows['TxnType'] == 'Debit']['Amount'].sum()) if 'TxnType' in rows.columns else 0
        total_credit = float(rows[rows['TxnType'] == 'Credit']['Amount'].sum()) if 'TxnType' in rows.columns else 0

        recent_tx = []
        tx_cols = ['transaction_id', 'transaction_timestamp', 'Amount', 'TxnType', 'payment_system']
        tx_cols_present = [c for c in tx_cols if c in rows.columns]
        if tx_cols_present:
            recent_tx = rows[tx_cols_present].sort_values('transaction_timestamp', ascending=False).head(10).fillna('').to_dict(orient='records')

        return jsonify({
            'accountId': account_id,
            'name': str(meta.get('Name', '')),
            'bank': str(meta.get('_bank', '')),
            'city': str(meta.get('Address_City', '')),
            'riskCategory': str(meta.get('RiskCategory', '')),
            'accountType': str(meta.get('AccountType', '')),
            'accountStatus': str(meta.get('AccountStatus', '')),
            'kycLevel': str(meta.get('KYCLevel', '')),
            'totalTransactions': len(rows),
            'totalDebit': round(total_debit, 2),
            'totalCredit': round(total_credit, 2),
            'netFlow': round(total_credit - total_debit, 2),
            'recentTransactions': recent_tx,
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/network/stats', methods=['GET'])
def network_stats():
    """Summary stats from engineered dataset for Network overview."""
    try:
        eng = _eng()
        if eng.empty:
            return jsonify({'totalAccounts': 0, 'highRisk': 0, 'banks': []})

        total = len(eng['AccountID'].unique()) if 'AccountID' in eng.columns else 0
        high_risk = 0
        if 'RiskCategory' in eng.columns:
            high_risk = int(eng[eng['RiskCategory'].str.lower().isin(['high', 'high risk', 'critical'])]['AccountID'].nunique())

        banks = []
        if '_bank' in eng.columns and 'RiskCategory' in eng.columns:
            for bank, grp in eng.groupby('_bank'):
                hr = int(grp[grp['RiskCategory'].str.lower().isin(['high', 'high risk', 'critical'])]['AccountID'].nunique())
                banks.append({'bank': bank, 'total': int(grp['AccountID'].nunique()), 'highRisk': hr})

        total_volume = float(eng['Amount'].sum()) if 'Amount' in eng.columns else 0

        return jsonify({
            'totalAccounts': total,
            'highRisk': high_risk,
            'totalVolume': total_volume,
            'banks': banks,
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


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

    # 1. Load critical data synchronously (fast)
    load_critical_data()

    # 2. Load heavy engineered data in background (slow)
    bg_thread = threading.Thread(target=load_engineered_data_thread, daemon=True)
    bg_thread.start()

    print("Starting Flask server on http://localhost:5001")
    print("API Endpoints:")
    print("  GET  /api/health          - Health check")
    print("  POST /api/upload          - Upload CSV & run pipeline")
    print("  POST /api/process         - Get pipeline results")
    print("  GET  /api/chain/<id>      - Get chain details")
    print("  GET  /api/account/<id>    - Get account Markov data")
    print("  GET  /api/statistics      - Get pipeline statistics")
    print()

    app.run(host='0.0.0.0', port=5001, debug=True)
