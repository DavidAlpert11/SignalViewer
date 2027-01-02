"""Command line: read and export recordings without opening the app (scripts, CI, MATLAB).

    python cli.py info  flight.bin [--json]
    python cli.py export flight.bin --signals "ATT.Roll,ATT.Pitch" --out roll.csv [--t0 10 --t1 60]
    python cli.py export run.csv --out run.mat            # .mat: one variable per signal + Time
    python cli.py export flight.bin --signals "ATT.Roll,MODE.Mode" --rate 50 --where "ATT.Roll > 20" --out part.parquet
    python cli.py report --template "ArduPilot · Full review" --out reports/ logs/*.bin [--format pdf]
    python cli.py report --auto run_*.csv --out report.html    # 1.50: the automatic report, ONE of all the files
    python cli.py report --auto logs/ --out reports/           #       ... a folder as --out: one report per file
    python cli.py report --runs logs/ --out runs.pdf           #       several runs: side by side, what sets the different ones apart
    python cli.py report --doc my_report.md flight.bin --out flight.pdf   # a report you wrote: [[parts]], [[plot A, B]], {{ max(A) }}
    python cli.py why table.csv --result overshoot [--rule "> 5"]   # what sets the rows where a result differs apart
    python cli.py templates                                # the templates --template can name
    python cli.py check runs/*.csv --checks checks.json [--junit results.xml]   # pass / fail (CI)
    python cli.py compare golden.csv new.csv --tol-abs 0.5     # against a golden run (CI)
    python cli.py parted run_a.csv run_b.csv [--from 10 --to 60 | --event 42] [--json]   # IV8: where two runs parted
    python cli.py changed run.csv --from 41 --to 43 [--compare other.csv] [--json]     # IV8: what changed first
    python cli.py history run_014.csv [--good] [--json]   # the recordings of its kind checked before: when each finding began
    python cli.py summarize logs/ --measures m.json --pattern "kp_{kp}_wind_{wind}" --out table.csv   # a Sweeps table
    python cli.py sweep-across table.csv --question study.svsweep --column payload_kg --out across.html   # TR1
    python cli.py sweep-across table.csv --question study.svsweep --column payload_kg --column wind_mps
    python cli.py sweep-across table.csv --question study.svsweep --out report.html   # TR16: the decision first, the report in it
    python cli.py validate [--json] [--junit v.xml]        # the numerical validation, on this machine
    python cli.py objects flight.bin [--all] [--json]      # the map objects found, and why (L12)
    python cli.py compare-objects flight.bin --ref POS --objects "XKF1[0],XKF1[1]" --what position,attitude \
        --frame ned --csv errors.csv --stats stats.csv --map map.png --map-html map.html --report report.html \
        [--tolerance position=2m,attitude=1deg --junit r.xml] [--json]
    python cli.py compare-similar flight.bin [--leaf att.roll] [--ref truth] [--csv d.csv] [--json]
    python cli.py map flight.bin [--objects all] --out map.png|map.html
    python cli.py messages link.csv --decode link.svdecode.json --out link.parquet [--max-bad 5 --junit m.xml]   # MS7
    python cli.py messages capture.pcapng --structure mavlink.xml [--json]   # a byte stream decoded (found by itself without)

MATLAB:  status = system('python cli.py export flight.bin --out f.mat'); d = load('f.mat');
Exit code 0 = done, 1 = the file or a signal could not be read (the message says why). report: 1 also when any
file could not be read or its report failed (a file with none of the template's signals is only skipped).
compare-objects with --tolerance:  0 = every error within its tolerance, 1 = one is not, 2 = it could not be
compared (no such object, no reference velocity...); without --tolerance 0 = done.
parted / changed:  0 = something parted / changed, 3 = nothing did (like `when`), 1 = an input could not be used.
check / compare:  0 = every check passed, 1 = a check failed, 2 = a check could not be made (a file or a
signal missing, a wrong checks file) - so a CI step fails on a broken limit and on broken data.
"""
import argparse
import json
import os
import re
import shutil
import sys
from typing import Any, Dict, Optional

from svcore.one_thread import load_numpy

load_numpy()                      # before anything else brings numpy

import numpy as np  # noqa: E402

from . import load     # sends the readers' progress to stderr: stdout stays for results (--json, MATLAB jsondecode)
from app import store as store_mod


def cmd_info(a) -> int:
    """The signals of a file; AG2: with unit, rate, kind (number / state / text / bytes), min / max and a state's
    text values (--json), --match to pick, --limit for a file of thousands."""
    from . import explore
    rec = load(a.file)
    d = explore.info(rec, a.match or "", a.limit or 0)
    rows = d["signals"]
    if a.json:
        print(json.dumps(explore.jsonable(d), ensure_ascii=False))
    else:
        more = f" ({d['total']} match)" if a.match else ""
        print(f"{rec.name}: {len(rec.signals)} signals{more}")
        for r in rows:
            span = f"{r['start']:.3f} .. {r['end']:.3f} s" if r["samples"] else "empty"
            rate = f", {r['rate']:g} Hz" if r.get("rate") else ""
            kind = "" if r["kind"] == "number" else f", {r['kind']}"
            vals = f": {', '.join(r['values'][:8])}" if r.get("values") else ""
            print(f"  {r['name']}  ({r['samples']} samples, {span}{rate}{kind}{vals})")
        if len(rows) < d["total"]:
            print(f"  ... {d['total'] - len(rows)} more (--limit 0 for all, --match to pick)")
    return 0


def cmd_stats(a) -> int:
    """AG2: statistics on every sample - in [t0, t1], only where a condition holds."""
    from . import explore
    rec = load(a.file)
    names = explore.resolve(rec, explore.split_names(a.signals)) if a.signals else rec.signals
    d = explore.stats(rec, names, a.t0, a.t1, a.where or "")
    if a.json:
        print(json.dumps(explore.jsonable(d), ensure_ascii=False))
        return 0
    where = f" where {a.where} ({d['stretches']} stretches)" if a.where else ""
    span = "" if a.t0 is None and a.t1 is None else f" in [{'' if a.t0 is None else _g(a.t0)} .. {'' if a.t1 is None else _g(a.t1)}] s"
    print(f"{rec.name}{span}{where}:")
    for r in d["signals"]:
        if r.get("empty"):
            print(f"  {r['name']}: no samples")
            continue
        print(f"  {r['name']}: min {_g(r['min'])} at {_g(r['t_min'])} s, max {_g(r['max'])} at {_g(r['t_max'])} s, "
              f"mean {_g(r['mean'])}, rms {_g(r['rms'])}, std {_g(r['std'])} ({r['samples']} samples)")
    return 0


def cmd_when(a) -> int:
    """AG2: when a condition holds - each stretch, their count and total time. Exit 0 when it holds somewhere, 3 when
    it never does (a script can branch on it)."""
    from . import explore
    rec = load(a.file)
    d = explore.when(rec, a.condition, a.min_duration, a.merge_gap, a.limit)
    if a.json:
        print(json.dumps(explore.jsonable(d), ensure_ascii=False))
    else:
        if not d["count"]:
            print(f"{rec.name}: {a.condition} - never")
        else:
            share = f", {100 * d['share']:.1f} % of the recording" if d.get("share") is not None else ""
            print(f"{rec.name}: {a.condition} - {d['count']} time{'s' if d['count'] != 1 else ''}, {_g(d['total'])} s in all{share}")
            for st in d["stretches"]:
                print(f"  {_g(st['start'])} .. {_g(st['end'])} s  ({_g(st['duration'])} s)")
            if d["shown"] < d["count"]:
                print(f"  ... {d['count'] - d['shown']} more (--limit)")
    return 0 if d["count"] else 3


def cmd_overview(a) -> int:
    """AG2: a first look - the phases and what stands out (gaps, stuck / saturated signals, spikes)."""
    from . import explore
    rec = load(a.file)
    d = explore.overview(rec)
    if a.json:
        print(json.dumps(explore.jsonable(d), ensure_ascii=False))
        return 0
    print(f"{rec.name}: {d['signals']} signals, {_g(d['start'] or 0)} .. {_g(d['end'] or 0)} s")
    if d["phaseSignal"]:
        print(f"phases ({d['phaseSignal']}):")
        for p in d["phases"][:40]:
            print(f"  {_g(p['start'])} .. {_g(p['end'])} s  {p['value']}")
    print("what stands out:" if d["flags"] else "nothing stands out (gaps, stuck or saturated signals, spikes)")
    for f in d["flags"]:
        print(f"  {f.get('kind')}: {f.get('signal') or 'the recording'} at {_g(f.get('a', 0))} .. {_g(f.get('b', 0))} s")
    if d["partial"]:
        print(f"  (the first {d['scanned']} signals scanned)")
    return 0


EXIT_CODES = {
    "0": "done / every check passed / the condition holds somewhere",
    "1": "an error (a file, a signal or an option could not be used - the message says what to do), or a check failed",
    "2": "check / compare / sweep: a check could not be made (a missing file, signal or state value - never a silent pass)",
    "3": "when: the condition never holds; parted: nothing parted in the range; changed: nothing changed",
}
# commands an AI agent is not offered over MCP: they change the user's machine beyond the output asked for (AG4)
# (study: the study-<name> commands are the tools; study-wrap / study-demo-sim run any script - not offered)
NOT_FOR_AGENTS = {"cache", "history", "readers", "describe", "mcp", "skills", "study", "study-wrap", "study-demo-sim"}


def describe_parser(ap: "argparse.ArgumentParser", only: str = "") -> dict:
    """The parser as data: each command's help and arguments (name, flag, help, required, choices, type, default,
    nargs, repeat) - `describe --json` prints it, the MCP server makes its tools from it."""
    from app.version import __version__
    cmds = []
    sub = next(x for x in ap._actions if isinstance(x, argparse._SubParsersAction))
    helps = {c.dest: c.help for c in sub._choices_actions}
    for name, p in sub.choices.items():
        if only and name != only:
            continue
        args = []
        for x in p._actions:
            if isinstance(x, argparse._HelpAction):
                continue
            flag = x.option_strings[-1] if x.option_strings else None
            kind = "flag" if isinstance(x, (argparse._StoreTrueAction, argparse._StoreFalseAction)) else \
                ("number" if x.type in (int, float) else "text")
            arg = {"name": x.dest, "flag": flag, "help": x.help or "", "required": bool(x.required) if flag else x.nargs not in ("?", "*"),
                   "kind": kind, "integer": x.type is int, "list": x.nargs in ("+", "*") or isinstance(x, argparse._AppendAction)}
            if x.choices:
                arg["choices"] = list(x.choices)
            if x.default not in (None, False, argparse.SUPPRESS) and not isinstance(x.default, list):
                arg["default"] = x.default
            args.append(arg)
        cmds.append({"name": name, "help": helps.get(name) or "", "description": p.description or "", "arguments": args,
                     "for_agents": name not in NOT_FOR_AGENTS})
    if only and not cmds:
        raise KeyError(f"No command {only!r} (describe lists them).")
    return {"program": "signalviewer-cli", "version": __version__, "schema": 1, "commands": cmds, "exit_codes": EXIT_CODES,
            "json": "every command takes --json: the answer as one JSON document on stdout; an error as "
                    "{\"error\": ..., \"exit\": N} (the words also on stderr)",
            "conditions": "--where / when: comparisons (< <= == != >= >), and / or / not, + - * / abs(), "
                          "{Name with spaces or units}, a state's text in quotes: {Mode} == \"CRUISE\"",
            "names": "a signal's name may be written without its unit and in any case when that is one signal",
            "also": {"study": "study-<command> (or study <command>; python -m signalviewer.study): a Sweeps study's rounds headless"},
            "full_data": "every number (stats, when, check, compare) is computed on all the samples; plot draws min / max per pixel"}


def cmd_describe(a) -> int:
    d = describe_parser(build_parser(), a.command or "")
    if a.json:
        print(json.dumps(d, ensure_ascii=False))
        return 0
    print(f"signalviewer-cli {d['version']} - {len(d['commands'])} commands (`<command> --help` for each; --json for all of this as data)")
    for c in d["commands"]:
        print(f"  {c['name']:<16} {c['help']}")
        if a.command:
            for x in c["arguments"]:
                print(f"      {x['flag'] or x['name']:<18} {x['help']}{' (required)' if x['required'] and x['flag'] else ''}")
    print("exit codes: " + "; ".join(f"{k} {v}" for k, v in d["exit_codes"].items()))
    return 0


def _app_command(paths) -> list:
    """How this installation starts the app with files: the Portable's own exe, `python run.py` from the source
    folder, or the pip package's launcher."""
    if getattr(sys, "frozen", False):
        return [sys.executable, *paths]
    run_py = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "run.py")
    if os.path.isfile(run_py):
        return [sys.executable, run_py, *paths]
    return [sys.executable, "-m", "signalviewer.launcher", *paths]


def cmd_open(a) -> int:
    """AG3: show the user a file - in the running app (as a second start hands its files over), or the app started
    with them. Exit 1 when a file does not exist, or (--no-start) when no app is running."""
    import subprocess
    from app import instance
    paths = [os.path.abspath(os.path.expanduser(p)) for p in a.files]
    missing = [p for p in paths if not os.path.exists(p)]
    if missing:
        raise OSError(f"No such file: {', '.join(missing)}.")
    how = "running app" if instance.hand_over(paths) else ""
    if not how and not a.no_start:
        kw: dict = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
        if os.name == "nt":
            kw["creationflags"] = 0x00000008 | 0x00000200          # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
        else:
            kw["start_new_session"] = True                          # the app outlives the agent's shell
        subprocess.Popen(_app_command(paths), **kw)
        how = "started"
    if not how:
        print("error: Signal Viewer is not running (start it, or leave out --no-start).", file=sys.stderr)
        return 1
    if a.json:
        print(json.dumps({"opened": paths, "how": how}, ensure_ascii=False))
    else:
        print(f"{len(paths)} file{'s' if len(paths) != 1 else ''} " + ("opened in the running app" if how == "running app"
              else "- Signal Viewer is starting with them"))
    return 0


SKILL_TARGETS: dict = {    # AG5: where each agent reads skills - the user's folder, and the project's (--project)
    "claude": (os.path.join("~", ".claude", "skills"), os.path.join(".claude", "skills")),
    "agents": (os.path.join("~", ".agents", "skills"), os.path.join(".agents", "skills")),    # Codex, Cursor and others
    "codex": (os.path.join("~", ".codex", "skills"), os.path.join(".codex", "skills")),
    "cursor": (None, os.path.join(".cursor", "skills")),
}


def skills_dir() -> str:
    """The skills shipped with this installation (the package's own folder; the Portable's beside its modules)."""
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "skills")
    if not os.path.isdir(here) and getattr(sys, "frozen", False):
        here = os.path.join(getattr(sys, "_MEIPASS", ""), "signalviewer", "skills")
    return here


def skill_list() -> list:
    """[{name, description, path}] from each SKILL.md's frontmatter."""
    root = skills_dir()
    out = []
    for name in sorted(os.listdir(root)) if os.path.isdir(root) else []:
        f = os.path.join(root, name, "SKILL.md")
        if not os.path.isfile(f):
            continue
        with open(f, encoding="utf-8") as fh:
            parts = fh.read().split("---", 2)
        head = parts[1] if len(parts) == 3 else ""
        meta = dict(ln.split(":", 1) for ln in head.strip().splitlines() if ":" in ln)
        out.append({"name": meta.get("name", name).strip(), "description": meta.get("description", "").strip(),
                    "path": os.path.dirname(f)})
    return out


def skill_text(topic: str = "") -> dict:
    """AG11: one skill read as a guide - "" (the entry), "explore" or "signalviewer-explore". {name, text, topics};
    KeyError naming the topics when there is no such one."""
    items = skill_list()
    want = (topic or "signalviewer").strip().lower()
    by = {i["name"]: i for i in items}
    hit = by.get(want) or by.get("signalviewer-" + want)
    if hit is None:
        raise KeyError(f"No guide {topic!r}. Topics: {', '.join(short_name(i['name']) for i in items)}.")
    with open(os.path.join(hit["path"], "SKILL.md"), encoding="utf-8") as f:
        parts = f.read().split("---", 2)
    return {"name": hit["name"], "topic": short_name(hit["name"]), "text": (parts[2] if len(parts) == 3 else parts[0]).strip(),
            "topics": [{"topic": short_name(i["name"]), "skill": i["name"], "description": i["description"]} for i in items]}


def short_name(skill: str) -> str:
    return "start" if skill == "signalviewer" else skill.replace("signalviewer-", "")


def examples_dir() -> Optional[str]:
    """The example files shipped with this installation (the source, the Portable, the packages, pip), if any."""
    from svcore.example_data import shipped_dir
    d = shipped_dir()
    return d if os.path.isdir(d) else None


