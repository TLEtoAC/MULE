# DETECTRA - AI Mule Detection Network

Complete full-stack implementation of the DETECTRA mule detection pipeline with a modern web interface.

## 🎯 Overview

DETECTRA is an end-to-end AI-powered system for detecting money mule accounts and transaction chains in financial networks. The system processes transaction data through three stages:

1. **Markov Model** - Anomaly detection using steady-state analysis
2. **BFS Analysis** - Transaction chain discovery using graph traversal
3. **BGLR Model** - GNN-based classification and clustering

## 🏗️ Architecture

```
┌──────────────────────────────────────────────────────────┐
│                     FRONTEND (React)                      │
│  - CSV Upload Interface                                   │
│  - Real-time Log Streaming (WebSocket)                   │
│  - Interactive Graph Visualization                        │
│  - Pipeline Progress Tracking                             │
│  - Statistics Dashboard                                   │
└────────────────────┬─────────────────────────────────────┘
                     │ HTTP/WebSocket
┌────────────────────▼─────────────────────────────────────┐
│                   BACKEND (FastAPI)                       │
│  - REST API Endpoints                                     │
│  - WebSocket Server (Real-time logs)                     │
│  - Pipeline Orchestration                                 │
│  - Result Processing & Graph Building                    │
└────────────────────┬─────────────────────────────────────┘
                     │
┌────────────────────▼─────────────────────────────────────┐
│                  PIPELINE EXECUTION                       │
│                                                           │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐ │
│  │   MARKOV    │ -> │     BFS     │ -> │    BGLR     │ │
│  │   MODEL     │    │  ANALYSIS   │    │    MODEL    │ │
│  └─────────────┘    └─────────────┘    └─────────────┘ │
│                                                           │
│  Input: CSV  →  Anomaly Scores  →  Chains  →  Results   │
└───────────────────────────────────────────────────────────┘
```

## ✨ Features

### Frontend
- ✅ Drag & drop CSV upload
- ✅ Real-time pipeline execution monitoring
- ✅ WebSocket-based log streaming
- ✅ Interactive force-directed graph visualization
- ✅ Account search with highlighting and zoom
- ✅ Filter by mule/normal accounts
- ✅ Dynamic statistics panels for each stage
- ✅ CSV download for all results
- ✅ Pipeline timeline with stage indicators
- ✅ Responsive design with glassmorphism UI
- ✅ Smooth animations and transitions

### Backend
- ✅ FastAPI REST API
- ✅ WebSocket server for real-time updates
- ✅ Async pipeline execution
- ✅ Automatic result parsing and graph building
- ✅ CSV validation and error handling
- ✅ File upload management
- ✅ Account search functionality

### Pipeline Integration
- ✅ Seamless integration with existing Python scripts
- ✅ Real-time log streaming from all stages
- ✅ Status synchronization (idle → running → completed)
- ✅ Automatic file management
- ✅ Error propagation and handling

## 🚀 Quick Start

### Prerequisites
- Python 3.8+
- Node.js 16+
- npm or yarn

### Installation

1. **Clone the repository** (if not already done)

2. **Install Backend Dependencies**
```bash
cd backend
pip install -r requirements.txt
```

3. **Install Frontend Dependencies**
```bash
cd frontend
npm install
```

### Running the System

#### Windows

**Terminal 1 - Backend:**
```bash
start_backend.bat
```

**Terminal 2 - Frontend:**
```bash
start_frontend.bat
```

#### Linux/Mac

**Terminal 1 - Backend:**
```bash
./start_backend.sh
```

**Terminal 2 - Frontend:**
```bash
./start_frontend.sh
```

### Access the Application

- **Frontend**: http://localhost:3000
- **Backend API**: http://localhost:8000
- **API Docs**: http://localhost:8000/docs

## 📊 Usage

### 1. Upload CSV

Click "Start Analysis" and upload your transaction CSV file.

**Required CSV Format:**
```csv
account_id,counterparty,direction,amount,timestamp,label
ACC001,ACC002,out,1000.00,2024-01-01 10:00:00,normal
ACC002,ACC003,in,1000.00,2024-01-01 10:05:00,mule
...
```

**Required Columns:**
- `account_id` - Account identifier
- `counterparty` - Counterparty account
- `direction` - Transaction direction (in/out)
- `amount` - Transaction amount
- `timestamp` - Transaction timestamp
- `label` - Ground truth label (mule/normal)

### 2. Monitor Pipeline

Watch the pipeline execute through three stages:

**Stage 1: Markov Model** (~30 seconds)
- Computes anomaly scores for each account
- Shows accuracy, precision, recall
- Outputs: `markov_steady_states.csv`

**Stage 2: BFS Analysis** (~1-2 minutes)
- Discovers transaction chains
- Builds transaction graph
- Shows chain statistics and graph visualization
- Outputs: `bfs_transaction_paths.csv`, `bfs_chain_summary.csv`

**Stage 3: BGLR Model** (~2-3 minutes)
- GNN-based classification
- Clustering and mule scoring
- Shows confirmed mule chains
- Outputs: `confirmed_mule_chains.csv`, `chain_clusters.csv`

### 3. Explore Results

**Interactive Graph:**
- Hover over nodes to see details
- Click nodes to select and zoom
- Use search bar to find accounts
- Filter by mule/normal accounts
- Red nodes = Mule accounts
- Green nodes = Normal accounts
- Yellow nodes = Selected account

**Statistics Panel:**
- View key metrics for each stage
- Track detection accuracy
- Monitor chain characteristics

**Download Results:**
- Click download buttons to export CSV files
- Results saved in `backend/results/` directory

