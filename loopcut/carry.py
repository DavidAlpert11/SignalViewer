import json,ast,collections,heapq,sys
sys.path.insert(0,'tools');import layers
m=json.load(open('/tmp/claude-0/s/361628689404/scratchpad/loopcut/map_main.json'));F=m['files']
# each list is in the one order of make_map (how many functions a test file runs, its name): that order back from all the lists
succ=collections.defaultdict(set);deg=collections.Counter();nodes=set()
for v in F.values():
    for l in v.values():
        nodes|=set(l)
        for a,b in zip(l,l[1:]):
            if b not in succ[a]:succ[a].add(b);deg[b]+=1
h=[x for x in nodes if not deg[x]];heapq.heapify(h);order={}
while h:
    x=heapq.heappop(h);order[x]=len(order)
    for y in succ[x]:
        deg[y]-=1
        if not deg[y]:heapq.heappush(h,y)
assert len(order)==len(nodes),'a circle in the order'
old=F['svcore/loop.py'];carried=set()
for p in 'state start goal propose watch run points shown until table'.split():
    f=f'svcore/rounds/loop_{p}.py';fns={n.name for n in ast.walk(ast.parse(open('backend/'+f).read())) if isinstance(n,ast.FunctionDef)}&set(old)
    carried|=fns
    F[f]={k:old[k] for k in sorted(fns)}
    F[f]={'*':sorted({t for k in fns for t in old[k]},key=order.get)[:12],**F[f]}
assert carried==set(old)-{'*'},set(old)-carried
F['svcore/loop.py']={'*':old['*']}
F['svcore/door.py']=F['svcore/launcher.py'];F['svcore/launcher.py']={'*':F['svcore/launcher.py']['*']}
text='{"tests": '+layers.flat(m['tests'])+',\n"files": {\n'+',\n'.join(f'{json.dumps(f)}: {layers.flat({k:v[k] for k in sorted(v)})}' for f,v in sorted(F.items()))+'\n}}\n'
open('tools/test_map.json','w',newline='\n').write(text)
