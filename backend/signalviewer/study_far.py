"""A study's rounds on another computer (RMT-1, svcore/launch/remote.py), from the command line: `study computers`, `study loop --on NAME`,
and `study _far`, what the other computer is asked by SSH. The engine is loaded only by a command that needs it."""
import argparse
import importlib
import json
import sys
import time
from typing import Any, Callable, Dict, List


def _remote() -> Any:
    remote = importlib.import_module("svcore.loop").remote
    remote.VERSION = importlib.import_module("app.version").__version__
    return remote


def _err(msg: str) -> int:
    print(f"error: {msg}", file=sys.stderr)
    return 1


def there(argv: List[str]) -> int:
    """One question on the input, one line of an answer. Nothing of the question is on the command line."""
    remote = _remote()
    if argv[:1] == ["stay"]:
        importlib.import_module("svcore.launch.manager").as_the_app()
        remote.stay(argv[1], argv[2])
        return 0
    try:
        q = json.loads(sys.stdin.buffer.readline().decode("utf-8"))
    except ValueError:
        return _err("This command is for Signal Viewer on another computer: it asks one question on the input.")
    print(remote.ANSWER + json.dumps(remote.answer(q)), flush=True)
    return 0


def loop_on(a: argparse.Namespace, s: Any, agreed: Callable[[argparse.Namespace], bool]) -> int:
    """`study loop STUDY --on NAME`: started there, said where, and back."""
    remote, loop = _remote(), importlib.import_module("svcore.loop")
    not_there = [f for f, v in (("--rounds", a.rounds), ("--total-runs", a.total_runs), ("--complete", a.complete), ("--local", a.local), ("--timeout", a.timeout), ("--again", a.again)) if v]
    if not_there:
        return _err(f"{', '.join(not_there)}: not with --on. How many rounds: --max-rounds, or the study's own (study-set).")
    s.launcher.extra["run_on"] = a.on                          # (this time; the study file is not changed)
    if not a.yes:
        print(f"study loop starts this command on {a.on}, round after round, until the study's stop:\n  " + (" ".join(s.launcher.submit) or "(the study has no command yet)"),
              file=sys.stderr if a.json else sys.stdout)
        if not agreed(a):
            return 1
    try:
        loop.start_background(s, "run", a.max_rounds, clean=a.clean, strategy=a.strategy)
    except remote.basics.LauncherError as e:
        return _err(str(e))
    if a.json:
        print(json.dumps({"study": s.path, "started": True, "on": a.on}, ensure_ascii=False))
    else:
        print(f"It runs on {a.on} now. study-running shows it, study-stop stops it.")
    return 0


def runs_here(s: Any, refused: str = "") -> str:
    """What this command says of a study that is set to run on another computer, before it runs here all the same. refused: the flag without
    which it does not. "": it is not such a study."""
    remote = _remote()
    try:
        far = remote.chosen(s)
    except remote.NotStarted as e:
        return str(e)
    if not far:
        return ""
    return (f"The study is set to run on {far}, and this command runs it on this computer: add {refused}, or start it there (study-loop --on {far})." if refused
            else f"The study is set to run on {far}; this command runs it here.")


def _steps(got: Dict[str, Any]) -> None:
    names = {"reached": "reached", "there": "Signal Viewer is there", "folder": "the folder is seen there", "program": "the study's program is found there",
             "stays": "a program started there goes on after the link closes", "clock": "its clock"}
    for x in got["steps"]:
        print(f"  {'ok ' if x['ok'] else 'NO '} {names[x['key']]}" + (f" (version {x['values']['version']}, {x['values']['cores']} cores)" if x["key"] == "there" and x["ok"] else "")
              + (f": {x['text']}" if x["text"] else ""))


