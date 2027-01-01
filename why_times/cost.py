import sys,os
R='/home/user/signalviewer/.claude/worktrees/agent-a00215d3eb27abf38'
sys.dont_write_bytecode=True; sys.path[:0]=[R+'/tools',R+'/backend']
import numpy as np
from svcore import jump_here as H
if sys.argv[1]=='with':
    oo=H.order
    def o(p,s,dp,ds):
        d=min(dp or ds,ds or dp); g=oo(p,s,dp,ds)
        return ('with','') if g[0] in('before','after') and p.lo<p.hi and s.lo<s.hi and max(p.hi-s.lo,s.hi-p.lo)<=2.001*d and 'gap' not in(p.why,s.why) else g
    H.order=o
import accuracy_why as W
from collections import Counter
names=[n for n in W.cases() if n in('steps, alone, noise 0%','steps, alone, noise 10%','ramps, alone, noise 0%','ramps, alone, noise 5%','S-shaped rises, no noise','7 jumps, P before each and 5 times more, 29 unrelated')]
g=W.run(names,600,start=500,workers=2)
for n in names: print(sys.argv[1],n,"of",len(g[n]),'false',sum(bool(x[1]) for x in g[n]),dict(Counter(str(x[4])[:60] for x in g[n]).most_common(5)))
