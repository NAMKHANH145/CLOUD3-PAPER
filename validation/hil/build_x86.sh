#!/bin/bash
# Build the host-side binaries the HIL scripts call by path. Usage:
#   ./build_x86.sh [dest]        (default dest = /tmp)
# Produces $DEST/gw-x86, $DEST/lg-x86, $DEST/acksvc, $DEST/nodesim-x86 from CL0UD-3-GATEWAY/src.
set -euo pipefail
DEST=${1:-/tmp}
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
SRC="$ROOT/CLOUD-3-GATEWAY/src"
command -v go >/dev/null || { echo "go not found: install Go >= 1.27 (the module declares 1.27.2)"; exit 1; }
cd "$SRC"
go build -o "$DEST/gw-x86"     ./cmd/gatewayingest
go build -o "$DEST/lg-x86"     ./cmd/loadgen
go build -o "$DEST/acksvc"     ./cmd/acksvc
go build -o "$DEST/nodesim-x86" ./cmd/nodesim
echo "built: $DEST/{gw-x86,lg-x86,acksvc,nodesim-x86}"
echo "the HIL scripts also expect TLS material under /tmp/x3ca (see validation/hil/SETUP.md)"
