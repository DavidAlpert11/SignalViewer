# user's own files named by run / inputs
from base import *
d,p=new()
prog=(d/'program.py').read_text().replace('"result_%s.csv" % per','"res.csv"')
import hashlib
(d/'program.py').write_text(prog+'''
import shutil
os.makedirs(os.path.join(here,"mine"),exist_ok=True)
open(os.path.join(here,"mine","log_kt%g_kp%g.txt"%(kt,kp)),"w").write("run "+per)
''')
def snap(): return {str(f.relative_to(d)):hashlib.md5(f.read_bytes()).hexdigest() for f in d.rglob('*') if f.is_file()}
s=S.load(p)
(d/'mine').mkdir(); (d/'mine'/'log_kt1_kp5.txt').write_text('run 1')
b=snap(); r=W.run(s,W.plan(s,R)); a=snap()
print(r['state']); print('changed',[k for k in b if k in a and a[k]!=b[k]]); print('gone',[k for k in b if k not in a]); print('new',[k for k in a if k not in b])
