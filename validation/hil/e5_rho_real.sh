#!/bin/bash
# E5: real-cost rho sweep on the x86 class. Payload and gzip level move the measured
# c_E/c_T ratio; three arms; four runs per cell. rho is read back from each run's own CSV
# (mean t_cost_ms against egress cost per egress batch), so the x-axis is measured, not declared.

for b in /tmp/gw-x86 /tmp/lg-x86 /tmp/acksvc; do
  [ -x "$b" ] || { echo "missing $b -- run validation/hil/build_x86.sh /tmp"; exit 1; }
done

OUT=validation/hil/data/e5-rho-real.jsonl; : > "$OUT"
CA=/tmp/x3ca/ca.crt
CELLS="8192:1 8192:9 32768:9 65536:9 131072:9"
for rep in 1 2 3 4; do
 for cell in $CELLS; do
  s=${cell%%:*}; gz=${cell##*:}
  for arm in yield max_weight adaptive; do
   tag="$arm-$s-$gz-$rep"
   killall gw-x86 lg-x86 2>/dev/null; sleep 2; rm -f /tmp/e5-$tag.db* /tmp/e5-$tag.csv
   (setsid taskset -c 0 /tmp/gw-x86 -broker-in ssl://127.0.0.1:8883 -broker-out ssl://127.0.0.1:8883 \
      -ca $CA -gateway gw-test -policy $arm -q-rate 40 -ccpu 1 -ce 0.011 -egzip $gz \
      -duration 45s -epoch-out /tmp/e5-$tag.csv -db /tmp/e5-$tag.db -fsync=false >/tmp/e5-$tag.log 2>&1 </dev/null &)
   sleep 3
   for i in 0 1 2 3; do
    (setsid taskset -c 1 /tmp/lg-x86 -broker ssl://127.0.0.1:8883 -ca $CA -gateway gw-test \
       -sensor sensor-0$i -rate 20 -samples $s -interval-us 1000 -duration 34s >/tmp/e5lg$i.log 2>&1 </dev/null &)
   done
   sleep 20; CPU=$(ps -o pcpu= -C gw-x86|head -1); sleep 18; killall gw-x86 lg-x86 2>/dev/null; sleep 2
   python3 - "$tag" "$arm" "$s" "$gz" "$rep" "$CPU" >> "$OUT" <<'PY'
import csv,sys,json,statistics as st
tag,arm,s,gz,rep,cpu=sys.argv[1],sys.argv[2],int(sys.argv[3]),int(sys.argv[4]),int(sys.argv[5]),sys.argv[6].strip()
r=list(csv.DictReader(open("/tmp/e5-"+tag+".csv")))
a=sum(int(x["acked"]) for x in r)
eb=sum(float(x["egress_batches"]) for x in r)
ce=sum(float(x["egress_cpuMeasured"]) for x in r)
cts=[float(x["t_cost_ms"]) for x in r if float(x.get("t_cost_ms") or 0)>0]
ct=st.mean(cts) if cts else 0.0
print(json.dumps({"arm":arm,"samples_per_batch":s,"gzip":gz,"rep":rep,"cpu":cpu,
                  "batches":a,"epochs":len(r),"cT_ms":round(ct,2),
                  "cE_ms":round(1000*ce/eb,2) if eb else None,
                  "rho":round((ce/eb)/(ct/1000),2) if eb and ct else None}))
PY
   rm -f /tmp/e5-$tag.db*   # db files are deleted: the ledger grows to ~1 GB per run when egress lags
   echo "E5 done $tag cpu=$CPU"
  done
 done
done
echo E5_DONE > /tmp/e5.done
