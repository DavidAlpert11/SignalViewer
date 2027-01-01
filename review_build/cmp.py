import re
P={"linux":("163161399142","164204693154"),"mac":("163161399159","164204378315"),"win-installer":("163161399311","164204378236"),"win-portable":("163161399311","164204378268")}
n=lambda s:re.sub(r"[-_.]+","-",s).lower()
def rd(j):
    t=open(j+".log",encoding="utf-8",errors="replace").read(); t=re.sub(r"\x1b\[[0-9;]*m","",t)
    pip=[]; uv={}
    for m in re.finditer(r"Successfully installed (.*)",t):
        pip.append({n(a):b for a,b in (x.rsplit("-",1) for x in m[1].split())})
    for m in re.finditer(r"Z\s+\+ (\S+)==(\S+)",t): uv[n(m[1])]=m[2]
    return pip,uv
for k,(o,w) in P.items():
    po,uo=rd(o); pw,uw=rd(w)
    big=max(po,key=len)
    print(k,"old pip lists",[len(x) for x in po],"new pip",[len(x) for x in pw],"uv",len(uw))
    env={}
    for x in po[:2]: env.update(x)
    print("  build env diff:",{a:(env.get(a),uw.get(a)) for a in env.keys()|uw.keys() if env.get(a)!=uw.get(a)})
    if "portable" in k:
        a=po[2] if len(po)>2 else po[-1]; b=pw[-1]
        print("  portable's own libs",len(a),len(b),{q:(a.get(q),b.get(q)) for q in a.keys()|b.keys() if a.get(q)!=b.get(q)})
