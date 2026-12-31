import sys,random
sys.path.insert(0,'/home/claude/sv-why/backend')
from svcore import which_input as W
F={'one':(lambda v:v['p5']*1.0,{'p5'}),'and':(lambda v:v['p3']*v['p9']*1.0,{'p3','p9'}),'or':(lambda v:float(v['p3'] or v['p9']),{'p3','p9'}),'add':(lambda v:.7*v['p1']+.3*v['p2'],{'p1','p2'})}
def go(K,sig,kind,N,out=False,mode='flat',lost=False):
    names=[f'p{i}' for i in range(K)]; a={**{n:0 for n in names},'seed':1}; b={**{n:1 for n in names},'seed':1}
    f,cul=F[kind]
    if mode=='many':   # many small real effects beside the large one
        f=lambda v:v['p5']+sum(.04*v[f'p{i}'] for i in range(K) if i!=5); cul=set(names)
    ans=wrong=0
    for t in range(N):
        def val(v):
            r=random.Random(f"{t}{W.key(v)}"); g=r.gauss(0,1)
            if out and r.random()<.05: g*=10
            s=sig*((v['p7']!=v['p5']) if mode=='dep' else (1+3*v['p7']) if mode=='dep2' else 1)
            return f(v)+s*g
        d=W.design(a,b,seeds=('seed',),pool=(1,2,3))
        gone={W.key(v) for s,k,v in d.checks if (s,k) in (('a',2),('b',1))} if lost else set()
        run=lambda v: W.Got(None,'x') if W.key(v) in gone else W.Got(val(v))
        x=W.investigate(d,lambda vs:[run(v) for v in vs],run(a).value,run(b).value)
        if x['state']!='done': continue
        ans+=1; n=set(x['answer']['named']); wrong+=bool(n-cul)
    return ans,wrong
def table(N,Ks=(6,8,14,24),sigs=(.05,.1,.15,.2),outs=(False,True),kinds=('one','and','or','add')):
    tot={}
    for K in Ks:
        for s in sigs:
            for o in outs:
                A=Wr=0
                for kind in kinds:
                    if K<10 and kind in('and','or'): continue
                    x,y=go(K,s,kind,N,o); A+=x; Wr+=y
                print(f"K{K} s{s}{' out' if o else ''}: answered {A} wrong {100*Wr/max(1,A):.2f}%",flush=True)
def special(N,K=14):
    for mode,sigs in (('dep',(.1,.3,1.0)),('dep2',(.05,.1)),('many',(.05,.1))):
        for s in sigs:
            x,y=go(K,s,'one',N,mode=mode); print(mode,s,'answered',x,'of',N,'wrong',y,f'{100*y/max(1,x):.2f}%',flush=True)
    for s in (.1,.15,.2):
        x,y=go(K,s,'one',N,lost=True); print('lost',s,'answered',x,'wrong',y,f'{100*y/max(1,x):.2f}%',flush=True)
