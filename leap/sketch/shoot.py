from playwright.sync_api import sync_playwright
import glob,os
D=os.path.dirname(os.path.abspath(__file__))
with sync_playwright() as w:
    b=w.chromium.launch(executable_path="/opt/pw-browsers/chromium",args=["--no-sandbox"]); p=b.new_page(viewport=dict(width=1440,height=900))
    for f in sorted(glob.glob(D+"/*.html")): p.goto("file://"+f); p.wait_for_timeout(300); p.screenshot(path=f[:-4]+"png"); print(f, p.evaluate("[document.body.scrollHeight,document.querySelector('.foot').getBoundingClientRect().bottom]"))
    b.close()
