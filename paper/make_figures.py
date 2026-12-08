#!/usr/bin/env python3
"""Generate IEEE figures from the frozen measurement artifacts (commit 4fcf644)."""
import csv, json, os, glob, re, collections, statistics as st
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

BASE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "CLOUD-3-GATEWAY", "measurements")
G = BASE + "/gate11-ablation-20261127"
M = BASE + "/coalesce-multiseed-20261126"
H = BASE + "/m5-policy-hardware-20261126"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "figures")
os.makedirs(OUT, exist_ok=True)
OKABE = ['#0072B2', '#E69F00', '#009E73', '#D55E00', '#CC79A7', '#56B4E9', '#F0E442', '#000000']
plt.rcParams.update({"font.size": 8, "font.family": "serif", "figure.dpi": 300,
                     "axes.grid": True, "grid.alpha": 0.20, "grid.linestyle": "--",
                     "axes.labelsize": 8, "xtick.labelsize": 7, "ytick.labelsize": 7,
                     "legend.fontsize": 6.5, "axes.titlesize": 8.5,
                     "axes.prop_cycle": plt.cycler(color=OKABE)})

def _num(v):
    try:
        float(v); return True
    except (ValueError, TypeError):
        return False

def save(fig, name):
    for ax in fig.axes:
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.tick_params(direction="out", length=2.5)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, name), bbox_inches="tight")
    plt.close(fig)

# F1 - architecture
fig, ax = plt.subplots(figsize=(7.0, 2.2))
ax.axis("off")
boxes = [(0.02,0.28,0.18,0.42,"ESP32-S3\nESP32D\nESP32-CAM"),
         (0.27,0.28,0.18,0.42,"MQTT broker\n(HIL forwarder)"),
         (0.52,0.28,0.22,0.42,"IoT Edge Gateway\nGo + SQLite ledger\nscheduler + ACK"),
         (0.81,0.28,0.17,0.42,"Backend\nTimescaleDB\ndurable commit")]
for x,y,w,h,t in boxes:
    ax.add_patch(plt.Rectangle((x,y),w,h,fill=True,color="#e8eef7",ec="#0072B2",lw=1.2))
    ax.text(x+w/2,y+h/2,t,ha="center",va="center",fontsize=7.5)
for x1,x2 in [(0.20,0.27),(0.45,0.52),(0.74,0.81)]:
    ax.annotate("",xy=(x2,0.49),xytext=(x1,0.49),arrowprops=dict(arrowstyle="->",lw=1.4,color="#0072B2"))
ax.text(0.5,0.86,"Five classes: T ingest  |  E history/LATEST egress  |  Q query  |  C command  |  X coordination",
        ha="center",fontsize=8)
ax.set_xlim(0,1); ax.set_ylim(0,1)
save(fig,"f1-architecture.pdf")

# F2 - envelope
rows = list(csv.DictReader(open(G+"/envelope-figure.csv")))
fig, ax = plt.subplots(figsize=(4.6,3.0))
for src, marker in [("gate11","o"),("gate10","s"),("gate12","^")]:
    sub=[r for r in rows if r["source"]==src]
    x=[i for i,r in enumerate(sub)]
    for col,label,color in [("delta_semantic","semantic-only","#0072B2"),
                            ("delta_backlog","backlog-only","#E69F00"),
                            ("delta_both","both","#009E73")]:
        y=[float(r[col]) for r in sub]
        ax.scatter(x,y,s=10,marker=marker,c=color,alpha=.65,label=label if src=="gate11" else None)
ax.axhline(0,color="k",lw=.8)
ax.fill_between([-2,70],-0.08,0,color="#D55E00",alpha=.08)
ax.set_xlabel("holdout instances (8-node / scale / real traces)")
ax.set_ylabel(r"$\Delta\tilde{X}$ vs fair queue")
ax.legend(loc="lower left",fontsize=6.5)
ax.set_title("Operating envelope of backlog-aware allocation")
save(fig,"f2-envelope.pdf")

# F3 - ablation from GATE11
fig, ax = plt.subplots(figsize=(4.6,2.8))
labels=["8-node","1000/1600"]
vals={"semantic":[0.0721,0.0525],"backlog":[0.1694,0.0758],"both":[0.1959,0.0793]}
x=np.arange(2); w=0.26
for i,(k,v) in enumerate(vals.items()):
    ax.bar(x+(i-1)*w,v,w,label=k)
for xi,inter in zip(x,[-0.0456,-0.0490]):
    ax.text(xi,0.205,f"interaction {inter:+.4f}",ha="center",fontsize=6.5,color="#D55E00")
ax.set_xticks(x); ax.set_xticklabels(labels); ax.set_ylabel(r"mean $\Delta\tilde{X}$ vs fair queue")
ax.legend(fontsize=6.5); ax.set_title("Ablation: parts are sub-additive")
save(fig,"f3-ablation.pdf")

