import sys,os,json,time,threading,pathlib,tempfile
W0=os.environ.get('W0','/home/user/SignalViewer/.claude/worktrees/agent-a390e53c084ff11fe/backend')
SC='/tmp/claude-0/s/361628689404/scratchpad/review_which/r5'
sys.path[:0]=[W0,W0+'/tests']; sys.dont_write_bytecode=True
home=os.environ.get('RV_HOME') or tempfile.mkdtemp(prefix='home',dir=SC)
os.environ.update(HOME=home,SV_NO_NOTICES='1',SV_ALLOWED_HOSTS='testserver',SV_OFFLINE='1')
import test_which_input as T
from svcore import which_input as W, loop, recorded, study as S
from svcore.launch import jobs
def new(**h):
    d=pathlib.Path(tempfile.mkdtemp(prefix='st',dir=SC)); return d,T._study(d,**h)
R=[{"run_index":1},{"run_index":2}]
