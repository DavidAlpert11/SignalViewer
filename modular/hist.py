import subprocess, collections, re, sys, statistics as st, itertools, json
R='/home/user/SignalViewer'
out=subprocess.run(['git','-C',R,'log','--no-merges','--numstat','--format=@@%H|%cd|%s','--date=short','-n',sys.argv[1] if len(sys.argv)>1 else '1500'],capture_output=True,text=True).stdout
commits=[];cur=None
for l in out.splitlines():
    if l.startswith('@@'):
        h,d,s=l[2:].split('|',2);cur={'h':h,'d':d,'s':s,'f':[]};commits.append(cur)
    elif l.strip():
        a,b,p=l.split('\t');
        if a=='-':continue
        cur['f'].append((p,int(a),int(b)))
def layer(p):
    if p.startswith('backend/svcore/'):return 'svcore'
    if p.startswith('backend/app/'):return 'app'
    if p.startswith('backend/signalviewer/'):return 'pkg'
    if p.startswith('backend/tests/'):return 'pytest'
    if p.startswith('tests/e2e'):return 'e2e'
    if p.startswith('frontend/src/i18n') or p.endswith('i18n.ts') :return 'i18n'
    if p.startswith('frontend/src/store'):return 'store'
    if p.startswith('frontend/src/components'):return 'components'
    if p.startswith('frontend/src/') and '.test.' in p:return 'vitest'
    if p.startswith('frontend/src/'):return 'fe-logic'
    if p.startswith('docs/') or p.endswith('.md'):return 'docs'
    if p.startswith('tools/'):return 'tools'
    return 'other'
src=lambda p: layer(p) in('svcore','app','pkg','store','components','fe-logic','i18n')
print('commits',len(commits),commits[-1]['d'],'..',commits[0]['d'])
nf=[len(c['f']) for c in commits if c['f']]
ns=[len([1 for p,_,_ in c['f'] if src(p)]) for c in commits if any(src(p) for p,_,_ in c['f'])]
nl=[len({layer(p) for p,_,_ in c['f'] if src(p)}) for c in commits if any(src(p) for p,_,_ in c['f'])]
q=lambda x:(st.median(x),sorted(x)[int(len(x)*.75)],sorted(x)[int(len(x)*.9)],max(x))
print('files/commit med,p75,p90,max',q(nf));print('src files/commit',q(ns));print('src layers/commit',q(nl))
ch=collections.Counter();ln=collections.Counter();fix=collections.Counter()
FIX=re.compile(r'\b(fix|fixed|fixes|bug|fault|wrong|regress|again|broke|crash)',re.I)
for c in commits:
    for p,a,b in c['f']:
        ch[p]+=1;ln[p]+=a+b
        if FIX.search(c['s']):fix[p]+=1
print('\nTOP churn (commits, lines, fix-commits)')
for p,n in ch.most_common(45):print(f'{n:4d} {ln[p]:7d} {fix[p]:3d} {p}')
print('\nTOP fix files (source only)')
for p,n in [x for x in fix.most_common(200) if src(x[0])][:25]:print(f'{n:4d}/{ch[p]:4d} {p}')
pair=collections.Counter()
for c in commits:
    fs=sorted({p for p,_,_ in c['f'] if src(p)})
    if len(fs)>25:continue
    for a,b in itertools.combinations(fs,2):pair[(a,b)]+=1
print('\nTOP co-change (source pairs): n, n/min(ch)')
for (a,b),n in pair.most_common(40):print(f'{n:4d} {n/min(ch[a],ch[b]):.2f} {a}  <->  {b}')
lc=collections.Counter()
for c in commits:
    for L in {layer(p) for p,_,_ in c['f']}:lc[L]+=1
print('\nlayer in % of commits',{k:round(100*v/len(commits)) for k,v in lc.most_common()})
json.dump(commits,open('commits.json','w'))
