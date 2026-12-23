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

echo "=== RESUMING 3-ARM CONFIRMATION TO rep=12 (skipping completed runs) ==="
D2_REPS=12 D2_RESUME=1 bash "$ROOT/validation/hil/pilot_d2_day2_run.sh" || true

# Reset HomeServer fault injector cleanly
ssh -o ConnectTimeout=10 root@100.80.1.14 "python3 -c \"import urllib.request; req=urllib.request.Request('http://100.72.161.110:18081/internal/fault-reset?enabled=false&q=1.0', method='POST'); print(urllib.request.urlopen(req, timeout=10).read().decode())\"" || true

echo "=== VERIFYING 36 RECORDS (3 ARMS x 12 BLOCKS) ==="
wc -l "$OUT_JSONL"
echo "PHA2_3ARM_AIMD_DONE"
