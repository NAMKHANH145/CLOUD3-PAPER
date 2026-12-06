#!/bin/bash
# Energy per delivered sample for every policy arm, same pinned configuration.
# Run ON THE JETSON (paths are device paths). Restart-safe: skips an arm whose
# /tmp/pw-<arm>.csv already has >= 500 samples.
for POL in fair yield greedy edf max_weight strict_priority; do
  have=$(wc -l < /tmp/pw-$POL.csv 2>/dev/null || echo 0)
  if [ "$have" -ge 500 ]; then echo "skip $POL (already $have samples)"; continue; fi
  killall gatewayingest loadgen 2>/dev/null; sleep 2
  rm -f /tmp/ep-$POL.csv /tmp/pw-$POL.csv /tmp/gw-$POL.db*
  setsid taskset -c 0 /usr/local/bin/gatewayingest -broker-in ssl://127.0.0.1:8883 \
    -broker-out ssl://127.0.0.1:8883 -ca /home/long/c3-hil/certs/ca.crt -gateway gw-test \
    -policy $POL -q-rate 40 -ccpu 1 -ce 0.011 -epasses 4000 -duration 700s \
    -epoch-out /tmp/ep-$POL.csv -db /tmp/gw-$POL.db -fsync=false > /tmp/gw-$POL.log 2>&1 < /dev/null &
  sleep 3
  setsid /usr/local/bin/loadgen -broker ssl://127.0.0.1:8883 -ca /home/long/c3-hil/certs/ca.crt \
    -gateway gw-test -sensor sensor-00 -rate 150 -samples 40 -interval-us 1000 \
    -duration 600s > /tmp/lg-$POL.log 2>&1 < /dev/null &
  timeout 640 tegrastats --interval 1000 | while read -r l; do
    p=$(echo "$l" | grep -o "POM_5V_IN [0-9]*" | awk "{print \$2}")
    [ -n "$p" ] && echo "$p" >> /tmp/pw-$POL.csv
  done
  sleep 60
done
killall gatewayingest loadgen 2>/dev/null
echo ALL_DONE > /tmp/energy_sweep.done
