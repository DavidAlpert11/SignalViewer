from h import *
rng=np.random.default_rng(7); bad={}; n=0
def note(k,s): bad.setdefault(k,[]).append(s)
NUM=r'-?\d+(?:\.\d+)?'
def nums(s): return [float(x) for x in re.findall(NUM,s)]
def close(a,b,tol=1e-9): return abs(a-b)<=tol*max(1,abs(a),abs(b))
def sig(v,s): # displayed s within half unit of its last digit
    dec=len(s.partition('.')[2]); return abs(v-float(s))<=.51*10**-dec*(10 if dec==0 and abs(v)<100 and float(s)%10==0 else 1)
for i in range(120):
    T0=[0,0,1.7e9,-20][i%4]; dt=[.01,.05,.013][i%3]; N=2000
    t=T0+np.arange(N)*dt; A=10**rng.uniform(-2,3)*rng.choice([-1,1]); b=rng.uniform(-3,3)*abs(A); ts=T0+rng.uniform(.5,6); z=rng.uniform(.1,.9); w=rng.uniform(2,15)
    tau=np.maximum(0,t-ts); r=1-np.exp(-z*w*tau)*(np.cos(w*np.sqrt(1-z*z)*tau)+z/np.sqrt(1-z*z)*np.sin(w*np.sqrt(1-z*z)*tau))
    gain=1 if i%5 else rng.uniform(.9,1.1); y=b+A*gain*r+(i%2)*rng.normal(0,abs(A)*.004,N); u=np.where(t<ts,b,b+A)
    if i%6==0: # nan at the peak and a gap
        k=np.argmax((y-b)*np.sign(A)); y[k-2:k+3]=np.nan; keep=np.ones(N,bool); keep[700:760]=False; t,y,u=t[keep],y[keep],u[keep]
    if i%7==0: u=np.where(t>T0+15,b,u); 
    p=csv('f',t,u=u,y=y)
    mp=round(float(rng.choice([0,5,10,12.5,33])),2); bp=float(rng.choice([1,2,5])); by=round(rng.uniform(.3,8),2); hi=float('%.*g'%(int(rng.integers(2,6)),b+A*rng.uniform(.8,1.2))); ab=float('%.2g'%(abs(A)*rng.uniform(.05,1.2)))
    C=[{'kind':'overshoot','signal':'y','ref':'u','max_pct':mp},{'kind':'settle','signal':'y','ref':'u','band_pct':bp,'by':by},{'signal':'y',('hi' if i%2 else 'lo'):hi},{'kind':'track','signal':'y','ref':'u','abs':ab}]
    res,pg=judge(p,C); ok=np.isfinite(y); T,Y,U=t[ok],y[ok],u[ok]; tgt=u[-1]
    for q in pg:
        for m,j in zip(q['marks'],q['checks']):
            n+=1; r,c=res[j],C[j]; P={a['type']:a for a in m['parts']}; tag=(i,m['kind'],r['status'],strip(q['head']))
            v0,v1=q['view']; 
            if not v0<v1: note('view',tag)
            if 'peak' in P:
                pk=P['peak']; k=np.argmin(abs(T-pk['t']))
                if not close(Y[k],pk['y'],1e-12): note('peak is no sample',tag+(pk,Y[k]))
                if not v0<=pk['t']<=v1: note('peak out of view',tag+(q['view'],pk['t']))
            if m['kind']=='overshoot':
                y0=res[j]['seen']['start']; st=tgt-y0; lim=tgt+st*mp/100
                if not close(P['level']['y'],lim): note('os limit',tag)
                if abs(y0-Y[0])>5*.004*abs(A)+1e-9: note('os start',tag+(y0,Y[0]))
                k=np.argmax((Y-tgt)*np.sign(st)); pct=max(0,(Y[k]-tgt)/st*100)
                if 'peak' in P and (T[k]!=P['peak']['t'] or not close(pct,r['value'],1e-6)): note('os value',tag+(pct,r['value']))
                if 'over' in P and P['over']['side']!=np.sign(st): note('os side',tag+(mp,))
                if 'peak' in P:
                    shown=nums(P['peak']['text'])[0]
                    if (shown<=mp)==(r['status']=='fail'): note('os words contradict',tag+(P['peak']['text'],mp))
            if m['kind']=='settle':
                bd=abs(tgt)*bp/100; bd2=res[j]['seen']['band']; out=np.flatnonzero(abs(Y-tgt)>bd2); s=P['span']
                e=T[-1] if len(out) and out[-1]==len(T)-1 else T[out[-1]+1] if len(out) else T[0]
                if not close(e,s['b'],1e-12) or s['a']!=T[0]: note('settle place',tag+(e,s))
                if abs(s['tick']-T[0]-by)>1e-6: note('due',tag)
                if r['value'] is not None:
                    sh=nums(s['text'])[0]
                    if (sh<=by)==(r['status']=='fail'): note('settle words contradict',tag+(s['text'],by))
                    if nums(q['head'].split('settles')[1])[0]==0 and r['status']=='fail': note('late 0',tag)
            if m['kind']=='range':
                h=i%2; ex=(Y-hi) if h else (hi-Y); k=np.argmax(ex); pk=P['peak']
                if pk['t']!=T[k]: note('range peak',tag)
                B=ex>0; cnt=int(B[0])+int((np.diff(B.astype(int))==1).sum())
                if r['status']=='fail' and cnt!=r['violations']: note('count',tag)
                sh=nums(pk['text'])[0]
                if ((sh-hi)*(1 if h else -1)>0)!=(r['status']=='fail'): note('range words contradict',tag+(pk['text'],Y[k],hi))
                if not sig(Y[k],re.findall(NUM,pk['text'])[0]): note('range number',tag+(Y[k],))
            if m['kind']=='track':
                err=abs(Y-np.interp(T,t,u)); k=np.argmax(err)
                if P['peak']['t']!=T[k] and not close(err[k],r['value']): note('track peak',tag+(T[k],P['peak']['t']))
                sh=nums(P['peak']['text'])[0]
                if (sh>ab)!=(r['status']=='fail'): note('track words contradict',tag+(sh,ab,err[k]))
print(n,'marks'); 
for k,v in bad.items(): print(k,len(v)); [print('    ',str(x)[:330]) for x in v[:3]]
# rounding alone
c=N=0; ex=[]
for _ in range(200000):
    d=rng.integers(0,5); L=round(float(rng.uniform(0,1)*10**rng.integers(0,4)),int(d)); v=L*(1+rng.normal(0,.01))
    if v==L: continue
    N+=1
    if (float(otl.num(v,L))-L)*(v-L)<=0: c+=1; ex.append((v,L,otl.num(v,L)))
print('num() on the wrong side of the limit, values ~1%% round it: %d of %d'%(c,N),ex[:4])
for d in range(5):
    c=N=0
    for _ in range(20000):
        L=round(float(rng.uniform(100,1000)),d); v=L*(1+rng.normal(0,.002)); N+=1; c+=(float(otl.num(v,L))-L)*(v-L)<=0
    print('  limit 100..1000 with',d,'decimals, 0.2%% round it: %.1f %%'%(100*c/N))
