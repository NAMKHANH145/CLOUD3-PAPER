#!/usr/bin/env python3
"""Apply the pre-registered rule of docs/CANONICAL-TESTS.md appendix to e8-blind.jsonl.
Prediction (computed from the run's weights and measured stage rates/costs, never from the
outcome): balance  w_E/w_T >= rho * d_T/d_E,  headroom  w_T*F >= c_T*D.
Units are normalised: c_T = 1 per batch of T work, rho = c_E/c_T with c_E the measured
transform cost, d_k = lambda_k c_k with lambda the measured per-second rates, F = 1 core,
D = sum_k lambda_k c_k. Outcome: run is near-ceiling iff commits >= 93% of the session max."""
import json, statistics as st
from collections import defaultdict

rows=[json.loads(l) for l in open('validation/hil/data/e8-blind.jsonl') if l.strip()
      and 'batches' in json.loads(l)]
by=defaultdict(list)
for r in rows: by[r['arm']].append(r)
mx=max(r['batches'] for r in rows)
print(f"session max commits = {mx} (n={len(rows)} runs, {len(by)} vectors)")
print(f"{'vector':14} {'n':>2} {'commits':>7} {'sd':>5} {'near':>4} {'wE/wT':>6} {'rho':>5} "
      f"{'dT/dE':>6} {'bal':>3} {'head':>4} {'pred':>4} {'q_late%':>7}")
conf={'TP':0,'FP':0,'TN':0,'FN':0}
for arm,rs in sorted(by.items()):
    c=[r['batches'] for r in rs]; near=st.mean(c)>=0.93*mx
    wT=st.mean([r['w_T'] for r in rs]); wE=st.mean([r['w_E'] for r in rs])
    cE=st.mean([r['t_cost_ms'] for r in rs])/1000.0; cT=1.0
    rho=cE/cT
    lamT=st.mean([r['admitted_per_s'] for r in rs]); lamE=st.mean([r['egress_per_s'] for r in rs])
    dT=lamT*cT; dE=max(1e-9,lamE*cE)
    bal=(wE/wT) >= rho*(dT/dE) if wT>0 else False
    head=(wT*1.0) >= cT*(dT+dE)
    pred=bal and head
    ql=100*st.mean([r['q_late']/max(1,r['q_answered']+r['q_late']) for r in rs])
    print(f"{arm:14} {len(c):>2} {st.mean(c):>7.0f} {st.pstdev(c):>5.0f} {str(near):>4} "
          f"{wE/wT:>6.2f} {rho:>5.3f} {dT/dE:>6.2f} {str(bal):>3} {str(head):>4} {str(pred):>4} {ql:>7.1f}")
    conf[('TP' if near else 'FP') if pred else ('TN' if not near else 'FN')]+=1
print("\nConfusion (vector level): TP=%d FP=%d TN=%d FN=%d" % (conf['TP'],conf['FP'],conf['TN'],conf['FN']))
acc=(conf['TP']+conf['TN'])/max(1,len(by))
print(f"accuracy={acc:.2f}; precision={conf['TP']/max(1,conf['TP']+conf['FP']):.2f}; "
      f"recall={conf['TP']/max(1,conf['TP']+conf['FN']):.2f}")
