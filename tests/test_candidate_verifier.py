import unittest
from io import StringIO

import numpy as np
import pandas as pd

from detection.candidate_verifier import constrained_cutoff, expand, verify
from detection.evaluation import transactions
from detection.temporal import TemporalGraph


class DummyModel:
    def __init__(self, key):
        self.feature_names_in_ = [key]

    def predict_proba(self, frame):
        p = frame.iloc[:, 0].to_numpy()
        return np.column_stack([1-p, p])


class CandidateTests(unittest.TestCase):
    def setUp(self):
        events, _ = transactions(StringIO(
            "account_id,counterparty,direction,amount,timestamp\n"
            "A,X,out,10,2025-01-01\nB,X,in,10,2025-01-02\n"
            "B,C,out,10,2025-01-04\nD,A,out,10,2024-12-31\n"))
        self.graph = TemporalGraph(events)
        self.ids = list("ABCDE")

    def test_upstream_external_intermediate_isolation_and_window(self):
        seeds = pd.Series([True, False, False, False, True], index=self.ids)
        self.assertEqual(expand(self.graph, seeds).to_dict(),
                         dict(A=True, B=True, C=False, D=True, E=True))

    def test_reconsider_seeds_and_neighbours_individually(self):
        x = pd.DataFrame(dict(seed=[.9, .1, .1, .1, .9],
                              graph=[.2, .9, .99, .1, .01]), index=self.ids)
        empty = x[[]]
        models = DummyModel("seed"), .5, DummyModel("graph"), .6
        r = verify(models, (x, empty, empty), self.graph, empty)
        self.assertEqual(list(r.index[r.accepted]), ["B"])
        self.assertEqual(list(r.index[r.guarded]), ["A", "B"])
        self.assertFalse(r.loc["C", "candidate"])

    def test_source_constraint(self):
        y = pd.Series([1, 1, 0, 1])
        seeds = pd.Series([True, False, True, False])
        reached = pd.Series([True, True, True, False])
        scores = pd.Series([.4, .8, .5, .95])
        self.assertEqual(constrained_cutoff(y, seeds, reached, scores), .8)
