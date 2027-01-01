import sys,os,json,subprocess,time,urllib.request,shutil,re,socket
import numpy as np
from playwright.sync_api import sync_playwright
D='/tmp/claude-0/s/361628689404/scratchpad/review_line/'
def port():
    s=socket.socket(); s.bind(('127.0.0.1',0)); p=s.getsockname()[1]; s.close(); return p
class App:
    def __init__(self,which,home,env={}):
        self.home=D+home; os.makedirs(self.home+'/.signalviewer',exist_ok=True)
        json.dump({'sv3.openView':'empty'},open(self.home+'/.signalviewer/ui_settings.json','w'))
        for f in('autosave.json',):
            if os.path.exists(self.home+'/.signalviewer/'+f): os.remove(self.home+'/.signalviewer/'+f)
        p=port(); self.url='http://127.0.0.1:%d'%p
        e=dict(os.environ,HOME=self.home,USERPROFILE=self.home,**env)
        self.p=subprocess.Popen([sys.executable,D+which+'/run.py','--port',str(p),'--no-open','--no-build'],env=e,stdout=open(D+which+'.log','w'),stderr=subprocess.STDOUT)
        for _ in range(200):
            try: urllib.request.urlopen(self.url,timeout=1); break
            except Exception: time.sleep(.25)
    def api(self,path,body=None,method=None):
        r=urllib.request.Request(self.url+path,data=None if body is None else json.dumps(body).encode(),headers={'Content-Type':'application/json'},method=method)
        return json.loads(urllib.request.urlopen(r,timeout=120).read())
    def stop(self): self.p.terminate()
def page(b,app,w=1440,h=900,scale=1):
    c=b.new_context(viewport={'width':w,'height':h},device_scale_factor=scale,locale='en-US'); g=c.new_page(); g.errs=[]; g.reqs=[]
    g.on('pageerror',lambda e:g.errs.append(str(e))); g.on('request',lambda r:g.reqs.append(r.url.split('/',3)[3]))
    g.goto(app.url); g.wait_for_selector('.app'); return g
S=lambda g,e:g.evaluate("(()=>{const s=window.__sv.state();return %s})()"%e)
def openf(g,*paths):
    n=S(g,"s.runs.length")
    g.keyboard.press('Control+o'); f=os.path.dirname(paths[0])
    g.wait_for_function("document.querySelector('.crumbs input')?.value")
    g.fill('.crumbs input',f); g.press('.crumbs input','Enter'); g.wait_for_timeout(700)
    for i,p in enumerate(paths): g.locator('.dialog .dialog-body .fs-row',has_text=os.path.basename(p)).first.click(modifiers=['Control'] if i else [])
    g.click('.dialog-foot .btn.primary'); g.wait_for_function("window.__sv.state().runs.length>=%d"%(n+len(paths)),timeout=120000)
def drawn(g):
    g.wait_for_selector('canvas[data-answer]',state='attached',timeout=30000); g.wait_for_timeout(900)
    return json.loads(g.locator('canvas[data-answer]').first.get_attribute('data-answer'))
strip=lambda s:re.sub('[\u2066-\u2069]','',s)
def mk(name,checks,cols,raw=None):
    d=D+'data/'+name; os.makedirs(d,exist_ok=True); p=d+'/'+name+'.csv'
    np.savetxt(p,np.column_stack(list(cols.values())),delimiter=',',header=','.join(cols),comments='',fmt='%.12g')
    if raw is not None: open(d+'/checks.json','w').write(raw)
    else: json.dump(checks,open(d+'/checks.json','w'))
    return p
