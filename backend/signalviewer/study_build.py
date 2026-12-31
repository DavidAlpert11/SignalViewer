"""SF-3: what a person does in Sweeps beside running rounds, as commands (docs/dev/reviews/sf/ai.md, the parity table) -
a study made from a command line that works, a program, a table or a set-up; its columns and goal; what is about to run;
one run tried; which rounds count; the report; a stop asked of another program; the help beside a field.

    study new     STUDY --from-command "Program.exe -o stat/round_1 -per 7 azimuth 40" [--in FOLDER] [--input wind=hold:0,5]
    study set     STUDY --column miss=output --goal miss:min --condition "time <= 25"
    study preview STUDY            study try STUDY --yes [--take-outputs miss,time]
    study rounds  STUDY [--not-counted 1] [--out all.csv]        study stop STUDY [--now]
    study setup   list | show NAME | save STUDY NAME | use STUDY NAME [--parts columns,goal,run]
    study report  STUDY --out F.html                              study help FIELD [--study STUDY] [--column C]

Nothing is decided here: each command calls the function the page's route calls (svcore/command_reader, study_edit,
setup_file, study_advice, field_help, loop) and prints its answer.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
from typing import Any, Callable, Dict, List, Optional, Tuple

from svcore import study_check                      # (nothing but the standard library)

from . import study_compare_text, study_far         # (as light)

EXIT_OK, EXIT_ERROR, EXIT_FAILED = 0, 1, 4
CHOICES = {"not_counted": ("not_counted", True), "count": ("not_counted", False), "go_on_without": ("gone_on_without", True)}
REPORT_WORDS = {
    "title": "Study", "setup": "Set-up", "param": "Input", "step": "step", "constraints": "Conditions on the inputs", "tables": "Tables and goals", "table": "Table",
    "goal": "Goal", "limits": "Limits", "over": "Judged by", "answer": "The answer", "noAnswer": "No results yet.", "holds": "{n} of {of} combinations meet the limits.", "notRun": "not run",
    "fails": "fails", "more": "{n} more combinations are not listed.", "rounds": "Rounds", "noRounds": "No rounds yet.", "round": "Round", "date": "Date", "runs": "Runs", "done": "Back"}


class Refused(ValueError):
    """What cannot be done, in words - with a code for a script."""

    def __init__(self, text: str, code: str = ""):
        super().__init__(text)
        self.code = code


def _out(a: argparse.Namespace, answer: Dict[str, Any], lines: List[str]) -> None:
    print(json.dumps(answer, ensure_ascii=False, default=_plain) if a.json else "\n".join(lines))


def _plain(v: Any) -> Any:
    try:
        return float(v)
    except (TypeError, ValueError):
        return str(v)


def _guard(f: Callable[[argparse.Namespace], int]) -> Callable[[argparse.Namespace], int]:
    """An error is said in one line on stderr, exit 1 - nothing on stdout, so --json stays JSON."""
    def run(a: argparse.Namespace) -> int:
        from svcore.launcher import LauncherError
        from svcore.sweeps_common import StudyError
        from .study_agents import _err
        try:
            return f(a)
        except (ValueError, OSError, KeyError, LauncherError, StudyError) as e:
            return _err(str(e.args[0]) if isinstance(e, KeyError) and e.args else str(e))
    return run


# ------------------------------------------------------------------ the columns and the goal (study-set, study-new)

def _role_values(text: str) -> Tuple[Optional[str], Optional[str]]:
    """`hold:0,5,10` | `output` | `20:5:80` (values alone) -> (role, values)."""
    from svcore import study_edit as se
    word, sep, rest = text.partition(":")
    try:
        return se.role_of(word), rest if sep else None
    except se.EditError:
        if re.search(r"\d", text):
            return None, text
        raise


def edits_of(a: argparse.Namespace, d: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], List[str]]:
    """study-set's column and goal flags as study_edit's edits, and each in words."""
    from svcore import study_edit as se
    from svcore.formula import limit_of
    from .study_agents import _pair
    out: List[Dict[str, Any]] = []
    said: List[str] = []
    names = {c["name"] for c in se.columns(d)}

    def add(text: str, **e: Any) -> None:
        out.append(e)
        said.append(text)
    for item in a.rename or []:
        old, new = _pair(item, "--rename")
        add(f"{old} is now called {new}", do="rename", name=old, to=new)
        names = names - {old} | {new}
    for n in a.remove or []:
        add(f"{n} removed", do="remove", name=n)
        names.discard(n)
    for item in a.column or []:
        n, v = _pair(item, "--column")
        role, values = _role_values(v)
        if n not in names:
            add(f"{n} added" + (f" ({role})" if role else ""), do="add", name=n, role=role, values=values or "")
            names.add(n)
            continue
        if role:
            add(f"{n}: {role}", do="role", name=n, role=role)
        if values is not None:
            add(f"{n}: values {values or 'none'}", do="values", name=n, values=values)
    for item in a.file or []:
        n, v = _pair(item, "--file")
        add(f"{n}: a field of {v}" if v else f"{n}: of no file", do="file", name=n, file=v)
    for item in a.link or []:
        ns = [x.strip() for x in item.split(",") if x.strip()]
        add(f"{', '.join(ns)} move together", do="link", names=ns)
    for flag, on, words in (("between", True, "searched between the listed values too"), ("listed", False, "only the listed values")):
        for item in getattr(a, flag, None) or []:
            ns = [x.strip() for x in item.split(",") if x.strip()]
            add(f"{', '.join(ns)}: {words}", do="between", names=ns, on=on)
    if a.goal:
        if [g.strip().lower() for g in a.goal] == ["none"]:
            add("no goal", do="goal", terms=[])
        else:
            terms = [_term(g, {x["name"] for x in se.columns(d)}) for g in a.goal]
            formula = [t for t in terms if "expr" in t]
            if formula and len(terms) > 1:
                raise Refused("--goal: a formula is a goal by itself; for several outputs give each as COLUMN:min[:WEIGHT].")
            add("goal: " + ", ".join(a.goal), do="goal", terms=formula[0] if formula else terms)
    if getattr(a, "best", None):
        add("the whole front: several good trade-offs" if a.best == "front" else "one best, by the weights", do="goal", front=a.best == "front")
    limits, others = se.limits_of(d)
    if a.no_condition:
        for n in limits:
            out.append({"do": "limits", "name": n, "at_least": None, "at_most": None})
        others = []
        add("no limits", do="conditions", lines=[], on="results")
    lines = list(others)
    for c in a.condition or []:
        m = limit_of(c)
        if m and m[1] in (">=", "<="):
            add(f"limit: {c.strip()}", do="limits", name=m[0], **{"at_least" if m[1] == ">=" else "at_most": float(m[2])})
        else:
            lines.append(c)
            said.append(f"limit: {c.strip()}")
    if len(lines) != len(others):
        out.append({"do": "conditions", "lines": lines, "on": "results"})
    if a.only_where:
        had = list((d.get("search") or {}).get("constraints") or []) if all(x.strip() for x in a.only_where) else []
        new = [x for x in a.only_where if x.strip()]
        add("only sets where: " + ("; ".join(had + new) or "(no condition)"), do="conditions", lines=had + new, on="inputs")
    return out, said


def _term(text: str, known: Any = ()) -> Dict[str, Any]:
    from svcore.formula import column_of
    m = re.fullmatch(r"(.+?):(min|max)(?::(.+))?", text.strip())
    if not m:
        raise Refused(f"--goal {text}: write COLUMN:min or COLUMN:max, with a weight for several (miss:min:3).")
    name = m[1] if m[1] in known else column_of(m[1])               # (a column of the study by its own name, whatever is in it)
    if name is None:
        return {"expr": m[1], "sense": m[2]}
    try:
        return {"column": name, "direction": m[2], **({"weight": float(m[3])} if m[3] else {})}
    except ValueError:
        raise Refused(f"--goal {text}: the weight is a number (miss:min:3).") from None


def add_column_flags(p: argparse.ArgumentParser) -> None:
    p.add_argument("--column", action="append", metavar="NAME=ROLE[:VALUES]", help="add a column, or change what it is: param (chosen), hold (a scenario: "
                   "must hold in all its values), output, assume, option, mc_seed, ignore - and its values to run (azimuth=param:20:5:80, wind=hold:0,5,10, "
                   "miss=output, azimuth=\"20 to 80 step 5\")")
    p.add_argument("--remove", action="append", metavar="NAME", help="take a column out, with its limits and its part of the goal")
    p.add_argument("--rename", action="append", metavar="OLD=NEW", help="another name for a column, everywhere (rounds already run keep their results)")
    p.add_argument("--file", action="append", metavar="NAME=FILE", help="the file a column's value is a field of: sent as FILE:NAME VALUE; empty: of none")
    p.add_argument("--link", action="append", metavar="A,B", help="inputs that move together (value k of each)")
    p.add_argument("--between", action="append", metavar="NAME", help="an input with a list of numbers (kd=0.2,1): the search may use numbers between them too (whole numbers where the list holds only whole numbers)")
    p.add_argument("--listed", action="append", metavar="NAME", help="... only the listed values again")
    p.add_argument("--goal", action="append", metavar="COLUMN:min[:WEIGHT]", help="what to optimise (again: several, weighted); none: nothing")
    p.add_argument("--best", choices=["one", "front"], help="of several goals (one table): one best by the weights, or front - several good trade-offs, "
                   "none better than another in everything")
    p.add_argument("--condition", action="append", metavar="\"COL <= N\"", help="a limit on a result (\"time <= 25\"), or any condition over the columns")
    p.add_argument("--no-condition", action="store_true", help="take all the limits away (before --condition adds)")
    p.add_argument("--only-where", action="append", metavar="EXPR", help="run only the sets where this holds over the inputs (\"distance > azimuth * 10\"); empty: all")


# ------------------------------------------------------------------ what every answer says of a study

def state_of(d: Dict[str, Any], path: str) -> Dict[str, Any]:
    from svcore import study_advice
    checks = study_advice.check(d, path)
    return {"checks": checks, "ready": study_advice.ready(checks), "counts": study_advice.counts(d, path)}


def _check_lines(st: Dict[str, Any]) -> List[str]:
    c = st["counts"]
    out = [f"{c['sets']:,} combinations = {c['runs']:,} runs in all the values" if c.get("sets") is not None and c.get("runs") is not None else ""]
    out += [f"  {x['level']}: {x['text']}" for x in st["checks"]]
    return [x for x in [*out, "Ready to run." if st["ready"] else "Not ready: the errors above first."] if x]


def _read(path: str) -> Dict[str, Any]:
    from svcore import study as studies
    with open(path, encoding="utf-8") as f:
        return studies.parse(f.read(), path)


def _open(path: str) -> Any:
    from svcore import loop
    from svcore import study as studies
    loop.settle(path)                          # U1: a round whose runner is gone is stopped, the moment it is asked about
    s = studies.load(path)
    for line in study_check.typo_notes(path):
        print(f"note: {line}", file=sys.stderr)
    return s


def _col_lines(d: Dict[str, Any]) -> List[str]:
    from svcore import study_edit as se
    return [f"  {c['name']}: {'chosen, or must hold in all its values? (say it: --column ' + c['name'] + '=param or =hold)' if c['asked'] else c['role']}"
            + (f", {c['text']}" if c.get("text") else "") + (f" ({c['count']} values)" if (c.get("count") or 0) > 1 else "") + (" and between them" if c.get("between") else "")
            + (f", a field of {c['file']}" if c.get("file") else "") for c in se.columns(d)]


# ------------------------------------------------------------------ new

def cmd_new(a: argparse.Namespace) -> int:
    from svcore import command_reader
    from svcore import study as studies
    from svcore import study_edit as se, study_save
    from svcore.atomic import atomic_write
    path = os.path.abspath(a.study if a.study.endswith(studies.STUDY_SUFFIX) else a.study + studies.STUDY_SUFFIX)
    if os.path.exists(path):
        raise Refused(f"{path} is there already: give another name, or change it with study-set.")
    ways = [w for w in ("from_command", "program", "from_table", "setup") if getattr(a, w)]
    if len(ways) > 1:
        raise Refused("Give one of --from-command, --program, --from-table, --setup.")
    name = a.name or os.path.basename(path)[: -len(studies.STUDY_SUFFIX)]
    here = os.path.dirname(path)
    folder = os.path.abspath(a.folder) if a.folder else ""
    answers = {}
    for item in a.input or []:
        n, sep, v = item.partition("=")
        if not sep:
            raise Refused(f"--input {item}: write NAME=ROLE[:VALUES], e.g. wind=hold:0,5,10.")
        role, values = _role_values(v)
        answers[n.strip()] = {**({"role": role} if role else {}), **({"values": values} if values else {})}
    more: Dict[str, Any] = {}
    lines: List[str] = []
    files: List[str] = []
    home = ""
    if a.from_command:
        r = command_reader.read(a.from_command, folder or here, _corrections(a.correct or []))
        if r["error"]:
            raise Refused(r["error"]["text"], r["error"].get("code", ""))
        unknown = [n for n in answers if n not in {c["name"] for c in r["columns"]}]
        if unknown:
            raise Refused(f"The line has no input {', '.join(unknown)} (it has: {', '.join(c['name'] for c in r['columns']) or 'none'}). "
                          "Say what a word is with --correct, or add the column with study-set --column.")
        d = command_reader.to_study(r, answers, name)
        more = {k: r[k] for k in ("command", "program", "results", "understood", "unsure")}
        lines = ["What was understood:"] + [f"  {u['i']}. {u['typed']}: {u['text']}" for u in r["understood"]]
        lines += [f"  not sure: {u['text'] if isinstance(u, dict) else u}" for u in r["unsure"]]
    elif a.program:
        names = [{"name": n.strip(), **answers.pop(n.strip(), {})} for n in (a.names or "").split(",") if n.strip()]
        names += [{"name": n, **v} for n, v in answers.items()]
        if not names:
            raise Refused("--program needs the inputs: --names azimuth,distance (and --input NAME=ROLE:VALUES for each).")
        b = command_reader.build(a.program, names, folder, a.style, name=name)
        d, more = b["study"], {k: b[k] for k in ("command", "command_text", "program", "results")}
        lines = ["The command: " + b["command_text"]]
    elif a.from_table:
        from svcore import sweep
        table = os.path.abspath(a.from_table)
        said = {}
        for item in a.role or []:
            n, sep, v = item.partition("=")
            if not sep:
                raise Refused(f"--role {item}: write COLUMN=ROLE.")
            said[n.strip()] = se.role_of(v)
        df = sweep.read_any(table)
        gone = [n for n in said if n not in df.columns]
        if gone:
            raise Refused(f"The table has no column {', '.join(gone)} (it has: {', '.join(map(str, df.columns))}).")
        d, why = se.from_table(df, table.replace("\\", "/"), name, said)
        more = {"guessed": why}
    elif a.setup:
        from svcore import setup_file
        s = _setup(a.setup)
        got = setup_file.take(se.new_study(name), s["study"], s["has"], s["home"], s["name"])
        d, more, home = got["study"], {"taken": got["taken"], "not_taken": got["not_taken"]}, s["path"]
        lines = [f"Taken from {s['name']}: {', '.join(got['taken'])}." + (f" Not taken: {', '.join(map(str, got['not_taken']))}." if got["not_taken"] else "")]
    else:
        d = se.new_study(name)
    d = studies.portable({**d, "name": d.get("name") or name}, path)
    text = json.dumps(d, indent=2, ensure_ascii=False) + "\n"
    made = study_save.own_folders(studies.loads(text, path), os.path.abspath(path))
    d = {**d, **{k: studies.to_dict(made)[k] for k in ("tables", "next", "launcher")}}
    text = json.dumps(d, indent=2, ensure_ascii=False) + "\n"
    os.makedirs(here, exist_ok=True)
    if home and home.endswith(studies.STUDY_SUFFIX):
        from svcore import study_templates
        files = study_templates.write_companions(home, here)
    atomic_write(path, text)
    st = state_of(d, path)
    _out(a, {"study": path, **more, "columns": se.columns(d), "ask": se.unanswered(d), **({"files": files} if files else {}), **st},
         [f"The study: {path}", *lines, "Its columns:", *_col_lines(d), *_check_lines(st)])
    return EXIT_OK


def _corrections(items: List[str]) -> List[Dict[str, Any]]:
    """`3=input:gain` | `5=fixed` -> the reader's corrections: the row's number, what it is, an input's name."""
    from svcore.command_reader import MEANINGS
    out = []
    for item in items:
        i, _, v = item.partition("=")
        what, _, name = v.partition(":")
        if not i.strip().isdigit() or what not in MEANINGS:
            raise Refused(f"--correct {item}: write ROW=MEANING[:NAME], a row's number of what was understood and one of: {', '.join(MEANINGS)}.")
        out.append({"i": int(i), "meaning": what, **({"name": name} if name else {})})
    return out


