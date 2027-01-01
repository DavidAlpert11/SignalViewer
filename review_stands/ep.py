from h import *
# a loop that leaves its command three times; an unrelated battery dip falls in the 2nd: said? where?
T=np.arange(0,200,.05)
for size in(1.,):
  c=0;named=0
  for j in range(20):
    r=np.random.default_rng(j); cmd=5*np.sin(T/7); y=cmd+r.normal(0,.05,T.size)
    for a in (40,90,150): y[(T>=a)&(T<a+3)]+=1.0
    vb=12+r.normal(0,.03,T.size); vb[(T>=91)&(T<92.5)]-=5
    l,it,rid=ask(T,{"pos_cmd":cmd,"pos":y,"vbat":vb,"n":r.normal(0,1,T.size)}); own=any(q["signals"]==["vbat"] for q in it); w=any("vbat" in x["signals"] for q in it for x in q["with"]); c+=own; named+=w
  print(WHERE,"battery -5 V (170 sigma) for 1.5 s inside the 2nd of 3 loop gaps: own item",c,"/20, only named with it",named,"/20 |",plain(l["head"]),"|",plain(l["brief"]))
