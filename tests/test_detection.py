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

    def test_mixed_bank_headers_and_directions(self):
        from detection.evaluation import account_transactions
        from detection.temporal import transfers
        import pandas as pd

        source = ('x,"Memo, free text",z, RECEIEVER ,Amount,TIMESTAMP,Sender,Direction,LABEL\n'
                  'a,"test, extra",c,002,9,2024-01-02,001, DeBit ,mule\n'
                  'd,unused,f,003,10,2024-01-01,001,CREDIT,mule\n')
        expected, labels = transactions(StringIO(
            self.header + "001,002,out,9,2024-01-02,1\n001,003,in,10,2024-01-01,1\n"))
        events, actual = transactions(StringIO(source))
        pd.testing.assert_frame_equal(events, expected)
        pd.testing.assert_series_equal(actual, labels)
        ledger = account_transactions(StringIO(source), "001")
        pd.testing.assert_frame_equal(ledger[events.columns], events)
        self.assertEqual([(t.src, t.dst) for t in transfers(ledger)], [("003", "001"), ("001", "002")])

    def test_timestamp_with_fixed_offset(self):
        from detection.evaluation import account_transactions
        from detection.temporal import transfers

        stamp = "2026-07-01 01:49:03+05:30"
        csv = self.header + f"001,B,Credit,10,{stamp},1\nB,001,Debit,10,{stamp},0\n"
        events, _ = transactions(StringIO(csv))
        ledger = account_transactions(StringIO(csv), "001")
        for table in (events, ledger):
            payments = transfers(table)
            self.assertEqual(len(payments), 1)
            self.assertEqual(str(payments[0].time), stamp)

    def test_missing_or_ambiguous_columns_and_unknown_direction(self):
        for header, row, error in [
            ("sender,receiver,memo,amount,timestamp", "a,b,out,5,2024-01-01", "Missing CSV columns"),
            ("sender,receiver,counterparty,direction,amount,timestamp", "a,b,c,in,5,2024-01-01", "Multiple CSV"),
            ("sender,receiver,direction,amount,timestamp", "a,b,other,5,2024-01-01", "Direction must"),
        ]:
            with self.subTest(header=header), self.assertRaisesRegex(ValueError, error):
                transactions(StringIO(header + "\n" + row + "\n"))

    def test_f2_weights_misses(self):
        result = metrics([0, 1, 1], [.1, .2, .8], [0, 0, 1])
        self.assertAlmostEqual(result["f2"], 5 / 9)


class BehaviourTests(unittest.TestCase):
    def test_order_and_dormancy(self):
        from detection.behaviour import sequence_features
        import numpy as np
        x = np.array([[0, 0, 0], [0, 0, 0], [10, 0, 1], [0, 10, 1], [0, 0, 0]])
        a = sequence_features(x, [5, 5, 2])
        b = sequence_features(x[::-1], [5, 5, 2])
        self.assertEqual(a["longest_idle"], 2)
        self.assertEqual(a["cycles"], 1)
        self.assertGreater(a["p23"], b["p23"])

    def test_train_only_limits_and_calendar_gaps(self):
        from detection.behaviour import behaviour
        events, _ = transactions(StringIO(
            "account_id,counterparty,direction,amount,timestamp\n"
            "A,B,out,1,2024-01-01\nA,B,out,1,2024-01-05\nC,D,out,999,2024-01-10\n"))
        x, limits = behaviour(events, ["A"])
        self.assertEqual(limits["D"][1], 1)
        self.assertEqual(x.loc["A", "daily_longest_idle"], 3)
        self.assertTrue(x.equals(behaviour(events, limits=limits)[0]))