# ------------------------------------------------------------------ set-ups

def _setups() -> List[Dict[str, Any]]:
    from app import prefs
    from app.routes.sweeps_common import _example_studies
    from svcore import setup_file
    return setup_file.listing(prefs.APP_DIR, _example_studies(), prefs.lab_sub("study_templates") or "")


def _setup(name: str) -> Dict[str, Any]:
    """A set-up by its file, or by its name in the list (the user's own first): setup_file.load, with its path."""
    from svcore import setup_file
    path = name if os.path.isfile(name) else next((x["path"] for x in _setups() if x["name"].lower() == name.lower()), "")
    if not path:
        raise Refused(f"There is no set-up '{name}' and no such file. The set-ups: {', '.join(x['name'] for x in _setups()) or 'none yet'}.")
    return {**setup_file.load(path), "path": os.path.abspath(path)}


def _parts(a: argparse.Namespace, has: List[str]) -> List[str]:
    from svcore import setup_file
    want = [x.strip() for x in a.parts.split(",") if x.strip()] if a.parts else list(has)
    bad = [x for x in want if x not in setup_file.PARTS]
    if bad:
        raise Refused(f"--parts {a.parts}: {bad[0]} is not one of {', '.join(setup_file.PARTS)}.")
    missing = [x for x in want if x not in has]
    if missing:
        raise Refused(f"It has no {', '.join(missing)} (it has: {', '.join(has) or 'nothing'}).")
    return want


