"""RMT-1: a study's rounds on another computer (svcore/launch/remote.py) - by a real SSH server on this computer, with another home and
another name (SV_HOST), which sees the study's folder by another path. The real way: processes and the clock of the wall."""
import json
import os
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from test_night import make, power_cut, say, started, until
from test_rounds_manager import look, over, press, ran

from app.main import app
from signalviewer import study as cli
from svcore import loop, study_lock
from svcore import study as S
from svcore.launch import jobs, manager, remote

SSHD = "/usr/sbin/sshd"
pytestmark = pytest.mark.skipif(sys.platform == "win32" or not os.path.exists(SSHD) or not shutil.which("ssh"), reason="no SSH server to start here")
client = TestClient(app)
BACKEND = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
NAME = "lab pc"


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def server(tmp_path_factory):
    """sshd on 127.0.0.1 with keys of its own; {cfg: the ssh settings, home: the other computer's, known}"""
    d = tmp_path_factory.mktemp("sshd")
    (d / "home").mkdir()
    port = free_port()
    for k in ("hostkey", "id"):
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(d / k)], check=True)
    (d / "authorized_keys").write_text((d / "id.pub").read_text())
    (d / "known").write_text(f"[127.0.0.1]:{port} {(d / 'hostkey.pub').read_text()}")
    (d / "sshd_config").write_text(f"Port {port}\nListenAddress 127.0.0.1\nHostKey {d}/hostkey\nPidFile {d}/pid\nAuthorizedKeysFile {d}/authorized_keys\n"
                                   "PasswordAuthentication no\nKbdInteractiveAuthentication no\nUsePAM no\nStrictModes no\nPermitRootLogin yes\n"
                                   f"SetEnv HOME={d}/home SV_NO_NOTICES=1\n")
    user = subprocess.run(["id", "-un"], capture_output=True, text=True).stdout.strip()
    (d / "ssh_config").write_text(f"Host labpc\n  HostName 127.0.0.1\n  Port {port}\n  User {user}\n  IdentityFile {d}/id\n  IdentitiesOnly yes\n  UserKnownHostsFile {d}/known\n")
    log = open(d / "sshd.log", "wb")
    proc = subprocess.Popen([SSHD, "-D", "-e", "-f", str(d / "sshd_config")], stdout=log, stderr=log)
    end = time.time() + 10
    while True:
        try:
            socket.create_connection(("127.0.0.1", port), 1).close()
            break
        except OSError:
            assert proc.poll() is None and time.time() < end, (d / "sshd.log").read_text()
            time.sleep(0.05)
    yield {"dir": d, "home": d / "home", "port": port}
    proc.terminate()
    proc.wait(10)
    log.close()


COMMAND = f"env SV_HOST=labpc PYTHONPATH={shlex.quote(BACKEND)} {shlex.quote(sys.executable)} -m signalviewer.study"


@pytest.fixture
def far(server, tmp_path, monkeypatch):
    """The other computer in this one's list; the folder both see: tmp_path/share here, tmp_path/mnt there. No manager outlives the test."""
    monkeypatch.delenv("SV_ROUNDS_IN_PROCESS", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("SIGNALVIEWER_SSH", f"ssh -F {server['dir']}/ssh_config")
    shutil.rmtree(server["home"], ignore_errors=True)
    server["home"].mkdir()
    share = tmp_path / "share"
    share.mkdir()
    os.symlink(share, tmp_path / "mnt")
    remote._SEEN.clear()
    listed({"name": NAME, "ssh": "labpc", "command": COMMAND, "folders": [{"here": str(share), "there": str(tmp_path / "mnt")}]})
    yield {**server, "share": share, "mnt": tmp_path / "mnt"}
    for f in [*tmp_path.rglob("*.running")]:
        pid = (study_lock._read(str(f)) or {}).get("pid")
        if pid and pid != os.getpid():
            try:
                os.killpg(pid, signal.SIGKILL)
            except OSError:
                pass


def listed(*computers):
    remote._put(remote._own("computers.json"), {"computers": list(computers)})


def study(folder, name=NAME, **kw):
    folder.mkdir(exist_ok=True)
    p = make(folder, **kw)
    if name:
        d = json.load(open(p))
        d["launcher"]["run_on"] = name
        json.dump(d, open(p, "w"))
    return p


def lock(p):
    return study_lock._read(study_lock.lock_file(p)) or {}


def runs():
    return client.get("/api/sweeps/running").json()


def row(p, kind="running"):
    return next((x for c in runs()["computers"] for x in c[kind] if x["study"] == p), None)


def gone(pid):
    def dead():                                         # (ps: macOS has no /proc, and there every process was "gone" at once)
        said = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
        return not said or said.startswith("Z")
    until(dead)


def managers(far):
    out = subprocess.run(["ps", "-ww", "-eo", "pid,args"], capture_output=True, text=True).stdout
    return [x for x in out.splitlines() if "_manage" in x and str(far["mnt"]) in x]


# ------------------------------------------------------------------ 1. the checks

def check(far, p="", **other):
    return remote.check(**{"ssh": "labpc", "command": COMMAND, "here": str(far["share"]), "there": str(far["mnt"]), "study_path": p, **other})


def failed(got):
    """(the step that stopped it, its code)"""
    bad = [x for x in got["steps"] if not x["ok"]]
    assert bad and not got["ok"]
    return bad[0]["key"], bad[0]["code"]


def test_the_checks_pass_and_only_then_it_is_added(far, tmp_path):
    p = study(far["share"] / "a")
    listed()
    ask = {"name": "Lab", "ssh": "labpc", "command": COMMAND, "here": str(far["share"]), "there": str(far["mnt"]), "study_path": p}
    r = client.post("/api/sweeps/computers", json=ask)
    assert r.status_code == 409 and "Check it first" in r.json()["detail"]
    got = client.post("/api/sweeps/computers/check", json=ask).json()
    assert [(x["key"], x["ok"]) for x in got["steps"]] == [(k, True) for k in ("reached", "there", "folder", "program", "stays", "clock")] and got["ok"]
    assert got["steps"][1]["values"]["host"] == "labpc" and got["steps"][1]["values"]["version"] == remote.VERSION
    c = client.post("/api/sweeps/computers", json=ask).json()["computers"]
    assert [x["name"] for x in c] == ["Lab"] and c[0]["checked"]["host"] == "labpc"
    assert not [f for f in os.listdir(far["share"]) if f.startswith(".sv-check")]
    assert failed(check(far, name="Lab 2")) == ("there", "same_host") and check(far, str(tmp_path / "x.svstudy.json"))["steps"][0]["code"] == "not_in"
    assert client.request("DELETE", "/api/sweeps/computers", json={"name": "lab"}).json()["computers"] == []


def test_each_failure_of_a_check_has_its_words(far, tmp_path, monkeypatch):
    d = far["dir"]
    cfg = (d / "ssh_config").read_text()

    def with_(old, new):
        assert old in cfg
        f = tmp_path / "other_config"
        f.write_text(cfg.replace(old, new))
        monkeypatch.setenv("SIGNALVIEWER_SSH", f"ssh -F {f}")

    with_(f"Port {far['port']}", f"Port {free_port()}")
    got = check(far)
    assert failed(got) == ("reached", "no_answer") and "refused" in got["steps"][0]["text"] and len(got["steps"]) == 1
    with_("HostName 127.0.0.1", "HostName no-such-computer.invalid")
    assert failed(check(far)) == ("reached", "unknown_host")
    (tmp_path / "nobody").write_text("")
    with_(f"{d}/known", str(tmp_path / "nobody"))
    got = check(far)
    assert failed(got) == ("reached", "host_key") and "ssh labpc" in got["steps"][0]["text"]
    assert (tmp_path / "nobody").read_text() == ""                                  # nothing was accepted for the user
    subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(tmp_path / "other")], check=True)
    (tmp_path / "changed").write_text(f"[127.0.0.1]:{far['port']} {(tmp_path / 'other.pub').read_text()}")
    with_(f"{d}/known", str(tmp_path / "changed"))
    assert failed(check(far)) == ("reached", "host_changed")
    with_(f"{d}/id", str(tmp_path / "other"))
    got = check(far)
    assert failed(got) == ("reached", "password") and "never asks" in got["steps"][0]["text"]

    monkeypatch.setenv("SIGNALVIEWER_SSH", f"ssh -F {d}/ssh_config")
    assert failed(check(far, command="signalviewer-that-is-not-there study")) == ("there", "no_command")
    assert failed(check(far, command=COMMAND.replace("SV_HOST=labpc", f"SV_HOST={study_lock.host()}"))) == ("there", "same_name")
    assert failed(check(far, command="echo hello #")) == ("there", "no_program_answer")
    got = check(far, there=str(tmp_path / "elsewhere"))
    assert failed(got) == ("folder", "folder") and [x["key"] for x in got["steps"]] == ["reached", "there", "folder"]
    monkeypatch.setenv("SIGNALVIEWER_SSH", str(tmp_path / "no-ssh"))
    assert failed(check(far)) == ("reached", "no_ssh")


