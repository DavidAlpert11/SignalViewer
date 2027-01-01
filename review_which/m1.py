from base import *
import shutil
d,p=new(); (d/'how.json').write_text(json.dumps({'sleep':1.5})); s=S.load(p); W.start(s,W.plan(s,R)); time.sleep(2)
n=str(d)+'moved'; shutil.move(str(d),n); t=time.time()
while W.status(s)['running'] and time.time()-t<30: time.sleep(.2)
print('moved:',round(time.time()-t,1),W.status(s)['error'],W.status(s)['record']); print('old there',os.path.exists(d) and [str(x) for x in d.rglob('*')][:8]); print([e['id'] for e in jobs.entries()]); print('stay', [x.name for x in pathlib.Path(n,'stat/motor').iterdir()])
