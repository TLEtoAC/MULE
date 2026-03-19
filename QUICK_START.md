# 🚀 DETECTRA - Quick Start Guide

Get up and running in 5 minutes!

## Step 1: Install Dependencies

### Backend
```bash
cd backend
pip install -r requirements.txt
cd ..
```

### Frontend
```bash
cd frontend
npm install
cd ..
```

## Step 2: Start the System

### On Windows

Open **TWO** command prompts:

**Command Prompt 1 (Backend):**
```bash
start_backend.bat
```

**Command Prompt 2 (Frontend):**
```bash
start_frontend.bat
```

### On Linux/Mac

Open **TWO** terminals:

**Terminal 1 (Backend):**
```bash
chmod +x start_backend.sh
./start_backend.sh
```

**Terminal 2 (Frontend):**
```bash
chmod +x start_frontend.sh
./start_frontend.sh
```

## Step 3: Access the Application

Open your browser and go to:
```
http://localhost:3000
```

## Step 4: Upload CSV

1. Click **"Start Analysis"** button
2. Upload your CSV file (or use the sample data)
3. Watch the pipeline execute in real-time!

## Sample CSV Format

```csv
account_id,counterparty,direction,amount,timestamp,label
ACC001,ACC002,out,1000.00,2024-01-01 10:00:00,normal
ACC002,ACC003,in,1000.00,2024-01-01 10:05:00,mule
ACC003,ACC004,out,950.00,2024-01-01 10:10:00,mule
```

## What to Expect

### Stage 1: Markov Model (~30 sec)
- Analyzes account behavior patterns
- Computes anomaly scores
- Shows accuracy metrics

### Stage 2: BFS Analysis (~1-2 min)
- Discovers transaction chains
- Builds interactive graph
- Shows chain statistics

### Stage 3: BGLR Model (~2-3 min)
- GNN-based classification
- Clusters similar chains
- Confirms mule accounts

## Troubleshooting

### "Port already in use"
- Backend: Change port in `backend/main.py`
- Frontend: Change port in `frontend/vite.config.js`

### "Module not found"
- Backend: Run `pip install -r requirements.txt`
- Frontend: Run `npm install`

### "WebSocket connection failed"
- Make sure backend is running first
- Check that port 8000 is accessible

## Next Steps

- Explore the interactive graph
- Search for specific accounts
- Download CSV results
- Try different datasets

## Need Help?

Check the detailed guides:
- `FRONTEND_SETUP.md` - Complete setup instructions
- `PROJECT_README.md` - Full documentation
- `backend/README.md` - Backend API reference
- `frontend/README.md` - Frontend details

---

**Happy Detecting! 🔍**
