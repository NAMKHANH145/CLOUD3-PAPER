#!/usr/bin/env python3
"""Tóm tắt gate HIL cơ chế theo đúng GATE-M5MECH-PREREG.md."""
import csv, os, statistics as st, sys, collections

D = os.path.dirname(os.path.abspath(__file__))
path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(D, "results-m5mech.csv")
rows = [r for r in csv.DictReader(open(path)) if r["invalid"] == "0"]
if not rows:
    print("CHUA CO LOS HOP LE"); sys.exit(0)

def f(r, k): return float(r[k] or 0)

for cfg in ("L", "H"):
    print(f"\n=== {cfg} ===")
    by = collections.defaultdict(list)
    for r in rows:
        if r["cfg"] == cfg: by[r["policy"]].append(r)
    print(f"{'policy':9} {'n':>2} {'xtilde':>8} {'s_T':>8} {'s_E':>8} {'s_Q':>8} "
          f"{'rows':>9} {'qa':>5} {'ql':>5} {'late%':>6}")
    for p in ("fair", "backlog", "yield"):
        rs = by.get(p, [])
        if not rs: continue
        late = st.mean(f(r,'q_late')/(f(r,'q_answered')+f(r,'q_late')) if (f(r,'q_answered')+f(r,'q_late'))>0 else 0 for r in rs)
        print(f"{p:9} {len(rs):2d} {st.mean(f(r,'xtilde_gw') for r in rs):8.4f} "
              f"{st.mean(f(r,'s_T') for r in rs):8.4f} {st.mean(f(r,'s_E') for r in rs):8.4f} "
              f"{st.mean(f(r,'s_Q') for r in rs):8.4f} {st.mean(f(r,'rows') for r in rs):9.0f} "
              f"{st.mean(f(r,'q_answered') for r in rs):5.0f} {st.mean(f(r,'q_late') for r in rs):5.0f} "
              f"{100*late:6.2f}")
    rounds = sorted({r["round"] for r in by.get("fair", [])})
    for p in ("backlog", "yield"):
        d = []
        for rnd in rounds:
            a = [r for r in by.get("fair", []) if r["round"] == rnd]
            b = [r for r in by.get(p, []) if r["round"] == rnd]
            if a and b: d.append(f(b[0], "xtilde_gw") - f(a[0], "xtilde_gw"))
        if d:
            print(f"  paired {p}-fair: " + " ".join(f"{x:+.4f}" for x in d) +
                  f"  mean {st.mean(d):+.4f}  wins {sum(x>0 for x in d)}/{len(d)}")

print("\n=== tieu chi ===")
for cfg in ("L", "H"):
    sub = [r for r in rows if r["cfg"] == cfg]
    by = collections.defaultdict(list)
    for r in sub: by[r["policy"]].append(r)
    if not all(p in by for p in ("fair","backlog","yield")): continue
    m = {p: st.mean(f(r,"xtilde_gw") for r in by[p]) for p in ("fair","backlog","yield")}
    rowsf = st.mean(f(r,"rows") for r in by["fair"])
    rowsy = st.mean(f(r,"rows") for r in by["yield"])
    late = [f(r,'q_late')/(f(r,'q_answered')+f(r,'q_late'))
            for r in by["yield"] if (f(r,'q_answered')+f(r,'q_late'))>0]
    print(f"{cfg}: M1 yield>=fair and >=backlog -> {m['yield']>=m['fair'] and m['yield']>=m['backlog']} "
          f"(fair={m['fair']:.4f} backlog={m['backlog']:.4f} yield={m['yield']:.4f}); "
          f"M3 late<=10% -> {max(late)<=0.10 if late else 'no data'}; "
          f"M4 rows >=0.9*fair -> {rowsy>=0.9*rowsf} ({rowsy:.0f} vs {rowsf:.0f})")
