#!/usr/bin/env python3
"""Tóm tắt gate 11 theo đúng 4 tiêu chí đã đăng ký trong GATE11-PREREG.md."""
import csv, glob, math, os, re, statistics as st, sys, collections

D = os.path.dirname(os.path.abspath(__file__))
rows = []
for f in sorted(glob.glob(os.path.join(D, "gate11-*.csv"))):
    rows += list(csv.DictReader(open(f)))
if not rows:
    print("CHUA CO CSV"); sys.exit(1)

def f(r, k): return float(r[k])
def ci(ds, t=2.0):
    m = st.mean(ds); se = st.stdev(ds) / math.sqrt(len(ds))
    return m, m - t * se, m + t * se

by = collections.defaultdict(dict)
for r in rows:
    by[(r["workload"], int(r["seed"]))][r["policy"]] = r

def block(w):
    m = re.search(r"_n(\d+)_", w)
    return "8-node" if m and m.group(1) == "8" else "scale"

policies = ["fair_queue", "fair_coalesce", "quota_yield", "quota_yield_coalesce"]
print("instances", len(by), "policies", len({r['policy'] for r in rows}))
for blk in ("8-node", "scale"):
    keys = [k for k in by if block(k[0]) == blk and all(p in by[k] for p in policies)]
    print(f"\n=== {blk}: {len(keys)} instance ===")
    base = {k: f(by[k]["fair_queue"], "X_tilde") for k in keys}
    for p in policies[1:]:
        ds = [f(by[k][p], "X_tilde") - base[k] for k in keys]
        m, lo, hi = ci(ds)
        print(f"{p:24} mean={m:+.4f} CI95=[{lo:+.4f},{hi:+.4f}] "
              f"min={min(ds):+.4f} wins={sum(x>0 for x in ds)}/{len(ds)}")
    print("  paired both-sem / both-back:")
    for q in ("fair_coalesce", "quota_yield"):
        ds = [f(by[k]["quota_yield_coalesce"], "X_tilde") - f(by[k][q], "X_tilde") for k in keys]
        m, lo, hi = ci(ds)
        print(f"    both-{q:16} mean={m:+.4f} CI=[{lo:+.4f},{hi:+.4f}] "
              f"wins={sum(x>0 for x in ds)}/{len(ds)}")

allkeys = [k for k in by if all(p in by[k] for p in policies)]
print("\n=== A1/A4 trên 32 instance ===")
for p in ("quota_yield", "quota_yield_coalesce"):
    wins = sum(f(by[k][p], "X_tilde") > f(by[k]["fair_queue"], "X_tilde") for k in allkeys)
    print(f"{p:24} thang fair_queue {wins}/{len(allkeys)}")
viol = sum(len(by[k][p]["violations"]) > 0 and by[k][p]["violations"] != "0"
           for k in allkeys for p in policies)
print("rows with violations:", viol)
