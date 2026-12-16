"""UP2: a stand-in for the GitHub release's download URL - `latest.json` and the files beside it, on 127.0.0.1 in a
thread (the app reaches it through SV_UPDATES_URL; tests never reach the internet). `delay` holds every answer back
(a timeout); `slow` streams files in small pieces with a pause between them (a fetch that can be stopped)."""
import hashlib
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Dict


class FakeRelease:
    def __init__(self):
        self.files: Dict[str, bytes] = {}
        self.latest: object = None          # a dict (sent as JSON) or raw bytes (a broken file)
        self.delay = 0.0
        self.slow = 0.0
        self.calls = []
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), self._handler())
        self.srv.daemon_threads = True
        self.base = "http://127.0.0.1:%d/download/" % self.srv.server_address[1]
        self.url = self.base + "latest.json"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()

    def publish(self, version: str, kind: str, name: str, data: bytes, sha256: str = "", **extra):
        """A release: the file and a latest.json that lists it (sha256 given: a wrong one on purpose)."""
        self.files[name] = data
        self.latest = {"version": version, "required": False, "notes": "https://github.com/x/releases/tag/v" + version,
                       "packages": {kind: {"file": name, "sha256": sha256 or hashlib.sha256(data).hexdigest(),
                                           "size": len(data)}}, **extra}

    def _handler(self):
        fake = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                fake.calls.append(self.path)
                if fake.delay:
                    time.sleep(fake.delay)
                name = self.path.rsplit("/", 1)[-1]
                if name == "latest.json" and fake.latest is not None:
                    body = fake.latest if isinstance(fake.latest, bytes) else json.dumps(fake.latest).encode()
                elif name in fake.files:
                    body = fake.files[name]
                else:
                    self.send_response(404)
                    self.end_headers()
                    return
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                try:
                    if fake.slow:
                        for i in range(0, len(body), 4096):
                            self.wfile.write(body[i:i + 4096])
                            self.wfile.flush()
                            time.sleep(fake.slow)
                    else:
                        self.wfile.write(body)
                except (BrokenPipeError, ConnectionResetError):
                    pass
        return H
