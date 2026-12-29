"""What is said when a study's rounds end (FIN-1 C1), and what is kept of them (C4): `over(entry)`, once for each, by the manager
as it ends - or, when it died, by whoever finds it (jobs.entries).

Said by the operating system when no page of the app is in sight to say it, and not when the user himself pressed Stop (the line
says so, `system`: asked | shown | not - what the system showed no page says again); then the
user's own command, if there is one (a mail, a message). Both by a small process of its own (`study _told`): the manager ends at
once, and nothing here - no such program, no screen, a command that hangs - can hold or harm a round. A study's name comes from a
file somebody else may have written: it is handed over by an environment variable or as an argument, never put into a script."""
from __future__ import annotations

import ctypes
import html
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
from typing import Any, Dict, List, Optional

from svcore import launcher, night, study_lock
from svcore import study as studies
from svcore.atomic import atomic_write, read_text
from svcore.launch import basics, jobs, manager, outside, processes

COMMAND_S = 60.0                          # the user's command is ended after so long
NOTICE_S = 20.0
ENTRY = "SV_ENDED_ENTRY"                  # to the small process: the study's line, as it ended
TITLE = "Signal Viewer"

# (the page has the same words: i18n/app.ts rnwEnd_*; this process has no page)
WORDS = {
    "en": {"converged": "the best no longer improves", "converged_front": "the front stopped growing", "no_solution": "no solution was found", "target": "the goal's value was reached",
           "max_rounds": "its rounds were done", "max_runs": "its runs were done", "time": "its time was over",
           "exhausted": "every combination was run", "stopped": "stopped", "error": "an error", "died": "it ended unexpectedly",
           "paused_alone": "it paused, and nobody answered for an hour", "done": "finished",
           "not_begun": "{name} did not begin: it was waiting, and the computer or its process was stopped. Nothing ran.",
           "gone": "{name} did not begin: its folder was moved, renamed or deleted while it waited. Nothing ran.",
           "none_met": "No combination met the limits.",
           "ended": "{name} ended: {why}", "stuck": "{name} is paused: its first runs failed alike. It waits for your answer.", "best": "Best: {best}"},
    "he": {"converged": "הטוב ביותר כבר לא משתפר", "converged_front": "החזית הפסיקה לגדול", "no_solution": "לא נמצא פתרון", "target": "ערך המטרה הושג",
           "max_rounds": "הסבבים הסתיימו", "max_runs": "מספר הריצות הסתיים", "time": "הזמן נגמר",
           "exhausted": "כל הצירופים רצו", "stopped": "נעצר", "error": "שגיאה", "died": "הסתיים באופן לא צפוי",
           "paused_alone": "הושהה, ואף אחד לא ענה במשך שעה", "done": "הסתיים",
           "not_begun": "{name} לא התחיל: הוא חיכה, והמחשב או התהליך שלו נעצרו. לא רץ כלום.",
           "gone": "{name} לא התחיל: התיקייה שלו הועברה, שונה שמה או נמחקה בזמן שחיכה. לא רץ כלום.",
           "none_met": "אף צירוף לא עמד במגבלות.",
           "ended": "{name} הסתיים: {why}", "stuck": "{name} מושהה: הריצות הראשונות נכשלו באותו אופן. הוא ממתין לתשובה.", "best": "הטוב ביותר: {best}"},
}


# ------------------------------------------------------------------ when it ends

def over(e: Dict[str, Any], s: Optional[studies.Study], last: Optional[Dict[str, Any]], by_user: bool = False) -> None:
    """A study's rounds ended (its line says how). s, last: the study as it is now and its last round's point (loop.points; its values by
    the names of now). by_user: he pressed Stop, and knows. Never raises: a message is a bonus, the study's end is written already -
    and what is kept is another: a fault of one never stops the other."""
    try:
        e = {**e, **summary(e, s, last)}
    except Exception:          # noqa: BLE001 - (a round's own files are damaged)
        pass
    try:
        keep(e)
    except Exception:          # noqa: BLE001
        pass
    try:
        if not by_user and e.get("how") not in ("stopped", "sent"):       # (a farm's round: its results are awaited, nothing has ended)
            computer = jobs.settings()
            by_system = computer["tell"] and jobs.unseen()
            if by_system:                                                 # (a page that comes into sight now waits for the answer)
                jobs.note(e["id"], e.get("began"), system="asked")
            _say({**e, "notice": by_system, "command": computer["command"]})
    except Exception:          # noqa: BLE001
        pass
    try:
        jobs.note(e["id"], e.get("began"), told=True, **({"front": True} if e.get("front") else {}))
    except Exception:          # noqa: BLE001
        pass


