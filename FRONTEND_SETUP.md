# DETECTRA - Complete Setup Guide

This guide will help you set up and run the complete DETECTRA system with the new frontend.

## System Architecture

```
┌─────────────────┐
│   Frontend      │  React + Vite (Port 3000)
│   (React)       │  - CSV Upload
└────────┬────────┘  - Real-time Logs
         │           - Graph Visualization
         │ HTTP/WS
         │
┌────────▼────────┐
│   Backend       │  FastAPI (Port 8000)
│   (FastAPI)     │  - API Endpoints
└────────┬────────┘  - WebSocket Server
         │           - Pipeline Orchestration
         │
    ┌────▼────┐
    │ Pipeline│
    └────┬────┘
         │
    ┌────▼────────────────────┐
    │  Markov → BFS → BGLR   │
    └─────────────────────────┘
```

## Prerequisites

- Python 3.8+
- Node.js 16+
- npm or yarn

## Installation

### 1. Backend Setup

```bash
cd backend
pip install -r requirements.txt
```

### 2. Frontend Setup

```bash
cd frontend
npm install
```

## Running the System

### Option 1: Manual Start (Recommended for Development)

**Terminal 1 - Backend:**
```bash
cd backend
python main.py
```

Backend will run on `http://localhost:8000`

**Terminal 2 - Frontend:**
```bash
cd frontend
npm run dev
```

Frontend will run on `http://localhost:3000`

### Option 2: Production Build

**Backend:**
```bash
cd backend
uvicorn main:app --host 0.0.0.0 --port 8000
```

**Frontend:**
```bash
cd frontend
npm run build
npm run preview
```

## Usage Flow

1. **Open Frontend**: Navigate to `http://localhost:3000`

2. **Upload CSV**: 
   - Click "Start Analysis" button
   - Upload your transaction CSV file
   - Required columns: `account_id, counterparty, direction, amount, timestamp, label`

3. **Monitor Pipeline**:
   - Watch real-time logs in the left panel
   - Track pipeline progress in the timeline
   - See loading bars for each stage

4. **View Results**:
   - **Markov Stage**: Statistics on anomaly detection
   - **BFS Stage**: Interactive transaction graph + chain metrics
   - **BGLR Stage**: Confirmed mule chains + clustering results

5. **Interact with Graph**:
   - Hover over nodes to see details
   - Click nodes to select and zoom
   - Use search bar to find specific accounts
   - Filter by mule/normal accounts
   - Download CSV results

## Pipeline Stages

### Stage 1: Markov Model
- **Input**: `synthetic_mule_transactions.csv`
- **Output**: `markov_steady_states.csv`
- **Duration**: ~30 seconds
- **Shows**: Anomaly scores, accuracy, precision, recall

### Stage 2: BFS Analysis
- **Input**: Transactions + Markov results
- **Output**: `bfs_transaction_paths.csv`, `bfs_chain_summary.csv`
- **Duration**: ~1-2 minutes
- **Shows**: Transaction chains, graph visualization

### Stage 3: BGLR Model
- **Input**: BFS results
- **Output**: `confirmed_mule_chains.csv`, `chain_clusters.csv`
- **Duration**: ~2-3 minutes (depends on epochs)
- **Shows**: Confirmed mules, clustering, final classification

## API Endpoints

- `POST /api/upload` - Upload CSV and start pipeline
- `GET /api/status` - Get current pipeline status
- `GET /api/results/markov` - Get Markov results
- `GET /api/results/bfs` - Get BFS results with graph
- `GET /api/results/bglr` - Get BGLR results
- `GET /api/download/{stage}` - Download CSV for stage
- `GET /api/search/{account_id}` - Search for account
- `WS /ws` - WebSocket for real-time logs

## WebSocket Protocol

### Client → Server
Connect to `ws://localhost:8000/ws`

### Server → Client

**Log Message:**
```json
{
  "type": "log",
  "message": "[MARKOV] Processing accounts..."
}
```

**Status Update:**
```json
{
  "type": "status",
  "stage": "markov",
  "status": "running"
}
```

Status values: `idle`, `running`, `completed`, `failed`

## Troubleshooting

### Backend Issues

**Port already in use:**
```bash
# Change port in backend/main.py or use:
uvicorn main:app --port 8001
```

**Module not found:**
```bash
pip install -r requirements.txt
```

**Pipeline fails:**
- Check that Python scripts exist in MARKOV/, BFS/, BGLR2/
- Verify CSV format matches requirements
- Check logs in terminal

### Frontend Issues

**Port already in use:**
```bash
# Change port in vite.config.js
```

**WebSocket connection failed:**
- Ensure backend is running
- Check browser console for errors
- Verify WebSocket URL in api.js

**Graph not rendering:**
- Check browser console
- Ensure BFS results contain valid graph data
- Try refreshing the page

## File Structure

```
.
├── frontend/                 # React frontend
│   ├── src/
│   │   ├── components/      # UI components
│   │   ├── services/        # API & WebSocket
│   │   └── App.jsx
│   ├── package.json
│   └── vite.config.js
│
├── backend/                  # FastAPI backend
│   ├── main.py              # API server
│   ├── pipeline_runner.py   # Pipeline orchestration
│   ├── requirements.txt
│   └── uploads/             # Uploaded CSVs
│       └── results/         # Pipeline outputs
│
├── MARKOV/                   # Markov model
│   └── markow_2nd.py
│
├── BFS/                      # BFS analysis
│   └── bfs2.py
│
└── BGLR2/                    # BGLR model
    └── run_pipeline.py
```

## Performance Notes

- **Graph Rendering**: Large graphs (>1000 nodes) may be slow. Consider filtering.
- **WebSocket**: Logs are streamed in real-time. Disable if performance is an issue.
- **BGLR Training**: Reduce epochs (--epochs 20) for faster results during testing.

## Security Notes

- This is a development setup. For production:
  - Enable HTTPS
  - Add authentication
  - Validate all inputs
  - Use environment variables for secrets
  - Enable CORS only for specific origins

## Next Steps

1. Test with sample data
2. Customize UI colors/branding
3. Add user authentication
4. Deploy to production server
5. Add database for result persistence
6. Implement result caching

## Support

For issues or questions, check:
- Backend logs in terminal
- Frontend console (F12)
- Network tab for API calls
- WebSocket messages in console
