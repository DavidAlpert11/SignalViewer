import sys
R='/home/user/signalviewer/.claude/worktrees/agent-a00215d3eb27abf38'
sys.path.insert(0,R+'/backend'); sys.dont_write_bytecode=True
import numpy as np
from collections import Counter
from svcore import jumps as J, jump_here as H
def ask(sigs,s,at,view=None,half=None):
    t,y=sigs[s]
    if isinstance(at,tuple): at,half=at
    h=half if half else (t[-1]-t[0])/10/30
    a,b=at-h,at+h; w=max(1.,h)
    g=J.find(*sigs[s],False,w); o={k:J.find(*v,False,w) for k,v in sigs.items() if k!=s}
    return H.answer(H.Asked(s,a,b,at),s,g,o,{k:k for k in o},{k:0 for k in sigs},[])
def grp(r,n):
    if r['jump'] is None: return 'no jump'
    for G in H.GROUPS:
        for x in r[G]:
            if x['name']==n: return G
    return 'not listed'
def clk(r): dt=float(r.choice([.01,.02,.05,.1,.2])); n=int(r.integers(1200,3000)); t=np.arange(n)*dt; k=int(r.integers(n//3,2*n//3)); return t,dt,n,k
def lag(u,a):
    y=np.zeros_like(u); s=0.
    for i,v in enumerate(u): s+=a*(v-s); y[i]=s
    return y
# ---- each world: (signals, asked, at, name of P, truth: lead of P in samples (None: one event, no order), )
def loop(r,d=0,noise=0.):
    """A command, an actuator, a rate, an angle and its cosine: one step of one loop; the base state is not zero, and decays."""
    t,dt,n,k=clk(r); cmd=np.zeros(n); k0=max(10,k-int(r.uniform(3,8)/dt)); cmd[k0:k]=r.uniform(3,10); cmd[k:]=-r.uniform(3,10) if r.random()<.5 else 0
    wn=r.uniform(2,5); th=q=0.; T=[];Q=[];E=[]
    m=max(1,int(np.ceil(dt/.01))); h=dt/m
    for i in range(n):
        e=float(np.clip(wn*wn*(cmd[i]-th)-1.6*wn*q,-60,60)); E.append(e)
        for _ in range(m): q+=e*h if m==1 else float(np.clip(wn*wn*(cmd[i]-th)-1.6*wn*q,-60,60))*h; th+=q*h
        T.append(th);Q.append(q)
    T,Q,E=map(np.array,(T,Q,E)); dg=int(r.choice([3,4,6]))
    c=np.cos(np.radians(T+r.uniform(5,30)))
    o={'act':E,'rate':Q,'angle':T,'cos':c}
    o={a:np.round(v+noise*np.ptp(v)*r.normal(size=n),dg if a!='cos' else 6) for a,v in o.items()}
    return t,dt,k,o
def w_loop(noise):
    def f(r):
        t,dt,k,o=loop(r,0,noise); a,b=r.permutation(list(o))[:2]
        return {a:(t,o[a]),b:(t,o[b])},a,t[k],b,None
    return f
def soft(t,t0,p,T): x=np.clip((t-t0)/T,0,1); return x**p if p<9 else x*x*(3-2*x)
def w_soft(sd,lead):
    def f(r):
        t,dt,n,k=clk(r); Tp,Ts=r.uniform(8*dt,max(1.,20*dt),2)*1.; pp,ps=r.choice([1,2,3,9],2)
        L=0 if not lead else int(np.ceil(max(.3*Tp+.0,lead*dt)))if 0 else (0 if not lead else max(3,int(r.uniform(.5,1.)*Tp/dt)))
        s=soft(t,t[k],ps,Ts)*10+sd*10*r.normal(size=n); p=soft(t,t[k-L],pp,Tp)*10+sd*10*r.normal(size=n)*r.choice([.2,1])
        return {'S':(t,np.round(s,4)),'P':(t,np.round(p,4))},'S',(t[k],max(Ts/3,3*dt)),'P',L or None
    return f
def w_wander(r):
    t,dt,n,k=clk(r); T=r.uniform(8*dt,max(1.5,20*dt)); x=soft(t,t[k],9,T)*10+r.uniform(-3,3)
    per=r.uniform(4,20)*max(1,T); e=r.uniform(.01,.05)*10*np.sin(2*np.pi*t/per+r.uniform(0,6.3))+.01*r.normal(size=n)*3
    o={'truth':np.round(x,3),'meas':np.round(x+e,3)}; a,b=r.permutation(['truth','meas'])
    return {a:(t,o[a]),b:(t,o[b])},a,(t[k],max(T/3,3*dt)),b,None
def w_tail(r):
    """A copy through a gain still settling from an earlier move, no noise; the command stands still: both answer in one sample."""
    t,dt,n,k=clk(r); tau=r.uniform(10,40)*dt; u=np.zeros(n); k0=k-int(r.uniform(4,8)*tau/dt); u[max(1,k0):k]=5; y=lag(u,1-np.exp(-dt/tau))
    return {'S':(t,np.round(u,6)),'P':(t,np.round(y,6))},'S',t[k],'P',None
def w_grad(r):
    t,dt,n,k=clk(r); u=np.zeros(n); u[k:]=10; y=lag(u,1-np.exp(-1/r.uniform(3,20))); d=np.gradient(y,t)
    o={'y':np.round(y,5),'slope':np.round(d,5)}; a,b=r.permutation(['y','slope']); return {a:(t,o[a]),b:(t,o[b])},a,t[k]+dt,b,None
def w_back(r):
    """A command steps; its slope leaps in that sample and dies away in 1-4; asked at the way back."""
    t,dt,n,k=clk(r); u=np.zeros(n); u[k:]=15; u=u*np.exp(-np.maximum(t-t[k],0)/(200*dt)); m=r.choice([0,.25,.5]); q=np.zeros(n); q[k]=1
    for i in range(k+1,min(n,k+40)): q[i]=q[i-1]*m
    q=q*r.uniform(30,90)-r.uniform(.005,.03)*60*np.where(np.arange(n)>k,np.exp(-np.maximum(t-t[k],0)/(30*dt)),0)-.08; return {'kick':(t,np.round(q,3)),'cmd':(t,np.round(u,3))},'kick',t[k+1],'cmd',None
def w_burst(r):
    t,dt,n,k=clk(r); L=int(max(1.5,40*dt)/dt); e=np.zeros(n); e[k:k+L]=np.sin(np.pi*np.arange(L)/L)[:n-k]; g=r.uniform(6,15)
    o={c:(t,np.round(r.normal(size=n)*(1+g*e),3)) for c in 'XYZ'}
    j=k+int(np.argmax(np.abs(o['X'][1][k:k+L]))); return o,'X',t[j],'Y',None
def w_phase(r):
    t,dt,n,k=clk(r); p=np.zeros(n); p[k:]=1; x=np.clip((t-t[k])/r.uniform(10*dt,60*dt),0,1)*100
    o={'phase':p,'ramp':np.round(x,3)}; a=r.choice(['phase','ramp']); b='ramp' if a=='phase' else 'phase'
    return {a:(t,o[a]),b:(t,o[b])},a,t[k]+2*dt,b,None
def w_next(r):
    """A command and its answer truly one sample later (a loop that reads it in the next step)."""
    t,dt,n,k=clk(r); p=np.zeros(n); p[k:]=10; s=np.zeros(n); s[k+1:]=7
    return {'S':(t,s),'P':(t,p)},'S',t[k+1],'P',1
def apart(m,sd):
    def f(r):
        t,dt,n,k=clk(r); p=10.*(np.arange(n)>=k-m)+sd*10*r.normal(size=n); s=7.*(np.arange(n)>=k)+sd*7*r.normal(size=n)
        return {'S':(t,np.round(s,4)),'P':(t,np.round(p,4))},'S',t[k],'P',m
    return f
WS={'loop, no noise':w_loop(0),'loop, noise 1%':w_loop(.01),'loop, noise 3%':w_loop(.03),'soft, one moment, no noise':w_soft(0,0),'soft, one moment, noise 3%':w_soft(.03,0),'wander':w_wander,'tail':w_tail,'central difference':w_grad,'leap and back':w_back,'burst':w_burst,'phase and ramp':w_phase,
 'TRUE one sample later':w_next,'TRUE 2 samples':apart(2,0),'TRUE 3 samples':apart(3,0),'TRUE 3 samples, noise 5%':apart(3,.05),'TRUE soft, half a rise before, no noise':w_soft(0,1),'TRUE soft, half a rise before, noise 3%':w_soft(.03,1)}
if __name__=='__main__':
    N=int(sys.argv[1]) if len(sys.argv)>1 else 300
    for name,f in WS.items():
        c=Counter()
        for q in range(N):
            r=np.random.default_rng([17,q]); sg,s,at,p,L=f(r)
            try: c[grp(ask(sg,s,at),p)]+=1
            except Exception as e: c['ERR '+type(e).__name__]+=1
        print(f'{name:44s}',{k:f'{100*v/N:.0f}%' for k,v in c.most_common()},flush=True)
