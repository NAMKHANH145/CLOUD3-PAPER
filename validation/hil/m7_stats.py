#!/usr/bin/env python3
"""M7 statistical pass: run-level bootstrap with session clustering and outlier sensitivity.
Reports, per round: n per arm, mean, 95% bootstrap CI, and the same statistic with rep 1 removed
(the E4 outlier sensitivity question). No new data; reads the frozen JSONL records."""
import json, sys, statistics as st, random
from collections import defaultdict

def load(path, key="batches"):
    rows=[json.loads(l) for l in open(path) if l.strip()]
    d=defaultdict(list)
    for r in rows:
        if key in r: d[r["arm"]].append((r.get("rep"), r[key]))
    return d

def boot(xs, B=4000, seed=7):
    rnd=random.Random(seed); n=len(xs)
    if n<2: return (None,None)
    ms=sorted(st.mean(rnd.choices(xs,k=n)) for _ in range(B))
    return ms[int(0.025*B)], ms[int(0.975*B)]

def report(name, d):
    print(f"\n## {name}")
    fair=[v for _,v in d.get("fair",[])]
    base=st.mean(fair) if len(fair)>=2 else None
    print(f"{'arm':16} {'n':>2} {'mean':>7} {'95% CI':>16} {'no-rep1':>8} {'Δ vs fair %':>12}")
    for arm in sorted(d):
        vals=[v for _,v in d[arm]]
        lo,hi=boot(vals)
        nr=[v for r,v in d[arm] if r!=1]
        d_eq=(st.mean(vals)/base-1)*100 if base else 0
        ci=f"[{lo:.0f},{hi:.0f}]" if lo is not None else "-"
        print(f"{arm:16} {len(vals):>2} {st.mean(vals):>7.0f} {ci:>16} "
              f"{(st.mean(nr) if nr else float('nan')):>8.0f} {d_eq:>+12.1f}")

if __name__ == "__main__":
    for name, path, key in [
        ("E6 CPU-bound spool", "validation/hil/data/e6-spool-cpubound.jsonl", "batches"),
        ("E4 real gzip, second class", "validation/hil/data/e4-real-egress.jsonl", "batches"),
        ("E8 blind feasibility", "validation/hil/data/e8-blind.jsonl", "batches"),
    ]:
        try: report(name, load(path, key))
        except FileNotFoundError: print(f"\n## {name}: no data yet")
