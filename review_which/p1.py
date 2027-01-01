from base import *
d,p=new(); (d/'how.json').write_text(json.dumps({'sleep':3}))
s=S.load(p); pl=W.plan(s,R); out=[]
def press():
    try: out.append(('ok',W.start(S.load(p),W.plan(S.load(p),R))))
    except Exception as e: out.append((type(e).__name__,str(e)))
for i in range(2): threading.Thread(target=press).start()
t0=time.time()
while time.time()-t0<30:
    st=W.status(s); print(round(time.time()-t0,1),{k:st.get(k) for k in('running','count','done','error')} if st else None,'recorded.running',recorded.running(s),'list',[(e['id'][-6:],e.get('done')) for e in jobs.entries()],'answers',len(W.answers(S.load(p))),flush=True)
    if time.time()-t0>5 and time.time()-t0<6.5: print('stop ->',W.stop(s))
    time.sleep(1.5)
    if len(W.answers(S.load(p))): break
print([(o[0],o[1] if isinstance(o[1],str) else o[1].get('error')) for o in out])
