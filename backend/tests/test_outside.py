"""Programs started from the study engine (svcore/launch/outside.py), as processes, on every system. What a manager that lost its study starts:
test_remote_runs.py."""
import subprocess
import sys

import pytest

from svcore.launch import outside


def test_what_starts_is_asked_about_and_goes_on(tmp_path, monkeypatch):
    """A study that is still this computer's: its run is let go again, with its output and its code."""
    asked = []
    monkeypatch.setattr(outside, "BEFORE", [lambda: asked.append(1)])
    say_ = [sys.executable, "-c", "import sys; print('out'); print('bad', file=sys.stderr); sys.exit(3)"]
    proc = outside.start(say_, str(tmp_path))
    assert (sorted(proc.communicate(timeout=30)[0].split()), proc.returncode, len(asked)) == ([b"bad", b"out"], 3, 2)
    got = outside.run(say_, str(tmp_path))
    assert (got.stdout, got.stderr, got.returncode) == ("out\n", "bad\n", 3)
    with open(tmp_path / "log", "w") as f:
        assert outside.run(say_, str(tmp_path), f).returncode == 3
    assert sorted((tmp_path / "log").read_text().split()) == ["bad", "out"]
    with pytest.raises(subprocess.TimeoutExpired):
        outside.run([sys.executable, "-c", "import time; time.sleep(60)"], str(tmp_path), timeout=0.3)
