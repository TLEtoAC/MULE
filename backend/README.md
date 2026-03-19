# DETECTRA Backend

FastAPI backend for the DETECTRA mule detection pipeline.

## Setup

1. Install dependencies:
```bash
pip install -r requirements.txt
```

2. Run the server:
```bash
python main.py
```

Or with uvicorn:
```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

## API Endpoints

- `POST /api/upload` - Upload CSV and start pipeline
- `GET /api/status` - Get pipeline status
- `GET /api/results/{stage}` - Get results (markov/bfs/bglr)
- `GET /api/download/{stage}` - Download CSV results
- `GET /api/search/{account_id}` - Search for account
- `WS /ws` - WebSocket for real-time logs

## WebSocket Messages

### Log Message
```json
{
  "type": "log",
  "message": "Processing Markov Model..."
}
```

### Status Update
```json
{
  "type": "status",
  "stage": "markov",
  "status": "running"
}
```

Status values: `idle`, `running`, `completed`, `failed`
