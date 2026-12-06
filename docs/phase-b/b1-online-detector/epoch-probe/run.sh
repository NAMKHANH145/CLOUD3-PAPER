#!/usr/bin/env bash
# B1 epoch-probe driver: read-only copy of internal/schedsim at HEAD + two
# additive exports; Phase A and measurements/ are never written.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
B1="$(cd "$HERE/.." && pwd)"
PHASEB="$(cd "$B1/.." && pwd)"
REPO="$(cd "$PHASEB/.." && pwd)"
SRC="$REPO/CLOUD-3-GATEWAY/src/internal/schedsim"
BUILD="${BUILD_ROOT:-/tmp/cloud3-b1-probe}"
OUT="${OUT_DIR:-$B1/runs}"
export PATH="$HOME/sdk/go1.27.4/bin:$PATH"

test -d "$SRC"
case "$BUILD" in /tmp/*) ;; *) echo "refusing BUILD=$BUILD" >&2; exit 2;; esac
rm -rf "$BUILD"
mkdir -p "$BUILD/schedsim" "$OUT"

for f in "$SRC"/*.go; do
  case "$f" in *_test.go) continue;; esac
  cp "$f" "$BUILD/schedsim/"
done
cat > "$BUILD/schedsim/b1_export.go" <<'EOF'
package schedsim

func B1Initial(c Config) State { return initialState(c) }

func B1Summarize(c Config, name string, st State) Result { return summarize(c, name, st) }
EOF
cp "$HERE/probe.go" "$BUILD/main.go"
printf 'module probe\n\ngo 1.21\n' > "$BUILD/go.mod"

( cd "$BUILD" && go build -o probe . )
sha256sum "$SRC"/*.go > "$OUT/source-hashes.txt"
git -C "$REPO" rev-parse HEAD > "$OUT/head.txt"

for s in T1 T2 T3; do
  "$BUILD/probe" -set "$s" -out "$OUT" | tee -a "$OUT/summary.log"
done
"$BUILD/probe" -set S1 -source realloc -out "$OUT" | tee -a "$OUT/summary.log"
echo "DONE -> $OUT"