def _left_lines(left: Dict[str, Any]) -> List[str]:
    """What a saved template does not hold, and what in it only this computer has."""
    gone = [*left["results"], *([f"its {left['rounds']} rounds"] if left["rounds"] else [])]
    return ([f"Not in it: {', '.join(gone)}."] if gone else []) + ([f"Only on this computer: {', '.join(left['only_here'])}"] if left["only_here"] else [])


def cmd_setup(a: argparse.Namespace) -> int:
    from svcore import setup_file, study_templates
    from .study_agents import change_file
    need = {"list": 0, "show": 1, "save": 2, "use": 2}[a.action]
    if len(a.names) != need:
        raise Refused({"list": "study-setup list", "show": "study-setup show NAME", "save": "study-setup save STUDY NAME [--parts columns,goal,run]",
                       "use": "study-setup use STUDY NAME [--parts columns,goal,run]"}[a.action] + " - write it so.")
    if a.action == "list":
        got = _setups()
        _out(a, {"setups": got}, [f"  {x['name']} ({', '.join(x['has'])}; {x['whose']}): {x['path']}" for x in got] or ["No templates yet: study-setup save STUDY NAME."])
    elif a.action == "show":
        s = _setup(a.names[0])
        p = setup_file.parts(s["study"], None, s["has"])
        _out(a, {"name": s["name"], "path": s["path"], "kind": s["kind"], **p}, [f"{s['name']}: {', '.join(p['has'])}", *_col_lines(s["study"]),
                                                                                f"  the command: {' '.join(p['run'].get('command') or []) or '(none)'}"])
    elif a.action == "save":
        from app import prefs
        d = _read(a.names[0])
        which = _parts(a, setup_file.has(d))
        path = setup_file.save(os.path.join(prefs.APP_DIR, "study_templates"), a.names[1], d, which, os.path.dirname(os.path.abspath(a.names[0])))
        left = study_templates.left_out(d, path, os.path.dirname(os.path.abspath(a.names[0])))
        _out(a, {"path": path, "name": a.names[1], "has": which, "left": left}, [f"Saved: {a.names[1]} ({', '.join(which)}), {path}", *_left_lines(left)])
    else:
        s = _setup(a.names[1])
        which = _parts(a, s["has"])
        did: Dict[str, Any] = {}

        def take(d: Dict[str, Any]) -> Dict[str, Any]:
            p = setup_file.parts(s["study"], d, s["has"])
            got = setup_file.take(d, s["study"], which, s["home"], s["name"])
            did.update(taken=got["taken"], not_taken=got["not_taken"], **({"go": p["go"], "come": p["come"]} if "columns" in which else {}))
            return got["study"]
        d = change_file(a.names[0], take)
        st = state_of(d, os.path.abspath(a.names[0]))
        _out(a, {"study": os.path.abspath(a.names[0]), **did, **st}, [f"Taken: {', '.join(did['taken'])}." + (f" Not taken: {', '.join(map(str, did['not_taken']))}." if did["not_taken"] else ""),
             *([f"Columns that went: {', '.join(map(str, did['go']))}."] if did.get("go") else []), *_check_lines(st)])
    return EXIT_OK


# ------------------------------------------------------------------ what is about to run, and one run of it

def cmd_preview(a: argparse.Namespace) -> int:
    from svcore import loop
    from svcore import study as studies
    from svcore.atomic import atomic_write
    from svcore.launcher import LauncherError
    from svcore.sweeps_common import StudyError
    path = os.path.abspath(a.study)
    st = state_of(_read(path), path)
    s = studies.load(path)
    t = loop.round_table(s, "next", 0, max(1, a.limit))
    out: Dict[str, Any] = {"study": path, **st, "round": t["round"], "kind": t["kind"], "round_counts": t["counts"], "runs": t["rows"], "total": t["total"]}
    problems = [t["error"]] if t["error"] else []
    try:
        cmd = loop.command_preview(s, view="next" if t["rows"] else None, n=a.run)
        out.update({k: cmd[k] for k in ("folders", "warnings", "unsent") if k in cmd}, commands=[{k: r.get(k) for k in ("run_id", "command_text", "cwd")} for r in cmd["runs"]])
        problems += [str(x) for x in cmd["problems"]]
    except (LauncherError, StudyError, ValueError) as e:
        problems.append(str(e))
    out["problems"] = problems = list(dict.fromkeys(problems))
    out["ready"] = ok = st["ready"] and not problems and t["kind"] not in ("exhausted", "running")
    if a.out:
        atomic_write(a.out, loop.round_file(s))
        out["out"] = os.path.abspath(a.out)
    c = t["counts"]
    lines = [f"Round {t['round']}: " + {"exhausted": "nothing left to propose in the values typed: type finer values (study-set --column).", "running": "is running now.",
                                        "ask": "chosen by your optimizer, which study-loop asks."}.get(t["kind"], f"{c['sets']} combinations, {c['runs']} runs.")]
    lines += ["  " + ", ".join(f"{k}={v}" for k, v in r["values"].items()) for r in t["rows"][:10]] + ([f"  ... {t['total'] - 10} more"] if t["total"] > 10 else [])
    lines += [f"  runs: {r['command_text']}\n    in {r['cwd']}" for r in out.get("commands", [])]
    lines += [f"  error: {x}" for x in problems] + _check_lines({**st, "ready": ok})
    _out(a, out, lines)
    return EXIT_OK if ok else EXIT_ERROR


