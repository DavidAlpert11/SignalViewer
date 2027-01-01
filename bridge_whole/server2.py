import sys,json,math; B=sys.argv[1]; sys.path.insert(0,B+'/backend')
import numpy as np
from http.server import BaseHTTPRequestHandler,HTTPServer
from app import scenery as sc, basemap
basemap._load(); kept={}; M=111320.
full={}
def whole(e,x,y):
    if e not in full:
        tot=0
        for dx in range(-2,3):
            for dy in range(-2,3):
                t=sc.stand(x+dx,y+dy); tot+=int((t.span==e).all(1)[t.kind==6].sum()) if len(t) else 0
        full[e]=tot
    return full[e]
def check(fr,F):
    """each frame: shown answers, n places of the track"""
    bad={'half':0,'near':0,'high':0}; eg=[]; done={}
    lat,lon,h,g=(np.array(F[k]) for k in('lat','lon','h','g'))
    for shown,n,mark in fr:
        k0=(tuple(sorted(shown)),n,mark)
        if k0 in done: continue
        done[k0]=1
        c2=F.get('two'); J=lambda a,k: np.concatenate([a[:n],[np.nan],np.array(c2[k][:n],float)]) if c2 else a[:n]; la,lo,z=sc._places(J(lat,'lat'),J(lon,'lon'),J(h,'h')); gg=basemap.ground_at(la,lo,fetch=False)
        ts=[(kept[s],s) for s in shown if kept.get(s) is not None]
        if not ts: continue
        t=sc._join([a for a,_ in ts]); 
        b=t[t.kind==6]
        for e in (np.unique(b.span,axis=0) if len(b) else []):
            q=b[(b.span==e).all(1)]; x,y=basemap._to_px(q.at[:1],15,0,0,1)[0].astype(int); w=whole(tuple(e),x,y)
            if len(q)!=w: bad['half']+=1; eg.append(('half',n,len(q),w))
        o=(float(lon[0]),float(lat[0])); c=sc._from(t.at[:,0],t.at[:,1],*o); p=sc._from(lo,la,*o)
        from scipy.spatial import cKDTree
        d=cKDTree(p).query(c)[0]; t=t[d<260]
        if len(t):
            D=sc._beside(t,p,o); nr=D.min(1); 
            if (nr<29.9).any(): bad['near']+=1; i=nr.argmin(); eg.append(('near',n,round(float(nr[i]),1),sc.KINDS[t.kind[i]]))
            agl=(z-gg)[None,:]; over=np.where(D<150,t.h[:,None]-agl/2,-1).max(1)
            if (over>.3).any(): bad['high']+=1; i=over.argmax(); eg.append(('high',n,round(float(over[i]),1),sc.KINDS[t.kind[i]]))
        if mark>=0:
            m=F['marks'][mark]; 
            a=sc._join([a for a,_ in ts]); D=sc._beside(a,sc._from(np.array([m['lon']]),np.array([m['lat']]),*o),o)
            if D.min()<29.9: bad['near']+=1; eg.append(('mark',n,round(float(D.min()),1)))
    c2=F.get('two'); J=lambda a,k: np.concatenate([a,[np.nan],np.array(c2[k],float)]) if c2 else a
    want=set(); got=set(); tl=set()
    for s_ in fr[-1][0]:
        if kept.get(s_) is not None: q=kept[s_]; got|={tuple(e) for e in q.span[q.kind==6]}
    for x,y in F['tiles']:
        q=sc.around(x,y,J(lat,'lat'),J(lon,'lon'),J(h,'h'),F['light'],2.0); want|={tuple(e) for e in q.span[q.kind==6]}
    bad['missing']=len(want-got); bad['stand']=len(want)
    return dict(bad=bad,frames=len(done),eg=eg[:4])
class H(BaseHTTPRequestHandler):
    def log_message(s,*a): pass
    def do_POST(s):
        r=json.loads(s.rfile.read(int(s.headers['Content-Length'])))
        if s.path=='/check': out=json.dumps(check(r['frames'],r['flight'])).encode(); kept.clear()
        else:
            q=r['body']; t=sc.around(q['x'],q['y'],q['lat'],q['lon'],q['alt'],q.get('light',False),q.get('apart',0),q.get('thin',1)); kept[r['seq']]=t if len(t) else None
            out=sc.glb(t,False,False,q.get('light',False))[0] if len(t) else b''
        s.send_response(200); s.path!='/check' and sc.bridges_away(q['x'],q['y'],t) and s.send_header('X-Bridge-Away','1'); s.send_header('Content-Length',str(len(out))); s.end_headers(); s.wfile.write(out)
HTTPServer(('127.0.0.1',int(sys.argv[2])),H).serve_forever()