# F13 - synthetic phase diagram
rows = list(csv.DictReader(open(G + "/synth-coupled-grid.csv")))
us = sorted(set(float(r["U"]) for r in rows))
ds = sorted(set(float(r["D"]) for r in rows))
z = np.zeros((len(ds), len(us)))
for r in rows:
    z[ds.index(float(r["D"])), us.index(float(r["U"]))] = 100.0 * float(r["delta"])
fig, ax = plt.subplots(figsize=(4.6, 3.0))
lim = max(abs(z).max(), 0.1)
im = ax.imshow(z, origin="lower", aspect="auto", cmap="RdBu",
               vmin=-lim, vmax=lim,
               extent=[min(us), max(us), min(ds), max(ds)])
ax.set_xticks(us); ax.set_yticks(ds)
ax.set_xlabel(r"egress headroom $U=B/(b\lambda_T)$")
ax.set_ylabel(r"telemetry deadline $D$ (epochs)")
for i, d in enumerate(ds):
    for j, u in enumerate(us):
        ax.text(u, d, "%+.1f" % z[i, j], ha="center", va="center",
                fontsize=6.2,
                color="white" if abs(z[i, j]) > 0.7 * lim else "black")
ax.set_title("Synthetic phase diagram: yield minus fair (pp)")
fig.colorbar(im, ax=ax, label="delta (pp)")
save(fig, "f13-phase.pdf")

# F4/F5 - HIL dynamics
def load_epoch(cfg,pol,rnd=1):
    f=f"{H}/epoch-mech-{cfg}-{pol}-{rnd}.csv"
    return list(csv.DictReader(open(f)))
fq=load_epoch("H","fair"); yl=load_epoch("H","yield")
fig, ax = plt.subplots(figsize=(4.6,2.7))
for rows,label,ls in [(fq,"fair","--"),(yl,"yield","-")]:
    xx=[int(r["epoch"]) for r in rows]
    vals=[[float(v) if _num(v) else 0.0 for v in r.values()] for r in rows]
    for k,c in [(0,"#0072B2"),(1,"#E69F00"),(2,"#009E73")]:
        ax.plot(xx,[v[25+k] for v in vals],ls,color=c,lw=1.1,
                label=(f"$w_{['T','E','Q'][k]}$ "+label) if rows is yl else None)
ax.set_xlabel("epoch"); ax.set_ylabel("class weight"); ax.legend(fontsize=6,ncol=3)
ax.set_title("Realised-yield weights on CPU-scarce HIL")
save(fig,"f4-weights.pdf")

fig, ax = plt.subplots(figsize=(4.6,2.7))
for rows,label,ls in [(fq,"fair","--"),(yl,"yield","-")]:
    xx=[int(r["epoch"]) for r in rows]
    vals=[[float(v) if _num(v) else 0.0 for v in r.values()] for r in rows]
    for k,c,n in [(0,"#0072B2","T"),(1,"#E69F00","E"),(2,"#009E73","Q")]:
        s=[v[16+k] if v[16+k]>0 else 0 for v in vals]
        e=[v[19+k] for v in vals]
        ax.plot(xx,[e[i]/s[i] if s[i]>0 else 0 for i in range(len(rows))],ls,color=c,lw=1.1,
                label=(f"$s_{n}$ "+label) if rows is yl else None)
ax.set_xlabel("epoch"); ax.set_ylabel(r"per-class $s_k$"); ax.legend(fontsize=6,ncol=3)
ax.set_title("Per-class service ratio on CPU-scarce HIL")
save(fig,"f5-share.pdf")

# F6 - trace scatter
rows=[]
for f in glob.glob(G+"/gate12-*.csv"): rows+=list(csv.DictReader(open(f)))
by=collections.defaultdict(dict)
for r in rows: by[r["workload"]][r["policy"]]=float(r["X_tilde"])
fig, ax = plt.subplots(figsize=(4.6,2.8))
w=sorted(by)
for p,c in [("fair_coalesce","#0072B2"),("quota_yield","#E69F00"),("quota_yield_coalesce","#009E73")]:
    y=[by[k][p]-by[k]["fair_queue"] for k in w]
    ax.scatter(range(len(w)),y,s=16,c=c,label=p)
ax.axhline(0,color="k",lw=.8)
ax.set_xticks(range(len(w))); ax.set_xticklabels([x.split("_")[-1].replace(".txt","") for x in w],rotation=60,ha="right",fontsize=5)
ax.legend(fontsize=6); ax.set_ylabel(r"$\Delta\tilde{X}$")
ax.set_title("11 real ESP32 traces: 3 uplink-bound losses")
save(fig,"f6-traces.pdf")

