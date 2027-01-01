import sys,os,time,tempfile,subprocess,signal,json,threading
sys.path.insert(0,"v3/backend"); from svcore.launch import outside,processes
d=tempfile.mkdtemp()+"/a b $x שלום"; os.makedirs(d); outside.BEFORE.append(lambda:None)
odd=["a b","it's",'"q"',"$HOME","`id`","$(id)","two\nlines\n","tab\t","\\","\\n","שלום עולם","*","","-n","--","\udcff"]
tell="import sys,os,json;print(json.dumps([sys.argv[1:],os.getcwd(),sys.stdin.read(),os.getpid(),os.getpgrp(),os.getsid(0),dict(os.environ),sorted(os.listdir('/proc/self/fd')),os.nice(0)]))"
env={**os.environ,"a.b":"dot","BASH_FUNC_module%%":"() { echo hi; }","NL":"x\ny","HE":"ש","QQ":"'\"$x","ENV":"/nonexist","1X":"n","PS1":"p","IFS":":","OPTIND":"9","PWD":"/stale"}
def go(ask,tree=False,a=None,e=env):
    outside.BEFORE[:]=[lambda:None] if ask else []
    q=outside.start(a or [sys.executable,"-c",tell,*odd],d,env=e,tree=tree); return q,q.communicate()[0],q.returncode
for tree in(False,True):
    r={}
    for ask in(0,1):
        q,o,c=go(ask,tree); x=json.loads(o); assert x[0]==odd,x[0]; assert x[1]==d and x[2]=="" and x[3]==q.pid and c==0; assert (x[4]==q.pid)==tree and (x[5]==q.pid)==tree; r[ask]=x
    A,B=r[0][6],r[1][6]; print("tree",tree,"ok; env lost:",{k:A[k] for k in A if k not in B},"added:",{k:B[k] for k in B if k not in A},"changed:",{k:(A[k],B[k]) for k in A if k in B and A[k]!=B[k]},"nice",r[0][8],r[1][8],"fds",r[0][7],r[1][7])
for a in (["sh","-c","exit 77"],["sh","-c","kill -9 $$"],["sh","-c","kill -15 $$"],["no such"],["./x.txt"],["/"],["-x"],["exit"]):
    open(d+"/x.txt","w").write("hi")
    for ask in(0,1):
        try: q,o,c=go(ask,a=a); print(a,ask,c,o)
        except OSError as e: print(a,ask,"OSError",e)
