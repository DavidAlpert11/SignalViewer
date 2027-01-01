from base import *
p=sys.argv[1]; d=pathlib.Path(p).parent; s=S.load(p)
loop  # sets FOUND_DEAD
v=jobs.view(); print('running',v['running']); print('ended',[{k:e.get(k) for k in('id','action','how','name','sent','done')} for e in v['ended']])
print([x.name for x in (d/'stat/motor').iterdir()], 'extra', s.extra.get('numbers_used'))
(d/'how.json').write_text('{}')
try: r=W.run(s,W.plan(s,R)); print(r['state'],r['answer']['named'])
except Exception as e: print('ERR',e)
time.sleep(3); print([x.name for x in (d/'stat/motor').iterdir()]); print([ (e['id'],e.get('how')) for e in jobs.entries()])
