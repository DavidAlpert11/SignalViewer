from ui import *
A=App('new','h1')
with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=os.environ['SV_CHROMIUM'])
    try:
        f=A.home+'/.signalviewer/autosave.json'; os.path.exists(f) and os.remove(f)
        g=page(b,A); openf(g,D+'data/bar/bar.csv'); g.locator('.empty-answer .btn.primary').click(); drawn(g)
        pid,sig=json.loads(S(g,"JSON.stringify([s.ws.tabs[0].plots[0].id,s.ws.tabs[0].plots[0].signals[0].sig])"))
        g.evaluate("([p,s])=>window.__sv.setState({selected:{plotId:p,sig:s},inspectorOpen:true})",[pid,sig]); g.wait_for_timeout(1000)
        print('inspector:',[x.replace('\n','|')[:500] for x in g.locator('.inspector').all_inner_texts()]); print('selects',[x[:200].replace('\n','|') for x in g.locator('.inspector select').all_inner_texts()])
        sel=g.locator('.inspector select',has_text='psi')
        if sel.count():
            o=sel.first.locator('option',has_text='psi').first.get_attribute('value'); sel.first.select_option(o)
        else:
            i=g.locator("input[aria-label='Scale']").first; i.fill('1'); i.press('Enter')
        g.wait_for_timeout(2500); print(S(g,'JSON.stringify(s.ws.tabs[0].plots[0].signals[0])')); q=json.loads(g.locator('canvas[data-answer]').get_attribute('data-answer')); print('axis',q['y'],g.locator('.plot-head .chip').all_inner_texts(),[l['text'] for l in q['labels']]); g.screenshot(path=D+'v_unit.png')
    finally: b.close(); A.stop()