# F7 - CI forest (values frozen from result artifacts)
fig, ax = plt.subplots(figsize=(4.6,2.6))
items=[("semantic 36-inst",0.0964,0.0687,0.1241),
       ("both 36-inst",0.2020,0.1800,0.2240),
       ("both-sem 36-inst",0.1056,0.0808,0.1305),
       ("both-sem gate10",0.0171,0.0020,0.0322),
       ("yield-fair HIL H",0.1027,0.0,0.21)]
for i,(lab,m,lo,hi) in enumerate(items):
    ax.plot([lo,hi],[i,i],"o-",color="#0072B2",lw=1.4,ms=4)
    ax.text(hi+0.004,i,f"{m:+.4f}",fontsize=6.5,va="center")
ax.axvline(0,color="k",lw=.8); ax.set_yticks(range(len(items))); ax.set_yticklabels([x[0] for x in items],fontsize=6.5)
ax.set_xlabel(r"$\Delta\tilde{X}$ (95% CI)"); ax.set_title("Confidence intervals from frozen artifacts")
save(fig,"f7-ci.pdf")

# F8 - HIL throughput
rows=list(csv.DictReader(open(H+"/results.csv")))+list(csv.DictReader(open(H+"/results-m5mech.csv")))
fig, ax = plt.subplots(figsize=(4.6,2.7))
sets=[("plumbing L",[("fair",28706.7),("backlog",29506.7)]),
      ("plumbing H",[("fair",14586.7),("backlog",22586.7)]),
      ("mechanism L",[("fair",13867),("backlog",13027),("yield",19787)]),
      ("mechanism H",[("fair",9547),("backlog",22613),("yield",14480)])]
x=np.arange(4); w=0.25
for i,p in enumerate(["fair","backlog","yield"]):
    v=[dict(s[1]).get(p,0) for s in sets]
    ax.bar(x+(i-1)*w,v,w,label=p)
ax.set_xticks(x); ax.set_xticklabels([s[0] for s in sets],fontsize=7)
ax.set_ylabel("committed samples (backend rows)"); ax.legend(fontsize=6.5)
ax.set_title("HIL throughput: weights matter when CPU is scarce")
save(fig,"f8-hil.pdf")
print("figures:", sorted(os.listdir(OUT)))

# F9 - 3x3 heatmap of paired gain (yield - semantic) over parameter cells
rows=[]
for f in glob.glob(M+"/ci36/*.csv"): rows+=list(csv.DictReader(open(f)))
d={(r['workload'],r['policy']):float(r['X_tilde']) for r in rows}
cells={}
for (w,p),v in d.items():
    m=re.search(r'_r(\d+)_e(\d+)$',w)
    if not m or p not in ('fair_coalesce','quota_yield_coalesce'): continue
    cells.setdefault((m.group(1),m.group(2)),[]).append(v-d[(w,'fair_coalesce')])
rm=sorted({k[0] for k in cells},key=int); em=sorted({k[1] for k in cells},key=int)
mat=np.array([[st.mean(cells[(r,e)]) for e in em] for r in rm])
fig,ax=plt.subplots(figsize=(4.4,3.0))
im=ax.imshow(mat,cmap="RdBu_r",vmin=-0.03,vmax=0.18,aspect="auto")
for i in range(len(rm)):
    for j in range(len(em)): ax.text(j,i,f"{mat[i,j]:+.3f}",ha="center",va="center",fontsize=7)
ax.set_xticks(range(len(em))); ax.set_xticklabels([f"em={int(e)/100:g}" for e in em])
ax.set_yticks(range(len(rm))); ax.set_yticklabels([f"rm={int(r)/100:g}" for r in rm])
ax.set_title("Backlog-specific gain per parameter cell"); fig.colorbar(im,ax=ax,label=r"$\Delta\tilde X$")
save(fig,"f9-cellmap.pdf")

# F10 - sensitivity of gains to H and utility ratios
res={}
for f in glob.glob(G+"/gate13-*.csv"):
    h=re.search(r"-h([\d.]+)-",f).group(1); u=re.search(r"-u(\d+)-",f).group(1)
    by=collections.defaultdict(dict)
    for r in csv.DictReader(open(f)): by[r['workload']][r['policy']]=float(r['X_tilde'])
    for p in ['fair_coalesce','quota_yield','quota_yield_coalesce']:
        ds=[by[w][p]-by[w]['fair_queue'] for w in by if 'fair_queue' in by[w]]
        res.setdefault((h,u),{})[p]=st.mean(ds)
hs=sorted({k[0] for k in res},key=float); us=sorted({k[1] for k in res})
fig,ax=plt.subplots(figsize=(4.6,2.8))
x=np.arange(len(hs)*len(us)); w=0.25
for i,p in enumerate(['fair_coalesce','quota_yield','quota_yield_coalesce']):
    ax.bar(x+(i-1)*w,[res[(h,u)][p] for h in hs for u in us],w,label=p)
