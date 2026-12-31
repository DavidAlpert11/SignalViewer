import sys,os,json,pathlib,shutil,time
os.environ.setdefault('HOME','/tmp/rvw/home'); os.makedirs(os.environ['HOME'],exist_ok=True)
sys.path.insert(0,'/home/claude/sv-why/backend')
from svcore import loop,recorded,study as S,which_input as W
from signalviewer.cli import main
PROG='''
import csv,os,sys,time
a=sys.argv[1:]; out,per=a[0],a[1]
def cv(x):
    try: return float(x)
    except ValueError: return x
v={a[i]:cv(a[i+1]) for i in range(2,len(a),2)}
raw={a[i]:a[i+1] for i in range(2,len(a),2)}
here=os.path.dirname(os.path.abspath(__file__))
%s
os.makedirs(out,exist_ok=True)
with open(os.path.join(out,"result_%%s.csv"%%per),"w",newline="") as f:
    w=csv.writer(f); w.writerow([*raw,*res]); w.writerow([*raw.values(),*res.values()])
'''
def study(name,body,rows,outs=('miss',),goal='miss',table={},top={},launch={}):
    d=pathlib.Path('/tmp/rvw/st')/name; shutil.rmtree(d,ignore_errors=True); d.mkdir(parents=True)
    (d/'program.py').write_text(PROG%body)
    ins=list(rows[0])
    st={"version":1,"name":"m","tables":[{"id":"T1","paths":["next/round_*/collected_T1.csv"],"roles":{o:"output" for o in outs},"objective":{"expr":goal,"sense":"min"},**table}],
     "shared":[{"name":n} for n in ins],"search":{"params":{n:{"text":"1:1:9"} for n in ins}},
     "launcher":{"submit":[sys.executable,"program.py","{{results_dir}}","{{run_index}}","{{param_pairs}}"],"submit_mode":"run","local_workers":2,"workdir":{"folder":"{{study_dir}}"},
      "results":{"dir":"{{study_dir}}/stat/{{study}}/round_{{round}}","pattern":"*.csv","clean":"ask"},**launch},**top}
    p=d/'m.svstudy.json'; p.write_text(json.dumps(st)); 
    loop.run_round(S.load(str(p)),manual={"sets":rows}); return str(p)
def why(p,runs='1,2',*x):
    print('$ study-why',runs,*x,flush=True); c=main(['study-why',p,'--runs',runs,'--yes',*x]); print('exit',c,flush=True); return c
