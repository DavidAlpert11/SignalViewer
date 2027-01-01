from base import *
d,p=new(); (d/'how.json').write_text(json.dumps({'sleep':3})); s=S.load(p); print(p,flush=True)
W.start(s,W.plan(s,R)); time.sleep(60)
