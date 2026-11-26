#!/usr/bin/env python3
"""Summarise results.csv for the M5 gate. Reads only the pre-registered columns."""
import csv, statistics as st, sys, collections

path = sys.argv[1] if len(sys.argv) > 1 else "results.csv"
rows = list(csv.DictReader(open(path)))
if not rows:
    print("no rows"); sys.exit(1)

def f(r, k):
    return float(r[k])

for cfg in ("L", "H"):
    print(f"\n=== cfg {cfg} ===")
    by = collections.defaultdict(list)
    for r in rows:
        if r["cfg"] == cfg:
            by[r["policy"]].append(r)
    print(f"{'policy':10} {'n':>2} {'mean':>9} {'median':>9} {'min':>7} {'max':>7} "
          f"{'ids':>6} {'committed':>9} {'ingested':>8} {'pend':>7} {'coal':>5} {'cpu/batch':>10}")
    for p in ("fair", "backlog", "semantic", "both"):
        rs = by.get(p, [])
        if not rs:
            continue
        v = [f(r, "committed_samples_backend") for r in rs]
        print(f"{p:10} {len(rs):2d} {st.mean(v):9.1f} {st.median(v):9.1f} "
              f"{min(v):7.0f} {max(v):7.0f} "
              f"{st.mean([f(r,'distinct_ids') for r in rs]):6.1f} "
              f"{st.mean([f(r,'committed_batches') for r in rs]):9.1f} "
              f"{st.mean([f(r,'ingested') for r in rs]):8.1f} "
              f"{st.mean([f(r,'pending_end') for r in rs]):7.1f} "
              f"{sum(int(f(r,'coalesced')) for r in rs):5d} "
              f"{st.mean([f(r,'cpu_per_committed_batch') for r in rs]):10.6f}")

    rounds = sorted({r["round"] for r in rows if r["cfg"] == cfg})
    print("  paired per round (committed_samples_backend):")
    for p in ("backlog", "semantic", "both"):
        d = []
        for rnd in rounds:
            b = [r for r in by.get("fair", []) if r["round"] == rnd]
            q = [r for r in by.get(p, []) if r["round"] == rnd]
            if b and q:
                d.append(f(q[0], "committed_samples_backend") - f(b[0], "committed_samples_backend"))
        if d:
            wins = sum(1 for x in d if x > 0)
            print(f"    {p:9} - fair: " + " ".join(f"{x:+8.0f}" for x in d) +
                  f"   mean {st.mean(d):+8.1f}  wins {wins}/{len(d)}")

print("\n=== W1 (data path) ===")
bad = 0
for r in rows:
    n = f(r, "committed_samples_backend"); ids = f(r, "distinct_ids")
    nb = f(r, "bad_batches"); cb = f(r, "committed_batches")
    sens = set(r["sensors"].split())
    ok = (n == 40 * ids) and nb == 0 and ids >= cb and len(sens) == 3 and r["invalid"] == "0"
    if not ok:
        bad += 1
        print(f"  FAIL {r['cfg']}/{r['policy']}/r{r['round']}: rows={n:.0f} ids={ids:.0f} "
              f"40*ids={40*ids:.0f} bad={nb:.0f} committed={cb:.0f} sensors={sorted(sens)} invalid={r['invalid']}")
print(f"  {len(rows)-bad}/{len(rows)} rows satisfy W1; failures listed above")
