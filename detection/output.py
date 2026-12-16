"""Produce review paths and dashboard tables after account scoring."""
import numpy as np
import pandas as pd
from sklearn.cluster import HDBSCAN


def review_tables(graph, z, verdict):
    flagged = set(verdict.index[verdict.bglr_pred])
    scores = verdict.risk_score.to_dict()
    found = {}
    # Prefer longer, recent examples for each account. Deduplicate exact paths.
    for account in sorted(scores):
        path = max(graph.paths(account), key=lambda p: (len(p), p[-1].time), default=None)
        if path:
            found[tuple(e.event for e in path)] = path
    if not found:
        raise ValueError("No transfers between distinct accounts")
    paths, summaries, vectors = [], [], []
    covered = set()
    for cid, path in enumerate(found.values()):
        nodes = [path[0].src] + [e.dst for e in path]
        known = set(nodes).intersection(scores)
        covered.update(known)
        count = len(known & flagged)
        vectors.append(z.loc[nodes].mean().values)
        for step, edge in enumerate(path):
            row = dict(chain_id=cid, step=step + 1, event_id=edge.event,
                       total_amount=edge.amount, avg_amount=edge.amount, tx_count=1,
                       first_tx_time=edge.time, last_tx_time=edge.time,
                       hours_since_prev_step=(edge.time - path[step-1].time).total_seconds()/3600
                       if step else 0)
            for side, i in [("src", step), ("dst", step + 1)]:
                node = nodes[i]
                row[side] = node
                row[side + "_role"] = "origin" if i == 0 else "endpoint" if i == len(path) else "relay"
                row[side + "_hop_depth"] = i
                row[side + "_is_seed_mule"] = node in flagged
                row[side + "_prediction"] = ("external" if node not in scores else
                                             "mule" if node in flagged else "normal")
                row[side + "_anomaly"] = scores.get(node, 0.)
            paths.append(row)
        summaries.append(dict(chain_id=cid, total_nodes=len(nodes), max_hop_depth=len(path),
                              internal_nodes=len(known), external_nodes=len(nodes)-len(known),
                              seed_mule_nodes=count, flagged_nodes=count,
                              mule_ratio=count / len(known), flow_edges=len(path),
                              total_flow_amount=sum(e.amount for e in path),
                              total_tx_count=len(path), chain_start_time=path[0].time,
                              chain_end_time=path[-1].time, dominant_flow=" -> ".join(nodes),
                              time_span_hours=(path[-1].time - path[0].time).total_seconds()/3600,
                              mule_score=max(scores[n] for n in known),
                              confirmed_mule_chain=count > 0))
    summary = pd.DataFrame(summaries)
    clusters = summary[["chain_id", "flagged_nodes"]].copy()
    clusters["cluster_label"] = (HDBSCAN(min_cluster_size=5).fit_predict(np.stack(vectors))
                                  if len(vectors) >= 5 else -1)
    clusters[z.columns] = np.stack(vectors)
    confirmed = summary.join(clusters.cluster_label)
    # Legacy dashboard badge. Clustering is descriptive only.
    confirmed["is_mule_cluster"] = False
    verdict["in_bfs_chain"] = verdict.index.isin(covered)
    return pd.DataFrame(paths), summary, clusters, confirmed

