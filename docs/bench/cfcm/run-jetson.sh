#!/usr/bin/env bash
# Reproducible cost measurement on the Jetson Nano target.
# Usage: ./run-jetson.sh <rounds> <outdir>
# Records env (model/L4T/kernel/nvpmodel/clock/thermal) before every round.
set -euo pipefail
ROUNDS="${1:-5}"
OUT="${2:-runs-$(date +%Y%m%d-%H%M%S)}"
mkdir -p "$OUT"
export PATH="$HOME/sdk/go/bin:$PATH"

snap() {
  printf 'model=%s\n' "$(tr -d '\0' < /proc/device-tree/model)"
  printf 'tegra=%s\n' "$(head -1 /etc/nv_tegra_release)"
  printf 'kernel=%s\n' "$(uname -r)"
  printf 'nvpmodel=%s\n' "$(nvpmodel -q 2>/dev/null | grep 'NV Power Mode' | cut -d: -f2- | xargs)"
  printf 'cpu0_mhz=%s\n' "$(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq)"
  for z in /sys/devices/virtual/thermal/thermal_zone*/temp; do
    printf '%s=%s\n' "$(basename "$(dirname "$z")")" "$(cat "$z")"
  done
  go version 2>&1 | sed 's/^/go=/'
  gcc --version 2>&1 | head -1 | sed 's/^/gcc=/'
}

snap > "$OUT/env.txt"
for r in $(seq 1 "$ROUNDS"); do
  echo "=== round $r $(date -u +%FT%TZ) ===" >> "$OUT/cost.csv"
  snap > "$OUT/env-round-$r.txt"
  ./cfcm >> "$OUT/cost.csv"
  echo "=== fsync round $r $(date -u +%FT%TZ) ===" >> "$OUT/fsync.csv"
  ./cfcm fsync >> "$OUT/fsync.csv"
done
snap > "$OUT/env-final.txt"
echo "DONE: $OUT"