def cmd_examples(a) -> int:
    """FD (owner, 2026-12-14: easy to find and to try, for people and AI agents): the examples of the app - their ids
    and files; with an id, its files written now if they are not yet (a recording to try every command on, from a
    plain `pip install` / `uvx` with nothing else to prepare)."""
    from fastapi import HTTPException
    from app.routes import fs
    if not a.id:
        items = fs.list_examples()
        if a.json:
            print(json.dumps({"examples": [{"id": e["id"], "files": [os.path.basename(x) for x in e["paths"]]} for e in items]},
                             ensure_ascii=False))
            return 0
        for e in items:
            print(f"  {e['id']:<18} {', '.join(os.path.basename(x) for x in e['paths'])}")
        print("\n`signalviewer-cli examples ID` writes one's files and prints their paths, e.g. "
              "`signalviewer-cli examples ardupilot`, then `signalviewer-cli report --auto <its .bin> --out report.html`.")
        return 0
    try:
        e = fs.prepare_example(a.id)
    except HTTPException as err:
        ids = ", ".join(x["id"] for x in fs.EXAMPLE_SETS)
        raise ValueError(f"{err.detail} The examples: {ids}.") from None
    if a.json:
        print(json.dumps({"id": e["id"], "paths": e["paths"]}, ensure_ascii=False))
        return 0
    print("\n".join(e["paths"]))
    return 0


def cmd_guide(a) -> int:
    """AG11: how to use Signal Viewer for a task - the skills, read by any agent (one that cannot load skills too)."""
    try:
        g = skill_text("" if a.topic in (None, "start") else a.topic)
    except KeyError as e:
        raise ValueError(e.args[0]) from None
    ex = examples_dir()
    if a.json:
        print(json.dumps({**g, **({"examples": ex} if ex else {})}, ensure_ascii=False))
        return 0
    print(f"# Signal Viewer guide: {g['topic']}\n")
    print("Topics (`guide TOPIC`; a skill named signalviewer-TOPIC is the same text): "
          + ", ".join(t["topic"] for t in g["topics"]) + (f". Example recordings to try: {ex}" if ex else "") + "\n")
    print(g["text"])
    return 0


def cmd_skills(a) -> int:
    """AG5: the skills for AI agents - list them, or copy them where an agent reads skills."""
    items = skill_list()
    if not items:
        raise OSError(f"No skills found in {skills_dir()} (a broken installation?).")
    if a.action == "list":
        if a.json:
            print(json.dumps({"folder": skills_dir(), "skills": items}, ensure_ascii=False))
        else:
            print(f"{len(items)} skills in {skills_dir()}:")
            for it in items:
                print(f"  {it['name']:<24} {it['description'][:110]}{'...' if len(it['description']) > 110 else ''}")
            print("install: signalviewer-cli skills install [--for claude|agents|codex|cursor] [--project] [--dir DIR]")
        return 0
    if a.dir:
        dest = os.path.abspath(os.path.expanduser(a.dir))
    else:
        user, project = SKILL_TARGETS[a.target]
        if a.project:
            dest = os.path.abspath(project)
        elif user is None:
            raise ValueError(f"{a.target} reads skills from the project: add --project (or give --dir).")
        else:
            dest = os.path.abspath(os.path.expanduser(user))
    os.makedirs(dest, exist_ok=True)
    done = []
    for it in items:
        to = os.path.join(dest, os.path.basename(it["path"]))
        new = not os.path.exists(to)
        shutil.rmtree(to, ignore_errors=True)            # ours, by name: an older copy is replaced
        shutil.copytree(it["path"], to, ignore=shutil.ignore_patterns("__init__.py", "__pycache__"))
        done.append({"name": it["name"], "path": to, "new": new})
    if a.json:
        print(json.dumps({"folder": dest, "installed": done}, ensure_ascii=False))
    else:
        print(f"{len(done)} skills in {dest} ({sum(d['new'] for d in done)} new, {sum(not d['new'] for d in done)} updated)")
        print("Start a new agent session to load them. Its MCP tools too: claude mcp add signalviewer -- signalviewer-cli mcp")
    return 0


def check_page(out: str) -> dict:
    """AG9: what a reader of this file will see - an HTML page drawn by a headless browser (its picture beside it,
    <out>.check.png, its script errors), a picture looked at as it is. {"ok": bool, ...}; no browser: skipped."""
    from . import browser
    low = out.lower()
    try:
        if low.endswith(".html"):
            d = browser.snapshot(out, os.path.splitext(out)[0] + ".check.png")
        elif low.endswith(".png"):
            d = {"out": os.path.abspath(out), "errors": [], **browser.look(out)}
        else:
            return {"ok": True, "skipped": "only .html pages and .png pictures are looked at"}
    except OSError as e:
        return {"ok": True, "skipped": str(e)}
    d["ok"] = not d["blank"] and not d["errors"]
    return d


def _say_check(c: dict) -> str:
    if c.get("skipped"):
        return f"  not checked: {c['skipped']}"
    if c["ok"]:
        return f"  checked: drawn ({c['colours']} colours) - {c['out']}"
    why = "; ".join((["it looks blank"] if c.get("blank") else []) + [f"script error: {e}" for e in c.get("errors", [])])
    return f"  CHECK FAILED: {why} - look at {c['out']}"


def cmd_snapshot(a) -> int:
    """AG9: a picture of a page (a map, a plot, a report) as a browser draws it for its reader. Exit 1 when it looks
    blank or its script failed."""
    from . import browser
    out = a.out or os.path.splitext(a.page)[0] + ".png"
    d = browser.snapshot(a.page, out, a.width, a.height, a.wait)
    d["ok"] = not d["blank"] and not d["errors"]
    if a.json:
        print(json.dumps(d, ensure_ascii=False))
    else:
        print(f"{d['out']}: {'drawn' if d['ok'] else 'PROBLEM'} ({d['colours']} colours, {100 * d['ink']:.0f} % ink)")
        for e in d["errors"]:
            print(f"  script error: {e}")
        if d["blank"]:
            print("  it looks blank: open it, or look at the picture")
    return 0 if d["ok"] else 1


RENDER_FORMATS = {".html": "html", ".pdf": "pdf", ".docx": "docx", ".pptx": "pptx", ".zip": "tex"}


def cmd_render(a) -> int:
    """AG10: a saved session's report (or one of its tabs as a page) made without a window - the app's own page run
    headless on a private server of its own (nothing of the user's written), the same code as the Report screen's
    button. Exit 1 when it could not be made, when it is not whole (a file of the session not found, a reference
    that names nothing - the file is made all the same) or, with --check, when the page looks blank."""
    import shutil
    import socket
    import subprocess
    import tempfile
    import time
    import urllib.request
    from . import browser
    session = os.path.abspath(os.path.expanduser(a.session))
    if not os.path.isfile(session):
        raise OSError(f"No such session: {session}.")
    out = os.path.abspath(os.path.expanduser(a.out))
    ext = os.path.splitext(out)[1].lower()
    if a.tab is not None and ext != ".html":
        raise ValueError("A tab is made as a page: --out must end in .html.")
    fmt = "deck" if a.deck and ext == ".html" else RENDER_FORMATS.get(ext)
    if fmt is None:
        raise ValueError(f"--out must end in {', '.join(RENDER_FORMATS)} (a .zip is the report's LaTeX source).")
    exe = browser.need()
    work = tempfile.mkdtemp(prefix="sv-render-")
    job = os.path.join(work, "job.json")
    with open(job, "w", encoding="utf-8") as f:
        json.dump({"session": session, "out": out, "format": fmt, **({"deck": a.deck} if a.deck else {}),
                   **({"tab": a.tab} if a.tab is not None else {}), **({"lang": a.lang} if a.lang else {})}, f)
    with socket.socket() as so:
        so.bind(("127.0.0.1", 0))
        port = so.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    log = open(os.path.join(work, "server.log"), "w", encoding="utf-8")
    kw: dict = {"stdin": subprocess.DEVNULL, "stdout": log, "stderr": subprocess.STDOUT,
                "env": {**os.environ, "SV_RENDER_JOB": job}}
    server = subprocess.Popen(_app_command([]) + ["--no-open", "--port", str(port)], **kw)
    page = None
    blog = None
    result: dict = {}
    try:
        until = time.time() + a.timeout
        while True:                 # the server (the first start of a source folder builds the UI: minutes)
            try:
                urllib.request.urlopen(url + "/api/render/job", timeout=2).read()
                break
            except OSError:
                if server.poll() is not None or time.time() > until:
                    log.flush()
                    with open(log.name, encoding="utf-8", errors="replace") as f:
                        tail = f.read()[-1500:]
                    raise OSError(f"The app's server did not start. Its last words:\n{tail}")
                time.sleep(0.3)
        blog = open(os.path.join(work, "browser.log"), "w", encoding="utf-8")
        page = subprocess.Popen(browser.args(exe, os.path.join(work, "profile"), 1440, 900) + ["--enable-logging=stderr", url + "/?render=1"],
                                stdin=subprocess.DEVNULL, stdout=blog, stderr=subprocess.STDOUT)
        done = os.path.splitext(job)[0] + ".result.json"
        while not os.path.isfile(done):
            if time.time() > until:
                log.flush()
                blog.flush()
                tails = []
                for name, path in (("the browser", blog.name), ("the app's server", log.name)):
                    with open(path, encoding="utf-8", errors="replace") as f:
                        t = f.read()[-1200:].strip()
                    tails.append(f"{name}'s last words:\n{t or '(nothing)'}")
                raise OSError(f"The report was not made in {a.timeout:g} s (--timeout gives it longer). " + "\n".join(tails))
            if page.poll() is not None:
                raise OSError(f"The browser stopped before the report was made ({exe}).")
            time.sleep(0.3)
        with open(done, encoding="utf-8") as f:
            result = json.load(f)
    finally:
        for p in (page, server):
            if p is not None and p.poll() is None:
                p.terminate()
                try:
                    p.wait(10)
                except subprocess.TimeoutExpired:
                    p.kill()
        log.close()
        if blog is not None:
            blog.close()
        shutil.rmtree(work, ignore_errors=True)
    if not result.get("ok"):
        raise OSError("The report was not made: " + "; ".join([result.get("error") or "the app made no file"] + result.get("errors", [])))
    files = result.get("files") or {}
    missing = max(0, int(files.get("wanted", 0)) - int(files.get("open", 0)))
    d = {"out": result.get("path") or out, "format": fmt, **({"tab": a.tab} if a.tab is not None else {}),
         "problems": result.get("problems", []), "errors": result.get("errors", []), "missingFiles": missing}
    # made, but not whole (a file not found, a reference that names nothing): the file is there, the exit says it
    rc = 1 if missing or d["problems"] else 0
    if a.check:
        d["check"] = check_page(d["out"])
        rc = rc or (0 if d["check"]["ok"] else 1)
    if a.json:
        print(json.dumps(d, ensure_ascii=False))
    else:
        print(d["out"])
        if missing:
            print(f"  {missing} of the session's files were not found: their signals are left out")
        for x in d["problems"] + d["errors"]:
            print(f"  {x}")
        if a.check:
            print(_say_check(d["check"]))
    return rc


def cmd_view(a) -> int:
    """AG12: what the user sees in the app now - files, tabs and plots, the time shown, the cursors, the notes."""
    from . import appview
    d = appview.look()
    act = next((t for t in d["tabs"] if t["active"]), None)
    nxt = []
    for p in (act or {}).get("plots", [])[:3]:            # the next step for the plots on screen, ready to run
        f = next((s["file"] for s in p["signals"] if s.get("file")), None)
        if f:
            sigs = ",".join(s["signal"] for s in p["signals"] if s.get("file") == f)
            rng = f" --t0 {p['shown'][0]:g} --t1 {p['shown'][1]:g}" if p.get("shown") else ""
            nxt.append(f'signalviewer-cli stats "{f}" --signals "{sigs}"{rng} --json')
    d["next"] = nxt
    if a.json:
        print(json.dumps(d, ensure_ascii=False))
        return 0
    print(("Signal Viewer is open" if d["running"] else "Signal Viewer is not running - its last work")
          + f" (written {d['age']:g} s ago)" + (f", session {d['session']}" if d.get("session") else "") + (", unsaved changes" if d["unsaved"] else ""))
    for f in d["files"]:
        print(f"  file: {f['name']}  ({f['path']})")
    for t in d["tabs"]:
        print(f"{'>' if t['active'] else ' '} tab {t['n']}: {t['name'] or '(no name)'}")
        for p in t["plots"]:
            shown = f"  shown {p['shown'][0]:g}..{p['shown'][1]:g} s" if p.get("shown") else ""
            print(f"      {p['title'] or p['mode']}: {', '.join(s['signal'] for s in p['signals'])}{shown}")
    sw = d.get("sweeps")
    if sw and (sw["study"] or sw["name"] or sw["tables"]):
        print(f"Sweeps: {sw['study'] or sw['name'] or 'tables'}" + (f", {sw['rounds']} rounds" if sw["study"] or sw["name"] else "")
              + (", unsaved changes" if sw["unsaved"] else "") + (f"; tables: {', '.join(str(x) for x in sw['tables'])}" if sw["tables"] else ""))
        if sw["study"]:
            nxt.append(f'signalviewer-cli study-show "{sw["study"]}" --json')
    if d["cursor"]:
        print("cursor: " + ", ".join(f"{k} = {v:g} s" for k, v in d["cursor"].items()))
    for n in d["notes"]:
        print(f"note at {n['t']:g} s: {n['text']}")
    for c in nxt:
        print(f"next: {c}")
    return 0


def cmd_plot(a) -> int:
    """AG2: a picture of signals - the app's drawing (min / max per pixel: a short spike stays in it)."""
    from . import explore
    rec = load(a.file)
    names = explore.resolve(rec, explore.split_names(a.signals))
    out = explore.plot(rec, names, a.out, a.mode, a.t0, a.t1, a.x, a.panels, a.title or "", a.theme)
    chk = check_page(out) if a.check else None
    top = explore.peaks(rec, names) if a.mode == "fft" else None
    if a.json:
        print(json.dumps({"out": os.path.abspath(out), "signals": names, "mode": a.mode, **({"peaks": top} if top else {}),
                          **({"check": chk} if chk else {})}, ensure_ascii=False))
    else:
        print(f"{out}: {len(names)} signal{'s' if len(names) != 1 else ''}")
        for p in top or []:
            if p["hz"] is not None:
                print(f"{p['signal']}: largest peak {p['amplitude']:.4g} at {p['hz']:.4g} Hz")
        if chk:
            print(_say_check(chk))
    return 1 if chk and not chk["ok"] else 0


def cmd_export(a) -> int:
    """E1: the same export as the app's Export recording… (svcore/subset.py)."""
    from svcore import subset
    from svcore.naming import resolve_signal_name
    rec = load(a.file)
    names = [s.strip() for s in a.signals.split(",") if s.strip()] if a.signals else rec.signals
    sigs = [{"id": f"{rec._id}/{resolve_signal_name(rec.signals, n, rec.name)}", "label": n} for n in names]
    if not a.out.lower().endswith((*subset.FORMATS, ".hdf5")):
        raise ValueError(f"--out must end with {', '.join(subset.FORMATS)}")
    sub = subset.from_store(rec._store, sigs, where=a.where or "", margin=a.margin,
                            timing="rate" if a.rate else "first", rate=a.rate, t0=a.t0, t1=a.t1,
                            antialias=not a.no_antialias, from_zero=a.from_zero, alignment=a.alignment)
    subset.write(a.out, sub, {"source": rec.path}, sidecar=a.rate is not None or bool(a.where))
    print(f"{a.out}: {len(sub.t)} rows, {len(sub.cols)} signals")
    if sub.info.get("statesAsCodes"):                 # W9: said, not lost silently
        print("note: written as numbers, without their texts (a code has no text, and a CSV column is texts or "
              "numbers): " + ", ".join(sub.info["statesAsCodes"]) + " - .parquet, .mat and .h5 keep both.")
    return 0


def doc_lang(path: Optional[str], text: Optional[str]) -> str:
    """The language of a report written by hand when --lang is not given: a `.he.md` file is Hebrew; else the text's own
    script - more Hebrew letters than Latin ones outside its [[parts]], {{ values }} and code is Hebrew; else English."""
    if path and re.search(r"\.he\.(md|markdown|txt)$", path, re.I):
        return "he"
    if not text:
        return "en"
    prose = re.sub(r"\[\[.*?\]\]|\{\{.*?\}\}|`[^`]*`|```.*?```", " ", text, flags=re.S)
    he = len(re.findall(r"[\u0590-\u05FF]", prose))
    return "he" if he > len(re.findall(r"[A-Za-z]", prose)) else "en"


def cmd_report(a) -> int:
    """One report per file from a template (the same matching and drawing as the app); 1.50: --auto / --doc - the
    automatic report, or a report written as Markdown, of the files together (or of each, into a folder)."""
    import glob
    if a.auto or a.runs or a.doc or getattr(a, "sweep", None):
        return _report_doc(a)
    a.lang = a.lang or "en"
    if not a.template:
        print("error: report needs --template NAME (one report per file), --auto (the automatic report), --runs (several runs) or --doc FILE.md (a report you wrote).", file=sys.stderr)
        return 1
    from app.batch import BatchError, all_templates, batch_reports, find_template
    try:
        t = find_template(a.template, all_templates())
    except BatchError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    text = ((t.get("report") or {}).get("text") or "").strip()
    if text:
        # REV B1: a template saved with its written report (1.32) makes that report, as the app does - of all the
        # files together when the template has several slots (its text names them), else one per file
        a.doc_text, a.doc_slots = text, len(t.get("slots") or [])
        a.doc_name = str(t.get("name", "report")).lstrip("@")
        a.doc_shapes = t.get("shapes")
        return _report_doc(a)
    files = [f for pat in a.files for f in (sorted(glob.glob(pat)) or [pat])]    # Windows shells do not expand *
    res = batch_reports(a.template, files, a.out, a.format or "html", a.lang, a.theme, a.title,
                        log=lambda m: print(m, file=sys.stderr))
    made = [r for r in res if r.get("report")]
    bad = _check_reports(made, a)
    # AUTO-4: a file that could not be read or whose report failed is exit code 1 (a CI step must see it); a file
    # with none of the template's signals (tabs == 0: a folder of mixed recordings) is only skipped
    failed = [r for r in res if r.get("error") and r.get("tabs") != 0]
    if a.json:
        print(json.dumps(res, ensure_ascii=False))
    else:
        print(f"{len(made)} of {len(res)} reports in {a.out}" + (f"; {len(failed)} failed (see above)" if failed else ""))
        for r in made:
            if r.get("check"):
                print(f"{r['report']}:\n{_say_check(r['check'])}")
    return 0 if made and not failed and not bad else 1


