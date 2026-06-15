"""
bglr_spiral — BGLR-based False-Positive Filter for Spiral Network Verdicts
==========================================================================
Receives MULE-verdicted networks from spiral_tracker.py, converts each
BFS spiral into a PyG chain graph, trains a fresh BGLR GNN on them,
and uses auto-tuned thresholds to override FP network verdicts.
"""
from .bglr_spiral_filter import run_bglr_filter

__all__ = ["run_bglr_filter"]
