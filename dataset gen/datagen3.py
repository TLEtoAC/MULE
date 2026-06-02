"""
generate_dataset_v2.py
══════════════════════
Same 21 cases as v1 but with partitioned EXT pools so accounts
are properly isolated — no false cross-network connections.

Key fix:
  - Each account / network gets its own exclusive slice of EXT IDs
  - Nodes within the same network share one slice (so BFS can follow edges)
  - Nodes from different networks / individual accounts never share EXT IDs
  - Genuine accounts each get their own private slice

Output:
  synthetic_mule_transactions.csv
  dataset_summary.txt
"""

import pandas as pd
import numpy as np
import random
from datetime import datetime, timedelta

random.seed(42)
np.random.seed(42)

START   = datetime(2023, 1, 1)
END     = datetime(2024, 1, 1)
OUT_CSV = "synthetic_mule_transactions.csv"
OUT_TXT = "dataset_summary.txt"

# ── Partitioned EXT pool ──────────────────────────────────────────────────────
# Every account / network calls get_ext_slice(n) to get n exclusive IDs
_ext_counter = 0

def get_ext_slice(n):
    global _ext_counter
    sl = [f"EXT{_ext_counter + i:05d}" for i in range(n)]
    _ext_counter += n
    return sl

# ── Helpers ───────────────────────────────────────────────────────────────────
def rdate(start=START, end=END):
    delta = int((end - start).total_seconds())
    return start + timedelta(seconds=random.randint(0, delta))

def lognorm(lo, hi):
    mu  = np.log((lo + hi) / 2)
    val = np.random.lognormal(mu, 0.5)
    return round(float(np.clip(val, lo, hi * 2)), 2)

def uid(prefix, i):
    return f"{prefix}{i:05d}"

ALL_ROWS     = []
ACCOUNT_META = []

def add(account_id, cp, direction, amount, ts, label):
    ALL_ROWS.append([account_id, cp, direction, round(float(amount), 2), ts, label])

def meta(account_id, case_id, case_name, label):
    ACCOUNT_META.append((account_id, case_id, case_name, label))

# ═══════════════════════════════════════════════════════════════════════════════
# GENUINE ACCOUNTS
# ═══════════════════════════════════════════════════════════════════════════════

# Case 1 — Steady normal
def gen_steady_normal(n=150):
    for i in range(n):
        acc = uid("NRM", i)
        meta(acc, 1, "steady_normal", 0)
        cps  = get_ext_slice(random.randint(4, 8))   # private slice
        n_tx = random.randint(40, 120)
        for _ in range(n_tx):
            add(acc, random.choice(cps),
                random.choice(["in","out"]), lognorm(100, 3000), rdate(), 0)

# Case 2 — High earner genuine
def gen_high_earner(n=50):
    for i in range(n):
        acc = uid("HEG", i)
        meta(acc, 2, "high_earner_genuine", 0)
        cps = get_ext_slice(6)
        employer, landlord = cps[0], cps[1]
        others = cps[2:]
        for month in range(12):
            ts = START + timedelta(days=month*30 + random.randint(0,2))
            add(acc, employer, "in", lognorm(8000, 25000), ts, 0)
            ts = START + timedelta(days=month*30 + random.randint(1,5))
            add(acc, landlord, "out", lognorm(2000, 5000), ts, 0)
        for _ in range(random.randint(30, 60)):
            add(acc, random.choice(others), "out", lognorm(50, 800), rdate(), 0)

# Case 3 — Seasonal genuine
def gen_seasonal(n=50):
    for i in range(n):
        acc = uid("SEA", i)
        meta(acc, 3, "seasonal_genuine", 0)
        cps = get_ext_slice(random.randint(4, 7))
        for qm in [0, 6]:
            qs = START + timedelta(days=qm*30)
            qe = qs + timedelta(days=90)
            for _ in range(random.randint(30, 70)):
                add(acc, random.choice(cps),
                    random.choice(["in","out"]), lognorm(200, 5000),
                    rdate(qs, qe), 0)