def _report_units(files, group: str) -> list:
    """RG4: the reports of a folder - one per file, except files that are one recording (found as the app finds them):
    one report for them together."""
    if group != "auto" or len(files) < 2:
        return [[f] for f in files]
    import contextlib
    from app.store import Store
    st = Store()
    by_id = {}
    with contextlib.redirect_stdout(sys.stderr):
        for f in files:
            try:
                by_id[st.open_file(os.path.abspath(f)).id] = f
            except Exception:
                pass
    taken, units = set(), []
    for g in st.group_suggestions()["groups"]:
        paths = [by_id[i] for i in g["ids"] if i in by_id]
        units.append(paths)
        taken |= set(paths)
    return units + [[f] for f in files if f not in taken]


def _group_target(paths) -> str:
    """The name a joined recording's report takes: what its files' names share (mission_6dof, mission_nav -> mission)."""
    from svcore.recgroup import stem_of
    return os.path.join(os.path.dirname(paths[0]), (stem_of(paths) or "recording") + ".csv")


def _kept_shapes(checks, paths, own) -> dict:
    """The shapes a report's like() may name: the recordings' checks files', and the template's own over them."""
    shapes: dict = {}
    for cf in filter(None, (checks.checks_file_for(os.path.abspath(p)) for p in paths)):
        try:
            shapes.update({c["like"]: c["_shape"] for c in checks.load_checks(cf) if c.get("_shape")})
        except checks.ChecksError as e:
            print(f"warning: {e}", file=sys.stderr)
    return {**shapes, **(own or {})}


def _report_doc(a) -> int:
    """1.50: `report --auto` / `--doc FILE.md`. --out with .html / .pdf / .docx: ONE report of all the files (several
    runs are compared in it); --out a folder: one report per file. Exit 1 when a file cannot be read or a report
    fails; what a written report could not fill is listed on stderr (and said in its place in the report)."""
    import contextlib
    from app import autoreport, checks
    from app.batch import _target
    from app.store import Store
    from svcore.summary import folder_files
    files = folder_files(a.files)
    if getattr(a, "thresholds", None):
        from app import thresholds
        from svcore import thresholds as lm
        try:
            lm.load(a.thresholds)
        except lm.ThresholdsError as e:
            print(f"error: {e}", file=sys.stderr)
            return 1
        thresholds.EXPLICIT = a.thresholds
    if getattr(a, "names", None):                       # REV-S3: one names file for every recording of the call
        from app import names as app_names
        from svcore import names as nm
        try:
            nm.load(a.names)
        except nm.NamesError as e:
            print(f"error: {e}", file=sys.stderr)
            return 1
        app_names.EXPLICIT = a.names
    doc = getattr(a, "doc_text", None)
    if a.doc:
        try:
            with open(a.doc, encoding="utf-8-sig") as f:
                doc = f.read()
        except OSError as e:
            print(f"error: {a.doc} cannot be read ({e}).", file=sys.stderr)
            return 1
    if a.lang is None:                    # finding 25: a Hebrew text's parts in Hebrew without being told
        a.lang = doc_lang(a.doc, doc)
    ext = os.path.splitext(a.out)[1].lower()
    one = ext in autoreport.FORMATS.values()
    fmt = a.format or ({v: k for k, v in autoreport.FORMATS.items()}[ext] if one else "html")
    results: list = []
    taken: set = set()

    def make(paths, target):
        store = Store()
        res = {"files": list(paths)}
        try:
            rids = []
            with contextlib.redirect_stdout(sys.stderr):      # the readers print progress
                for p in paths:
                    try:
                        rids.append(store.open_file(os.path.abspath(p)).id)
                    except Exception as ex:
                        if len(paths) == 1:
                            raise
                        # a README or a notes file beside the recordings (a folder, a wildcard): the report is of the rest
                        res.setdefault("skipped", []).append(p)
                        print(f"skip {p}: {str(ex) or ex.__class__.__name__}", file=sys.stderr)
            if not rids and not sweeps:
                raise ValueError("none of the files could be read as a recording")
            if getattr(a, "group", "auto") == "auto" and len(rids) >= 2:    # RG4: files that are one recording, joined
                found = store.group_suggestions()["groups"]
                store.set_groups([{"id": "g%d" % k, "name": g["name"], "members": g["ids"]} for k, g in enumerate(found)])
                for k, g in enumerate(found):
                    if "g%d" % k in store.runs:
                        print(f"joined into one recording \"{g['name']}\": " + ", ".join(store.get(i).name for i in g["ids"]), file=sys.stderr)
                rids = store.collapse_groups(rids)
            store.shapes.update(_kept_shapes(checks, paths, getattr(a, "doc_shapes", None)))     # a like() in the text finds them
            res.update(autoreport.make(store, rids, target, fmt, a.lang, a.theme, a.title, doc, "runs" if a.runs else "auto", a.deck, sweeps,
                                       getattr(a, "profile", None) or "", getattr(a, "against", None) or ""))
            print(f"{target}: {len(rids)} file{'s' if len(rids) != 1 else ''}, {res['parts']} parts", file=sys.stderr)
            for pr in res["problems"]:
                print(f"  not filled - {pr}", file=sys.stderr)
        except Exception as ex:                              # one bad file must not stop the others
            res["error"] = str(ex) or ex.__class__.__name__
            print(f"skip {', '.join(paths)}: {res['error']}", file=sys.stderr)
        results.append(res)

    sweeps = [os.path.abspath(s) for s in (getattr(a, "sweep", None) or [])]
    for s in sweeps:
        if not os.path.exists(s):
            print(f"error: {s} - no such results table.", file=sys.stderr)
            return 1
    if sweeps and not one:
        print("error: --sweep makes one report - give --out a file (.html, .pdf, .docx, .pptx).", file=sys.stderr)
        return 1
    if not files and not sweeps:
        print("error: no recording was given.", file=sys.stderr)
        return 1
    if one:
        make(files, a.out)
    elif getattr(a, "doc_slots", 0) > 1:                     # a template's written report of several runs: one report
        os.makedirs(a.out, exist_ok=True)
        make(files, _target(a.out, a.doc_name, autoreport.FORMATS.get(fmt, ".html"), taken))
    else:
        os.makedirs(a.out, exist_ok=True)
        for unit in _report_units(files, getattr(a, "group", "auto")):     # RG4: a joined recording is one report
            make(unit, _target(a.out, unit[0] if len(unit) == 1 else _group_target(unit), autoreport.FORMATS.get(fmt, ".html"), taken))
    made = [r for r in results if r.get("report")]
    bad = _check_reports(made, a)
    if a.json:
        print(json.dumps(results, ensure_ascii=False))
    else:
        print(f"{len(made)} of {len(results)} reports" + ("" if one else f" in {a.out}") + (f"; {len(results) - len(made)} failed (see above)" if len(made) < len(results) else ""))
        for r in made:
            if r.get("check"):
                print(f"{r['report']}:\n{_say_check(r['check'])}")
    return 0 if made and len(made) == len(results) and not bad else 1


def _check_reports(made: list, a) -> int:
    """AG9: --check - each HTML report drawn by a headless browser; how many look blank or broken."""
    if not getattr(a, "check", False):
        return 0
    for r in made:
        r["check"] = check_page(r["report"])
    return sum(1 for r in made if not r["check"]["ok"])


def cmd_why(a) -> int:
    """1.50: a results table (one row per run - `summarize` makes one from a folder of recordings) asked why a
    column is different in some rows: which other columns set those rows apart (svcore/apart.py, as [[sweep why]]).
    Markdown on the screen, or --out .md / .html / .pdf / .docx. Exit 2 when the table or the column cannot be read."""
    from app.reportparts_base import Part, PartError
    from app.reportparts_runs import table_why
    from svcore import sweep
    try:
        df = sweep.read_any(a.table)
        p = Part(None, [], {}, a.lang, True)
        res = table_why(p, df, a.result + (" " + a.rule if a.rule else ""), a.top)
    except (PartError, Exception) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    md = "\n\n".join(p.md) + "\n"
    if a.json:
        print(json.dumps({"odd": res.get("odd"), "found": res.get("found"), "follows": res.get("follows", [])}, ensure_ascii=False, default=str))
    elif not a.out or a.out.lower().endswith(".md"):
        if a.out:
            with open(a.out, "w", encoding="utf-8") as f:
                f.write(md)
        else:
            print(md)
    else:
        from app import autoreport
        from app.store import Store
        title = a.title or f"{os.path.basename(a.table)} - {a.result}"
        autoreport.make(Store(), [], a.out, None, a.lang, "light", None, f"# {title}\n\n{md}")
    if a.out:
        print(a.out, file=sys.stderr)
    return 0


def cmd_templates(a) -> int:
    from app.batch import all_templates
    rows = [{"id": t.get("id"), "name": t.get("name"), "builtin": bool(t.get("builtin")),
             "auto": bool(t.get("generator"))} for t in all_templates()]
    if a.json:
        print(json.dumps(rows, ensure_ascii=False))
    else:
        for r in rows:
            print(f"  {r['name']}  [{r['id']}]" + ("  (made from the files in the app: not for reports)" if r["auto"] else ""))
    return 0


def cmd_check(a) -> int:
    """T57: limits as pass / fail, one line per check, an exit code for CI and optional JUnit XML."""
    from app.checks import ChecksError, checks_file_for, load_checks, run_checks, template_checks
    from svcore.summary import folder_files
    # M4 (lecturer's review): a folder is its recordings, as summarize / report read it (Windows' cmd has no wildcards)
    files = folder_files(a.files)
    if a.checks and a.template:
        print("error: give --checks FILE.json or --template NAME, not both.", file=sys.stderr)
        return 2
    try:
        fixed = load_checks(a.checks) if a.checks else None
        results = []
        for f in files:
            if a.auto and fixed is None and not a.template:
                # the automatic check alone: what the app's Checks finds by itself, with no checks file written
                results.append({"file": f, "results": _auto_results(f, a.strict)})
                continue
            if fixed is None and not a.template:
                # CC15: neither given - each recording's own checks file, as the app's Checks reads it
                # (<name>.checks.json beside it, else checks.json in its folder)
                own = checks_file_for(f)
                if not own:
                    msg = f"no checks file for {os.path.basename(f)} (<name>.checks.json beside it or checks.json in its folder; or give --checks)"
                    results.append({"file": f, "error": msg, "results": [{"name": "(checks file)", "status": "error", "message": msg}]})
                    continue
                r = run_checks(f, load_checks(own))
                if not any(x["status"] in ("pass", "fail") or x.get("kind") == "places" for x in r["results"]):
                    # C1: as the app's Checks reads it - a file that judges nothing here was made for other recordings
                    msg = (f"{os.path.basename(own)} judges nothing in {os.path.basename(f)} (made for other recordings: "
                           f"none of its checks could be made here) - give --checks, or keep <name>.checks.json beside it")
                    results.append({"file": f, "error": msg, "results": [{"name": "(checks file)", "status": "error", "message": msg}]})
                else:
                    results.append(r)
                continue
            elif fixed is None:
                try:
                    checks = template_checks(a.template, f)
                except ChecksError:
                    raise
                except Exception as e:              # the file itself: report it as an error, go on
                    msg = str(e) or e.__class__.__name__
                    results.append({"file": f, "error": msg, "results": [{"name": "(open the file)", "status": "error", "message": msg}]})
                    continue
            else:
                checks = fixed
            r = run_checks(f, checks)
            if a.auto:                              # the checks file's verdicts, then what the app found by itself
                r = {**r, "results": list(r["results"]) + _auto_results(f, a.strict)}
            results.append(r)
    except ChecksError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if a.grades:
        write_grades(results, a.grades, a.pattern or "")
    count = _print_results(results, a)
    if a.grades and not a.json:
        print(f"Grade sheet: {a.grades}")
    return 2 if count["error"] else 1 if count["fail"] else 0


