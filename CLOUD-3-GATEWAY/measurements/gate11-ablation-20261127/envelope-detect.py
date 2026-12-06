#!/usr/bin/env python3
# Retrospective audit of the D1 envelope rule. Reads existing CSVs only.
import csv, glob, collections, os
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
G = os.path.join(ROOT, 'CLOUD-3-GATEWAY', 'measurements')

def add(rows, f):
    g = collections.defaultdict(dict)
    for r in csv.DictReader(open(f)):
        if r['seed'] == '7':
            g[r['workload']][r['policy']] = r
    for w, p in g.items():
        if not all(k in p for k in ('fair_queue', 'fair_coalesce', 'quota_yield_coalesce')):
            continue
        d = float(p['quota_yield_coalesce']['X_tilde']) - float(p['fair_queue']['X_tilde'])
        st = float(p['fair_coalesce']['s_T'])
        nd = int(p['fair_coalesce']['node_dropped'])
        rows.append((os.path.basename(f), w, d, st, nd))

rows = []
for f in glob.glob(os.path.join(G, 'coalesce-multiseed-20261126', 'gate10-*.csv')):
    add(rows, f)
for f in glob.glob(os.path.join(G, 'gate11-ablation-20261127', 'gate1[12]-*.csv')):
    add(rows, f)

tp = fp = fn = tn = 0
avoided = 0.0
for _, _, d, st, nd in rows:
    decline = (st == 0.0 and nd > 0)
    if decline and d <= 0: tp += 1; avoided += -d
    elif decline: fp += 1
    elif d > 0: tn += 1
    else: fn += 1
print('n=%d  TP=%d FP=%d FN=%d TN=%d  accuracy=%.3f  avoided_loss=%.5f'
      % (len(rows), tp, fp, fn, tn, (tp + tn) / len(rows), avoided))
neg = [(w, round(d, 4)) for _, w, d, _, _ in rows if d <= 0]
print('negatives:', len(neg), neg)