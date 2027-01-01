exec(open("/tmp/claude-0/s/361628689404/scratchpad/map_rules/lib.py").read(),globals())
t=time.time(); p.evaluate("f=>window.__svOpenDroppedPaths([f])","/tmp/claude-0/s/361628689404/scratchpad/map_rules/probe.csv"); p.wait_for_timeout(6000); shot("open0")
print(st("ws.tabs.map(t=>t.name+':'+t.plots.map(p=>p.mode))"))
print(p.evaluate("[...document.querySelectorAll('button')].filter(b=>b.checkVisibility()).map(b=>(b.innerText||b.title).slice(0,50)).filter(Boolean).join(' | ')").replace("\n"," ")[:2500])
