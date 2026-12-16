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


# BF: 7-Zip 23 `7z a -t7z -mx=9 -m0=lzma2 -mf=BCJ2` of SignalViewer/{SignalViewer (an ELF header), a.txt} - packed as
# 1.57's packages were (7-Zip picks BCJ2 for executables at -mx=9): it lists, but py7zr cannot unpack it
BCJ2_7Z = (
    "N3q8ryccAAS9PNwPtAEAAAAAAAAjAAAAAAAAAEIwGJDgBEUBBl0AP5FFhGg9iabaisyT4k7ALyXH46WHemNh+Ur8GRsvu5PU02pp"
    "hDyGd+6zjz8fLUZi9R8QJGYmm9+PKT9TN1BT4OR35WMwj0GHv7APUtwZoHyy0uGrE5c8eH3oNjRKimn4z3ZJ+aLlAeB8k42QAP/h"
    "R2H2B5maiF0U9kz8VPqX4CO1YXe34K0gR/hf/PFCccbrBYO0bzjJFtTA+LnfgFzwG1j4YMtMYU0Qq6W5AY6yraxzSfjbufczIT3f"
    "dGbjt3DJlWx/6GraNPTkdvr+MTqM19SfcEXL8NtpikvA+jH/y+zOEBt3xCVTWOgxpd2Ic1emdBU3swPpyzao43ZtPoq2nAD9oTIA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAIEzB65txXsSpanZzthndXlsbQFUH7zLHpnyHhOsQCE/SUMEohL5LBU+3WK4jMf6m006MwoZsYsK"
    "/isbWJETfCFZezfgsZArTdaxgh0eJMfJuBgTfxFVTMPJaJCbZgdSz56mt7bn7PLpVpSYb7XyFumfr02MWMpR+3oo4U1DWC9nURzt"
    "O8lA8ACehRNPbP0cm/fZKAAAFwaBHQEJgJcABwsBAAEjAwEBBV0AEAAADIECCgE73ktRAAA=")
