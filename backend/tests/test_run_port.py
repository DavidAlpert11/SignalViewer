"""C8 (student review): a second start on a busy --port says what to do, not a traceback."""
import os
import socket
import subprocess
import sys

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
