#!/bin/bash
set -euo pipefail

ROOT="/home/namkhanh/VirtualBox VMs/CLOUD-3"
OUT_DIR="$ROOT/validation/hil/data/confirm_pha2"
OUT_JSONL="$OUT_DIR/d2-pha2-3arm-aimd-c1.jsonl"
EPOCH_DIR="$OUT_DIR/epochs-3arm-aimd"
mkdir -p "$EPOCH_DIR"

export D2_ARMS="yield equal_cb_fixed aimd_static"
export D2_CCPU=1
export D2_Q_DEG=0.40
export D2_RUN_SEC=300
export D2_WARMUP_EPOCHS=120
export D2_SKIP_BATSIM=1
export D2_OUT_JSONL="$OUT_JSONL"
export D2_EPOCH_DIR="$EPOCH_DIR"

echo "=== PHASE A STEP 1: SANITY CHECK rep=1 (3 arms x 300s) ==="
D2_REPS=1 D2_RESUME=0 bash "$ROOT/validation/hil/pilot_d2_day2_run.sh" || true

python3 - <<'PY'
import csv, json, os, sys

out_jsonl = "/home/namkhanh/VirtualBox VMs/CLOUD-3/validation/hil/data/confirm_pha2/d2-pha2-3arm-aimd-c1.jsonl"
epoch_dir = "/home/namkhanh/VirtualBox VMs/CLOUD-3/validation/hil/data/confirm_pha2/epochs-3arm-aimd"
recs = {}
with open(out_jsonl) as f:
    for line in f:
        if line.strip():
            o = json.loads(line)
            if o.get("rep") == 1:
                recs[o["arm"]] = o

expected = ("yield", "equal_cb_fixed", "aimd_static")
ok = True
print("=== REP=1 SANITY CHECK RESULTS ===")
for arm in expected:
    if arm not in recs:
        print(f"[FAIL] Missing arm={arm} in rep=1")
        ok = False
        continue
    o = recs[arm]
    q_tot = o["q_ans"] + o["q_rej"]
    q_rej_pct = o["q_rej"] / q_tot * 100.0 if q_tot else 0.0
    print(f"  {arm:16s} | X={o['xtilde']:.4f} | s=({o['s_T']:.3f},{o['s_E1']:.3f},{o['s_E2']:.3f},{o['s_Q']:.3f}) "
          f"| om=({o['omega_e1']:.3f},{o['omega_e2']:.3f}) | Qrej={q_rej_pct:.2f}% | p99={o['q_p99_ms']:.1f}ms "
          f"| wq_err={o['max_wq_err']:.4f} | drops={o['t_drops']}")
    if o["max_wq_err"] >= 0.05:
        print(f"[FAIL] {arm} max_wq_err={o['max_wq_err']:.4f} >= 0.05")
        ok = False
    if o["t_drops"] != 0:
        print(f"[FAIL] {arm} t_drops={o['t_drops']} != 0")
        ok = False

# Check equal_cb_fixed HALF_OPEN recovery across 60s windows
cb_csv = os.path.join(epoch_dir, "equal_cb_fixed-r1.csv")
if os.path.exists(cb_csv):
    rows = list(csv.DictReader(open(cb_csv)))
    for a, b, healthy in [(60, 120, "e1_ack"), (120, 180, "e2_ack"), (180, 240, "e1_ack"), (240, 300, "e2_ack")]:
        sub = [r for r in rows if a <= float(r["t_s"]) < b]
        if sub:
            d = int(float(sub[-1][healthy])) - int(float(sub[0][healthy]))
            print(f"  equal_cb_fixed recovery [{a},{b})s {healthy}: +{d}")
            if d < 100:
                print(f"[FAIL] equal_cb_fixed possible HALF_OPEN deadlock in [{a},{b})s: +{d}")
                ok = False

if not ok:
    print("SANITY_FAIL")
    sys.exit(1)
print("SANITY_PASS")
PY

echo "=== PHASE A STEP 2: FULL CONFIRMATION rep=2..12 (3 arms x 11 blocks) ==="
D2_REPS=12 D2_RESUME=1 bash "$ROOT/validation/hil/pilot_d2_day2_run.sh" || true

# Reset HomeServer fault injector cleanly
ssh -o ConnectTimeout=10 root@100.80.1.14 "python3 -c \"import urllib.request; req=urllib.request.Request('http://100.72.161.110:18081/internal/fault-reset?enabled=false&q=1.0', method='POST'); print(urllib.request.urlopen(req, timeout=10).read().decode())\"" || true

echo "=== VERIFYING 36 RECORDS (3 ARMS x 12 BLOCKS) ==="
wc -l "$OUT_JSONL"
echo "PHA2_3ARM_AIMD_DONE"
