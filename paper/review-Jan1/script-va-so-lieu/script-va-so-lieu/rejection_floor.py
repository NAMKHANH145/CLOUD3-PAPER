#!/usr/bin/env python3
"""Where do the residual query rejections of ESLA fall? Usage: python3 -I rejection_floor.py <runs root> <out.csv>
Rows are logged at the end of an epoch, after the counters were snapshotted and the new quota set, so the
counters of row i+1 minus row i cover the time governed by the quota logged in row i."""
import csv, glob, os, statistics as st, sys
root, out = sys.argv[1:3]
CASES = [("hil1_n10", "esla", 40), ("hil2b_n8", "esla", 25), ("hil3a_ed25519_n8", "esla", 40), ("hil7_c2_n12", "esla", 40), ("hil8b_n8", "esla", 40),
         ("hil5_netem_n8", "esla", 40), ("hil6_esp32_n8", "esla", 40), ("hil4_dead_n8", "esla", 40), ("hil3b_ecdsa_n8", "esla", 40), ("hil_qshift_n8", "esla", 72), ("storage_iso_n3", "esla-sd", 40), ("storage_iso_n3", "esla-tmpfs", 40)]
W = csv.writer(open(out, "w", newline=""))
hdr = ["campaign", "arm", "Qrej_pct", "epochs_with_rej_pct", "exactly_one_pct_of_those", "rej_in_full_grant_epochs_pct", "full_grant_epochs_pct",
       "Qrej_full_grant_pct", "Qrej_short_grant_pct", "rej_in_or_next_to_dt600_pct", "dt600_epochs_pct", "median_quota_over_demand", "epochs_mq_gt_half_cap_pct","Qrej_excl_dt600_pct"]
W.writerow(hdr); print(hdr)
for camp, arm, qps in CASES:
    E = []
    for f in sorted(glob.glob(f"{root}/{camp}/{arm}-r*.csv")):
        R = [r for r in csv.DictReader(open(f)) if float(r["t_s"]) >= 60]
        cq = None
        for i in range(1, len(R) - 1):
            a, b, c = R[i], R[i + 1], R[i - 1]
            n = int(b["q_ans"]) + int(b["q_late_exec"]) - int(a["q_ans"]) - int(a["q_late_exec"]); j = int(b["q_rej"]) - int(a["q_rej"])
            ne = int(a["q_ans"]) + int(a["q_late_exec"]) - int(c["q_ans"]) - int(c["q_late_exec"])
            if ne > 0:   # running estimate of c_Q from thread-CPU work and executed count (same EWMA order as the gateway)
                x = float(a["work_Q"]) / ne; cq = x if cq is None else .5 * cq + .5 * x
            if cq is None: continue
            dem = qps * .5 * cq
            E.append((n, j, float(a["quota_Q"]) / dem, max(float(a["dt_ms"]), float(b["dt_ms"]), float(c["dt_ms"])), float(a["sla_q_mult"])))
    J = sum(e[1] for e in E); N = sum(e[0] + e[1] for e in E); wj = [e for e in E if e[1] > 0]
    full = [e for e in E if e[2] >= .97]; short = [e for e in E if e[2] < .97]; lng = [e for e in E if e[3] > 600]; sh=[e for e in E if e[3]<=600]
    q = lambda S: 100 * sum(e[1] for e in S) / max(1, sum(e[0] + e[1] for e in S))
    row = [camp, arm, q(E), 100 * len(wj) / len(E), 100 * sum(e[1] == 1 for e in wj) / len(wj), 100 * sum(e[1] for e in full) / J, 100 * len(full) / len(E), q(full), q(short),
           100 * sum(e[1] for e in lng) / J, 100 * len(lng) / len(E), st.median(e[2] for e in E), 100 * sum(e[4] > 6 for e in E) / len(E), q(sh)]
    row = [round(x, 2) if isinstance(x, float) else x for x in row]; W.writerow(row); print(row)