# Case 4 — High frequency genuine
def gen_high_freq(n=50):
    for i in range(n):
        acc = uid("HFG", i)
        meta(acc, 4, "high_freq_genuine", 0)
        cps  = get_ext_slice(random.randint(6, 12))
        n_tx = random.randint(200, 400)
        base = START
        for j in range(n_tx):
            ts = base + timedelta(hours=j * random.uniform(1, 6))
            if ts > END:
                ts = END - timedelta(hours=random.randint(1,24))
            add(acc, random.choice(cps),
                "out" if random.random() < 0.7 else "in",
                lognorm(20, 500), ts, 0)

# Case 5 — Dormant-active genuine
def gen_dormant_genuine(n=50):
    for i in range(n):
        acc = uid("DGA", i)
        meta(acc, 5, "dormant_active_genuine", 0)
        cps          = get_ext_slice(random.randint(4, 7))
        active_start = START + timedelta(days=random.randint(150, 200))
        for _ in range(random.randint(30, 80)):
            add(acc, random.choice(cps),
                random.choice(["in","out"]), lognorm(100, 3000),
                rdate(active_start, END), 0)
        # Continues normally after activation (differs from mule)
        for _ in range(random.randint(20, 40)):
            add(acc, random.choice(cps), "out", lognorm(50, 1000),
                rdate(active_start + timedelta(days=30), END), 0)

# ═══════════════════════════════════════════════════════════════════════════════
# MULE ACCOUNTS
# ═══════════════════════════════════════════════════════════════════════════════

# Case 6 — Classic layering
def gen_classic_layering(n=60):
    for i in range(n):
        acc = uid("LAY", i)
        meta(acc, 6, "classic_layering", 1)
        # separate slices for inflow sources vs outflow destinations
        cps_in  = get_ext_slice(random.randint(2, 5))
        cps_out = get_ext_slice(random.randint(8, 20))
        burst   = rdate(START, END - timedelta(days=5))
        for cp in cps_in:
            add(acc, cp, "in", lognorm(5000, 40000),
                burst + timedelta(hours=random.uniform(0,12)), 1)
        for cp in cps_out:
            add(acc, cp, "out", lognorm(1000, 15000),
                burst + timedelta(hours=random.uniform(12,48)), 1)

# Case 7 — Chain relay
def gen_chain_relay(n=40):
    for i in range(n):
        acc = uid("REL", i)
        meta(acc, 7, "chain_relay", 1)
        cps = get_ext_slice(2)
        src, dst = cps[0], cps[1]
        base = rdate(START, END - timedelta(days=30))
        for j in range(random.randint(5,15)):
            evt = base + timedelta(days=j * random.randint(3,10))
            amt = lognorm(3000, 20000)
            add(acc, src, "in",  amt, evt, 1)
            add(acc, dst, "out", amt * random.uniform(0.92, 0.99),
                evt + timedelta(hours=random.uniform(0.5, 3)), 1)

# Case 8 — Smurfing
def gen_smurfing(n=40):
    THRESH = 10000
    for i in range(n):
        acc = uid("SMR", i)
        meta(acc, 8, "smurfing", 1)
        src     = get_ext_slice(1)[0]
        cps_out = get_ext_slice(random.randint(10, 25))
        burst   = rdate(START, END - timedelta(days=3))
        total   = random.uniform(50000, 200000)
        add(acc, src, "in", round(total, 2), burst, 1)
        remaining = total
        t_offset  = 1.0
        while remaining > THRESH * 0.5 and t_offset < 72:
            cp  = random.choice(cps_out)
            amt = round(random.uniform(THRESH*0.85, THRESH*0.97), 2)
            amt = min(amt, remaining)
            add(acc, cp, "out", amt,
                burst + timedelta(hours=t_offset), 1)
            remaining -= amt
            t_offset  += random.uniform(0.5, 4)

# Case 9 — Funnel mule
def gen_funnel(n=40):
    for i in range(n):
        acc = uid("FUN", i)
        meta(acc, 9, "funnel_mule", 1)
        cps_in = get_ext_slice(random.randint(15, 40))
        dst    = get_ext_slice(1)[0]
        burst  = rdate(START, END - timedelta(days=5))
        total  = 0
        for j, cp in enumerate(cps_in):
            ts  = burst + timedelta(hours=j * random.uniform(0.5, 3))
            amt = lognorm(200, 3000)
            add(acc, cp, "in", amt, ts, 1)
            total += amt
        ts_out = burst + timedelta(hours=len(cps_in)*3 + random.uniform(2,12))
        add(acc, dst, "out", round(total * random.uniform(0.85, 0.97), 2),
            ts_out, 1)

