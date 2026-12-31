#!/usr/bin/env bash
# Step A verification: cohort exactness (30s) + DVFS calibration for 1x adaptive_rechunk (403 & 307 MHz).
# Always restores 1479000 kHz on exit!
set -euo pipefail

source /root/cloud3-hil/.env
OUT_DIR="/root/cloud3-hil/results_jsa_v3/stepA"
mkdir -p "$OUT_DIR"

fault_reset() {
  local qs="$1"
  curl -sf --max-time 10 -X POST "${BACKEND_HTTP}/internal/fault-reset?${qs}" >/dev/null 2>&1 || \
    ssh -o BatchMode=yes "$JETSON" "python3 -c \"import urllib.request; req=urllib.request.Request('${BACKEND_HTTP}/internal/fault-reset?${qs}', method='POST'); urllib.request.urlopen(req, timeout=10).read()\"" >/dev/null
}

set_jetson_freq() {
  local khz="$1"
  ssh -o BatchMode=yes "$JETSON" "
    for c in /sys/devices/system/cpu/cpu*/cpufreq; do
      echo userspace > \$c/scaling_governor 2>/dev/null || true
      echo ${khz} > \$c/scaling_min_freq 2>/dev/null || true
      echo ${khz} > \$c/scaling_max_freq 2>/dev/null || true
      echo ${khz} > \$c/scaling_setspeed 2>/dev/null || true
    done
    sleep 0.5
    cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq
  "
}

restore_clock() {
  ssh -o BatchMode=yes "$JETSON" "
    for c in /sys/devices/system/cpu/cpu*/cpufreq; do
      echo 1479000 > \$c/scaling_max_freq 2>/dev/null || true
      echo 1479000 > \$c/scaling_min_freq 2>/dev/null || true
      echo 1479000 > \$c/scaling_setspeed 2>/dev/null || true
    done
    jetson_clocks 2>/dev/null || true
    cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq
  " || true
  fault_reset "enabled=false&seed=1&q=1.0" >/dev/null 2>&1 || true
  ssh -o BatchMode=yes "$JETSON" "pkill -f '[g]atewayingest-jsa' 2>/dev/null || true" >/dev/null 2>&1 || true
}
trap restore_clock EXIT INT TERM

G3_ESLA="-rel-min 0.01 -gate-low 0.65 -gate-high 0.75 -aimd-nack-thresh 0.15 -aimd-min-cap 2 -aimd-inc-step 2 -sla-q-guard -sla-q-theta 0.05 -sla-q-minup 1.25 -sla-q-kup 6.0 -sla-q-bdown 0.97 -sla-q-max 12.0"

run_one() {
  local tag="$1" pol="$2" dur="$3" extra="$4" coh_lo="$5" coh_hi="$6"
  local csv="$OUT_DIR/${tag}.csv"
  local log="$OUT_DIR/${tag}.log"
  local rcsv="/tmp/stepa-${tag}.csv"
  local dbp="/home/long/c3-hil/stepa-${tag}.db"
  local qdb="/tmp/stepa-${tag}-q.db"
  fault_reset "enabled=true&seed=101&period_s=120&degraded_s=60&q=0.40&mode=nack&phase_map=gw-test-s1:0,gw-test-s2:60"
  local cmd="taskset -c 0 env GOMAXPROCS=1 ${GW_BIN} -d2-mode -sinks 2 -credit-t-wal -wc \
-broker-in ssl://127.0.0.1:8884 -broker-out ${BROKER_OUT} -ca ${CA_CRT} -user ${MQTT_USER} -pass ${MQTT_PASS} \
-gateway gw-test -policy ${pol} -q-mode analytics -q-window 2500 -q-rate 40 -q-deadline 200ms \
-ccpu 1 -rcmd 0.05 -cct 0.05 -egzip 6 -ack-timeout 5s -e-ttl 15s -inflight-max 0 \
-cb-fail-thresh 3 -cb-open-ms 2000 -ewma-bias-correct -epoch 500ms -duration ${dur}s \
-cohort-lo ${coh_lo} -cohort-hi ${coh_hi} -d2-out ${rcsv} -db ${dbp} -q-db-path ${qdb} -fsync=true ${extra}"
  ssh -o BatchMode=yes "$JETSON" "rm -f ${rcsv} ${dbp}* ${qdb}*"
  ssh -o BatchMode=yes "$JETSON" "$cmd" > "$log" 2>&1 &
  local pid=$!
  sleep 2
  "$LG_BIN" -broker "ssl://${JETSON_IP}:8884" -ca "$LG_CA" -noisy -gateway gw-test -sensor sensor-01 -rate 12 -samples 512 -interval-us 20000 -duration "$((dur - 2))s" > "$OUT_DIR/lg-${tag}.log" 2>&1 || true
  wait "$pid" || true
  scp -q "${JETSON}:${rcsv}" "$csv"
  ssh -o BatchMode=yes "$JETSON" "rm -f ${rcsv} ${dbp}* ${qdb}*"
  echo "[DONE] $tag"
  grep "FINAL_LOCKED_AUDIT" "$log" || echo "  [WARN] no audit"
}