def paused(e: Dict[str, Any]) -> None:
    """A round paused after its first failures: said when no page is in sight. The user's command is for the end."""
    try:
        _say({**e, "how": "stuck", "notice": jobs.settings()["tell"] and jobs.unseen(), "command": ""})
    except Exception:          # noqa: BLE001
        pass


def _say(e: Dict[str, Any]) -> None:
    if not e["notice"] and not e["command"]:
        return
    few = ("id", "study", "name", "began", "how", "gone", "best", "none_met", "front", "notice", "command")
    env, cwd = manager.way_in()
    env[ENTRY] = json.dumps({k: e.get(k) for k in few})
    subprocess.Popen([*basics.study_cli(), "_told"], cwd=cwd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **manager.of_its_own())


def main() -> int:
    """`study _told`: the small process."""
    manager.as_the_app()
    e = json.loads(os.environ.pop(ENTRY, "") or "{}")
    if e.get("notice"):
        shown = notice(*words(e, jobs.settings()["lang"]))
        if e.get("how") != "stuck":                           # what the system showed no page tells again; what it could not, the next one does
            jobs.note(e["id"], e["began"], **({"system": "shown", "unseen": False} if shown else {"system": "not"}))
    if e.get("command"):
        said = command(e["command"], e)
        if said:
            jobs.note(e["id"], e["began"], command_said=said)
    return 0


# ------------------------------------------------------------------ what ran (C4)

KEPT_DAYS = 30
KEPT_LINES = 2000                         # an evening of short rounds never makes it grow without end
_KEPT = ("id", "pid", "study", "name", "began", "ended_at", "how", "error", "action", "runs", "failed_runs", "rounds", "best", "none_met", "front")


def history_file() -> str:
    return os.path.join(os.path.dirname(jobs.folder()), "running_history.jsonl")


def _kept() -> List[Dict[str, Any]]:
    """The lines of the last days, the oldest first; one cut off by a crash is left out, a damaged letter is read as such. Raises
    OSError: the file is there and cannot be read now."""
    out = []
    try:
        lines = read_text(history_file(), errors="replace").split("\n")
    except FileNotFoundError:
        return []
    for text in lines:
        try:
            x = json.loads(text)
        except ValueError:
            continue
        if isinstance(x, dict) and isinstance(x.get("ended_at"), (int, float)) and outside.now() - x["ended_at"] < KEPT_DAYS * 86400:
            out.append(x)
    return out[-KEPT_LINES:]


def keep(e: Dict[str, Any]) -> None:
    """One more line, also after the study is dismissed from the list; once, whoever tells its end. Several managers may end at one
    moment: one writes at a time. A file that cannot be read now is not written again from nothing: the line is added at its end."""
    line = {k: e.get(k) for k in _KEPT if e.get(k) not in (None, "")}
    line["error"] = _line(str(e["error"]).splitlines()[0]) if e.get("error") else ""
    for k in range(20):                                      # (Windows: a moment in which others read or replace it, and it can be neither replaced nor added to)
        try:
            os.makedirs(os.path.dirname(history_file()), exist_ok=True)
            with study_lock.writing(history_file()):
                _add(line)
            return
        except OSError:
            time.sleep(0.05 * (k < 19))


def _add(line: Dict[str, Any]) -> None:
    try:
        had = _kept()
        if line.get("began") is not None and any((x.get("id"), x.get("began")) == (line.get("id"), line["began"]) for x in had):
            return
        atomic_write(history_file(), "".join(json.dumps(x, ensure_ascii=False, default=str) + "\n" for x in [*had, line][-KEPT_LINES:]))
    except OSError:                                          # read by somebody this moment: added at its end
        with open(history_file(), "a", encoding="utf-8") as f:
            f.write("\n" + json.dumps(line, ensure_ascii=False, default=str) + "\n")


def history(words_: str = "") -> List[Dict[str, Any]]:
    """What ran in the last 30 days, the newest first. words_: only those with every one of these words in their name or folder."""
    ask = words_.lower().split()
    try:
        kept = _kept()
    except OSError:
        return []
    return [x for x in sorted(kept, key=lambda x: -float(x["ended_at"])) if all(w in f"{x.get('name') or ''} {x.get('study') or ''}".lower() for w in ask)]


def there(job: str) -> bool:
    """Whether the file of a study that ran is still where it was. Asked by its id: no path from outside is ever looked up."""
    return any(x.get("id") == job and os.path.isfile(str(x.get("study") or "")) for x in history())


# ------------------------------------------------------------------ the notice of the operating system

