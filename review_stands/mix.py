from h import *
# what is said when 12 faults of unequal size are in one signal: all it says
for lang in("en","he"):
  for j in (3,5):
    r=np.random.default_rng(j); n=20000; t=np.arange(n)/50.; y=5+r.normal(0,1,n); p=np.sort(r.choice(np.arange(6,94,2),12,replace=False))*n//100
    for a in p: y[a]+=r.uniform(15,45)
    l,it,rid=ask(t,{"x1":y},lang); print(WHERE,"12 planted from %.1f s:"%t[p[0]],plain(l["head"]),"| BRIEF",plain(l["brief"]),"| spans",[len(i["spans"]) for i in l["list"]["items"]],"flags in Checks",len(st.overview(rid)["flags"]))
from new import rec
for s in (885058,):
    t,d,sg,r=rec("gear",s); 
    l0,_,_=ask(t,d); print("quiet gear",plain(l0["head"])); 
