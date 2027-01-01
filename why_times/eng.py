"""The same questions to either engine: ENG=old (main, f56087e58) or new (agent/why-times)."""
import sys,os,json
sys.dont_write_bytecode=True
R={'old':'/home/user/signalviewer','new':'/home/user/signalviewer/.claude/worktrees/agent-aaf61020c9d49c0f5'}[os.environ.get('ENG','new')]
sys.path[:0]=[R+'/backend',R+'/tools'] 
import numpy as np
from svcore import jumps as J, jump_here as H
assert H.__file__.startswith(R+'/backend'),H.__file__
N='/home/user/signalviewer/.claude/worktrees/agent-aaf61020c9d49c0f5/tools'
def ask(sig,a,b,at,states=()):
    f={n:J.find(t,y,n in states,max(1.,(b-a)/2)) for n,(t,y) in sig.items()}; s=f.pop('S')
    return H.answer(H.Asked('S',a,b,at),'S',s,f,{n:n for n in f},{n:0 for n in sig},[])
def stands(r): return {x['name']:(g,x) for g in H.GROUPS for x in r[g]}
