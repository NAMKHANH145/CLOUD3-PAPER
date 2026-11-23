#!/usr/bin/env python3
"""Analyse the 5-run Jetson cost logs into c_f/c_m, s_f/s_m and tails."""
import csv, re, statistics as st
from pathlib import Path

p = Path(__file__).parent
rounds = {}

def pct(xs, q):
    xs = sorted(xs)
    if not xs: return float('nan')
    i = (len(xs)-1) * q
    lo, hi = int(i), min(int(i)+1, len(xs)-1)
    return xs[lo] + (xs[hi]-xs[lo]) * (i-lo)

# c_f / c_m: regress cpu_us_per_batch = c_f + B*c_m, one fit per round, plus pooled
def fit(pts):
    n = len(pts); sx = sum(b for b,_ in pts); sy = sum(y for _,y in pts)
    sxx = sum(b*b for b,_ in pts); sxy = sum(b*y for b,y in pts)
    cm = (n*sxy - sx*sy) / (n*sxx - sx*sx)
    cf = (sy - cm*sx) / n
    return cf, cm

text = (p/'cost.csv').read_text()
blocks = re.split(r'=== round (\d+) ', text)[1:]
cf_cm = []
pooled = []
for i in range(0, len(blocks), 2):
    rnd = int(blocks[i]); body = blocks[i+1]
    rows = [l for l in body.splitlines() if l.startswith('cpu,')]
    pts = [(int(r.split(',')[1]), float(r.split(',')[5])) for r in rows]
    pooled += pts
    cf, cm = fit(pts)
    cf_cm.append((cf, cm))
    print(f'round {rnd}: c_f={cf:.2f} us  c_m={cm:.3f} us  beta=1 direct={pts[0][1]:.2f} us')

cf, cm = fit(pooled)
print(f'\nPOOLED c_f={cf:.2f} us  c_m={cm:.3f} us')
print(f'c_f  mean={st.mean(x for x,_ in cf_cm):.2f} p50={pct([x for x,_ in cf_cm],.5):.2f} p95={pct([x for x,_ in cf_cm],.95):.2f} us')
print(f'c_m  mean={st.mean(y for _,y in cf_cm):.3f} p50={pct([y for _,y in cf_cm],.5):.3f} p95={pct([y for _,y in cf_cm],.95):.3f} us')
print(f'amplification beta=1->100 (pooled fit) = {(cf+100*cm)/(cf+cm):.2f}x')
print(f'direct measured beta=1 vs beta=100 ratio = {1271.43/((126.351+126.885+127.018+128.085+130.220)/5):.2f}x')

# writer
ftext = (p/'fsync.csv').read_text()
fblocks = re.split(r'=== fsync round (\d+) ', ftext)[1:]
sf_sm = []
p99_50 = []
p99_all = {}
for i in range(0, len(fblocks), 2):
    rnd = int(fblocks[i]); body = fblocks[i+1]
    rows = [l for l in body.splitlines() if l.startswith('fsync,')]
    m = fitter = None
    pts = []
    for r in rows:
        c = r.split(',')
        b = int(c[2]); p99 = float(c[6]); mean = float(c[7])
        pts.append((b, mean))
        p99_all.setdefault(b, []).append(p99)
        if b == 50: p99_50.append(p99)
    sf, sm = fit(pts)
    sf_sm.append((sf, sm))
    print(f'fsync round {rnd}: s_f={sf:.3f} ms  s_m={sm*1000:.2f} us  p99(B=50)={[x for x in [] ] if False else ""}')

sfm = st.mean(x for x,_ in sf_sm); smm = st.mean(y for _,y in sf_sm)
print(f'\nWRITER s_f mean={sfm:.3f} ms  s_m mean={smm*1000:.2f} us')
print(f'X_writer (T_epoch=1s) = {(1-sfm/1000)/(smm/1000):.0f} samples/s')
print(f'p99(B=50): mean={st.mean(p99_50):.2f} p50={pct(p99_50,.5):.2f} p95={pct(p99_50,.95):.2f} max={max(p99_50):.2f} ms')
for b, xs in sorted(p99_all.items()):
    print(f'  B={b:3d}: p99 p50={pct(xs,.5):.2f} p95={pct(xs,.95):.2f} max={max(xs):.2f} ms')
