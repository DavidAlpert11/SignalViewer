from h import *
import subprocess
from app import answer_plot as ap
rng=np.random.default_rng(int(sys.argv[1])); cases=[]
for i in range(900):
    t=np.sort(rng.uniform(0,30,60)) if i%3 else np.linspace(0,30,61); A=rng.choice([-1,1])*10**rng.uniform(-2,3); u=np.where(t<8,0,A); y=u*(1-np.exp(-np.maximum(0,t-8)))*(1+.4*np.sin(t)); 
    p=csv('p',t,u=u,y=y)
    try: _,pg=judge(p,[{'kind':'overshoot','signal':'y','ref':'u','max_pct':float(rng.choice([0,5,10,60]))},{'kind':'settle','signal':'y','ref':'u','band_pct':5,'by':float(rng.uniform(1,40))},{'signal':'y','hi':float(A*rng.uniform(.5,1.5)),'lo':float(-abs(A)*2)},{'kind':'track','signal':'y','ref':'u','pct':float(rng.choice([0,5])),'abs':float(abs(A)*rng.uniform(.05,1))}],'he' if i%2 else 'en')
    except Exception as e: print('ERR',e); continue
    for q in pg:
        a,b=q['view']; 
        if i%4==1: a,b=sorted(rng.uniform(-2,33,2)); b+=.1
        d=float(rng.choice([1,1.25,1.5,2])); lo,hi=min(y.min(),0),max(y.max(),0); m=(hi-lo)*rng.uniform(-.3,.4)
        L=[[[float(x),float(v)] if rng.random()>.02 else None for x,v in zip(t,s)] for s in ((u,y) if q['ref'] else (y,))]
        cases.append(dict(marks=q['marks'],box=dict(left=float(rng.uniform(20,90)),top=float(rng.uniform(0,30)),width=float(rng.uniform(120,1800)),height=float(rng.uniform(50,900))),d=d,step=4*d,letter=[7.2,6],view=[a,b],values=[lo-m-1e-6,hi+m+1e-6],lines=L if i%50 else []))
json.dump(cases,open('cases.json','w')); subprocess.run(['node','p.mjs'],check=True); T=json.load(open('ts.json')); diff=0; off=0
def eq(a,b):
    if isinstance(a,dict): return set(a)==set(b) and all(eq(a[k],b[k]) for k in a)
    if isinstance(a,list): return len(a)==len(b) and all(map(eq,a,b))
    if isinstance(a,(int,float)) and isinstance(b,(int,float)): return abs(a-b)<1e-3
    return a==b
ov=lo_=0
for c,g in zip(cases,T):
    B=c['box'];(t0,t1),(v0,v1)=c['view'],c['values']; x=lambda t:B['left']+(t-t0)/(t1-t0)*B['width']; y=lambda v:B['top']+(v1-v)/(v1-v0)*B['height']
    try: r=ap.place(c['marks'],ap.Geom(B,x,y,c['d'],lambda s,b:len(s)*c['letter'][0 if b else 1]*c['d'],[ap.columns([p and (x(p[0]),y(p[1])) for p in l],B['left'],B['width'],c['step']) for l in c['lines']],c['step']))
    except Exception as e: r={'err':repr(e)}
    if 'err' in g or 'err' in r or not eq(json.loads(json.dumps(r)),g['ok']):
        diff+=1
        if diff<4: print('DIFF',str(r)[:500],'\n  TS',str(g.get('ok',g))[:500]); json.dump(c,open('diff%d.json'%diff,'w'))
    else:
        l=r['labels']
        for i in range(len(l)):
            for j in range(i): ov+=ap._meets(l[i],l[j]) and l[i]['big'] and l[j]['big']
print(len(cases),'pictures, differ:',diff,'two big words over each other:',ov)
