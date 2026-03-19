import asyncio
import os
import json
from datetime import datetime
from pathlib import Path
from typing import Optional
import pandas as pd
import numpy as np

from fastapi import FastAPI, UploadFile, File, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from pipeline_runner import PipelineRunner

app = FastAPI(title="DETECTRA Backend API")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global state
pipeline_runner = None
websocket_connections = []
current_status = {
    "markov": "idle",
    "bfs": "idle",
    "bglr": "idle"
}

# Directories
UPLOAD_DIR = Path("uploads")
RESULTS_DIR = Path("results")
UPLOAD_DIR.mkdir(exist_ok=True)
RESULTS_DIR.mkdir(exist_ok=True)


class ConnectionManager:
    def __init__(self):
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)

    async def broadcast_log(self, message: str):
        data = json.dumps({"type": "log", "message": message})
        for connection in self.active_connections:
            try:
                await connection.send_text(data)
            except:
                pass

    async def broadcast_status(self, stage: str, status: str):
        data = json.dumps({"type": "status", "stage": stage, "status": status})
        for connection in self.active_connections:
            try:
                await connection.send_text(data)
            except:
                pass


manager = ConnectionManager()


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)


@app.post("/api/upload")
async def upload_csv(file: UploadFile = File(...)):
    """Upload CSV and start pipeline"""
    global pipeline_runner
    
    if not file.filename.endswith('.csv'):
        raise HTTPException(status_code=400, detail="Only CSV files are allowed")
    
    # Save uploaded file
    file_path = UPLOAD_DIR / "synthetic_mule_transactions.csv"
    content = await file.read()
    with open(file_path, 'wb') as f:
        f.write(content)
    
    await manager.broadcast_log(f"File uploaded: {file.filename}")
    await manager.broadcast_log(f"File size: {len(content)} bytes")
    
    # Validate CSV
    try:
        df = pd.read_csv(file_path)
        required_cols = ['account_id', 'counterparty', 'direction', 'amount', 'timestamp', 'label']
        missing_cols = [col for col in required_cols if col not in df.columns]
        
        if missing_cols:
            raise HTTPException(
                status_code=400, 
                detail=f"Missing required columns: {', '.join(missing_cols)}"
            )
        
        await manager.broadcast_log(f"CSV validated: {len(df)} transactions, {df['account_id'].nunique()} accounts")
        
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid CSV: {str(e)}")
    
    # Start pipeline
    pipeline_runner = PipelineRunner(manager, UPLOAD_DIR, RESULTS_DIR)
    asyncio.create_task(pipeline_runner.run())
    
    return {
        "status": "success",
        "message": "Pipeline started",
        "rows": len(df),
        "accounts": df['account_id'].nunique()
    }


@app.get("/api/status")
async def get_status():
    """Get current pipeline status"""
    return current_status


@app.get("/api/results/{stage}")
async def get_results(stage: str):
    """Get results for a specific stage"""
    if stage not in ["markov", "bfs", "bglr"]:
        raise HTTPException(status_code=400, detail="Invalid stage")
    
    if stage == "markov":
        return get_markov_results()
    elif stage == "bfs":
        return get_bfs_results()
    elif stage == "bglr":
        return get_bglr_results()


def get_markov_results():
    """Parse Markov results"""
    csv_path = RESULTS_DIR / "markov_steady_states.csv"
    if not csv_path.exists():
        raise HTTPException(status_code=404, detail="Markov results not found")
    
    df = pd.read_csv(csv_path)
    
    mule_count = (df['label'] == 'mule').sum()
    normal_count = (df['label'] == 'normal').sum()
    
    # Calculate metrics if available
    accuracy = precision = recall = f1 = 0.0
    
    if 'predicted_mule' in df.columns and 'actual_mule' in df.columns:
        y_true = df['actual_mule'].values
        y_pred = df['predicted_mule'].values
        
        tp = int(((y_pred == 1) & (y_true == 1)).sum())
        tn = int(((y_pred == 0) & (y_true == 0)).sum())
        fp = int(((y_pred == 1) & (y_true == 0)).sum())
        fn = int(((y_pred == 0) & (y_true == 1)).sum())
        
        accuracy = (tp + tn) / len(y_true) if len(y_true) > 0 else 0
        precision = tp / (tp + fp) if (tp + fp) > 0 else 0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0
    elif 'anomaly_score' in df.columns and 'label' in df.columns:
        # Calculate metrics from anomaly score if predicted_mule not available
        # Use threshold at 80th percentile (top 20%)
        threshold = df['anomaly_score'].quantile(0.80)
        y_pred = (df['anomaly_score'] >= threshold).astype(int)
        y_true = (df['label'] == 'mule').astype(int)
        
        tp = int(((y_pred == 1) & (y_true == 1)).sum())
        tn = int(((y_pred == 0) & (y_true == 0)).sum())
        fp = int(((y_pred == 1) & (y_true == 0)).sum())
        fn = int(((y_pred == 0) & (y_true == 1)).sum())
        
        accuracy = (tp + tn) / len(y_true) if len(y_true) > 0 else 0
        precision = tp / (tp + fp) if (tp + fp) > 0 else 0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0
    
    return {
        "total_accounts": int(len(df)),
        "mule_count": int(mule_count),
        "normal_count": int(normal_count),
        "accuracy": float(accuracy),
        "precision": float(precision),
        "recall": float(recall),
        "f1": float(f1)
    }


