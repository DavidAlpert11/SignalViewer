"""What is said when a study's rounds end (FIN-1 C1), and what is kept of them (C4): `over(entry)`, once for each, by the manager
as it ends - or, when it died, by whoever finds it (jobs.entries).

Said by the operating system when no page of the app is open to say it, and not when the user himself pressed Stop; then the
user's own command, if there is one (a mail, a message). Both by a small process of its own (`study _told`): the manager ends at
once, and nothing here - no such program, no screen, a command that hangs - can hold or harm a round. A study's name comes from a
file somebody else may have written: it is handed over by an environment variable or as an argument, never put into a script."""
from __future__ import annotations

import html
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
from typing import Any, Dict, List, Optional

from svcore import launcher, night
from svcore import study as studies
from svcore.launch import basics, jobs, manager, outside, processes

COMMAND_S = 60.0                          # the user's command is ended after so long
NOTICE_S = 20.0
ENTRY = "SV_ENDED_ENTRY"                  # to the small process: the study's line, as it ended
TITLE = "Signal Viewer"

# (the page has the same words: i18n/app.ts rnwEnd_*; this process has no page)
WORDS = {
    "en": {"converged": "the best no longer improves", "no_solution": "no solution was found", "target": "the goal's value was reached",
           "max_rounds": "its rounds were done", "max_runs": "its runs were done", "time": "its time was over",
           "exhausted": "every combination was run", "stopped": "stopped", "error": "an error", "died": "it ended unexpectedly",
           "paused_alone": "it paused, and nobody answered for an hour", "done": "finished",
           "ended": "{name} ended: {why}", "stuck": "{name} is paused: its first runs failed alike. It waits for your answer.", "best": "Best: {best}"},
    "he": {"converged": "הטוב ביותר כבר לא משתפר", "no_solution": "לא נמצא פתרון", "target": "ערך המטרה הושג",
           "max_rounds": "הסבבים הסתיימו", "max_runs": "מספר הריצות הסתיים", "time": "הזמן נגמר",
           "exhausted": "כל הצירופים רצו", "stopped": "נעצר", "error": "שגיאה", "died": "הסתיים באופן לא צפוי",
           "paused_alone": "הושהה, ואף אחד לא ענה במשך שעה", "done": "הסתיים",
           "ended": "{name} הסתיים: {why}", "stuck": "{name} מושהה: הריצות הראשונות נכשלו באותו אופן. הוא ממתין לתשובה.", "best": "הטוב ביותר: {best}"},
}


# ------------------------------------------------------------------ when it ends

def over(e: Dict[str, Any], s: Optional[studies.Study], last: Optional[Dict[str, Any]], by_user: bool = False) -> None:
    """A study's rounds ended (its line says how). s, last: the study as it is now and its last round's point (loop.points; its values by
    the names of now). by_user: he pressed Stop, and knows. Never raises."""
    try:
        e = {**e, **summary(e, s, last)}
        if by_user or e.get("how") in ("stopped", "sent"):       # (a farm's round: its results are awaited, nothing has ended)
            return
        computer = jobs.settings()
        _say({**e, "notice": computer["tell"] and jobs.unseen(), "command": computer["command"]})
    except Exception:          # noqa: BLE001 - a message is a bonus: the study's end is written already
        pass


def paused(e: Dict[str, Any]) -> None:
    """A round paused after its first failures: said when no page is open. The user's command is for the end."""
    try:
        _say({**e, "how": "stuck", "notice": jobs.settings()["tell"] and jobs.unseen(), "command": ""})
    except Exception:          # noqa: BLE001
        pass


def _say(e: Dict[str, Any]) -> None:
    if not e["notice"] and not e["command"]:
        return
    few = ("id", "study", "name", "began", "how", "best", "notice", "command")
    env, cwd = manager.way_in()
    env[ENTRY] = json.dumps({k: e.get(k) for k in few})
    subprocess.Popen([*basics.study_cli(), "_told"], cwd=cwd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **manager.of_its_own())


def main() -> int:
    """`study _told`: the small process."""
    manager.as_the_app()
    e = json.loads(os.environ.pop(ENTRY, "") or "{}")
    if e.get("notice"):
        notice(*words(e, jobs.settings()["lang"]))
    if e.get("command"):
        said = command(e["command"], e)
        if said:
            jobs.note(e["id"], e["began"], command_said=said)
    return 0


# ------------------------------------------------------------------ the notice of the operating system

def words(e: Dict[str, Any], lang: str) -> List[str]:
    """[what is said, the best]"""
    w = WORDS.get(lang) or WORDS["en"]
    name = f"\u2068{_line(e.get('name') or os.path.basename(e.get('study') or ''))}\u2069"        # (a name in the other direction does not turn the sentence)
    how = e.get("how") or "done"
    head = w["stuck"].format(name=name) if how == "stuck" else w["ended"].format(name=name, why=w.get(how) or w["done"])
    return [head, w["best"].format(best=f"\u2068{_line(e['best'])}\u2069") if e.get("best") else ""]


def _line(text: Any) -> str:
    """One line, with nothing in it that is not text."""
    return re.sub(r"[\x00-\x1f\x7f]+", " ", str(text)).strip()[:300]


