#!/usr/bin/env python3
"""Blind test scoring: compare the hashed predictions with the run records.

The prediction file is hashed (sha256) and was committed before the first run, so the
comparison below is the first time the predictions and the outcomes meet in one process.

Usage: python3 validation/hil/b6_analyze.py
"""
import hashlib
import json
import os
import statistics as st
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = os.path.join(ROOT, "validation", "hil", "data")

NEUTRAL = 0.01  # pre-registered band, |delta| <= 1 % of fair counts as "no difference"


def load():
    with open(os.path.join(DATA, "b6-blind-predictions.json"), "rb") as fh:
        blob = fh.read()
    digest = hashlib.sha256(blob).hexdigest()
    committed = open(os.path.join(DATA, "b6-blind-predictions.sha256")).read().split()[0]
    pred = json.loads(blob)
    rows = [json.loads(l) for l in open(os.path.join(DATA, "b6-blind.jsonl")) if l.strip()]
    return pred, digest, committed, rows


def sign(x):
    if x > NEUTRAL:
        return "+"
    if x < -NEUTRAL:
        return "-"
    return "0"


def bootstrap_ci(vals, n_iter=2000, seed=7):
    import random
    rnd = random.Random(seed)
    n = len(vals)
    if n < 2:
        return (None, None)
    means = []
    for _ in range(n_iter):
        means.append(st.mean(rnd.choices(vals, k=n)))
    means.sort()
    return means[int(0.025 * n_iter)], means[int(0.975 * n_iter)]


def main():
    pred, digest, committed, rows = load()
    ok_hash = digest == committed
    print(f"predictions sha256 {digest} {'MATCHES' if ok_hash else 'DOES NOT MATCH'} the committed hash\n")

    by_cell = defaultdict(lambda: defaultdict(list))
    for r in rows:
        if "error" in r:
            continue
        by_cell[r["cell"]][r["arm"]].append(r["commits"])

    print("| cell | arms (n) | yield | fair | greedy | backlog | observed sign (yield-fair) | predicted | hit |")
    print("|---|---|---:|---:|---:|---:|---|---|---|")
    primary_hits = primary_total = 0
    rank_hits = rank_total = 0
    details = []
    for cell in sorted(pred["cells"]):
        p = pred["cells"][cell]
        arms = by_cell.get(cell, {})
        if "yield" not in arms or "fair" not in arms:
            print(f"| {cell} | not run | - | - | - | - | - | {p['sign']} | MISSING |")
            continue
        means = {a: st.mean(v) for a, v in arms.items()}
        ns = {a: len(v) for a, v in arms.items()}
        delta = (means["yield"] - means["fair"]) / means["fair"]
        observed = sign(delta)
        hit = observed == p["sign"]
        primary_total += 1
        primary_hits += hit
        order = sorted(means, key=means.get, reverse=True)   # 1 = best
        rank = order.index("yield") + 1
        rank_ok = abs(rank - p["rank"]) <= 1
        rank_total += 1
        rank_hits += rank_ok
        detail = {
            "cell": cell, "observed_sign": observed, "predicted_sign": p["sign"], "hit": hit,
            "delta": round(delta, 4), "observed_rank": rank, "predicted_rank": p["rank"],
            "rank_ok": rank_ok,
            "means": {a: round(v, 1) for a, v in means.items()},
            "n": ns,
            "ci": [round(x, 1) if x else None for x in
                   bootstrap_ci([y - f for y, f in zip(arms["yield"], arms["fair"])])],
        }
        details.append(detail)
        print(f"| {cell} | {', '.join(f'{a}({ns[a]})' for a in sorted(means))} | "
              f"{means['yield']:.0f} | {means['fair']:.0f} | {means.get('greedy', float('nan')):.0f} | "
              f"{means.get('backlog', float('nan')):.0f} | {observed} ({delta:+.1%}) | {p['sign']} | "
              f"{'yes' if hit else 'NO'} |")

    print(f"\n**Primary (predicted sign, >=3 of 4 required):** {primary_hits}/{primary_total}")
    print(f"**Secondary (predicted rank within +-1, >=3 of 4 required):** {rank_hits}/{rank_total}")

    verdict = ("PASS" if primary_hits >= 3 and rank_hits >= 3 else
               "PASS (primary only)" if primary_hits >= 3 else
               "PASS (secondary only)" if rank_hits >= 3 else "FAIL")
    print(f"**Gate 3 verdict:** {verdict}")
    if verdict == "FAIL":
        print("\nPer the pre-registration, the envelope is not predictive: Path B closes as a "
              "characterisation (Path A) with no claim that the rule is validated.")

    with open(os.path.join(DATA, "b6-blind-result.json"), "w") as fh:
        json.dump({"sha256": digest, "hash_ok": ok_hash, "primary": [primary_hits, primary_total],
                   "secondary": [rank_hits, rank_total], "verdict": verdict,
                   "cells": details}, fh, indent=1)
    print("\nwrote validation/hil/data/b6-blind-result.json")


if __name__ == "__main__":
    main()
