"""Optional Stage 1 feature experiments. Input is the validated chronological ledger."""
import numpy as np
import pandas as pd


def event_features(events):
    """Adjacent transfers on one statement. No matching across counterparties."""
    rows = {}
    for owner, group in events.groupby("account_id"):
        incoming = group.direction.eq("in").to_numpy()
        gaps = group.timestamp.diff().dt.total_seconds().to_numpy()[1:] / 3600
        forward = incoming[:-1] & ~incoming[1:] & (gaps > 0)
        values = group.amount.to_numpy()
        low = np.minimum(values[:-1], values[1:])
        high = np.maximum(values[:-1], values[1:])
        denominator = max(1, incoming.sum())
        rows[owner] = dict(
            incoming_share=incoming.mean(),
            in_to_out=forward.sum() / max(1, incoming[:-1].sum()),
            **{f"forward_{h}h": (forward & (gaps <= h)).sum() / denominator
               for h in (1, 6, 24)},
            similar_forward=(forward & (gaps <= 24) & (low > .8 * high)).sum() / denominator,
            log_entries=np.log1p(len(group)),
        )
    return pd.DataFrame.from_dict(rows, orient="index").rename_axis("account_id")
