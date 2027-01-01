import json, os, subprocess, sys, re, time
S=os.path.dirname(os.path.abspath(__file__)); WT=S+'/wt'; R='/home/user/SignalViewer'
m=json.load(open(R+'/tools/test_map.json')); L=json.load(open(R+'/tools/test_layers.json'))['backend']; T=m['tests']
def near(f,fn,cap=45):
    return [T[i] for i in m['files'][f][fn] if L.get(T[i][:-3],{}).get('s',99)<=cap]
B='backend/'
M=[ # id, file, old, new, tests
('M01 decimate: max of a bin lost',B+'svcore/decimate.py','            imax = blk.argmax(axis=1)','            imax = blk.argmin(axis=1)',('svcore/decimate.py','_minmax_indices')),
('M02 stats: std with N-1',B+'svcore/ops.py','        var = float(seg.var())','        var = float(seg.var(ddof=1))',('svcore/ops.py','_stats_of')),
('M03 stats: time-weighted mean becomes plain',B+'svcore/ops.py','        mean = float(np.dot(w, seg) / sw)','        mean = float(seg.mean())',('svcore/ops.py','_stats_of')),
('M04 units: m/s per second -> m/s/s',B+'svcore/units.py','    return f"{u}²" if u.endswith("/s")','    return f"{u}/s" if u.endswith("/s")',('svcore/units.py','per_second')),
('M05 units: offset dropped (degC/K)',B+'svcore/units.py','    return np.asarray(y, dtype=np.float64) * c[0] + c[1]','    return np.asarray(y, dtype=np.float64) * c[0]',('svcore/units.py','convert')),
('M06 compare: maxAt is the first sample',B+'svcore/compare.py','"maxAt": float(u[k])','"maxAt": float(u[0])',('svcore/compare.py','_judge')),
('M07 compare: meanDiff is the median',B+'svcore/compare.py','"meanDiff": float(np.mean(d))','"meanDiff": float(np.median(d))',('svcore/compare.py','metrics')),
('M08 conditions: stretch ends one sample early',B+'svcore/conditions.py','        out = [(float(t[a]), end_t(b)) for a, b in zip(starts, ends)]','        out = [(float(t[a]), end_t(b - 1)) for a, b in zip(starts, ends)]',('svcore/conditions.py','stretches')),
('M09 step: onset band 20 % instead of 2 %',B+'svcore/stepinfo.py','    band = max(0.02 * abs(step), 4 * noise)','    band = max(0.2 * abs(step), 4 * noise)',('svcore/stepinfo.py','detect_onset')),
('M10 window stats: weights all 1',B+'svcore/windowstats.py','        w[f] = wf','        w[f] = 1.0',('svcore/windowstats.py','_weighted')),
('M11 sweeps select: a brush dragged downwards keeps nothing',B+'svcore/sweep/select.py','                lo, hi = min(float(a), float(b)), max(float(a), float(b))','                lo, hi = float(a), float(b)',('svcore/sweep/select.py','column_mask')),
('M12 sweeps groups: a rule keeps everything',B+'svcore/sweep/groups.py','        m &= _keeps(f, np.asarray(c, dtype=float))','        m |= _keeps(f, np.asarray(c, dtype=float))',('svcore/sweep/groups.py','rule_mask')),
('M13 sweeps density: the largest value falls in the missing cell',B+'svcore/sweep/density.py','            c[v == edges[-1]] = k - 1','            c[v == edges[-1]] = k',('svcore/sweep/density.py','cells')),
('M14 csv: decimal comma taken though points exist',B+'svcore/csv_loader.py','    return comma > 0 and point == 0','    return comma > 0',('svcore/csv_loader.py','detect_decimal_comma')),
('M15 quats: NED velocity read as ENU',B+'svcore/quats.py','        return got, False','        return got, True',('svcore/quats.py','velocity_ned')),
('M16 filter: design cut-off not corrected',B+'svcore/ops.py','    wc = w / k if filter_type == "lowpass" else w * k','    wc = w',('svcore/ops.py','zero_phase_design_cutoff')),
('M17 moving average: window one sample short on the right',B+'svcore/ops.py','    hi = np.clip(idx + half_r + 1, 0, n)\n    cnt','    hi = np.clip(idx + half_r, 0, n)\n    cnt',('svcore/ops.py','moving_average')),
('M18 ulog: time in ms instead of us',B+'svcore/ulog_loader.py','dtype=np.float64) * 1e-6','dtype=np.float64) * 1e-3',('svcore/ulog_loader.py','*')),
('M19 mcap: time ns scaled wrong',B+'svcore/mcap_loader.py','dtype=np.int64) - t0) * 1e-9','dtype=np.int64) - t0) * 1e-6',('svcore/mcap_loader.py','*')),
('M20 tlog: degE7 scaled 1e-5',B+'svcore/tlog_loader.py','"degE7": ("deg", 1e-7)','"degE7": ("deg", 1e-5)',('svcore/tlog_loader.py','*')),
('G4 run.py listens on every interface','run.py','uvicorn.Config(app, host="127.0.0.1"','uvicorn.Config(app, host="0.0.0.0"',['test_launcher.py','test_run_port.py','test_splash.py','test_local_only.py']),
('G6 formula: attributes allowed',B+'svcore/formula.py','        raise FormulaError("This kind of expression is not allowed.")','        if isinstance(node, (ast.Attribute, ast.Subscript)):\n            continue\n        raise FormulaError("This kind of expression is not allowed.")',('svcore/formula.py','check')),
('G5 atomic: written straight into the file',B+'svcore/atomic.py','    tmp = _tmp_for(path)\n    try:\n        yield tmp\n        _sync(tmp)','    tmp = _tmp_for(path)\n    try:\n        yield path\n        return\n        _sync(tmp)',('svcore/atomic.py','atomic_path')),
('G3 export: 6 significant digits',B+'svcore/subset.py','fmt="%.10g")','fmt="%.6g")',('svcore/subset.py','write')),
]
only=sys.argv[1:] 
out=open(S+'/mut.log','a')
for name,f,old,new,tests in M:
    if only and not any(name.startswith(o) for o in only): continue
    p=WT+'/'+f; src=open(p,encoding='utf-8').read()
    if src.count(old)<1: print(name,'OLD NOT FOUND',file=out,flush=True); continue
    if isinstance(tests,tuple):
        d=m['files'].get(tests[0],{})
        ts=near(tests[0],tests[1]) if tests[1] in d else []
    else: ts=[t for t in tests if os.path.exists(WT+'/backend/tests/'+t)]
    open(p,'w',encoding='utf-8').write(src.replace(old,new,1))
    t0=time.time()
    try:
        r=subprocess.run([sys.executable,'-m','pytest','-q','-p','no:cacheprovider','-p','no:xdist','--no-header','-rf','--tb=no',*['tests/'+t for t in ts]],cwd=WT+'/backend',capture_output=True,text=True,timeout=900)
        o=r.stdout
    except subprocess.TimeoutExpired as e: o='TIMEOUT '+str(e.stdout)[-500:]
    finally: open(p,'w',encoding='utf-8').write(src)
    failed=re.findall(r'^(?:FAILED|ERROR) tests/(\S+?)::(\S+)',o,re.M)
    files=sorted({a for a,b in failed})
    print(json.dumps({'mutant':name,'ran':ts,'seconds':round(time.time()-t0),'failing_files':files,'failing_tests':len(failed),'tail':o.strip().splitlines()[-1:] ,'names':[a+'::'+b for a,b in failed][:12]}),file=out,flush=True)