def write_grades(results, out: str, pattern: str = "") -> None:
    """M1 (lecturer's review): a grade sheet - a row per recording (a student), the fields of its name by --pattern
    (kept as text where they have a leading zero), each requirement's measured value and its verdict, how many it
    meets of those judged and that as a score in %. A CSV with a UTF-8 BOM, so Excel and Moodle read the Hebrew."""
    import csv
    from svcore.summary import params_from_name
    names: list = []
    for f in results:
        for r in f["results"]:
            if r["name"] not in names and r["name"] != "(time alignment)":
                names.append(r["name"])
    fields = [n.strip() for n in re.findall(r"\{([^}]+)\}", pattern)]
    head = ["recording"] + fields + [h for n in names for h in (n, f"{n}: verdict")] + ["met", "of", "score %"]
    with open(out, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(head)
        for f in results:
            by = {r["name"]: r for r in f["results"]}
            judged = [r for r in f["results"] if r["status"] in ("pass", "fail")]
            met = sum(r["status"] == "pass" for r in judged)
            got = params_from_name(pattern, f["file"]) if pattern else {}
            row = [os.path.basename(f["file"])] + [_cell(got.get(k, "")) for k in fields]
            for n in names:
                r = by.get(n)
                row += [_cell(r.get("value")) if r else "", r["status"] if r else ""]
            row += [met, len(judged), round(100.0 * met / len(judged), 1) if judged else ""]
            w.writerow(row)


def _cell(v) -> str:
    if v is None:
        return ""
    if isinstance(v, float):
        return f"{v:.6g}"
    return str(v)


def cmd_history(a) -> int:
    """OR-N5: the history of a kind of recording (the same signals) - every recording the app or `check --auto` checked,
    its problems and warnings, and when each finding of the file named began; --good marks it a good run (OR-N3)."""
    from app import history as ah
    from app.store import LoadError, Store
    from svcore import history as hi
    store = Store()
    try:
        rid = store.open_file(os.path.abspath(a.file)).id
    except (LoadError, OSError) as e:
        print(f"error: cannot open {a.file}: {e}", file=sys.stderr)
        return 2
    h = ah.since_last(store, rid)
    if a.good is not None:
        hi.mark_good(os.path.abspath(a.file), a.good, ah.table_path())
        h = ah.since_last(store, rid)
    if a.json:
        print(json.dumps(h, indent=2, default=str))
        return 0
    print(f"{len(h['rows'])} recordings of this kind (the same signals) in {ah.table_path()}:")
    for r in h["rows"]:
        print(f"  {'*' if os.path.abspath(a.file) == r['path'] else ' '} {r['name']:30} problems {r['errors'] or 0:3}  warnings {r['warnings'] or 0:3}"
              + ("  good" if r["good"] else ""))
    for b in h["began"]:
        print(f"  {b['finding']}: since {b['since']} ({b['runs']} recordings)")
    if h["previous"]:
        ch = ", ".join(f"{c['signal']} {'+' if c['delta'] > 0 else ''}{c['delta']:.3g}" for c in h["changes"]) or "no signal moved beyond its spread"
        print(f"against {h['previous']['name']}: {ch}; {len(h['newFindings'])} new findings")
    return 0


def _auto_results(path: str, strict: bool) -> list:
    """`check --auto`: the automatic check of one recording (the app's Checks ▸ Found by the app - a flight log's
    health, any file's holes / oscillations / commanded-measured pairs, your profiles) as check results: a problem
    fails; a warning passes with its sentence, or fails with --strict. The same findings, thresholds and words as
    the app (app/reportparts_health.checked)."""
    from app.reportparts_health import checked, sentence
    from app.store import LoadError, Store
    from svcore.history import known_as
    try:
        store = Store()
        found = checked(store, store.open_file(path).id)["findings"]
    except (LoadError, OSError) as e:
        return [{"name": "(open the file)", "status": "error", "message": str(e) or e.__class__.__name__}]
    out = []
    for f in found:
        said = sentence(f, "en")
        if f.get("code") == "rule":                  # a rule of the user's own check profile: declared - it can fail
            status = "fail" if f["level"] == "error" or (strict and f["level"] == "warning") else "pass"
        elif f["level"] == "ok":                     # fine by the app's own thresholds: said, not a verdict
            status = "pass" if strict else "noted"
        else:                                        # TM8 (spec ★ A2): the app's own thresholds - an observation, never a
            status = "fail" if strict else "observation"   # Fail, unless --strict declares them as the criteria
        # the name a script or a CI filter knows it by; a code that got truer since is said beside it
        out.append({"name": "auto: %s" % known_as(f["code"]), "status": status, **({"code": f["code"]} if known_as(f["code"]) != f["code"] else {}),
                    **({"basis": "the app's automatic-check thresholds, declared as criteria by --strict"} if strict and f.get("code") != "rule" else {}), "signal": (f.get("signals") or [None])[0], "first": f.get("t"),
                    "level": f["level"], "message": ("%s - " % ("worth knowing" if f.get("calm") else f["level"]) if status == "observation" else "") + said})
    return out or [{"name": "auto", "status": "pass" if strict else "noted", "message": "nothing found by the automatic check"}]


def _print_results(results, a) -> dict:
    rs = [r for f in results for r in f["results"]]
    count: Dict[str, Any] = {k: sum(r["status"] == k for r in rs) for k in ("pass", "fail", "error", "skipped", "info", "waived", "observation")}
    count["info"] -= sum(r["name"] == "(time alignment)" and r["status"] == "info" for r in rs)   # not a signal
    # TM8 (spec ★ A1): the report's vocabulary - a check that could not be made (error) or found nothing to judge
    # (skipped) is "not evaluated"; the verdict is the worst of the declared checks
    count["not_evaluated"] = count["error"] + count["skipped"]
    count["verdict"] = ("fail" if count["fail"] else "not_evaluated" if count["not_evaluated"] else
                        "pass" if count["pass"] else "findings_only")
    if a.junit:
        from app.checks import junit_xml
        with open(a.junit, "w", encoding="utf-8") as fh:
            fh.write(junit_xml(results))
    if a.json:
        print(json.dumps({"files": results, "count": count}, ensure_ascii=False))
        return count
    mark = {"pass": "PASS", "fail": "FAIL", "error": "NOT EVALUATED", "skipped": "NOT EVALUATED", "info": "",
            "waived": "WAIVED", "observation": "OBSERVATION", "noted": "ok (observed)"}
    top = getattr(a, "top", None)
    for f in results:
        print(f["file"] + (f"  vs  {f['golden']}" if f.get("golden") else ""))
        always = [r for r in f["results"] if r["name"] == "(time alignment)"]        # C13: the shift is always said
        rest = [r for r in f["results"] if r["name"] != "(time alignment)"]
        shown = rest if not top else [r for r in rest if r["status"] in ("fail", "error")] or rest[:top]
        for r in always + (shown[:top] if top else shown):
            print(f"  {mark[r['status']]:5} {r['name']}" + (f"  - {r['message']}" if r.get("message") else ""))
        if top and len(rest) > len(shown[:top]):
            print(f"  ... {len(rest) - len(shown[:top])} more (--top 0 shows all)")
    if any(r.get("basis") for r in rs):          # spec ★ A2: what --strict judges by is said - the user declared it
        print("Judged with --strict: the app's own automatic-check thresholds (Settings, or a thresholds file beside the "
              "recording) are declared as the criteria - not a requirement of the recording.")
    word = {"fail": "FAIL", "not_evaluated": "NOT EVALUATED", "pass": "PASS", "findings_only": "no declared checks - observations only"}
    said = "" if count["verdict"] == "findings_only" else f" {count['pass']} passed, {count['fail']} failed, {count['not_evaluated']} not evaluated"
    print(f"{word[count['verdict']]}:{said}"
          + (f" ({count['error']} could not be made)" if count["error"] else "")
          + (f", {count['waived']} waived" if count["waived"] else "")
          + (f", {count['info']} without a tolerance" if count["info"] else "")
          + (f"{';' if said else ''} {count['observation']} observations (never a failure; --strict judges them)" if count["observation"] else "")
          + (f"; JUnit XML: {a.junit}" if a.junit else ""))
    return count


def cmd_compare(a) -> int:
    """T58: each file against a golden run - the signals that differ most first."""
    import glob
    from app.checks import ChecksError, load_tolerances, run_compare
    files = [f for pat in a.files for f in (sorted(glob.glob(pat)) or [pat])]
    try:
        tol = load_tolerances(a.tolerances, a.tol_abs, a.tol_pct, a.allow_outside, a.tol_time, a.tol_range)
    except ChecksError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    names = [s.strip() for s in a.signals.split(",") if s.strip()] if a.signals else None
    if a.golden_part is not None and a.time_part is not None:
        store_mod.CALL["from_zero"] = True          # parts are compared from their own starts
    golden = {"time_part": a.golden_part}           # (the golden file is whole unless a part of it is asked)
    results = [run_compare(a.golden, f, tol, names, a.align, a.align_on, golden_settings=golden) for f in files]
    count = _print_results(results, a)
    return 2 if count["error"] else 1 if count["fail"] else 0


def _investigation(fn, a) -> int:
    rc, doc, lines = fn(a)
    print(json.dumps(doc, ensure_ascii=False) if a.json else "\n".join(lines))
    return rc


def cmd_parted(a) -> int:
    """IV8: where two runs parted - the app's Where they parted on two files (exit 3: nothing parted)."""
    from . import investigation
    return _investigation(investigation.parted, a)


def cmd_changed(a) -> int:
    """IV8: what changed between two moments - the app's What changed on one file (exit 3: nothing changed)."""
    from . import investigation
    return _investigation(investigation.changed, a)


def cmd_readers(a) -> int:
    """T60: the user's own file readers (the readers folder), or write the example reader."""
    from app import userreaders
    if a.example:
        print(userreaders.write_example())
        return 0
    if a.example_icd is not None:
        print(userreaders.write_example_icd()["layout"])
        if a.example_icd:                            # and a recording to open with it
            from svcore.icd import write_example_recording
            write_example_recording(a.example_icd)
            print(a.example_icd)
        return 0
    info = userreaders.listing()
    if a.json:
        print(json.dumps(info, ensure_ascii=False))
        return 0
    print(f"Readers folder: {info['folder']}")
    for r in info["readers"]:
        print(f"  {r['name']}  ({', '.join(r['extensions'])})  [{r['file']}]" + ("  binary layout" if r.get("kind") == "icd" else ""))
    for e in info["errors"]:
        print(f"  not loaded: {e['error']}")
    if not info["readers"] and not info["errors"]:
        print("  none yet - `readers --example` writes one to start from")
    return 1 if info["errors"] else 0


def _fmt(v: float) -> str:
    return "-" if not np.isfinite(v) else f"{v:.10g}"


def _g(v) -> str:
    """A number for people (7 digits): the JSON keeps every digit."""
    return "-" if v is None or not np.isfinite(v) else f"{v:.7g}"


def cmd_validate(a) -> int:
    """A4: the numerical validation cases (svcore/validation.py) on this installation: each one's
    expected value, what this build computes, and the tolerance. Exit code 0 = all within tolerance."""
    from svcore.validation import run_all
    rows = run_all()
    failed = [r for r in rows if not r["ok"]]
    if a.json:
        print(json.dumps(rows, ensure_ascii=False, default=float))
    else:
        for r in rows:
            unit = f" {r['unit']}" if r["unit"] else ""
            print(f"  {'PASS' if r['ok'] else 'FAIL'}  {r['id']}  {r['title']}")
            print(f"        expected {_fmt(r['expected'])}{unit}, measured {_fmt(r['measured'])}{unit}, "
                  f"error {_fmt(r['error'])} (tolerance {_fmt(r['tol'])})  - {r['reference']}")
        print(f"{len(rows) - len(failed)} passed, {len(failed)} failed")
    if a.junit:
        from app.checks import junit_xml
        res = [{"name": f"{r['id']} {r['title']}",
                "status": "pass" if r["ok"] else "fail",
                "message": f"expected {_fmt(r['expected'])}, measured {_fmt(r['measured'])}, tolerance {_fmt(r['tol'])}"}
               for r in rows]
        with open(a.junit, "w", encoding="utf-8") as fh:
            fh.write(junit_xml([{"file": "validation", "results": res}]))
    return 1 if failed else 0


def cmd_cache(a) -> int:
    """What the app keeps on disk for speed, and clearing it (also: Settings > Disk space used).
    Run it with the app closed: an entry an open file reads from is skipped by the app, not here."""
    from svcore import csv_loader
    from app.common import UPLOAD_DIR
    from app.tiles import CACHE as TILES

    def size(path):
        return sum(os.path.getsize(os.path.join(d, f)) for d, _s, fs in os.walk(path) for f in fs
                   if os.path.isfile(os.path.join(d, f)))

    kinds = {"cache": csv_loader.CACHE_DIR, "uploads": UPLOAD_DIR, "tiles": TILES}
    what = list(kinds) if a.clear == ["all"] else (a.clear or [])
    for w in what:
        if w not in kinds:
            print(f"Unknown: {w} (cache, uploads, tiles or all)", file=sys.stderr)
            return 2
        before = size(kinds[w])
        shutil.rmtree(kinds[w], ignore_errors=True)
        print(f"cleared {w}: {before / 1048576:.1f} MB")
    for k, path in kinds.items():
        print(f"{k:8s} {size(path) / 1048576:10.1f} MB  {path}")
    return 0


def cmd_summarize(a) -> int:
    """M1/M2: one row per recording - the measures (a JSON list, as the Runs matrix saves them) and the name
    pattern's parameters - one file at a time (svcore/summary.py): memory stays one file's."""
    import csv
    from svcore import summary
    measures, kept = summary.read_measures(a.measures)
    pattern = a.pattern if a.pattern is not None else kept
    files = summary.folder_files(a.files)

    def open_file(path):
        rec = load(path)
        return rec._store, rec._id
    from app.checks import verdict_columns             # CC13: each run's requirements (its checks file), a column each
    from app import pyops                              # 1.40: Python measures - the app's operations folder, in its worker
    cols, rows, skipped = summary.summarize_files(files, measures, pattern, open_file, pyop=pyops.measure,
                                                  progress=lambda f, name: print(f"[{round(f * len(files)) + 1}/{len(files)}] {name}", file=sys.stderr),
                                                  more=verdict_columns)
    with open(a.out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in rows:
            w.writerow(["" if v is None else v for v in r])
    for s in skipped:
        print(f"skipped {s}", file=sys.stderr)
    print(f"{a.out}: {len(rows)} runs, {max(0, len(cols) - 1)} columns")
    return 0 if rows else 1


_COND = re.compile(r"^\s*(.+?)\s*(>=|<=|==|!=|>|<)\s*(.+?)\s*(?:@\s*([0-9.]+)\s*%)?\s*$")


def read_sweep_tables(paths: list):
    """SF-1: one results table, or several as one - each row with the table it came from in `_source` (a column to compare,
    never a scenario: no set runs in every file)."""
    from svcore import sweep
    if len(paths) == 1:
        return sweep.read_any(paths[0])
    names = [os.path.basename(p.rstrip("/\\")) for p in paths]
    if len(set(names)) < len(names):                       # the same file name in two folders: told apart by the path
        names = list(paths)
    if len(set(names)) < len(names):
        raise ValueError("The same table is given twice.")
    return sweep.combine([sweep.read_any(p) for p in paths], names, source=sweep.SOURCE)


def sweep_roles(a, df) -> tuple:
    """The columns' roles and where they came from: the study that keeps the table (found beside it), else the guess."""
    from svcore import sweep
    from svcore.sweep.from_study import roles_from_study
    cols = sweep.describe(df)
    paths = [a.table] if isinstance(a.table, str) else a.table
    found = roles_from_study(paths[0], df, cols) if len(paths) == 1 else None
    if found:
        return found["roles"], found["study"]
    return {c["name"]: c["role"] for c in cols}, ""


def set_roles(roles: dict, given: list, known: list) -> None:
    """--role COLUMN=ROLE over the roles: a column or a role that does not exist is an error, never passed over."""
    from svcore import sweep
    words = {"scenario": "hold", "parameter": "param", "option": "param"}
    for r in given or []:
        if "=" not in r:
            raise ValueError(f"--role '{r}': write COLUMN=ROLE (param, hold, output, id, ignore, mc_seed)")
        c, v = (x.strip() for x in r.rsplit("=", 1))
        if c not in known:
            raise ValueError(f"--role '{r}': the table has no column '{c}' (its columns: {', '.join(known)})")
        v = words.get(v, v)
        if v not in sweep.ROLES:
            raise ValueError(f"--role '{r}': no role '{v}' (param, hold, output, id, ignore, mc_seed)")
        roles[c] = v


def sweep_question(a, df) -> dict:
    """SX10: the question of `sweep` - a JSON question or a study saved by the app, then the flags on top of it:
    --role, --derive (a new column from a formula, SX4), --goal / --judge (how a set is judged, SX5), --condition,
    --where (keep only the runs where), --options (the design choices, SX3)."""
    import json as _json
    from svcore import sweep
    q: dict = {}
    if a.question:
        with open(a.question, encoding="utf-8") as f:
            q = sweep.question_of_study(_json.load(f))     # a study saved by the app (.svsweep), or a question
    for d in a.derive or []:
        if "=" not in d:
            raise ValueError(f"--derive '{d}': write NAME=FORMULA, e.g. roll_rad=deg2rad(roll_deg)")
        n, e = (x.strip() for x in d.split("=", 1))
        q["derived"] = [x for x in q.get("derived") or [] if x.get("name") != n] + [{"name": n, "kind": "row", "expr": e}]
    roles, a.roles_study = sweep_roles(a, df)
    if q.get("roles"):
        roles.update(q["roles"])
        a.roles_study = ""
    set_roles(roles, a.role, [str(c) for c in df.columns] + [x["name"] for x in q.get("derived") or []])
    q["roles"] = roles
    if "param" not in roles.values() and not a.options:
        raise ValueError("No column was recognised as a parameter. Name what is chosen with --role COLUMN=param "
                         f"(the columns: {', '.join(str(c) for c in df.columns)}).")
    if getattr(a, "mc_statistic", None):                 # MC: the samples of a set in one scenario judged together
        q["monteCarlo"] = {**(q.get("monteCarlo") or {}), "statistic": a.mc_statistic}
    if a.goal:
        col, _, sense = a.goal.partition(":")
        q["goal"] = {**(q.get("goal") or {}), "column": col.strip(), "direction": "max" if sense.strip() == "max" else "min"}
    if a.judge:
        if not (q.get("goal") or {}).get("column"):
            raise ValueError("--judge judges the goal: give it (--goal COLUMN[:min|max]) or a question that has one.")
        q["goal"]["judge"] = a.judge
    for c in a.condition or []:
        m = _COND.match(c)
        if not m:
            raise ValueError(f"--condition '{c}': write COLUMN OP VALUE (>= <= > < == !=), e.g. \"overshoot_pct <= 15\" "
                             "or \"overshoot_pct <= 15 @ 80%\" (in at least 80 % of the scenario combinations)")
        col, op, v, pct = m.groups()
        cond = {"column": col, "op": op, "value": _num_or_text(v.strip("'\"")), "mode": "share" if pct else "all"}
        if pct:
            cond["pct"] = float(pct)
        q["conditions"] = list(q.get("conditions") or []) + [cond]
    if a.where:
        q["rowFilter"] = a.where
    return q


def _sweep_options(a, df, q: dict) -> dict:
    """The design choices: the question's own tree, a JSON file, or recognised in the table (auto)."""
    import json as _json
    from svcore.sweep.options import recognise, tree_columns
    if a.options == "auto":
        roles = q["roles"]
        cols = [c for c in df.columns if roles.get(c) in ("param", "hold", "ignore")]
        tree = q.get("options") or recognise(df, None, cols)
        if tree is None:
            raise ValueError("No design choices found in the table: no column is empty exactly where another has "
                             "certain values. Give the tree in a JSON file: --options tree.json")
    else:
        with open(a.options, encoding="utf-8") as f:
            tree = _json.load(f)
    opts, owned = tree_columns(tree)
    for c in opts | owned:                       # an option column and its own parameters are parameters
        q["roles"][c] = "param"
    q["options"] = tree
    return tree


def _measured(p, i: int) -> dict:
    """{"measured_at": ...} of a set that did not run in every scenario: its number is of those only, never beside another's."""
    from svcore.sweep.evaluate import is_ready, measured_at
    return {"measured_at": measured_at(p, i)} if is_ready(p) and p.holds and p.covered[i] < p.n_combos else {}


def _best_said(b: dict) -> str:
    """"Kp=0.4, goal=8.2 (measured at wind 5)"."""
    at = "; ".join(", ".join(f"{k} {v}" for k, v in x.items()) for x in b.get("measured_at") or [])
    return ", ".join(f"{k}={v}" for k, v in b.items() if k != "measured_at") + (f" (measured at {at})" if at else "")


def _sweep_groups(a, d: dict, p) -> list:
    """SX7: each group's sets beside All's - how many, how many hold, its best, each output's min / mean / max."""
    import numpy as _np
    import pandas as _pd
    from svcore.sweep.derived import row_formula
    params, outputs = list(p.params), list(p.outputs)
    cols = [c for c in params + outputs if c in d]
    frame = _pd.DataFrame({c: d[c] for c in cols})
    goal = _np.asarray(d["#goal"], float) if "#goal" in d else None
    holds = _np.asarray(d["#holds"]) == 1
    rank = _np.asarray(d["#rank"], float)
    out = []
    for g in [f"All={'True'}"] + list(a.group or []):
        if "=" not in g:
            raise ValueError(f"--group '{g}': write NAME=FORMULA over the parameters and outputs, e.g. fast=\"kp_roll > 2\"")
        name, expr = (x.strip() for x in g.split("=", 1))
        m = _np.ones(len(frame), bool) if expr == "True" else _np.asarray(row_formula(frame, expr)) == 1
        idx = [int(i) for i in _np.flatnonzero(m)]
        ranked = [i for i in idx if _np.isfinite(rank[i])]
        best = min(ranked, key=lambda i: rank[i]) if ranked else None
        stats = {}
        for c in outputs:
            v = _np.asarray(d[c], float)[m] if c in d else _np.array([])
            v = v[_np.isfinite(v)]
            if len(v):
                stats[c] = {"min": float(v.min()), "mean": float(v.mean()), "max": float(v.max())}
        out.append({"name": name if g != "All=True" else "All", "where": None if expr == "True" else expr,
                    "sets": len(idx), "holding": int(holds[m].sum()),
                    "best": None if best is None else {**{p: _py_value(d[p][best]) for p in params},
                                                       **({"goal": float(goal[best])} if goal is not None else {}), **_measured(p, best)},
                    "outputs": stats})
    return out


def _py_value(v):
    v = v.item() if hasattr(v, "item") else v
    return None if isinstance(v, float) and v != v else v


def _sweep_by_table(df, p, ans) -> list:
    """Several tables as one: each table's own sets - how many, how many hold, its best."""
    import numpy as _np
    from svcore import sweep
    src = df.attrs.get("source") or sweep.SOURCE
    d = ans["data"]
    if src not in p.params:
        return []
    of = [str(p.df[src].iloc[r]) for r in p.first_row]
    rank, holds = _np.asarray(d["#rank"], float), _np.asarray(d["#holds"]) == 1
    out = []
    for name in dict.fromkeys(df[src].astype(str)):
        idx = [i for i, x in enumerate(of) if x == name]
        ranked = [i for i in idx if _np.isfinite(rank[i])]
        b = min(ranked, key=lambda i: rank[i]) if ranked else None
        out.append({"table": name, "sets": len(idx), "holding": int(holds[idx].sum()) if idx else 0,
                    "best": None if b is None else {**{c: _py_value(d[c][b]) for c in p.params if c != src},
                                                    **({"goal": float(d["#goal"][b])} if "#goal" in d else {}), **_measured(p, b)}})
    return out


def _sweep_count(n: dict, scenarios: bool, limits: bool) -> str:
    """The count, in words the answer supports: "in all N combinations" only where there are scenarios."""
    miss = n["sets"] - n["complete"]
    if not scenarios:
        return f"{n['holding']} of {n['sets']} combinations " + ("meet every limit" if limits else "ran (no limit is set)")
    if n.get("where"):
        return f"{n['holding']} of {n['sets']} combinations meet the limits where they were measured ({miss} were not measured in all {n['combos']} scenarios)"
    return (f"{n['holding']} of {n['sets']} combinations meet the limits in all {n['combos']} scenarios "
            f"({miss} miss a scenario)")


def _sweep_part(m: dict) -> str:
    """C4: what can be said when sets missed scenarios - each scenario's own count and best."""
    names, holds = " + ".join(m["params"]), " + ".join(m["holds"])
    lines = [f"{m['missed']} of {m['sets']} {names} were not measured at every {holds}; {m['holding']} of {m['sets']} meet the limits where they were measured"]
    for x in m["each"]:
        at = ", ".join(f"{k} {v}" for k, v in x["at"].items())
        b = x["best"]
        lines.append(f"  at {at}: {x['holding']} of {x['sets']} meet the limits" + (
            f"; best {m['goal']} {b['goal']} (" + ", ".join(f"{k}={v}" for k, v in b["params"].items()) + ")" if b else ""))
    return "\n".join(lines)


def cmd_sweep(a) -> int:
    """A run envelope's results table (or several, compared) against a question: how many parameter sets hold in every
    must-hold-across combination, the best of them. Exit 0 when at least --min-holding hold, 1 when
    fewer, 2 when the table or the question cannot be read."""
    import json as _json
    import numpy as _np
    from svcore import sweep
    tree_ans = None
    try:
        df = read_sweep_tables(a.table)
        q = sweep_question(a, df)
        if a.options:
            _sweep_options(a, df, q)
        # a study's kept table: the rows its loop, Next runs and report count (A1)
        from svcore import counted
        paths = a.table if isinstance(a.table, list) else [a.table]
        own = paths[0] if len(paths) == 1 and os.path.isfile(paths[0]) else ""
        c = counted.of_table(own) if own else None
        if c is not None:
            q["counting"] = c
        p = sweep.prepare(df, q)
        ans = sweep.answer(p, q)
        if a.options:
            from svcore.sweep.options import answer_tree
            tree_ans = answer_tree(df, q, None, a.top)
        d, n = ans["data"], ans["counts"]
        by_table = _sweep_by_table(df, p, ans)
        from svcore.sweep.missed import missed
        from svcore.sweep.shape import left_of
        # C4: a ready table where not every set ran in every scenario (a study's own table is judged strictly)
        part = None if a.roles_study else missed(p, q, d["#holds"] == 1, df.attrs.get("source") or sweep.SOURCE)
        if part and by_table and part.get("by_table"):
            for t, m in zip(by_table, part["by_table"]):
                t["holding_where_run"] = m["holding"]
        from svcore.sweep.conclusion import conclusion, lines_of
        whose = (counted.study_and_table(own) if own else None) or (None, None)
        told = conclusion(p, ans, q, *whose)
        if a.page:                                  # J16: the one-page summary, by the app's own maker
            from app import boss_file
            from svcore.sweep import boss_page
            file = boss_page.stem(os.path.basename(paths[0])) if len(paths) == 1 else " + ".join(boss_page.stem(os.path.basename(x)) for x in paths)
            boss_file.write(boss_page.page(p, ans, q, told, boss_file.words(a.lang), a.lang, whose[0], whose[1], title=boss_page.called(whose[0], file, p, q)), os.path.abspath(a.page))
        left = left_of(p, d)
        groups = _sweep_groups(a, d, p) if a.group else None
    except Exception as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    order = [i for i in _np.argsort(d["#rank"]) if _np.isfinite(d["#rank"][i])] or list(_np.where(d["#holds"] == 1)[0])
    best = [{**{c: _py_value(d[c][i]) for c in p.params},
             **({"goal": float(d["#goal"][i])} if "#goal" in d else {}), **_measured(p, i)} for i in order[: a.top]]
    if a.export:                                  # every set: its parameters, outputs, verdict, goal, rank, groups
        import pandas as _pd
        from svcore.sweep.derived import row_formula
        cols = [c for c in list(p.params) + list(p.outputs) + ["#holds", "#goal", "#rank"] if c in d]
        t = _pd.DataFrame({c: d[c] for c in cols})
        for g in a.group or []:
            name, expr = (x.strip() for x in g.split("=", 1))
            t[f"group:{name}"] = _np.asarray(row_formula(t, expr)) == 1
        from svcore.sweep.best_sets import file_columns
        t.columns = _pd.Index(file_columns(list(t.columns)))
        t.to_csv(a.export, index=False, encoding="utf-8-sig")
    goal = q.get("goal") or {}
    if a.json:
        out = {"counts": n, "conditions": ans["conditions"], "best": best,
               "goal": goal and {"column": goal.get("column"), "direction": goal.get("direction"),
                                 "judge": goal.get("judge") or "worst"},
               "derived": [x["name"] for x in q.get("derived") or []], "roles": dict(q["roles"]), "conclusion": told}
        out.update({k: ans[k] for k in ("computed_on", "warnings") if k in ans})        # E4: as the page says it
        if a.roles_study:
            out["roles_from"] = a.roles_study
        if by_table:
            out["by_table"] = by_table
        if left:
            out["left_out"] = left
        if part:
            out["not_every_scenario"] = part
        if tree_ans is not None:
            out["options"] = tree_ans
        if groups is not None:
            out["groups"] = groups
        if a.export:
            out["export"] = os.path.abspath(a.export)
        if a.page:
            out["page"] = os.path.abspath(a.page)
        print(_json.dumps(out, indent=2, default=str))
    else:
        if a.roles_study:
            print(f"The columns' roles are the study's: {a.roles_study}")
        print((_sweep_part(part) if part and not part["whole"] else _sweep_count(n, bool(p.holds), bool(ans["conditions"])))
              + (f"; the goal {goal['column']} judged by its {goal.get('judge') or 'worst'} case" if goal.get("column") and p.holds and not (part and not part["whole"]) else ""))
        if part and part["whole"]:
            print("  " + _sweep_part(part))
        for x in left:
            print(f"  {x['column']} was not taken into account" + (f"; the best was measured at {x['column']} {', '.join(map(str, x['at']))}" if x["at"] else ""))
        for c in [] if part and not part["whole"] else ans["conditions"]:        # "met by 0" of what no set could meet
            print(f"  {c['label']}: met by {c['met']}")
        for i, b in enumerate(best, 1):
            print(f"  {i}. " + _best_said(b))
        for line in lines_of(told):
            print("  " + line)
        for t in by_table:
            print(f"  {t['table']}: {t['sets']} combinations, {t.get('holding_where_run', t['holding'])} meet the limits" + ("; best " + _best_said(t["best"]) if t["best"] else ""))
        if tree_ans is not None:
            _print_tree(tree_ans["children"], 1)
            print(f"  best branch: {tree_ans['bestLeaf'] or ('none over all the scenarios (each was measured in some of them only)' if tree_ans['where'] else 'none meets the limits')}")
        for g in groups or []:
            print(f"  group {g['name']}: {g['sets']} combinations, {g['holding']} meet the limits" + ("; best " + _best_said(g["best"]) if g["best"] else ""))
    held = part["holding"] if part and not part["whole"] else n["holding"]
    return 0 if held >= a.min_holding else 1


def _print_tree(nodes: list, depth: int) -> None:
    for x in nodes:
        b = x.get("best") or {}
        price = x.get("price")
        print("  " * depth + f"- {x['label']}: {x.get('holding', 0)} of {x.get('sets', 0)} combinations meet the limits"
              + (f", best goal {b['goal']:.4g}" if b.get("goal") is not None else ", with no value for the goal" if x.get("holding") else ", none meets the limits")
              + "".join(f", measured at {y['column']} {', '.join(map(str, y['at']))}" for y in b.get("left") or [] if y["at"])
              + (f" (+{price:.3g} vs the best sibling)" if isinstance(price, (int, float)) and price else ""))
        if x.get("children"):
            _print_tree(x["children"], depth + 1)


def cmd_sweep_across(a) -> int:
    """TR1: the study across one column's values - the set chosen for each value, run on the others - as a report.
    The question and the column come from a study saved by the app (its *Across a column* settings) or a JSON question;
    the options here override them. Exit 0 when a set holds in every value (the robust choice exists), 1 when none
    does, 2 when the table or the question cannot be read."""
    import json as _json
    from svcore import sweep
    from svcore.sweep.transfer import ROBUST, spec_columns, transfer_spec
    try:
        df = sweep.read_any(a.table)
        q: dict = {}
        if a.question:
            with open(a.question, encoding="utf-8") as f:
                q = sweep.question_of_study(_json.load(f))
        roles, _study = sweep_roles(a, df)
        roles.update(q.get("roles") or {})
        q["roles"] = roles
        spec = dict(q.get("across") or {})
        if a.config:
            with open(a.config, encoding="utf-8") as f:
                spec.update(_json.load(f))
        if a.column:                                    # TR9: several = working assumptions
            spec["columns"] = list(a.column)
            spec["column"] = a.column[0]
        if a.pairing:
            spec["pairing"] = a.pairing
        if a.drop:
            spec["drop"] = [[_num_or_text(x.strip()) for x in d.split(",")] for d in a.drop]
        if a.order:                                     # each assumption's values, the most likely first
            spec["order"] = {**(spec.get("order") or {}), **{
                c.split("=", 1)[0].strip(): [_num_or_text(x.strip()) for x in c.split("=", 1)[1].split(",") if x.strip()]
                for c in a.order if "=" in c}}
        if a.anchors:
            spec["anchors"] = [_num_or_text(x) for x in a.anchors.split(",") if x.strip()]
        if a.top:
            spec["top"] = a.top
        if a.colour:
            spec["colour"] = a.colour
        if a.only:
            spec["include"] = {k: k in a.only.split(",") for k in sweep_transfer_parts()}
        if not spec_columns(q, spec):
            raise ValueError("Name the column to study value by value: --column (or the study's Across a column, "
                             "or its working assumptions)")
        r = transfer_spec(df, q, {**spec, "robust": not a.no_robust})
    except Exception as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if a.out:
        from app import sweep_transfer
        fmt = a.format or (os.path.splitext(a.out)[1].lstrip(".") or "html")
        try:
            fmt = "html" if fmt == "decision" else fmt   # TR16: one report - the decision page with the report in it
            path = sweep_transfer.write(r, fmt, a.out, a.lang, spec.get("include"), a.title or "",
                                        opts={**spec, "source": os.path.basename(a.table.rstrip("/\\"))})
        except Exception as e:
            print(f"error: {e}", file=sys.stderr)
            return 2
        print(path, file=sys.stderr if a.json else sys.stdout)
    robust = [c for c in r["chosen"] if c["anchor"] == ROBUST]
    if a.json:
        print(_json.dumps(r, indent=1, default=str, ensure_ascii=False))
    elif not a.out:
        from app import sweep_transfer
        print(sweep_transfer.markdown(r, a.lang, spec.get("include"), figures=False, opts=spec))
    return 0 if robust or a.no_robust else 1


def sweep_transfer_parts():
    from app.sweep_transfer import PARTS
    return PARTS


def _num_or_text(x: str):
    try:
        return float(x)
    except ValueError:
        return x.strip()


# ---- L12: map objects -----------------------------------------------------------------------------

def _clean(v):
    return None if v is None or (isinstance(v, float) and v != v) else v


def cmd_objects(a) -> int:
    rec = load(a.file, names=a.names)
    objs = rec.objects(all=a.all)
    if a.json:
        print(json.dumps({"file": rec.path, "objects": objs}, ensure_ascii=False, default=str))
        return 0
    print(f"{rec.name}: {len(objs)} object(s)")
    for o in objs:
        org = f", origin {o['origin']['via']} ({o['origin']['rule']})" if o["origin"] else ""
        why = "names file" if o["why"]["class"].get("names") else o["why"]["class"].get("known") or o["why"]["class"].get("word") or "-"
        print(f"  {o['name']}: {o['cls']} ({why}), {o['frame'].upper()}{org}, attitude {o['attitude']}"
              + ("" if o["addable"] else "  [not added by Add all]"))
    return 0


_TOL_UNITS = {"position": ("m",), "velocity": ("m/s", "mps"), "attitude": ("deg", "°")}
_TOL_COMPS = {"position": None, "velocity": None, "attitude": None}      # None: every error component of it


def _tolerances(text: str) -> dict:
    """position=2m,attitude=1deg,velocity=0.5m/s -> {quantity: limit} (the unit may be left out)."""
    out = {}
    for part in filter(None, (x.strip() for x in text.split(","))):
        if "=" not in part:
            raise ValueError(f"A tolerance is quantity=value (got {part!r})")
        q, v = (x.strip() for x in part.split("=", 1))
        if q not in _TOL_UNITS:
            raise ValueError(f"A tolerance's quantity is position, velocity or attitude (got {q!r})")
        for u in _TOL_UNITS[q]:
            if v.lower().endswith(u):
                v = v[: -len(u)]
                break
        out[q] = float(v)
    return out


def cmd_compare_objects(a) -> int:
    import signalviewer as sv
    recs = [load(f) for f in a.files]
    what = [w.strip() for w in a.what.split(",") if w.strip()]
    objs = [o.strip() for o in re.split(r",(?![^\[]*\])", a.objects) if o.strip()] if a.objects else None
    try:
        tol = _tolerances(a.tolerance) if a.tolerance else {}
        cmp = sv.compare_objects(recs if len(recs) > 1 else recs[0], reference=a.ref, objects=objs, what=what, frame=a.frame)
    except (KeyError, ValueError) as e:
        print(f"error: {e.args[0] if e.args else e}", file=sys.stderr)
        return 2
    if a.csv:
        cmp.to_csv(a.csv)
    if a.stats:
        cmp.to_csv(a.stats, "stats")
    if a.mat:
        cmp.to_mat(a.mat)
    rec0 = recs[0]
    if a.map:
        sv.map_image(rec0, path=a.map)
    if a.map_html:
        sv.map_html(rec0, path=a.map_html)
    if a.report:
        sv.report(rec0, a.report, compare=cmp)
    # pass / fail: every error component of a quantity within its tolerance (largest |error| over the run)
    results = []
    for q, lim in tol.items():
        if q in cmp.reasons:
            results.append({"name": f"{q} vs {a.ref}", "status": "error", "message": cmp.reasons[q]})
            continue
        for obj in dict.fromkeys(r["object"] for r in cmp.raw["stats"] if r["qty"] == q):      # in the order given
            rows = [r for r in cmp.raw["stats"] if r["qty"] == q and r["object"] == obj and r["max_abs"] is not None]
            worst = max(rows, key=lambda r: r["max_abs"]) if rows else None
            ok = worst is not None and worst["max_abs"] <= lim
            results.append({"name": f"{obj} {q} vs {a.ref}", "status": "pass" if ok else "fail",
                            "message": f"max |{worst['comp']}| = {worst['max_abs']:.6g} (tolerance {lim:g})" if worst else "no data"})
    if a.junit:
        from app.checks import junit_xml
        with open(a.junit, "w", encoding="utf-8") as fh:
            fh.write(junit_xml([{"file": ",".join(a.files), "results": results}]))
    stats = [{k: _clean(v) for k, v in r.items()} for r in cmp.raw["stats"]]
    if a.json:
        print(json.dumps({"reference": a.ref, "frame": a.frame, "stats": stats, "reasons": cmp.reasons, "left_out": cmp.left_out,
                          "checks": results}, ensure_ascii=False))
    else:
        print(f"against {a.ref} ({a.frame.upper()}):")
        for r in stats:
            print(f"  {r['object']:<16} {r['comp']:<20} rms {r['rms']:.6g}  max {r['max_abs']:.6g} at {r['t_max_abs']:.3f} s" if r["rms"] is not None
                  else f"  {r['object']:<16} {r['comp']:<20} no data")
        for q, why in cmp.reasons.items():
            print(f"  {q}: not compared - {why}")
        for q, outs in cmp.left_out.items():
            for x in outs:
                print(f"  {q}: {x['why']}")
        for r in results:
            print(f"  [{r['status'].upper()}] {r['name']}: {r['message']}")
    if any(r["status"] == "error" for r in results):
        return 2
    return 1 if any(r["status"] == "fail" for r in results) else 0


def cmd_compare_similar(a) -> int:
    import signalviewer as sv
    from svcore.similar import reference_of
    rec = load(a.file)
    fams = [f for f in sv.similar(rec, loose=a.loose) if not a.leaf or f["leaf"].endswith(a.leaf)]
    out = []
    frames = []
    for f in fams:
        ref = next((m for m in f["members"] if a.ref and m["seg"] == a.ref), None) or reference_of(f)
        if f["unitsDiffer"]:
            out.append({"leaf": f["leaf"], "how": f["how"], "reference": ref["name"], "stats": [], "note": "units differ - not subtracted"})
            continue
        df = sv.compare_signals(rec, [m["name"] for m in f["members"]], reference=ref["name"])
        frames.append(df)
        out.append({"leaf": f["leaf"], "how": f["how"], "reference": ref["name"], "stats": [{k: _clean(v) for k, v in s.items()} for s in df.attrs["stats"]]})
    if a.csv and frames:
        import pandas as pd
        pd.concat([d.set_index("Time") for d in frames], axis=1).reset_index().to_csv(a.csv, index=False, encoding="utf-8-sig")
    if a.json:
        print(json.dumps({"file": rec.path, "families": out}, ensure_ascii=False))
    else:
        print(f"{rec.name}: {len(out)} famil{'y' if len(out) == 1 else 'ies'} of similar signals")
        for f in out:
            print(f"  {f['leaf']} ({f['how']}) - reference {f['reference']}" + (f": {f['note']}" if f.get("note") else ""))
            for s in f["stats"]:
                print(f"    {s['signal']}: rms {s['rms']:.6g}, max {s['max_abs']:.6g}")
    return 0


def _structure_file(path: str, current=None) -> dict:
    """A structure: .svmsg.json, an ICD layout (.icd.json), or a definition imported (C header, ICD table, MAVLink)."""
    from svcore import protocol as P
    from svcore import structimport as SI
    if path.lower().endswith((".h", ".hpp", ".c", ".csv", ".tsv", ".xml")):
        with open(path, encoding="utf-8", errors="replace") as f:
            return P.check(SI.load(path, f.read(), current)["structure"])
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    return P.check(P.from_icd(d) if isinstance(d, dict) and "packets" in d and "messages" not in d else d)


def cmd_messages(a) -> int:
    """MS7 (owner, 2026-12-09: "signalviewer-cli messages for CI"): the bytes of a recording decoded by a structure (or
    the one found by itself) - the counts per message, the bad / unknown / outside, a counter's missing messages; the
    recording written with --out; the exit code says whether the link is clean (--max-bad, --max-unknown)."""
    from svcore import protocol as P
    from svcore.naming import resolve_signal_name
    rec = load(a.file)
    names = rec.signals

    def sig(n):
        return rec.signal(resolve_signal_name(names, n, rec.name))

    streams = []                                          # (label, [(t, y)], params, structure or None)
    if a.decode:
        with open(a.decode, encoding="utf-8") as f:
            tpl = json.load(f)
        prm = {k: tpl[k] for k in ("header", "checksum", "stuffing") if tpl.get(k)}
        src = list(tpl.get("sources") or [])
        sts = tpl.get("structures") or {}
        carries = tpl.get("carries", "rx")
        if carries == "pair":
            streams = [(lab, [sig(src[i])], prm, sts.get(lab)) for i, lab in enumerate(("TX", "RX")) if i < len(src)]
        elif carries == "both":
            if tpl.get("dir") is None or tpl.get("txValue") is None or tpl.get("rxValue") is None:
                raise ValueError("%s: a link with a direction column needs its TX and RX values in the template." % a.decode)
            streams = [(lab, [sig(src[0]), sig(tpl["dir"])], {**prm, "dir": tpl[k]}, sts.get(lab))
                       for lab, k in (("TX", "txValue"), ("RX", "rxValue"))]
        else:
            streams = [(carries.upper(), [sig(x) for x in src], prm, sts.get(carries.upper()))]
    else:
        wanted = [x.strip() for x in a.signal.split(",") if x.strip()] if a.signal else \
            [n for n in names if _bytes_like(sig(n)[1])]
        if not wanted:
            raise ValueError("%s has no signal of bytes (values 0-255): name one with --signal." % rec.name)
        st = _structure_file(a.structure) if a.structure else None
        streams = [(n, [sig(n)], {}, st) for n in wanted]
    results, recordings = [], []
    for label, sigs, prm, st in streams:
        found = st is None
        out = P.parse(sigs, P.suggest(sigs, prm) if st is None else st, prm)
        rep = out["report"]
        unknown = int(sum((rep.get("unknown") or {}).values()))
        lost = {k: v["lost"] for k, v in (rep.get("counters") or {}).items() if v.get("lost")}
        r = {"stream": label, "found": found, "messages": int(rep.get("frames", rep.get("sentences", 0)) or 0),
             "byMessage": rep.get("messages") or {}, "bad": int(rep.get("bad", 0)), "unknown": unknown,
             "outside": int(rep.get("outside", 0) or 0), "counterLost": lost,
             "ok": int(rep.get("bad", 0)) <= a.max_bad and unknown <= a.max_unknown}
        results.append(r)
        if a.out and out["signals"]:
            recordings.append((label, P.to_run("%s - messages" % label, rec.path, out)))
    if a.out:
        _write_messages(a.out, recordings, rec)
    if a.junit:
        _junit_messages(a.junit, results, rec.name)
    if a.json:
        print(json.dumps({"file": rec.path, "streams": results}, ensure_ascii=False))
    else:
        for r in results:
            mark = "ok" if r["ok"] else "FAIL"
            by = ", ".join("%s %d" % kv for kv in sorted(r["byMessage"].items(), key=lambda kv: -kv[1]))
            print("%s [%s] %d messages%s · %d bad · %d unknown · %d bytes outside%s" % (
                r["stream"], mark, r["messages"], " (%s)" % by if by else "", r["bad"], r["unknown"], r["outside"],
                " · missing by counter: " + ", ".join("%s %d" % kv for kv in r["counterLost"].items()) if r["counterLost"] else ""))
            if r["found"]:
                print("  (the structure found by itself - give yours with --structure or --decode)")
    return 0 if all(r["ok"] for r in results) else 1


def _bytes_like(y) -> bool:
    y = np.asarray(y, dtype=np.float64)
    y = y[np.isfinite(y)]
    return len(y) >= 16 and bool(np.all((y >= 0) & (y <= 255) & (y == np.round(y)))) and len(np.unique(y)) >= 16


def _write_messages(out: str, recordings, rec) -> None:
    """The decoded recordings as files - one per stream (<out>_<stream>.<ext> when there are several)."""
    from svcore import subset
    ext = os.path.splitext(out)[1].lower()
    if ext not in (*subset.FORMATS, ".hdf5"):
        raise ValueError(f"--out must end with {', '.join(subset.FORMATS)}")
    for label, run in recordings:
        lr, _new = rec._store.add_pushed(run.csv_display_name, run, replace=False)
        sigs = [{"id": f"{lr.id}/{n}", "label": n} for n in run.signals]
        path = out if len(recordings) == 1 else "%s_%s%s" % (os.path.splitext(out)[0], re.sub(r"[^\w.-]+", "_", label), ext)
        sub = subset.from_store(rec._store, sigs, timing="fastest")
        subset.write(path, sub, {"source": rec.path, "stream": label})
        print(f"{path}: {len(sub.t)} rows, {len(sub.cols)} signals", file=sys.stderr)


def _junit_messages(path: str, results, name: str) -> None:
    from xml.sax.saxutils import escape, quoteattr
    fails = sum(not r["ok"] for r in results)
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<testsuite name=%s tests="%d" failures="%d">' % (quoteattr("messages: " + name), len(results), fails)]
    for r in results:
        lines.append('  <testcase classname=%s name=%s>' % (quoteattr(name), quoteattr(r["stream"])))
        if not r["ok"]:
            lines.append('    <failure message=%s/>' % quoteattr("%d bad, %d unknown in %d messages" % (r["bad"], r["unknown"], r["messages"])))
        lines.append('    <system-out>%s</system-out>' % escape(json.dumps(r["byMessage"])))
        lines.append("  </testcase>")
    lines.append("</testsuite>")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def _added_objects(rec, specs) -> None:
    """AG8: `--object "Truck=gps_lat,gps_lon[,gps_alt[,roll,pitch,yaw]]"` - an object by its signals (names may leave out
    their unit)."""
    for spec in specs or []:
        name, eq, sigs = spec.partition("=")
        parts = [x.strip() for x in re.split(r",(?![^\[]*\])", sigs) if x.strip()]
        if not eq or not name.strip() or len(parts) not in (2, 3, 6):
            raise ValueError(f'--object {spec!r}: write NAME=LAT,LON[,ALT[,ROLL,PITCH,YAW]] - signal names, e.g. "Truck=gps_lat,gps_lon,gps_alt".')
        roles = ("lat", "lon", "alt", "roll", "pitch", "yaw")
        rec.add_object(name.strip(), **dict(zip(roles, parts)))


def cmd_map(a) -> int:
    """The map of a file's objects - a picture, the live offline page (both in 3D) or KML. AG8: objects from a names file
    (--names) or by their signals (--object), places (--places: .kml / .kmz / .geojson / .csv), a title, a moment."""
    import signalviewer as sv
    rec = sv.load(a.file, names=a.names)
    _added_objects(rec, a.object)
    places = None
    if a.places:
        from svcore.places import read_places
        places, left = read_places(a.places)
        if left:
            print(f"{a.places}: {left} place(s) left out (no valid position)", file=sys.stderr)
    objs = None if a.objects in (None, "all") else [o.strip() for o in re.split(r",(?![^\[]*\])", a.objects) if o.strip()]
    if objs is not None:                        # what --object added is drawn too
        objs += [o["name"] for o in rec._added if o["name"] not in objs]
    if not rec.objects(all=True) or (objs is None and not rec.objects()):
        raise ValueError(f"{rec.name}: no object with a position found. Name one by its signals: "
                         f'--object "NAME=LAT,LON[,ALT]" (`info --match lat` lists them), or in a names file (--names).')
    out = a.out.lower()
    title = a.title or ""
    if out.endswith(".kml"):
        path = sv.kml(rec, objs, a.out, places=places)
    else:
        path = sv.map_html(rec, objs, a.out, a.theme, places=places, title=title) if out.endswith(".html") else \
            sv.map_image(rec, objs, a.out, a.theme, cursor=a.cursor, places=places, title=title, above=a.above)
    drawn = [o["name"] for o in rec.objects(all=True) if objs is None and o["addable"] or objs is not None and o["name"] in objs]
    chk = check_page(path) if a.check else None
    if a.json:
        print(json.dumps({"out": os.path.abspath(path), "objects": drawn, "places": len(places or []),
                          **({"check": chk} if chk else {})}, ensure_ascii=False))
    else:
        print(path)
        if chk:
            print(_say_check(chk))
    return 1 if chk and not chk["ok"] else 0


def _utf8_streams() -> None:
    """The output is UTF-8 everywhere: a Windows console or pipe defaults to the ANSI code page (cp1252), where
    printing a name like "Δnorth" or a Hebrew word fails ("charmap codec can't encode") and --json writes
    nothing. Python 3.7+ can switch the streams in place."""
    for st in (sys.stdout, sys.stderr):
        enc = (getattr(st, "encoding", None) or "").lower().replace("-", "")
        if enc != "utf8" and hasattr(st, "reconfigure"):
            try:
                st.reconfigure(encoding="utf-8", errors="replace")
            except (ValueError, OSError):        # a stream that cannot change (already written to): leave it
                pass


def build_parser() -> argparse.ArgumentParser:
    """Every command and flag - read by main, by `describe` and by the MCP server (AG4: one source)."""
    from app.version import __version__
    ap = argparse.ArgumentParser(prog="signalviewer-cli", description="Signal Viewer without the window: read, explore, "
                                 "check, compare, report. New here (a person or an AI agent): `signalviewer-cli guide`.")
    ap.add_argument("--version", action="version", version=f"signalviewer {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("guide", help="START HERE - how to use Signal Viewer for a task: which commands, in which order, "
                       "what to tell the user", description="The skills of Signal Viewer as text: no topic gives the entry "
                       "(which topic fits the task); a topic gives its steps.")
    p.add_argument("topic", nargs="?", help="start, explore, check, compare, map, report, sweeps, messages, show")
    p.add_argument("--json", action="store_true", help="machine-readable output"); p.set_defaults(fn=cmd_guide)
    p = sub.add_parser("examples", help="the example recordings - their ids; with an id, its files written and their "
                       "paths printed (something to try every command on)",
                       description="The examples of the app (the welcome page's cards): no id lists them; an id writes "
                                   "its files if they are not yet there and prints their paths.")
    p.add_argument("id", nargs="?", help="an example's id (ardupilot, bench, homework, simVsFlight, ...)")
    p.add_argument("--json", action="store_true", help="machine-readable output"); p.set_defaults(fn=cmd_examples)
    p = sub.add_parser("info", help="list the signals of a file: unit, rate, kind, min / max",
                       description="List the signals of a file: names, units, samples, time span, rate, kind (number, "
                                   "state, text, bytes), min / max and a state's text values.")
    p.add_argument("file", help="the recording (.csv, .bin, .mat, .h5, .parquet, ...)")
    p.add_argument("--match", help='only the names a glob ("ATT.*", "*temp*") or words ("roll des") pick, case ignored')
    p.add_argument("--limit", type=int, default=0, help="at most so many signals (0 = all; the count of all is said)")
    p.add_argument("--json", action="store_true", help="machine-readable output")
    _time_args(p)
    p.set_defaults(fn=cmd_info)
    p = sub.add_parser("stats", help="statistics on every sample: min / max and when, mean, rms, std - in a time range, where a condition holds",
                       description="Statistics of signals on all their samples (time-weighted on uneven sampling).")
    p.add_argument("file", help="the recording")
    p.add_argument("--signals", help="comma-separated names or globs (default: all); the unit may be left out")
    p.add_argument("--t0", type=float, help="from this time (s)"); p.add_argument("--t1", type=float, help="up to this time (s)")
    p.add_argument("--where", help='only where this condition holds, e.g. "Speed > 20" or \'{Mode} == "CRUISE"\'')
    p.add_argument("--json", action="store_true", help="machine-readable output on stdout")
    _time_args(p)
    p.set_defaults(fn=cmd_stats)
    p = sub.add_parser("when", help="when a condition holds: each stretch, how many, how long (exit 3: never)",
                       description="When a condition holds - Investigate's language: comparisons, and / or / not, "
                                   "{Name with spaces}, a state's text in quotes. Exit 0 it holds somewhere, 3 never.")
    p.add_argument("file", help="the recording"); p.add_argument("condition", help='e.g. "RPM > 2800 and Gear == 4"')
    p.add_argument("--min-duration", type=float, default=0.0, help="leave out stretches shorter than this (s)")
    p.add_argument("--merge-gap", type=float, default=0.0, help="join stretches closer than this (s)")
    p.add_argument("--limit", type=int, default=200, help="stretches listed (the count is of all)")
    p.add_argument("--json", action="store_true", help="machine-readable output on stdout")
    _time_args(p)
    p.set_defaults(fn=cmd_when)
    p = sub.add_parser("overview", help="a first look: the phases and what stands out (gaps, stuck or saturated signals, spikes)")
    p.add_argument("file", help="the recording"); p.add_argument("--json", action="store_true", help="machine-readable output on stdout")
    _time_args(p)
    p.set_defaults(fn=cmd_overview)
    p = sub.add_parser("plot", help="a picture of signals (.png / .svg): over time, spectrum or x-y - every spike drawn",
                       description="A picture of signals, drawn as the app draws (min / max per pixel).")
    p.add_argument("file", help="the recording")
    p.add_argument("--signals", required=True, help="comma-separated names or globs")
    p.add_argument("--out", required=True, help="the picture: .png or .svg; .html - an interactive page (zoom, values under the pointer)")
    p.add_argument("--mode", default="time", choices=["time", "fft", "xy"], help="over time, the spectrum, or against --x")
    p.add_argument("--x", help="with --mode xy: the signal across")
    p.add_argument("--t0", type=float, help="from this time (s)"); p.add_argument("--t1", type=float, help="up to this time (s)")
    p.add_argument("--panels", action="store_true", help="one panel per signal on one time axis (signals of different units)")
    p.add_argument("--title", help="a title"); p.add_argument("--theme", default="light", choices=["light", "dark"])
    p.add_argument("--check", action="store_true", help="look at the result as its reader will: an .html page drawn by a "
                   "headless Chrome / Edge (its picture as <out>.check.png, script errors), exit 1 when blank or broken")
    p.add_argument("--json", action="store_true", help="machine-readable output on stdout")
    _time_args(p)
    p.set_defaults(fn=cmd_plot)
    p = sub.add_parser("export", help="a part of a recording as .csv / .parquet / .mat / .h5 on one time base",
                       description="A part of a recording (signals, a time range, a condition) as .csv / .parquet / .mat / .h5 on one time base.")
    p.add_argument("file", help="the recording"); p.add_argument("--out", required=True, help="target .csv, .parquet, .mat or .h5")
    p.add_argument("--signals", help="comma-separated names (default: all); without --rate the first sets the time base")
    p.add_argument("--t0", type=float, help="from this time (s, the file's own time)"); p.add_argument("--t1", type=float, help="up to this time (s)")
    p.add_argument("--rate", type=float, help="one time base at this rate (Hz): values linear, states held, averaged going down (anti-alias)")
    p.add_argument("--no-antialias", action="store_true", help="with --rate: no averaging before a lower rate (by default a Gaussian average "
                   "of sigma 0.39 / rate: it cannot overshoot, so no value is written outside what the recording held)")
    p.add_argument("--where", help='only where this condition holds, e.g. "Mode == 1" (a Segment column numbers the stretches)')
    p.add_argument("--margin", type=float, default=0.0, help="with --where: seconds kept before and after each stretch")
    p.add_argument("--from-zero", action="store_true", help="time from 0 at the first row")
    p.add_argument("--alignment", default="linear", choices=["linear", "nearest"], help="how other signals meet the time base (as in the app)")
    p.set_defaults(fn=cmd_export)
    p = sub.add_parser("operations", help="the operations that make a signal from others (derivative, filters, a mean...): list them, "
                       "one's options, or make one into a file",
                       description="The operations of *Create signals*. Alone: the list. With an id: its options. With a recording, "
                                   "--op, --signals and --out: the new signals in a file.")
    p.add_argument("file", nargs="?", help="the recording to make it of; without --op: an operation's id, for its options")
    p.add_argument("--op", metavar="ID", help="the operation's id, as the list gives it")
    p.add_argument("--signals", help="comma-separated names: one operation of one signal makes a new signal from each; of two: A, B")
    p.add_argument("--set", action="append", metavar="KEY=VALUE", help="one of its options (repeat for more); left out: as Create signals starts")
    p.add_argument("--out", help="target .csv, .parquet, .mat or .h5")
    p.add_argument("--json", action="store_true", help="machine-readable output on stdout")
    p.set_defaults(fn=lambda a: __import__("signalviewer.operate", fromlist=["cmd_operations"]).cmd_operations(a))
    p = sub.add_parser("report", help="a report: one per file from a template, the automatic report (--auto), or one you wrote (--doc)")
    p.add_argument("files", nargs="*", help="data files (wildcards allowed)")
    p.add_argument("--template", help="template name, id, or a .json file (see: templates)")
    p.add_argument("--sweep", action="append", metavar="TABLE", help="a results table (CSV, Parquet, Excel; one row per run) "
                   "read with no question asked - what moves each result, failures, the sets that meet the limits; again for more; "
                   "with --auto alone or beside recordings")
    p.add_argument("--auto", action="store_true", help="the automatic report - everything found in the files")
    p.add_argument("--runs", action="store_true", help="the several-runs report - side by side, what sets the different runs "
                   "apart, the differences (three files or more)")
    p.add_argument("--thresholds", help="a thresholds file for the automatic checks of every recording here ({\"thresholds\": {\"rollMax\": 85, ...}}); "
                   "without it: `<name>.thresholds.json` beside a recording, else `thresholds.json` in its folder, else the app's Settings")
    p.add_argument("--names", help="a names file for every recording here - the commanded / measured pairs the "
                   "names do not tell ({\"pairs\": [[\"cmd_roll_rate\", \"RATE.R\"]], \"notPairs\": [...]}); without it: "
                   "`<name>.names.json` beside a recording, else `names.json` in its folder")
    p.add_argument("--group", choices=["auto", "none"], default="auto", help="files that are one recording - a simulation "
                   "written one file per part (6-DOF, navigation, control...) - joined into one (auto, the default: as the app "
                   "offers it), or each file alone (none)")
    p.add_argument("--doc", help="a report you wrote - a Markdown file with [[parts]], [[plot A, B]] and {{ max(A) }} values")
    p.add_argument("--out", required=True, help="folder for the reports; with --auto / --doc also one file (.html, .pdf, .docx): "
                   "ONE report of all the files together")
    p.add_argument("--format", choices=["html", "pdf", "docx", "pptx", "deck", "md"],
                   help="default: html (or what --out's extension says); pptx / deck: the report as a presentation (PowerPoint / one HTML page of slides)")
    p.add_argument("--deck", choices=["short", "lecture"], default="short",
                   help="a presentation's reading - short (the answer, a slide per section) or lecture (every section, speaker notes)")
    p.add_argument("--against", metavar="RESULTS_JSON", help="what changed against an earlier report (TM5): its "
                   "<report>.results.json - newly failing, fixed, still failing, moved; on the report's first page too")
    p.add_argument("--profile", help="judge against a vehicle profile (TM4): generic, aircraft, uav, drone, missile, ship, vehicle, or "
                   "the name of your own profile file with a \"base\" (~/.signalviewer/profiles); its limits can then fail. "
                   "Without it the kind is guessed from the names and its limits are observations only")
    p.add_argument("--lang", choices=["en", "he"], help="the report's language (default: with --doc, the text's own - a .he.md "
                   "file or a text mostly in Hebrew is Hebrew; else English)")
    p.add_argument("--theme", default="light", choices=["light", "dark"])
    p.add_argument("--title", help="report title (default: file name · template name)")
    p.add_argument("--json", action="store_true", help="machine-readable summary on stdout")
    p.add_argument("--check", action="store_true", help="look at each .html report as its reader will (a headless Chrome / "
                   "Edge: <report>.check.png, script errors); exit 1 when one is blank or broken")
    _time_args(p)
    p.set_defaults(fn=cmd_report)
    p = sub.add_parser("check", help="pass / fail against limits (exit code and JUnit XML for CI)",
                       description="Exit code: 0 all passed, 1 a check failed, 2 a check could not be made.")
    p.add_argument("files", nargs="+", help="data files, wildcards or folders (their recordings)")
    p.add_argument("--checks", help="a .json checks file ({\"checks\": [{\"signal\": \"Speed\", \"hi\": 80}, ...]} - the user guide's Checks section has every field); left out with no --template: "
                   "each recording's own (<name>.checks.json beside it, else checks.json in its folder)")
    p.add_argument("--template", help="use the limits saved in this template instead (name, id or .json)")
    p.add_argument("--junit", help="also write the results as JUnit XML (CI test results)")
    p.add_argument("--json", action="store_true", help="machine-readable results on stdout")
    p.add_argument("--auto", action="store_true", help="the automatic check too - what the app's Checks finds by itself (a log's health, "
                   "holes in the numbers, oscillations, commanded / measured pairs, your profiles); alone, no checks file is needed. "
                   "A problem fails; a warning is printed and passes")
    p.add_argument("--strict", action="store_true", help="with --auto: a warning fails too")
    p.add_argument("--grades", metavar="OUT.csv", help="also write a grade sheet: a row per recording, each requirement's "
                   "measured value and verdict, how many it meets and a score in %% (UTF-8 CSV for Excel / Moodle)")
    p.add_argument("--pattern", help="with --grades: fields of the file's name as columns, e.g. s{id}_{student} "
                   "(a value with a leading zero stays text)")
    _time_args(p)
    p.set_defaults(fn=cmd_check)
    p = sub.add_parser("history", help="the recordings of a file's kind checked before (the rig's trend) and when each finding began")
    p.add_argument("file", help="a recording")
    p.add_argument("--good", dest="good", action="store_true", default=None, help="mark it a good run: the good runs of a kind are its baseline")
    p.add_argument("--not-good", dest="good", action="store_false", help="take the good-run mark back")
    p.add_argument("--json", action="store_true", help="machine-readable on stdout")
    p.set_defaults(fn=cmd_history)
    p = sub.add_parser("compare", help="each file against a golden run (tolerances, exit code, JUnit XML)",
                       description="Without a tolerance the differences are listed and the exit code is 0. "
                                   "Exit code: 0 all within, 1 a signal outside its tolerance, 2 a comparison could not be made.")
    p.add_argument("golden", help="the reference run"); p.add_argument("files", nargs="+", help="runs to compare (wildcards allowed)")
    p.add_argument("--signals", help="comma-separated names (default: every signal both have)")
    p.add_argument("--tol-abs", type=float, help="allowed |difference| for every signal, in its unit")
    p.add_argument("--tol-pct", type=float, help="allowed difference in %% of the golden value")
    p.add_argument("--tol-range", type=float, metavar="PCT", help="allowed difference in %% of how much the golden signal moves around that "
                   "moment (its range over a tenth of the comparison): narrow where it is quiet, wide where it swings")
    p.add_argument("--tol-time", type=float, help="seconds a run may be early or late (the golden value's band is its "
                   "lowest / highest within +-TOL_TIME, as the Simulink Data Inspector)")
    p.add_argument("--allow-outside", type=float, metavar="PCT",
                   help="share of samples (%%) that may be outside the tolerance and still pass (default 0: every sample)")
    p.add_argument("--tolerances", help='a .json file: {"default": {"abs": .., "pct": ..}, "signals": {"Speed": {"abs": 1}, "Gear": {"skip": true}}}')
    p.add_argument("--align", help="line the runs up in time: auto (cross-correlation, like the app's Align) or seconds "
                                   "added to each run's time (a simulation from 0 s against a log from boot)")
    p.add_argument("--align-on", help="with --align auto: the golden signal to align on (default: the best-correlated)")
    p.add_argument("--top", type=int, default=10, help="lines per file when everything passes (0 = all); failures are always shown")
    p.add_argument("--junit", help="also write the results as JUnit XML"); p.add_argument("--json", action="store_true", help="machine-readable output on stdout")
    _time_args(p)
    p.add_argument("--golden-part", metavar="N", type=int, help="the golden run is this part of its file; with "
                   "--time-part N too, each starts from 0 (compare two parts of one file: compare run.csv run.csv "
                   "--golden-part 1 --time-part 2)")
    p.set_defaults(fn=cmd_compare)
    p = sub.add_parser("parted", help="where two runs parted: which signals came apart first, in what order (exit 3: none did - also when what did not part cannot be judged: signals that share no common variation)",
                       description="Two runs of one system (one parameter changed, a new version of a model): every "
                                   "signal both have, A - B against a threshold from its own noise or the precision it "
                                   "is written with; ranked by when it parted, ties grouped, which one each follows. "
                                   "Earlier is a candidate, not a cause: it shows how a change spread. Exit 0 something "
                                   "parted, 3 nothing did, 1 an input could not be used.")
    p.add_argument("a", help="run A (the difference is A - B)"); p.add_argument("b", help="run B (times are B's)")
    p.add_argument("--align", default="start", choices=["start", "aligned", "state", "auto", "shift"],
                   help="line A up with B: from each one's start, as the files' times say, from the start of the same "
                        "state (--state), by the best match of one signal (--align-signal), or by a given shift "
                        "(--shift-by: the one the answer finds by itself when the runs differ by a shift in time)")
    p.add_argument("--state", help="with --align state: the state signal both runs are counted from")
    p.add_argument("--align-signal", help="with --align auto: the signal to match (default: the first common one that moves)")
    p.add_argument("--shift-by", type=float, metavar="S", help="with --align shift: A's time = B's time + S (seconds, "
                   "on the files' own times) - the answer's timeShift.shift")
    p.add_argument("--from", dest="t0", type=float, help="only the span from this time (s, B's time); a signal already "
                   "apart there is listed apart, with when it parted")
    p.add_argument("--to", dest="t1", type=float, help="only the span up to this time (s, B's time)")
    p.add_argument("--event", type=float, help="a moment in B (s): only what parted before it (with --from / --to: the "
                   "difference there is given)")
    p.add_argument("--signals", help="comma-separated names or globs (default: every name both runs have)")
    p.add_argument("--ignore-below", type=float, metavar="SHARE", help="ignore differences smaller than this share of "
                   "each signal's range (0.01 = 1 %%; default off - a solver's numeric chatter)")
    p.add_argument("--reference", default="A", choices=["A", "B"], help="the run that is fine: the account's events are "
                   "what the other run does that it does not")
    p.add_argument("--full-story", action="store_true", help="every event of the account, not only the brief one "
                   "(the JSON always has them all, each marked brief or not)")
    p.add_argument("--plot", metavar="OUT", help="also a picture (.png / .svg): A and B together and A - B of the first "
                   "ranked signals around their parting times, the parting time marked (every point drawn)")
    p.add_argument("--plot-top", type=int, default=4, help="with --plot: how many of the ranked signals")
    p.add_argument("--json", action="store_true", help="machine-readable output on stdout (docs/results.schema.json)")
    p.set_defaults(fn=cmd_parted)
    p = sub.add_parser("changed", help="what changed first between two moments of a recording (exit 3: nothing did)",
                       description="Each signal against its own usual level before --from: which left it first, up to "
                                   "--to, earliest first. Earlier is a candidate, not a cause. Exit 0 something "
                                   "changed, 3 nothing did, 1 an input could not be used.")
    p.add_argument("file", help="the recording")
    p.add_argument("--from", dest="t0", type=float, required=True, help="the moment's start (s)")
    p.add_argument("--to", dest="t1", type=float, required=True, help="the moment's end (s)")
    p.add_argument("--compare", help="another recording: the same analysis on it against its own usual level, a column "
                                     "beside each signal (lined up from its start, or by --state)")
    p.add_argument("--state", help="with --compare: line it up from the start of the same occurrence of this state signal")
    p.add_argument("--about", metavar="NAME", help="why did THIS signal jump here: its jump between --from and --to, the others by when each was first seen (before / with / "
                                                   "after / cannot tell), at how many of its jumps it was seen first; exit 3: it does not jump here")
    p.add_argument("--signals", help="the signals looked at: comma-separated names or globs (default: every signal of the file)")
    p.add_argument("--json", action="store_true", help="machine-readable output on stdout (docs/results.schema.json)")
    p.set_defaults(fn=cmd_changed)
    p = sub.add_parser("readers", help="your own file readers (a format as a Python file in the readers folder)")
    p.add_argument("--example", action="store_true", help="write an example reader (.kv files) into the folder")
    p.add_argument("--example-icd", nargs="?", const="", metavar="RECORDING.tlm",
                   help="write an example binary layout (.icd.json, .tlm files) into the folder; with a path, also a recording for it")
    p.add_argument("--json", action="store_true", help="machine-readable output on stdout"); p.set_defaults(fn=cmd_readers)
    p = sub.add_parser("validate", help="the numerical validation: spectra, filters, statistics, compare, frames")
    p.add_argument("--json", action="store_true", help="machine-readable output on stdout")
    p.add_argument("--junit", help="also write the results as JUnit XML")
    p.set_defaults(fn=cmd_validate)
    p = sub.add_parser("cache", help="disk space the app uses for speed (CSV cache, log indexes, dropped-file copies, map tiles) and clearing it")
    p.add_argument("--clear", nargs="+", metavar="WHAT", help="cache, uploads, tiles - or all")
    p.set_defaults(fn=cmd_cache)
    p = sub.add_parser("summarize", help="one row per recording: the measures (JSON) and parameters from the names - a Sweeps table")
    p.add_argument("files", nargs="+", help="files, patterns or folders")
    p.add_argument("--measures", required=True, help='JSON: [{"name","signal","op","where"?,"t"?}] or {"measures": [...], "pattern": "..."}')
    p.add_argument("--pattern", help="parameters from the file names, e.g. kp_{kp}_wind_{wind}")
    p.add_argument("--out", required=True, help="the table (.csv)")
    p.set_defaults(fn=cmd_summarize)
    p = sub.add_parser("why", help="a results table: what sets the rows where a result is different apart")
    p.add_argument("table", help="the results table (CSV, Parquet, Excel) - `summarize` makes one from recordings")
    p.add_argument("--result", required=True, help="the column that is different in some rows")
    p.add_argument("--rule", help='which rows are the different ones, e.g. "> 5" (default: found - the largest gap in the values)')
    p.add_argument("--top", type=int, default=8, help="how many columns to list")
    p.add_argument("--out", help="the answer as .md, .html, .pdf or .docx (default: Markdown on the screen)")
    p.add_argument("--title", help="the report's title"); p.add_argument("--lang", default="en", choices=("en", "he"))
    p.add_argument("--json", action="store_true", help="machine-readable output on stdout"); p.set_defaults(fn=cmd_why)
    p = sub.add_parser("sweep", help="a run envelope's results table: which combinations meet the limits in every scenario (exit code for CI)")
    p.add_argument("table", nargs="+", help="the results table (CSV, Parquet, Excel) or a folder of them; several: compared, "
                   "the answer of each (by_table) and of all together")
    p.add_argument("--question", help="a JSON question, or a study saved by the app (.svsweep)")
    p.add_argument("--top", type=int, default=5, help="how many of the best sets to list")
    p.add_argument("--min-holding", type=int, default=1, help="exit 1 when fewer combinations meet the limits")
    p.add_argument("--role", action="append", metavar="COLUMN=ROLE", help="a column's role: param, hold (a scenario), "
                   "output, id, ignore, option (a design choice; with --options), mc_seed (the Monte Carlo seed - guessed "
                   "for a column named seed, mc, mc_index or iteration)")
    p.add_argument("--mc-statistic", choices=("mean", "median", "p90", "worst"), help="Monte Carlo (a column of role "
                   "mc_seed): how a set's samples in one scenario are judged - default mean; a condition must hold in "
                   "that share of them (worst: all, p90: 90 %%, mean / median: half)")
    p.add_argument("--derive", action="append", metavar="NAME=FORMULA", help="a new column from a formula per run "
                   "(deg2rad, rad2deg, hypot, wrap180, wrappi, mean / sum / min / max of several, pow, abs, sin...)")
    p.add_argument("--goal", metavar="COLUMN[:min|max]", help="what to optimize (default: min)")
    p.add_argument("--judge", choices=("worst", "mean", "median", "p90", "best"), help="judge each set's goal over its "
                   "scenarios by its worst case (default), mean, median, p90 or best case")
    p.add_argument("--condition", action="append", metavar="\"COL OP VALUE [@ PCT%]\"", help="a condition every "
                   "scenario must meet (or at least PCT %% of the combinations), e.g. \"overshoot_pct <= 15\"")
    p.add_argument("--where", help="keep only the runs where this formula holds (\"not (...)\": exclude them)")
    p.add_argument("--options", metavar="auto|TREE.json", help="the design choices: the best set within each branch "
                   "and each option's best child (auto: recognised in the table - columns empty where another has certain values)")
    p.add_argument("--group", action="append", metavar="NAME=FORMULA", help="a group of sets (a formula over the "
                   "parameters and outputs): its count, how many meet the limits, its best, its outputs beside All's")
    p.add_argument("--page", metavar="FILE", help="also write the one-page summary, the same as the app's (.html, .pdf or .docx)")
    p.add_argument("--lang", choices=["en", "he"], default="en", help="that page's language")
    p.add_argument("--export", metavar="FILE.csv", help="every set as a table: parameters, outputs, holds, goal, "
                   "rank, a column per group")
    p.add_argument("--json", action="store_true", help="machine-readable output on stdout")
    p.set_defaults(fn=cmd_sweep)
    p = sub.add_parser("sweep-across", help="a Sweeps study across one column's values: the set chosen for each value, run on the others (a report)")
    p.add_argument("table", help="the results table (CSV, Parquet, Excel) or a folder of them")
    p.add_argument("--question", help="a study saved by the app (.svsweep: its question and Across a column settings) or a JSON question")
    p.add_argument("--column", action="append", help="the column studied value by value (overrides the study's); "
                   "give it again for working assumptions - each value is then a combination of theirs")
    p.add_argument("--pairing", choices=("all", "index"), help="every combination the table has (all, the default) "
                   "or the i-th value of each assumption together (index)")
    p.add_argument("--drop", action="append", help="a combination to leave out, its values comma-separated in the "
                   "columns' order (again for more)")
    p.add_argument("--order", action="append", metavar="COLUMN=V1,V2,...", help="a working assumption's values from the "
                   "most likely to the least (again for each assumption): the values and the charts in that order")
    p.add_argument("--config", help="a JSON file of the settings: column, anchors, top, include")
    p.add_argument("--anchors", help="the values to choose a set for, comma-separated (default: every value)")
    p.add_argument("--top", type=int, help="follow the best k sets of each value (default 1)")
    p.add_argument("--no-robust", action="store_true", help="leave out the robust choice (a set that meets the limits in every value)")
    p.add_argument("--colour", help="what colours the parallel plot: #rank (the set's rank at each value) or a column (default: the goal)")
    p.add_argument("--only", help="the report's parts, comma-separated: summary, decision, level, sensitivity, violins, constraints, parallel, goal, matrix, margins, sets, values")
    p.add_argument("--out", help="the report: .html, .pdf, .docx, .md, .csv or .json (default: Markdown on the screen)")
    p.add_argument("--format", help="the report's format when --out has no extension (html: the decision page with the "
                   "whole report folded in it; decision is the same)")
    p.add_argument("--title", help="the report's title")
    p.add_argument("--lang", default="en", choices=("en", "he"))
    p.add_argument("--json", action="store_true", help="the whole answer as JSON on stdout")
    p.set_defaults(fn=cmd_sweep_across)
    p = sub.add_parser("objects", help="the map objects found in a file, and why")
    p.add_argument("file", help="the recording"); p.add_argument("--all", action="store_true", help="also those Add all would not add")
    p.add_argument("--names", help="a names file (its objects and roles); default: <name>.names.json beside the recording, else names.json in its folder")
    p.add_argument("--json", action="store_true", help="machine-readable output on stdout"); p.set_defaults(fn=cmd_objects)
    p = sub.add_parser("compare-objects", help="objects against a reference: values, errors, statistics (exit code with --tolerance)")
    p.add_argument("files", nargs="+", help="one file, or several (an object named file:name where two share a name)")
    p.add_argument("--ref", required=True, help="the reference object, e.g. POS")
    p.add_argument("--objects", help='the objects compared, e.g. "XKF1[0],XKF1[1]" (default: every other one)')
    p.add_argument("--what", default="position,velocity,attitude", help="any of position, velocity, attitude")
    p.add_argument("--frame", default="ned", choices=["ned", "enu", "ecef", "lla", "track"])
    p.add_argument("--csv", help="the errors, full resolution, one time base"); p.add_argument("--stats", help="the statistics as CSV")
    p.add_argument("--mat", help="errors, values and statistics as .mat")
    p.add_argument("--map", help="the objects' map as PNG"); p.add_argument("--map-html", help="the offline map page")
    p.add_argument("--report", help="a report (.html / .pdf / .docx) with the map and the errors")
    p.add_argument("--tolerance", help="pass / fail, e.g. position=2m,attitude=1deg,velocity=0.5m/s (largest |error|)")
    p.add_argument("--junit", help="the pass / fail as JUnit XML"); p.add_argument("--json", action="store_true", help="machine-readable output on stdout")
    p.set_defaults(fn=cmd_compare_objects)
    p = sub.add_parser("compare-similar", help="families of similar signals (nav1 / nav2, XKF1[0] / XKF1[1]) and their differences")
    p.add_argument("file"); p.add_argument("--leaf", help="only families whose leaf ends so, e.g. att.roll")
    p.add_argument("--ref", help="the reference segment, e.g. truth (default: a truth-class one, else the first)")
    p.add_argument("--loose", action="store_true", help="also the looser matches"); p.add_argument("--csv", help="values and differences")
    p.add_argument("--json", action="store_true", help="machine-readable output on stdout"); p.set_defaults(fn=cmd_compare_similar)
    p = sub.add_parser("map", help="the map of a file's objects: a picture (.png / .svg) or the offline page (.html)")
    p.add_argument("file", help="the recording"); p.add_argument("--objects", default="all", help='"all" or names, e.g. "POS,GPS[0]"')
    p.add_argument("--out", required=True, help="the picture (.png, .svg), the offline page (.html) or Google Earth (.kml)"); p.add_argument("--theme", default="light", choices=["light", "dark"])
    p.add_argument("--3d", dest="three_d", action="store_true", help="the map is always 3D: accepted for older scripts, changes nothing")
    p.add_argument("--above", action="store_true", help="a picture (.png / .svg) seen from straight above, north up, with a scale bar")
    p.add_argument("--object", action="append", metavar="NAME=LAT,LON[,ALT]", help="an object the names do not tell, by its "
                   "signals (degrees, metres; then roll,pitch,yaw for the 3D view); again for more")
    p.add_argument("--names", help="a names file (its objects and roles); default: <name>.names.json beside the recording, else names.json in its folder")
    p.add_argument("--places", help="places to draw: a .kml / .kmz, .geojson / .json or .csv (name, lat, lon) file")
    p.add_argument("--title", help="the map's title (default: the file's name)")
    p.add_argument("--cursor", type=float, help="a picture: the objects where they were at this time (s; default: their end)")
    p.add_argument("--check", action="store_true", help="look at the result as its reader will: an .html page drawn by a "
                   "headless Chrome / Edge (its picture as <out>.check.png, script errors), exit 1 when blank or broken")
    p.add_argument("--json", action="store_true", help="machine-readable output on stdout")
    p.set_defaults(fn=cmd_map)
    p = sub.add_parser("messages", help="the messages in a recording's bytes, by a structure or found by itself (exit code for CI)")
    p.add_argument("file", help="the recording, or a raw capture (.svraw, .pcap, ...)")
    p.add_argument("--signal", help="the byte signal(s), comma-separated (default: every signal of bytes)")
    p.add_argument("--structure", help="a structure: .svmsg.json, .icd.json, or a C header / ICD table (.csv) / MAVLink .xml")
    p.add_argument("--decode", help="a decoding template (.svdecode.json): its signals, directions and structures")
    p.add_argument("--out", help="the decoded recording as .csv / .parquet / .mat / .h5 (one per stream when several)")
    p.add_argument("--max-bad", type=int, default=0, help="bad messages (checksum, footer) allowed before exit code 1 (default 0)")
    p.add_argument("--max-unknown", type=int, default=10 ** 9, help="messages of types the structure does not describe allowed")
    p.add_argument("--junit", help="JUnit XML for CI: a test per stream")
    p.add_argument("--json", action="store_true", help="machine-readable output on stdout"); p.set_defaults(fn=cmd_messages)
    p = sub.add_parser("templates", help="list the templates (built-in and yours)")
    p.add_argument("--json", action="store_true", help="machine-readable output on stdout"); p.set_defaults(fn=cmd_templates)
    p = sub.add_parser("snapshot", help="a picture of a page (map, plot, report) as a browser draws it for its reader - "
                       "is it drawn, did its script fail (exit 1)", description="Draws an HTML page with the Chrome, Edge "
                       "or Chromium of this computer, headless and offline (SV_CHROMIUM names another).")
    p.add_argument("page", help="the .html file (or a URL)")
    p.add_argument("--out", help="the picture (.png; default: beside the page)")
    p.add_argument("--width", type=int, default=1280, help="the window's width (px)")
    p.add_argument("--height", type=int, default=800, help="the window's height (px)")
    p.add_argument("--wait", type=float, default=15.0, help="seconds of the page's time its scripts may run before the picture")
    p.add_argument("--json", action="store_true", help="machine-readable output on stdout"); p.set_defaults(fn=cmd_snapshot)
    p = sub.add_parser("render", help="a saved session's report (or a tab as a page) made without a window - as the "
                       "app's Report button makes it", description="Runs the app's own page headless (the computer's "
                       "Chrome / Edge / Chromium) on a private server that writes nothing of the user's. The report is "
                       "the session's own (Report screen); with --tab, that tab's plots as a page.")
    p.add_argument("session", help="the .svsession file")
    p.add_argument("--out", required=True, help="the file: .html, .pdf, .docx, .pptx, or .zip (the LaTeX source)")
    p.add_argument("--tab", help="one tab (its name or number, 1 = the first) as a page with its plots, not the report")
    p.add_argument("--deck", choices=["short", "lecture"], help="slides: an .html deck or a .pptx of this reading")
    p.add_argument("--lang", choices=["en", "he"], help="the report's language (default: the user's)")
    p.add_argument("--check", action="store_true", help="draw the .html made as its reader will (snapshot); exit 1 when blank")
    p.add_argument("--timeout", type=float, default=600, help="seconds to wait for the app and the report (default 600)")
    p.add_argument("--json", action="store_true", help="machine-readable output on stdout"); p.set_defaults(fn=cmd_render)
    p = sub.add_parser("view", help="what the user sees in Signal Viewer now: files, tabs and plots, the time shown, "
                       "the cursors, the notes", description="Read from the app's own record of its work (written a "
                       "second after each change); says whether the app runs. Nothing is sent to the app.")
    p.add_argument("--json", action="store_true", help="machine-readable output"); p.set_defaults(fn=cmd_view)
    p = sub.add_parser("open", help="show the user files in Signal Viewer: the running app, or the app started with them")
    p.add_argument("files", nargs="+", help="recordings (or a .svsession) to open")
    p.add_argument("--no-start", action="store_true", help="only a running app; exit 1 when none runs")
    p.add_argument("--json", action="store_true", help="machine-readable output on stdout"); p.set_defaults(fn=cmd_open)
    p = sub.add_parser("mcp", help="run as an MCP server on stdin / stdout: every command a tool for an AI agent",
                       description="An MCP server (stdio): Claude Code `claude mcp add signalviewer -- signalviewer-cli mcp`; "
                                   "Codex: [mcp_servers.signalviewer] command = \"signalviewer-cli\", args = [\"mcp\"].")
    p.set_defaults(fn=lambda a: __import__("signalviewer.mcp", fromlist=["serve"]).serve())
    p = sub.add_parser("skills", help="the skills for AI agents (Claude Code, Codex, Cursor...): list them or install them")
    p.add_argument("action", nargs="?", default="list", choices=["list", "install"])
    p.add_argument("--for", dest="target", default="claude", choices=sorted(SKILL_TARGETS),
                   help="the agent: claude (~/.claude/skills), agents (~/.agents/skills: Codex, Cursor...), codex, cursor (project only)")
    p.add_argument("--project", action="store_true", help="into this project's folder (.claude/skills, .agents/skills...) instead of yours")
    p.add_argument("--dir", help="into this folder instead")
    p.add_argument("--json", action="store_true", help="machine-readable output on stdout"); p.set_defaults(fn=cmd_skills)
    # SX10: a Sweeps study's rounds headless - `study <cmd> ...` as `python -m signalviewer.study`, and each of its
    # commands as `study-<cmd>` (so an MCP tool too: the space, the round, the engine, the run, the stop, the loop)
    p = sub.add_parser("study", help="a Sweeps study's rounds headless: study <command> ... (the same as study-<command>)",
                       add_help=False)
    p.add_argument("args", nargs=argparse.REMAINDER, help="the study command and its arguments (study --help)")
    p.set_defaults(fn=lambda a: __import__("signalviewer.study", fromlist=["main"]).main(list(a.args) or ["--help"]))
    from .study import add_commands as _study_commands
    _study_commands(sub, prefix="study-")
    p = sub.add_parser("describe", help="every command, its flags and exit codes, the formats - for a program or an AI agent")
    p.add_argument("command", nargs="?", help="one command only")
    p.add_argument("--json", action="store_true", help="machine-readable output on stdout"); p.set_defaults(fn=cmd_describe)
    return ap


class _ErrTee:
    """stderr as it is, remembering the last `error: ...` line - for the JSON error of a command that said it there."""
    def __init__(self, st):
        self.st, self.last = st, ""

    def write(self, s):
        for ln in str(s).splitlines():
            if ln.startswith("error:"):
                self.last = ln[6:].strip()
        return self.st.write(s)

    def __getattr__(self, k):
        return getattr(self.st, k)


def _time_args(p) -> None:
    """--time-column / --time-part: a column as the time, and the part of a clock that starts again."""
    p.add_argument("--time-column", metavar="NAME", help="read this column as the time (CSV, MAT, Parquet)")
    p.add_argument("--time-part", metavar="N|row", help="where the time starts again: only part N (1 = the first), "
                   "or row - all the parts one after the other, numbered by a signal \"part\"")


def _time_settings(a) -> dict:
    out: dict = {}
    if getattr(a, "time_column", None):
        out["time_column"] = a.time_column
    if getattr(a, "time_part", None) is not None:
        out["time_part"] = a.time_part
    return out


def main(argv=None) -> int:
    _utf8_streams()
    a = build_parser().parse_args(argv)
    want_json = bool(getattr(a, "json", False))
    tee = _ErrTee(sys.stderr) if want_json else None
    if tee is not None:
        sys.stderr = tee                         # type: ignore[assignment]
    rc, err = 0, ""
    try:
        store_mod.CALL.clear()
        store_mod.CALL.update(_time_settings(a))
        rc = a.fn(a)
    except BrokenPipeError:                      # output piped into `head` & co. and closed early
        return 0
    except (KeyError, ValueError, OSError) as e:
        err, rc = str(e.args[0] if e.args else e), 1
        print(f"error: {err}", file=sys.stderr)
    except Exception as e:                       # the readers' LoadError: say what happened
        if e.__class__.__name__ != "LoadError":
            raise
        err, rc = str(e), 1
        print(f"error: {err}", file=sys.stderr)
    finally:
        store_mod.CALL.clear()
        if tee is not None:
            sys.stderr = tee.st
    # AG2: with --json an error is JSON on stdout too (stderr keeps the words) - an agent parses one stream
    if want_json and rc and (err or (tee is not None and tee.last)):
        print(json.dumps({"error": err or (tee.last if tee is not None else ""), "exit": rc}, ensure_ascii=False))
    return rc


if __name__ == "__main__":          # python -m signalviewer.cli ... (did nothing, silently, before A6)
    sys.exit(main())
