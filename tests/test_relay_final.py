import unittest
import numpy as np
import pandas as pd

from detection.relay_final import BASE, final_score, intervals, metrics


class FinalTests(unittest.TestCase):
    def test_batch_isolation(self):
        p = pd.DataFrame(np.random.default_rng(21).random((30,3)),
                         columns=[BASE,'lrburst_calibrated','29_burst_stack'])
        g = pd.Series(np.arange(30)//10)
        score = final_score(p,g,p.index[:10])
        p.iloc[20:] = 0
        np.testing.assert_allclose(score.iloc[:20],final_score(p,g,p.index[:10]).iloc[:20])

    def test_paired_intervals(self):
        y = pd.Series([0,1]*12)
        g = pd.Series(np.arange(24)//2)
        a = metrics(y,y,g,.5)
        np.testing.assert_allclose(intervals(a,a),0)
        np.testing.assert_allclose(intervals(a,metrics(1-y,y,g,.5)),-1)

    def test_frozen_results(self):
        from pathlib import Path
        data = pd.read_csv(Path(__file__).parents[1]/'detection'/'final_results.csv')
        self.assertEqual(len(data),120)
        for _, m in data.groupby('model'):
            self.assertEqual(set(m.population),set(range(95000,95060)))
            self.assertEqual(m.tp.sum()+m.fn.sum(),1600)
            np.testing.assert_allclose(m.accuracy,(m.tp+m.tn)/250)
            np.testing.assert_allclose(m.recall,m.tp/(m.tp+m.fn))
