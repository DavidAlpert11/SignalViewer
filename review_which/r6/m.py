from sim import *
import sys
if sys.argv[1]=='exact':
    # every way of losing mixtures of p0,p1(,p2): worst sentences, no seed
    import itertools
    SH=[('one',one),('60/40',c64),('AND',AND),('OR',OR),('140/-40',lambda v:14.*v['p0']-4*v['p1']),('55/25/20',lambda v:5.5*v['p0']+2.5*v['p1']+2*x3(v,2)),('J7',J7),('300/-200',lambda v:30.*v['p0']-20*v['p1']),('JO',JO)]
    cnt=0
    for n,f in SH:
      for k in(2,3,4):
        if n in('55/25/20','J7','JO') and k==2: continue
        names=[f'p{i}' for i in range(k)];a={x:0 for x in names};b={x:1 for x in names};tr=truth(f,names,f(b)-f(a))
        d=W.design(a,b);ks=list(d.mixtures);seen={}
        for r_ in range(0,5):
          for lost in itertools.combinations(ks,r_):
            bad={W.key(d.mixtures[x]) for x in lost}
            r=W.investigate(d,lambda vs:[W.Got(None,'x') if W.key(v) in bad else W.Got(1.*f(v)) for v in vs],1.*f(a),1.*f(b))
            x={"output":"y","inputs":[i.said() for i in d.inputs],"a":{"value":f(a)},"b":{"value":f(b)},"random":False,**r};w=None
            cnt+=1
            try: w=WW.said(x)
            except IndexError: seen.setdefault(("CRASH in said()",""),[0,lost,r["untried"],{s["input"]:(s["from_a"],s["from_b"]) for s in r["answer"]["shares"]}])[0]+=1; continue
            z=false(x,r,w,tr)
            for q in z: seen.setdefault((q,re.sub(r'p\d+','p',w['head'])),[0,lost,w['head'],w['lines']])[0]+=1
        for q,y in seen.items(): print(n,k,q[0],y)
    print('tried',cnt)
else:
    MISS[0]=float(sys.argv[3]) if len(sys.argv)>3 else .1; B=float(sys.argv[2]); ks={'a':(2,3,5),'b':(7,14),'c':(4,9)}[sys.argv[1]]
    if len(sys.argv)>4: ks=(int(sys.argv[4]),)
    for k in ks:
        for s in(.05,.12):
            for n,f in(('one',one),('60/40',c64),('AND',AND)): go(f"miss{MISS[0]} {n} {s}",k,f,G(s),budget=B)
    print('TOTAL',TOTAL)
