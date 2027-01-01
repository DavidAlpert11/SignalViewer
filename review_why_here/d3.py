from w import *
n='manoeuvre 4 s, to 4, 20 others'
for i in (20,):
    r=np.random.default_rng([sum(map(ord,n))*7+1,i]);w=K[n](r);a=ask(w);at=min(w.true['S'],key=lambda u:abs(u-a['jump']['t']));print('S true',at,'said',{k:a['jump'][k] for k in('t','lo','hi','kind','rise','size')})
    for g in H.GROUPS:
        for x in a[g]:
            u=min(w.true[x['name']],key=lambda v:abs(v-x['change']['t']))
            if g=='before' and u>=at: 
                T=np.array(w.true[x['name']]);print(x['name'],g,{k:x['change'][k] for k in('t','lo','hi','kind','rise','size')},'true changes near',T[abs(T-at)<2.5]-at,'dt',np.diff(w.sig[x['name']][0][:2]))
def job(a):
    D,ch,i=a;r=np.random.default_rng([int(D*10),ch,i]);w=manoeuvre(D,ch,10)(r);b,_=judge(w,ask(w));return any('STRENGTH' in x for x in b)
if __name__=='__main__':
    with ProcessPoolExecutor(1) as P:
        for D,ch in ((2,2),(3,3),(4,2),(6,4),(10,4)):
            v=list(P.map(job,[(D,ch,i) for i in range(120)]));print('manoeuvres of',D,'s, 1 to',ch,'changes each, 10 unrelated: a word of strength in',sum(v),'of 120',flush=True)
