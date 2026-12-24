"""State-wise entropy experiments using the complete smoothed Phase 2 TPMs."""
import numpy as np
import pandas as pd


VARIANTS = ("incoming", "outgoing", "both", "difference", "selected-incoming", "selected-both")


def row_entropies(p, pi):
    """Return incoming and outgoing conditional entropies in nats per state."""
    reverse = (pi[:, :, None] * p).transpose(0, 2, 1) / pi[:, :, None]
    # Phase 2 adds 0.2 to every count, including unobserved transitions.
    return tuple(-(q * np.log(q)).sum(axis=2) for q in (reverse, p))


def features(parts):
    base, _, remaining = parts[:3]
    full = base.join(remaining)
    incoming, outgoing = {}, {}
    for calendar, prefix in (("weekly_", ""), ("daily_", "daily_")):
        # The original 7 weekly transitions have no prefix in the base table.
        cells = [prefix + key if prefix + key in base else calendar + key
                 for key in (f"p{i+1}{j+1}" for i, j in np.ndindex(5, 5))]
        p = full[cells].to_numpy().reshape(-1, 5, 5)
        pi = base[[prefix + f"pi_S{i}" for i in range(1, 6)]].to_numpy()
        h_in, h_out = row_entropies(p, pi)
        for i in range(5):
            key = calendar + f"entropy_S{i+1}"
            incoming[key], outgoing[key] = h_in[:, i], h_out[:, i]
    left = pd.DataFrame(incoming, index=base.index)
    right = pd.DataFrame(outgoing, index=base.index)
    both = left.add_suffix("_in").join(right.add_suffix("_out"))
    selected = [key for key in left if key.endswith(("S2", "S3", "S5"))]
    return {
        "incoming": left.add_suffix("_in"),
        "outgoing": right.add_suffix("_out"),
        "both": both,
        "difference": (left - right).add_suffix("_in_minus_out"),
        "selected-incoming": left[selected].add_suffix("_in"),
        "selected-both": both.filter(regex=r"_S[235]_"),
    }
