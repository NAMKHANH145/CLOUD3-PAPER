#!/usr/bin/env python3
"""Envelope audit over the runs that already exist.

Two questions, both answered with numbers rather than prose:

  A. Per-epoch, on the *real* allocation the allocator produced after caps and floors
     (`f_T`, `f_E`, `f_Q` in the epoch CSV, not the raw weights), what do the two
     envelope legs read?

         balance  = (w_E / w_T) / (lambda_T / lambda_E)      satisfied when >= 1
         headroom = w_T - c_T * lambda_T                      satisfied when >= 0

     with lambda_T per batch admitted, lambda_E per batch egressed, c_T/c_E core-seconds
     per batch.  This is the B0 definition, using the allocated shares rather than the
     requested weights.

  B. Across cells, does "the rule wins" follow the envelope the paper states
     (acknowledgement in the loop *and* core saturated), or a weaker condition?
     The sign of `yield` minus each competitor is compared with both envelopes.

Usage:  python3 validation/hil/envelope_audit.py
Writes: validation/hil/data/envelope-audit.json  and a markdown table on stdout.
"""
import csv
import glob
import json
import os
import statistics as st

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = os.path.join(ROOT, "validation", "hil", "data")
OUT = os.path.join(DATA, "envelope-audit.json")

WARMUP = 3          # pre-registered warm-up discard, epochs
NEUTRAL_BAND = 0.01  # |delta| <= 1 % counts as "no difference"


def epoch_rows(path):
    try:
        with open(path) as fh:
            rows = list(csv.DictReader(fh))
    except (OSError, csv.Error):
        return []
    return rows[WARMUP:]


def num(row, key, default=0.0):
    try:
        v = row.get(key)
        return float(v) if v not in (None, "") else default
    except ValueError:
        return default


def allocation_stats(path):
    """Real allocation after caps/floors, per epoch."""
    rows = epoch_rows(path)
    if len(rows) < 5:
        return None
    epoch_s = 0.5
    adm = sum(num(r, "admitted") for r in rows)
    egr = sum(num(r, "egress_batches") for r in rows)
    if adm <= 0 or egr <= 0:
        return None
    wT = st.mean([num(r, "w_T") for r in rows])
    wE = st.mean([num(r, "w_E") for r in rows])
    fT = st.mean([num(r, "f_T") for r in rows])
    fE = st.mean([num(r, "f_E") for r in rows])
    fQ = st.mean([num(r, "f_Q") for r in rows])
    cT = num(rows[-1], "work_T") / adm           # core-s per admitted batch
    cE = num(rows[-1], "work_E") / egr           # core-s per egressed batch
    lamT = adm / (len(rows) * epoch_s)           # batches/s
    lamE = egr / (len(rows) * epoch_s)
    dT, dE = lamT * cT, lamE * cE                # cores of demand
    served_T = min(fT, dT) / dT if dT else 1.0
    served_E = min(fE, dE) / dE if dE else 1.0
    balance = (wE / wT) / (lamT / lamE) if wT and lamT and lamE else None
    headroom = fT - cT * lamT
    return {
        "epochs": len(rows),
        "w_T": round(wT, 4), "w_E": round(wE, 4),
        "f_T": round(fT, 4), "f_E": round(fE, 4), "f_Q": round(fQ, 4),
        "cT_ms": round(cT * 1e3, 3), "cE_ms": round(cE * 1e3, 3),
        "rho": round(cE / cT, 2) if cT else None,
        "lamT": round(lamT, 1), "lamE": round(lamE, 1),
        "dT": round(dT, 3), "dE": round(dE, 3),
        "served_T": round(served_T, 3), "served_E": round(served_E, 3),
        "balance": round(balance, 3) if balance is not None else None,
        "headroom": round(headroom, 4),
        "wants_E": wE > wT,
    }


# ---------------------------------------------------------------- A. per-epoch