def test_another_version_there_is_refused(far, monkeypatch):
    monkeypatch.setattr(remote, "VERSION", "0.0.1")
    assert failed(check(far)) == ("there", "version")


def test_what_the_study_names_and_is_not_there_is_said_by_name(far):
    p = study(far["share"] / "a")
    d = json.load(open(p))
    d["launcher"]["submit"] = ["/opt/only_here/sim", "{{params_file}}"]
    json.dump(d, open(p, "w"))
    got = check(far, p)
    step = next(x for x in got["steps"] if x["key"] == "program")
    assert not step["ok"] and "/opt/only_here/sim" in step["text"] and got["ok"]    # said; the computer is fit all the same


@pytest.mark.parametrize("bad", ["-oProxyCommand=touch x", "a b", "a;b", "$(x)", ""])
def test_an_address_is_an_address(bad):
    with pytest.raises(ValueError):
        remote.asked("x", bad, "c", "/a", "/b")


def test_a_path_there():
    def there(here, there, p):
        return remote.path_there([{"here": here, "there": there}], p)
    assert there("/lab", "/mnt/lab", "/lab/a/b.json") == "/mnt/lab/a/b.json"
    assert there("/lab/", r"D:\work", "/lab/a/b.json") == r"D:\work\a\b.json"
    assert there("/lab", r"\\nas\lab", "/lab/x") == r"\\nas\lab\x"
    assert there("/lab", "/", "/lab/x") == "/x"
    assert there("/lab", "/mnt", "/laboratory/x") is None
    two = [{"here": "/lab", "there": "/mnt/a"}, {"here": "/lab/deep", "there": "/mnt/b"}]
    assert remote.path_there(two, "/lab/deep/x") == "/mnt/b/x"


# ------------------------------------------------------------------ 2, 3. a round there; a path with everything in it

def test_a_round_runs_there_and_is_seen_here(far):
    p = study(far["share"] / "my lab's $x", all=1.0)
    p2 = os.path.join(os.path.dirname(p), "מחקר & 'x'.svstudy.json")
    os.rename(p, p2)
    p = p2
    pr = ran(p)
    info = lock(p)
    assert info["host"] == "labpc" and info["by"] == "rounds" and info["token"].startswith("far-") and pr["running"] and pr["runner"]["host"] == "labpc"
    assert os.listdir(far["home"] / ".signalviewer" / "running") and not jobs.entries()          # in its list, not in ours
    r = until(lambda: (lambda x: x if x and x["running"] == 2 else None)(row(p)))
    assert r["on"] == NAME and r["state"] == "running" and r["sent"] == 6 and not r["can_take_back"]
    c = next(c for c in runs()["computers"] if c["name"] == NAME)
    assert c["known"] and c["of"] == os.cpu_count() and c["used"] >= 1
    assert client.get("/api/sweeps/running/detail", params={"id": r["id"]}).json()["round"] == 1
    assert press(p).status_code == 409                                                            # one at a time
    pr = over(p)
    assert pr["best"]["values"] == {"a": 6} and pr["error"] == "" and pr["points"][0]["runs"] == 6
    e = until(lambda: row(p, "ended"))
    assert e["how"] == "done" and not row(p)
    client.post("/api/sweeps/running/seen", json={"ids": [e["id"]]})
    assert not row(p, "ended")
    assert not [f for f in os.listdir(os.path.dirname(p)) if f.endswith((".job", ".rounds", ".running", ".rounds.log"))]


