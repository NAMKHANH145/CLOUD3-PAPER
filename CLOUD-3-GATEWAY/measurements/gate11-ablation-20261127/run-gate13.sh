#!/usr/bin/env bash
# Gate 13: độ nhạy metric H và U ratios — prereg GATE13-PREREG.md, chạy một lần.
set -eu
DIR="/home/namkhanh/VirtualBox VMs/CLOUD-3/CLOUD-3-GATEWAY"
OUT="$DIR/measurements/gate11-ablation-20261127"
BIN=/tmp/opencode/eval-new
cd "$DIR/src"
for h in 0.5 1 2; do
  for u in 1:1:1 2:1:1 1:2:1; do
    for rm in 1 1.25; do
      em=1; [ "$rm" = "1.25" ] && em=2
      "$BIN" -mode coalesce -seed 7 -nodes 8 -rate-mult "$rm" -ebytes-mult "$em" \
        -horizon-mult "$h" -u-ratio "$u" \
        -out "$OUT/gate13-h${h}-u${u//:/}-r${rm}.csv"
    done
  done
done
echo "DONE gate13"
