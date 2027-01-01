import sys,shutil,subprocess,os
R='backend/svcore/which_rule.py';Wd='backend/svcore/which_words.py'
F=[('none',R,'',''),
('R1 ends agree when one of them is half',R,'min(a, b) >= HALF or (a * b','max(a, b) >= HALF or (a * b'),
('R2 share is A side only',R,'"share": sum(e) / len(e) if e else None','"share": e[0] if e else None'),
('R3 untried looked at only with twice the rest',R,'(rest >= bar if x["share"] is None','(rest >= 2 * bar if x["share"] is None'),
('R4 one-sided beside one-sided not refused',R,'if len(part) > 1 and any(','if len(part) > 2 and any('),
('R5 enough at 0.7',R,'ENOUGH, ENOUGH_KNOWN = 0.9, 0.8','ENOUGH, ENOUGH_KNOWN = 0.7, 0.6'),
('R6 smallest named dropped',R,'"named": [x["input"] for x in named]','"named": [x["input"] for x in named][:2]'),
('W1 A and B numbers swapped in the sides line',Wd,'a=pct(share[i]["from_a"]), b=pct(share[i]["from_b"])) for i in r.get("sides")','a=pct(share[i]["from_b"]), b=pct(share[i]["from_a"])) for i in r.get("sides")'),
('W2 "only together" always',Wd,'what = "only_with" if rest and rest == only else','what = "only_with" if rest else'),
('W3 none and half tried swapped',Wd,'if (i in neither) == want]','if (i in neither) != want]'),
('W4 percent of the head doubled',Wd,'def pct(v: float) -> str:\n        return f"{round(100 * v)}"','def pct(v: float) -> str:\n        return f"{round(200 * v)}"'),
('W5 "by itself" list names those that need each other',Wd,'if s["input"] in told or s.get("loose")','if s["input"] not in told or s.get("loose")'),
('W6 several said as either',Wd,'head = W["several" if not','head = W["either" if not'),
]
for n,f,a,b in F:
    shutil.rmtree('t',ignore_errors=True);shutil.copytree('base_tree','t')
    if a:
        s=open('t/'+f).read(); assert s.count(a)==1,(n,s.count(a)); open('t/'+f,'w').write(s.replace(a,b))
    q=subprocess.run([sys.executable,'-c','''
import sys;sys.dont_write_bytecode=True;sys.path.insert(0,"t/tools");sys.path.insert(0,"t/backend")
import accuracy as A
assert "r7/t/" in A.BACKEND+"/", A.BACKEND
for k in (2,3): print(k,(lambda w:(w[0],w[1],len(w[2]),str(w[2][:1])[:170]))(A.worlds(k)))
c=A._exact(); print("exact",c.ok if hasattr(c,"ok") else c)
'''],capture_output=True,text=True); print('##',n,'\n ',q.stdout.replace('\n','\n  ')[:900],q.stderr[-300:],flush=True)
