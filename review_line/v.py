# verdicts: first commit against the mended one, same files, several stretches
import sys,json,subprocess,os
D='/tmp/claude-0/s/361628689404/scratchpad/review_line/'
if len(sys.argv)>1:
    sys.path.insert(0,D+sys.argv[1]+'/backend'); import contextlib
    from app.checks import run_checks
    import numpy as np
    rng=np.random.default_rng(3); out=[]
    for i in range(200):
        t=np.arange(0,100.,.1); S=(np.sin(t/rng.uniform(2,9))>0).astype(int); A=rng.uniform(-9,9); u=A*(np.sin(t/7)>0)+.0; y=np.convolve(u,np.ones(9)/9,'same')*rng.uniform(.9,1.2)+rng.normal(0,.05*abs(A),1000)
        if i%10==0: y[rng.integers(0,1000,40)]=np.nan
        p=D+'v.csv'; np.savetxt(p,np.column_stack([t,u,y,S]),delimiter=',',header='Time,u,y,S',comments='')
        w={'during':{'state':'S','value':1}}; C=[dict(kind='overshoot',signal='y',ref='u',max_pct=float(rng.uniform(0,60))),dict(kind='settle',signal='y',ref='u',band=float(rng.uniform(.1,3)),by=float(rng.uniform(1,9))),dict(kind='rise',signal='y',ref='u',within=2),dict(kind='sserror',signal='y',ref='u',max=.5,last=1),dict(kind='rate',signal='y',max=float(rng.uniform(1,300))),dict(kind='track',signal='y',ref='u',abs=float(rng.uniform(.1,12)),pct=float(rng.choice([0,20]))),dict(signal='y',lo=float(-rng.uniform(1,12)),hi=float(rng.uniform(1,12)))]
        with contextlib.redirect_stdout(sys.stderr): r=run_checks(p,[{**c,**x} for c in C for x in (w,{})])['results']
        out.append([(x['status'],x.get('value'),x.get('violations')) for x in r])
    print(json.dumps(out)); sys.exit()
o=[json.loads(subprocess.run([sys.executable,'v.py',k],capture_output=True,text=True).stdout.strip().splitlines()[-1]) for k in('first','new')]
a=[x for r in o[0] for x in r]; b=[x for r in o[1] for x in r]
print(len(a),'verdicts; status differs:',sum(x[0]!=y[0] for x,y in zip(a,b)),'value differs:',sum(x!=y for x,y in zip(a,b)),{s:sum(x[0]==s for x in a) for s in('pass','fail','skipped','error')})