def cmd_try(a: argparse.Namespace) -> int:
    from svcore import loop
    from svcore import study as studies
    from svcore import study_edit as se
    from .study import _agreed
    from .study_agents import change_file
    s = _open(a.study)
    import sys
    if said := study_far.runs_here(s):
        print(f"note: {said}", file=sys.stderr)
    if not a.yes:
        first = loop.try_command(s, a.run)
        print(f"study try runs one run, apart from every round:\n  {first.get('command_text', '')}\n  in {first.get('cwd', '')}", file=sys.stderr if a.json else sys.stdout)
        if not _agreed(a):
            return EXIT_ERROR
    r = loop.try_run(s, view="next", n=a.run)
    want = [x.strip() for x in (a.take_outputs or "").split(",") if x.strip()]
    if want == ["all"]:
        want = r["outputs_found"]
    missing = [x for x in want if x not in r["columns"]]
    if missing:
        raise Refused(f"The run wrote no column {', '.join(missing)} (it wrote: {', '.join(r['columns']) or 'no results'}).")
    if want:
        def take(d: Dict[str, Any]) -> Dict[str, Any]:
            have = {c["name"] for c in se.columns(d)}
            return se.apply(d, [{"do": "role", "name": x, "role": "output"} if x in have else {"do": "add", "name": x, "role": "output"} for x in want])
        change_file(a.study, take)
    ok = r["exit_code"] == 0 and r["rows"] > 0
    _out(a, {"study": os.path.abspath(a.study), "ok": ok, **r, "taken": want},
         [f"  {r['command_text']}", f"exit code {r['exit_code']}, {r['seconds']:g} s" + (", over its time limit" if r["timed_out"] else "") + f"; wrote {', '.join(r['files']) or 'no file'}",
          *([f"{r['rows']} row(s): {', '.join(r['columns'])}"] if r["rows"] else [f"No results were read (looked for {r['pattern']} in {r['results_dir']})."]),
          *([f"Results the study does not have yet: {', '.join(r['outputs_found'])} (take them: --take-outputs {','.join(r['outputs_found'])})"] if r["outputs_found"] and not want else []),
          *([f"Taken as results: {', '.join(want)}"] if want else []), *(["What it printed:", r["output"]] if r["output"] and not ok else [])])
    return EXIT_OK if ok else EXIT_ERROR


# ------------------------------------------------------------------ rounds

def answer_of(s: Any) -> Dict[str, Any]:
    """The star as the page has it: {best, held, of, computed_on, warnings}; the best is None when nothing holds."""
    from svcore.sweeps_common import StudyError, rank
    try:
        r = rank(s)
    except (StudyError, OSError, ValueError) as e:
        return {"best": None, "why": str(e), "computed_on": None, "warnings": []}
    b = next((x for x in r["rows"] if x["feasible"]), None)
    return {"best": b and {"values": b["values"], "score": b["score"]}, "held": r["counts"]["feasible"], "of": r["counts"]["values"],
            "computed_on": r.get("computed_on"), "warnings": r.get("warnings") or [], **({"by_inside": True} if r.get("by_inside") else {})}


def answer_lines(ans: Dict[str, Any]) -> List[str]:
    from svcore import counted
    b = ans["best"]
    out = ["  " + x for x in counted.said(ans)]
    if not b:
        return [*out, f"  no best: {ans.get('why') or 'no combination meets the limits'}"]
    values = ", ".join(f"{k}={v}" for k, v in b["values"].items())
    by = "no goal is set: the one farthest inside the limits" if ans.get("by_inside") else f"score {b['score']:.4g}"
    return [*out, f"  best: {values} ({by}; {ans['held']} of {ans['of']} meet the limits)"]


def cmd_rounds(a: argparse.Namespace) -> int:
    from svcore import launcher, loop
    from svcore import study as studies
    s = _open(a.study)
    have = [r.round for r in s.history]
    if a.count or a.count_only:                               # M6: exactly these, as they are typed on the page
        from svcore import rounds_reader
        got = rounds_reader.read(", ".join([*(a.count or []), *map(str, a.count_only or [])]), have)
        if got["rounds"] is None:
            raise Refused(got["error"]["text"] if got["error"] else got["ask"]["text"] + " Write: " + " / ".join(c["text"] for c in got["ask"]["choices"]))
        a.count, a.count_only = None, got["rounds"]
    asked = [k for f in ("not_counted", "count", "count_only", "by_number", "leave_out", "go_on_without") for k in getattr(a, f) or []]
    unknown = [k for k in asked if k not in have]
    if unknown:
        raise Refused(f"There is no round {unknown[0]} (the rounds: {', '.join(map(str, have)) or 'none yet'}).")
    before = answer_of(s) if asked else None
    if asked:
        with loop.runner(s):                                  # not while a round of it runs: its numbers move
            s = _open(a.study)
            for f, (key, on) in CHOICES.items():
                for k in getattr(a, f) or []:
                    studies.set_round_choice(s, key, k, on)
            if a.count_only:
                for k in have:
                    studies.set_round_choice(s, "not_counted", k, k not in a.count_only)
            studies.save(s)
            for k, how in [(k, "by_number") for k in a.by_number or []] + [(k, "left_out") for k in a.leave_out or []]:
                loop.choose_unmatched(s, k, how)
                s = _open(a.study)
    pts = {p["round"]: p for p in loop.counted_points(s)}
    rows = []
    for r in s.history:
        states = [p.state for p in r.proposals]
        rows.append({"round": r.round, "date": r.date, "runs": len(states), "back": states.count("done"), "failed": states.count("failed"),
                     "waiting": states.count("pending") + states.count("submitted"),
                     "strategy": r.extra.get("strategy"), "counted": r.round not in studies.round_choice(s, "not_counted"),
                     **{k: True for k in ("by_number", "left_out", "gone_on_without") if r.round in studies.round_choice(s, k)},
                     "best_after": (pts.get(r.round) or {}).get("best"), "folder": launcher.round_dir(s, r)})
    ans = answer_of(s)
    out: Dict[str, Any] = {"study": os.path.abspath(a.study), "rounds": rows, **ans}
    if before is not None:
        out["best_changed"], out["best_before"] = before["best"] != ans["best"], before["best"]
    if a.out:
        out["out"] = _whole(s, a.out)
    _out(a, out, [*[f"round {x['round']}: {x['back']} of {x['runs']} back" + (f", {x['failed']} failed" if x["failed"] else "") + ("" if x["counted"] else " - not counted")
                    + "".join(f" - {w}" for k, w in (("by_number", "taken by number"), ("left_out", "left out"), ("gone_on_without", "gone on without the failed")) if x.get(k)) for x in rows],
                  *([] if rows else ["No rounds yet."]), *(answer_lines(ans) if rows else []),
                  *(["  the best combination changed"] if out.get("best_changed") else []), *[f"All rounds: {f}" for f in out.get("out", [])]])
    return EXIT_OK


