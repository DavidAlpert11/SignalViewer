"""Programs started from the study engine (svcore/launch/outside.py), as processes, on every system. What a manager that lost its study starts:
test_remote_runs.py."""
import os
import shutil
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
    """Its arguments as they are, its folder, its environment - names no shell knows too (a cluster's exported `module`) -, nothing to read, and the
    process whose number is known."""
    odd = ["a b", "$HOME", "it's", '"q"', "*", "", "-x"]
    names = {"SV_X": "1", "DYLD_SV": "x'y z", **({} if os.name == "nt" else {"BASH_FUNC_module%%": "() { echo hi;\n}", "a.b": "dot", "1X": "n", "IFS": ":", "OPTIND": "9"})}
    tell = f"import os, sys; print([sys.argv[1:], os.getcwd(), {{k: os.environ.get(k) for k in {list(names)!r}}}, sys.stdin.read(), os.getpid()])"
    proc = outside.start([sys.executable, "-c", tell, *odd], str(tmp_path), env={**os.environ, **names})
    assert eval(proc.communicate(timeout=30)[0]) == [odd, os.path.realpath(tmp_path), names, "", proc.pid]


@pytest.mark.skipif(not shutil.which("bash"), reason="no bash")
@posix
def test_an_exported_function_of_the_shell_that_started_the_app_is_there(tmp_path, asked):
    (tmp_path / "run.sh").write_text("#!/usr/bin/env bash\nmodule load matlab\n")
    (tmp_path / "run.sh").chmod(0o755)
    proc = outside.start(["./run.sh"], str(tmp_path), env={**os.environ, "BASH_FUNC_module%%": "() {  echo loaded $2\n}"})
    assert (proc.communicate(timeout=30)[0], proc.returncode) == (b"loaded matlab\n", 0)


@pytest.mark.parametrize("ways", ["asked", "plain"])
@pytest.mark.parametrize("what, code", [("missing", "start_missing"), ("missing in a folder", "start_missing"), ("denied", "start_denied"), ("interpreter", "start_interpreter"), ("env", "start_interpreter"),
                                        ("ends 127", None)])
def test_a_program_that_never_started_is_said_so(tmp_path, asked, monkeypatch, ways, what, code):
    """Not "ended with exit code 127": what could not be started, why, and what to look at - the same from the app and in another computer's manager."""
    if os.name == "nt" and not what.startswith("missing"):
        pytest.skip("Windows knows no such file")
    if ways == "plain":
        monkeypatch.setattr(outside, "BEFORE", [])
    prog = tmp_path / "solver"
    if what in ("denied", "interpreter", "env", "ends 127"):
        prog.write_text({"interpreter": "#!/no/such/python9\n", "env": "#!/usr/bin/env no-such-python\n", "ends 127": "#!/bin/sh\necho no licence\nexit 127\n"}.get(what, "#!/bin/sh\n"))
        prog.chmod(0o644 if what == "denied" else 0o755)
    name = "no-such-solver" if what == "missing" else str(prog)
    rdir = str(tmp_path)
    got = processes._run_process([name, "-x"], rdir, str(tmp_path / "submit.log"), rdir, "r1", None)
    said = processes._last_said(basics.run_log(rdir, "r1"), short=False)
    start = outside.never_started(said)
    if code is None:
        assert (got, said, start) == (127, "no licence", None)
        return
    assert got == 127 and start and (start["code"], start["program"]) == (code, name), said
    assert start["name"] == {"interpreter": "/no/such/python9", "env": "no-such-python"}.get(what, "")
    assert said.startswith(f"could not start: {name}: ") and said.endswith("Check that it is there and may be run.")
    assert (tmp_path / "submit.log").read_text().count("could not start: ") >= 1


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
