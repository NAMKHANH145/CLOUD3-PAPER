#!/usr/bin/env bash
# One-shot ~11.8h Overnight Confirmation Pipeline for Direction-2 (IEEE IoT-J)
# Runs:
#   1. Cross-compile & deploy gw-arm64 (all 8 policies: yield + B1..B7) to Jetson Nano
#   2. Primary HIL Confirmation: S2 (K=4, q=0.40, C_cpu=1), 8 arms x 12 paired blocks x 300s (~8.4h)
#   3. Multi-Core Sensitivity: S2 (K=4, q=0.40, C_cpu=2), 4 arms x 4 paired blocks x 300s (~1.4h)
#   4. Endurance Check: yield (45m) + fair (45m) logging temp & WAL size (~1.5h)
#   5. Batsim/SimGrid 30-seed Confirmation (all 8 policies, ~0.5h)
#   6. Reset HomeServer fault-injection, run stats + LaTeX emission + PDF plots + compile CLOUD-3-CPU.pdf
set -euo pipefail

ROOT="/home/namkhanh/VirtualBox VMs/CLOUD-3"
HIL_DIR="${ROOT}/validation/hil"
BAT_DIR="${ROOT}/validation/batsim"
DATA_DIR="${HIL_DIR}/data/confirm_overnight"
PAPER_DIR="${ROOT}/paper"
GO_BIN="/home/namkhanh/sdk/go1.27.4/bin/go"
JETSON_SSH="root@100.80.1.14"
BACKEND_URL="http://100.72.161.110:18081"

mkdir -p "${DATA_DIR}" "${PAPER_DIR}/generated"

echo "=== [1/6] Cross-compiling & deploying gw-arm64 (all 8 policies B1-B7 + yield) ==="
(cd "${ROOT}/CLOUD-3-GATEWAY/src" && \
  "${GO_BIN}" test ./internal/schedsim/... && \
  GOOS=linux GOARCH=arm64 CGO_ENABLED=0 "${GO_BIN}" build -o "/tmp/gw-arm64" ./cmd/gatewayingest && \
  "${GO_BIN}" build -o "/tmp/lg-x86" ./cmd/loadgen)
ssh "${JETSON_SSH}" "pkill -9 -x gw-arm64 2>/dev/null || true; sleep 1"
scp -q "${JETSON_SSH}:/home/long/c3-hil/certs/ca.crt" /tmp/jetson-ca.crt
scp "/tmp/gw-arm64" "${JETSON_SSH}:/tmp/gw-arm64"
ssh "${JETSON_SSH}" "chmod +x /tmp/gw-arm64"

echo "=== [2/6] Primary HIL Confirmation (C_cpu=1, 8 arms x 12 blocks x 300s, ~8.4h) ==="
D2_ARMS="yield fair offered_rate eevdf_clamp wf2q_clamp fixed_prio static_tuned equal_cb" \
D2_CCPU=1 \
D2_REPS="${D2_REPS:-12}" \
D2_RUN_SEC="${D2_RUN_SEC:-300}" \
D2_WARMUP_EPOCHS="${D2_WARMUP_EPOCHS:-120}" \
D2_OUT_JSONL="${DATA_DIR}/d2-confirm-s2-q40-c1.jsonl" \
D2_EPOCH_DIR="${DATA_DIR}/epochs-c1" \
D2_SKIP_BATSIM=1 \
  bash "${HIL_DIR}/pilot_d2_day2_run.sh"

echo "=== [3/6] Multi-Core Sensitivity (C_cpu=2, 4 arms x 4 blocks x 300s, ~1.4h) ==="
D2_ARMS="yield fair offered_rate equal_cb" \
D2_CCPU=2 \
D2_REPS="${D2_MC_REPS:-4}" \
D2_RUN_SEC="${D2_RUN_SEC:-300}" \
D2_WARMUP_EPOCHS="${D2_WARMUP_EPOCHS:-120}" \
D2_OUT_JSONL="${DATA_DIR}/d2-confirm-s2-q40-c2.jsonl" \
D2_EPOCH_DIR="${DATA_DIR}/epochs-c2" \
D2_SKIP_BATSIM=1 \
  bash "${HIL_DIR}/pilot_d2_day2_run.sh"

