def settle(n=60000):
    t=time.time(); p.wait_for_timeout(1400)
    try: p.wait_for_function("window.__svGlobe.widget.scene.globe.tilesLoaded",timeout=n)
    except Exception as e: print('not settled')
    p.wait_for_timeout(1500); return round(time.time()-t,1)
def cam(name): p.locator(".globe3d button",has_text=name).first.click(); return settle()
def full(on=True): p.evaluate("(on)=>{window.__sv.setState({leftOpen:!on,sidebarOpen:!on})}",on)