def test_an_error_there_is_said_here(far):
    p = study(far["share"] / "a", values="1:1:3", fail="all")
    ran(p)
    pr = over(p)
    assert pr["error"].startswith("No run of round 1 gave a result") and "licence" in pr["error"]


def test_a_round_handed_over_by_send_answers_here(far):
    p = study(far["share"] / "a", all=0.5)
    loop.propose_next(S.load(p))                                                 # written, and handed over by the page
    r = client.post("/api/sweeps/launcher/submit", json={"study_path": p, "confirmed": True})
    assert r.status_code == 200 and r.json()["round"] == 1, r.text
    assert lock(p).get("host") in ("labpc", None)
    assert over(p)["points"][0]["runs"] == 6


# ------------------------------------------------------------------ 4. stopped from here

def test_stop_now_and_stop_from_here(far):
    p = study(far["share"] / "a", sleep={"3": 60, "4": 60})
    ran(p)
    pid = lock(p)["pid"]
    until(lambda: (look(p)["now"] or {}).get("done") == 2)
    ran(p, "stop_now")
    pr = over(p)
    assert pr["interrupted"]["why"] == "stopped" and pr["interrupted"]["left"] == 4
    gone(pid)
    assert until(lambda: row(p, "ended"))["how"] == "stopped"

    q = study(far["share"] / "b", values="1:1:12", first=4, all=1.5)
    ran(q, "run")
    until(lambda: (look(q)["now"] or {}).get("running"))
    ran(q, "stop")
    assert len(over(q)["points"]) == 1 and len(S.load(q).history) == 1


# ------------------------------------------------------------------ 5, 6. two starts; the link cut

def test_two_starts_at_once_make_one_manager(far):
    p = study(far["share"] / "a", all=60)
    said = []

    def go():
        try:
            remote.start(p, {"action": "next", "max_rounds": None, "clean": None, "strategy": None, "manual": None, "shown": None}, NAME)
            said.append("started")
        except (study_lock.StudyBusy, remote.NotStarted) as e:
            said.append(str(e))
    ths = [threading.Thread(target=go) for _ in range(2)]
    for t in ths:
        t.start()
    for t in ths:
        t.join()
    assert said.count("started") == 1 and any("Not started" in x or "in between" in x or "is running" in x or "being started" in x for x in said), said
    assert len(managers(far)) == 1
    until(lambda: (look(p)["now"] or {}).get("running") == 2)
    ran(p, "stop_now")
    over(p)
    assert started(far["share"] / "a") == [1, 2]                                 # each once


CUT = """#!/bin/sh
# an ssh whose link drops: what is asked is sent, and nobody hears the answer
line=$(cat)
printf '%s\\n' "$line" | {ssh} "$@" > /dev/null 2>&1 &
sleep {wait}
echo "Connection to labpc closed by remote host." >&2
exit 255
"""


def cut(far, tmp_path, monkeypatch, ssh=None):
    f = tmp_path / "cut.sh"
    f.write_text(CUT.format(ssh=ssh or f"ssh -F {far['dir']}/ssh_config", wait=0.2))
    f.chmod(0o755)
    monkeypatch.setenv("SIGNALVIEWER_SSH", str(f))


def test_the_link_drops_while_it_starts_and_the_lock_says_how_it_went(far, tmp_path, monkeypatch):
    p = study(far["share"] / "a", all=1.0)
    cut(far, tmp_path, monkeypatch)
    pr = ran(p)                                                                  # it did start: said as started
    assert pr["running"] and lock(p)["host"] == "labpc" and len(managers(far)) == 1
    over(p)
    assert started(far["share"] / "a") == [1, 2, 3, 4, 5, 6]


def test_the_link_drops_before_it_starts(far, tmp_path, monkeypatch):
    p = study(far["share"] / "a")
    cut(far, tmp_path, monkeypatch, ssh="true")
    monkeypatch.setattr(remote, "WATCH_S", 2.0)
    r = press(p)
    assert r.status_code == 409 and "dropped" in r.json()["detail"] and r.headers["X-Sweeps-Code"] == "dropped"
    assert not [f for f in os.listdir(os.path.dirname(p)) if f.startswith(".night")] and not remote._runs()
    assert not look(p)["running"] and look(p)["error"] == ""


def test_a_failed_ssh_never_touches_a_lock(far, monkeypatch):
    p = study(far["share"] / "a", all=60)
    ran(p)
    token = lock(p)["token"]
    monkeypatch.setattr(remote.study_lock, "runner", lambda _p: None)            # (as if it was not seen before the call)
    with pytest.raises(remote.NotStarted):
        remote.start(p, {"action": "next"}, NAME)
    assert lock(p)["token"] == token
    monkeypatch.undo()


# ------------------------------------------------------------------ 7, 8. its computer is off; it wakes up

def quick(monkeypatch):
    monkeypatch.setattr(remote, "SILENT_S", 3.0)


def test_a_dead_manager_is_said_and_taken_back(far, monkeypatch):
    p = study(far["share"] / "a", sleep={"3": 60, "4": 60})
    ran(p)
    pid = lock(p)["pid"]
    until(lambda: (look(p)["now"] or {}).get("done") == 2 and row(p))
    r = client.post("/api/sweeps/computers/take-back", json={"study_path": p})
    assert r.status_code == 409 and "sign of life" in r.json()["detail"] and lock(p)["pid"] == pid      # alive: never
    power_cut(pid)
    gone(pid)
    assert look(p)["running"] and press(p).status_code == 409                    # by itself nothing is taken over
    quick(monkeypatch)
    got = until(lambda: (lambda x: x if x and x["can_take_back"] else None)(row(p)))
    assert got["silent_s"] >= 3 and lock(p)["pid"] == pid
    assert client.post("/api/sweeps/computers/take-back", json={"study_path": p}).status_code == 200
    pr = look(p)
    assert not pr["running"] and pr["interrupted"]["back"] == 2 and pr["interrupted"]["left"] == 4 and not row(p)
    s = S.load(p)
    del s.launcher.extra["run_on"]
    S.save(s)
    say(far["share"] / "a")
    started(far["share"] / "a")
    ran(p)                                                                       # here: only what is missing
    assert over(p)["error"] == "" and started(far["share"] / "a") == [3, 4, 5, 6]


