from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import pandas as pd

from backend.flows import portfolio, account_evidence
from detection.evaluation import transactions, upload_metrics
from detection.temporal import transfers


class InvestigationTests(unittest.TestCase):
    def test_directed_totals_keep_repeat_payments(self):
        events, _ = transactions(StringIO(
            "account_id,counterparty,direction,timestamp,amount\n"
            "001,X,in,2025-01-01,10\n"
            "001,002,out,2025-01-02,4\n"
            "002,001,in,2025-01-02,4\n"
            "001,002,out,2025-01-02,4\n"
            "002,Y,out,2025-01-02,6\n"))
        verdict = pd.DataFrame(dict(account_id=["001", "002"], bglr_pred=[True, False]))
        summary = portfolio(transfers(events), verdict)
        self.assertIn(["Flagged", "Unflagged", 8, 2], summary["routes"])
        self.assertEqual(summary["days"][1], ["2025-01-02", 0, 8, 6, 3])
        self.assertEqual(sum(row[2] for row in summary["hours"]), 24)
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "bfs_transaction_paths.csv").write_text(
                "chain_id,step,first_tx_time,src,dst,total_amount\n"
                "1,2,2025-01-02,001,002,4\n1,1,2025-01-01,X,001,10\n")
            data = account_evidence(events, folder, "002")
            self.assertEqual(len(data["payments"]), 3)
            self.assertEqual(data["paths"][0]["steps"][0][1:3], ["X", "001"])
            self.assertIsNone(account_evidence(events, folder, "unknown"))

    def test_evaluation_and_undefined_rates(self):
        scores = pd.Series([.1, .2, .6, .9])
        result = upload_metrics(pd.Series([0, 1, 0, 1]), scores, scores >= .5)
        self.assertEqual(result["roc_auc"], .75)
        self.assertEqual(result["balanced_accuracy"], .5)
        self.assertEqual(sum(x[2] for x in result["calibration"]), 4)
        self.assertAlmostEqual(result["brier"], .255)
        one = upload_metrics(pd.Series([1] * 4), scores, scores > 1)
        for key in ["roc_auc", "specificity", "precision", "balanced_accuracy"]:
            self.assertIsNone(one[key])
        json.dumps(one, allow_nan=False)
