import unittest

import numpy as np
import pandas as pd

from detection import entropy, stage1


class EntropyTests(unittest.TestCase):
    def test_reverse_conditioning(self):
        p = np.array([[[.5, .4, .1], [.1, .6, .3], [.3, .2, .5]]])
        # Solve directly to avoid assuming a uniform stationary distribution.
        pi = np.linalg.matrix_power(p, 100)[:, 0]
        incoming, outgoing = entropy.row_entropies(p, pi)
        previous = pi[0] * p[0, :, 0] / pi[0, 0]
        self.assertAlmostEqual(incoming[0, 0], -previous @ np.log(previous))
        self.assertFalse(np.allclose(incoming, outgoing))
        self.assertAlmostEqual(float((pi * (incoming - outgoing)).sum()), 0)

    def test_calendars_and_sparse_history(self):
        events = pd.DataFrame(dict(account_id=["a"] * 4 + ["b"], amount=[10, 90, 70, 8, 2],
                                   direction=["in", "in", "out", "in", "out"],
                                   timestamp=pd.to_datetime([0, 2, 3, 17, 18], unit="D")))
        parts, _ = stage1.blocks(events, ["a", "b"])
        variants = entropy.features(parts)
        self.assertEqual(tuple(variants), entropy.VARIANTS)
        self.assertEqual([len(v.columns) for v in variants.values()], [10, 10, 20, 10, 6, 12])
        np.testing.assert_allclose(variants["both"].loc["b"], np.log(5))
        base = parts[0]
        for prefix, calendar in [("", "weekly_"), ("daily_", "daily_")]:
            pi = base.filter(regex=f"^{prefix}pi_S").to_numpy()
            for key in ("incoming", "outgoing"):
                h = variants[key].filter(regex="^" + calendar).to_numpy()
                np.testing.assert_allclose((pi * h).sum(axis=1), base[prefix + "entropy"])
