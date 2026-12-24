"""
Real Backend API Server for Transaction Analysis Pipeline
Serves actual results from MARKOV → BFS → BGLR2 pipeline
NO MOCK DATA - All responses come from real CSV/model files
"""

from flask import Flask, jsonify, request
from flask_cors import CORS
from werkzeug.utils import secure_filename
import pandas as pd
import numpy as np
import sys
import os
from datetime import datetime
from pathlib import Path

# Add project root to sys path to allow importing local modules
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import uuid
import threading
import subprocess
import json

# Windows consoles and redirected logs default to cp1252, which cannot print ✓/✗ or ₹.
for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8", errors="replace")
CHILD_ENV = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}

app = Flask(__name__)
# Max upload size: 50MB (adjust as needed)
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024
from backend.security import origins, protect
CORS(app, origins=origins(), allow_headers=["Authorization", "Content-Type"])
protect(app)

from backend.consumer import public
from backend.scam_guard import guard
app.register_blueprint(public)
app.register_blueprint(guard)
from backend.aml import aml
app.register_blueprint(aml)
from backend.simulation import sim
app.register_blueprint(sim)

# File paths - relative to project root
MARKOV_FILE = os.path.join(BASE_DIR, "markov_steady_states.csv")
BFS_PATHS_FILE = os.path.join(BASE_DIR, "bfs_transaction_paths.csv")
BFS_SUMMARY_FILE = os.path.join(BASE_DIR, "bfs_chain_summary.csv")
CHAIN_CLUSTERS_FILE = os.path.join(BASE_DIR, "results/chain_clusters.csv")
CONFIRMED_MULES_FILE = os.path.join(BASE_DIR, "results/confirmed_mule_chains.csv")
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")

# Global data cache and job tracking
data_cache = {}
jobs = {}
MAX_RUNNING = 2


def load_all_data():
    """Load all pipeline result files into memory"""
    try:
        print("Loading pipeline results...")
        
        # MARKOV results
        if os.path.exists(MARKOV_FILE):
            data_cache['markov'] = pd.read_csv(MARKOV_FILE, dtype={"account_id": str})
            print(f"✓ Loaded {len(data_cache['markov'])} Markov steady states")
        else:
            raise FileNotFoundError(f"Markov file not found: {MARKOV_FILE}")
        
        # BFS results
        if os.path.exists(BFS_PATHS_FILE):
            data_cache['bfs_paths'] = pd.read_csv(BFS_PATHS_FILE, dtype={"src": str, "dst": str})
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


