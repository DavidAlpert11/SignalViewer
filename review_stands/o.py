from q import *
t=np.arange(3000)/50.
def w(m,hz=.7): 
    r=np.random.default_rng(1); return .05*r.normal(0,1,3000)+np.where(m,np.sin(2*np.pi*hz*t),0)
for tag,m in (("swing 0-30 s then stops",t<30),("swing 0-22 s",t<22),("swing 0-40 s",t<40),("swing from 30 s",t>30),("swing 20-45 s",(t>20)&(t<45)),("swing 25-35 s",(t>25)&(t<35)),("steady",t>=0)):
    for lang in ("en","he"):
        l,it,rid=ask(t,{"x1":w(m)},lang); print(WHERE,tag,"|",plain(l["head"]),plain(l["brief"])[:200], l["t0"],l["t1"])
print(ask(t,{"x1":w(t>=0)})[0]["looked"])
# growing limit cycle
l,it,_=ask(t,{"x1":np.exp(t/20)*np.sin(2*np.pi*.7*t)}); print("growing e^(t/20)",plain(l["head"]))
l,it,_=ask(t,{"x1":(1+t/60)*np.sin(2*np.pi*.7*t)}); print("growing 1->2",plain(l["head"]))
