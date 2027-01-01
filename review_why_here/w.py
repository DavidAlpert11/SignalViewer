import sys,os
R='/home/user/SignalViewer/.claude/worktrees/agent-a066dda13f08db476'
os.environ.update(OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
sys.path[:0]=[R+'/backend',R+'/tools']
import numpy as np
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from scipy.signal import butter,filtfilt,lfilter
from svcore import jump_here as H
from svcore.investigate import Source
RT=[10,20,50,100,250]
def clk(r,T,f=None):
    f=f or float(r.choice(RT if T<100 else RT[:3])); return np.arange(r.uniform(0,1/f),T,1/f)
class W:
    def __init__(s,a,b,at,T=60): s.sig={};s.true={};s.a,s.b,s.at,s.T=a,b,at,T;s.unrel=set();s.made=set();s.states=set();s.files={};s.need=None;s.nojump=False
    def step(s,r,n,times,size=10,sd=.3,f=None,rise=0,t=None):
        t=clk(r,s.T,f) if t is None else t
        y=np.zeros(len(t)); sizes=np.broadcast_to(size,(len(times),))
        for u,z in zip(times,sizes): y+=z*(np.clip((t-u)/rise,0,1) if rise else (t>=u))
        s.sig[n]=(t,y+r.normal(0,sd,len(t)));s.true[n]=list(times)
    def quiet(s,r,k,pre='q'):
        for i in range(k):
            t=clk(r,s.T);m=r.integers(3)
            y=r.normal(0,1,len(t)) if m==0 else 4*np.sin(t/r.uniform(.5,5)+r.uniform(0,6))+r.normal(0,.2,len(t)) if m==1 else np.cumsum(r.normal(0,.03,len(t)))
            s.sig[f'{pre}{i}']=(t,y);s.true[f'{pre}{i}']=[]
sd_=lambda r:float(r.choice([0,.3,.5,1.]))
def alt(r,times,hold,T):  # pulses
    times=np.sort(times); e=[];z=[]
    last=-9
    for u in times:
        if u<=last+.05: continue
        v=u+hold*r.uniform(.5,1.5); e+=[u,v]; z+=[1,-1]; last=v
    return np.array(e),np.array(z)
def manoeuvre(wid,ch,nc,uni=True):
    def mk(r):
        m=np.sort(r.uniform(30,560,r.integers(4,10))); 
        dr=(lambda n:r.uniform(0,wid,n)) if uni else (lambda n:np.abs(r.normal(0,wid/3,n)))
        sj=np.sort(m+dr(len(m))); at=float(r.choice(sj)); w=W(at-.3,at+.7,at,600)
        e,z=alt(r,sj,.9,600); w.step(r,'S',e,10*z,sd_(r))
        for i in range(nc):
            ev=np.concatenate([x+dr(r.integers(1,ch+1)) for x in m]); e,z=alt(r,ev,.6,600) if r.random()<.5 else (np.sort(ev),np.ones(len(ev)))
            w.step(r,f'C{i}',e,10*z*r.choice([-1,1]),sd_(r)); w.unrel.add(f'C{i}')
        return w
    return mk
def slowside(r):
    at=r.uniform(20,40);w=W(at-.5,at+1.2,at);which=r.random()<.5;s=sd_(r)
    w.step(r,'S',[at],10,s,f=float(r.uniform(1,4)) if which else 100)
    for i in range(5): w.step(r,f'P{i}',[at+r.uniform(-.6,.6)],10*r.choice([-1,1]),s,f=100 if which else float(r.uniform(1,4)))
    w.quiet(r,4);return w
def smooth(r):
    at=r.uniform(20,40);w=W(at-.3,at+1,at);f=float(r.choice([50,100,250]));w.step(r,'S',[at],10,sd_(r),f=f);t,y=w.sig['S']
    k=r.integers(5);fc=r.uniform(.7,4)
    if k==0: z=filtfilt(*butter(2,fc/(f/2)),y)
    elif k==1: z=filtfilt(*butter(1,fc/(f/2)),y)
    elif k==2:
        n=int(f*r.uniform(.2,1))|1;z=np.convolve(np.pad(y,n//2,'edge'),np.ones(n)/n,'valid')
    elif k==3:
        n=int(f*r.uniform(.3,1))|1;h=np.hanning(n+2)[1:-1];z=np.convolve(np.pad(y,n//2,'edge'),h/h.sum(),'valid')
    else:
        from scipy.signal import savgol_filter; z=savgol_filter(y,int(f*r.uniform(.3,1))|1,2)
    z=z*r.choice([1,-2,.5])+r.choice([0,7]); t2=t
    if r.random()<.4: q=int(r.integers(2,5));t2,z=t[::q],z[::q]
    if r.random()<.3: z=np.round(z,1)
    w.sig['M']=(t2,z);w.true['M']=[at];w.made.add('M');w.kind=int(k);w.quiet(r,4);return w
def clocks(r):
    at=r.uniform(20,40);w=W(at-.3,at+1,at);s=sd_(r);w.step(r,'S',[at],10,s)
    for i in range(4):
        w.step(r,f'P{i}',[at+r.uniform(-.5,.5)],10,s);t,y=w.sig[f'P{i}'];w.sig[f'P{i}']=(t+r.uniform(-.1,.1),y);w.files[f'P{i}']='B'
    w.quiet(r,3);return w
def counter(r):
    n=int(r.choice([1,3,7]));sj=np.sort(r.uniform(20,560,n));at=float(r.choice(sj));w=W(at-.3,at+.7,at,600);w.step(r,'S',sj,10,sd_(r))
    for i,(per) in enumerate([None,.5,1,5,20]):
        t=clk(r,600,50); y=np.arange(len(t))*1. if per is None else np.floor((t+r.uniform(0,per))/per)
        mod=r.choice([0,64,256]); 
        y=y%mod if mod else y
        w.sig[f'N{i}']=(t,y);w.true[f'N{i}']=None;w.unrel.add(f'N{i}')
        if r.random()<.5: w.states.add(f'N{i}')
    w.quiet(r,4);return w
def modecause(r):
    n=int(r.choice([1,3,7]));sj=20+np.cumsum(r.uniform(15,70,n));at=float(r.choice(sj));w=W(at-.3,at+.7,at,600);ld=r.uniform(.02,.6,n);s=sd_(r)
    w.step(r,'S',sj,10,s);w.step(r,'P',sj-ld,10,s);w.step(r,'Mode',sj-ld,1,0,f=float(r.choice([1,2,5,50])));w.states.add('Mode')
    w.step(r,'After',sj+r.uniform(.02,.5,n),10,s);w.quiet(r,6);return w
def back2(r):
    at=r.uniform(20,35);up=r.random()<.5;w=W(at-.3,at+.8,at);s=sd_(r);o=at+(2 if up else -2);w.step(r,'S',sorted([at,o]),[10,-10],s)
    for i in range(4): w.step(r,f'P{i}',[at+r.uniform(-.8,.7)],10,s)
    w.step(r,'O',[o+r.uniform(-.3,.3)],10,s);w.quiet(r,4);return w
def group20(r):
    n=int(r.choice([3,7]));g=20+np.cumsum(r.uniform(15,70,n));at=float(r.choice(g));w=W(at-.3,at+.7,at,600);s=sd_(r)
    w.step(r,'S',g,10,s)
    for i in range(19): w.step(r,f'G{i}',g+r.uniform(-.3,.3,n),10*r.choice([-1,1]),s)
    for i in range(20):
        k=int(r.integers(2,40));w.step(r,f'C{i}',np.sort(r.uniform(5,595,k)),10,s);w.unrel.add(f'C{i}')
    w.quiet(r,20);return w
def second(r):
    at=r.uniform(20,40);w=W(at-.3,at+2,at);s=sd_(r)
    def resp(t,u,wn,z):
        x=np.maximum(t-u,0);wd=wn*np.sqrt(1-z*z);return 10*(1-np.exp(-z*wn*x)*(np.cos(wd*x)+z*wn/wd*np.sin(wd*x)))*(t>=u)
    for n,u in (('S',at),('P',at-r.uniform(.05,.6)),('R',at+r.uniform(.05,.6))):
        t=clk(r,60);w.sig[n]=(t,resp(t,u,r.uniform(3,20),r.uniform(.15,.9))+r.normal(0,s,len(t)));w.true[n]=[u]
    w.step(r,'Cmd',[at-r.uniform(.05,.6)],10,0);w.need=None;w.quiet(r,5);return w
def quant(r):
    at=r.uniform(20,40);w=W(at-.3,at+1,at)
    for n,u in (('S',at),('P',at-r.uniform(.05,.8)),('R',at+r.uniform(.05,.6)),('X',at+r.uniform(-.7,.7))):
        w.step(r,n,[u],float(r.choice([3,5,8])),.4,rise=float(r.choice([0,0,.3,.8])));t,y=w.sig[n];w.sig[n]=(t,np.round(y+r.uniform(0,1)))
    w.quiet(r,5);return w
def telegraph(r):
    n=int(r.choice([3,5,7]));sj=np.sort(r.uniform(20,560,n));at=float(r.choice(sj));w=W(at-.3,at+.7,at,600);e,z=alt(r,sj,3,600);w.step(r,'S',e,10*z,sd_(r))
    for i in range(30):
        k=int(r.integers(4,250));ev=np.sort(r.uniform(3,597,k));t=clk(r,600);w.sig[f'C{i}']=(t,np.searchsorted(ev,t,'right')%(2 if r.random()<.6 else 5)*1.);w.true[f'C{i}']=list(ev);w.unrel.add(f'C{i}');w.states.add(f'C{i}')
    return w
def holes1(r):
    at=r.uniform(20,40);w=W(at-.3,at+1,at);s=sd_(r)
    for n in ('S','P0','P1','P2','P3'):
        u=at if n=='S' else at+r.uniform(-.8,.8);f=float(r.choice([20,50,100]));t=clk(r,60,f);t=np.sort(t+r.uniform(-.3,.3,len(t))/f)
        if r.random()<.7: c=u+r.uniform(-.4,.4);h=r.uniform(.3,1.5)/2;t=t[(t<c-h)|(t>c+h)]
        t=t[r.random(len(t))>.1];w.step(r,n,[u],10,s,t=t)
    w.quiet(r,4);return w
def nojump(r):
    w=W(0,0,None);w.nojump=True;c=r.uniform(20,40);w.a,w.b=c-.5,c+1;t=clk(r,60);f=1/np.median(np.diff(t));k=r.integers(6)
    if k==0: y=r.normal(0,1,len(t))*np.where(t>c,4,1)           # begins to shake
    elif k==1: y=5*np.sin(2*np.pi*.02*t*t/2+1)                  # chirp
    elif k==2: y=np.cumsum(r.normal(0,.1,len(t)))+r.normal(0,.05,len(t))
    elif k==3: y=lfilter([1],[1,-.95],r.normal(0,1,len(t)))
    elif k==4: y=r.standard_t(4,len(t))
    else: y=np.where(t>c,.8*(t-c),0)+r.normal(0,.3,len(t))      # begins to climb
    w.kind=int(k);w.sig['S']=(t,y);w.true['S']=[];w.step(r,'P',[c-.2],10,.3);w.quiet(r,4);return w
def jumpthere(r):
    at=r.uniform(20,40);w=W(at-.4,at+.8,at);t=clk(r,60);k=r.integers(6);sd=.1 if k!=5 else 1.
    bg=[3*np.sin(2*np.pi*t/r.uniform(4,20)),.2*t,np.cumsum(r.normal(0,.05,len(t))),lfilter([.1],[1,-.9],r.normal(0,1,len(t))),0*t,0*t][k]
    y=bg+10*(t>=at)+r.normal(0,sd,len(t)); w.kind=int(k)
    if k==4:
        for u in (at-9,at-5,at+4): y+=10*(t>=u)
    w.sig['S']=(t,y);w.true['S']=[at];w.step(r,'P',[at-r.uniform(.1,.8)],10,.3);w.quiet(r,4);w.need='jump';return w
def double(r):
    at=r.uniform(20,40);g=r.uniform(.15,.7);w=W(at-.4,at+1,at);s=min(sd_(r),.5);f=float(r.choice([50,100,250]));w.step(r,'S',[at,at+g],[10,r.choice([6,12,10])],s,f=f)
    for i in range(4): w.step(r,f'P{i}',[at+r.uniform(-.5,1)],10,s)
    w.quiet(r,4);return w
def chain(r):
    at=r.uniform(20,40);w=W(at-.3,at+1.5,at);f=100.;t=clk(r,60,f);s=sd_(r)/3
    u=10.*(t>=at);lp=lambda x,tc:lfilter([1-np.exp(-1/f/tc)],[1,-np.exp(-1/f/tc)],x)
    d=int(r.integers(5,40));cmd=np.r_[u[d:],np.full(d,10.)]
    S=lp(u,r.uniform(.05,.4));R=lp(S,r.uniform(.1,.5))
    for n,x,tt in (('S',S,at),('Cmd',cmd,at-d/f),('R',R,at+1e-6)): w.sig[n]=(t,x+r.normal(0,s,len(t)));w.true[n]=[tt]
    w.quiet(r,4);return w
def quasi(r):
    p=r.uniform(8,40);j=r.uniform(.12,.35);mk=lambda q:np.cumsum(q*np.maximum(.3,1+r.normal(0,j,int(600/q)+3)));o=lambda x:x[(x>5)&(x<590)]
    sj=o(mk(p));at=float(r.choice(sj));w=W(at-.3,at+.7,at,600);e,z=alt(r,sj,1.5,600);w.step(r,'S',e,10*z,sd_(r))
    for i in range(20): e,z=alt(r,o(mk(p*r.choice([1,1,.5,2]))),1,600);w.step(r,f'C{i}',e,10*z,sd_(r));w.unrel.add(f'C{i}')
    return w
def slowproc(r):
    at=r.uniform(50,70);h=r.uniform(.5,6);w=W(at-h,at+h,at,160);still=r.random()<.5;w.still=still
    for n,d in (('S',0),('P',-r.uniform(.05,1.5)),('R',r.uniform(.05,1.5))):
        u=at+d;t=clk(r,160);tc=r.uniform(2,25);x=np.maximum(t-u,0);y=100*((1-np.exp(-x/tc)) if r.random()<.6 else np.clip(x/(2*tc),0,1))
        if r.random()<.3: y+=3*(t>=u)
        sd=r.choice([.05,.3,1]);e=r.normal(0,sd,len(t)); w.sig[n]=(t,y+e*((t>=u) if still else 1));w.true[n]=[u]
    w.step(r,'Cmd',[at-r.uniform(.02,.5)],1,0,f=50);w.step(r,'Late',[at+r.uniform(.02,.5)],1,0,f=50);w.states|={'Cmd','Late'};w.quiet(r,3);return w
K={'slow process':slowproc,'manoeuvre 10 s, to 20 changes, 10 others':manoeuvre(10,20,10),'manoeuvre 4 s, to 4, 20 others':manoeuvre(4,4,20),'manoeuvre 20 s, to 15, 20 others':manoeuvre(20,15,20),'manoeuvre peaked 6 s, to 6, 30 others':manoeuvre(6,6,30,False),'slow one side':slowside,'smoothed copy':smooth,'two clocks':clocks,'counter':counter,'mode with the cause':modecause,'back after 2 s':back2,'60 of which 20 together':group20,'second order':second,'quantised':quant,'telegraph states':telegraph,'irregular, holes':holes1,'no jump':nojump,'jump there':jumpthere,'double step':double,'lag chain':chain,'quasi periodic':quasi}
def ask(w):
    s=Source(signal=lambda i:w.sig[i.split('/',1)[1]],signals=lambda q:{n:None for n in w.sig if w.files.get(n,'A')==q},discrete=lambda i:i.split('/',1)[1] in w.states)
    return H.why_here(s,H.Asked('A/S',w.a,w.b,runs=sorted({'A',*w.files.values()})))
def judge(w,r):
    bad=[];j=r['jump'];G=[(g,x) for g in H.GROUPS for x in r[g]]
    if r['about']['id']!='A/S': bad.append('OTHER')
    if w.nojump: return ([f"JUMP-NONE k{w.kind} {j['kind']}"] if j else []),G
    if not j and r['none']=='none' and r.get('nearest') is not None and w.a<=r['nearest']<=w.b: return ['CONTRADICTION nearest inside'],G
    if not j: return [f"NO-JUMP {r['none']} k{getattr(w,'kind','')}"],G
    at=min(w.true['S'],key=lambda u:abs(u-j['t'])) 
    dt=np.median(np.diff(w.sig['S'][0]))
    if not (j['lo']-dt<=at<=j['hi']+1e-9): bad.append(f"time-band S off {min(abs(at-j['lo']),abs(at-j['hi'])):.3f} {j['kind']}")
    for g,x in G:
        n=x['name'];T=w.true.get(n);c=x['count']
        if n in w.made:
            if g in('before','with','after'): bad.append(f'MADE {g} k{w.kind}')
            continue
        if n in w.unrel and (c['more'] or c['every']): bad.append(f"STRENGTH {n} {c['k']}/{c['n']}")
        if c['n']<3 and (c['more'] or c['every']): bad.append('STRENGTH-FEW')
        if T is None: continue
        if n in w.files:
            if g!='cannotTell': bad.append('CLOCK')
            continue
        if not T: bad.append(f'NEVER-MOVED {g}');continue
        u=min(T,key=lambda v:abs(v-x['change']['t']))
        if g=='before' and u>=at: bad.append(f'BEFORE but {u-at:+.3f} {x["change"]["kind"]}')
        if g=='after' and u<at-1e-9: bad.append(f'AFTER but {u-at:+.3f} {x["change"]["kind"]}')
    return bad,G
def one(a):
    n,i,base=a;r=np.random.default_rng([sum(map(ord,n))*7+1,base+i]);w=K[n](r)
    try: res=ask(w)
    except Exception as e: return n,i,[f'CRASH {e!r}'],{}
    b,G=judge(w,res); return n,i,b,Counter((''.join(c for c in x['name'] if not c.isdigit()),g) for g,x in G if x['name'][0]!='q')
if __name__=='__main__':
    N=int(sys.argv[1]);names=[k for k in K if len(sys.argv)<3 or any(s in k for s in sys.argv[2].split(','))];base=int(sys.argv[3]) if len(sys.argv)>3 else 0
    with ProcessPoolExecutor(2) as P:
        for n in sorted(names,key=lambda n:any(q in n for q in('man','count','mode','60 of','tele','quasi'))):
            rs=list(P.map(one,[(n,i,base) for i in range(N)],chunksize=5));bad=[x for x in rs if x[2]];tot=sum((Counter(x[3]) for x in rs),Counter())
            kinds=Counter(' '.join(t.split()[:2]) if t.split()[0] in('MADE','JUMP-NONE','NO-JUMP') else t.split()[0] for x in bad for t in {*x[2]})
            print(f'{n}: {len(bad)}/{N} = {100*len(bad)/N:.2f} %',dict(kinds),'| e.g.',[(x[1],x[2][:2]) for x in bad[:3]],'|',{f'{a}:{b}':c for (a,b),c in sorted(tot.items())},flush=True)
