#!/bin/bash

echo "========================================="
echo "  DETECTRA Backend Server"
echo "========================================="
echo ""

# Check if Python is installed
if ! command -v python3 &> /dev/null; then
    echo "Error: Python 3 is not installed"
    exit 1
fi

# Check if backend directory exists
if [ ! -d "backend" ]; then
    echo "Error: backend directory not found"
    exit 1
fi

cd backend

# Check if requirements are installed
if [ ! -f ".venv/bin/activate" ]; then
    echo "Creating virtual environment..."
    python3 -m venv .venv
    source .venv/bin/activate
    echo "Installing dependencies..."
    pip install -r requirements.txt
else
    source .venv/bin/activate
fi

echo ""
echo "Starting backend server on http://localhost:8000"
echo "WebSocket available at ws://localhost:8000/ws"
echo ""
echo "Press Ctrl+C to stop"
echo ""

python main.py
