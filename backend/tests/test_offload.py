"""1.40: analyses in worker processes (svcore/offload.py) - the same answer as in place, errors come back as they
are, and a worker never outlives the app (killed without its atexit)."""
import os
import signal
import subprocess
import sys
import textwrap
import time

import numpy as np
import pytest

from svcore import bytestream as bs, offload

ROOT = os.path.join(os.path.dirname(__file__), "..")


@pytest.fixture()
def pool():
    offload.enable(1)
    yield
    offload.shutdown()
    offload._workers = 0


def test_in_a_worker_the_same_answer_and_the_same_errors(pool):
    rng = np.random.default_rng(0)
    frames = b"".join(b"\xaa\x55" + bytes([4, 1]) + bytes(rng.integers(0, 256, 4, dtype=np.uint8)) for _ in range(300))
    y = np.frombuffer(frames, dtype=np.uint8).astype(float)
    t = np.arange(len(y)) * 1e-3
    bs._CACHE.clear()
    far = bs.decode([(t, y)])
    offload._workers = 0
    bs._CACHE.clear()
    here = bs.decode([(t, y)])
    assert far["count"] == here["count"] == 300 and far["header"] == here["header"]
    offload.enable(1)
    with pytest.raises(bs.StreamError):
        bs._decode(t[:50], np.zeros(50, dtype=np.uint8), {})


@pytest.mark.skipif(os.name == "nt", reason="os.kill(pid, 0) ends a process on Windows; the Windows path is OpenProcess")
def test_a_worker_ends_when_the_app_is_killed():
    code = textwrap.dedent(f"""
        import sys, time
        sys.path.insert(0, {ROOT!r})
        from svcore import offload
        offload.enable(1)
        pid = offload._get().submit(__import__("os").getpid).result()
        print(pid, flush=True)
        time.sleep(60)
    """)
    p = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, text=True)
    worker = int(p.stdout.readline())
    p.send_signal(signal.SIGKILL if hasattr(signal, "SIGKILL") else signal.SIGTERM)   # no atexit
    p.wait(10)
    for _ in range(50):
        try:
            os.kill(worker, 0)
        except ProcessLookupError:
            return
        time.sleep(0.2)
    os.kill(worker, signal.SIGKILL)
    pytest.fail("the worker outlived the app")