# Case 10 — Dormancy-burst mule
def gen_dormancy_burst(n=40):
    for i in range(n):
        acc = uid("DRM", i)
        meta(acc, 10, "dormancy_burst_mule", 1)
        cps         = get_ext_slice(random.randint(5, 15))
        dorm_end    = START + timedelta(days=random.randint(60, 90))
        burst_end   = dorm_end + timedelta(hours=random.randint(24, 72))
        for _ in range(random.randint(15, 35)):
            add(acc, random.choice(cps),
                random.choice(["in","out"]), lognorm(2000, 25000),
                rdate(dorm_end, burst_end), 1)
        # Silent after burst — no further activity added

# Case 11 — Bipartite mule
def gen_bipartite(n_pairs=15):
    for i in range(n_pairs):
        acc_a = uid("BPA", i)
        acc_b = uid("BPB", i)
        meta(acc_a, 11, "bipartite_mule", 1)
        meta(acc_b, 11, "bipartite_mule", 1)
        base = rdate(START, END - timedelta(days=20))
        for j in range(random.randint(8, 20)):
            amt = lognorm(2000, 15000)
            ts1 = base + timedelta(hours=j*6 + random.uniform(0,2))
            ts2 = ts1  + timedelta(hours=random.uniform(1,4))
            add(acc_a, acc_b, "out", amt, ts1, 1)
            add(acc_b, acc_a, "out", amt * random.uniform(0.9, 1.0), ts2, 1)

# Case 12 — Round-trip mule
def gen_round_trip(n=30):
    for i in range(n):
        acc  = uid("RTP", i)
        meta(acc, 12, "round_trip_mule", 1)
        cps  = get_ext_slice(random.randint(2, 4))
        base = rdate(START, END - timedelta(days=60))
        for j in range(random.randint(3, 8)):
            tb  = base + timedelta(days=j * random.randint(5,12))
            amt = lognorm(3000, 20000)
            add(acc, cps[0], "out", amt, tb, 1)
            add(acc, random.choice(cps), "in",
                amt * random.uniform(0.7, 0.9),
                tb + timedelta(days=random.randint(2,5)), 1)

# Case 13 — Velocity spike mule
def gen_velocity_spike(n=40):
    for i in range(n):
        acc = uid("VEL", i)
        meta(acc, 13, "velocity_spike_mule", 1)
        cps         = get_ext_slice(random.randint(3, 8))
        spike_start = rdate(START, END - timedelta(days=1))
        window_hrs  = random.uniform(2, 6)
        for _ in range(random.randint(30, 60)):
            add(acc, random.choice(cps),
                random.choice(["in","out"]), lognorm(500, 8000),
                spike_start + timedelta(
                    seconds=random.uniform(0, window_hrs*3600)), 1)

# ═══════════════════════════════════════════════════════════════════════════════
# HARD NEGATIVES
# ═══════════════════════════════════════════════════════════════════════════════

# Case 14 — Business account
def gen_business(n=40):
    for i in range(n):
        acc = uid("BIZ", i)
        meta(acc, 14, "business_hard_neg", 0)
        vendors   = get_ext_slice(random.randint(10, 25))
        customers = get_ext_slice(random.randint(15, 30))
        for _ in range(random.randint(60, 120)):
            add(acc, random.choice(customers), "in",
                lognorm(500, 8000), rdate(), 0)
        for _ in range(random.randint(30, 60)):
            add(acc, random.choice(vendors), "out",
                lognorm(2000, 20000), rdate(), 0)

# Case 15 — Freelancer
def gen_freelancer(n=30):
    for i in range(n):
        acc = uid("FRL", i)
        meta(acc, 15, "freelancer_hard_neg", 0)
        clients = get_ext_slice(random.randint(3, 8))
        spend   = get_ext_slice(random.randint(5, 10))
        for _ in range(random.randint(4, 10)):
            proj_date = rdate()
            add(acc, random.choice(clients), "in",
                lognorm(3000, 15000), proj_date, 0)
            for _ in range(random.randint(3, 10)):
                add(acc, random.choice(spend), "out",
                    lognorm(50, 2000),
                    proj_date + timedelta(days=random.randint(1,30)), 0)

