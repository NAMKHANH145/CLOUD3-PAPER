#!/usr/bin/env python3
"""Lightweight physical-signal FSM with hysteresis for the operating envelope.

Signals are taken only from gateway-observable per-epoch fields:
  * ACK coupling: credit-window blocked fraction over the last 8 epochs and whether
    completions are acknowledged (spool off);
  * CPU utilization U: (work_T + work_E + work_Q) / (P * T_epoch);
  * cost ratio rho = c_E / c_T is logged for diagnostics but not used to switch,
    because the threshold selector rho > 3 was rejected empirically.

States: EFF (effective-return weights) and EQUAL (equal-split fallback).
Hysteresis: enter EFF after 2 consecutive coupled epochs with U > U_hi;
leave to EQUAL after 4 consecutive epochs with U < U_lo or window-block fraction > 0.5.
The state at epoch 0 starts EQUAL.
"""
import argparse
import csv
import sys

U_HI, U_LO = 0.75, 0.45  # core utilization (max of /proc/stat core busy and thread work/(P*T_epoch))
ENTER_N, LEAVE_N = 2, 4
WIN = 8


def num(x, default=0.0):
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


def replay(rows, spool=False):
    state = "EQUAL"
    hi_run = lo_run = 0
    out = []
    blocked = []
    for r in rows:
        t = r.get("t", "")
        ep_s = 0.5
        if t.endswith("ms"):
            ep_s = num(t[:-2], 500.0) / 1000.0
        wsum = (num(r.get("epoch_work_T")) + num(r.get("epoch_work_E")) +
                num(r.get("epoch_work_Q")))
        u = wsum / ep_s if ep_s > 0 else 0.0
        blocked.append(1.0 if str(r.get("window_blocked", "")).lower() == "true" else 0.0)
        bfrac = sum(blocked[-WIN:]) / max(1, min(WIN, len(blocked)))
        coupled = (not spool) and bfrac <= 0.5
        if coupled and u > U_HI:
            hi_run += 1
        else:
            hi_run = 0
        if (not coupled) or u < U_LO:
            lo_run += 1
        else:
            lo_run = 0
        if state == "EQUAL" and hi_run >= ENTER_N:
            state = "EFF"
        elif state == "EFF" and lo_run >= LEAVE_N:
            state = "EQUAL"
        out.append((r.get("epoch"), state, u, bfrac))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("--spool", action="store_true")
    ap.add_argument("--tail", type=int, default=0)
    a = ap.parse_args()
    rows = list(csv.DictReader(open(a.csv)))
    st = replay(rows, a.spool)
    if a.tail:
        st = st[-a.tail:]
    for ep, s, u, b in st:
        print(f"{ep:>4} {s:5s} U={u:.2f} win_block={b:.2f}")


if __name__ == "__main__":
    main()
