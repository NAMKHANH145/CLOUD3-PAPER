#!/usr/bin/env python3
"""Summarise the unpublished v2 campaign (227 runs, 28 Dec) and the theta_Q pilot. Usage: python3 -I v2_and_pilot.py <results_jsa_2026_12> <analyze_hil_v3.py> <out.csv>"""
import csv, glob, importlib.util, os, re, statistics as st, sys
from collections import defaultdict
root, ana, out = sys.argv[1:4]
sp = importlib.util.spec_from_file_location("ana", ana); A = importlib.util.module_from_spec(sp); sp.loader.exec_module(A)
W = csv.writer(open(out, "w", newline=""))
def go(r): W.writerow(r); print(r)
def m(p, warm=60.0):
    R = [r for r in csv.DictReader(open(p))]; b = A.parse_run(p, warm); S = [r for r in R if float(r["t_s"]) >= warm]
    d = lambda k: float(S[-1][k]) - float(S[0][k]); b["viol"] = 100 * (d("q_rej") + d("q_late_exec")) / max(1, d("q_ans") + d("q_rej") + d("q_late_exec")); b["dur"] = float(R[-1]["t_s"])
    return b
go(["v2 campaign", "arm", "n", "X", "sd", "Qrej", "Qviol", "vs eff_aimd rel% (hybrid minus arm)", "ci95", "wins", "p_raw", "p_holm"])
tot = 0
for d in sorted(glob.glob(root + "/hil_v2_head/*")):
    fs = sorted(glob.glob(d + "/*.csv")); tot += len(fs); arms = defaultdict(dict)
    if os.path.basename(d) in ("pilot", "outage_recovery"): go([os.path.basename(d), "", len(fs)]); continue
    for f in fs:
        k = re.match(r"^(.*)-r(\d+)$", os.path.basename(f)[:-4]); arms[k[1]][int(k[2])] = m(f)
    T = {}
    if "eff_aimd" in arms:
        for a in arms:
            if a == "eff_aimd": continue
            s = sorted(set(arms[a]) & set(arms["eff_aimd"])); e = [arms["eff_aimd"][i]["x"] for i in s]; o = [arms[a][i]["x"] for i in s]
            rel = [100 * (x - y) / y for x, y in zip(e, o)]; T[a] = [st.fmean(rel), A.boot_ci(rel), sum(x > y for x, y in zip(e, o)), A.sign_flip_p([x - y for x, y in zip(e, o)])]
        for (a, t), h in zip(T.items(), A.holm([t[3] for t in T.values()])): t.append(h)
    for a, b in sorted(arms.items(), key=lambda z: -st.fmean(r["x"] for r in z[1].values())):
        R = list(b.values()); t = T.get(a)
        go([os.path.basename(d), a, len(R), round(st.fmean(r["x"] for r in R), 4), round(st.stdev(r["x"] for r in R), 4), round(st.fmean(r["qrej_pct"] for r in R), 2), round(st.fmean(r["viol"] for r in R), 2)] +
           ([round(t[0], 2), [round(v, 2) for v in t[1]], f"{t[2]}/{len(R)}", round(t[3], 4), round(t[4], 4)] if t else []))
go(["v2 total runs", tot]); go(["pilot run", "dur_s", "X", "Qrej", "Qviol", "mQ_med", "mQ_max"])
for f in sorted(glob.glob(root + "/hil_v3/pilot/*.csv")):
    b = m(f, 60.0); go([os.path.basename(f)[:-4], round(b["dur"]), round(b["x"], 4), round(b["qrej_pct"], 2), round(b["viol"], 2), round(b["mq_med"], 2), round(b["mq_max"], 2)])
