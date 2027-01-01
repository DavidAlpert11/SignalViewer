import sys,json;sys.path.insert(0,'tools')
import arch,layers
rows=layers.load()['backend']
def s(fs):return len(fs),round(sum(rows.get(f[6:-3],{}).get('s',30) for f in fs))
for f in ['backend/svcore/loop.py','backend/svcore/launcher.py','backend/svcore/launch/basics.py','backend/svcore/launch/sending.py','backend/svcore/launch/results.py','backend/svcore/launch/jobs.py','backend/svcore/rounds/loop_goal.py']:print(f,s(arch.by_name(f)))
p,t=arch.files();x=arch.py_graph([f for f in p])[2];print('hidden',x)
