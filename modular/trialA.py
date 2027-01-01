"""one changed constant / import line in each hot file: the test files `arch.py tests` brings, before and after"""
import subprocess,json,sys,os,re
WT='/tmp/claude-0/s/361628689404/scratchpad/modular/wt'
tl=json.load(open(WT+'/tools/test_layers.json'));sec={'tests/'+k+'.py':v['s'] for k,v in tl['backend'].items()}
sys.path.insert(0,WT+'/tools');import arch
CASES=[('backend/svcore/loop.py',r'^MAX_ROUNDS_UNSAID\b'),('backend/svcore/loop.py',r'^LOOK_AGAIN_S\b'),('backend/svcore/loop.py',r'^STOP_STATES\b'),('backend/svcore/loop.py',r'^from svcore\.atomic import'),
 ('backend/svcore/chain.py',r'^DEFAULTS\b'),('backend/svcore/sweeps_common.py',r'^[A-Z_]{4,} = '),('backend/app/store.py',r'^[A-Z_]{4,} = '),('backend/signalviewer/study.py',r'^[A-Z_]{4,} = '),
 ('backend/svcore/study.py',r'^[A-Z_]{4,} = '),('backend/app/common.py',r'^[A-Z_]{4,} = '),('backend/svcore/analysis.py',r'^[A-Z_]{4,} = '),('backend/svcore/csv_loader.py',r'^[A-Z_]{4,} = '),('backend/app/reportparts_base.py',r'^[A-Z_]{4,} = ')]
tot=[0,0,0,0]
for f,pat in CASES:
    p=os.path.join(WT,f);src=open(p,encoding='utf-8').read();rows=src.split('\n')
    i=next((k for k,r in enumerate(rows) if re.search(pat,r)),None)
    if i is None:print('no line',f,pat);continue
    keep=rows[i];rows[i]=keep+'  # trial';open(p,'w',encoding='utf-8').write('\n'.join(rows))
    res=[]
    for narrow in ('', '1'):
        if narrow:os.environ['SV_NARROW']='1'
        else:os.environ.pop('SV_NARROW',None)
        back=arch.touched('HEAD')[0]
        res.append((len(back),round(sum(sec.get(t,0) for t in back))))
    open(p,'w',encoding='utf-8').write(src)
    print(f"{f.split('/',1)[1]:32s} {keep[:38]:38s} files {res[0][0]:4d} -> {res[1][0]:4d}   measured s {res[0][1]:5d} -> {res[1][1]:5d}")
    tot[0]+=res[0][0];tot[1]+=res[1][0];tot[2]+=res[0][1];tot[3]+=res[1][1]
print('sum',tot)
