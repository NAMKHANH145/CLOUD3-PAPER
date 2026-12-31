#!/usr/bin/env bash
# Standard HIL environment check. Run before every measurement and record the
# output with the result, so a run can be reproduced and an environment change
# cannot be mistaken for a policy effect.
set -u
JETSON=root@<GATEWAY_IP>
BROKER=<GATEWAY_IP>
CA=/tmp/c3certs/ca.crt
HOMESERVER=homeserver

fail=0
say() { printf '%-28s %s\n' "$1" "$2"; }
ok()  { say "$1" "OK: $2"; }
bad() { say "$1" "FAIL: $2"; fail=1; }

# 1. broker on the Jetson: TLS for the gateway, plain 1886 for the boards
ports=$(ssh -o BatchMode=yes "$JETSON" 'ss -ltn 2>/dev/null | grep -cE ":(8883|1886)"')
[ "${ports:-0}" -ge 2 ] && ok "jetson broker" "8883+1886 listening" || bad "jetson broker" "listeners=$ports"

# 2. board bridge on this machine
ss -ltn 2>/dev/null | grep -q ':1886' && ok "board bridge (laptop)" "listening on 1886" || bad "board bridge (laptop)" "not listening"

# 3. backend health and ingress subscription
rz=$(ssh -o BatchMode=yes "$HOMESERVER" 'curl -s -o /dev/null -w "%{http_code}" --max-time 5 http://127.0.0.1:8080/readyz')
[ "$rz" = "200" ] && ok "backend readyz" "200" || bad "backend readyz" "$rz"

# 4. gateway binary is the one built here
local_md5=$(md5sum /tmp/gatewayingest-arm64 2>/dev/null | cut -d' ' -f1)
remote_md5=$(ssh -o BatchMode=yes "$JETSON" 'md5sum /usr/local/bin/gatewayingest 2>/dev/null | cut -d" " -f1')
[ -n "$local_md5" ] && [ "$local_md5" = "$remote_md5" ] && ok "gateway binary" "md5 match" || bad "gateway binary" "local=$local_md5 remote=$remote_md5"

# 5. load generator deployed
ssh -o BatchMode=yes "$JETSON" 'test -x /usr/local/bin/loadgen' && ok "loadgen" "present" || bad "loadgen" "missing"

# 6. sensor used by the load generator is registered (otherwise no ACKs)
reg=$(ssh -o BatchMode=yes "$HOMESERVER" 'cd /home/namkhanh/CLOUD3/CLOUD3-SERVER; P=$(grep -m1 "^DATABASE_URL=" .env | cut -d= -f2-); psql "$P" -tAc "select count(*) from sensors where sensor_id='"'"'sensor-00'"'"'"' 2>/dev/null | tail -1)
[ "${reg:-0}" = "1" ] && ok "sensor-00 registered" "1 row" || bad "sensor-00 registered" "rows=$reg"

# 7. no stale gateway process holding the DB or the binary
n=$(ssh -o BatchMode=yes "$JETSON" 'ps aux | grep -c "[g]atewayingest"')
[ "${n:-1}" = "0" ] && ok "no stale gateway" "0 processes" || bad "no stale gateway" "$n running"

echo
[ "$fail" = "0" ] && echo "ENV OK" || echo "ENV NOT READY"
exit "$fail"
