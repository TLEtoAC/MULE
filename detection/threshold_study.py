"""Reproduce the threshold study on three source files and independent scenario seeds."""
import argparse
from io import StringIO
from pathlib import Path

import joblib
import pandas as pd
import torch

from detection.compare_thresholds import score, compare
from detection.evaluation import transactions
from detection.fusion import detect, tune_target
from detection.learn_cutoff import fit
from detection.scenarios import generate


def sample(seed, n, rate, days):
    frame = generate(n, rate or .1, seed, days)
    if not rate:
        frame = frame[frame.label == 0]
    return transactions(StringIO(frame.to_csv(index=False)))


def population(i):
    rate = [.025, .05, .1, .2, .35, .5][i % 6]
    days = [45, 75, 120][(i//6) % 3] if i < 36 else [60, 105][(i//6) % 2]
    return sample(1000+i, 120+(i % 4)*20, rate, days)


def evaluate(source, target, snapshot, truth, policy):
    snapshot = {**snapshot, "policy": policy}
    original_pair = source != "Generated" and target in ("Small", "Matched", "D2")
    results = compare(snapshot, truth)
    if original_pair:
        # Keep decisions fixed while measuring the same audit owners as supervised retuning.
        from detection.evaluation import metrics
        scores = snapshot["scores"]
        t, tune, _ = tune_target(truth, scores, snapshot["original"])
        audit = scores.drop(tune)
        for row in results + [dict(method="retuned", cutoff=t)]:
            stats = metrics(truth.loc[audit.index], audit, audit >= row["cutoff"])
            yield dict(source=source, target=target, cohort="audit", **{**row, **stats})
    cohort = ("uploads" if original_pair else "zero" if str(target).startswith("zero")
              else "generated" if isinstance(target, int) else "reverse")
    for row in results:
        yield dict(source=source, target=target, cohort=cohort, **row)


def study(paths, output, catboost):
    output.mkdir(parents=True, exist_ok=False)
    rows = []
    for source in [*paths, "Generated"]:
        events, labels = (sample(701, 500, .2, 90) if source == "Generated"
                          else transactions(paths[source]))
        bundle = detect(events, labels)[0]

        def scored(pair):
            e, y = pair
            return score(e, bundle), y

        policy = fit((scored(population(i)) for i in range(36)), catboost)
        joblib.dump({**bundle, "policy": policy}, output / f"{source}.joblib")
        print(source, policy["family"], policy["cv_mae"])
        for target, path in paths.items():
            if source != target:
                rows.extend(evaluate(source, target, *scored(transactions(path)), policy))
        for i in range(36, 48):
            rows.extend(evaluate(source, i, *scored(population(i)), policy))
        for i in range(2):
            rows.extend(evaluate(source, f"zero{i}", *scored(sample(2000+i, 160, 0, 75)), policy))
    pd.DataFrame(rows).to_csv(output / "comparison.csv", index=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--uploads", type=Path, default=Path("uploads"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--catboost", action="store_true")
    args = parser.parse_args()
    torch.set_num_threads(1)
    files = dict(D2="d2", Small="small_ts_matched", Matched="ts_matched")
    study({k: args.uploads / f"synthetic_mule_transactions_{v}.csv" for k, v in files.items()},
          args.output, args.catboost)
