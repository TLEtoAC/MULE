"""Quick test to verify backend dependencies"""
import sys

try:
    import fastapi
    print("✓ FastAPI imported successfully")
    
    import uvicorn
    print("✓ Uvicorn imported successfully")
    
    import pandas as pd
    print("✓ Pandas imported successfully")
    
    import numpy as np
    print("✓ NumPy imported successfully")
    
    import networkx as nx
    print("✓ NetworkX imported successfully")
    
    import websockets
    print("✓ WebSockets imported successfully")
    
    import aiofiles
    print("✓ AIOFiles imported successfully")
    
    print("\n✅ All dependencies are installed correctly!")
    print("\nYou can now run: python main.py")
    sys.exit(0)
    
except ImportError as e:
    print(f"\n❌ Error: {e}")
    print("\nPlease install missing dependencies:")
    print("python -m pip install fastapi uvicorn python-multipart pandas numpy networkx websockets aiofiles --user")
    sys.exit(1)
