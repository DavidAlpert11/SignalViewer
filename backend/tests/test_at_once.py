"""What a page asks when a file opens, asked by ten threads at once in a process that has answered nothing yet: no error, and each answer
as when asked alone. (2027-01-01: two screens asking at once got 500 and wrong answers from what stands_out.py kept by id().)"""
import json
import os
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
FILES = ["examples/copter_flight.bin", "examples/uav_flight.csv", "examples/bench/pump_run_07.parquet"]
PAGE = ["line?lang=en", "health", "overview", "line?lang=he", "quality", "structure", "names", "thresholds", "checks-file"]

ASKER = r"""
import collections, json, sys, threading, time
import numpy as np
root, mode, files, page = sys.argv[1], sys.argv[2], sys.argv[3].split(","), sys.argv[4].split(",")
sys.path.insert(0, root + "/backend")
# the weights of the finder are made once: here each takes long enough for a second thread to be making the same ones
pinv = np.linalg.pinv
np.linalg.pinv = lambda *a, **k: (time.sleep(0.005), pinv(*a, **k))[1]
from fastapi.testclient import TestClient
from app.main import app
client = TestClient(app, raise_server_exceptions=False)
ids = [client.post("/api/files/open", json={"paths": [root + "/" + f]}).json()["opened"][0]["id"] for f in files]
# (what computes the most first: those are the ones that meet)
todo = collections.deque((f"{files[k]} {u}", f"/api/runs/{i}/{u}") for u in page for k, i in enumerate(ids))
out = {}
gate = threading.Barrier(1 if mode == "alone" else 10)
def work():
    gate.wait()
    while True:
        try:
            name, url = todo.popleft()
        except IndexError:
            return
        r = client.get(url)
        out[name] = [r.status_code, r.text]
workers = [threading.Thread(target=work) for _ in range(gate.parties)]
for w in workers:
    w.start()
for w in workers:
    w.join()
print("\nANSWERS " + json.dumps(out))
"""


def asked(mode, tmp_path):
    env = {**os.environ, "HOME": str(tmp_path / mode), "USERPROFILE": str(tmp_path / mode), "SV_ALLOWED_HOSTS": "testserver"}
    p = subprocess.run([sys.executable, "-c", ASKER, ROOT, mode, ",".join(FILES), ",".join(PAGE)], env=env, capture_output=True, text=True, timeout=120)
    assert p.returncode == 0, p.stderr[-3000:]
    return json.loads(p.stdout.rsplit("\nANSWERS ", 1)[1]), p.stderr


def test_ten_at_once_get_what_one_alone_gets(tmp_path):
    alone, _ = asked("alone", tmp_path)
    assert len(alone) == len(FILES) * len(PAGE) and {code for code, _ in alone.values()} == {200}, {k: v[0] for k, v in alone.items() if v[0] != 200}
    together, log = asked("at-once", tmp_path)
    wrong = {k: v[0] for k, v in together.items() if v != alone[k]}
    at = log.find("Traceback (most recent call last)")
    assert not wrong, f"{len(wrong)} answers differ (or 500): {wrong}\n{log[at:at + 3000] if at >= 0 else ''}"
