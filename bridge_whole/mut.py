import subprocess,re
W='/tmp/claude-0/s/942124071852/scratchpad/adi-bridge/frontend/'; f=W+'src/components/globe/sceneryWay.ts'; o=open(f).read()
M={'none':('',''),
'gone only to reach':('> Math.max(reach, SPAN_M + close)) return false','> reach) return false'),
'told only to reach':('partFor(way, tile, reach + SPAN_M)','partFor(way, tile, reach)'),
'lead only near the tile':('<= SPAN_M + CLOSE_M + LEAD_M;','<= CLOSE_M + LEAD_M;'),
'ring not closed':('i <= (n > 1 ? n : 0)','i < n'),
'ring at 100':('[LEAD_M / Math.cos(Math.PI / 16), 16]','[LEAD_M, 16]'),
'away for ever':('t.away && t.lead.some((l) => roomNear(tile, l)) &&','t.away &&'),
'away never':('(t.away && t.lead','(false && t.lead'),
}
for n,(a,b) in M.items():
    assert o.count(a)>=1,n
    open(f,'w').write(o.replace(a,b,1) if a else o)
    r=subprocess.run(['npx','vitest','run','src/components/globe/scenery.test.ts'],cwd=W,capture_output=True,text=True).stdout
    print(n,'->',re.findall(r'Tests .*',re.sub(r'\x1b\[[\d;]*m','',r)),[l[:150] for l in re.sub(r'\x1b\[[\d;]*m','',r).splitlines() if 'FAIL' in l or 'follow:' in l])
open(f,'w').write(o)
