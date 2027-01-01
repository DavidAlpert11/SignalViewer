"""The 102 (and the 45 alone) asked again of the new engine, as on the plot; rows, steps and words."""
from eng import *
A=json.load(open('/tmp/claude-0/s/942124071852/scratchpad/spread/answers.json'))
from signalviewer.investigation import open_files
_o={}
def op(f):
    if f not in _o:
        st,rec=open_files([os.path.join(R,'examples',f)]); _o[f]=(st._source(),rec[0]._id)
    return _o[f]
def before(x,y):
    if y[2]=='ASKED': return x[2]=='before'
    if x[2]=='ASKED': return y[2]=='after'
    if x[2]=='before' and y[2]=='after': return True
    a,b=x[1],y[1]; e=a['lo']==a['hi'] or b['lo']==b['hi']
    return a['hi']<=b['lo'] and not(e and (a['hi']==b['hi'] or a['hi']==b['lo']))
def rows(r):
    o=[(x['name'],x['change'],G,x) for G in H.GROUPS for x in r[G] if x.get('line')]
    k=lambda z:(z[1]['t'],z[1]['hi']); e=sorted([x for x in o if x[2]!='after'],key=k); l=sorted([x for x in o if x[2]=='after'],key=k)
    return e+[(r['about']['name'],r['jump'],'ASKED',None)]+l
def steps(rs):
    out=[]
    for i,x in enumerate(rs):
        if not i or all(before(a,b) for a in rs[:i] for b in rs[i:]): out.append([x])
        else: out[-1].append(x)
    return out
def say(r):
    if not r['jump']: return f"NO JUMP ({r['none']}, nearest {r.get('nearest')})"
    return (r['short'] or {}).get('said','')+' | '+' > '.join(' + '.join(f"{n.split(' [')[0]}{'' if G=='ASKED' else '('+G[:2]+('*' if x.get('earlier') else '')+')'}[{c['lo']:.4g},{c['hi']:.4g}]" for n,c,G,x in g) for g in steps(rows(r)))
def again(k):
    v=A[str(k)]; s,rid=op(v['file']); a,b=v['a'],v['b']; at=v.get('at')
    if k>1000 and str(k-1000) in A: v0=A[str(k-1000)]; a,b,at=v0['a'],v0['b'],v0['at']     # as pointed at first: no button is needed now
    return H.why_here(s,H.Asked(f"{rid}/{v['signal']}",a,b,at,runs=[rid]))
if __name__=='__main__':
    ks=[int(k) for k,v in A.items() if v['answer'].get('jump')]
    for k in ks:
        r=again(k); print(k,A[str(k)]['file'],A[str(k)]['signal'],'::',say(r),flush=True)
