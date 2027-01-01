import sys,ast,re;T=sys.argv[1];sys.path.insert(0,T+'/tools')
import os,glob,arch,layers
def sh(*a):  # no git here: the files as they are
    pats=[x for x in a[2:] if not x.startswith('-')]
    return '\n'.join(sorted({os.path.relpath(os.path.join(d,f),T) for p in pats for d,_,fs in os.walk(T+'/'+p) for f in fs if '__pycache__' not in d}))
arch.sh=sh;rows=layers.load()['backend']
def home(n):
    for f in [T+'/backend/svcore/loop.py',*glob.glob(T+'/backend/svcore/rounds/*.py')]:
        M=(tt:=ast.parse(open(f).read())).body
        for x in ast.walk(tt):
            if isinstance(x,ast.FunctionDef) and x.name==n:return f,x.body[-1].lineno
            if x in M and isinstance(x,ast.AnnAssign) and getattr(x.target,'id','')==n or x in M and isinstance(x,ast.Assign) and getattr(x.targets[0],'id','')==n:return f,x.lineno
res={}
fn=sys.argv[2:]
if fn==['ALL']:fn=sorted({x.name for x in ast.walk(ast.parse(open('loop_main.py').read())) if isinstance(x,ast.FunctionDef)})
for n in fn:
    f,l=home(n);f=os.path.relpath(f,T)
    arch.changed=lambda ref:{f:{l}}
    b=sorted(arch.touched('x')[0]);near=arch.nearness(b,[f]);import quick_check as q
    run,left,cost=q.pick(b,[f],rows,near)
    print(n,os.path.basename(f),open(T+'/'+f).read().count('\n'),'lines |',len(b),'files',round(sum(cost[x] for x in b)),'s | --fast',len(run),round(sum(cost[x] for x in run)),hash(tuple(map(str,b+run))) if 0 else '|'.join(b)[:0])
    res[n]=(b,run)
import json;json.dump(res,open(f'bring_{os.path.basename(T)}.json','w'))