def cmd_compare(a: argparse.Namespace) -> int:
    from svcore.study_compare import compare
    out = compare([{"path": p} for p in [a.study, *a.others]])
    if not a.points:
        out["picture"].pop("params")
    _out(a, out, study_compare_text.lines(out))
    return EXIT_ERROR if sum(not x["error"] for x in out["studies"]) < 2 else EXIT_OK


def cmd_choose(a: argparse.Namespace) -> int:
    """T: the decision, kept on the study - a combination that was run, and why in the user's words."""
    from svcore import study as studies
    from svcore.sweep.conclusion import conclusion, decide
    from svcore.sweep.evaluate import answer, prepare
    from svcore.sweep.from_study import question_of_table
    from .study_agents import change_file
    s = studies.load(a.study)
    if a.set.strip().lower() == "none":
        change_file(a.study, lambda d: {k: v for k, v in d.items() if k != "chosen"})
        _out(a, {"study": os.path.abspath(a.study), "chosen": None}, ["No combination is chosen now."])
        return EXIT_OK
    if len(s.tables) > 1:
        raise Refused("The study has several systems: a decision is kept for a study of one table.")
    table, q = question_of_table(s)
    p = prepare(table, q)
    ans = answer(p, q)
    c = conclusion(p, ans, q, s, s.tables[0])
    what = a.set.strip()
    if what.lower() == "best" or re.fullmatch(r"[1-3]", what):
        n = 1 if what.lower() == "best" else int(what)
        if n > len(c["places"]):
            raise Refused(f"There is no place {n} to choose: " + (f"the conclusion has {len(c['places'])}." if c["places"] else "nothing meets the limits, or no goal is set."))
        values = c["places"][n - 1]["values"]
    else:
        parts = [x.split("=", 1) for x in what.split(",") if x.strip()]
        if not parts or any(len(x) != 2 for x in parts):
            raise Refused("Say which one: best, 2 or 3 (the conclusion's places), or every input's value: gain=2,delay=0.1 (none: takes the decision back).")
        values = {k.strip(): v.strip() for k, v in parts}
    try:
        block = decide(p, ans, q, values, a.why or "", s, s.tables[0])
    except ValueError as e:
        raise Refused(str(e)) from None
    change_file(a.study, lambda d: {**d, "chosen": block})
    now = conclusion(p, ans, {**q, "chosen": block}, s, s.tables[0])["chosen"]
    _out(a, {"study": os.path.abspath(a.study), "chosen": now},
         [f"Chosen: {', '.join(f'{k}={v}' for k, v in block['set'].items())}" + (f" - {block['why']}" if block["why"] else ""),
          *(["  No reason was written: add --why \"...\" - it heads the report, and says it in six weeks."] if not block["why"] else []),
          *(["  " + now["now"]["said"]["text"]] if now["now"] and now["now"]["said"] else [])])
    return EXIT_OK


def _whole(s: Any, to: str) -> List[str]:
    """The study's one table of every round (launcher.whole_table: a `round` column), written to a file of the user's."""
    from svcore import launcher
    made = []
    base, ext = os.path.splitext(to)
    for t in s.tables:
        f = to if len(s.tables) == 1 else f"{base}_{t.id}{ext or '.csv'}"
        from svcore import recorded
        from svcore.sweep.io import read_any
        whole = launcher.whole_table(s, t.id)
        shutil.copyfile(whole, f)
        if recorded.kept(s):                                  # T1: a `recording` column, when a run of it has one
            df = read_any(whole)
            more = recorded.add_column(s, t, df)
            if more is not df:
                more.to_csv(f, index=False, lineterminator="\n")
        made.append(os.path.abspath(f))
    return made


# ------------------------------------------------------------------ report, stop, help

def cmd_report(a: argparse.Namespace) -> int:
    from svcore import study as studies
    from svcore import sweeps_common
    from svcore.atomic import atomic_write
    s = _open(a.study)
    ext = os.path.splitext(a.out)[1].lower()
    if ext in (".pdf", ".docx") and a.full:
        raise Refused("The whole report (--full) is written as .html.")
    why = "" if a.full else _boss(a, s)
    if not a.full and not why:
        return EXIT_OK
    if ext in (".pdf", ".docx"):
        raise Refused(why)
    try:
        r: Optional[Dict[str, Any]] = sweeps_common.rank(s)
    except sweeps_common.StudyError:
        r = None
    out = a.out if a.out.lower().endswith((".html", ".htm")) else a.out + ".html"
    atomic_write(out, sweeps_common.report_html(s, r, REPORT_WORDS))
    ans = answer_of(s)
    _out(a, {"out": os.path.abspath(out), "study": os.path.abspath(a.study), "page": "full", "why": why or None, **ans},
         [*([why + " The whole report instead:"] if why else []), f"The report: {os.path.abspath(out)}", *answer_lines(ans)])
    return EXIT_OK


def _boss(a: argparse.Namespace, s: Any) -> str:
    """J16: THE page for the boss, by the maker the app has (svcore/sweep/boss_page.py), written; else why there is none."""
    from app import boss_file
    from svcore.sweep import boss_page
    from svcore.sweep.conclusion import conclusion, lines_of, look_closer
    from svcore.sweep.evaluate import answer, prepare
    from svcore.sweep.from_study import question_of_table
    from svcore.sweeps_common import StudyError
    if len(s.tables) > 1:
        return "The one-page summary is of a study of one system."
    try:
        table, q = question_of_table(s)
        p = prepare(table, q)
        if not p.n_sets:
            return "The study has no results yet."
        ans = answer(p, q)
    except (StudyError, OSError, ValueError) as e:
        return f"There is nothing to conclude yet: {e}"
    c = conclusion(p, ans, q, s, s.tables[0])
    look_closer(s, c)
    out = os.path.abspath(a.out if os.path.splitext(a.out)[1].lower() in boss_file.EXTS else a.out + ".html")
    page = boss_page.page(p, ans, q, c, boss_file.words(a.lang), a.lang, s, s.tables[0], boss_page.called(s, "", p, q), a.name or "", a.mine, a.how)
    try:
        made = boss_file.write(page, out)
    except OSError as e:
        raise Refused(f"Could not write {out}: {e.strerror or e}") from None
    _out(a, {"out": out, "study": os.path.abspath(a.study), "page": "boss", "made": made, "title": page.name, "decided": page.decided, "conclusion": {k: c[k] for k in ("state", "head", "best", "chosen")}, **answer_of(s)},
         [f"The one-page summary: {out}", *(["  Nothing is chosen yet, and the page says so: study-choose STUDY best --why \"...\""] if not page.decided else []), *(f"  {x}" for x in lines_of(c)[:4])])
    return ""


def cmd_stop(a: argparse.Namespace) -> int:
    from svcore import launcher, loop
    from svcore import study as studies
    s = _open(a.study)
    if a.go_on:
        ok = loop.go_on_anyway(s)
        _out(a, {"study": s.path, "went_on": ok}, ["The round goes on." if ok else "No round of this study is paused."])
        return EXIT_OK if ok else EXIT_ERROR
    who = loop.stop_elsewhere(s, a.now)
    out: Dict[str, Any] = {"study": s.path, "asked": who is not None, "runner": who, "now": bool(a.now)}
    if who:
        lines = [f"Asked {'the command line' if who['by'] == 'cli' else 'the app'} (process {who['pid']} on {who['host']}) to stop "
                 + ("now: its runs are ended, what did not run is sent first next time." if a.now else "after this round.")]
    elif a.now and s.history and s.launcher.extra.get("cancel"):
        out.update(launcher.stop_now(s))                   # a farm's runs wait with no program of ours
        lines = [f"No program runs it here; the farm's cancel command was run ({out['cancelled']})."]
    else:
        lines = ["Nothing runs this study now."]
    _out(a, out, lines)
    return EXIT_OK


