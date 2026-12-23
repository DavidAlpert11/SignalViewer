"""eyes_server.py APP_PORT CTL_PORT OUTDIR LANG : one browser kept open, driven only by what a person has (mouse, keys, eyes)."""
import sys, os, json, time
from http.server import BaseHTTPRequestHandler, HTTPServer
from sv import app
ap, cp, out, lang = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3], sys.argv[4]
with app(ap, out, lang) as pg:
    n = [0]
    log = open(os.path.join(out, "actions.log"), "a")
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def do_POST(self):
            msg = ""
            try:
                for a in json.loads(self.rfile.read(int(self.headers["Content-Length"]))):
                    k, v = a[0], a[1:]
                    log.write(json.dumps(a, ensure_ascii=False) + "\n"); log.flush()
                    if k == "click": pg.mouse.click(*v)
                    elif k == "double": pg.mouse.dblclick(*v)
                    elif k == "right": pg.mouse.click(*v, button="right")
                    elif k == "hover": pg.mouse.move(*v)
                    elif k == "drag": pg.mouse.move(*v[:2]); pg.mouse.down(); pg.mouse.move(*v[2:], steps=8); pg.mouse.up()
                    elif k == "scroll": pg.mouse.move(*v[:2]); pg.mouse.wheel(0, v[2])
                    elif k == "type": pg.keyboard.type(v[0])
                    elif k == "key": pg.keyboard.press(v[0])
                    elif k == "wait": pg.wait_for_timeout(min(v[0], 20) * 1000)
                    else: raise ValueError("unknown: " + k)
                    pg.wait_for_timeout(150)
            except Exception as e: msg = "ERROR " + str(e)[:300] + "\n"
            pg.wait_for_timeout(500); n[0] += 1; f = os.path.join(out, f"{n[0]:03d}.png"); pg.screenshot(path=f)
            b = (msg + f + "\n").encode(); self.send_response(200); self.end_headers(); self.wfile.write(b)
    print("ready", flush=True); HTTPServer(("127.0.0.1", cp), H).serve_forever()
