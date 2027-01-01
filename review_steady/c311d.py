# 3.11: walk frames of busy threads with a collection at every allocation (as the builder's claim), old way / new way / with _current_frames under GC
import sys,gc,threading,time,os
how=sys.argv[1]
def walk_old(f):
    out=[]
    while f is not None:
                out.append(f.f_code.co_filename); f=f.f_back
                if len(out)>5000: sys.stdout.write("ENDLESS WALK %d\n"%n); sys.stdout.flush(); os._exit(9)
    return out
L=threading.Lock()
def walk_new(f):
    with L:
        was,out=gc.isenabled(),[]; gc.disable()
        try:
            while f is not None:
                out.append(f.f_code.co_filename); f=f.f_back
                if len(out)>5000: sys.stdout.write("ENDLESS WALK %d\n"%n); sys.stdout.flush(); os._exit(9)
        finally:
            if was: gc.enable()
    return out
class Rel:                      # collected garbage that lets another thread go on
    def __init__(s): s.me=s
    def __del__(s): time.sleep(.00005)
def deep(n):
    if n: return deep(n-1)
    Rel(); return 1
def busy():
    while True: deep(15)
import faulthandler; faulthandler.dump_traceback_later(8,exit=True)
sys.setswitchinterval(1e-5); gc.set_threshold(1)
ts=[threading.Thread(target=busy,daemon=True) for _ in range(3)]; [t.start() for t in ts]
end=time.time()+4; n=0; w=walk_old if how=="old" else walk_new
while time.time()<end:
    for t in ts:
        f=sys._current_frames().get(t.ident); Rel()
        if f: w(f); n+=1
    f=None
sys.stdout.write(f"ok {n}\n"); sys.stdout.flush(); os._exit(0)
