"""Run the exact subprocess entry point in a private disposable job directory."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import pandas as pd

from .test_pipeline import history


def test_cli_workspace_contract():
    root = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(dir=root) as job:
        job = Path(job)
        source = job / "input.csv"
        sample = history().replace({"relay":"001"})
        sample["label"] = sample.src.eq("001").astype(int)
        sample.to_csv(source,index=False)
        command = [sys.executable, "-B", str(root/"run_pipeline_all.py"), "--input",
                   str(source), "--output", str(job), "--routing", "auto",
                   "--label", "label", "--label-owner", "src", "--profile"]
        result = subprocess.run(command, capture_output=True, text=True)
        assert result.returncode == 0, result.stderr
        assert result.stdout.count("STAGE ") == 4
        assert "PIPELINE COMPLETED SUCCESSFULLY" in result.stdout
        verdict = pd.read_csv(job/"results"/"account_verdicts.csv",dtype={"account_id":str})
        assert verdict.bglr_pred.dtype == bool
        assert "001" in verdict.loc[verdict.bglr_pred,"account_id"].values
        assert verdict.review_rank.is_monotonic_increasing
        metrics = json.loads((job/"results"/"metrics.json").read_text())
        assert metrics["evaluation"][metrics["selected"]]["uploaded"]["tp"] == 1
        paths = pd.read_csv(job/"bfs_transaction_paths.csv",dtype={"src":str,"dst":str})
        assert paths.src.eq("001").any()