def words(e: Dict[str, Any], lang: str) -> List[str]:
    """[what is said, the best]"""
    w = WORDS.get(lang) or WORDS["en"]
    name = f"\u2068{_line(e.get('name') or os.path.basename(e.get('study') or ''))}\u2069"        # (a name in the other direction does not turn the sentence)
    how = e.get("how") or "done"
    whole = "gone" if how == "not_begun" and e.get("gone") else how
    head = w[whole].format(name=name) if whole in ("stuck", "not_begun", "gone") else w["ended"].format(name=name, why=w.get(f"{how}_front" if e.get("front") else how) or w.get(how) or w["done"])
    return [head, w["best"].format(best=f"\u2068{_line(e['best'])}\u2069") if e.get("best") else w["none_met"] if e.get("none_met") else ""]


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
    that holds an & would run what follows it - there such characters are taken out, and a path that has them is given by its short
    form (8.3), or not at all (`command` says so)."""
    def plain(x: Any) -> str:
        x = _line(x or "")
        return re.sub(r'["&|<>^%!()]', " ", x) if windows else x
    path = str(e.get("study") or "")
    if windows and no_path(path):
        path = _short_path(path)
        path = "" if no_path(path) else path
    return {"SV_STUDY": path, "SV_STUDY_NAME": plain(e.get("name")), "SV_ENDED": plain(e.get("how")), "SV_BEST": plain(e.get("best"))}


def no_path(path: str) -> bool:
    """A path a Windows command line would read as more than a path."""
    return bool(re.search(r'["&|<>^%!()\x00-\x1f]', path))


def _short_path(path: str) -> str:
    """Windows: the path in short names (8.3); as it is where the disk keeps none."""
    try:
        out = ctypes.create_unicode_buffer(32768)
        n = ctypes.windll.kernel32.GetShortPathNameW(path, out, len(out))        # type: ignore[attr-defined]
        return out.value if 0 < n < len(out) else path
    except (AttributeError, OSError):
        return path


def command(line: str, e: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The user's command run to its end, or to its time: None - it went well; {late} | {code, text} | {text} | {no_path}: it was not told
    where the study is."""
    path = str(e.get("study") or "")
    given = of_command(e)
    said = _run_command(line, given)
    return {**(said or {}), "no_path": True} if path and not given["SV_STUDY"] else said


def _run_command(line: str, given: Dict[str, str]) -> Optional[Dict[str, Any]]:
    # in the home folder: a program of the same name lying beside a study is not the one that is meant
    own = {**outside.quiet(), "stdin": subprocess.DEVNULL, **({} if os.name == "nt" else {"start_new_session": True})}
    with tempfile.TemporaryFile() as out:                     # (a file, not a pipe: what the command leaves running would keep a pipe open)
        try:
            proc = subprocess.Popen(line, shell=True, cwd=os.path.expanduser("~"), env={**os.environ, **given}, stdout=out, stderr=subprocess.STDOUT, **own)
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
    """{runs, failed_runs, rounds, best, none_met, front?}: what this press ran, over all its rounds, the best it left in words ("" - none), and
    whether there is none because no combination met the limits. front: its last round's point has one - that is what stopped growing."""
    if s is None or not e.get("first_round"):                 # (it cannot be read, or it had not begun)
        return {"runs": 0, "failed_runs": 0, "rounds": 0, "best": ""}
    began, first = float(e.get("began") or 0), int(e["first_round"])
    done = failed = rounds = 0
    for r in s.history:
        if r.round < first - 1:
            continue
        lines = night.read(launcher.round_dir(s, r))
        if r.round < first and float(lines["sent"] or 0) < began:         # the round before the first may be one that was gone on with
            continue
        code = {p.run_id: (lines["runs"].get(p.run_id) or {}).get("code") for p in r.proposals}
        bad = {p.run_id for p in r.proposals if p.state == "failed" or p.state != "done" and code[p.run_id] not in (None, 0)}
        good = sum(p.run_id not in bad and (p.state == "done" or code[p.run_id] == 0) for p in r.proposals)
        if r.round < first:                                   # ... of it, only what this press ran
            good -= int(e.get("had") or 0)
            bad = {k for k in bad if float((lines["runs"].get(k) or {}).get("t0") or 0) >= began}
        done, failed, rounds = done + max(0, good), failed + len(bad), rounds + (good > 0 or bool(bad))
    best = ""
    none_met = bool(last and not last.get("values") and last.get("sets") and last.get("meets") == 0 and float(last.get("at") or 0) >= began)
    if last and last.get("values") and float(last.get("at") or 0) >= began:
        at = ", ".join(f"{k} = {_short(v)}" for k, v in last["values"].items() if v is not None)
        expr = s.tables[0].objective.expr if len(s.tables) == 1 else ""
        best = (f"{expr} = {_short(last['best'])}, " if expr and last.get("best") is not None else "") + at
    return {"runs": done + failed, "failed_runs": failed, "rounds": rounds, "best": best, "none_met": none_met, **({"front": True} if last and last.get("front") else {})}


def _short(v: Any) -> str:
    return f"{v:.6g}" if isinstance(v, float) else str(v)
