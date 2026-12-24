"""Rule-based money-mule typologies.

Each rule names a known laundering pattern and records the evidence that triggered it, so an
analyst can see *why* an account looks like a mule, not only a model score. Rules are leads
for human review, never a finding of guilt.

Input is the per-account statement format from ``detection.evaluation.transactions``:
account_id, counterparty, direction ("in"/"out"), timestamp, amount (statement units, INR).
"""
import numpy as np
import pandas as pd

DEFAULTS = dict(
    pass_through_hours=72, large_credit=5, forward_share=0.8, min_pass_through=2,
    fan_in_senders=8, fan_out_receivers=8, fan_ratio=3,
    # Common Indian reporting and verification points: PAN quoting (₹50,000),
    # cash receipt cap (₹2 lakh) and cash transaction reports (₹10 lakh).
    reporting_limits=(50_000, 200_000, 1_000_000), structuring_band=0.1, min_structuring=3,
    round_trip_parties=3, round_trip_days=7, round_trip_tolerance=0.02,
    dormant_days=90, burst_days=7, burst_entries=10,
    new_account_days=30, new_account_entries=20,
    round_unit=1_000, round_share=0.6, min_round=5,
)

TYPES = {
    "pass_through": ("Pass-through mule", "Money received is sent on quickly, leaving little in the account."),
    "collector": ("Collector mule", "Many unrelated senders pay into one account."),
    "distributor": ("Distributor mule", "Funds are split out to many receivers."),
    "structuring": ("Structuring (smurfing)", "Repeated amounts just below common reporting limits."),
    "round_tripping": ("Round-tripping", "Money goes out to parties and returns from the same parties."),
    "dormant_activation": ("Sleeper mule", "A long-idle account suddenly becomes very active."),
    "new_account_velocity": ("New-account velocity", "A newly opened account moves many payments at once."),
    "round_amounts": ("Round-amount transfers", "Most transfers are exact round sums."),
}
NONE = "None detected"


def _pass_through(inc, out, s):
    """Unusually large credits that are mostly sent on within the window (sudden inflow, then outflow)."""
    if inc.empty or out.empty:
        return None
    typical = inc.amount.median()
    debit_times = out.timestamp.values
    debit_amounts = out.amount.values
    window = np.timedelta64(int(s["pass_through_hours"] * 3600), "s")
    forwarded = 0
    for when, amount in zip(inc.timestamp.values, inc.amount.values):
        if amount < s["large_credit"] * typical:
            continue
        after = (debit_times >= when) & (debit_times <= when + window)
        forwarded += debit_amounts[after].sum() >= s["forward_share"] * amount
    if forwarded >= s["min_pass_through"]:
        return (f"{forwarded} unusually large credits were mostly sent on within "
                f"{s['pass_through_hours']} h")


def _fan(inc, out, s):
    senders, receivers = inc.counterparty.nunique(), out.counterparty.nunique()
    found = {}
    if senders >= s["fan_in_senders"] and senders >= s["fan_ratio"] * max(receivers, 1):
        found["collector"] = f"{senders} distinct senders, {receivers} receivers"
    if receivers >= s["fan_out_receivers"] and receivers >= s["fan_ratio"] * max(senders, 1):
        found["distributor"] = f"{receivers} distinct receivers, {senders} senders"
    return found


def _structuring(rows, s):
    notes = []
    for limit in s["reporting_limits"]:
        near = rows.amount[(rows.amount >= limit * (1 - s["structuring_band"])) & (rows.amount < limit)]
        if len(near) >= s["min_structuring"]:
            notes.append(f"{len(near)} amounts just under ₹{limit:,.0f}")
    return "; ".join(notes) or None


def _round_tripping(inc, out, s):
    """Money sent to a party that comes back from the same party in a similar amount."""
    common = set(out.counterparty) & set(inc.counterparty)
    if len(common) < s["round_trip_parties"]:
        return None
    window = np.timedelta64(s["round_trip_days"], "D")
    back = {party: (rows.timestamp.values, rows.amount.values)
            for party, rows in inc[inc.counterparty.isin(common)].sort_values("timestamp").groupby("counterparty")}
    returned = 0
    for party, sent in out[out.counterparty.isin(common)].groupby("counterparty"):
        times, amounts = back[party]
        for when, amount in zip(sent.timestamp.values, sent.amount.values):
            lo = np.searchsorted(times, when, side="right")
            hi = np.searchsorted(times, when + window, side="right")
            if (np.abs(amounts[lo:hi] - amount) <= s["round_trip_tolerance"] * amount).any():
                returned += 1
                break
    if returned >= s["round_trip_parties"]:
        return (f"Similar amounts sent to and returned from {returned} parties "
                f"within {s['round_trip_days']} days")


def _dormant(rows, s):
    times = rows.timestamp.sort_values().reset_index(drop=True)
    gaps = times.diff().dt.days.fillna(0)
    for start in gaps.index[gaps >= s["dormant_days"]]:
        window = times[(times >= times[start]) & (times < times[start] + pd.Timedelta(days=s["burst_days"]))]
        if len(window) >= s["burst_entries"]:
            return (f"Idle for {int(gaps[start])} days, then {len(window)} entries "
                    f"in {s['burst_days']} days")


def _new_account(rows, opened, s):
    if opened is None or pd.isna(opened):
        return None
    early = rows[rows.timestamp < pd.Timestamp(opened) + pd.Timedelta(days=s["new_account_days"])]
    if len(early) >= s["new_account_entries"]:
        return f"{len(early)} entries in the first {s['new_account_days']} days after opening"


def _round(rows, s):
    if len(rows) < s["min_round"]:
        return None
    share = ((rows.amount > 0) & (rows.amount % s["round_unit"] == 0)).mean()
    if share >= s["round_share"]:
        return f"{share:.0%} of amounts are multiples of ₹{s['round_unit']:,}"


def account_typologies(rows, opened=None, settings=None):
    """Return {typology: evidence} for one account's statement rows."""
    s = {**DEFAULTS, **(settings or {})}
    inc, out = rows[rows.direction == "in"], rows[rows.direction == "out"]
    found = {"pass_through": _pass_through(inc, out, s), **_fan(inc, out, s),
             "structuring": _structuring(rows, s), "round_tripping": _round_tripping(inc, out, s),
             "dormant_activation": _dormant(rows, s),
             "new_account_velocity": _new_account(rows, opened, s), "round_amounts": _round(rows, s)}
    return {key: found[key] for key in TYPES if found.get(key)}


def classify(events, opening_dates=None, settings=None):
    """Per-account mule type, the typologies that fired and their evidence.

    ``opening_dates`` maps account_id to its opening date. Without it the new-account rule is
    skipped, because a statement's first entry is not the account's opening date.
    """
    opening_dates = opening_dates or {}
    records = []
    for account, rows in events.groupby("account_id", sort=False):
        found = account_typologies(rows, opening_dates.get(account), settings)
        records.append(dict(account_id=account,
                            mule_type=TYPES[next(iter(found))][0] if found else NONE,
                            typologies=list(found),
                            evidence=[f"{TYPES[k][0]}: {v}" for k, v in found.items()]))
    columns = ["account_id", "mule_type", "typologies", "evidence"]
    return pd.DataFrame(records, columns=columns).set_index("account_id")


def labels():
    return {key: dict(label=label, description=text) for key, (label, text) in TYPES.items()}