def cmd_help(a: argparse.Namespace) -> int:
    from svcore import field_help
    from svcore import study_edit as se
    if not a.field:
        _out(a, {"fields": list(field_help.FIELDS)}, ["The fields: " + ", ".join(field_help.FIELDS)])
        return EXIT_OK
    h = field_help.help_for(_read(a.study) if a.study else se.new_study(), a.field, a.column or "")
    _out(a, h, [h["what"], f"For example: {h['example']}", f"A common mistake: {h['mistake']}"])
    return EXIT_OK


# ------------------------------------------------------------------ the parser

# ------------------------------------------------------------------ a table from outside (rule N)

EXIT_ASK = 2


def _table_answers(a: argparse.Namespace) -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {"match": {}, "unit": {}, "values": {}}
    for flag, items, key in (("--match", a.match, "match"), ("--unit", a.unit, "unit"), ("--value", a.value, "values")):
        for item in items or []:
            n, sep, v = item.partition("=")
            n, v = n.strip(), v.strip()
            if not sep or not n or (not v and key != "match"):
                raise Refused(f"{flag} {item}: write " + {"match": "FILE_COLUMN=STUDY_COLUMN (nothing after =: none of them).", "unit": "COLUMN=same, convert, other or a number.",
                                                          "values": "COLUMN=VALUE, or COLUMN=? when it is not known."}[key])
            if key == "unit" and v not in ("same", "convert", "other"):
                try:
                    out[key][n] = float(v)
                except ValueError:
                    raise Refused(f"--unit {item}: write same, convert, other, or the number to multiply the file's values by.") from None
            else:
                out[key][n] = None if key == "values" and v == "?" else v
    return out


def _flags_of(q: Dict[str, Any]) -> List[str]:
    """The flags that answer a question, one per choice."""
    out = []
    for c in q["choices"]:
        for key, said in c["answer"].items():
            for n, v in said.items():
                out.append({"match": f"--match {n}={v}", "unit": f"--unit {n}={v}", "values": f"--value {n}={'?' if v is None else 'VALUE'}"}[key]
                           + (f" (x {c['args']['scale']:g}" + (f" + {c['args']['offset']:g})" if c["args"]["offset"] else ")") if c["code"] == "convert" else ""))
    return out


def _table_lines(c: Dict[str, Any]) -> List[str]:
    lines = [f"{c['name']}: {c['rows']} rows"]
    lines += [f"  {x['name']}: " + (f"the file's {x['file_column']}" + (f" x {x['convert']['scale']:g}" if x.get("convert") else "") if x["file_column"] else
                                    f"{x['value']} (given)" if x["how"] == "value" else "not known" if x["how"] == "not_known" else "not in the file") for x in c["columns"]]
    if c["only_in_file"]:
        lines.append(f"  only in the file: {', '.join(c['only_in_file'])}")
    lines += [f"  {q['text']}\n    " + " | ".join(q["flags"]) for q in c["questions"]]
    d = c["doubles"] or {}
    lines += [x["text"] for x in [c["line"], (c["compare"] or {}).get("said"), *c["notes"]] if x]
    lines += ["With the tables joined before: " + x["text"] for x in d.get("said") or []]
    if d.get("choices"):
        lines.append("  other results: both are kept; --double-rows new keeps this table's, old those of the ones before")
    return lines + [f"Cannot join: {x['text']}" for x in c["join"]["why"] if x["code"] != "questions"]


def cmd_add_table(a: argparse.Namespace) -> int:
    from svcore import table_match
    from .study_agents import change_file
    path, file = os.path.abspath(a.study), os.path.abspath(a.file)
    answers = _table_answers(a)
    check = table_match.check(_read(path), path, file, answers, a.table or "")
    for q in check["questions"]:
        q["flags"] = _flags_of(q)
    if check["questions"]:
        _out(a, {"study": path, "added": False, **check}, [*_table_lines(check), "Nothing was changed: answer with the flags above."])
        return EXIT_ASK
    if a.as_ == table_match.JOIN and check["ask"] and not check["join"]["allowed"]:
        _out(a, {"study": path, "added": False, **check}, [*_table_lines(check), "Nothing was changed. To set it beside the rounds: --as compare."])
        return EXIT_ERROR
    if a.double_rows and a.as_ != table_match.JOIN:
        raise Refused("--double-rows is about tables counted together: use it with --as join.")
    if a.dry_run:
        _out(a, {"study": path, "added": False, **check}, [*_table_lines(check), "Nothing was changed (--dry-run)."])
        return EXIT_OK
    did: Dict[str, Any] = {}

    def add(d: Dict[str, Any]) -> Dict[str, Any]:
        new, said = table_match.apply(d, path, file, answers, a.as_, a.name or "", a.table or "")
        did.update(said)
        if a.double_rows:
            before = [x["id"] for x in table_match.entries(new) if x["id"] != said["id"] and x.get("as", "join") == "join"]
            new = table_match.keep(new, {"both": "both", "new": [said["id"], *before], "old": [*before, said["id"]]}[a.double_rows])
        return new
    change_file(path, add)
    _out(a, {"study": path, "added": True, **did}, [*_table_lines(did), f"Added as {did['id']}: " + ("counted with the rounds, as older than round 1." if a.as_ == table_match.JOIN else "to compare, never counted.")])
    return EXIT_OK


# ------------------------------------------------------------------ run again with a recording (rule T1)

def _set_of(text: str) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for x in text.split(","):
        n, sep, v = x.partition("=")
        if not sep or not n.strip():
            raise Refused(f"{text}: write NAME=VALUE,NAME=VALUE (azimuth=60,distance=1800).")
        try:
            f = float(v)
            out[n.strip()] = int(f) if f.is_integer() else f
        except ValueError:
            out[n.strip()] = v.strip()
    return out


def _record_flags(a: argparse.Namespace) -> Dict[str, Any]:
    """`launcher.record` as the flags say it."""
    new: Dict[str, Any] = {}
    if a.record_value and a.record_words:
        raise Refused("Give --record-value or --record-words, not both.")
    if a.record_value:
        left, sep, v = a.record_value.rpartition("=")
        if not sep or not v:
            raise Refused("--record-value: write [FILE:]NAME=VALUE, e.g. ../model/config.xml:record=1.")
        f, _, n = left.rpartition(":")
        new = {**_set_of(f"{n}={v}")}
        new = {"name": n.strip(), "value": new[n.strip()], **({"file": f} if f else {})}
    elif a.record_words:
        from svcore.command_reader import split
        new = {"words": split(a.record_words)[0]}
    if a.written_to:
        folder, _, name = a.written_to.replace("\\", "/").rpartition("/")
        new.update(folder=folder, pattern=name)
    return new


