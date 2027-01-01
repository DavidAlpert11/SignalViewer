from ui import *
A=App('new','h1')
with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=os.environ['SV_CHROMIUM'])
    try:
        g=page(b,A); openf(g,D+'data/broken/broken.csv'); g.evaluate("window.__sv.setState({panel:'log'})"); g.wait_for_timeout(4000)
        print('broken, Checks:',[strip(x) for x in g.locator(".checks .empty-state").all_inner_texts()],g.errs)
        for r in A.api('/api/runs'): A.api('/api/runs/'+r['id'],method='DELETE')
        g.context.close(); os.remove(A.home+'/.signalviewer/autosave.json') if os.path.exists(A.home+'/.signalviewer/autosave.json') else None
        # scale by the Inspector itself
        g=page(b,A); openf(g,D+'data/aa/aa.csv'); g.locator('.empty-answer .btn.primary').click(); drawn(g)
        a0=g.locator('canvas[data-answer]').get_attribute('data-answer')
        sel=S(g,"JSON.stringify([s.ws.tabs[0].plots[0].id,s.ws.tabs[0].plots[0].signals[1].sig])"); pid,sig=json.loads(sel)
        g.evaluate("([p,s])=>window.__sv.setState({selected:{plotId:p,sig:s},inspectorOpen:true})",[pid,sig]); g.wait_for_timeout(1000)
        print([x.get_attribute('aria-label') for x in g.locator('input[aria-label]').all()][:30])
        i=g.locator("input[aria-label*='cale']"); print(i.count())
        if i.count(): i.first.fill('2'); i.first.press('Enter'); g.wait_for_timeout(3000); q=json.loads(g.locator('canvas[data-answer]').get_attribute('data-answer')); print(S(g,'s.ws.tabs[0].plots[0].signals[1].scale'),[s for s in q['shapes'] if s['type']=='peak'],q['y'],q['box']); g.screenshot(path=D+'t_insp.png')
    finally: b.close(); A.stop()
