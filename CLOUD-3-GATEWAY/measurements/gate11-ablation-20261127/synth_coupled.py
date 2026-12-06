import random, statistics

# Synthetic two-stage model: CPU -> egress -> deadline.
# Classes: T (telemetry, uses egress), E, Q.

def poisson(rng, lam):
    L=2.718281828459045**(-lam); k=0; p=1.0
    while True:
        k+=1; p*=rng.random()
        if p<=L: return k-1

def run(seed, U, D, policy, H=300, C=4.0, lam=(2.0,1.0,1.0), u=(1.2,1.0,1.0), w=(1.0,1.0,1.0), b=1.0, burst=False):
    rng=random.Random(seed)
    B=U*lam[0]*b  # bytes per epoch
    q=[[],[],[]]  # jobs per class: dict(rem, deadline, bytes, u)
    eg=[]
    offered=[0.0]*3; got=[0.0]*3
    def add(c,t):
        q[c].append({'rem':w[c],'dl':t+D,'b':b,'u':u[c]})
        offered[c]+=u[c]
    for t in range(H):
        for c in range(3):
            rate = lam[c]
            if burst and c==0:
                rate = lam[0]*2 if (t//5)%2==0 else 0.0
            for _ in range(poisson(rng,rate)): add(c,t)
        # drop expired from CPU
        for c in range(3):
            q[c]=[j for j in q[c] if j['dl']>=t]
        # CPU allocation
        served=[0.0]*3
        share=[0.0]*3
        if policy=='fair':
            active=[c for c in range(3) if q[c]]
            if active:
                for c in active: share[c]=C/len(active)
        elif policy=='qmatch':
            # theorem: give T only enough CPU to match the egress cap
            served_cap=min(lam[0], B/b)
            if q[0]: share[0]=min(C, served_cap*w[0])
            rest=C-share[0]
            others=[c for c in (1,2) if q[c]]
            if others:
                for c in others: share[c]=rest/len(others)
        elif policy in ('qyield','qyield70'):
            frac=0.5 if policy=='qyield' else 0.7
            active=[c for c in range(3) if q[c]]
            if active:
                if q[0]: share[0]=C*frac
                rest=C-share[0]
                others=[c for c in active if c!=0]
                if others:
                    for c in others: share[c]=rest/len(others)
        elif policy=='tyield':
            if q[0]: share[0]=C
            else:
                active=[c for c in (1,2) if q[c]]
                if active:
                    for c in active: share[c]=C/len(active)
        else:
            wt=[len(q[c])*u[c] for c in range(3)]
            s=sum(wt)
            if s>0:
                for c in range(3): share[c]=C*wt[c]/s
        for c in range(3):
            rem=share[c]
            while rem>1e-9 and q[c]:
                j=q[c][0]; use=min(rem,j['rem']); j['rem']-=use; rem-=use; served[c]+=use
                if j['rem']<=1e-9:
                    q[c].pop(0)
                    if c==0: eg.append({'b':j['b'],'dl':j['dl'],'u':j['u']})
                    elif t<=j['dl']: got[c]+=j['u']
                else: break
        # egress FIFO
        cap=B
        while eg and cap>1e-9:
            j=eg[0]; use=min(cap,j['b']); j['b']-=use; cap-=use
            if j['b']<=1e-9:
                eg.pop(0)
                if t<=j['dl']: got[0]+=j['u']
            else: break
    return [got[c]/offered[c] if offered[c]>0 else 0 for c in range(3)]

def X(r): return sum(r)/3

rows=[]
for U in [0.5,0.75,1.0,1.25,1.5,2.0]:
    for D in [4,8,16]:
        fs=[]; ys=[]
        for seed in [1,2,3,4,5]:
            f=X(run(seed,U,D,'fair')); y=X(run(seed,U,D,'yield'))
            fs.append(f); ys.append(y)
        rows.append((U,D,statistics.mean(fs),statistics.mean(ys)))
print('U,D,x_fair,x_yield,delta')
for r in rows: print('%.2f,%d,%.4f,%.4f,%+.4f'%(r[0],r[1],r[2],r[3],r[3]-r[2]))
print('rule C3 (yield iff U>=1) mean:', statistics.mean([r[3] if r[0]>=1 else r[2] for r in rows]))
print('--- burst (T on/off 5 epochs, mean same) ---')
print('U,D,x_fair,x_yield,delta')
for U in [0.75,1.0,1.25,1.5,2.0]:
    for D in [4,8,16]:
        fs=[]; ys=[]
        for seed in [1,2,3,4,5]:
            fs.append(X(run(seed,U,D,'fair',burst=True)))
            ys.append(X(run(seed,U,D,'yield',burst=True)))
        print('%.2f,%d,%.4f,%.4f,%+.4f'%(U,D,statistics.mean(fs),statistics.mean(ys),statistics.mean(ys)-statistics.mean(fs)))

print('--- C1: T-priority vs fair, U=1.5, D=8 ---')
for ut in [0.6,0.8,1.0,1.2,1.5]:
    fs=[]; ys=[]
    for seed in [1,2,3,4,5]:
        fs.append(X(run(seed,1.5,8,'fair',u=(ut,1.0,1.0))))
        ys.append(X(run(seed,1.5,8,'tyield',u=(ut,1.0,1.0))))
    print('u_T %.1f fair %.4f tyield %.4f delta %+.4f'%(ut,statistics.mean(fs),statistics.mean(ys),statistics.mean(ys)-statistics.mean(fs)))