def cmd_record(a: argparse.Namespace) -> int:
    from svcore import recorded, sweeps_common
    from svcore import study as studies
    from .study import _agreed
    from .study_agents import change_file
    how = _record_flags(a)
    if how:
        def write(d: Dict[str, Any]) -> Dict[str, Any]:
            was = (d.get("launcher") or {}).get("record") or {}
            keep = {k: v for k, v in was.items() if k in ("folder", "pattern") or not {"name", "words"} & set(how)}
            d.setdefault("launcher", {})["record"] = {**keep, **how}
            return d
        change_file(a.study, write)
    s = studies.load(a.study)
    sets = [_set_of(x) for x in a.sets or []]
    if a.top:
        sets += [r["values"] for r in sweeps_common.rank(s)["rows"] if r["feasible"]][:a.top]
    runs = [{"run_index": k} for k in a.runs or []]
    if not sets and not runs:
        got = recorded.look(s)
        _out(a, {"study": s.path, "record": recorded.settings(s), "recordings": got}, _recorded_lines(got) or ["No recordings yet: say which with --sets, --top or --runs."])
        return EXIT_OK
    which: Any = a.scenarios if a.scenarios in ("worst", "all") else [_set_of(x) for x in a.scenarios.split(";")]
    todo = recorded.plan(s, sets, which, runs)
    recorded.refuse(s)
    import sys
    words = [f"  {', '.join(f'{k}={v}' for k, v in {**r.values, **r.scenario}.items())}" for r in todo]
    print("\n".join([f"{len(todo)} runs with a recording:", *words]), file=sys.stderr if a.json else sys.stdout)
    if not _agreed(a):
        return EXIT_ERROR
    got = recorded.run(s, todo, many=a.many)
    ok = all(x["state"] == "done" and x["files"] for x in got)
    _out(a, {"study": s.path, "record": recorded.settings(s), "recordings": got}, _recorded_lines(got))
    return EXIT_OK if ok else EXIT_ERROR


def _recorded_lines(got: List[Dict[str, Any]]) -> List[str]:
    out = []
    for x in got:
        name = ", ".join(f"{k}={v}" for k, v in {**x["values"], **x["scenario"]}.items())
        now = ", ".join(f"{k} {v:g}" for k, v in (x.get("result") or {}).items() if v is not None)
        was = ", ".join(f"{k} {v:g}" for k, v in (x.get("before") or {}).items() if v is not None)
        same = "" if x.get("same_as_before") is None else ", as before" if x["same_as_before"] else f", it was {was}: the program does not repeat itself, or it changed"
        out.append(f"{x['id']}  {name}: " + (x["reason"]["text"] if x["state"] != "done" else (now or "no result") + same))
        out += [f"    {f['path']}, {f['size'] / 1e6:.3g} MB" + (" (it is gone)" if f.get("gone") else "") for f in x["files"]]
        if x["state"] == "done" and x.get("reason"):
            out.append(f"    {x['reason']['text']} Say where with --written-to.")
    return out


def cmd_why(a: argparse.Namespace) -> int:
    """Why two runs differ: mixtures of the two (svcore/which_input.py). Without --runs: the answers kept."""
    from svcore import study as studies
    from svcore import which_input
    from .study import _agreed
    s = studies.load(a.study)

    def lines(x: Dict[str, Any]) -> List[str]:
        w = which_input.said(x)
        shares = [f"  {r['label']}: " + ("not tried" if r["percent"] is None else f"{r['percent']}%") for r in w["shares"]]
        proofs = [f"  {w['proofs'][r['role']]}: {x['output']} = {r['value']:g}" + "".join(f", {f['path']}" for f in r["files"])
                  for r in x.get("proofs") or [] if r["value"] is not None]
        return [w["head"], *w["lines"], *shares, *proofs, "; ".join(w["facts"])]
    if not a.runs:
        got = [which_input.looked(s, x) for x in which_input.answers(s)]
        _out(a, {"study": s.path, "answers": got}, [t for x in got for t in lines(x)] or ["Nothing was asked yet: say two runs with --runs 12,31."])
        return EXIT_OK
    try:
        runs = [{"run_index": int(k)} for k in a.runs.split(",")]
    except ValueError:
        raise Refused(f"--runs takes two run numbers, such as 12,31 - not '{a.runs}'.") from None
    plan = which_input.plan(s, runs, output=a.output or "")
    got = which_input.shown(s, plan)
    num = which_input.number
    said = [f"A: run {got['a']['run_index']}, {plan.output} = {got['a']['value']:g}", f"B: run {got['b']['run_index']}, {plan.output} = {got['b']['value']:g}",
            "Inputs that differ: " + ("; ".join(f"{i['label']} {', '.join(map(num, i['a']))} -> {', '.join(map(num, i['b']))}" for i in got["inputs"]) or "none"),
            f"{got['count']} runs" + (f", about {round(got['seconds'])} s" if got["seconds"] else "") if got["count"] else "No runs are needed."]
    if a.plan:
        _out(a, {"study": s.path, "plan": got}, said + ([got["refused"]["text"]] if got["refused"] else []))
        return EXIT_OK
    if got["count"]:
        if got["refused"]:
            raise Refused(got["refused"]["text"])
        print("\n".join(said), file=sys.stderr if a.json else sys.stdout)
        if not _agreed(a):
            return EXIT_ERROR
    x = which_input.run(s, plan)
    x = which_input.looked(s, x)
    _out(a, {"study": s.path, "answer": x}, lines(x))
    return EXIT_FAILED if x["state"] in ("changed", "failed", "stopped") else EXIT_OK


