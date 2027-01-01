import json,collections,re,subprocess,sys
R='/home/user/SignalViewer'
def layer(p):
    for pre,n in (('backend/svcore/','svcore'),('backend/app/','app'),('backend/signalviewer/','pkg'),('backend/tests/','pytest'),('tests/e2e','e2e'),('frontend/src/i18n','i18n'),('frontend/src/store','store'),('frontend/src/components','comp'),('frontend/src/','fe'),('docs/','docs'),('tools/','tools')):
        if p.startswith(pre):
            if n=='fe' and '.test.' in p:return 'vitest'
            if n=='fe' and p.endswith('.css'):return 'css'
            return n
    return 'docs' if p.endswith('.md') else 'other'
SRC={'svcore','app','pkg','store','comp','fe','i18n','css'}
C=json.load(open('commits.json'))
def size(h,p):
    o=subprocess.run(['git','-C',R,'show',f'{h}:{p}'],capture_output=True,text=True,errors='replace').stdout
    return o.count('\n')
def show(c):
    L=collections.Counter(layer(p) for p,_,_ in c['f'])
    src=[(p,a+b) for p,a,b in c['f'] if layer(p) in SRC]
    read=sum(size(c['h'],p) for p,_ in src); chg=sum(n for _,n in src)
    big=sorted(((size(c['h'],p),n,p) for p,n in src),reverse=True)[:3]
    print(f"{c['h'][:8]} files {len(c['f'])} src {len(src)} layers {len(set(L)&SRC)} srcLinesChanged {chg} linesOfFilesTouched {read} ratio {read//max(chg,1)} | {dict(L)}\n   {c['s'][:150]}\n   biggest: {[(s,n,p.split('/')[-1]) for s,n,p in big]}")
    return len(src),len(set(L)&SRC),chg,read
if __name__=='__main__':
    pats=sys.argv[1:]
    for pat in pats:
        print('==',pat)
        for c in [c for c in C if re.search(pat,c['s'],re.I) and any(layer(p) in SRC for p,_,_ in c['f'])][:6]:
            print(c['h'][:8],len(c['f']),c['s'][:140])