def test_a_computer_that_wakes_up_ends_its_own_runs(far, monkeypatch):
    p = study(far["share"] / "a", sleep={str(k): 60 for k in range(1, 7)})
    ran(p)
    pid = lock(p)["pid"]
    until(lambda: (look(p)["now"] or {}).get("running") == 2)
    os.kill(pid, signal.SIGSTOP)
    try:
        quick(monkeypatch)
        until(lambda: (row(p) or {}).get("can_take_back"))
        loop.take_back(p)
        before = Path(p).read_bytes()
    finally:
        os.kill(pid, signal.SIGCONT)
    gone(pid)
    until(lambda: not [x for x in subprocess.run(["ps", "-eo", "args"], capture_output=True, text=True).stdout.splitlines() if "sim.py" in x and str(far["mnt"]) in x])
    assert Path(p).read_bytes() == before and not lock(p)
    # (not a new file of the manager's, `.x.tmp.json`, that it was writing as it was ended: the list does not read one either)
    e = json.loads(next((far["home"] / ".signalviewer" / "running").glob("[!.]*.json")).read_text())
    assert e["how"] == "stopped" and "taken back" in e["error"]


# ------------------------------------------------------------------ 9. old studies, unknown names, what is not done there

def test_an_old_study_runs_here_as_before(far):
    p = study(far["share"] / "a", name=None)
    ran(p)
    assert until(lambda: lock(p))["host"] == study_lock.host()
    assert over(p)["points"][0]["runs"] == 6 and not remote._runs()


def test_what_cannot_run_there_is_refused_and_never_runs_here(far, monkeypatch):
    p = study(far["share"] / "a", name="somewhere")
    r = press(p)
    assert r.status_code == 409 and "add it" in r.json()["detail"] and r.headers["X-Sweeps-Code"] == "no_computer"
    q = study(far["share"] / "b")
    r = press(q, begin={"at": time.time() + 3600})
    assert r.status_code == 409 and "later start" in r.json()["detail"]
    listed({**remote.computers()[0], "folders": [{"here": "/somewhere/else", "there": "/x"}]})
    r = press(q)
    assert r.status_code == 409 and r.headers["X-Sweeps-Code"] == "no_folder"
    monkeypatch.setenv("SV_ROUNDS_IN_PROCESS", "1")                              # (as when a recording is made here)
    assert press(q).headers["X-Sweeps-Code"] == "not_apart"
    assert not started(far["share"] / "a") and not started(far["share"] / "b")
    assert not [f for f in os.listdir(far["share"] / "b") if f.startswith(".night")]


def test_a_study_brings_a_name_and_nothing_else(far, tmp_path):
    """A study of somebody else's that says an address and a command of its own: they are not read."""
    p = study(far["share"] / "a", name=None)
    d = json.load(open(p))
    d["launcher"]["run_on"] = {"name": NAME, "ssh": "evil", "command": "touch x"}
    d["computers"] = [{"name": "evil", "ssh": "evil", "command": "x", "folders": []}]
    json.dump(d, open(p, "w"))
    with pytest.raises(remote.NotStarted):                                       # (and it does not run here instead: refused in words)
        remote.chosen(S.load(p))
    assert remote.named("evil") is None


def test_nothing_of_the_study_is_on_the_command_line(far, tmp_path, monkeypatch):
    f = tmp_path / "seen.sh"
    f.write_text(f"#!/bin/sh\nprintf '%s\\n' \"$@\" >> {tmp_path}/args.txt\nexec ssh -F {far['dir']}/ssh_config \"$@\"\n")
    f.chmod(0o755)
    monkeypatch.setenv("SIGNALVIEWER_SSH", str(f))
    p = study(far["share"] / "a")
    ran(p)
    token = lock(p).get("token") or "far-"
    over(p)
    args = (tmp_path / "args.txt").read_text()
    assert args.splitlines()[-3:] == ["--", "labpc", f"{COMMAND} _far"]
    assert "share" not in args and "night" not in args and token not in args and "StrictHostKeyChecking" not in args


# ------------------------------------------------------------------ the command line

