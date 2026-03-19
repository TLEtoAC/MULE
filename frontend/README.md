# DETECTRA Frontend

React frontend for the DETECTRA AI Mule Detection Network.

## Features

- CSV Upload with drag & drop
- Real-time pipeline execution monitoring
- WebSocket-based log streaming
- Interactive graph visualization
- Account search and highlighting
- Dynamic statistics panels
- CSV download for all stages
- Pipeline timeline visualization

## Setup

1. Install dependencies:
```bash
npm install
```

2. Start development server:
```bash
npm run dev
```

The frontend will be available at `http://localhost:3000`

## Build for Production

```bash
npm run build
npm run preview
```

## Tech Stack

- React 18
- Vite
- Tailwind CSS
- Framer Motion (animations)
- Recharts (charts)
- react-force-graph-2d (graph visualization)
- Axios (API calls)
- WebSocket (real-time logs)

## Project Structure

```
frontend/
├── src/
│   ├── components/
│   │   ├── Hero.jsx              # Landing page
│   │   ├── Dashboard.jsx         # Main dashboard
│   │   ├── UploadSection.jsx     # CSV upload
│   │   ├── LogsPanel.jsx         # Real-time logs
│   │   ├── LoadingBar.jsx        # Stage loading indicator
│   │   ├── PipelineTimeline.jsx  # Pipeline progress
│   │   ├── StatsPanel.jsx        # Statistics display
│   │   └── GraphView.jsx         # Interactive graph
│   ├── services/
│   │   └── api.js                # API & WebSocket
│   ├── App.jsx
│   ├── main.jsx
│   └── index.css
├── package.json
├── vite.config.js
└── tailwind.config.js
```

## API Integration

The frontend connects to the backend at `http://localhost:8000` via proxy configuration in `vite.config.js`.

WebSocket connection: `ws://localhost:8000/ws`