ax.set_xticks(x); ax.set_xticklabels([f"H{h}/U{u}" for h in hs for u in us],rotation=45,ha="right",fontsize=6)
ax.set_ylabel(r"mean $\Delta\tilde X$"); ax.legend(fontsize=6)
ax.set_title("Metric sensitivity: sign is stable across H and U")
save(fig,"f10-sensitivity.pdf")

# F11 - drops and coalesced counts by policy on 36 instances
rows=[]
for f in glob.glob(M+"/ci36/*.csv"): rows+=list(csv.DictReader(open(f)))
fig,ax=plt.subplots(figsize=(4.6,2.7))
ps=['fair_queue','fair_coalesce','quota_gapdrop_coalesce','quota_yield_coalesce']
x=np.arange(4)
drops=[st.mean(float(r['node_dropped']) for r in rows if r['policy']==p) for p in ps]
ax.bar(x,drops,color="#0072B2")
ax.set_xticks(x); ax.set_xticklabels(ps,rotation=20,ha="right",fontsize=6)
ax.set_ylabel("mean node drops"); ax.set_title("Node-side drops by policy (36 instances)")
save(fig,"f11-drops.pdf")

# F12 - p99 latency by policy and class
fig,ax=plt.subplots(figsize=(4.6,2.7))
for p,c in [('fair_queue','#999999'),('fair_coalesce','#0072B2'),('quota_gapdrop_coalesce','#E69F00'),('quota_yield_coalesce','#009E73')]:
    v=[st.mean(float(r[k]) for r in rows if r['policy']==p) for k in ['latp99_T','latp99_E','latp99_Q']]
    ax.plot(['T','E','Q'],v,'o-',label=p,color=c,lw=1.2,ms=3)
ax.set_yscale('log'); ax.set_ylabel("p99 latency [epochs]"); ax.legend(fontsize=6)
ax.set_title("Tail latency by class (36 instances)")
save(fig,"f12-latency.pdf")
print("extra figures done")

# F14 - hardware: CPU-saturated arm comparison and the rho crossover (released JSONL)
def _jsonl(path):
    return [json.loads(l) for l in open(path)]

HILDATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       "validation", "hil", "data")
T975 = {2: 12.71, 3: 4.303, 4: 3.182, 5: 2.776, 6: 2.571}

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.0, 2.55))

a4 = _jsonl(os.path.join(HILDATA, "a4-cpu-bound.jsonl"))
by = collections.defaultdict(list)
for r in a4:
    by[r["arm"]].append(r["samples"])
seq = [("fair", "equal weights", OKABE[7]), ("yield", "realised yield", OKABE[1]),
       ("edf", "EDF", OKABE[5]), ("strict_priority", "fixed priority", OKABE[2]),
       ("greedy", "greedy", OKABE[0]), ("adaptive", "adaptive", OKABE[3]),
       ("max_weight", "max-weight", OKABE[4])]
means = [st.mean(by[k]) / 1000.0 for k, _, _ in seq]
errs = [T975[len(by[k])] * st.stdev(by[k]) / len(by[k]) ** 0.5 / 1000.0 for k, _, _ in seq]
ax1.barh(range(len(seq)), means, xerr=errs, color=[c for _, _, c in seq], height=0.62,
         error_kw={"elinewidth": 0.8, "capsize": 1.6})
ax1.set_yticks(range(len(seq)))
ax1.set_yticklabels([lab for _, lab, _ in seq])
ax1.set_xlabel("samples delivered (thousands)")
ax1.set_xlim(23, 36)
ax1.set_title("(a) 79 % of one core, six runs")

rho = _jsonl(os.path.join(HILDATA, "rho-sweep.jsonl"))
cells = collections.defaultdict(lambda: collections.defaultdict(list))
for r in rho:
    cells[r["ce"] * 1000.0][r["arm"]].append(r["samples_per_s"])
xs = sorted(cells)
for i, arm in enumerate(("adaptive", "max_weight", "fair")):
    ys = [st.mean(cells[x][arm]) for x in xs]
    ax2.plot(xs, ys, marker="o", ms=3.5, lw=1.2, color=[OKABE[3], OKABE[4], OKABE[7]][i],
             label={"adaptive": "adaptive", "max_weight": "max-weight", "fair": "equal weights"}[arm])
ax2.set_xscale("log")
ax2.set_yscale("log")
ax2.set_xlabel("egress cost $c_E$ (ms), declared and real")
ax2.set_ylabel("samples per second")
ax2.set_title("(b) cost sweep")
ax2.legend(loc="lower left", frameon=False)
save(fig, "f14-hardware.pdf")

