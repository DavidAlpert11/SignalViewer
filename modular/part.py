import json,collections,subprocess,re,statistics as st,sys
R='/home/user/SignalViewer'
g=json.load(open('graph_loop.py.json'));G=g['G'];size=g['size'];line=g['line']
B=[('state',39),('watch',306),('start',800),('table',958),('propose',1717),('goal',2219),('run',2371),('points',2777),('until',2943),('shown',3400)]
MOVE=json.load(open('moves.json')) if len(sys.argv)>1 else {}
def mod(n):
    if n in MOVE:return MOVE[n]
    m=B[0][0]
    for k,b in B:
        if line[n]>=b:m=k
    return m
M={n:mod(n) for n in G}
sz=collections.Counter()
for n in G:sz[M[n]]+=size[n]
tot=3752;scale=tot/sum(sz.values())   # comments and blank lines between defs go with them
sz={k:round(v*scale)+25 for k,v in sz.items()}
print('module lines (with their share of blank lines and a 25-line head):',sz)
E=collections.defaultdict(set)
for v in G:
    for w in G[v]:
        if M[v]!=M[w]:E[(M[v],M[w])].add(f'{v}->{w}')
order=[b[0] for b in B]
# cycles: pairs with edges both ways, and general cycle via DFS
mg=collections.defaultdict(set)
for (a,b) in E:mg[a].add(b)
def reach(a,seen=None):
    seen=seen if seen is not None else set()
    for b in mg[a]:
        if b not in seen:seen.add(b);reach(b,seen)
    return seen
cyc=[(a,b) for (a,b) in E if a in reach(b)]
print('edges that lie on a circle:',len(cyc))
for a,b in sorted(cyc):print('  ',a,'->',b,len(E[(a,b)]),sorted(E[(a,b)])[:8])
# replay
log=subprocess.run(['git','-C',R,'log','--no-merges','-n','1500','--format=@@%h','-p','-U0','--','backend/svcore/loop.py'],capture_output=True,text=True,errors='replace').stdout
per=[];cur=None
for l in log.split('\n'):
    if re.fullmatch(r'@@[0-9a-f]{7,12}',l):cur=set();per.append(cur)
    elif l.startswith('@@ ') and cur is not None:
        m=re.search(r'@@ [^@]*@@ ?(?:async )?(?:def|class) (\w+)',l)
        if m and m[1] in M:cur.add(M[m[1]])
per=[p for p in per if p]
rd=[sum(sz[m] for m in p) for p in per]
print('commits replayed',len(per),'modules touched: median',st.median(len(p) for p in per),'p90',sorted(len(p) for p in per)[int(len(per)*.9)])
print('lines of the files a change touches: now 3752 always; after: median',st.median(rd),'mean',round(st.mean(rd)),'p90',sorted(rd)[int(len(rd)*.9)])
print('door: names others use', )
