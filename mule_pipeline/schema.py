"""Map payment and account-statement records to a directed event stream."""
from dataclasses import dataclass
from pathlib import Path
import re

import numpy as np
import pandas as pd


ALIASES = {
    "src": "src source sender sender_id source_id source_account source_account_id sender_account sender_account_id from_account from_account_id payer payer_id payer_account originator debit_account",
    "dst": "dst destination receiver recipient beneficiary target target_id destination_id destination_account destination_account_id receiver_account receiver_account_id receiver_id recipient_id to_account to_account_id payee payee_id beneficiary_account credit_account",
    "account": "account_id account owner owner_id account_number acct_id account_no customer_account",
    "counterparty": "counterparty counterparty_id counterparty_account counterparty_account_id counterparty_account_number partner_id other_account",
    "direction": "direction transaction_direction txn_direction debit_credit dr_cr credit_debit transaction_type txn_type",
    "amount": "amount value transaction_amount txn_amount payment_amount",
    "time": "timestamp time datetime date transaction_date transaction_timestamp transaction_time txn_time txn_timestamp event_time",
    "device": "source_device sender_device device_id device",
    "id": "transaction_id txn_id transfer_id payment_id",
    "currency": "currency currency_code txn_currency",
}


@dataclass
class Stream:
    events: pd.DataFrame
    accounts: pd.Index
    audit: dict


def read_table(path):
    path = Path(path)
    if path.suffix.lower() in (".parquet", ".pq"):
        return pd.read_parquet(path)
    return pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")


def resolve(frame, mapping=None):
    mapping = mapping or {}
    if set(mapping) - ALIASES.keys():
        raise ValueError(f"Unknown mappings: {set(mapping) - ALIASES.keys()}")
    names = {}
    for key in frame.columns:
        slug = re.sub("[^a-z0-9]+", "_", str(key).lower()).strip("_")
        names.setdefault(slug, []).append(key)
    fields = {}
    for role, aliases in ALIASES.items():
        if role in mapping:
            col = mapping[role]
            if col is None:
                continue
            if col not in frame:
                raise ValueError(f"Missing mapped column {col!r}")
        else:
            options = [key for alias in aliases.split() for key in names.get(alias, [])]
            if not options:
                continue
            if len(options) > 1:
                raise ValueError(f"Ambiguous {role}: {options}. Supply a column mapping.")
            col = options[0]
        fields[role] = col
    if len(set(fields.values())) != len(fields):
        raise ValueError("Each mapped field must use a distinct column")
    return fields


def timestamps(values):
    numeric = pd.to_numeric(values, errors="coerce").astype(float)
    parsed = pd.to_datetime(values.where(numeric.isna()), utc=True, format="mixed", errors="coerce")
    seconds = (parsed - pd.Timestamp("1970-01-01", tz="UTC")).dt.total_seconds().copy()
    for scale in (1e9, 1e6, 1e3):
        mask = numeric.abs().ge(1e11 * scale / 1e3)
        seconds.loc[mask] = numeric[mask] / scale
        numeric = numeric.mask(mask)
    return seconds.fillna(numeric).replace([np.inf, -np.inf], np.nan)


def normalize(frame, mapping=None, *, as_of=None, owners=None, mirrored=False):
    """Use explicit IDs for deduplication. Paired statement rows without IDs are opt-in."""
    frame = frame.reset_index(drop=True)
    fields = resolve(frame, mapping)

    def col(role):
        if role not in fields:
            return pd.Series("", index=frame.index, dtype="object")
        return frame[fields[role]].astype("string").fillna("").str.strip().astype(object)

    directed = {"src", "dst"} <= fields.keys()
    if not directed and not {"account", "direction"} <= fields.keys():
        raise ValueError("Require src and dst, or account and direction")
    time = timestamps(col("time"))
    if as_of is not None:
        cutoff = pd.to_datetime(as_of, utc=True).timestamp()
        keep = time.le(cutoff)
    else:
        keep = pd.Series(True, index=frame.index)
    device = col("device")
    if directed:
        src, dst = col("src"), col("dst")
    else:
        account, other = col("account"), col("counterparty")
        direction = col("direction").str.lower()
        incoming = direction.isin(["in", "incoming", "credit", "cr", "c", "inflow", "received"])
        outgoing = direction.isin(["out", "outgoing", "debit", "dr", "d", "outflow", "sent"])
        if (keep & (~(incoming | outgoing) | account.eq(""))).any():
            raise ValueError("Each statement row needs an owner and an unambiguous in/out direction")
        src, dst = account.where(outgoing, other), account.where(incoming, other)
        if fields.get("device") not in ("sender_device", "source_device"):
            device = device.where(outgoing, "")
    if (keep & src.eq("") & dst.eq("")).any():
        raise ValueError("A payment needs at least one known endpoint")
    currency = col("currency").loc[keep].str.upper()
    if currency.nunique() > 1:
        raise ValueError("Normalize amounts to one currency or map currency and amount to null")
    raw = pd.to_numeric(col("amount"), errors="coerce").astype(float)
    amount = raw.where(np.isfinite(raw) & (raw > 0))
    e = pd.DataFrame(dict(src=src, dst=dst, time=time, amount=amount, device=device,
                          payment_id=col("id"))).loc[keep].copy()
    if e.empty:
        raise ValueError("No observable payments at the requested cutoff")
    if owners is None:
        owners = pd.concat([e.src, e.dst]) if directed else account[keep]
    ids = pd.Index(sorted({str(x).strip() for x in owners if pd.notna(x) and str(x).strip()}),
                   name="account_id")
    if ids.empty:
        raise ValueError("No account owners")
    keys = ["src", "dst", "amount", "time"]
    known = e.payment_id.ne("")
    if known.any():
        distinct = e.loc[known].drop_duplicates(["payment_id", *keys])
        if distinct.payment_id.duplicated().any():
            raise ValueError("Conflicting payment IDs. Map id to null if not unique per payment.")
        e = e.sort_values("device", ascending=False, kind="stable")
        e = e.loc[e.payment_id.eq("") | ~e.payment_id.duplicated()]
    if mirrored and not directed:
        pairable = (e.payment_id.eq("") & e.time.notna() & e.amount.notna()
                    & e.src.ne("") & e.dst.ne(""))
        pairs = e.loc[pairable, keys].copy()
        pairs["side"] = incoming.loc[pairs.index]
        pairs["occurrence"] = pairs.groupby([*keys, "side"]).cumcount()
        paired = pairs.sort_values("side").duplicated([*keys, "occurrence"])
        e = e.drop(paired.index[paired])
    e = e.sort_values(["time", "src", "dst", "amount", "payment_id", "device"],
                      kind="stable").reset_index(drop=True)
    audit = dict(columns=fields, layout="payments" if directed else "statements",
                 rows=len(frame), excluded_by_cutoff=int((~keep).sum()),
                 duplicates=int(keep.sum()-len(e)), payments=len(e), owners=len(ids),
                 unknown_time=int(e.time.isna().sum()), unknown_amount=int(e.amount.isna().sum()),
                 missing_endpoint=int((e.src.eq("") | e.dst.eq("")).sum()))
    return Stream(e, ids, audit)
