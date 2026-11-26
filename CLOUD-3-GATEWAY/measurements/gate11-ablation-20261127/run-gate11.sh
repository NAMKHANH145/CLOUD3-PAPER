#!/usr/bin/env bash
# Chạy gate 11 sau khi M5 kết thúc (tránh nhiễu CPU vào throughput phần cứng).
# Prereg: GATE11-PREREG.md — viết trước khi chạy; không đổi flags/lưới.
set -eu
DIR="/home/namkhanh/VirtualBox VMs/CLOUD-3/CLOUD-3-GATEWAY"
OUT="$DIR/measurements/gate11-ablation-20261127"
export PATH="$HOME/sdk/go1.27.4/bin:$PATH"
cd "$DIR/src"
go build -o /tmp/opencode/eval-gate11 ./cmd/eval
BIN=/tmp/opencode/eval-gate11

# Khối 8 node: ô mới {0.85,1.15} x {0.75,1.5} x 4 workload = 16 instance.
for rm in 0.85 1.15; do
  for em in 0.75 1.5; do
    "$BIN" -mode coalesce -seed 7 -nodes 8 -rate-mult "$rm" -ebytes-mult "$em" \
      -out "$OUT/gate11-n8-r${rm}-e${em}.csv"
  done
done

# Khối quy mô: n in {1000,1600}, rm in {0.006,0.01}, em=1 = 16 instance.
for n in 1000 1600; do
  for rm in 0.006 0.01; do
    "$BIN" -mode coalesce -seed 7 -nodes "$n" -rate-mult "$rm" -ebytes-mult 1 \
      -out "$OUT/gate11-n${n}-r${rm}-e1.csv"
  done
done
echo "DONE -> $OUT"
