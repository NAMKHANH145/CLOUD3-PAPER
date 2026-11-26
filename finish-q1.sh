#!/usr/bin/env bash
# Chạy sau khi M5 đang chạy kết thúc: verify code + gate 11 + tóm tắt số liệu.
set -u
ROOT="/home/namkhanh/VirtualBox VMs/CLOUD-3"
D="$ROOT/CLOUD-3-GATEWAY/measurements"
M5PID=481142
LOG=/tmp/opencode/finish-q1.log
: > "$LOG"

echo "=== cho M5 ket thuc ===" | tee -a "$LOG"
while kill -0 "$M5PID" 2>/dev/null; do sleep 5; done
echo "M5 DONE" | tee -a "$LOG"

echo "=== M5 analyze ===" | tee -a "$LOG"
python3 "$D/m5-policy-hardware-20261126/analyze-m5.py" "$D/m5-policy-hardware-20261126/results.csv" | tee -a "$LOG"

echo "=== go build/vet/test ===" | tee -a "$LOG"
cd "$ROOT/CLOUD-3-GATEWAY/src" || exit 1
export PATH="$HOME/sdk/go1.27.4/bin:$PATH"
go build ./... | tee -a "$LOG" && echo BUILD_OK | tee -a "$LOG"
go vet ./... | tee -a "$LOG" && echo VET_OK | tee -a "$LOG"
go test ./... -count=1 | tee -a "$LOG"
go test ./cmd/eval -run 'TestYield|TestYieldScale|TestYieldAblation' -count=1 -v | tee -a "$LOG"

echo "=== gate 11 ===" | tee -a "$LOG"
bash "$D/gate11-ablation-20261127/run-gate11.sh" | tee -a "$LOG"
python3 "$D/gate11-ablation-20261127/analyze-gate11.py" | tee -a "$LOG"
echo "ALL DONE" | tee -a "$LOG"
