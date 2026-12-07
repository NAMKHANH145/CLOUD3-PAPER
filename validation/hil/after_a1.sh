#!/usr/bin/env bash
# Wait for the energy sweep (A1), then analyse it and run the calibration sweep (A2).
# One command, unattended:
#   nohup validation/hil/after_a1.sh > /tmp/after_a1.log 2>&1 &
set -u
JETSON=root@100.80.1.14
OUT=validation/hil/data
mkdir -p "$OUT"

echo "[$(date +%H:%M:%S)] waiting for A1 to finish ..."
for i in $(seq 1 180); do                 # up to 60 min
  if ssh -o BatchMode=yes "$JETSON" 'test -f /tmp/energy_sweep.done' 2>/dev/null; then
    echo "[$(date +%H:%M:%S)] A1 done"; break
  fi
  sleep 20
done
ssh -o BatchMode=yes "$JETSON" 'test -f /tmp/energy_sweep.done' || { echo "A1 did not finish"; exit 1; }

echo "[$(date +%H:%M:%S)] analysing energy per arm"
ssh -o BatchMode=yes "$JETSON" 'python3 - <<PY
import csv, glob, json, re
def sec(x):
    x=x.rstrip("s"); m=re.match(r"(?:(\d+)h)?(?:(\d+)m)?([\d.]+)?$",x)
    return int(m.group(1) or 0)*3600+int(m.group(2) or 0)*60+float(m.group(3) or 0)
rows=[]
for pw in sorted(glob.glob("/tmp/pw-*.csv")):
    pol=pw.split("pw-")[1].replace(".csv","")
    ep=f"/tmp/ep-{pol}.csv"
    try:
        e=list(csv.DictReader(open(ep)))
        T=sec(e[-1]["t"]); ack=sum(int(r["acked"]) for r in e)
        samples=ack*40
        p=[int(x) for x in open(pw).read().split() if x.strip()]
        P=sum(p)/len(p)/1000.0
        rows.append(dict(arm=pol,n=len(p),power_w=round(P,3),sec=round(T,1),
                         samples=samples,mj_per_sample=round(1000*P*T/max(samples,1),3)))
    except Exception as ex:
        rows.append(dict(arm=pol,error=str(ex)))
print(json.dumps(rows,indent=1))
open("/tmp/energy_summary.json","w").write(json.dumps(rows,indent=1))
PY'
scp -q -o BatchMode=yes "$JETSON":/tmp/energy_summary.json "$OUT/energy_summary.json"
echo "[$(date +%H:%M:%S)] energy summary -> $OUT/energy_summary.json"

echo "[$(date +%H:%M:%S)] starting A2: calibration sweep (10 cells x 5 reps)"
python3 validation/hil/calibrate.py --reps 5 --out validation/hil/data/calibration.jsonl
echo "[$(date +%H:%M:%S)] A2 done -> validation/hil/data/calibration.jsonl"
