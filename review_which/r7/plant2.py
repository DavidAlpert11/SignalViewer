import sys,shutil,subprocess,os
R='backend/svcore/which_rule.py';Wd='backend/svcore/which_words.py'
F=[('none',R,'',''),
('K1 last time: one side told as if both',Wd,'one.append(W["from_b" if a is None else "from_a"].format','one.append(W["share"].format'),
('N1 the untried and the half tried swapped',Wd,'if (i in neither) == want] for want','if (i in neither) != want] for want'),
('N2 Hebrew: the two sides swapped',Wd,'W = WORDS["he" if lang == "he" else "en"]','W = WORDS["he" if lang == "he" else "en"]; W = {**W, "from_a": W["from_b"], "from_b": W["from_a"]} if lang == "he" else W'),
('N3 A and B numbers swapped',Wd,'a=pct(share[i]["from_a"]), b=pct(share[i]["from_b"])) for i in r.get("sides")','a=pct(share[i]["from_b"]), b=pct(share[i]["from_a"])) for i in r.get("sides")'),
('N4 share from one side',R,'"share": sum(e) / len(e) if e else None','"share": e[0] if e else None'),
('N5 the third name dropped',R,'"named": [x["input"] for x in named]','"named": [x["input"] for x in named][:2]'),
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

'''],capture_output=True,text=True); print('##',n,'\n ',q.stdout.replace('\n','\n  ')[:900],q.stderr[-300:],flush=True)
