import unittest
from io import StringIO

from detection.evaluation import metrics, transactions


class InputTests(unittest.TestCase):
    header = "sender,receiver,direction,amount,timestamp,label\n"

    def test_account_is_statement_owner(self):
        events, labels = transactions(StringIO(
            self.header + "001,B,in,10,2024-01-01,1\n"))
        self.assertEqual(events.account_id.tolist(), ["001"])
        self.assertNotIn("label", events)
        self.assertEqual(labels.to_dict(), {"001": 1})

    def test_conflicting_labels(self):
        with self.assertRaises(ValueError):
            transactions(StringIO(self.header + "A,B,in,10,2024-01-01,1\n"
                                  "A,C,out,8,2024-01-02,0\n"))

    def test_unlabelled(self):
        events, labels = transactions(StringIO(
            "account_id,counterparty,direction,amount,timestamp\nA,B,out,1,2024-01-01\n"))
        self.assertIsNone(labels)

    def test_f2_weights_misses(self):
        result = metrics([0, 1, 1], [.1, .2, .8], [0, 0, 1])
        self.assertAlmostEqual(result["f2"], 5 / 9)
