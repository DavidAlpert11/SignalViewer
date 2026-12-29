"""FIN-1 C1: what is said when a study's rounds end (svcore/launch/told.py) - by real managers, with the app closed, and a
`notify-send` of the test's own that writes down what it was given."""
import json
import os
import stat
import sys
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
    assert jobs.entries()[0]["unseen"] is True                          # (the page says it too when one opens)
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
    until(lambda: jobs.entries()[0].get("sent"))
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
