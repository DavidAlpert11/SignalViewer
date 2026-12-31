# a cheaper rule: the scatter from all mixtures (most inputs do nothing: they repeat A or B), then the suspects again on more seeds
import random,statistics as st,sys
def mad(x): m=st.median(x); return 1.4826*st.median([abs(v-m) for v in x])
def search(f,K,val,more=4):
    a=[0]*K;b=[1]*K; runs=0
    def r(v,s):
        nonlocal runs; runs+=1; return val(tuple(v),s)
    A=[r(a,s) for s in range(3)];B=[r(b,s) for s in range(3)]
    sw=lambda v,i,x:[x if j==i else y for j,y in enumerate(v)]
    ma=[r(sw(a,i,1),0) for i in range(K)]; mb=[r(sw(b,i,0),0) for i in range(K)]
    pa=st.median(A+ma) if K>=6 else st.median(A); pb=st.median(B+mb) if K>=6 else st.median(B)
    s4=(sum((x-st.mean(q))**2 for q in(A,B) for x in q)/4)**.5
    sig=max(mad(A+ma),mad(B+mb)) if K>=6 else 2.37*s4
    gap=pb-pa
    if abs(gap)<3*sig: return None,runs
    sus=[i for i in range(K) if max(abs(ma[i]-pa),abs(pb-mb[i]))>=max(.15*abs(gap),2.5*sig)]
    if len(sus)>5: return None,runs
    extra=range(3,3+more); sd=max(sig,s4*0)
    A2=A+[r(a,s) for s in extra] ; B2=B+[r(b,s) for s in extra]
    pa=st.median(A2+(ma if K>=6 else [])); pb=st.median(B2+(mb if K>=6 else [])); gap=pb-pa
    n=more; se=1.25*sig/n**.5; floor=max(.22*abs(gap),4*se)
    named=set()
    for i in sus:      # the fresh seeds only: what was chosen for being far is not counted again
        ea=st.median([r(sw(a,i,1),s) for s in extra])-pa; eb=pb-st.median([r(sw(b,i,0),s) for s in extra])
        if max(abs(ea),abs(eb))>=floor: named.add(i)
    return named,runs
F={'one':(lambda v:v[5],{5}),'together':(lambda v:v[3]*v[9],{3,9}),'either':(lambda v:max(v[3],v[9]),{3,9}),'.7+.3':(lambda v:.7*v[1]+.3*v[2],{1,2})}
for K in (14,24):
  for sig,o in ((.05,0),(.1,0),(.15,0),(.2,0),(.3,0),(.05,1),(.1,1)):
    out=[]
    for n,(f,cul) in F.items():
        c=[0,0,0,0]; R=[]
        for t in range(700):
            def val(v,s):
                g=random.Random(f"{K}{sig}{o}{n}{t}{v}{s}"); e=g.gauss(0,1); e*=10 if o and g.random()<.05 else 1; return f(v)+sig*e
            x,q=search(f,K,val); R.append(q)
            c[0 if x is None or not x else 1 if x==cul else 2 if x-cul else 3]+=1
        out.append(f"{n}: right {c[1]/7:.0f}% wrong {c[2]/7:.1f}% part {c[3]/7:.0f}% silent {c[0]/7:.0f}% runs {st.mean(R):.0f}")
    print(K,sig,'outl' if o else '',' | '.join(out),flush=True)
