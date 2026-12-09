#!/bin/bash
# E6: seven-arm comparison in the regime the reviewer asked for -- egress CPU-bound with the
# acknowledgement round trip off the critical path.
#
# Design (pre-registered before the first run):
#   * store-and-forward egress: the gateway compresses, authenticates and writes each batch to a
#     local spool and completes it, exactly as a gateway must to survive an uplink outage
#   * real work only: gzip level 9 plus HMAC-SHA256/AES-GCM over the batch, no -epasses
#   * 65 536-sample batches (~900 kB), four load generators, one pinned core
#   * 7 arms x 10 runs, randomised order within each block of 7 (interleaving), 55 s per run
#   * pre-registered warm-up: the first 3 epochs of every run are discarded
#   * primary comparison: telemetry samples committed per run, Welch t against equal weights

for b in /tmp/gw-x86 /tmp/lg-x86 /tmp/acksvc; do
  [ -x "$b" ] || { echo "missing $b -- run validation/hil/build_x86.sh /tmp"; exit 1; }
done

OUT=validation/hil/data/e6-spool-cpubound.jsonl; : > "$OUT"
CA=/tmp/x3ca/ca.crt
ARMS="fair yield max_weight adaptive edf strict_priority greedy"
for rep in $(seq 1 10); do
  order=$(python3 -c "import random;random.seed($rep);a='$ARMS'.split();random.shuffle(a);print(' '.join(a))")
  for arm in $order; do
    tag="$arm-r$rep"
    killall gw-x86 lg-x86 2>/dev/null; sleep 2
    rm -rf /tmp/spool; mkdir -p /tmp/spool; rm -f /tmp/e6-$tag.csv /tmp/e6-$tag.db*
    (setsid taskset -c 0 /tmp/gw-x86 -broker-in ssl://127.0.0.1:8883 -broker-out ssl://127.0.0.1:8883 \
       -ca $CA -gateway gw-test -policy $arm -q-rate 20 -ccpu 1 -ce 0.011 -egzip 9 -esign \
       -spool /tmp/spool -duration 55s -epoch-out /tmp/e6-$tag.csv -db /tmp/e6-$tag.db \
       -fsync=false >/tmp/e6-$tag.log 2>&1 </dev/null &)
    sleep 3
    for i in 0 1 2 3; do
      (setsid taskset -c 1 /tmp/lg-x86 -broker ssl://127.0.0.1:8883 -ca $CA -gateway gw-test \
         -sensor sensor-0$i -rate 40 -samples 65536 -interval-us 1000 -duration 45s >/tmp/e6lg$i.log 2>&1 </dev/null &)
    done
    sleep 28; CPU=$(ps -o pcpu= -C gw-x86|head -1)
    sleep 26; killall gw-x86 lg-x86 2>/dev/null; sleep 2
    python3 - "$tag" "$arm" "$rep" "$CPU" >> "$OUT" <<'PY'
import csv,sys,json
tag,arm,rep,cpu=sys.argv[1],sys.argv[2],int(sys.argv[3]),sys.argv[4].strip()
r=list(csv.DictReader(open("/tmp/e6-"+tag+".csv")))
warm=r[3:]                        # pre-registered: discard the first 3 epochs
b=sum(int(x["egress_batches"]) for x in warm)
q=sum(int(x["q_answered"]) for x in warm); ql=sum(int(x["q_late"] or 0) for x in warm)
ct=[float(x["t_cost_ms"]) for x in warm if float(x.get("t_cost_ms") or 0)>0]
print(json.dumps({"arm":arm,"rep":rep,"cpu":cpu,"batches":b,
                  "samples":b*65536,"epochs":len(warm),
                  "q_answered":q,"q_late":ql,
                  "cT_ms":round(sum(ct)/len(ct),2) if ct else None,
                  "pending_end":int(warm[-1]["pending"])}))
PY
    rm -f /tmp/e6-$tag.db*; rm -rf /tmp/spool   # ~1 GB ledger + spool per run
    echo "E6 $tag cpu=$CPU"
  done
done
echo E6_DONE > /tmp/e6.done
