"""Programs started from the study engine (svcore/launch/outside.py), as processes, on every system. What a manager that lost its study starts:
test_remote_runs.py."""
import os
import subprocess
import sys
import threading

import pytest

from svcore.launch import basics, outside, processes

posix = pytest.mark.skipif(os.name == "nt", reason="Windows has no shell to wait in: what is started runs while the question is asked")


@pytest.fixture
def asked(monkeypatch):
    """Something asks, as another computer's manager does; what it does at each question can be put in."""
    asks, at = [], {}

    def ask():
        asks.append(1)
        at.get(len(asks), lambda: None)()
    monkeypatch.setattr(outside, "BEFORE", [ask])
    return asks, at


def test_what_starts_is_asked_about_and_goes_on(tmp_path, asked):
    """A study that is still this computer's: its run goes on, with its output and its code."""
    say = [sys.executable, "-c", "import sys; print('out'); print('bad', file=sys.stderr); sys.exit(3)"]
    proc = outside.start(say, str(tmp_path))
    assert (sorted(proc.communicate(timeout=30)[0].split()), proc.returncode, len(asked[0])) == ([b"bad", b"out"], 3, 2)
    got = outside.run(say, str(tmp_path))
    assert (got.stdout, got.stderr, got.returncode) == ("out\n", "bad\n", 3)
    with open(tmp_path / "log", "w") as f:
        assert outside.run(say, str(tmp_path), f).returncode == 3
    assert sorted((tmp_path / "log").read_text().split()) == ["bad", "out"]
    with pytest.raises(subprocess.TimeoutExpired):
        outside.run([sys.executable, "-c", "import time; time.sleep(60)"], str(tmp_path), timeout=0.3)


def test_the_program_gets_what_it_was_given(tmp_path, asked):
    """Its arguments as they are, its folder, its environment, nothing to read, and the process whose number is known."""
    odd = ["a b", "$HOME", "it's", '"q"', "*", "", "-x"]
    tell = "import os, sys; print([sys.argv[1:], os.getcwd(), os.environ.get('DYLD_SV'), os.environ.get('SV_X'), sys.stdin.read(), os.getpid()])"
    env = {**os.environ, "SV_X": "1", "DYLD_SV": "x'y z"}
    proc = outside.start([sys.executable, "-c", tell, *odd], str(tmp_path), env=env)
    assert eval(proc.communicate(timeout=30)[0]) == [odd, os.path.realpath(tmp_path), "x'y z", "1", "", proc.pid]


@posix
def test_a_program_that_is_not_there_is_an_exit_code_and_a_line(tmp_path, asked):
    proc = outside.start(["no-such-program"], str(tmp_path))
    assert b"no-such-program" in proc.communicate(timeout=30)[0] and proc.returncode == 127


@posix
def test_when_the_question_fails_nothing_has_run_and_nothing_is_left(tmp_path, asked, monkeypatch):
    def fails():
        raise OSError("the disk is full")
    made, popen = [], subprocess.Popen
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **k: made.append(popen(*a, **k)) or made[-1])
    for k in range(20):
        asked[0].clear()
        asked[1][2] = fails
        with pytest.raises(OSError, match="full"):
            outside.start(["touch", str(tmp_path / f"{k}.txt")], str(tmp_path), tree=bool(k % 2))
    assert len(made) == 20 and all(p.wait(30) for p in made) and not list(tmp_path.glob("*.txt"))


def test_stop_pressed_while_it_is_being_started_ends_it(tmp_path, asked, monkeypatch):
    """Whoever pressed found no process in the list: it went on to its end."""
    rdir, stop, found = str(tmp_path), threading.Event(), []
    monkeypatch.setitem(basics._STOPS, rdir, stop)
    asked[1][2] = lambda: (stop.set(), found.append(dict(basics._PROCS.get(rdir) or {})))
    code = []
    th = threading.Thread(target=lambda: code.append(processes._run_process([sys.executable, "-c", "import time; time.sleep(120)"], rdir, str(tmp_path / "submit.log"), rdir, "r1", None)))
    th.start()
    th.join(60)
    assert found == [{}] and code == [basics.STOPPED]