def audit_allocation():
    cells = {
        "B2/C-HIGH (spool)": "/tmp/b2-C-HIGH-*-r*.csv",
        "B2/C-VLOW (spool)": "/tmp/b2-C-VLOW-*-r*.csv",
    }
    out = {}
    for cell, pat in cells.items():
        per_arm = {}
        for path in sorted(glob.glob(pat)):
            base = os.path.basename(path)[len("b2-"):-len(".csv")]
            parts = base.split("-")          # C-HIGH-adaptive-r1 -> parts[2]
            arm = parts[2] if len(parts) >= 3 else "?"
            s = allocation_stats(path)
            if s:
                per_arm.setdefault(arm, []).append(s)
        if not per_arm:
            continue
        summary = {}
        for arm, rows in per_arm.items():
            balances = [r["balance"] for r in rows if r["balance"] is not None]
            summary[arm] = {
                "n": len(rows),
                "balance_median": round(st.median(balances), 2) if balances else None,
                "balance_ge_1": sum(1 for b in balances if b >= 1) / len(balances) if balances else None,
                "headroom_median": round(st.median([r["headroom"] for r in rows]), 4),
                "f_T_median": round(st.median([r["f_T"] for r in rows]), 3),
                "f_E_median": round(st.median([r["f_E"] for r in rows]), 3),
                "served_T_median": round(st.median([r["served_T"] for r in rows]), 3),
                "served_E_median": round(st.median([r["served_E"] for r in rows]), 3),
                "rho_median": round(st.median([r["rho"] for r in rows if r["rho"]]), 2),
            }
        out[cell] = summary
    return out


# ------------------------------------------------------------- B. across cells

CELLS = [
    # name, file, metric, ack_in_loop, spool, real-work?, notes
    ("E5 rho-sweep (8192/batch, gzip1)", "e5-rho-real.jsonl", "batches", True, False, True,
     "low load, core 8-9 %"),
    ("E4 real gzip (ack in loop)", "e4-real-egress.jsonl", "batches", True, False, True,
     "core 60-72 %"),
    ("A4 CPU-bound synthetic (-epasses)", "a4-cpu-bound.jsonl", "batches", True, False, False,
     "synthetic cost: audit only, not confirmatory"),
    ("E6 spool CPU-bound (real gzip)", "e6-spool-cpubound.jsonl", "batches", False, True, True,
     "ack off critical path, core 68-86 %"),
    ("B2 C-HIGH (spool, 256/batch)", "b2-crossing.jsonl:c=0", "commits", False, True, True,
     "rho 3.8-9.5, core 0.61-0.67"),
    ("B2 C-VLOW (spool, 4096/batch)", "b2-crossing.jsonl:c=1", "commits", False, True, True,
     "rho ~1.2, offered-bound"),
    ("B2-ACK w512 (ack in loop)", "b2ack.jsonl:w=512", "commits", True, False, True,
     "credit window binds, core 0.56-0.73"),
    ("B2-ACK w64 (ack in loop)", "b2ack-w64-recovered.jsonl", "commits", True, False, True,
     "credit window binds hard, core 0.33-0.39 (rows recovered from the pilot log)"),
]


def load_cell(spec):
    fname, sel = (spec.split(":", 1) + [""])[:2]
    path = os.path.join(DATA, fname)
    if not os.path.exists(path):
        return []
    rows = [json.loads(l) for l in open(path) if l.strip()]
    if sel.startswith("c="):
        want = ["C-HIGH", "C-VLOW"][int(sel[2:])]
        rows = [r for r in rows if r.get("cell") == want]
    elif sel.startswith("w="):
        rows = [r for r in rows if r.get("inflight_max") == int(sel[2:])]
    return [r for r in rows if "error" not in r]


def metric_of(row, metric):
    for key in (metric, "commits", "batches"):
        if key in row and row[key] is not None:
            return float(row[key])
    return None


