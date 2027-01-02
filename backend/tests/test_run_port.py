"""C8 (student review): a second start on a busy --port says what to do, not a traceback."""
import os
import socket
import subprocess
import sys
import time

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def test_busy_port_is_said(tmp_path):
    with socket.socket() as holder:
        holder.bind(("127.0.0.1", 0))
        holder.listen(1)
        port = holder.getsockname()[1]
        env = {**os.environ, "HOME": str(tmp_path), "USERPROFILE": str(tmp_path)}
        r = subprocess.run([sys.executable, os.path.join(ROOT, "run.py"), "--no-open", "--no-build", "--port", str(port)],
                           capture_output=True, text=True, timeout=120, env=env, cwd=ROOT)
    assert r.returncode == 2, (r.stdout, r.stderr)
    assert f"port {port} is in use" in r.stderr and f"http://127.0.0.1:{port}" in r.stderr
    assert "Traceback" not in r.stderr


THIEF = """import runpy, socket, sys, uvicorn
run = uvicorn.Server.run
def late(self, *a, **k):
    with socket.socket() as s:
        try:
            s.bind(("127.0.0.1", self.config.port))
            print("taken", flush=True)
            sys.stdout.flush()
            return run(self, *a, **k)
        except OSError:
            print("held", flush=True)
    return run(self, *a, **k)
uvicorn.Server.run = late
sys.argv = ["run.py", "--no-open", "--no-build"]
runpy.run_path(sys.argv[0], run_name="__main__")
"""


def test_nobody_takes_the_port_while_the_app_is_starting(tmp_path):
    """Seen once on GitHub (2027-01-01): *the app's server stopped while starting*. Here another asks for the port at the worst moment."""
    env = {**os.environ, "HOME": str(tmp_path), "USERPROFILE": str(tmp_path)}
    p = subprocess.Popen([sys.executable, "-c", THIEF], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env, cwd=ROOT)
    said = []
    try:
        for line in p.stdout:
            said.append(line)
            if "running at" in line:
                break
    finally:
        p.kill()
        p.wait()
        p.stdout.close()
    assert "held\n" in said and "running at" in said[-1], "".join(said)[-3000:]


def test_an_answer_is_not_kept_waiting_on_the_held_port():
    """Held with a bare socket.socket(), the body of every short answer came 40 ms after its head (Nagle's wait), and three browser tests fell on it."""
    import asyncio
    import importlib.util
    spec = importlib.util.spec_from_file_location("sv_run", os.path.join(ROOT, "run.py"))
    assert spec and spec.loader
    run = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(run)

    async def accepted():
        got = asyncio.get_running_loop().create_future()
        held = run.take_port(0)
        server = await asyncio.start_server(lambda r, w: got.set_result(w), sock=held)
        _, mine = await asyncio.open_connection(*held.getsockname())
        w = await got
        on = w.get_extra_info("socket").getsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY)
        mine.close()
        w.close()
        server.close()
        return on

    assert asyncio.run(accepted()) != 0


def _listening(pid):
    """the local addresses of every TCP socket this process listens on (Linux: its own file handles against the kernel's table)"""
    mine = set()
    for fd in os.listdir(f"/proc/{pid}/fd"):
        try:
            link = os.readlink(f"/proc/{pid}/fd/{fd}")
        except OSError:
            continue
        if link.startswith("socket:["):
            mine.add(link[8:-1])
    out = []
    for table in ("tcp", "tcp6"):
        if not os.path.exists(f"/proc/{pid}/net/{table}"):                   # a computer without IPv6
            continue
        with open(f"/proc/{pid}/net/{table}") as fh:
            for row in map(str.split, fh.readlines()[1:]):
                if row[3] == "0A" and row[9] in mine:                        # 0A: LISTEN
                    address, port = row[1].split(":")
                    out.append((address, int(port, 16)))
    return out


# pywebview's two calls, with no screen: the window's own start of the server (run.py _window_boot)
WINDOW = """import time
class Window:
    def __getattr__(self, name):
        return lambda *a, **k: None
def create_window(*a, **k):
    return Window()
def start(boot, window, **k):
    boot(window)
    time.sleep(600)
"""


@pytest.mark.skipif(not os.path.isdir("/proc/self/net"), reason="reads the kernel's table of sockets (Linux)")
@pytest.mark.parametrize("way, args", [("no window", ["--no-open"]), ("the browser", ["--browser"]), ("its own window", [])])
def test_it_listens_on_this_computer_alone(tmp_path, way, args):
    """CLAUDE.md: the app listens only on 127.0.0.1 - started each of the ways it is started, and its sockets looked at"""
    (tmp_path / "webview").mkdir()
    (tmp_path / "webview" / "__init__.py").write_text(WINDOW)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = {**os.environ, "HOME": str(tmp_path), "USERPROFILE": str(tmp_path), "BROWSER": "true", "PYTHONPATH": str(tmp_path)}
    env.pop("SV_SAFE_GRAPHICS", None)
    with open(tmp_path / "said.txt", "w") as said:
        p = subprocess.Popen([sys.executable, os.path.join(ROOT, "run.py"), "--no-build", "--port", str(port), *args],
                             stdout=said, stderr=subprocess.STDOUT, env=env, cwd=ROOT)
    try:
        end = time.time() + 90
        while f"running at http://127.0.0.1:{port}" not in (tmp_path / "said.txt").read_text():
            assert p.poll() is None and time.time() < end, (way, (tmp_path / "said.txt").read_text())
            time.sleep(.1)
        assert _listening(p.pid) == [("0100007F", port)], way                  # 127.0.0.1, and nothing else
    finally:
        p.kill()
        p.wait(30)
