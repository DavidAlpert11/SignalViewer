import json,collections,statistics as st,subprocess,os
R='/home/user/SignalViewer'
tm=json.load(open(R+'/tools/test_map.json'));tl=json.load(open(R+'/tools/test_layers.json'))
sec={k+'.py':v['s'] for k,v in tl['backend'].items()}
T=tm['tests'];tot=sum(sec.values());print('test files',len(T),'total s',round(tot))
commits=json.load(open('commits.json'));ch=collections.Counter(p for c in commits for p,_,_ in c['f'])
rows=[]
for f,fn in tm['files'].items():
    allt=set(fn.get('*',()))
    s=sum(sec.get(T[t],0) for t in allt)
    per=[(len(v),sum(sec.get(T[t],0) for t in v),k) for k,v in fn.items() if k!='*']
    med=st.median([p[0] for p in per]) if per else 0
    meds=st.median([p[1] for p in per]) if per else 0
    p=R+'/backend/'+f
    n=sum(1 for _ in open(p,encoding='utf-8')) if os.path.exists(p) else 0
    rows.append((ch['backend/'+f],f,n,len(allt),round(s),med,round(meds),max(per)[2] if per else '',max(per)[0] if per else 0))
print('file-level: tests a whole-file (outside-function) change brings; fn-median = tests one function brings')
print('churn file lines testfiles secs fnMedTests fnMedSecs widestFn n')
for r in sorted(rows,reverse=True)[:40]:print(*r)
print('\nwidest by test files:')
for r in sorted(rows,key=lambda r:-r[3])[:25]:print(*r)
# weighted
w=[(r[0]*r[5],r) for r in rows]
a=[r[3] for r in rows];b=[r[5] for r in rows]
print('median testfiles per file',st.median(a),'median per function',st.median(b))