def cell_table():
    table = []
    for name, spec, metric, ack, spool, real, note in CELLS:
        rows = load_cell(spec)
        if not rows:
            continue
        by_arm = {}
        for r in rows:
            v = metric_of(r, metric)
            if v is None:
                continue
            by_arm.setdefault(r.get("arm", r.get("mechanism", "?")), []).append(v)
        if "yield" not in by_arm or "fair" not in by_arm:
            continue
        means = {a: st.mean(v) for a, v in by_arm.items()}
        counts = {a: len(v) for a, v in by_arm.items()}
        core = None
        for r in rows:
            for key in ("cpu_core", "pcpu_mid", "cpu"):
                if key in r and r[key] not in (None, ""):
                    try:
                        v = float(r[key])
                    except ValueError:
                        continue
                    core = v / 100.0 if v > 1.5 else v
                    break
            if core is not None:
                break
        rho = None
        for r in rows:
            if r.get("rho") not in (None, ""):
                rho = float(r["rho"])
                break
        rank = sorted(means, key=means.get).index("yield") + 1
        table.append({
            "cell": name, "ack_in_loop": ack, "spool": spool, "real_work": real,
            "core": round(core, 2) if core is not None else None, "rho": rho,
            "means": {a: round(v, 1) for a, v in sorted(means.items(), key=lambda kv: -kv[1])},
            "n": counts, "yield_rank": rank, "yield_is_best": rank == 1, "note": note,
        })
    return table


def sign(x):
    if x > NEUTRAL_BAND:
        return "+"
    if x < -NEUTRAL_BAND:
        return "-"
    return "0"


def score_envelopes(table):
    """Two candidate envelopes, both predicting the sign of (yield - competitor)."""
    envelopes = {
        "paper (ack in loop AND core >= 0.80)": lambda c: c["ack_in_loop"] and (c["core"] or 0) >= 0.80,
        "weaker (ack in loop only)":            lambda c: c["ack_in_loop"],
        "core-only (core >= 0.80)":             lambda c: (c["core"] or 0) >= 0.80,
    }
    competitors = ("fair",)          # the envelope's own claim is about equal split
    results = {}
    for env_name, pred in envelopes.items():
        hits = total = 0
        detail = []
        for c in table:
            if "yield" not in c["means"] or "fair" not in c["means"]:
                continue
            wants_gain = pred(c)
            for comp in competitors:
                if comp not in c["means"]:
                    continue
                delta = (c["means"]["yield"] - c["means"][comp]) / c["means"][comp]
                observed = sign(delta)
                if observed == "0":
                    continue
                predicted = "+" if wants_gain else "-"
                total += 1
                ok = predicted == observed
                hits += ok
                detail.append({"cell": c["cell"], "vs": comp, "delta": round(delta, 4),
                               "observed": observed, "predicted": predicted, "ok": ok})
        results[env_name] = {"hits": hits, "total": total,
                             "accuracy": round(hits / total, 3) if total else None,
                             "detail": detail}
    return results


def main():
    alloc = audit_allocation()
    table = cell_table()
    scores = score_envelopes(table)
    payload = {"allocation": alloc, "cells": table, "envelope_scores": scores}

    print("## A. Real allocation after caps/floors (median per arm)\n")
    for cell, arms in alloc.items():
        print(f"### {cell}")
        print("| arm | n | f_T | f_E | balance | balance>=1 | headroom | served_T | served_E | rho |")
        print("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
        for arm in sorted(arms):
            a = arms[arm]
            print(f"| {arm} | {a['n']} | {a['f_T_median']} | {a['f_E_median']} | "
                  f"{a['balance_median']} | {a['balance_ge_1']} | {a['headroom_median']} | "
                  f"{a['served_T_median']} | {a['served_E_median']} | {a['rho_median']} |")
        print()

    print("## B. Cells and observed winners (mean over runs)\n")
    print("| cell | ack in loop | core | rho | yield vs fair | yield rank | winner |")
    print("|---|---|---:|---:|---:|---:|---|")
    for c in table:
        yf = (c["means"]["yield"] - c["means"]["fair"]) / c["means"]["fair"] if "fair" in c["means"] else None
        top = max(c["means"], key=c["means"].get)
        print(f"| {c['cell']} | {c['ack_in_loop']} | {c['core']} | {c['rho']} | "
              f"{yf:+.1%} | {c['yield_rank']}/{len(c['means'])} | {top} |")
    print()

    print("## C. Which envelope predicts the sign of (yield - competitor)\n")
    for env, s in scores.items():
        print(f"* **{env}**: {s['hits']}/{s['total']} signs correct ({s['accuracy']})")
        for d in s['detail']:
            if not d['ok']:
                print(f"    - misses {d['cell']} vs {d['vs']}: observed {d['observed']} "
                      f"({d['delta']:+.1%}), predicted {d['predicted']}")
    print()
    with open(OUT, "w") as fh:
        json.dump(payload, fh, indent=1)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
