import unittest

import pandas as pd

from detection.deep_data import SPLITS
from detection.deep_study import selection, threshold, metrics


class ExtendedTests(unittest.TestCase):
    def test_disjoint_seeds(self):
        seeds = [s+i for s,n in SPLITS.values() for i in range(n)]
        self.assertEqual(len(seeds),len(set(seeds)))

    def test_population_weighted_cutoff(self):
        scores = pd.Series([.9,.8,.7,.5,.3])
        groups = pd.Series([0,0,0,1,1])
        y = pd.Series([1,1,1,1,0])
        self.assertEqual(threshold(scores,y,groups,.6),.5)
        result = metrics(scores,y,groups,.5)
        self.assertEqual(result.tp.sum(),4)
        self.assertEqual(result.fp.sum(),0)

    def test_hidden_labels_cannot_select_model(self):
        ix = dict(cal=range(4),dev=range(4,8),hidden=range(8,12))
        y = pd.Series([1,0,1,0]*3)
        g = pd.Series([0]*4+[1]*4+[2]*4)
        scores = pd.DataFrame(dict(good=y*.7,bad=1-y))
        first = selection(scores,y,g,ix)
        self.assertEqual(first.iloc[0]['name'],'good')
        y.iloc[8:] = 1-y.iloc[8:]
        pd.testing.assert_frame_equal(first,selection(scores,y,g,ix))
