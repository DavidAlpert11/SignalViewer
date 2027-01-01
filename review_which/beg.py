import re,subprocess
W='/home/user/SignalViewer/.claude/worktrees/agent-a408982d6585d127f'
print(subprocess.run("cd %s && grep -n '_BEGINS' -r backend/svcore/*.py; grep -n '\"begin\"\\|begin' backend/svcore/launch/manager.py | head -30"%W,shell=True,capture_output=True,text=True).stdout)