class GraphTests(unittest.TestCase):
    def graph(self, rows):
        from detection.temporal import TemporalGraph
        return TemporalGraph(transactions(StringIO(
            "sender,receiver,direction,amount,timestamp\n" + rows))[0])

    def test_temporal_order_and_horizon(self):
        g = self.graph("A,B,out,2,2024-01-02\nB,C,out,2,2024-01-01\n"
                       "B,D,out,1,2024-01-03\nD,E,out,1,2024-01-03\n"
                       "B,F,out,1,2024-01-06\n")
        self.assertEqual([p[-1].dst for p in g.paths("A")], ["B", "D", "E"])
        self.assertEqual(max(map(len, g.paths("E"))), 3)

    def test_mirrors_and_repeats(self):
        g = self.graph("A,B,out,2,2024-01-01\n" * 2 + "B,A,in,2,2024-01-01\n")
        self.assertEqual(len(g.edges), 2)
        self.assertEqual(len(g.received["B"]), 2)

    def test_no_payment_reuse(self):
        g = self.graph("A,B,out,2,2024-01-01\n" * 2 + "B,C,out,1,2024-01-02\n")
        features = g.features(["B"]).loc["B"]
        self.assertEqual(features.paired_fraction, .5)
        self.assertEqual(features.median_delay, 24)
        self.assertEqual(features.amount_similarity, .5)


def fixture():
    text = "sender,receiver,direction,amount,timestamp,label\n"
    for i in range(30):
        text += f"{i},X,in,{1 + i%2 * 50},2024-01-01,{i%2}\n"
        if i % 2:
            text += f"{i},Y,out,50,2024-01-02,1\n"
    return transactions(StringIO(text))


class FusionTests(unittest.TestCase):
    def test_reload_without_labels(self):
        from detection.fusion import detect
        events, labels = fixture()
        bundle, report, _, result, _, z = detect(events, labels, epochs=2)
        _, _, _, predicted, _, z2 = detect(events, bundle=bundle)
        self.assertTrue(z.equals(z2))
        self.assertTrue(result.risk_score.equals(predicted.risk_score))
        self.assertTrue((predicted.bglr_pred == (predicted.risk_score >= predicted.threshold)).all())
        self.assertEqual(report["graph"]["held_out"]["accounts"], (result.split == "test").sum())
        self.assertEqual(len(predicted), 30)

    def test_core_markov_features_and_frozen_replay(self):
        import numpy as np
        from detection.fusion import detect
        from detection.threshold_study import sample
        from detection.behaviour import split
        from detection import semimarkov

        events, y = sample(71, 60, .2, 60)
        matrices = {}
        bundle, _, markov, _, _, _ = detect(events, y, epochs=1, matrix_output=matrices)
        train, _ = split(y)
        prior = semimarkov.prior(matrices, train)
        np.testing.assert_allclose(bundle["core"]["duration_prior"], prior)
        self.assertEqual(markov.filter(regex="_entropy_S").shape[1], 20)
        self.assertIn("similar_forward", markov)
        self.assertEqual(matrices["features"].shape[1], 50)
        for name, extra in (("behaviour", 0), ("flow", 8), ("graph", 24)):
            columns = bundle["models"][name][0].feature_names_in_
            self.assertEqual(len(columns), 42 + 7 + 20 + 50 + 3 + extra)
            self.assertEqual(list(columns[-3:]), list(bundle["models"]["behaviour"][0].feature_names_in_[-3:]))
        target, _ = sample(72, 30, .2, 30)
        replay = {}
        detect(target, bundle=bundle, matrix_output=replay)
        np.testing.assert_allclose(replay["features"], semimarkov.relative(replay, prior))

    def test_holdout_labels_do_not_select_model(self):
        from detection.fusion import fit_candidates
        import pandas as pd
        y = pd.Series([0, 1] * 10)
        tables = {"first": y.to_frame(), "second": (y * 0).to_frame()}
        a = fit_candidates(tables, y[:16], y[16:])
        b = fit_candidates(tables, y[:16], 1 - y[16:])
        self.assertEqual(a[0], b[0])
        self.assertEqual(a[1][a[0]][1], b[1][b[0]][1])


