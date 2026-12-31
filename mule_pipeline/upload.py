"""MANTA job adapter for the transaction workspace and its existing API."""
import argparse
from importlib.util import find_spec
import json
from pathlib import Path
import re
import sys

import numpy as np
import pandas as pd

from .pipeline import run
from .schema import read_table, resolve


def upload_schema(frame):
    names = {re.sub("[^a-z0-9]+", "_", c.lower()).strip("_"): c for c in frame}
    mapping = {k: names[k] for k in ("direction", "amount") if k in names}
    if "timestamp" in names:
        mapping["time"] = names["timestamp"]
    if "direction" in names and "sender" in names and "receiver" in names:
        mapping.update(src=names["sender"], dst=names["receiver"])
    fields = resolve(frame, mapping)
    # The upload form uses sender for the statement owner, including credits.
    if all(k in fields for k in ("src","dst","direction")) and (
        "direction" in names or "account" not in fields
    ):
        mapping.update(account=fields["src"], counterparty=fields["dst"], src=None, dst=None)
        fields = resolve(frame, mapping)
    label = next((names[k] for k in ("label","is_mule","mule_label","gt_label") if k in names), None)
    owner = fields["src"] if "src" in fields and "dst" in fields else fields.get("account")
    return mapping, label, owner


def summarize(result):
    events = result.payments[["src","dst","amount","time"]].copy()
    events["time"] = pd.to_datetime(events.time, unit="s", utc=True, errors="coerce")
    v = result.verdicts
    v["model"] = "MANTA"
    for side, name in (("src","outflow"), ("dst","inflow")):
        v[name] = events.groupby(side).amount.sum().reindex(v.index,fill_value=0)
    pairs = pd.concat([events[["src","dst"]], events[["dst","src"]].rename(
        columns={"dst":"src","src":"dst"})], ignore_index=True)
    v["entries"] = pairs.groupby("src").size().reindex(v.index,fill_value=0)
    v["partners"] = pairs.loc[pairs.dst.ne("")].groupby("src").dst.nunique().reindex(v.index,fill_value=0)
    return events


def graph_exports(result, root):
    v, p = result.verdicts, result.paths
    clock = pd.to_datetime(p.first_tx_time, format="mixed", utc=True)
    p["last_tx_time"] = p.first_tx_time
    p["tx_count"] = 1
    p["avg_amount"] = p.total_amount
    p["hours_since_prev_step"] = clock.groupby(p.chain_id).diff().dt.total_seconds()/3600
    for side, offset in (("src",1), ("dst",0)):
        key = p[side]
        p[side+"_role"] = key.map(v.role).fillna("external")
        p[side+"_anomaly"] = key.map(v.risk_score).fillna(0.)
        flagged = key.isin(v.index[v.bglr_pred])
        p[side+"_is_seed_mule"] = flagged
        p[side+"_prediction"] = np.where(flagged, "mule",
                                         np.where(key.isin(v.index), "unflagged", "external"))
        p[side+"_hop_depth"] = p.step - offset

    # These compatibility fields describe review flags, never verified outcomes.
    rows = []
    scores = v.risk_score.to_dict()
    flagged = set(v.index[v.bglr_pred])
    for chain, group in p.groupby("chain_id", sort=False):
        route = [group.src.iloc[0], *group.dst]
        nodes = set(route)
        active = {k for k in nodes if k in scores}
        hits = len(active & flagged)
        rows.append([chain, -1, max((scores[k] for k in active), default=0.), False,
                     hits>0, hits, len(nodes), hits/max(1,len(active)),
                     float(group.total_amount.sum()), float(group.hours_since_prev_step.sum()),
                     "->".join(route), len(group)])
    chains = pd.DataFrame(rows,columns=[
        "chain_id","cluster_label","mule_score","is_mule_cluster","confirmed_mule_chain",
        "flagged_nodes","total_nodes","mule_ratio","total_flow_amount","time_span_hours",
        "dominant_flow","max_hop_depth"])
    chains.to_csv(root/"results"/"confirmed_mule_chains.csv",index=False)
    chains[["chain_id","total_nodes","max_hop_depth"]].to_csv(root/"bfs_chain_summary.csv",index=False)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--input",required=True)
    parser.add_argument("--output",required=True,type=Path)
    parser.add_argument("--model",type=Path)
    parser.add_argument("--threshold",type=float)
    parser.add_argument("--gnn",action="store_true")
    args = parser.parse_args(argv)
    frame = read_table(args.input)
    mapping, label, owner = upload_schema(frame)
    model = json.loads(args.model.read_text(encoding="utf-8-sig")) if args.model else None
    use_gnn = args.gnn and find_spec("torch") is not None
    result = run(frame, mapping=mapping, mirrored=True, workspace=True,
                 label=label,label_owner=owner,model=model,threshold=args.threshold,gnn=use_gnn,
                 progress=lambda n: print(f"STAGE {n}: MANTA",flush=True))
    events = summarize(result)
    results = args.output/"results"
    results.mkdir(parents=True, exist_ok=True)
    events.to_parquet(results/"payments.parquet",index=False, engine="pyarrow")
    graph_exports(result,args.output)
    result.save(args.output)
    print("PIPELINE COMPLETED SUCCESSFULLY")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, ImportError) as exc:
        print("MANTA_ERROR", " ".join(str(exc).splitlines())[:500],flush=True)
        sys.exit(1)