echo "=== [4/6] Endurance Check (yield 45m + fair 45m, ~1.5h) ==="
D2_ARMS="yield fair" \
D2_CCPU=1 \
D2_REPS=1 \
D2_RUN_SEC="${D2_ENDURE_SEC:-2700}" \
D2_WARMUP_EPOCHS=120 \
D2_OUT_JSONL="${DATA_DIR}/d2-endurance-s2-q40.jsonl" \
D2_EPOCH_DIR="${DATA_DIR}/epochs-endure" \
D2_SKIP_BATSIM=1 \
  bash "${HIL_DIR}/pilot_d2_day2_run.sh"

echo "=== [5/6] Batsim/SimGrid 30-Seed Full 8-Policy Confirmation ==="
python3 "${BAT_DIR}/test_parity.py"
python3 - <<'PY'
import json, os, subprocess, sys
bat_dir = "/home/namkhanh/VirtualBox VMs/CLOUD-3/validation/batsim"
out_path = os.path.join(bat_dir, "results", "d2-confirm-s2-q40-30seed.jsonl")
os.makedirs(os.path.dirname(out_path), exist_ok=True)
policies = ["yield_windowed", "fair", "offered_rate", "eevdf_clamp", "wf2q_clamp", "fixed_prio", "static_tuned", "equal_cb"]
port = 37100
with open(out_path, "w") as f:
    for seed in range(1, 31):
        env = dict(os.environ, C3_SEED=str(seed))
        subprocess.check_call([sys.executable, os.path.join(bat_dir, "gen.py")], cwd=bat_dir, env=env, stdout=subprocess.DEVNULL)
        for pol in policies:
            port += 1
            out = subprocess.check_output(
                [sys.executable, os.path.join(bat_dir, "run_pair.py"),
                 "--workload", "s2_multisink_q40", "--policy", pol,
                 "--dynamic", "--port", str(port), "--seed", str(seed)],
                cwd=bat_dir, text=True, timeout=180
            )
            for line in out.splitlines():
                if line.strip().startswith("{"):
                    f.write(line.strip() + "\n")
                    f.flush()
                    break
print("Batsim 30-seed confirmation written ->", out_path)
PY

echo "=== [6/6] Reset Backend, Analyze, Emit LaTeX Tables, Plot & Compile PDF ==="
curl -s -X POST "${BACKEND_URL}/internal/fault-reset?enabled=false&seed=1&q=1.0" || true
echo ""

python3 "${HIL_DIR}/pilot_d2_analyze.py" \
  --hil "${DATA_DIR}/d2-confirm-s2-q40-c1.jsonl" \
  --batsim "${BAT_DIR}/results/d2-confirm-s2-q40-30seed.jsonl" \
  --pred "${HIL_DIR}/data/d2-pilot-prediction.json" \
  --emit-tex "${PAPER_DIR}/generated" | tee "${DATA_DIR}/confirm_report_c1.txt"

python3 "${HIL_DIR}/pilot_d2_analyze.py" \
  --hil "${DATA_DIR}/d2-confirm-s2-q40-c2.jsonl" \
  --pred "${HIL_DIR}/data/d2-pilot-prediction.json" | tee "${DATA_DIR}/confirm_report_c2.txt"

python3 "${HIL_DIR}/plot_d2_figures.py" \
  --hil "${DATA_DIR}/d2-confirm-s2-q40-c1.jsonl" \
  --batsim "${BAT_DIR}/results/d2-confirm-s2-q40-30seed.jsonl" \
  --out-dir "${PAPER_DIR}/figures"

(cd "${PAPER_DIR}" && \
  pdflatex -interaction=nonstopmode CLOUD-3-CPU.tex >/dev/null 2>&1 && \
  bibtex CLOUD-3-CPU >/dev/null 2>&1 && \
  pdflatex -interaction=nonstopmode CLOUD-3-CPU.tex >/dev/null 2>&1 && \
  pdflatex -interaction=nonstopmode CLOUD-3-CPU.tex >/dev/null 2>&1 && \
  pdfinfo CLOUD-3-CPU.pdf | grep -E "Pages|File size")

echo "=== OVERNIGHT CONFIRMATION PIPELINE COMPLETE ==="