class PipelineTests(unittest.TestCase):
    def test_upload_labels_only_evaluate_final_predictions(self):
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        import pandas as pd
        import run_pipeline_all as pipeline

        events, labels = fixture()
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "input.csv"
            events.join(labels, on="account_id").to_csv(path, index=False)
            with patch.object(pipeline, "DEFAULT_MODEL", root / "missing.joblib"):
                with self.assertRaises(FileNotFoundError):
                    pipeline.run(path, root)
            pipeline.run(path, root, epochs=2, train=True)
            with patch.object(pipeline, "DEFAULT_MODEL", root / "results/detector.joblib"), \
                    patch.object(pipeline, "detect", wraps=pipeline.detect) as detect:
                for name, truth in [("blind", None), ("original", labels), ("flipped", 1 - labels)]:
                    frame = events if truth is None else events.join(truth, on="account_id")
                    frame.to_csv(path, index=False)
                    pipeline.run(path, root / name)
                    self.assertIsNone(detect.call_args.args[1])
                    results = root / name / "results"
                    report = json.loads((results / "metrics.json").read_text())
                    self.assertEqual(report["mode"], "predict")
                    verdict = pd.read_csv(results / "account_verdicts.csv", dtype={"account_id": str})
                    evaluation = report["evaluation"].get(report["selected"], {})
                    if truth is None:
                        self.assertNotIn("uploaded", evaluation)
                        baseline = verdict
                    else:
                        pd.testing.assert_frame_equal(baseline, verdict)
                        correct = verdict.account_id.map(truth) == verdict.bglr_pred
                        self.assertEqual(evaluation["uploaded"]["accounts"], len(labels))
                        self.assertEqual(evaluation["uploaded"]["accuracy"], correct.mean())
                        self.assertNotIn("held_out", evaluation)

    def test_persisted_replay_and_dashboard(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        import pandas as pd
        from backend import server
        from run_pipeline_all import run
        events, labels = fixture()
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "input.csv"
            events.join(labels, on="account_id").to_csv(path, index=False)
            run(path, root, epochs=2, train=True)
            events.to_csv(path, index=False)
            replay = root / "replay"
            run(path, replay, root / "results/detector.joblib")
            before = pd.read_csv(root / "results/account_verdicts.csv")
            after = pd.read_csv(replay / "results/account_verdicts.csv")
            self.assertTrue(before.risk_score.equals(after.risk_score))
            self.assertEqual(set(after.split), {"predict"})
            files = dict(markov="markov_steady_states", bfs_paths="bfs_transaction_paths",
                         bfs_summary="bfs_chain_summary", clusters="results/chain_clusters",
                         confirmed_mules="results/confirmed_mule_chains")
            cache = {k: pd.read_csv(replay / (v + ".csv"), dtype={"account_id": str})
                     for k, v in files.items()}
            with patch.object(server, "data_cache", cache):
                client = server.app.test_client()
                for endpoint in ["/chain/0", "/statistics", "/account/1"]:
                    response = client.get(endpoint)
                    self.assertEqual(response.status_code, 200, response.data)
                self.assertEqual(client.post("/process").status_code, 200)


class TargetTuningTests(unittest.TestCase):
    def test_only_tuning_scores_affect_cutoff(self):
        import pandas as pd
        from detection.fusion import tune_target

        labels = pd.Series([0, 1] * 30)
        scores = labels * .2 + .1
        cutoff, tune, report = tune_target(labels, scores, .5)
        self.assertEqual(report['held_out']['accuracy'], 1)
        self.assertEqual(report['original']['tp'], 0)
        self.assertEqual(report['held_out']['accounts'] + len(tune), len(labels))
        scores.loc[labels.index.difference(tune)] = 0
        self.assertEqual(tune_target(labels, scores, .5)[0], cutoff)
        with self.assertRaises(ValueError):
            tune_target(None, scores, .5)

    def test_retuning_cannot_overwrite_source(self):
        from pathlib import Path
        from run_pipeline_all import run

        with self.assertRaisesRegex(ValueError, "preserve the source"):
            run("unused.csv", Path("trial"), "trial/results/adapted.joblib", retune=True)