def get_bfs_results():
    """Parse BFS results and build graph"""
    paths_csv = RESULTS_DIR / "bfs_transaction_paths.csv"
    summary_csv = RESULTS_DIR / "bfs_chain_summary.csv"
    
    if not paths_csv.exists() or not summary_csv.exists():
        raise HTTPException(status_code=404, detail="BFS results not found")
    
    paths_df = pd.read_csv(paths_csv)
    summary_df = pd.read_csv(summary_csv)
    
    # Build graph data
    nodes = {}
    edges = []
    
    for _, row in paths_df.iterrows():
        src = row['src']
        dst = row['dst']
        
        # Add source node
        if src not in nodes:
            nodes[src] = {
                'id': src,
                'label': row.get('src_gt_label', 'unknown'),
                'is_mule': row.get('src_gt_label') == 'mule',
                'inflow': 0,
                'outflow': 0,
                'connections': 0,
                'anomaly_score': row.get('src_anomaly', 0)
            }
        
        # Add destination node
        if dst not in nodes:
            nodes[dst] = {
                'id': dst,
                'label': row.get('dst_gt_label', 'unknown'),
                'is_mule': row.get('dst_gt_label') == 'mule',
                'inflow': 0,
                'outflow': 0,
                'connections': 0,
                'anomaly_score': row.get('dst_anomaly', 0)
            }
        
        # Update flows
        amount = row.get('total_amount', 0)
        nodes[src]['outflow'] += amount
        nodes[dst]['inflow'] += amount
        nodes[src]['connections'] += 1
        nodes[dst]['connections'] += 1
        
        # Add edge
        edges.append({
            'source': src,
            'target': dst,
            'amount': amount,
            'tx_count': row.get('tx_count', 1)
        })
    
    return {
        "total_chains": len(summary_df),
        "accounts_count": len(nodes),
        "total_flow": float(summary_df['total_flow_amount'].sum()),
        "avg_depth": float(summary_df['max_hop_depth'].mean()),
        "mule_ratio": float(summary_df['mule_ratio'].mean()),
        "graph": {
            "nodes": list(nodes.values()),
            "edges": edges
        }
    }


def get_bglr_results():
    """Parse BGLR results"""
    confirmed_csv = RESULTS_DIR / "confirmed_mule_chains.csv"
    clusters_csv = RESULTS_DIR / "chain_clusters.csv"
    
    if not confirmed_csv.exists():
        raise HTTPException(status_code=404, detail="BGLR results not found")
    
    df = pd.read_csv(confirmed_csv)
    
    confirmed_mules = df['confirmed_mule_chain'].sum() if 'confirmed_mule_chain' in df.columns else 0
    total_chains = len(df)
    
    # Load clusters if available
    total_clusters = 0
    if clusters_csv.exists():
        clusters_df = pd.read_csv(clusters_csv)
        total_clusters = clusters_df['cluster_label'].nunique()
    
    # Build simplified graph from confirmed mules
    graph_data = get_bfs_results()  # Reuse BFS graph but filter
    
    return {
        "confirmed_mules": int(confirmed_mules),
        "total_clusters": int(total_clusters),
        "detection_rate": float(confirmed_mules / total_chains) if total_chains > 0 else 0,
        "false_positives_removed": int(total_chains - confirmed_mules),
        "graph": graph_data["graph"]
    }


@app.get("/api/download/{stage}")
async def download_csv(stage: str):
    """Download CSV results"""
    file_map = {
        "markov": "markov_steady_states.csv",
        "bfs": "bfs_transaction_paths.csv",
        "bglr": "confirmed_mule_chains.csv"
    }
    
    if stage not in file_map:
        raise HTTPException(status_code=400, detail="Invalid stage")
    
    file_path = RESULTS_DIR / file_map[stage]
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File not found")
    
    return FileResponse(
        path=file_path,
        filename=file_map[stage],
        media_type="text/csv"
    )


@app.get("/api/search/{account_id}")
async def search_account(account_id: str):
    """Search for account in results"""
    # Search in BFS results
    paths_csv = RESULTS_DIR / "bfs_transaction_paths.csv"
    if not paths_csv.exists():
        raise HTTPException(status_code=404, detail="No results available")
    
    df = pd.read_csv(paths_csv)
    account_data = df[(df['src'] == account_id) | (df['dst'] == account_id)]
    
    if account_data.empty:
        raise HTTPException(status_code=404, detail="Account not found")
    
    return {
        "account_id": account_id,
        "found": True,
        "transactions": len(account_data)
    }


@app.get("/")
async def root():
    return {"message": "DETECTRA Backend API", "status": "running"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
