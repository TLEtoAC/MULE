"""Recheck the frozen ensemble on original transfers and new hidden populations."""
from pathlib import Path

import pandas as pd
import torch
from threadpoolctl import threadpool_limits

from detection.accuracy_search import FILES, evaluate, read_events, sample, prepare


def reference(directory):
    recipe = "all/vote_k5_leaf1_w20/otsu"
    data = prepare(directory, 65000)
    events = read_events(directory, False)
    hidden = {str(i): sample(65000+i, 250, [.02, .1, .2][i % 3], [60, 120][i % 2])[0]
              for i in range(6)}
    for validation in (False, True):
        for row in evaluate(data, {**events, **hidden} if validation else events, ["all"],
                            validation, [recipe], "vote_refinements"):
            if row["target"] not in FILES:
                row.update(cohort="hidden", target=65000+int(row["target"]))
            yield row


if __name__ == "__main__":
    torch.set_num_threads(1)
    with threadpool_limits(1):
        df = pd.DataFrame(reference(Path("uploads")))
    folder = Path(__file__).parent
    for cohort, file in [("audit", "accuracy_results"), ("reserved", "accuracy_validation")]:
        prior = pd.read_csv(folder / (file + ".csv"))
        keys = ["source", "target"]
        old = prior[(prior.recipe == df.recipe.iloc[0]) & (prior.cohort == cohort)]
        actual = df[df.cohort == cohort]
        pd.testing.assert_frame_equal(old[actual.columns].set_index(keys).sort_index(),
                                      actual.set_index(keys).sort_index())
    df.to_csv(folder / "generalist_reference.csv", index=False)
    print(df.groupby("cohort").agg(dict(accuracy="mean", recall="mean", fp="sum", fn="sum")))