def cmd_computers(a: argparse.Namespace) -> int:
    remote = _remote()
    try:
        if a.what == "list":
            return _list(a, remote)
        if not a.name:
            return _err(f"study-computers {a.what}: say which - " + ("the study file." if a.what == "take-back" else "its name."))
        if a.what == "remove":
            return 0 if remote.remove(a.name) else _err(f"{a.name} is not in the list.")
        if a.what == "take-back":
            return _take_back(a, remote)
        had = remote.named(a.name) or {}
        if a.what == "check" and not had:
            return _err(f"{a.name} is not in the list (study-computers add).")
        d = {"ssh": a.ssh or had.get("ssh") or "", "command": a.command or had.get("command") or "signalviewer-cli study"}
        first = next((f for f in had.get("folders") or [] if not a.study or remote.path_there([f], a.study)), None) or {"here": "", "there": ""}
        d.update(here=a.here or first["here"], there=a.there or first["there"])
        got = remote.check(**d, study_path=a.study or "", name=a.name)
        if a.what == "add" and got["ok"]:
            remote.save(a.name, **d)
        if a.json:
            print(json.dumps({**got, **({"added": got["ok"]} if a.what == "add" else {})}, ensure_ascii=False))
        else:
            _steps(got)
            if a.what == "add":
                print(f"{a.name} was added. New: try it on a small round first." if got["ok"] else f"{a.name} was not added.")
        return 0 if got["ok"] else 1
    except (OSError, ValueError) as e:
        return _err(str(e))


def _list(a: argparse.Namespace, remote: Any) -> int:
    all_ = remote.computers()
    if a.json:
        print(json.dumps({"computers": all_}, ensure_ascii=False))
        return 0
    for c in all_:
        print(f"{c['name']}: {c['ssh']}, {c['command']}" + "".join(f"\n  {f['here']} is {f['there']} there" for f in c["folders"]))
    if not all_:
        print("No other computer yet: study-computers add NAME --ssh user@host --here FOLDER --there FOLDER (the folder as that computer sees it).")
    return 0


def _take_back(a: argparse.Namespace, remote: Any) -> int:
    """The same rule as the app's: only after it gave no sign of life for as long, watched here."""
    if not a.yes:
        return _err("Only when that computer is off, or no longer runs it: add --yes. Its runs that did not come back are run again by the next round.")
    end, told = time.monotonic() + remote.SILENT_S + 30, False
    while True:
        got = remote.look(a.name)
        if got["lock"] is None or got["away"] or remote._silent(got, got["job"]) or time.monotonic() > end:
            break
        if not told:
            told = True
            print(f"Looking for a sign of life, for {int(remote.SILENT_S)} s...", file=sys.stderr, flush=True)
        time.sleep(1)
    importlib.import_module("svcore.loop").take_back(a.name)
    print("It is this computer's to run again: study-loop runs what is missing.")
    return 0


def say_running(computers: List[Dict[str, Any]]) -> None:
    """What runs on the other computers, under what runs here (`study running`)."""
    for c in computers:
        print(f"{c['name']}: " + (f"{c['cores']} of {c['of']} cores for runs; {c['used']} used now." if c["known"] else "nothing of yours runs there." if not c["running"] else "its cores are not known yet."))
        for e in c["running"]:
            print(f"  {e['study']}: {e['state']}, round {e.get('round') or 0}, {e.get('done') or 0} of {e.get('sent') or 0} done"
                  + (" - its folder cannot be read from here now" if e["away"] else ""))
        for e in c["ended"]:
            print(f"  {e['study']}: ended ({e.get('how')})" + (f" - {e['error'].splitlines()[0]}" if e.get("error") else ""))


HELP = "other computers that run your studies, started by your own SSH in a folder both see: list, add (checked first), check, remove, take-back a study from one that is off"


def add_commands(sub: Any, prefix: str) -> None:
    p = sub.add_parser(prefix + "computers", help=HELP, description=HELP)
    p.set_defaults(fn=cmd_computers)
    p.add_argument("what", nargs="?", choices=["list", "add", "check", "remove", "take-back"], default="list")
    p.add_argument("name", nargs="?", help="the computer's name, as you choose it (take-back: the study file)")
    p.add_argument("study", nargs="?", help="add, check: a study there - are its program and tables found?")
    p.add_argument("--ssh", metavar="ADDRESS", help="what you write after ssh: user@host, or a name of your SSH settings. It must let you in with no password (an SSH key)")
    p.add_argument("--command", help="how Signal Viewer's command line is started there (default: signalviewer-cli study)")
    p.add_argument("--here", metavar="FOLDER", help="the folder both see, as this computer sees it")
    p.add_argument("--there", metavar="FOLDER", help="the same folder, as that computer sees it")
    p.add_argument("--yes", action="store_true", help="take-back: that computer is off, or no longer runs it")
    p.add_argument("--json", action="store_true", help="print JSON (the API's shape) instead of text")
