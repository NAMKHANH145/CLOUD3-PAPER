import random, statistics
from scipy.optimize import linprog

def poisson(rng, lam):
    L=2.718281828459045**(-lam); k=0; p=1.0
    while True:
        k+=1; p*=rng.random()
        if p<=L: return k-1

def run(seed, U, D, policy, H=300, C=4.0, lam=(2.0,1.0,1.0), u=(1.2,1.0,1.0), w=(1.0,1.0,1.0), b=1.0):
    rng=random.Random(seed); B=U*lam[0]*b; q=[[],[],[]]; eg=[]; offered=[0.0]*3; got=[0.0]*3
    def add(c,t): q[c].append({'rem':w[c],'dl':t+D,'b':b,'u':u[c]}); offered[c]+=u[c]
    for t in range(H):
        for c in range(3):
            for _ in range(poisson(rng,lam[c])): add(c,t)
        for c in range(3): q[c]=[j for j in q[c] if j['dl']>=t]
        share=[0.0]*3
        if policy=='fair':
            active=[c for c in range(3) if q[c]]
            if active:
                for c in active: share[c]=C/len(active)
        else:
            wt=[len(q[c])*u[c] for c in range(3)]; s=sum(wt)
            if s>0:
                for c in range(3): share[c]=C*wt[c]/s
        for c in range(3):
            rem=share[c]
            while rem>1e-9 and q[c]:
                j=q[c][0]; use=min(rem,j['rem']); j['rem']-=use; rem-=use
                if j['rem']<=1e-9:
                    q[c].pop(0)
                    if c==0: eg.append({'b':j['b'],'dl':j['dl'],'u':j['u']})
                    elif t<=j['dl']: got[c]+=j['u']
                else: break
        cap=B
        while eg and cap>1e-9:
            j=eg[0]; use=min(cap,j['b']); j['b']-=use; cap-=use
            if j['b']<=1e-9:
                eg.pop(0)
                if t<=j['dl']: got[0]+=j['u']
            else: break
    return [got[c]/offered[c] if offered[c]>0 else 0 for c in range(3)]

def bound(U,D,H=300,C=4.0,lam=(2.0,1.0,1.0),u=(1.2,1.0,1.0),b=1.0):
    offered=[lam[c]*H*u[c] for c in range(3)]
    P=C*H; B=U*lam[0]*b*H
    # vars utility v_c; max sum v/off/3; CPU w*u? cost per utility = w/u
    cvec=[-1/(3*offered[c]) for c in range(3)]
    A=[]; bb=[]
    # CPU: sum (w/u) v <= P
    A.append([1/u[c] for c in range(3)]); bb.append(P)
    # egress: T bytes/uT * vT + E bytes/uE * vE <= B
    A.append([b/u[0], 0, 0]); bb.append(B)
    bounds=[(0,offered[c]) for c in range(3)]
    res=linprog(cvec,A_ub=A,b_ub=bb,bounds=bounds,method='highs')
    return -res.fun

print('U,D,bound,fair,yield,fair_gap,yield_gap')
for U in [0.5,0.75,1.0,1.25,1.5,2.0]:
  for D in [4,8,16]:
    fs=[]; ys=[]
    for seed in [1,2,3,4,5]:
      fs.append(sum(run(seed,U,D,'fair'))/3); ys.append(sum(run(seed,U,D,'yield'))/3)
    ub=bound(U,D)
    f=statistics.mean(fs); y=statistics.mean(ys)
    print('%.2f,%d,%.4f,%.4f,%.4f,%.4f,%.4f'%(U,D,ub,f,y,ub-f,ub-y))
