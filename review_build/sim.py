# walk build.yml's jobs with chosen results; success() both ways GitHub could mean it: over all ancestors (its documented chain) / direct needs only
import subprocess,yaml,re
doc=yaml.safe_load(subprocess.run("git -C /home/user/SignalViewer show agent/build-fast:.github/workflows/build.yml",shell=True,capture_output=True,text=True).stdout)
J=doc["jobs"]; nd=lambda j:[J[j].get("needs")] if isinstance(J[j].get("needs"),str) else J[j].get("needs") or []
def anc(j,s=None):
    s=set() if s is None else s
    for n in nd(j):
        if n not in s: s.add(n); anc(n,s)
    return s
def run(force,publish,pypi=True,cancel=False,direct=False):
    r={}
    def go(j):
        if j in r: return r[j]
        for n in nd(j): go(n)
        c=str(J[j].get("if","")).replace("${{","").replace("}}","").strip()
        ok=all(r.get(a,"?")=="success" for a in (nd(j) if direct else anc(j)))
        has=re.search(r"(success|failure|cancelled|always)\(\)",c)
        e=c or "True"
        e=re.sub(r"needs\.([\w-]+)\.result",lambda m:repr(r[m[1]]),e)
        e=e.replace("needs.plan.outputs.publish",repr(publish)).replace("vars.PYPI_PUBLISH",repr("true" if pypi else ""))
        e=e.replace("!cancelled()",str(not cancel)).replace("&&"," and ").replace("||"," or ")
        go_=eval(e) and (has or ok)
        r[j]=force.get(j,"success") if go_ else "skipped"
        return r[j]
    for j in J: go(j)
    return r
pub=("preview","release","pypi-publish")
def show(t,**k):
    for d in (False,True):
        x=run(**k,direct=d); print(f"{t:46}{'direct ' if d else 'chain  '}",{p:x[p] for p in pub},"skipped:",[j for j in x if x[j]=='skipped' and j not in pub])
for pb in ("release","preview","no"): show("all green, publish="+pb,force={},publish=pb)
bad=[]
for j in J:
    if j in pub: continue
    for how in ("failure","cancelled","skipped"):
        for d in (False,True):
            x=run({j:how},"release",direct=d)
            if x["release"]=="success" or x["pypi-publish"]=="success": bad.append((j,how,"direct" if d else "chain",{p:x[p] for p in pub}))
            y=x["preview"]
            if how=="failure" and not d: print(f"  {j:24} red -> preview {y}, release {x['release']}")
print("a release/pypi in spite of a red job:",bad)
for j in ("preview","release"): print(j,"red ->",{p:run({j:"failure"},"release")[p] for p in pub})
print("jobs started at once:",len(J))
