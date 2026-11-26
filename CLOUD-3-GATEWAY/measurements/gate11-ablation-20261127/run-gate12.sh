#!/usr/bin/env bash
# Gate 12: 4 nhánh ablation trên toàn bộ 11 trace ESP32 thật. Prereg trước khi chạy.
set -eu
DIR="/home/namkhanh/VirtualBox VMs/CLOUD-3/CLOUD-3-GATEWAY"
OUT="$DIR/measurements/gate11-ablation-20261127"
BIN=/tmp/opencode/eval-new
cd "$DIR/src"
for spec in "esp32-trace-20261126 calibration" "esp32-trace-20261126 holdout" \
            "esp32-trace-20261126-corpus2 holdout2" "esp32-trace-20261126-corpus3 holdout3"; do
  set -- $spec
  d="$DIR/measurements/$1"; s="$2"
  "$BIN" -mode trace -trace-dir "$d" -split "$s" -nodes 8 -seed 7 -wmin 0.02 \
    -out "$OUT/gate12-$s.csv"
done
echo "DONE gate12"
