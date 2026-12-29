"""FIN-1 C1: what is said when a study's rounds end (svcore/launch/told.py) - by real managers, with the app closed, and a
`notify-send` of the test's own that writes down what it was given."""
import json
import os
import stat
import sys
import threading
import time

import pytest
from test_night import make, until
from test_rounds_manager import client, listed, nothing_left, of_manager, over, ran  # noqa: F401 (the fixture: no manager outlives a test)

from svcore import loop, study_lock
from svcore import study as S
from svcore.launch import jobs, told

posix = pytest.mark.skipif(sys.platform != "linux", reason="a notify-send of the test's own")


@pytest.fixture
def screen(tmp_path, monkeypatch):
    """Reads what was shown: a list of [title, text]."""
    d = tmp_path / "bin"
    d.mkdir()
    out = tmp_path / "shown.txt"
    prog = d / "notify-send"
    prog.write_text(f"#!{sys.executable}\nimport json, sys\nopen({str(out)!r}, 'a').write(json.dumps(sys.argv[-2:]) + '\\n')\n")
    prog.chmod(prog.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("PATH", f"{d}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.delenv("SV_NO_NOTICES", raising=False)
    jobs._SEEN.clear()
    return lambda: [json.loads(x) for x in out.read_text().splitlines()] if out.exists() else []


def named(p, name):
    s = S.load(p)
    s.name = name
    S.save(s)


def alone(p, action="next"):
    """Pressed, and no page is open while it runs."""
    loop.start_background(S.load(p), action)


@posix
def test_a_study_that_ends_with_the_app_closed_is_told_once_by_the_system(tmp_path, screen):
    p = make(tmp_path, "1:1:3")
    named(p, "aim <b>; $(touch /tmp/no)")
    alone(p)
    got = until(screen)
    assert got == [["\u2068aim <b>; $(touch /tmp/no)\u2069 ended: finished", "Best: \u2068y = 3, a = 3\u2069"]]
    e = until(lambda: (lambda x: x if x.get("system") == "shown" else None)(jobs.entries()[0]))
    assert e["unseen"] is False                                          # told once: no page says it again
    jobs.speak("he")
    alone(p)
    assert "הסתיים" in until(lambda: screen()[1:])[0][0]


@posix
def test_not_told_when_a_page_is_open_the_switch_is_off_or_the_user_stopped_it(tmp_path, screen):
    p = make(tmp_path, "1:1:3")
    listed()                                                             # a page is there
    ran(p)
    over(p)
    jobs._SEEN.clear()
    os.unlink(os.path.join(jobs.folder(), "page"))
    jobs.set_told(tell=False)
    alone(p)
    until(lambda: not loop.busy(S.load(p)))
    jobs.set_told(tell=True)
    (tmp_path / "b").mkdir()
    b = make(tmp_path / "b", workers=2, all=60)
    alone(b)
    of_manager(b)
    loop.stop(S.load(b), now=True)
    until(lambda: any(e.get("how") == "stopped" for e in jobs.entries()))
    time.sleep(2)
    assert screen() == []


@posix
def test_the_users_command_is_told_how_it_ended(tmp_path, screen):
    p = make(tmp_path, "1:1:3")
    named(p, "aim & drag")
    out = tmp_path / "told.txt"
    jobs.set_told(command=f'printf "%s|%s|%s|%s" "$SV_STUDY" "$SV_STUDY_NAME" "$SV_ENDED" "$SV_BEST" > "{out}"')
    listed()                                                             # also when a page is open
    ran(p)
    over(p)
    assert until(lambda: out.exists() and out.read_text()) == f"{p}|aim & drag|done|y = 3, a = 3"
    assert not screen() and "command_said" not in jobs.entries()[0]


def test_a_command_that_fails_is_said_in_the_ended_line_and_the_study_is_free(tmp_path):
    p = make(tmp_path, "1:1:3")
    jobs.set_told(command=f'"{sys.executable}" -c "import sys, time; time.sleep(3); sys.exit(\'no mail\')"')
    ran(p)
    assert over(p)["error"] == ""
    assert not study_lock.leftovers(str(tmp_path)) and "command_said" not in listed()["ended"][0]        # it still runs; nobody waits for it
    assert until(lambda: listed()["ended"][0].get("command_said")) == {"code": 1, "text": "no mail"}


def test_a_command_that_hangs_is_ended_with_all_it_started(tmp_path, monkeypatch):
    monkeypatch.setattr(told, "COMMAND_S", 1.0)
    (tmp_path / "home").mkdir()
    t = time.monotonic()
    out = tmp_path / "pid"
    assert told.command(f'"{sys.executable}" -c "import os, time; open(r\'{out}\', \'w\').write(str(os.getpid())); time.sleep(60)"', {}) == {"late": 1.0}
    assert time.monotonic() - t < 20
    until(lambda: not study_lock._pid_alive(int(out.read_text())))
    assert told.command("exit 0", {}) is None


@posix
def test_a_manager_that_was_killed_is_told_by_who_finds_it_once(tmp_path, screen):
    p = make(tmp_path, workers=1, all=60)
    alone(p)
    pid = of_manager(p)
    until(lambda: any(e.get("sent") for e in jobs.entries()))      # (its line is written a moment after it has the study)
    os.kill(pid, 9)
    until(lambda: not study_lock._pid_alive(pid) or loop.busy(S.load(p)) is False)
    assert [e["how"] for e in jobs.entries()] == ["died"] and jobs.entries()[0]["unseen"] is True
    assert "ended unexpectedly" in until(screen)[0][0]
    jobs.entries()
    time.sleep(1.5)
    assert len(screen()) == 1


@posix
def test_a_round_that_pauses_is_told_and_what_it_waits_for(tmp_path, screen):
    p = make(tmp_path, "1:1:12", workers=2, fail=[1, 2, 3, 4, 5, 6])
    alone(p)
    assert "waits for your answer" in until(screen)[0][0]
    loop.stop(S.load(p), now=True)
    until(lambda: not loop.busy(S.load(p)))


def test_the_settings_keep_each_other_and_an_old_file_reads(tmp_path):
    os.makedirs(os.path.dirname(jobs.settings_file()), exist_ok=True)
    with open(jobs.settings_file(), "w") as f:
        json.dump({"cores": 3}, f)
    assert {k: jobs.settings()[k] for k in ("cores", "set", "tell", "command", "lang")} == {"cores": 3, "set": True, "tell": True, "command": "", "lang": "en"}
    r = client.post("/api/sweeps/running/told", json={"tell": False, "command": " mail me "}).json()["computer"]
    assert (r["tell"], r["command"], r["cores"]) == (False, "mail me", 3)
    jobs.set_computer(5)
    client.post("/api/sweeps/running/told", json={"tell": True})
    client.get("/api/sweeps/running?lang=he")
    assert jobs.settings() == {"cores": 5, "set": True, "tell": True, "command": "mail me", "lang": "he"}
    jobs.set_computer(None)
    assert jobs.settings()["set"] is False and jobs.settings()["command"] == "mail me"
    assert client.post("/api/sweeps/running/told", json={"command": "a\nb"}).status_code == 409


def test_from_the_command_line_a_command_needs_a_yes(tmp_path, capsys):
    from signalviewer import study as cli
    assert cli.main(["running", "--at-end-run", "mail me"]) != 0 and jobs.settings()["command"] == ""
    assert cli.main(["running", "--at-end-run", "mail me", "--yes", "--notices", "off"]) == 0
    assert "a notice off, then: mail me" in capsys.readouterr().out
    assert cli.main(["running", "--at-end-run", ""]) == 0 and jobs.settings()["command"] == ""


def test_a_name_is_never_part_of_a_script():
    bad = "x'); Remove-Item C:\\ -Recurse; \"$(rm -rf /)\" & del"
    for system in ("win32", "darwin", "linux"):
        how = told.how_said(bad, bad, system)
        script = [a for a in how["args"] if a != bad and bad in a]
        assert script == [] or system == "linux" and script == []
        assert (bad in how["args"]) != (system == "win32")
    assert told.how_said(bad, bad, "win32")["env"]["SV_SAY_HEAD"] == bad
    assert told.how_said("a", "<b>&", "linux")["args"][-1] == "&lt;b&gt;&amp;"


def test_on_windows_a_name_cannot_go_on_the_command_line():
    assert told.of_command({"study": "C:\\a\\b", "name": 'x" & del %TEMP%', "how": "done", "best": "y = 1\nz"}, True) == {
        "SV_STUDY": "C:\\a\\b", "SV_STUDY_NAME": "x    del  TEMP ", "SV_ENDED": "done", "SV_BEST": "y = 1 z"}


def test_every_end_has_its_words():
    assert set(told.WORDS["en"]) == set(told.WORDS["he"])
    assert told.words({"study": "/a/b", "how": "something new"}, "en") == ["\u2068b\u2069 ended: finished", ""]


# ------------------------------------------------------------------ C4: what ran

def test_what_ran_stays_after_it_was_dismissed(tmp_path, capsys):
    p = make(tmp_path, "1:1:8", workers=2, first=3, fail=[2])
    named(p, "aim")
    s = S.load(p)
    s.next.extra.update(run="rounds", rounds=2)
    S.save(s)
    ran(p, "run")
    over(p)
    e = until(lambda: listed()["ended"])[0]
    client.post("/api/sweeps/running/seen", json={"ids": [e["id"]]})
    assert not listed()["ended"]
    x, = until(lambda: client.get("/api/sweeps/running/history").json()["history"])
    points = loop.points(S.load(p))
    assert (x["name"], x["study"], x["how"], x["rounds"], x["failed_runs"]) == ("aim", os.path.abspath(p), "max_rounds", 2, 1)
    assert x["runs"] == sum(len(r.proposals) for r in S.load(p).history) and len(points) == 2
    assert x["best"] == "y = 0, a = 6" and x["ended_at"] >= x["began"]
    ran(p, "run")                                                        # the next press counts its own runs only
    over(p)
    new = until(lambda: (lambda h: h if len(h) == 2 else None)(client.get("/api/sweeps/running/history").json()["history"]))[0]
    assert new["runs"] == sum(len(r.proposals) for r in S.load(p).history) - x["runs"]
    assert client.get("/api/sweeps/running/there", params={"id": x["id"]}).json()["there"] is True
    assert client.get("/api/sweeps/running/there", params={"id": "nothing"}).json()["there"] is False
    assert client.get("/api/sweeps/running/there", params={"study": p}).status_code == 422        # no path from outside is looked up
    from signalviewer import study as cli
    assert cli.main(["running", "--history", "AIM"]) == 0 and "aim: max_rounds" in capsys.readouterr().out
    assert cli.main(["running", "--history", "nothing"]) == 0 and "Nothing ran" in capsys.readouterr().out


def test_a_round_gone_on_with_counts_only_the_runs_of_the_press(tmp_path):
    p = make(tmp_path, workers=2, sleep={"3": 60, "4": 60})
    ran(p)
    until(lambda: (loop.progress(S.load(p))["now"] or {}).get("done") == 2)
    ran(p, "stop_now")
    over(p)
    from test_night import say
    say(tmp_path)
    ran(p)
    over(p)
    new, old = until(lambda: (lambda h: h if len(h) == 2 else None)(told.history()))
    assert (old["how"], old["runs"] - old["failed_runs"]) == ("stopped", 2) and (new["how"], new["runs"], new.get("failed_runs")) == ("done", 4, 0)


def test_managers_that_end_together_all_keep_their_line_and_old_ones_go(tmp_path, monkeypatch):
    import subprocess
    jobs._set()                                                          # (the folder)
    with open(told.history_file(), "w") as f:
        f.write(json.dumps({"id": "old", "study": "o", "ended_at": time.time() - 31 * 86400}) + "\n" + json.dumps({"id": "new", "study": "n", "ended_at": time.time() - 86400}) + "\n{cut off")
    code = "import sys, time\nfrom svcore.launch import told\nfor i in range(15): told.keep({'id': sys.argv[1] + str(i), 'study': 's', 'ended_at': time.time()})"
    backend = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for q in [subprocess.Popen([sys.executable, "-c", code, k], cwd=backend) for k in "abcd"]:
        assert q.wait(60) == 0
    ids = [x["id"] for x in told.history()]
    assert len(ids) == 61 and len(set(ids)) == 61 and "old" not in ids and ids[-1] == "new"
    monkeypatch.setattr(told, "KEPT_LINES", 10)
    told.keep({"id": "last", "study": "s", "ended_at": time.time()})
    assert len(told.history()) == 10 and told.history()[0]["id"] == "last"


# ------------------------------------------------------------------ the review of 2026-12-29

def held(path):
    raise PermissionError(13, "held by another program", path)


@pytest.fixture
def said(monkeypatch):
    """What would be told: the small process is not started."""
    out = []
    monkeypatch.setattr(told, "_say", out.append)
    return out


def test_a_damaged_letter_in_what_ran_silences_nothing(tmp_path, said):
    jobs._set()
    told.keep({"id": "a", "study": "s", "ended_at": time.time()})
    with open(told.history_file(), "ab") as f:
        f.write(b'{"id": "b", "study": "caf\xe9", "ended_at": 9e9}\n')
    told.over({"id": "c", "study": "s", "ended_at": time.time(), "how": "converged"}, None, None)
    assert [e["id"] for e in said] == ["c"] and {x["id"] for x in told.history()} == {"a", "b", "c"}
    with open(jobs.settings_file(), "wb") as f:
        f.write(b'{"command": "\xe9')
    assert jobs.settings()["tell"] is True


def test_a_fault_of_what_is_kept_does_not_stop_the_notice(tmp_path, said, monkeypatch):
    monkeypatch.setattr(told, "keep", lambda e: 1 / 0)
    monkeypatch.setattr(told, "summary", lambda *a: 1 / 0)
    told.over({"id": "c", "study": "s", "ended_at": time.time(), "how": "converged"}, None, None)
    assert len(said) == 1


def test_a_file_that_cannot_be_read_is_not_written_from_nothing(tmp_path, monkeypatch):
    jobs._set()
    for i in range(5):
        told.keep({"id": str(i), "study": "s", "ended_at": time.time()})
    jobs.set_told(command="mail me")
    jobs.set_computer(3)
    with monkeypatch.context() as m:
        m.setattr(told, "read_text", lambda p, **k: held(p))
        m.setattr(jobs, "read_text", held)
        m.setattr(jobs.time, "sleep", lambda s: None)
        told.keep({"id": "new", "study": "s", "ended_at": time.time()})
        assert told.history() == []
        jobs.speak("he")                                                 # (the page's poll: nothing is changed, nothing raised)
        r = client.post("/api/sweeps/running/told", json={"tell": False})
        assert r.status_code == 409 and "could not be read" in r.json()["detail"] and "try again" in r.json()["detail"]
    assert [x["id"] for x in sorted(told.history(), key=lambda x: x["ended_at"])] == ["0", "1", "2", "3", "4", "new"]
    assert (jobs.settings()["cores"], jobs.settings()["command"], jobs.settings()["tell"]) == (3, "mail me", True)


def test_only_a_page_in_sight_counts_as_seen(tmp_path):
    jobs._SEEN.clear()
    client.get("/api/sweeps/running?visible=false")
    client.post("/api/ping", json={"active": True, "visible": False})
    client.post("/api/sweeps/running/seen", json={"ids": [], "keep": True})
    assert jobs.unseen() and jobs.somebody_at() > 0
    client.get("/api/sweeps/running?visible=true")
    assert not jobs.unseen()
    os.unlink(os.path.join(jobs.folder(), "page"))
    jobs._SEEN.clear()
    client.post("/api/ping", json={"active": False, "visible": True})
    assert not jobs.unseen()


def test_what_the_system_could_not_show_is_left_for_the_page(tmp_path):
    p = make(tmp_path, "1:1:3")                                          # (SV_NO_NOTICES: no notice can be shown)
    alone(p)
    e = until(lambda: next((x for x in jobs.entries() if x.get("system") == "not"), None))
    assert e["unseen"] is True


def _dead(tmp_path, **more):
    e = {"id": "x" * 12, "study": str(tmp_path / "q.svstudy.json"), "pid": 999999999, "host": study_lock.host(), "began": time.time(), **more}
    jobs.write(e)
    return e


def test_a_dead_one_is_told_also_when_its_finder_ends_first(tmp_path, said, monkeypatch):
    import subprocess
    _dead(tmp_path)
    backend = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    code = "import os\nfrom svcore import loop\nloop.jobs.FOUND_DEAD = lambda e: os._exit(9)\nloop.jobs.entries()"
    assert subprocess.run([sys.executable, "-c", code], cwd=backend).returncode == 9
    assert jobs.entries()[0]["how"] == "died" and not said               # (whoever tells it may still be at it)
    monkeypatch.setattr(jobs, "TELL_AGAIN_S", 0.0)
    jobs.entries()
    jobs.entries()
    assert [e["how"] for e in said] == ["died"] and [x["how"] for x in told.history()] == ["died"]
    assert jobs.entries()[0]["told"] is True


def test_an_end_its_manager_wrote_and_did_not_tell_is_told(tmp_path, said):
    _dead(tmp_path, ended_at=time.time() - 60, how="converged", told=False)
    _dead(tmp_path, id="y" * 12, ended_at=time.time() - 60, how="converged")            # (an older line says nothing of it: it was told)
    jobs.entries()
    jobs.entries()
    assert [(e["id"][0], e["how"]) for e in said] == [("x", "converged")]


def _both(first, second, monkeypatch, mine):
    """`second` begins while `first` is between its read and its write."""
    inside, real = threading.Event(), getattr(jobs, mine)

    def slow(*a):
        if not inside.is_set():
            inside.set()
            time.sleep(0.7)
        return real(*a)
    monkeypatch.setattr(jobs, mine, slow)
    th = threading.Thread(target=first)
    th.start()
    assert inside.wait(10)
    second()
    th.join(20)


def test_two_settings_changed_at_one_moment_both_stay(tmp_path, monkeypatch):
    jobs._set()
    _both(lambda: jobs.set_computer(3), lambda: jobs.set_told(command="mail me"), monkeypatch, "atomic_write")
    assert (jobs.settings()["cores"], jobs.settings()["command"]) == (3, "mail me")


@pytest.mark.parametrize("ended", [{}, {"ended_at": 1.0, "how": "converged", "told": False}])
def test_a_dead_one_found_by_two_at_one_moment_is_told_once(tmp_path, said, monkeypatch, ended):
    _dead(tmp_path, **ended)
    _both(jobs.entries, jobs.entries, monkeypatch, "write")
    assert len(said) == 1


def test_a_path_a_windows_command_would_read_as_more_than_a_path(tmp_path, monkeypatch):
    (tmp_path / "home").mkdir()
    e = {"study": "C:\\x&calc\\a.svstudy.json", "name": "a", "how": "done"}
    monkeypatch.setattr(told, "_short_path", lambda p: "C:\\XCALC~1\\A~1.JSO")
    assert told.of_command(e, True)["SV_STUDY"] == "C:\\XCALC~1\\A~1.JSO" and told.of_command(e, False)["SV_STUDY"] == e["study"]
    for bad in "&%^!()":                                                  # a disk that keeps no short names, or keeps the character in them
        path = f"C:\\x{bad}calc\\a"
        monkeypatch.setattr(told, "_short_path", lambda p: p)
        assert told.of_command({"study": path}, True)["SV_STUDY"] == ""
    real = told.of_command
    monkeypatch.setattr(told, "of_command", lambda e: real(e, True))
    assert told.command("exit 0", e) == {"no_path": True}                 # (said in the ended line)
    assert told.command("exit 3", e) == {"code": 3, "text": "", "no_path": True}
    assert told.command("exit 0", {**e, "study": "C:\\a"}) is None


def test_a_whole_front_stopped_growing():
    s = S.from_dict(S.Study, {"version": 1, "name": "a", "tables": [{"id": "T1", "paths": []}]})
    last = {"round": 3, "values": {"x": 1}, "best": 0.5, "at": 9.0}
    e = {"study": "a", "how": "converged", "began": 1.0, "first_round": 1}
    got = told.summary(e, s, {**last, "front": {"n": 4, "grew": 1, "by": 0.0}})
    assert got["front"] is True and "front" not in told.summary(e, s, last) and "front" in told._KEPT
    assert "the front stopped growing" in told.words({**e, **got}, "en")[0] and "החזית הפסיקה לגדול" in told.words({**e, **got}, "he")[0]
    assert "the best no longer improves" in told.words(e, "en")[0] and "its rounds were done" in told.words({**e, **got, "how": "max_rounds"}, "en")[0]


def test_no_combination_met_the_limits_is_said(tmp_path):
    p = make(tmp_path, "1:1:3")
    s = S.load(p)
    s.tables[0].constraints = ["y < 1"]
    S.save(s)
    ran(p)
    over(p)
    x, = until(told.history)
    assert x["none_met"] is True and not x.get("best") and x["runs"] == 3
    assert told.words({"study": "a", "how": "done", "none_met": True}, "en")[1] == "No combination met the limits."
