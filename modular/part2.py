import json,collections,subprocess,re,statistics as st,sys,itertools
R='/home/user/SignalViewer'
g=json.load(open('graph_loop.py.json'));G=g['G'];size=g['size'];line=g['line']
B=[('state',39),('watch',306),('start',800),('table',958),('propose',1717),('goal',2219),('run',2371),('points',2777),('until',2943),('shown',3400)]
def theme(n):
    m=B[0][0]
    for k,b in B:
        if line[n]>=b:m=k
    return m
users=collections.defaultdict(set)
for v in G:
    for w in G[v]:users[w].add(v)
log=subprocess.run(['git','-C',R,'log','--no-merges','-n','1500','--format=@@%h','-p','-U0','--','backend/svcore/loop.py'],capture_output=True,text=True,errors='replace').stdout
per=[];cur=None
for l in log.split('\n'):
    if re.fullmatch(r'@@[0-9a-f]{7,12}',l):cur=set();per.append(cur)
    elif l.startswith('@@ ') and cur is not None:
        m=re.search(r'@@ [^@]*@@ ?(?:async )?(?:def|class) (\w+)',l)
        if m and m[1] in G:cur.add(m[1])
per=[p for p in per if p]
def trial(order,show=False):
    L={n:order.index(theme(n)) for n in G}
    ch=True
    while ch:
        ch=False
        for f in G:
            m=min([L[f]]+[L[u] for u in users[f]])
            if m<L[f]:L[f]=m;ch=True
    sz=collections.Counter()
    for n in G:sz[order[L[n]]]+=size[n]
    scale=3752/sum(sz.values());sz={k:round(v*scale)+25 for k,v in sz.items()}
    rd=[sum(sz[m] for m in {order[L[f]] for f in p}) for p in per]
    moved=sum(1 for n in G if order[L[n]]!=theme(n))
    r=(st.median(rd),round(st.mean(rd)),max(sz.values()),moved)
    if show:
        print('order (each part may import only those before it):',order);print('lines:',{k:sz.get(k,0) for k in order})
        print('names that leave their section for a lower part:',moved)
        nt=[len({order[L[f]] for f in p}) for p in per]
        print('commits replayed',len(per),'| parts touched: median',st.median(nt),'p90',sorted(nt)[int(len(nt)*.9)])
        print('lines of the files one change touches: now 3752; after: median',r[0],'mean',r[1],'p90',sorted(rd)[int(len(rd)*.9)])
        json.dump({n:order[L[n]] for n in G},open('loop_parts.json','w'),indent=0)
    return r
best=None
names=[b[0] for b in B]
fixed=['state'];rest=[n for n in names if n!='state']
import random;random.seed(1)
cands=[['state','goal','points','start','propose','table','run','watch','until','shown']]
for _ in range(3000):
    r=rest[:];random.shuffle(r);cands.append(fixed+r)
for o in cands:
    r=trial(o)
    key=(r[1]+r[2]/4)
    if best is None or key<best[0]:best=(key,o,r)
print(best);trial(best[1],True)
