#!/usr/bin/env python3
"""Toy model of the query admission rule in d2.go (budget = 20 x estimated cost, no slack). Not a fit to data."""
import random
for cv in (0.0, 0.02, 0.05, 0.10):
    for slack in (0, 0.5, 1.0):
        rng = random.Random(1); qc = 8.22; rej = tot = 0
        for _ in range(20000):
            B = (20 + slack) * qc
            for _ in range(20):
                tot += 1
                if B < qc: rej += 1; continue
                d = rng.gauss(8.22, 8.22 * cv); B -= d; qc = .85 * qc + .15 * d
        print(f"cost CV={cv:.2f} slack={slack} query-costs -> rejection {100*rej/tot:.2f}%")
