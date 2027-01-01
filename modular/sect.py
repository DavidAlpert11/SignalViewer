import ast,sys,collections,json,subprocess,re
R='/home/user/SignalViewer'
f=sys.argv[1];bounds=[int(x) for x in sys.argv[2].split(',')]
src=open(f'{R}/{f}',encoding='utf-8').read();t=ast.parse(src)
def sec(line):
    k=0
    for i,b in enumerate(bounds):
        if line>=b:k=i+1
    return k
defs={}
for n in t.body:
    if isinstance(n,(ast.FunctionDef,ast.ClassDef,ast.AsyncFunctionDef)):defs[n.name]=(n.lineno,n.end_lineno)
    elif isinstance(n,(ast.Assign,ast.AnnAssign)):
        for x in (n.targets if isinstance(n,ast.Assign) else [n.target]):
            if isinstance(x,ast.Name):defs[x.id]=(n.lineno,n.end_lineno)
dep=collections.Counter();ex=collections.defaultdict(set)
for n in t.body:
    s=sec(n.lineno)
    for m in ast.walk(n):
        if isinstance(m,ast.Name) and m.id in defs and isinstance(m.ctx,ast.Load):
            d=sec(defs[m.id][0])
            if d!=s:dep[(s,d)]+=1;ex[(s,d)].add(m.id)
ns=len(bounds)+1
sizes=collections.Counter(sec(i) for i in range(1,src.count('\n')+1))
print('section sizes',dict(sizes))
for (s,d),n in sorted(dep.items()):print(f'section {s} uses section {d}: {n} refs, {len(ex[(s,d)])} names',sorted(ex[(s,d)])[:14])
# commits: sections touched (by current function names)
log=subprocess.run(['git','-C',R,'log','--no-merges','-n','1500','--format=@@%h','-p','-U0','--',f],capture_output=True,text=True,errors='replace').stdout
per=[];cur=None
for l in log.split('\n'):
    if l.startswith('@@') and len(l)<14 and ' ' not in l:cur=set();per.append(cur)
    elif l.startswith('@@ ') and cur is not None:
        m=re.search(r'@@ [^@]*@@ ?(?:async )?(?:def|class) (\w+)',l)
        if m and m[1] in defs:cur.add(sec(defs[m[1]][0]))
        elif not m: cur.add(-1)
per=[p for p in per if p]
c=collections.Counter(len(p-{-1}) for p in per)
print('commits',len(per),'sections touched per commit (named functions only):',sorted(c.items()))
print('which section',collections.Counter(s for p in per for s in p))