echo "=== [1/2] Cohort Exactness Smoke (30s, 1479 MHz, microSD + -q-db-path) ==="
echo -n "  freq: "; restore_clock
run_one "coh_smoke_30s" "eff_aimd" 30 "-esign -ersa -ersa-bits 3072 -sign-alg rsa3072 $G3_ESLA" 5 25

echo "=== [2/2] DVFS Calibration for 1x adaptive_rechunk (NO RSA-3072) ==="
RC="-ersa=false -esign=false -retry-mode adaptive_rechunk"
for khz in 403200 307200; do
  echo "  --- Setting CPU freq = ${khz} kHz ---"
  echo -n "  actual freq: "; set_jetson_freq "$khz"
  run_one "dvfs_${khz}_esla" "eff_aimd" 60 "$RC $G3_ESLA" 15 55
  run_one "dvfs_${khz}_b1"   "fair"     60 "$RC"          15 55
done

echo "=== Restoring 1479000 kHz ==="
echo -n "  restored freq: "; restore_clock

python3 - "$OUT_DIR" << 'PYEOF'
import csv, os, re, sys
D = sys.argv[1]
print("\nTag                  | c_hat_E(ms) | sE1_coh/sE2_coh | Qrej% | X_coh  | gap")
print("-" * 78)
for fn in sorted(os.listdir(D)):
    if not fn.endswith(".csv"): continue
    tag = fn[:-4]
    rows = list(csv.DictReader(open(os.path.join(D, fn))))
    log = open(os.path.join(D, tag + ".log")).read()
    m = re.search(r"FINAL_LOCKED_AUDIT\s+(.*)", log)
    kv = dict(x.split("=") for x in m.group(1).split()) if m else {}
    ca1, ck1 = int(kv.get("e1_coh_adm", 0)), int(kv.get("e1_coh_ack", 0))
    ca2, ck2 = int(kv.get("e2_coh_adm", 0)), int(kv.get("e2_coh_ack", 0))
    gap = kv.get("gap", "?")
    sE1 = ck1 / max(1, ca1)
    sE2 = ck2 / max(1, ca2)
    sub = rows[len(rows)//4:]
    dqa = float(sub[-1]["q_ans"]) - float(sub[0]["q_ans"])
    dqr = float(sub[-1]["q_rej"]) - float(sub[0]["q_rej"])
    qrej = 100.0 * dqr / max(1.0, dqa + dqr)
    sQ = dqa / max(1.0, dqa + dqr)
    wE1 = sum(float(r["work_E1"]) for r in sub)
    wE2 = sum(float(r["work_E2"]) for r in sub)
    aE1 = float(sub[-1]["e1_att"]) - float(sub[0]["e1_att"])
    aE2 = float(sub[-1]["e2_att"]) - float(sub[0]["e2_att"])
    c1 = 1000.0 * wE1 / max(1.0, aE1)
    c2 = 1000.0 * wE2 / max(1.0, aE2)
    xc = (1.0 + sE1 + sE2 + sQ) / 4.0
    print(f"{tag:20s} | {c1:4.2f}/{c2:4.2f}   | {sE1:.3f}/{sE2:.3f} ({ca1}/{ca2}) | {qrej:5.2f} | {xc:.4f} | {gap}")
PYEOF