# Case 16 — New account
def gen_new_account(n=30):
    for i in range(n):
        acc = uid("NEW", i)
        meta(acc, 16, "new_account_hard_neg", 0)
        cps  = get_ext_slice(random.randint(2, 4))
        n_tx = random.randint(3, 8)
        for _ in range(n_tx):
            add(acc, random.choice(cps),
                random.choice(["in","out"]), lognorm(100, 5000),
                rdate(END - timedelta(days=30), END), 0)

# ═══════════════════════════════════════════════════════════════════════════════
# NETWORK STRUCTURES
# Each network gets one shared EXT slice — nodes within the network
# transact with each other AND with their private EXT slice.
# No EXT IDs are shared across networks or with individual accounts.
# ═══════════════════════════════════════════════════════════════════════════════

# Case 17 — Chain network  A→B→C→D→E→[exit]
def gen_chain_network(n_chains=6):
    for c in range(n_chains):
        chain_len  = random.randint(4, 7)
        chain_accs = [uid(f"CHN{c}_N", j) for j in range(chain_len)]
        net_ext    = get_ext_slice(6)   # shared only within this network
        for acc in chain_accs:
            meta(acc, 17, "chain_network", 1)
        base    = rdate(START, END - timedelta(days=10))
        amt     = lognorm(5000, 30000)
        entry   = net_ext[0]
        exit_cp = net_ext[1]
        for j, acc in enumerate(chain_accs):
            if j == 0:
                add(acc, entry, "in", amt, base, 1)
            if j < len(chain_accs) - 1:
                nxt = chain_accs[j+1]
                ts  = base + timedelta(hours=(j+1)*random.uniform(1,6))
                add(acc, nxt, "out", amt*random.uniform(0.90,0.98), ts, 1)
            else:
                ts = base + timedelta(hours=(j+1)*random.uniform(1,6))
                add(acc, exit_cp, "out", amt*random.uniform(0.80,0.95), ts, 1)
            # Background noise using shared net_ext
            for _ in range(random.randint(2, 5)):
                add(acc, random.choice(net_ext[2:]),
                    random.choice(["in","out"]),
                    lognorm(200, 3000), rdate(), 1)

# Case 18 — Fan network
def gen_fan_network(n_fans=4):
    for f in range(n_fans):
        hub        = uid(f"FAN{f}_H", 0)
        n_spokes   = random.randint(8, 15)
        spoke_accs = [uid(f"FAN{f}_S", j) for j in range(n_spokes)]
        net_ext    = get_ext_slice(4)
        meta(hub, 18, "fan_network", 1)
        for acc in spoke_accs:
            meta(acc, 18, "fan_network", 1)
        base     = rdate(START, END - timedelta(days=5))
        total_in = lognorm(20000, 80000)
        add(hub, net_ext[0], "in", total_in, base, 1)
        for j, spoke in enumerate(spoke_accs):
            ts  = base + timedelta(hours=random.uniform(0.5, 12))
            amt = total_in / n_spokes * random.uniform(0.8, 1.2)
            add(hub,   spoke,      "out", round(amt,2), ts, 1)
            add(spoke, net_ext[1], "out", amt*random.uniform(0.85,0.97),
                ts + timedelta(hours=random.uniform(1,24)), 1)

# Case 19 — Ring network
def gen_ring_network(n_rings=4):
    for r in range(n_rings):
        ring_size = random.randint(4, 7)
        ring_accs = [uid(f"RNG{r}_N", j) for j in range(ring_size)]
        net_ext   = get_ext_slice(3)
        for acc in ring_accs:
            meta(acc, 19, "ring_network", 1)
        base = rdate(START, END - timedelta(days=20))
        for rnd in range(random.randint(3, 6)):
            amt = lognorm(3000, 15000)
            for j, acc in enumerate(ring_accs):
                nxt = ring_accs[(j+1) % ring_size]
                ts  = base + timedelta(
                    hours=rnd*ring_size*4 + j*random.uniform(2,6))
                add(acc, nxt, "out", amt*random.uniform(0.92,0.99), ts, 1)