def initial_job(input_csv):
    return {
        'filename': os.path.basename(input_csv),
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
    

def run_pipeline_thread(job_id, input_csv):
    try:
        command = [sys.executable, 'run_pipeline_all.py', '--input', input_csv, '--output', os.path.dirname(os.path.dirname(input_csv))]
        if os.getenv("MULE_MODEL"):
            command.extend(["--model", os.environ["MULE_MODEL"], "--profile",
                            "--threshold", os.getenv("MULE_THRESHOLD", "fixed")])
        process = subprocess.Popen(
            command,
            cwd=BASE_DIR,
            stdout=subprocess.PIPE, 
            stderr=subprocess.STDOUT, 
            text=True, encoding="utf-8", errors="replace", env=CHILD_ENV,
            bufsize=1
        )
        
        current_stage = 'markov'
        
        for line in iter(process.stdout.readline, ''):
            line = line.strip()
            if not line:
                continue
            print(f"[JOB {job_id}] {line}")
            
            if "STAGE 1: Markov Steady-State Computation" in line:
                current_stage = 'markov'
                jobs[job_id]['currentStage'] = 'markov'
                jobs[job_id]['stages']['markov']['status'] = 'running'
                jobs[job_id]['stages']['markov']['message'] = 'Running markov_2nd.py'
                
            elif "STAGE 2: BFS Chain Tracer" in line:
                current_stage = 'bfs'
                jobs[job_id]['currentStage'] = 'bfs'
                jobs[job_id]['stages']['markov']['status'] = 'complete'
                jobs[job_id]['stages']['markov']['progress'] = 100
                jobs[job_id]['stages']['markov']['endTime'] = int(datetime.now().timestamp() * 1000)
                jobs[job_id]['stages']['markov']['message'] = 'Markov states saved'
                
                jobs[job_id]['stages']['bfs']['status'] = 'running'
                jobs[job_id]['stages']['bfs']['startTime'] = int(datetime.now().timestamp() * 1000)
                jobs[job_id]['stages']['bfs']['message'] = 'Tracing multi-hop structures...'
                
            elif "STAGE 3: BGLR GNN Pipeline" in line:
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
            jobs[job_id]['stages']['bglr']['status'] = 'complete'
            jobs[job_id]['stages']['bglr']['progress'] = 100
            jobs[job_id]['stages']['bglr']['endTime'] = int(datetime.now().timestamp() * 1000)
            jobs[job_id]['stages']['bglr']['message'] = 'Classification successful'
            jobs[job_id]['status'] = 'complete'

        else:
            jobs[job_id]['status'] = 'error'
            jobs[job_id]['error'] = f"Pipeline script crashed with exit code {process.returncode}"
            
    except Exception as e:
        jobs[job_id]['status'] = 'error'
        print(f"[JOB {job_id}] {e}")
        jobs[job_id]['error'] = 'The analysis could not run. See the server log.'


@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify(status='ok')


@app.route('/upload', methods=['POST'])
def upload_csv():
    """Receive CSV upload and start processing"""
    try:
        # Each analysis loads a large model. Too many at once can exhaust the server's memory.
        if sum(job['status'] == 'running' for job in list(jobs.values())) >= MAX_RUNNING:
            return jsonify(error='Other uploads are still being analysed. Try again shortly.'), 429
        if 'file' not in request.files:
            return jsonify({'error': 'No file part in request'}), 400
        file = request.files['file']
        if file.filename == '':
            return jsonify({'error': 'No selected file'}), 400
            
        if not file.filename.lower().endswith('.csv'):
            return jsonify({'error': 'File must be CSV'}), 400
            
        job_id = str(uuid.uuid4())
        directory = os.path.join(UPLOAD_DIR, job_id)
        directory = os.path.join(directory, "input")
        os.makedirs(directory)
        safe_name = secure_filename(file.filename)
        if not safe_name:
            safe_name = f"{uuid.uuid4()}.csv"
        save_path = os.path.join(directory, safe_name)
        file.save(save_path)
        
        # Start a thread to trace progress
        jobs[job_id] = initial_job(save_path)
        thread = threading.Thread(target=run_pipeline_thread, args=(job_id, save_path))
        thread.daemon = True
        thread.start()
        
        return jsonify({
            'jobId': job_id,
            'status': 'queued',
            'message': 'Upload successful, pipeline running...'
        }), 202
    except Exception as e:
        app.logger.exception('Request failed')
        return jsonify({'error': 'Internal server error'}), 500


@app.route('/status/<job_id>', methods=['GET'])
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


def completed_run(job_id):
    if isinstance(job_id, str) and jobs.get(job_id, {}).get("status") == "complete":
        return Path(UPLOAD_DIR) / job_id


def aml_source(job_id):
    """Statement file and results folder of a completed upload, for the AML desk."""
    directory = completed_run(job_id)
    if directory:
        return directory / "input" / jobs[job_id]["filename"], directory / "results"


app.config["RESOLVE_RUN"] = aml_source


@app.get("/workspace/<job_id>")
def workspace(job_id):
    directory = completed_run(job_id)
    if not directory:
        return jsonify(error="Upload unavailable. Please upload again."), 404
    from detection.evaluation import transactions
    from detection.temporal import transfers
    from detection.typologies import NONE, classify, labels

    filename = jobs[job_id]["filename"]
    events, _ = transactions(directory / "input" / filename)
    results = directory / "results"
    report = json.loads((results / "metrics.json").read_text())
    verdict = pd.read_csv(results / "account_verdicts.csv", dtype={"account_id": str})
    summary = events.assign(
        incoming=events.amount.where(events.direction == "in", 0),
        outgoing=events.amount.where(events.direction == "out", 0)
    ).groupby("account_id").agg(inflow=("incoming", "sum"), outflow=("outgoing", "sum"),
                                partners=("counterparty", "nunique"), entries=("amount", "size"))
    if "typologies" not in jobs[job_id]:
        jobs[job_id]["typologies"] = classify(events)
    accounts = (verdict.join(summary, on="account_id").join(jobs[job_id]["typologies"], on="account_id")
                .sort_values("review_rank"))
    accounts["mule_type"] = accounts.mule_type.fillna(NONE)
    for column in ("typologies", "evidence"):
        accounts[column] = accounts[column].apply(lambda v: v if isinstance(v, list) else [])
    payments = transfers(events)
    return jsonify(filename=filename, start=str(events.timestamp.min()), end=str(events.timestamp.max()),
                   payments=len(payments), volume=sum(t.amount for t in payments),
                   accounts=json.loads(accounts.to_json(orient="records")), report=report,
                   typologies=labels())


@app.route('/process', methods=['POST'])
def process_csv():
    """
    Process CSV endpoint - returns REAL pipeline results
    After the pipeline completes on an upload, this serves the results.
    """
    try:
        job_id = request.args.get("jobId")
        if job_id:
            directory = completed_run(job_id)
            if not directory:
                return jsonify(error="Upload unavailable"), 404
            confirmed_df = pd.read_csv(directory / "results/confirmed_mule_chains.csv")
            bfs_summary = pd.read_csv(directory / "bfs_chain_summary.csv")
            bfs_paths = pd.read_csv(directory / "bfs_transaction_paths.csv", dtype={"src": str, "dst": str})
            markov = pd.read_csv(directory / "markov_steady_states.csv")
        else:
            if not data_cache:
                return jsonify(error="Upload unavailable"), 404
            confirmed_df = data_cache['confirmed_mules']
            bfs_summary = data_cache['bfs_summary']
            bfs_paths = data_cache['bfs_paths']
            markov = data_cache['markov']

        # Build nodes from BFS paths
        nodes_dict = {}
        
        for _, row in bfs_paths.iterrows():
            chain_id = int(row['chain_id'])
            
            # Source node
            src_id = str(row['src'])
            if src_id not in nodes_dict:
                nodes_dict[src_id] = {
                    'id': src_id,
                    'label': row.get('src_prediction', row.get('src_gt_label', 'unknown')),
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
                    'label': row.get('dst_prediction', row.get('dst_gt_label', 'unknown')),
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
                'eventId': int(row['event_id']) if 'event_id' in row else len(edges),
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
            

            
            chains.append({
                'chainId': chain_id,
                'clusterLabel': int(row['cluster_label']),
                'muleScore': float(row['mule_score']),
                'isMuleCluster': bool(row['is_mule_cluster']),
                'confirmedMuleChain': bool(row['confirmed_mule_chain']),
                'gtMuleNodes': int(row.get('flagged_nodes', row.get('gt_mule_nodes', 0))),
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
                    'clusters': int(confirmed_df['cluster_label'].nunique()),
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
        app.logger.exception('Request failed')
        return jsonify({'error': 'Internal server error'}), 500


@app.route('/chain/<int:chain_id>', methods=['GET'])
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
                'gtMuleNodes': int(chain_row.get('flagged_nodes', chain_row.get('gt_mule_nodes', 0))),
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
                'srcGtLabel': path_row.get('src_prediction', path_row.get('src_gt_label', 'unknown')),
                'dstGtLabel': path_row.get('dst_prediction', path_row.get('dst_gt_label', 'unknown')),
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
                'gtMuleNodes': int(cluster_row.get('flagged_nodes', cluster_row.get('gt_mule_nodes', 0))),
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
        app.logger.exception('Request failed')
        return jsonify({'error': 'Internal server error'}), 500


@app.route('/account/<account_id>', methods=['GET'])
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
            'anomalyScore': float(row.get('risk_score', 1.0 - row['pi_S1'])),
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
        app.logger.exception('Request failed')
        return jsonify({'error': 'Internal server error'}), 500


@app.route('/statistics', methods=['GET'])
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
                'avgAnomalyScore': float(markov.get('risk_score', 1.0 - markov['pi_S1']).mean()),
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
                'totalFlowAmount': float(data_cache['bfs_paths'].drop_duplicates('event_id')['total_amount'].sum()
                                         if 'event_id' in data_cache['bfs_paths'] else bfs_summary['total_flow_amount'].sum()),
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
        app.logger.exception('Request failed')
        return jsonify({'error': 'Internal server error'}), 500



# ─── SAR Investigation ────────────────────────────────────────────────────────

SAR_DIR    = os.path.join(BASE_DIR, "SAR")
SAR_SCRIPT = os.path.join(SAR_DIR, "ragv3.py")
# Read directly from BGLR2 output – no file copying
BGLR2_CONFIRMED_MULES = CONFIRMED_MULES_FILE

sar_jobs = {}

def run_sar_thread(job_id, account_id, csv_path):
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
    print(f"  [SAR] CSV source   : {csv_path}")
    print(f"{sep}\n")

    try:
        candidates = [Path(SAR_DIR) / env / "bin/python" for env in (".venv", "langenv")]
        sar_python = next((str(p) for p in candidates if p.is_file()), sys.executable)
        print(f"  [SAR] Using python : {sar_python}")
        print(f"  [SAR] Script       : {SAR_SCRIPT}")
        print(f"  [SAR] Launching ragv3.py …\n")

        # Stream stdout + stderr together so we see everything live
        process = subprocess.Popen(
            [sar_python, SAR_SCRIPT, account_id, csv_path],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,   # merge stderr → stdout
            text=True, encoding="utf-8", errors="replace", env=CHILD_ENV,
            bufsize=1                   # line-buffered
        )

        missing_key = False
        json_line = None

        for raw_line in iter(process.stdout.readline, ''):
            line = raw_line.rstrip()
            missing_key |= "Set GROQ_API_KEY" in line

            stripped = line.strip()
            if stripped:

                # Capture the last JSON object emitted (our structured output)
                if stripped.startswith('{'):
                    json_line = stripped

        process.wait()
        print(f"\n  [SAR] Process exited with code {process.returncode}")

        if process.returncode != 0:
            err_msg = ("Set GROQ_API_KEY in SAR/.env or the server environment" if missing_key
                       else "SAR generation failed. Check Groq access, quota and local document retrieval.")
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
            sar_jobs[job_id]['output'] = parsed
            sar_jobs[job_id]['status'] = 'complete'

    except Exception as e:
        print(f"  [SAR] ✗ Exception: {e}\n")
        sar_jobs[job_id]['status'] = 'error'
        sar_jobs[job_id]['error'] = 'SAR generation failed. See the server log.'



@app.route('/sar/generate', methods=['POST'])
def sar_generate():
    """Start a SAR generation job for 'accountId'."""
    try:
        body = request.get_json(force=True, silent=True) or {}
        account_id = (body.get('accountId') or '').strip()
        if not account_id:
            return jsonify({'error': 'accountId is required'}), 400

        directory = completed_run(body.get("jobId"))
        if not directory:
            return jsonify(error="Select a completed upload first"), 404
        csv_path = str(directory / "results/confirmed_mule_chains.csv")

        job_id = str(uuid.uuid4())
        sar_jobs[job_id] = dict(status='running', account_id=account_id, output=None, error=None)
        thread = threading.Thread(target=run_sar_thread, args=(job_id, account_id, csv_path), daemon=True)
        thread.start()

        return jsonify({'jobId': job_id, 'status': 'running'}), 202
    except Exception as e:
        app.logger.exception('Request failed')
        return jsonify({'error': 'Internal server error'}), 500


@app.route('/sar/status/<job_id>', methods=['GET'])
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
        print("\n⚠ Warning: Failed to load pipeline data on startup. Waiting for upload...")
    
    print("Starting Flask server on http://localhost:5001")
    print("API Endpoints:")
    print("  GET  /health          - Health check")
    print("  POST /process         - Get pipeline results")
    print("  GET  /chain/<id>      - Get chain details")
    print("  GET  /account/<id>    - Get account Markov data")
    print("  GET  /statistics      - Get pipeline statistics")
    print()
    
    # The debugger can run code, so it is opt-in and local only.
    debug = os.getenv("FLASK_DEBUG") == "1"
    app.run(host='127.0.0.1' if debug else os.getenv("HOST", "127.0.0.1"), port=5001, debug=debug)
