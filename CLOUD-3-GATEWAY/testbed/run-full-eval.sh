#!/usr/bin/env bash
# One-command M1 evaluation: all policies × all workloads, load-to-limit sweep,
# and per-policy breaking points. Synthetic simulator only — NOT field evidence.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="${1:-$ROOT/measurements/m5-full-$(date +%Y%m%d-%H%M%S)}"
mkdir -p "$OUT"
export PATH="${HOME}/sdk/go1.27.4/bin:${PATH}"
cd "$ROOT/src"
go build ./...
go run ./cmd/eval -mode suite   -seed 7 -out "$OUT/suite-seed7.csv"
go run ./cmd/eval -mode suite   -seed 1 -out "$OUT/suite-seed1.csv"
go run ./cmd/eval -mode limit   -seed 7 -out "$OUT/limit-seed7.csv"
go run ./cmd/eval -mode ceilings -seed 7 -out "$OUT/ceilings-seed7.csv"

python3 - "$OUT" <<'PY'
import csv, sys, os
out=sys.argv[1]
def load(name):
    return list(csv.DictReader(open(os.path.join(out,name))))

suite=load('suite-seed7.csv')
print('=== SUITE 13 policies x 4 workloads (X_tilde, node drops) ===')
print(f"{'workload':20s} {'policy':18s} {'Xt':>7s} {'drop':>7s}")
for r in suite:
    print(f"{r['workload']:20s} {r['policy']:18s} {float(r['X_tilde']):7.3f} {int(r['node_dropped']):7d}")

ceil=load('ceilings-seed7.csv')
print('\n=== BREAKING POINTS (samples/s/node) ===')
print(f"{'policy':18s} {'no_drop':>8s} {'Xt>=.95':>8s} {'ontime>=.95':>11s} {'Xt@12k':>7s}")
for r in ceil:
    print(f"{r['policy']:18s} {r['zero_drop_max_rate']:>8s} {r['xtilde95_max_rate']:>8s} {r['ontime95_max_rate']:>11s} {float(r['xtilde_at_last_rate']):7.3f}")

print('\nArtifacts:', out)
PY