# Case 20 — Funnel network
def gen_funnel_network(n_funnels=5):
    for f in range(n_funnels):
        aggregator = uid(f"AGG{f}_A", 0)
        n_feeders  = random.randint(4, 8)
        feeders    = [uid(f"AGG{f}_F", j) for j in range(n_feeders)]
        net_ext    = get_ext_slice(n_feeders + 2)
        meta(aggregator, 20, "funnel_network", 1)
        for acc in feeders:
            meta(acc, 20, "funnel_network", 1)
        base         = rdate(START, END - timedelta(days=10))
        total_to_agg = 0
        for j, feeder in enumerate(feeders):
            in_amt  = lognorm(2000, 10000)
            ts_in   = base + timedelta(hours=j*random.uniform(1,4))
            add(feeder, net_ext[j], "in",  in_amt, ts_in, 1)
            out_amt = in_amt * random.uniform(0.88, 0.97)
            ts_out  = ts_in + timedelta(hours=random.uniform(1,6))
            add(feeder, aggregator, "out", out_amt, ts_out, 1)
            total_to_agg += out_amt
        ts_agg = base + timedelta(hours=n_feeders*4)
        add(aggregator, net_ext[n_feeders],   "in",
            total_to_agg, ts_agg, 1)
        add(aggregator, net_ext[n_feeders+1], "out",
            total_to_agg*random.uniform(0.85,0.96),
            ts_agg + timedelta(hours=random.uniform(2,12)), 1)

# Case 21 — Hybrid network (fan + chain)
def gen_hybrid_network(n_hybrids=5):
    for h in range(n_hybrids):
        hub     = uid(f"HYB{h}_H", 0)
        n_relay = random.randint(3, 5)
        relays  = [uid(f"HYB{h}_R", j) for j in range(n_relay)]
        meta(hub, 21, "hybrid_network", 1)
        for acc in relays:
            meta(acc, 21, "hybrid_network", 1)
        chains_per_relay = []
        for j in range(n_relay):
            chain_len = random.randint(2, 3)
            ch = [uid(f"HYB{h}_C{j}_N", k) for k in range(chain_len)]
            for acc in ch:
                meta(acc, 21, "hybrid_network", 1)
            chains_per_relay.append(ch)
        net_ext = get_ext_slice(n_relay + 4)
        base    = rdate(START, END - timedelta(days=15))
        total   = lognorm(15000, 60000)
        add(hub, net_ext[0], "in", total, base, 1)
        for j, relay in enumerate(relays):
            slice_amt = total / n_relay * random.uniform(0.85, 1.15)
            ts_fan    = base + timedelta(hours=random.uniform(1,8))
            add(hub, relay, "out", slice_amt, ts_fan, 1)
            chain       = chains_per_relay[j]
            running_amt = slice_amt
            for k, node in enumerate(chain):
                if k == 0:
                    ts_c = ts_fan + timedelta(hours=random.uniform(1,6))
                    add(relay, node, "out", running_amt*0.95, ts_c, 1)
                else:
                    prev = chain[k-1]
                    ts_c = base + timedelta(hours=8 + k*random.uniform(2,8))
                    running_amt *= random.uniform(0.88, 0.96)
                    add(prev, node, "out", running_amt, ts_c, 1)
            last   = chain[-1]
            ts_exit= base + timedelta(hours=12 + len(chain)*4)
            add(last, net_ext[j+1], "out",
                running_amt*0.9, ts_exit, 1)

