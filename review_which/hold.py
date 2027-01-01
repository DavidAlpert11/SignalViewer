import sys,os,time
sys.dont_write_bytecode=True
sys.path[:0]=['/home/user/SignalViewer/.claude/worktrees/agent-a408982d6585d127f/backend']
from signalviewer import study
from svcore.launch import jobs
real=jobs.write
def write(e):
    end=time.monotonic()+20
    while e.get("begin") and not os.path.exists(os.environ['GO']) and time.monotonic()<end: time.sleep(.02)
    real(e)
jobs.write=write
sys.exit(study.main(sys.argv[1:]))