# the texts by the environment, put in as text nodes: nothing of them is read as a script or as XML
_TOAST = """
$ErrorActionPreference = 'Stop'
[void][Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime]
$x = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02)
$t = $x.GetElementsByTagName('text')
[void]$t.Item(0).AppendChild($x.CreateTextNode($env:SV_SAY_HEAD))
[void]$t.Item(1).AppendChild($x.CreateTextNode($env:SV_SAY_MORE))
$app = '{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\\WindowsPowerShell\\v1.0\\powershell.exe'
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($app).Show([Windows.UI.Notifications.ToastNotification]::new($x))
"""


def how_said(head: str, more: str, platform: str = sys.platform) -> Dict[str, Any]:
    """{args, env}: the system's own program that shows a notice, and the texts beside it."""
    if platform == "win32":
        shell = os.path.join(os.environ.get("SystemRoot") or r"C:\Windows", "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
        return {"args": [shell, "-NoProfile", "-NonInteractive", "-Command", _TOAST], "env": {"SV_SAY_HEAD": head, "SV_SAY_MORE": more}}
    if platform == "darwin":
        script = ["on run argv", "display notification (item 3 of argv) with title (item 1 of argv) subtitle (item 2 of argv)", "end run"]
        return {"args": ["/usr/bin/osascript", *(x for line in script for x in ("-e", line)), TITLE, head, more], "env": {}}
    # (the body may hold markup: what is text stays text)
    return {"args": ["notify-send", f"--app-name={TITLE}", "--", head, html.escape(more, quote=False)], "env": {}}


def notice(head: str, more: str = "") -> bool:
    """Shown by the operating system; False: it could not be, and nothing is said of it."""
    if os.environ.get("SV_NO_NOTICES"):                       # (the tests of a developer's computer)
        return False
    how = how_said(head, more)
    try:
        return subprocess.run(how["args"], env={**os.environ, **how["env"]}, cwd=os.path.expanduser("~"), stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, timeout=NOTICE_S, **outside.quiet()).returncode == 0
    except (OSError, ValueError, subprocess.SubprocessError):
        return False


# ------------------------------------------------------------------ the user's own command

def of_command(e: Dict[str, Any], windows: bool = os.name == "nt") -> Dict[str, str]:
    """What the command is told. Windows puts a variable's text into the line before it reads it (`echo %SV_STUDY_NAME%`): a name
    that holds an & would run what follows it - there such characters are taken out."""
    def plain(x: Any) -> str:
        x = _line(x or "")
        return re.sub(r'["&|<>^%!()]', " ", x) if windows else x
    return {"SV_STUDY": str(e.get("study") or ""), "SV_STUDY_NAME": plain(e.get("name")), "SV_ENDED": plain(e.get("how")), "SV_BEST": plain(e.get("best"))}


def command(line: str, e: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The user's command run to its end, or to its time: None - it went well; {late} | {code, text} | {text}."""
    # in the home folder: a program of the same name lying beside a study is not the one that is meant
    own = {**outside.quiet(), "stdin": subprocess.DEVNULL, **({} if os.name == "nt" else {"start_new_session": True})}
    with tempfile.TemporaryFile() as out:                     # (a file, not a pipe: what the command leaves running would keep a pipe open)
        try:
            proc = subprocess.Popen(line, shell=True, cwd=os.path.expanduser("~"), env={**os.environ, **of_command(e)}, stdout=out, stderr=subprocess.STDOUT, **own)
        except (OSError, ValueError) as err:
            return {"text": str(err)}
        try:
            code = proc.wait(COMMAND_S)
        except subprocess.TimeoutExpired:
            _end(proc)
            return {"late": COMMAND_S}
        if code == 0:
            return None
        out.seek(max(0, out.seek(0, os.SEEK_END) - 2000))
        last = [x for x in out.read().decode("utf-8", errors="replace").splitlines() if x.strip()]
        return {"code": code, "text": _line(last[-1]) if last else ""}


def _end(proc: subprocess.Popen) -> None:
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True, timeout=20, **outside.quiet())
        else:
            os.killpg(proc.pid, signal.SIGKILL)
        proc.wait(10)
    except (OSError, subprocess.SubprocessError):
        pass


# ------------------------------------------------------------------ what it did

def summary(e: Dict[str, Any], s: Optional[studies.Study], last: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """{runs, failed_runs, best}: what this press ran, over all its rounds, and the best it left in words ("" - none)."""
    if s is None:
        return {"runs": 0, "failed_runs": 0, "best": ""}
    began = float(e.get("began") or 0)
    done = failed = 0
    for r in s.history:
        if r.round < (e.get("first_round") or 1) - 1:         # (the round before the first may be one that was gone on with)
            continue
        lines = night.read(launcher.round_dir(s, r))["runs"]
        for p in r.proposals:
            run = lines.get(p.run_id)
            if run is None and (lines or r.round < (e.get("first_round") or 1)) or run and float(run.get("t0") or 0) < began:
                continue
            code = (run or {}).get("code")
            if p.state == "failed" or code not in (None, 0):
                failed += 1
            elif p.state == "done" or code == 0:
                done += 1
    best = ""
    if last and last.get("values") and float(last.get("at") or 0) >= began:
        at = ", ".join(f"{k} = {_short(v)}" for k, v in last["values"].items() if v is not None)
        expr = s.tables[0].objective.expr if len(s.tables) == 1 else ""
        best = (f"{expr} = {_short(last['best'])}, " if expr and last.get("best") is not None else "") + at
    return {"runs": done + failed, "failed_runs": failed, "best": best}


def _short(v: Any) -> str:
    return f"{v:.6g}" if isinstance(v, float) else str(v)