# ═══════════════════════════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════════════════════════
def main():
    print("Generating dataset (v2 — partitioned EXT pools)...")

    gen_steady_normal(150)  ;  print("  Case 1  done")
    gen_high_earner(50)     ;  print("  Case 2  done")
    gen_seasonal(50)        ;  print("  Case 3  done")
    gen_high_freq(50)       ;  print("  Case 4  done")
    gen_dormant_genuine(50) ;  print("  Case 5  done")
    gen_classic_layering(60);  print("  Case 6  done")
    gen_chain_relay(40)     ;  print("  Case 7  done")
    gen_smurfing(40)        ;  print("  Case 8  done")
    gen_funnel(40)          ;  print("  Case 9  done")
    gen_dormancy_burst(40)  ;  print("  Case 10 done")
    gen_bipartite(15)       ;  print("  Case 11 done")
    gen_round_trip(30)      ;  print("  Case 12 done")
    gen_velocity_spike(40)  ;  print("  Case 13 done")
    gen_business(40)        ;  print("  Case 14 done")
    gen_freelancer(30)      ;  print("  Case 15 done")
    gen_new_account(30)     ;  print("  Case 16 done")
    gen_chain_network(6)    ;  print("  Case 17 done")
    gen_fan_network(4)      ;  print("  Case 18 done")
    gen_ring_network(4)     ;  print("  Case 19 done")
    gen_funnel_network(5)   ;  print("  Case 20 done")
    gen_hybrid_network(5)   ;  print("  Case 21 done")

    print(f"\n  Total EXT IDs used (all unique): {_ext_counter}")

    df = pd.DataFrame(ALL_ROWS,
                      columns=["account_id","counterparty","direction",
                               "amount","timestamp","label"])
    df["timestamp"] = pd.to_datetime(df["timestamp"]).dt.strftime("%Y-%m-%d %H:%M:%S")
    df = df.sort_values("timestamp").reset_index(drop=True)
    df.to_csv(OUT_CSV, index=False)

    meta_df = pd.DataFrame(ACCOUNT_META,
                           columns=["account_id","case_id","case_name","label"])

    # Verify no EXT ID is shared across accounts
    from collections import defaultdict
    ext_to_accs = defaultdict(set)
    for r in ALL_ROWS:
        cp = r[1]
        if cp.startswith("EXT"):
            ext_to_accs[cp].add(r[0])

    # Find how many EXT IDs are shared across DIFFERENT networks/cases
    shared = {k:v for k,v in ext_to_accs.items() if len(v) > 1}

    total_accs    = meta_df["account_id"].nunique()
    total_mules   = meta_df[meta_df.label==1]["account_id"].nunique()
    total_genuine = meta_df[meta_df.label==0]["account_id"].nunique()
    total_tx      = len(df)

    lines = []
    lines.append("=" * 62)
    lines.append("  MULE DETECTION DATASET v2 — SUMMARY")
    lines.append("=" * 62)
    lines.append(f"  Total transactions      : {total_tx:,}")
    lines.append(f"  Total accounts          : {total_accs:,}")
    lines.append(f"  Mule accounts           : {total_mules:,}")
    lines.append(f"  Genuine accounts        : {total_genuine:,}")
    lines.append(f"  Mule ratio              : {total_mules/total_accs:.1%}")
    lines.append(f"  Unique EXT IDs used     : {_ext_counter:,}")
    lines.append(f"  Shared EXT IDs (should be 0 for isolated accounts): {len([k for k,v in shared.items() if not _same_network(v, meta_df)])}")
    lines.append("")
    lines.append("  Per-case breakdown:")
    lines.append(f"  {'Case':>4}  {'Name':<36}  {'Accs':>5}  {'Label'}")
    lines.append("  " + "-"*58)
    for cid in sorted(meta_df["case_id"].unique()):
        sub  = meta_df[meta_df.case_id==cid]
        name = sub["case_name"].iloc[0]
        n    = sub["account_id"].nunique()
        lbl  = "MULE" if sub["label"].iloc[0]==1 else "genuine"
        lines.append(f"  {cid:>4}  {name:<36}  {n:>5}  {lbl}")
    lines.append("=" * 62)

    report = "\n".join(lines)
    print("\n" + report)
    with open(OUT_TXT, "w") as f:
        f.write(report)
    print(f"\n  Saved → {OUT_CSV}")
    print(f"  Saved → {OUT_TXT}")

def _same_network(acc_set, meta_df):
    """Returns True if all accounts in acc_set belong to the same case."""
    cases = set(meta_df[meta_df.account_id.isin(acc_set)]["case_id"])
    return len(cases) <= 1

if __name__ == "__main__":
    main()
