#!/usr/bin/env python3
import csv,sys,json,statistics as st
tag,arm,rep,cpu=sys.argv[1],sys.argv[2],int(sys.argv[3]),(sys.argv[4] or "0")
try:
    r=list(csv.DictReader(open("/tmp/e8-"+tag+".csv")))
except FileNotFoundError:
    print(json.dumps({"arm":arm,"rep":rep,"error":"no csv"})); sys.exit(0)
w=r[3:]
def mean(k):
    v=[float(x[k]) for x in w if x.get(k) not in (None,"")]
    return st.mean(v) if v else 0.0
b=sum(int(x["egress_batches"]) for x in w)
print(json.dumps({"arm":arm,"rep":rep,"cpu":cpu,"epochs":len(w),
  "batches":b,"samples":b*65536,
  "q_answered":sum(int(x["q_answered"]) for x in w),
  "q_late":sum(int(x["q_late"] or 0) for x in w),
  "w_T":round(mean("w_T"),4),"w_E":round(mean("w_E"),4),"w_Q":round(mean("w_Q"),4),
  "f_T":round(mean("f_T"),4),"f_E":round(mean("f_E"),4),
  "t_cost_ms":round(mean("t_cost_ms"),2),
  "admitted_per_s":round(mean("admitted")/0.5,2),
  "egress_per_s":round(st.mean([float(x["egress_batches"]) for x in w])/0.5,2),
  "pending_end":int(w[-1]["pending"])}))