## 📁 Project Structure

```
.
├── frontend/                      # React frontend application
│   ├── src/
│   │   ├── components/
│   │   │   ├── Hero.jsx          # Landing page
│   │   │   ├── Dashboard.jsx     # Main dashboard
│   │   │   ├── UploadSection.jsx # CSV upload
│   │   │   ├── LogsPanel.jsx     # Real-time logs
│   │   │   ├── LoadingBar.jsx    # Loading indicators
│   │   │   ├── PipelineTimeline.jsx  # Progress timeline
│   │   │   ├── StatsPanel.jsx    # Statistics display
│   │   │   └── GraphView.jsx     # Graph visualization
│   │   ├── services/
│   │   │   └── api.js            # API & WebSocket client
│   │   ├── App.jsx               # Main app component
│   │   ├── main.jsx              # Entry point
│   │   └── index.css             # Global styles
│   ├── package.json
│   ├── vite.config.js
│   └── tailwind.config.js
│
├── backend/                       # FastAPI backend server
│   ├── main.py                   # API server & endpoints
│   ├── pipeline_runner.py        # Pipeline orchestration
│   ├── requirements.txt          # Python dependencies
│   ├── uploads/                  # Uploaded CSV files
│   └── results/                  # Pipeline outputs
│
├── MARKOV/                        # Markov model implementation
│   └── markow_2nd.py
│
├── BFS/                           # BFS analysis implementation
│   └── bfs2.py
│
├── BGLR2/                         # BGLR model implementation
│   ├── run_pipeline.py
│   ├── stage1_feature_extraction.py
│   ├── stage2_augmentation.py
│   ├── stage3_gnn_training.py
│   ├── stage4_clustering.py
│   └── stage5_mule_scoring.py
│
├── start_backend.sh/.bat          # Backend startup scripts
├── start_frontend.sh/.bat         # Frontend startup scripts
├── FRONTEND_SETUP.md              # Detailed setup guide
└── PROJECT_README.md              # This file
```

## 🔌 API Reference

### REST Endpoints

#### Upload CSV
```http
POST /api/upload
Content-Type: multipart/form-data

file: <CSV file>
```

#### Get Status
```http
GET /api/status
```

Response:
```json
{
  "markov": "running",
  "bfs": "idle",
  "bglr": "idle"
}
```

#### Get Results
```http
GET /api/results/{stage}
```

Stages: `markov`, `bfs`, `bglr`

#### Download CSV
```http
GET /api/download/{stage}
```

#### Search Account
```http
GET /api/search/{account_id}
```

### WebSocket

Connect to: `ws://localhost:8000/ws`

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

## 🎨 UI Design

The frontend replicates the DETECTRA homepage design with:
- Dark theme with cyan accents (#6FFAFF)
- Glassmorphism effects
- Smooth animations with Framer Motion
- CRT scanline overlay
- Rajdhani font for headings
- Inter font for body text

## 🔧 Configuration

### Backend Configuration

Edit `backend/main.py`:
```python
# Change ports
uvicorn.run(app, host="0.0.0.0", port=8000)

# Adjust CORS
allow_origins=["http://localhost:3000"]
```

### Frontend Configuration

Edit `frontend/vite.config.js`:
```javascript
server: {
  port: 3000,
  proxy: {
    '/api': 'http://localhost:8000'
  }
}
```

### Pipeline Configuration

Adjust pipeline parameters in respective Python files:
- `MARKOV/markow_2nd.py` - Markov thresholds
- `BFS/bfs2.py` - BFS depth, chain size
- `BGLR2/run_pipeline.py` - Epochs, clustering method

## 🐛 Troubleshooting

### Backend won't start
- Check Python version: `python --version` (need 3.8+)
- Install dependencies: `pip install -r requirements.txt`
- Check port 8000 is available

### Frontend won't start
- Check Node version: `node --version` (need 16+)
- Install dependencies: `npm install`
- Check port 3000 is available

### WebSocket connection fails
- Ensure backend is running first
- Check browser console for errors
- Verify WebSocket URL in `frontend/src/services/api.js`

### Graph not rendering
- Check BFS results contain valid data
- Open browser console for errors
- Try refreshing the page

### Pipeline fails
- Check CSV format matches requirements
- Verify all Python scripts exist
- Check backend terminal for error logs

## 📈 Performance

- **Small datasets** (<1000 transactions): ~2-3 minutes total
- **Medium datasets** (1000-10000 transactions): ~5-10 minutes
- **Large datasets** (>10000 transactions): ~15-30 minutes

**Optimization tips:**
- Reduce BGLR epochs for faster testing
- Filter graph nodes for better visualization
- Use production build for frontend

## 🔒 Security Notes

This is a development setup. For production:
- ✅ Enable HTTPS
- ✅ Add authentication (JWT/OAuth)
- ✅ Validate all file uploads
- ✅ Sanitize user inputs
- ✅ Use environment variables
- ✅ Restrict CORS origins
- ✅ Add rate limiting
- ✅ Implement proper logging

## 🚧 Future Enhancements

- [ ] User authentication system
- [ ] Database integration for result persistence
- [ ] Result caching
- [ ] Batch processing
- [ ] Export to PDF reports
- [ ] Email notifications
- [ ] Multi-user support
- [ ] Historical analysis
- [ ] Advanced filtering options
- [ ] Custom graph layouts

## 📝 License

This project is part of the DETECTRA mule detection system.

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Test thoroughly
5. Submit a pull request

## 📧 Support

For issues or questions:
- Check the troubleshooting section
- Review backend logs
- Check browser console
- Verify API responses in Network tab

---

**Built with ❤️ for financial security**
