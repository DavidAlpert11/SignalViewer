import json,os,subprocess,sys,re,time
S=os.path.dirname(os.path.abspath(__file__)); R='/home/user/SignalViewer'
exec(open(S+'/mut.py').read().split("only=sys.argv")[0])
L2=json.load(open(R+'/tools/test_layers.json'))['backend']
def g(pat,cap=40):
    o=subprocess.run('grep -l "%s" backend/tests/test_*.py'%pat,shell=True,capture_output=True,text=True,cwd=R).stdout.split()
    return [x.split('/')[-1] for x in o if L2.get(x.split('/')[-1][:-3],{}).get('s',0)<=cap]
W={'M06':g('maxAbsDiff\\|fidelity\\|rmsDiff'),'M07':g('maxAbsDiff\\|fidelity\\|rmsDiff'),'M09':g('stepinfo\\|step_info\\|riseTime\\|rise_time\\|onset'),
   'M11':g('sweep.*select\\|ranges'),'M13':g('density\\|parallel'),'M14':g('decimal'),
   'G4':g('run\\.py\\|uvicorn\\|127\\.0\\.0\\.1',cap=25)}
out=open(S+'/mut2.log','a')
for name,f,old,new,tests in M:
    k=name.split()[0]
    if k not in W or (sys.argv[1:] and k not in sys.argv[1:]): continue
    ts=W[k]; p=WT+'/'+f; src=open(p,encoding='utf-8').read()
    open(p,'w',encoding='utf-8').write(src.replace(old,new,1)); t0=time.time()
    try:
        o=subprocess.run([sys.executable,'-m','pytest','-q','-p','no:cacheprovider','-p','no:xdist','--no-header','-rf','--tb=no',*['tests/'+t for t in ts]],cwd=WT+'/backend',capture_output=True,text=True,timeout=1200).stdout
    except subprocess.TimeoutExpired as e: o='TIMEOUT'
    finally: open(p,'w',encoding='utf-8').write(src)
    failed=re.findall(r'^(?:FAILED|ERROR) tests/(\S+?)::(\S+)',o,re.M)
    print(json.dumps({'mutant':name,'ran':ts,'seconds':round(time.time()-t0),'failing_files':sorted({a for a,b in failed}),'failing_tests':len(failed),'tail':o.strip().splitlines()[-1:],'names':[a+'::'+b for a,b in failed][:12]}),file=out,flush=True)