def add_build_commands(sub, prefix: str, commands: Dict[str, Callable[[argparse.Namespace], int]]) -> None:
    def add(name: str, f: Callable[[argparse.Namespace], int], text: str) -> argparse.ArgumentParser:
        commands[name] = _guard(f)
        p = sub.add_parser(prefix + name, help=text, description=text)
        p.set_defaults(fn=commands[name])
        p.add_argument("--json", action="store_true", help="print JSON (the API's shape) instead of text")
        return p
    p = add("new", cmd_new, "make a study: from a command line that works, a program and its inputs, a table of results, a set-up, or empty - "
            "it answers what was understood, what to ask the user, and what is missing before a round")
    p.add_argument("study", help="the study file to write (.svstudy.json; never over one that is there)")
    p.add_argument("--from-command", metavar="LINE", help="a whole command line that works, as typed in a terminal")
    p.add_argument("--in", dest="folder", metavar="FOLDER", help="the folder the program is run from (default: the study's)")
    p.add_argument("--input", action="append", metavar="NAME=ROLE[:VALUES]", help="an input of the line: param (chosen) or hold (must hold in all its values), "
                   "and its values to run (azimuth=param:20:10:80, wind=hold:0,5,10); ask the user which it is")
    p.add_argument("--correct", action="append", metavar="ROW=MEANING[:NAME]", help="a row of what was understood that is something else (3=input:gain, 5=fixed)")
    p.add_argument("--program", help="no line at hand: the program (the command is written from --names)")
    p.add_argument("--names", metavar="A,B", help="with --program: the inputs it takes")
    p.add_argument("--style", choices=("pairs", "flags"), default="pairs", help="with --program: how it takes them - pairs (-perdata 2 A 1 B 2) or flags (--A 1 --B 2)")
    p.add_argument("--from-table", metavar="TABLE", help="a table of results that is there (its columns' roles guessed, with why)")
    p.add_argument("--role", action="append", metavar="COLUMN=ROLE", help="with --from-table: what a column is, when the guess is wrong")
    p.add_argument("--setup", metavar="NAME", help="a template, by its name or file (study-setup list)")
    p.add_argument("--name", help="the study's name (default: the file's)")
    p = add("setup", cmd_setup, "templates (a study's columns, goal and run, without its rounds): list, show NAME, save STUDY NAME, use STUDY NAME")
    p.add_argument("action", choices=("list", "show", "save", "use"), help="what to do")
    p.add_argument("names", nargs="*", help="show: NAME; save, use: STUDY NAME (a name of the list, or a file)")
    p.add_argument("--parts", metavar="columns,goal,run", help="save, use: only these parts (default: all it has)")
    p = add("preview", cmd_preview, "what the next round would run, nothing started: its sets, the exact commands and folders, what is missing (exit 1: not ready)")
    p.add_argument("study", help="the .svstudy.json file")
    p.add_argument("--run", type=int, help="the run whose command is shown, by its number (default: the first)")
    p.add_argument("--limit", type=int, default=20, help="how many of its runs to list")
    p.add_argument("--out", help="write all its runs to this CSV")
    p = add("try", cmd_try, "run ONE run of the next round now, apart from every round, and say what it wrote (it runs the user's program: --yes to run without asking)")
    p.add_argument("study", help="the .svstudy.json file")
    p.add_argument("--yes", action="store_true", help="run the study's command without asking (it runs the user's programs)")
    p.add_argument("--run", type=int, help="which run, by its number in study-preview (default: the first)")
    p.add_argument("--take-outputs", metavar="A,B", help="add these columns it wrote as the study's results (all: every new one)")
    p = add("rounds", cmd_rounds, "a study's rounds: what came back, which count, the best; change which count; all of them in one CSV")
    p.add_argument("study", help="the .svstudy.json file")
    for flag, text in (("--not-counted", "take this round out of the calculation (its results stay)"), 
                       ("--count-only", "the same as --count"), ("--by-number", "a round whose rows did not match: take them by the runs' numbers"),
                       ("--leave-out", "a round whose rows did not match: leave it out"), ("--go-on-without", "go on without this round's failed or missing runs")):
        p.add_argument(flag, action="append", type=int, metavar="ROUND", help=text)
    p.add_argument("--count", action="append", metavar="ROUNDS", help="compute on exactly these rounds: 1-5,9,10 (also: all, last 3, \"not 3\")")
    p.add_argument("--out", help="write every round's runs to this CSV (a `round` column; several tables: a file each)")
    p = add("compare", cmd_compare, "two or three studies side by side: what differs in them, the best of each with every result and limit, and which is better - "
            "said only when their goals and limits are the same, else why not; nothing is changed")
    p.add_argument("study", help="the first .svstudy.json file: the others are held against it")
    p.add_argument("others", nargs="+", metavar="OTHER", help="one or two more .svstudy.json files")
    p.add_argument("--points", action="store_true", help="with --json: every combination's goal along each parameter too")
    p = add("choose", cmd_choose, "keep the decision on the study: the combination chosen and why, in the user's own words (never write the reason for them)")
    p.add_argument("study", help="the .svstudy.json file")
    p.add_argument("set", metavar="SET", help="best, 2 or 3 (the places of study-show's conclusion), or every input's value: gain=2,delay=0.1; none: take it back")
    p.add_argument("--why", metavar="TEXT", help="the user's reason, one sentence")
    p = add("add-table", cmd_add_table, "a table of results from outside, added to a study: counted with its rounds (join), or beside them (compare); a question that is "
            "open is listed with the flags that answer it, nothing is changed, exit 2")
    p.add_argument("study", help="the .svstudy.json file")
    p.add_argument("file", help="the table (CSV, Excel, Parquet): only read, never changed")
    p.add_argument("--as", dest="as_", choices=("join", "compare"), required=True, help="join: more results of the same program and version, counted as older than round 1; "
                   "compare: something else, or not sure - never in the best. Ask the user which")
    p.add_argument("--match", action="append", metavar="FILE_COLUMN=COLUMN", help="a column of the file is this one of the study (nothing after =: none of them)")
    p.add_argument("--unit", action="append", metavar="COLUMN=ANSWER", help="a column whose units may differ: same, convert, other (not the same column), or the number to multiply by")
    p.add_argument("--value", action="append", metavar="COLUMN=VALUE", help="an input the file lacks: its value in all its runs, or ? - not known (then only compare)")
    p.add_argument("--table", help="which of the study's tables it belongs to (default: the first)")
    p.add_argument("--name", help="what it is called (default: the file's name)")
    p.add_argument("--double-rows", choices=("both", "new", "old"), help="a combination that another joined table has with other results: keep both (as usual), this "
                   "table's, or the earlier tables'; with the same results it is counted once, always")
    p.add_argument("--dry-run", action="store_true", help="only say what would join and what both ran; change nothing")
    p = add("record", cmd_record, "run a chosen few combinations again with a recording along the simulation - not a round, in no table (it runs the user's program: "
            "--yes to run without asking); with nothing chosen: the recordings there are")
    p.add_argument("study", help="the .svstudy.json file")
    p.add_argument("--sets", action="append", metavar="A=1,B=2", help="a combination by its inputs (again: several)")
    p.add_argument("--top", type=int, metavar="N", help="the best N that meet the limits")
    p.add_argument("--runs", action="append", type=int, metavar="NUMBER", help="a run of the rounds by its number, in its own scenario (again: several)")
    p.add_argument("--scenarios", default="worst", metavar="worst|all|A=1;A=2", help="which scenarios of each: the worst (as usual), all, or those named")
    p.add_argument("--record-value", metavar="[FILE:]NAME=VALUE", help="what makes the program record, kept in the study: a value it reads (../model/config.xml:record=1)")
    p.add_argument("--record-words", metavar="WORDS", help="... or words added to its command (--record-words=-record)")
    p.add_argument("--written-to", metavar="FOLDER/NAME", help="where it writes the recording, with {{run_index}} in the name (default: the run's own folder)")
    p.add_argument("--many", action="store_true", help="more than 20 runs are meant")
    p.add_argument("--yes", action="store_true", help="run the study's command without asking (it runs the user's programs)")
    p = add("why", cmd_why, "why two runs differ: runs mixtures of the two, each input swapped alone from both ends, and says which input carries the difference "
            "(2 runs for each input that differs and 2 more; it runs the user's program: --yes to run without asking); without --runs: the answers kept")
    p.add_argument("study", help="the .svstudy.json file")
    p.add_argument("--runs", metavar="A,B", help="two runs of the rounds by their numbers: 12,31")
    p.add_argument("--output", help="the output that differs (default: the goal)")
    p.add_argument("--plan", action="store_true", help="only say what differs between the two and how many runs it takes; nothing runs")
    p.add_argument("--yes", action="store_true", help="run the study's command without asking (it runs the user's programs)")
    p = add("report", cmd_report, "the one-page summary, the same as the app's: the decision and why, the value against the limit, what would change it, the picture")
    p.add_argument("study", help="the .svstudy.json file")
    p.add_argument("--out", required=True, help="the file to write: .html, .pdf (this page printed by the computer's browser; none: the report's PDF) or .docx")
    p.add_argument("--lang", choices=["en", "he"], default="en", help="the page's language")
    p.add_argument("--name", help="who sends it, at its head")
    p.add_argument("--mine", metavar="TEXT", help="a conclusion of the user's own, under the decision (not given: the one written in the app's page, kept in the study)")
    p.add_argument("--how", action="store_true", help="with how it was done: the question, what it was computed on, the first ten")
    p.add_argument("--full", action="store_true", help="the study's whole report instead (.html): its set-up, goal, answer and rounds")
    p = add("stop", cmd_stop, "ask whoever runs this study (the app, or study-loop in another terminal) to stop after its round, or now")
    p.add_argument("study", help="the .svstudy.json file")
    p.add_argument("--go-on", action="store_true", help="instead: let a round that paused after its first failures go on anyway")
    p.add_argument("--now", action="store_true", help="end the runs that are going; what did not run is sent first next time")
    p = add("help", cmd_help, "what goes in a field of a study, with an example made of its own columns and program, and the common mistake (no field: the list)")
    p.add_argument("field", nargs="?", help="the field (values, scenario_values, role, command...)")
    p.add_argument("--study", help="the .svstudy.json file the example is made from")
    p.add_argument("--column", help="the column it is about")