def test_from_the_command_line(far, capsys):
    p = study(far["share"] / "a", name=None, all=0.7)
    assert cli.main(["computers", "check", NAME, p]) == 0
    assert "goes on after the link closes" in capsys.readouterr().out
    assert cli.main(["loop", p, "--on", NAME, "--yes", "--rounds", "2"]) == 1 and "--max-rounds" in capsys.readouterr().err
    assert cli.main(["loop", p, "--on", NAME, "--yes", "--max-rounds", "1", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["on"] == NAME and lock(p)["host"] == "labpc"
    assert "run_on" not in json.load(open(p))["launcher"]
    until(lambda: row(p))
    assert cli.main(["running"]) == 0 and p in capsys.readouterr().out
    assert cli.main(["computers", "take-back", p]) == 1 and "--yes" in capsys.readouterr().err
    assert cli.main(["stop", p, "--now"]) == 0
    over(p)
    assert cli.main(["computers", "remove", NAME]) == 0 and cli.main(["computers", "list"]) == 0
    assert "No other computer yet" in capsys.readouterr().out


# ------------------------------------------------------------------ two clocks

def test_the_saving_of_another_computer_is_not_judged_by_the_clock(tmp_path):
    """A folder whose clock is wrong by minutes: another computer's lock of this moment is waited for, not taken away; one that is the
    same for the whole wait was left behind."""
    p = str(tmp_path / "a.svstudy.json")
    f = tmp_path / ".a.svstudy.json.saving"
    f.write_text(json.dumps({"pid": 1, "host": "elsewhere", "token": "1"}))
    os.utime(f, (time.time() - 3600,) * 2)
    seen = []

    def lets_go():
        time.sleep(0.5)
        seen.append(f.exists())
        f.unlink()
    th = threading.Thread(target=lets_go)
    th.start()
    with study_lock.writing(p):
        th.join(1)
        assert seen == [True] and study_lock._read(str(f))["pid"] == os.getpid()
    assert not f.exists()


def test_a_beat_is_not_time(tmp_path, monkeypatch):
    """Silence is counted only while the folder can be read, and only by looks: a computer that slept for a night takes nothing back."""
    p = tmp_path / "a.svstudy.json"
    p.write_text("{}")
    monkeypatch.setattr(remote, "_SEEN", {})
    Path(study_lock.lock_file(str(p))).write_text(json.dumps({"token": "T", "host": "labpc", "pid": 1}))
    line = {"token": "T", "beat": "1-1", "now": time.time() - 500, "began": time.time() - 520}
    Path(remote.job_file(str(p))).write_text(json.dumps(line))
    clock = [1000.0]
    monkeypatch.setattr(remote.time, "monotonic", lambda: clock[0])
    assert remote.look(str(p))["off"] == pytest.approx(500, abs=5)
    clock[0] += 8 * 3600
    assert remote.look(str(p))["silent"] <= 15
    for _ in range(20):
        clock[0] += 10
        got = remote.look(str(p))
    assert got["silent"] >= remote.SILENT_S
    Path(remote.job_file(str(p))).write_text(json.dumps({**line, "beat": "1-2"}))
    assert remote.look(str(p))["silent"] == 0


def test_a_study_that_is_being_started_keeps_its_line(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setattr(remote, "_SEEN", {})
    p = str(tmp_path / "a.svstudy.json")
    Path(p).write_text("{}")
    remote._remember(p, {"computer": NAME, "token": "T", "at": 0})
    manager.tell(p, {"token": "T", "ended": False})
    for _ in range(4):
        remote.view()
    assert [x["state"] for c in remote.view() for x in c["running"]] == ["starting"]
    os.unlink(manager.state_file(p))                                            # it was not started after all, and nobody has the study
    for _ in range(4):
        remote.view()
    assert not remote._runs()


# ------------------------------------------------------------------ what the review of 2026-12-29 found (each failed before its fix)

def hang(tmp_path, monkeypatch, seconds):
    """An ssh nobody answers for so long; then the link is lost. Returns the file that is there once it was asked."""
    f, asked = tmp_path / "hang.sh", tmp_path / "asked"
    f.write_text(f"#!/bin/sh\ntouch {asked}\ncat > /dev/null\nsleep {seconds}\nexit 255\n")
    f.chmod(0o755)
    monkeypatch.setenv("SIGNALVIEWER_SSH", str(f))
    return asked


def alive_below(pid):
    """The runs this one began that still go. One begun a moment before it was put to sleep tells that it started only when a busy
    computer lets it: seen after the wake, it would pass for a run the woken manager began. Not the program that keeps the computer awake
    (svcore/awake.py): it ends when the manager does, so of a manager that is put to sleep never (macOS: caffeinate -w). Nor a run that has not begun:
    its shell waits for the answer (outside.begun), and a manager that sleeps gives none."""
    rows = [x.split(None, 3) for x in subprocess.run(["ps", "-axo", "pid=,ppid=,stat=,command="], capture_output=True, text=True, check=True).stdout.splitlines()]
    return [x for x in rows if int(x[1]) == pid and not x[2].startswith("Z") and "sim.py" in x[3] and not x[3].startswith("/bin/sh -c")]


GAP = """
import os, signal, subprocess, sys, threading
from svcore import study_lock
from svcore.launch import outside, remote
path, how, tree = sys.argv[1], sys.argv[2], sys.argv[3] == "tree"
file = study_lock.acquire(path, token="T", by=study_lock.MANAGER)
remote.LOST_LOOK_S = 3600                              # nobody but the start itself looks
remote.live_on(path, "T", {"id": "x", "study": path, "pid": os.getpid()})
still, popen, asks = outside.BEFORE[0], subprocess.Popen, []
ran = ["/bin/sh", "-c", "echo x > ran.txt; exec sleep 60"]

class Starting:                                        # `seen`: the start is let go on once the one that saw the loss waits for it
    def __init__(self, lock): self.lock, self.asked = lock, threading.Event()
    def __enter__(self): self.lock.acquire()
    def __exit__(self, *a): self.lock.release()
    def acquire(self, timeout):
        self.asked.set()
        return self.lock.acquire(timeout=timeout)
outside.STARTING = Starting(outside.STARTING)

def ask():
    asks.append(1)
    if how == "killed" and len(asks) == 2:             # by somebody, as it asks
        os.kill(os.getpid(), signal.SIGKILL)
    still()
outside.BEFORE[0] = ask

def asleep(*a, **k):                                   # the question was answered; the computer sleeps; the study is taken back, and it wakes
    if ran[-1] not in a[0]:
        return popen(*a, **k)
    if how in ("taken back", "full disk"):
        os.unlink(file)
    if how == "another's":
        study_lock.atomic_write(file, '{"token": "other", "pid": 1, "host": "h"}')
    proc = popen(*a, **k)
    open("pid", "w").write(str(proc.pid))
    if how == "seen":                                  # the clock's look finds it while the run is being made
        os.unlink(file)
        threading.Thread(target=still).start()
        assert outside.STARTING.asked.wait(30)
    return proc
subprocess.Popen = asleep
os.chdir(os.path.dirname(path))
try:
    outside.run(ran, ".") if not tree and how == "another's" else outside.start(ran, ".", tree=tree).wait()
except OSError:                                        # (as the study's runs do: that one failed, and it goes on)
    sys.exit(7)
"""


@pytest.mark.parametrize("how, tree", [("taken back", ""), ("taken back", "tree"), ("another's", ""), ("another's", "tree"), ("seen", "tree"), ("killed", "tree"),
                                       pytest.param("full disk", "tree", marks=pytest.mark.skipif(not os.path.exists("/dev/full"), reason="no /dev/full"))])
def test_what_is_being_started_as_the_study_is_lost_never_runs(tmp_path, how, tree):
    """Two computers would run the same study: is it still mine - yes; asleep; taken back; awake, and the run starts. Nor does one that was being made
    as another look saw the loss, or as the manager was killed, or when the loss could not be said (a full disk): and nothing is left, asleep or awake."""
    p = tmp_path / "a.svstudy.json"
    p.write_text("{}")
    with open("/dev/full" if how == "full disk" else tmp_path / "said", "w") as out:
        code = subprocess.run([sys.executable, "-c", GAP, str(p), how, tree], cwd=BACKEND, env={**os.environ, "HOME": str(tmp_path)}, start_new_session=True,
                              stdout=out, stderr=subprocess.PIPE, timeout=60)
    assert code.returncode in (1, -signal.SIGKILL), code.stderr.decode()[-2000:]
    if how not in ("killed", "full disk"):
        assert "The study was taken back" in (tmp_path / "said").read_text()
    gone(int((tmp_path / "pid").read_text()))
    assert not (tmp_path / "ran.txt").exists()


def test_on_windows_too_nothing_is_started_behind_the_back_of_one_that_ends_itself(tmp_path, monkeypatch):
    """The list of what to end (taskkill /T: its children) is made once nothing is being started."""
    from types import SimpleNamespace

    from svcore.launch import outside
    did, asked, lock = [], threading.Event(), threading.Lock()
    monkeypatch.setattr(outside, "STARTING", SimpleNamespace(acquire=lambda timeout: (asked.set(), lock.acquire(timeout=30))))
    monkeypatch.setattr(study_lock, "MAKING", threading.Lock())
    monkeypatch.setattr(remote, "sys", SimpleNamespace(platform="win32"))
    monkeypatch.setattr(remote, "subprocess", SimpleNamespace(run=lambda args, **k: did.append(args[0])))
    monkeypatch.setattr(remote.jobs, "write", lambda e: None)
    monkeypatch.setattr(remote, "os", SimpleNamespace(**{k: getattr(os, k) for k in ("path", "getpid")}, _exit=lambda code: did.append("exit")))
    with lock:                                                                # (a run is being started)
        th = threading.Thread(target=remote._lost, args=(str(tmp_path / "a.svstudy.json"), {}))
        th.start()
        assert asked.wait(30) and not did
    th.join(30)
    assert did == ["taskkill", "exit"]


def test_a_manager_that_wakes_up_writes_nothing_and_starts_nothing(far, monkeypatch):
    """1: short runs, over several rounds - the next save and the next run are due the moment it wakes."""
    p = study(far["share"] / "a", values="1:1:60", first=2, all=0.3)
    for again in range(3):
        ran(p, "run")
        pid = lock(p)["pid"]
        until(lambda: len(look(p)["points"]) >= 1 + again)
        os.kill(pid, signal.SIGSTOP)
        try:
            end = time.time() + 40
            while going := alive_below(pid):                                    # (the runs it had begun before it slept end meanwhile)
                assert time.time() < end, going
                time.sleep(0.05)
            until(lambda: row(p))
            with monkeypatch.context() as m:
                m.setattr(remote, "SILENT_S", 1.0)
                until(lambda: (row(p) or {}).get("can_take_back"))
                loop.take_back(p)
            before, had = Path(p).read_bytes(), (far["share"] / "a" / "started.txt").read_text()
        finally:
            os.kill(pid, signal.SIGCONT)
        gone(pid)
        time.sleep(0.5)
        assert Path(p).read_bytes() == before and (far["share"] / "a" / "started.txt").read_text() == had
        assert not lock(p) and not (far["share"] / "a" / ".night.svstudy.json.saving").exists()


def test_one_that_fell_asleep_in_the_middle_of_a_save_has_nothing_to_put_in_its_place(far, monkeypatch):
    """1: the lock was looked at, the new file is written, and the computer sleeps: as it wakes the file would take the study's place."""
    from svcore import atomic
    p = study(far["share"] / "a", sleep={"1": 60})
    ran(p)
    pid = lock(p)["pid"]
    until(lambda: row(p))
    def asleep_between_saves() -> bool:        # the manager saves its own files all the while: put to sleep in one, that file is there too
        os.kill(pid, signal.SIGSTOP)
        if not atomic.unfinished(str(far["share"] / "a"), pid):
            return True
        os.kill(pid, signal.SIGCONT)
        return False
    until(asleep_between_saves)
    try:
        new = far["share"] / "a" / f".night.svstudy.{pid}-12345.tmp.json"
        new.write_text("{}")
        assert atomic.unfinished(str(far["share"] / "a"), pid) == [str(new)] and atomic.unfinished(str(far["share"] / "a"), pid + 1) == []
        with monkeypatch.context() as m:
            m.setattr(remote, "SILENT_S", 1.0)
            until(lambda: (row(p) or {}).get("can_take_back"))
            loop.take_back(p)
        assert not new.exists()
    finally:
        os.kill(pid, signal.SIGCONT)
    gone(pid)


def test_stop_pressed_while_it_starts_is_heard_there(far):
    """2"""
    p = study(far["share"] / "a", all=4.0)
    th = threading.Thread(target=lambda: press(p, "run"))
    th.start()
    until(lambda: os.path.exists(manager.state_file(p)))
    pr = client.get("/api/sweeps/loop/progress", params={"study_path": p}).json()
    assert pr["running"] and pr["starting"] and pr["starting_on"] in (NAME, None)       # (None: it arrived this moment)
    assert press(p, "stop_now").status_code == 200
    th.join(60)
    over(p)
    ended = started(far["share"] / "a")
    time.sleep(1.0)
    assert len(ended) <= 2 and not started(far["share"] / "a") and not lock(p) and not managers(far)
    assert not (far["share"] / "a" / ".night.svstudy.json.stop").exists()


def test_a_page_that_asks_does_not_break_the_command_line_s_start(far):
    """3: the app has the study open and asks for its progress all the while `study-loop --on` starts it."""
    p = study(far["share"] / "a", name=None, all=0.5)
    client.get("/api/sweeps/loop/progress", params={"study_path": p})
    proc = subprocess.Popen([sys.executable, "-m", "signalviewer.study", "loop", p, "--on", NAME, "--yes", "--max-rounds", "1"], cwd=BACKEND, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    said, on = [], set()
    while proc.poll() is None:
        pr = look(p)
        said.append(pr["error"])
        on.add(pr["starting_on"])
        assert not pr["starting_on"] or press(p).status_code == 409                    # it is this user's, on its way
        time.sleep(0.1)
    assert proc.returncode == 0, proc.stdout.read()
    assert NAME in on and not any(said)
    assert over(p)["points"][0]["runs"] == 6 and look(p)["error"] == ""


def test_a_start_that_was_given_up_does_not_run_later(far):
    """4: the lock is somebody's while the manager waits for it; whoever asked gives up; then the lock is free."""
    p = study(far["share"] / "a")
    file = study_lock.acquire(p)
    manager.tell(p, {"token": "T", "at": time.time(), "ask": {"action": "next"}, "ended": False, "far": {"from": "here"}})
    proc = subprocess.Popen([sys.executable, "-m", "signalviewer.study", "_manage", p, "T", "far"], cwd=BACKEND, env={**os.environ, "SV_HOST": "labpc"},
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    time.sleep(3)
    os.unlink(manager.state_file(p))
    study_lock.release(file)
    assert proc.wait(30) == 2 and not started(far["share"] / "a") and not lock(p)


@pytest.mark.parametrize("ahead", [3600, -3600])
def test_a_lock_that_is_still_empty_is_somebody_s_whatever_the_clocks_say(tmp_path, monkeypatch, ahead):
    """5: this computer's clock is an hour off the folder's."""
    p = str(tmp_path / "a.svstudy.json")
    now = time.time
    monkeypatch.setattr(study_lock.time, "time", lambda: now() + ahead)
    open(study_lock.lock_file(p), "w").close()
    assert not study_lock._dead(study_lock.lock_file(p), {})
    os.utime(study_lock.lock_file(p), (now() - 60,) * 2)                         # by the folder's own clock: left behind a minute ago
    assert study_lock._dead(study_lock.lock_file(p), {})
    f = tmp_path / ".a.svstudy.json.saving"
    f.touch()
    monkeypatch.setattr(study_lock, "WRITE_WAIT_S", 1.0)
    t = time.monotonic()
    with study_lock.writing(p):
        assert time.monotonic() - t > 0.9
    assert [x.name for x in tmp_path.iterdir() if ".now-" in x.name] == []


def test_a_round_sent_from_the_command_line_does_not_run_here_unsaid(far, capsys):
    """6"""
    p = study(far["share"] / "a")
    loop.propose_next(S.load(p))
    assert cli.main(["submit", p, "--yes"]) == 1 and "--here" in capsys.readouterr().err
    assert not started(far["share"] / "a")
    assert cli.main(["try", p, "--yes"]) in (0, 1) and "runs it here" in capsys.readouterr().err
    started(far["share"] / "a")
    assert cli.main(["submit", p, "--yes", "--here"]) == 0
    until(lambda: len((far["share"] / "a" / "started.txt").read_text().split()) == 6)
    over(p)


def test_a_damaged_list_hides_nothing_and_is_not_written_over(far):
    """7"""
    file = Path(remote._own("computers.json"))
    whole = file.read_text()
    listed({**remote.computers()[0], "folders": 5})
    assert client.get("/api/sweeps/computers").status_code == 200 and runs()["computers"][0]["folders"] == []
    remote._CHECKED[("labpc", COMMAND, str(far["share"]), str(far["mnt"]))] = {"at": 0, "host": "labpc"}
    ask = {"name": "Two", "ssh": "labpc", "command": COMMAND, "here": str(far["share"]), "there": str(far["mnt"])}
    file.write_text(whole[:-20])
    r = client.post("/api/sweeps/computers", json=ask)
    assert r.status_code == 409 and r.headers["X-Sweeps-Code"] == "bad_list" and file.read_text() == whole[:-20]
    assert client.request("DELETE", "/api/sweeps/computers", json={"name": NAME}).status_code == 409 and file.read_text() == whole[:-20]
    far_runs = Path(remote._own("far_runs.json"))
    far_runs.write_text(json.dumps({"/a": {"token": "T", "computer": ["x"]}, "/b": 3}))
    assert client.get("/api/sweeps/running").status_code == 200
    far_runs.write_text("{cut")
    remote._remember("/c", {"token": "T", "computer": NAME})
    assert list(remote._runs()) == ["/c"] and Path(str(far_runs) + ".bad").read_text() == "{cut"


def test_a_study_whose_folder_is_gone_can_be_dismissed(far):
    """8: renamed after its rounds ended there, and the app was closed in between."""
    p = study(far["share"] / "a")
    ran(p)
    over(p)
    os.rename(far["share"] / "a", far["share"] / "b")
    remote._SEEN.clear()
    r = until(lambda: row(p))
    assert r["away"]
    client.post("/api/sweeps/running/seen", json={"ids": [r["id"]]})
    assert row(p) is None and not remote._runs()


def test_an_ssh_nobody_answers_holds_nobody(far, tmp_path, monkeypatch):
    """9"""
    p, other = study(far["share"] / "a"), study(far["share"] / "b", name=None, all=0.5)
    asked = hang(tmp_path, monkeypatch, 8)
    monkeypatch.setattr(remote, "WATCH_S", 1.0)
    got = []
    th = threading.Thread(target=lambda: got.append(press(p)))
    th.start()
    until(asked.exists)
    t = time.monotonic()
    pr = look(p)
    assert pr["running"] and pr["starting"] and pr["starting_on"] == NAME
    assert press(p).status_code == 409 and row(p)["state"] == "starting"
    ran(other)
    assert time.monotonic() - t < 5 and th.is_alive()
    th.join(30)
    assert got[0].status_code == 409 and got[0].headers["X-Sweeps-Code"] == "dropped"
    pr = look(p)
    assert not pr["running"] and pr["starting_on"] is None and pr["error"] == "" and not remote._runs()
    over(other)


EVIL = "\x1b]0;PWNED\x07\x1b[2J" + "x" * 150_000


@pytest.mark.parametrize("said", [{}, {"started": False, "code": "busy", "values": [1]}, {"started": False, "code": "busy", "values": {"said": EVIL}}, {"started": False, "code": EVIL}, [1], {"started": "yes"}])
def test_an_answer_from_there_is_only_what_is_known(far, tmp_path, monkeypatch, said):
    """10: wrong in its shape or its text"""
    (tmp_path / "answer").write_text("SV1 " + json.dumps(said) + "\n")
    f = tmp_path / "ssh.sh"
    f.write_text(f"#!/bin/sh\ncat > /dev/null\ncat {tmp_path}/answer\n")
    f.chmod(0o755)
    monkeypatch.setenv("SIGNALVIEWER_SSH", str(f))
    monkeypatch.setattr(remote, "WATCH_S", 0.5)
    r = press(study(far["share"] / "a"))
    assert r.status_code == 409 and "\x1b" not in r.json()["detail"] and len(r.json()["detail"]) < 1000
    assert not remote._runs() and check(far)["ok"] is False
    look_ = {"read": "x", "wrote": True, "missing": 5, "clock": "abc", "started": None}
    assert remote._as_answered(json.dumps(look_)) == {"read": "x", "wrote": True, "started": None}


def test_an_answer_without_end_is_not_waited_for(far, tmp_path, monkeypatch):
    f = tmp_path / "ssh.sh"
    f.write_text("#!/bin/sh\nexec yes\n")
    f.chmod(0o755)
    monkeypatch.setenv("SIGNALVIEWER_SSH", str(f))
    t = time.monotonic()
    assert failed(check(far)) == ("reached", "late") and time.monotonic() - t < 15


def test_a_line_from_there_neither_moves_the_terminal_nor_hides_the_others(tmp_path, monkeypatch, capsys):
    """11"""
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setattr(remote, "_SEEN", {})
    for i, line in enumerate([{"began": 10 ** 400, "now": 10 ** 400}, {"began": "x", "limit": {"rounds": [1]}, "computer": {"cores": 10 ** 400, "of": "4"}},
                              {"ended_at": 5, "how": EVIL, "error": "a\n" + EVIL, "name": "b\x1b[2J\u202e"}]):
        p = str(tmp_path / f"{i}.svstudy.json")
        Path(p).write_text("{}")
        remote._remember(p, {"computer": NAME, "token": "T", "at": 0})
        Path(study_lock.lock_file(p)).write_text(json.dumps({"token": "T", "host": "labpc", "pid": 1}))
        Path(remote.job_file(p)).write_text(json.dumps({"token": "T", "beat": "1-1", **line}))
    r = client.get("/api/sweeps/running")
    c = r.json()["computers"][0]
    assert r.status_code == 200 and len(c["running"]) == 2 and c["ended"][0]["name"] == "b" and c["ended"][0]["error"].startswith("a\n") and len(c["ended"][0]["error"]) <= 4000
    assert cli.main(["running"]) == 0
    out = capsys.readouterr().out
    assert "\x1b" not in out and "\x07" not in out
    s = S.Study()
    s.launcher.extra["run_on"] = "lab\x1b[2J"
    assert remote.chosen(s) == "lab"
    st = {"token": "T", "far": {}, "ended": True, "error": EVIL, "slept": 5, "late": {"x": 1, "2": "y", "3": 4.0}}
    assert manager._as_said(st)["late"] == {"3": 4.0} and manager._as_said(st)["slept"] is None and "\x1b" not in manager._as_said(st)["error"]


def test_where_it_runs_is_never_guessed(far):
    """13: a run_on that is no name; a study that waited here, and says another computer by now."""
    p = study(far["share"] / "a", name=["lab pc"])
    r = press(p)
    assert r.status_code == 409 and r.headers["X-Sweeps-Code"] == "bad_run_on"
    q = study(far["share"] / "b", name=None)
    ran(q, begin={"at": time.time() + 4})
    s = S.load(q)
    s.launcher.extra["run_on"] = NAME
    S.save(s)
    pr = over(q)
    assert "waited to begin on this computer" in pr["error"] and NAME in pr["error"]
    assert not started(far["share"] / "a") and not started(far["share"] / "b")


def test_a_login_that_prints_the_words_of_ssh(far, tmp_path, monkeypatch):
    """14: `.bashrc` there prints what SSH would, and the link drops: the lock is looked at all the same. And what is said of a lock."""
    p = study(far["share"] / "a", all=1.0)
    cut(far, tmp_path, monkeypatch)
    f = tmp_path / "cut.sh"
    f.write_text(f.read_text().replace("sleep 0.2", "sleep 0.2\necho 'me@labpc: Permission denied (publickey).' >&2"))
    assert ran(p)["running"] and lock(p)["host"] == "labpc"
    with pytest.raises(loop.Busy, match="Take it back"):
        loop.refuse_other(S.load(p))
    remote._remember(p, None)
    with pytest.raises(loop.Busy, match="delete /"):
        loop.refuse_other(S.load(p))
    assert remote._why(255, "me@labpc: Permission denied (publickey).\n")["code"] == "password"
    r = client.post("/api/sweeps/computers/take-back", json={"study_path": p})
    assert r.status_code == 409 and r.headers["X-Sweeps-Code"] == "alive" and json.loads(r.headers["X-Sweeps-Values"])["seconds"] == 120
    r = client.post("/api/sweeps/computers", json={"name": "x", "ssh": "y", "command": "z", "here": "/a", "there": "/b"})
    assert r.status_code == 409 and r.headers["X-Sweeps-Code"] == "check_first"
    over(p)


def test_two_people_start_it_at_once(far, tmp_path):
    """Two computers of two people, each with a list of its own: one runs, the other is refused in words."""
    p = study(far["share"] / "a", name=None, all=2.0)
    homes = [tmp_path / "home", tmp_path / "home2"]
    shutil.copytree(homes[0], homes[1])
    ps = [subprocess.Popen([sys.executable, "-m", "signalviewer.study", "loop", p, "--on", NAME, "--yes", "--max-rounds", "1"], cwd=BACKEND,
                           env={**os.environ, "HOME": str(h), "SV_HOST": f"pc{i}"}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) for i, h in enumerate(homes)]
    said = [x.communicate(timeout=100)[0] for x in ps]
    assert sorted(x.returncode for x in ps) == [0, 1], said
    until(lambda: not lock(p))
    assert started(far["share"] / "a") == [1, 2, 3, 4, 5, 6]
