"""The study command line (W14, W15, W17, W18): the same study file the Sweeps panel saves, without the app.

    python -m signalviewer.study rank   drones.svstudy.json [--json] [--csv ranking.csv]
    python -m signalviewer.study next   drones.svstudy.json [--json] [--missing]   # writes the round, updates history
    python -m signalviewer.study status drones.svstudy.json [--json]
    python -m signalviewer.study pool   drones.svstudy.json [--pick first|spread|all|where --n 100 --where EXPR]
    python -m signalviewer.study submit drones.svstudy.json [--round K] [--yes] [--clean | --no-clean]
    python -m signalviewer.study wait   drones.svstudy.json [--round K] [--timeout S]
    python -m signalviewer.study merge  drones.svstudy.json [--round K]          # merge the round's results now; its report
    python -m signalviewer.study loop   drones.svstudy.json [--yes] [--max-rounds N] [--rounds N | --total-runs N] [--local] [--strategy genetic] [--clean | --no-clean]
    python -m signalviewer.study demo   examples/smart_sweep_demo/demo.svstudy.json [--max-rounds N]
    python -m signalviewer.study demo-sim params.json                          # one run of the demo simulator
    python -m signalviewer.study wrap   sweep_wrapper.py --list params_files.txt [...]   # any Python script, here
    python -m signalviewer.study example one_at_a_time --out DIR                 # a guided example (SX8), then loop it
    python -m signalviewer.study set    drones.svstudy.json [--strategy genetic --stop-rounds 3 ...]   # the app's choices
    python -m signalviewer.study show   drones.svstudy.json [--json]          # all of it read back, the best per branch

    signalviewer-cli study-<command> ...   - the same commands (and so MCP tools: study_set, study_loop...)

    SignalViewer.exe study ...   - the same, headless, from the Portable (no Python needed)

`demo <study>` = `loop <study> --local` plus, per round, the gap to the full-grid optimum and the final
sentence (W18). `demo-sim` takes one run's parameters file (JSON), not a study file. `wrap` runs a Python script with
this program's Python - the Portable has none of its own: a sweep wrapper (examples/smart_sweep_demo/sweep_wrapper.py),
one run (examples/run_envelope/pid_run.py), an optimizer or a merge program; the arguments after it are the script's.
`loop` chooses each next round as the study says (`next.strategy`; EV5 / EV6), or as --strategy says.

Exit codes: 0 done / ok, 1 an error (the message says what to do), 3 nothing left to propose at the smallest
step, 4 some runs failed, 5 timed out.
"""
import argparse
import json
import os
import sys
import time
from typing import Any, Callable, Dict, List, Optional

from svcore import study_check                      # (nothing but the standard library)

from . import study_far

EXIT_OK, EXIT_ERROR, EXIT_EXHAUSTED, EXIT_FAILED, EXIT_TIMEOUT = 0, 1, 3, 4, 5


def _not_implemented(name: str) -> Callable[[argparse.Namespace], int]:
    def run(a: argparse.Namespace) -> int:
        print(f"study {name}: not implemented", file=sys.stderr)
        return EXIT_ERROR
    return run


# each command's implementation (filled in by lanes L3: rank / next / status, L4: submit / wait / loop / demo / demo-sim)
COMMANDS: Dict[str, Callable[[argparse.Namespace], int]] = {
    n: _not_implemented(n) for n in ("rank", "next", "status", "submit", "wait", "loop", "demo", "demo-sim")}


# ------------------------------------------------------------------ L3: rank / next / status

def _load(path: str):
    from svcore import loop
    from svcore import study as studies
    try:
        loop.settle(path)                      # U1: a round whose runner is gone is stopped, the moment it is asked about
        s = studies.load(path)
        for line in study_check.typo_notes(path):
            print(f"note: {line}", file=sys.stderr)
        return s
    except (OSError, ValueError) as e:
        raise SystemExit(_err(f"The study '{path}' could not be read: {e}"))


def _err(msg: str) -> int:
    print(f"error: {msg}", file=sys.stderr)       # SX10: as signalviewer-cli says it (with --json: JSON too)
    return EXIT_ERROR


def _fmt_values(v: dict) -> str:
    return ", ".join(f"{k}={x:g}" if isinstance(x, (int, float)) else f"{k}={x}" for k, x in v.items())


def cmd_rank(a: argparse.Namespace) -> int:
    from svcore.sweeps_common import StudyError, rank, to_csv_rows
    s = _load(a.study)
    try:
        r = rank(s)
    except StudyError as e:
        return _err(str(e))
    from svcore.sweep.from_study import conclusion_of_study
    r["conclusion"] = conclusion_of_study(s, r)           # the page's own (svcore/sweep/conclusion.py)
    if a.csv:
        to_csv_rows(r).to_csv(a.csv, index=False, encoding="utf-8-sig")
    if a.json:
        print(json.dumps(r, ensure_ascii=False, default=float))
        return EXIT_OK
    from svcore import counted
    for line in counted.said(r):
        print(line)
    print(f"{s.name or a.study}: {r['counts']['feasible']} of {r['counts']['values']} values meet the limits in every table "
          f"({'the worst table minimised' if r['mode'] == 'minworst' else 'Pareto front over the tables'}), {r['seconds']:.2f} s")
    for row in r["rows"][:10]:
        if not row["feasible"]:
            break
        per = "; ".join(f"{p['table']} {p['score']:.4g}" + (f" ({_fmt_values(p['local'])})" if p["local"] else "") for p in row["tables"])
        iv = row.get("mc") or {}
        ci = f"  [95 %: {iv['ci_low']:.4g} .. {iv['ci_high']:.4g}, {iv['n']} samples]" if iv.get("ci_low") is not None else ""
        print(f"  {row['rank']:>3}{'*' if row['pareto'] and r['mode'] == 'pareto' else ' '} {_fmt_values(row['values'])}  ->  {per}{ci}")
    from svcore.sweep.conclusion import lines_of
    for line in lines_of(r["conclusion"]):
        print("  " + line)
    mc = r.get("monteCarlo")
    if mc is not None:                                # MC: the best against the runner-up, paired on the same seeds
        from svcore.montecarlo import samples_text, verdict_text
        print(f"Monte Carlo ({samples_text(mc)}, {mc['mode']}, the {mc['statistic']} of each scenario's samples): "
              + verdict_text(mc.get("compare"), mc["statistic"]))
    return EXIT_OK


def _runner(path: str):
    """E2: this command runs (or writes a round of) the study - refused while the app or another command does."""
    return _loops()[1].runner(_load(path))


def _loops():
    from svcore.one_thread import load_numpy
    load_numpy()
    from svcore import demo, loop
    return demo, loop


def _held(m: dict) -> str:
    """K7: what was not sent, in words ("" when all was)."""
    from svcore import ran_before
    return f"{ran_before.text(m['held'])}: not sent again (--again sends them; study-show says which rounds are counted)." if m.get("held") else ""


def cmd_next(a: argparse.Namespace) -> int:
    from svcore import ran_before
    from svcore.launcher import LauncherError
    try:
        with _runner(a.study), ran_before.again(getattr(a, "again", False)):
            return _next(a)
    except LauncherError as e:
        return _err(str(e))


def _left(a: argparse.Namespace, s: Any) -> int:
    from svcore import loop, typed_left
    from svcore.launcher import LauncherError
    from svcore.sweeps_common import StudyError
    now = typed_left.left(s)
    try:
        m = {"round": None, "written": False} if a.dry_run else loop.propose(s, "left")
    except (StudyError, LauncherError, ValueError) as e:
        return _err(str(e))
    none = m["exhausted"] if not a.dry_run else now is not None and not now["sets"]
    if a.json:
        print(json.dumps({**m, "left": now}, ensure_ascii=False, default=float))
    elif none:
        print(_held(m) or "Every combination typed was sent already.")
    elif now is None:
        print(f"Round {m['round']}: {m['candidates']} combinations -> {m['runs']} runs (pending; study submit runs them)." if not a.dry_run else
              "No count of what is left: a range with no step, or design choices.")
    else:
        about = f", about {max(1, round(now['seconds'] / 60))} min" if now["seconds"] else ""
        print((f"All {now['sets']} that are left" if now["all"] else f"{now['sets']}, spread over the {now['rest']['sets']} that are left ({now['rest']['runs']} runs in all)")
              + f" -> {now['runs']} runs{about} " + ("(nothing written)." if a.dry_run else f"(round {m['round']}, pending; study submit runs them)."))
    return EXIT_EXHAUSTED if none else EXIT_OK


def _next(a: argparse.Namespace) -> int:
    from svcore.sweeps_common import StudyError
    from svcore import loop
    s = _load(a.study)
    if getattr(a, "samples", False):                  # MC: more samples (the next seeds) for the leading sets only
        from svcore import launcher
        try:
            m = loop.propose(s, manual={"samples": True})
        except (StudyError, launcher.LauncherError) as e:
            return _err(str(e))
        if a.json:
            print(json.dumps(m, ensure_ascii=False, default=float))
        elif m["exhausted"]:
            print("No combination that meets the limits can get more samples (none does yet, or each has as many as adaptive.up_to).")
        else:
            print(f"Round {m['round']}: more samples for the best {m['candidates']} combination{'s' * (m['candidates'] != 1)} -> {m['runs']} runs "
                  "(pending; study submit runs them).")
        return EXIT_EXHAUSTED if m["exhausted"] else EXIT_OK
    if getattr(a, "elsewhere", False) or getattr(a, "steady", False):          # SWP-2
        from svcore import launcher
        try:
            m = loop.propose(s, manual={"elsewhere": True} if a.elsewhere else {"steady": True})
        except (StudyError, launcher.LauncherError) as e:
            return _err(str(e))
        if a.json:
            print(json.dumps(m, ensure_ascii=False, default=float))
        else:
            print("Nothing is left to check there: it was all run." if m["exhausted"] else
                  f"Round {m['round']}: {m['candidates']} combinations -> {m['runs']} runs (pending; study submit runs them).")
        return EXIT_EXHAUSTED if m["exhausted"] else EXIT_OK
    if getattr(a, "complete", False):                # rule V: only what completes combinations a scenario value added since was not sent for
        from svcore import launcher
        try:
            m = loop.propose(s, manual={"complete": True})
        except (StudyError, launcher.LauncherError) as e:
            return _err(str(e))
        if a.json:
            print(json.dumps(m, ensure_ascii=False, default=float))
        else:
            print("Nothing to complete: no combination that misses a scenario can be better than the best." if m["exhausted"] else
                  f"Round {m['round']}: {m['candidates']} combinations completed -> {m['runs']} runs (pending; study submit runs them).")
        return EXIT_EXHAUSTED if m["exhausted"] else EXIT_OK
    if getattr(a, "missing", False):                  # SC: the scenarios the sets that ran some of them miss
        from svcore import launcher
        try:
            m = loop.propose(s, manual={"missing": True})
        except (StudyError, launcher.LauncherError) as e:
            return _err(str(e))
        if a.json:
            print(json.dumps(m, ensure_ascii=False, default=float))
        elif m["exhausted"]:
            print("No combination misses a scenario: each ran every scenario of its table.")
        else:
            print(f"Round {m['round']}: the missing scenarios of {m['candidates']} combination{'s' * (m['candidates'] != 1)} -> {m['runs']} runs "
                  "(pending; study submit runs them).")
        return EXIT_EXHAUSTED if m["exhausted"] else EXIT_OK
    if getattr(a, "left", False):                    # T3: all that was typed and never sent
        return _left(a, s)
    if getattr(a, "around", None):                   # W4: look closer around the best, or a combination given
        from svcore import around
        from svcore.launcher import LauncherError
        of: Any = "best"
        if a.around != "best":
            pairs = [x.split("=", 1) for x in a.around.split(",")]
            if any(len(x) != 2 for x in pairs):
                return _err(f"--around takes best, or each input's value (A=1,B=2) - not {a.around}.")
            of = {k.strip(): v.strip() for k, v in pairs}
        if a.without is not None:
            left = [x.strip() for x in a.without.split(",") if x.strip()]
            unknown = [x for x in left if x not in loop.start_names(s)]
            if unknown:
                return _err(f"--not {unknown[0]}: no such input (they are: {', '.join(loop.start_names(s))}).")
            around.keep(s, left)
        try:
            m = {"around": around.look(s, of), "written": False} if a.dry_run else \
                loop.propose(s, manual={"around": {"of": of, "not": around.block(s).get("not")}})
        except (StudyError, LauncherError, ValueError) as e:
            return _err(str(e))
        got = m["around"]
        if a.json:
            print(json.dumps(m, ensure_ascii=False, default=float))
        else:
            print("\n".join(around.lines(got) + ([] if got["error"] else [f"{got['sets']} combinations -> {got['runs']} runs"
                  + (" (nothing written)." if a.dry_run else f" (round {m['round']}, pending; study submit runs them).")])))
        return EXIT_EXHAUSTED if got["error"] else EXIT_OK
    if getattr(a, "without", None) is not None or getattr(a, "dry_run", False):
        return _err("--not goes with --around best (or --around A=1,B=2); --dry-run with --around or --left.")
    try:
        r = loop.write_next(s)                       # as the study chooses it (next.strategy), with the page's changes to it
    except loop.NotAsked:
        return _err("This study's next round is chosen by your optimizer, a program: study-loop --max-rounds 1 asks it and runs the round.")
    except (StudyError, ValueError) as e:
        return _err(str(e))
    if a.json:
        print(json.dumps(r, ensure_ascii=False, default=float))
    elif r["exhausted"]:
        print(_held(r) or "Nothing left to propose: every combination that the ranges and the conditions allow was run (or the conditions leave too few to find).")
    else:
        if _held(r):
            print(_held(r))
        c = r["counts"]
        print(f"Round {r['round']}: {c['candidates']} candidate values -> {c['runs']} runs "
              f"(towards the limits {c['limits']}, near the best {c['refine']}, at the edge of a limit {c['boundary']}, "
              f"far from everything tried {c['explore']}, missing in a table {c['gap']}); written: {', '.join(r['files'])}")
    return EXIT_EXHAUSTED if r["exhausted"] else EXIT_OK


def cmd_pool(a: argparse.Namespace) -> int:
    """EV1: the envelope as a pool - its sets and runs, how many are left, and what a round would take."""
    from svcore import run_pool
    s = _load(a.study)
    pick = {"how": a.pick, "n": a.n, "where": a.where or ""} if a.pick else None
    try:
        r = run_pool.summary(s, a.preview if pick else 0, pick)
    except run_pool.PoolError as e:
        return _err(str(e))
    if a.json:
        print(json.dumps(r, ensure_ascii=False, default=float))
        return EXIT_OK
    if r["sets"] is None:
        print(f"Continuous (no step): {', '.join(r['continuous'])} - no count; take a spread number of sets.")
    else:
        est = "about " if r["estimated"] else ""
        print(f"The envelope: {est}{r['sets']:,} combinations x {r['combos']} scenarios = {est}{r['runs']:,} runs; "
              f"{r['remaining']:,} combinations not proposed yet.")
    for p in r["params"]:
        cnt = f"{p['count']:,} values" if p["count"] is not None else f"continuous {p['min']:g} .. {p['max']:g}"
        print(f"  {p['name']}: {cnt}" + (f" (linked: {p['link']})" if p["link"] else ""))
    if pick:
        k = r["pick"]
        print(f"Take {a.pick}{f' {a.n}' if a.n else ''}{f' where {a.where}' if a.where else ''}: {k['sets']:,} combinations = {k['runs']:,} runs"
              + (f" (stopped after {k['checked']:,} combinations checked)" if k["capped"] else ""))
        for row in k["preview"]:
            print("  " + _fmt_values(row))
    return EXIT_OK


def cmd_status(a: argparse.Namespace) -> int:
    from svcore import study as studies
    from svcore.sweeps_common import StudyError, rank
    from svcore.next_sets import mark_done
    s = _load(a.study)
    try:
        counts = mark_done(s)
        r = rank(s)
    except StudyError as e:
        return _err(str(e))
    if s.path and s.history:
        studies.save(s)
    best = next((x for x in r["rows"] if x["feasible"]), None)
    last = s.history[-1].round if s.history else 0
    out: Dict[str, object] = {"study": s.name, "rounds": last, "proposals": counts, "values": r["counts"]["values"],
           "feasible": r["counts"]["feasible"], "best": best and {"values": best["values"], "score": best["score"]},
           **{str(k): r[k] for k in ("computed_on", "warnings") if k in r}}
    if a.json:
        print(json.dumps(out, ensure_ascii=False, default=float))
        return EXIT_OK
    pend = counts.get("pending", 0) + counts.get("submitted", 0)
    print(f"{s.name or a.study}: {last} round(s); proposals " + (", ".join(f"{k} {v}" for k, v in counts.items()) or "none")
          + (f" - {pend} runs still to come from round {last}" if pend else ""))
    print(f"  {r['counts']['feasible']} of {r['counts']['values']} values meet the limits in every table"
          + (f"; best: {_fmt_values(best['values'])} (score {best['score']:.4g})" if best else ""))
    return EXIT_OK


COMMANDS.update({"rank": cmd_rank, "next": cmd_next, "status": cmd_status, "pool": cmd_pool})


# ------------------------------------------------------------------ L4: submit / wait / loop / demo / demo-sim

def cmd_submit(a: argparse.Namespace) -> int:
    from svcore import launcher as L
    s = _load(a.study)
    if not a.here and (said := study_far.runs_here(s, "--here")):
        return _err(said)
    try:
        dry = L.submit(s, a.round, dry_run=True)
        say = _say(a)
        say(f"Round {dry['round']}: {dry['submitted']} runs; the launcher command ({dry['mode']} mode, in {dry['cwd']}):")
        say("  " + dry["command_text"])
        for w in dry.get("warnings") or []:
            say("  Note: " + w)
        if not _agreed(a):
            return EXIT_ERROR
        s = studies_load(a.study)
        from svcore import loop
        r = loop.send(s, lambda: L.submit(s, a.round, wait=False, clean=a.clean))
    except L.LauncherError as e:
        return _err(str(e))
    if a.json:
        print(json.dumps(r, ensure_ascii=False, default=str))
        return EXIT_OK if r["exit_code"] in (0, None) else EXIT_FAILED
    print(f"Submitted; log: {r['log']}" + ("" if r["exit_code"] in (0, None) else f" - the launcher exited with {r['exit_code']}"))
    return EXIT_OK if r["exit_code"] in (0, None) else EXIT_FAILED


def _say(a: argparse.Namespace) -> Callable[[str], None]:
    """Progress in words: on stderr with --json, so stdout is the JSON answer alone."""
    return lambda text: print(text, file=sys.stderr if a.json else sys.stdout, flush=True)


def _agreed(a: argparse.Namespace) -> bool:
    """The user's yes to running the study file's command: --yes, or asked in a terminal."""
    if not a.yes:
        answer = ""
        if sys.stdin.isatty():
            try:
                answer = input("Run it? [y/N] ")
            except EOFError:                 # no one to answer (Windows' NUL reads as a terminal)
                answer = ""
        if answer.strip().lower() not in ("y", "yes"):
            _err("Not run: add --yes to run the command without asking (it comes from the study file).")
            return False
    return True


def studies_load(path: str):
    return _load(path)


def _reached(s: Any) -> List[str]:
    """After a round: how many combinations meet every limit, or how far the nearest is from each."""
    from svcore import reach, sweeps_common
    try:
        return reach.lines(reach.of(sweeps_common.rank(s, detail=True)))
    except sweeps_common.StudyError:
        return []


def _print_status(st: dict, say: Callable[[str], None] = print) -> None:
    c = st["counts"]
    say(f"Round {st['round']}: done {c['done']}, failed {c['failed']}, running {c['submitted']}, missing {c['missing']}"
          + (f" ({st['duplicates']} duplicate results counted once)" if st["duplicates"] else ""))


def cmd_wait(a: argparse.Namespace) -> int:
    from svcore import launcher as L
    s = _load(a.study)
    try:
        code, st = L.wait(s, a.round, timeout=a.timeout)
    except L.LauncherError as e:
        return _err(str(e))
    if a.json:
        print(json.dumps(st))
    else:
        _print_status(st)
        if code == EXIT_TIMEOUT:
            print("Timed out.")
    return code


def _local(s, on: bool) -> None:
    if on and not s.launcher.local_workers and s.launcher.run_as != "wrapper":   # a wrapper already runs here
        from svcore import launcher as L
        s.launcher.local_workers = L.cores_default()


def cmd_loop(a: argparse.Namespace) -> int:
    from svcore import ran_before
    from svcore.launcher import LauncherError
    if a.on:
        return study_far.loop_on(a, _load(a.study), _agreed)
    if said := study_far.runs_here(_load(a.study)):
        print(f"note: {said} --on: there.", file=sys.stderr)
    if not a.yes:                            # E3: as study submit - it runs the programs the study file names
        s = _load(a.study)
        print("study loop runs this command, round after round, until the study's stop"
              + (f" (at most {a.max_rounds} rounds)" if a.max_rounds else "")
              + (f" ({a.rounds} rounds)" if a.rounds else f" ({a.total_runs} runs in all)" if a.total_runs else "") + f", in {s.folder}:\n  "
              + (" ".join(s.launcher.submit) or "(the study has no command yet)"), file=sys.stderr if a.json else sys.stdout)
        if not _agreed(a):
            return EXIT_ERROR
    try:
        with _runner(a.study), ran_before.again(getattr(a, "again", False)):
            why: List[str] = []
            code = _loop(a, why)
    except LauncherError as e:
        return _err(str(e))
    if a.json and why != ["error"]:
        from svcore import loop
        from .study_build import answer_of
        s = _load(a.study)
        print(json.dumps({"study": s.path, "round": s.history[-1].round if s.history else 0, "stopped": why[0] if why else "max_rounds", "exit_code": code,
                          "rounds": loop.counted_points(s), **answer_of(s)}, ensure_ascii=False, default=float))
    return code


def _loop(a: argparse.Namespace, ended: List[str]) -> int:
    """The rounds; `ended` gets why they stopped (empty: --max-rounds)."""
    from svcore import launcher as L
    from svcore import study as studies
    from svcore.sweeps_common import StudyError
    from svcore import loop, night, study_lock
    from svcore.launch import pace
    code = EXIT_OK
    rounds, elsewhere, limit = 0, False, a.max_rounds
    began: Optional[int] = None                    # the study's last round before this loop: "runs in all" counts from it
    plan = None                                    # SWP-5: so many rounds, or so many runs in all
    t0 = time.time()
    say = _say(a)
    halted = lambda s: bool(loop._STOP.get(loop._key(s)))            # noqa: E731 - study-stop, from another program
    while limit is None or rounds < limit:
        # MS-1: as the app's round does - a weighted goal's scales measured once and kept, the stop target tied to its goal
        try:
            loop.before_round(_load(a.study))                     # the app's own gate: an error of the study, or no program here, sends nothing
            s = loop.keep_target(loop.keep_scales(_load(a.study)))
            plan = loop.round_plan(s, a.rounds, a.total_runs)
            limit = limit or loop.round_limit(s, a.rounds or (100_000 if a.total_runs else None))    # (never for ever: MAX_ROUNDS_UNSAID)
            began = (s.history[-1].round if s.history else 0) if began is None else began
            most = loop.combos_left(s, plan, began)
            if most == 0:
                loop.mark(s, stop="max_runs")
                ended.append("max_runs")
                say(f"Stopped: {STOP_WORDS['max_runs']}.")
                return code
            # EV8: the next round as the study chooses it (next.strategy: pool / near / genetic / external), or --strategy
            # B2: a round ended by Stop now - what did not run is sent again first (as run_round); MC adaptive: while
            # the leaders are not told apart, more samples for them, else the study's strategy (loop.propose_next)
            prop = loop.resend_stopped(s)
            if prop is not None:
                say(f"Round {prop['round']} was stopped: its {prop['runs']} runs that did not run are sent again.")
            else:
                with loop.to_send(), loop.at_most(most):
                    prop = loop.propose(s, manual={"complete": True}) if a.complete and not rounds else None
                    if elsewhere:
                        prop = loop.propose(s, manual={"elsewhere": True})
                    elif prop is None or prop["exhausted"]:
                        prop = loop.propose_next(s, a.strategy)
            if _held(prop):
                say(_held(prop))
            if elsewhere and prop["exhausted"]:              # nowhere else is left: the best stands
                loop.mark(s, stop="converged")
                ended.append("converged")
                say(f"Stopped: {STOP_WORDS['converged']}.")
                return code
            if prop["exhausted"] or not prop["runs"]:
                say("Nothing else is left to propose." if prop.get("held") else "Nothing left to propose - every combination the conditions allow was run: type finer or wider values (study-set --column NAME=param:START:STEP:END), "
                    "or choose another way (study-set --strategy).")
                ended.append("exhausted")
                return EXIT_EXHAUSTED
            s = studies.load(a.study)
            study_lock.say_round(s.path, s.history[-1].round)
            _local(s, a.local)
            L.submit(s, wait=False, clean=a.clean, rerun=bool(prop.get("again")))
            told: List[int] = []

            def paused(_st: dict) -> None:                 # U6: said once, where someone may look in the morning
                p = night.read(L.round_dir(s, s.history[-1]))["paused"]
                if p and not told:
                    told.append(1)
                    say(f"Round {s.history[-1].round} is paused: its first {p['runs']} runs all failed alike ({p['said'] or 'exit code ' + str(p['exit'])}). "
                        "Go on anyway: study-stop STUDY --go-on. Stop: study-stop STUDY --now.")
            c, st = pace.wait(s, timeout=a.timeout, on_poll=paused)
            if a.max_rounds != 1 and not halted(s):         # V6: nobody is there to press *Run them again*
                more = loop.try_once_more(_load(a.study), st, a.timeout, paused)
                if more is not None:
                    c, st = more
                    say("Its failed runs were tried once more.")
            if (L._read_record(L.round_dir(s, s.history[-1])).get("halted")) == "disk_full":
                raise L.LauncherError(night.disk_full(s.folder))
        except (L.LauncherError, StudyError, OSError) as e:
            ended.append("error")
            return _err(night.disk_said(e, os.path.dirname(os.path.abspath(a.study))))      # (refused before the study was read: no s yet)
        rounds += 1
        _print_status(st, say)
        from svcore import whole
        for line in whole.failed_said(f) if (f := whole.failures(_load(a.study), st)) else []:
            say("  " + line)
        if c == EXIT_TIMEOUT:
            ended.append("timeout")
            return EXIT_TIMEOUT
        code = c if c == EXIT_FAILED else code
        # SX8: the round's point (the app's Rounds read it) and the study's own stop condition (next.stop; without
        # one: the best unchanged for two rounds) - --max-rounds only caps it
        s = loop.keep_scales(_load(a.study))
        loop.append_point(s, loop.measure(s))
        for line in _reached(s):
            say(line)
        if halted(s):
            loop.mark(s, stop="stopped")
            say("Stopped: asked by study-stop.")
            ended.append("stopped")
            return code
        why = loop.stop_reason(s, loop.counted_points(s), rounds, t0, plan)
        elsewhere = why == "converged" and rounds < limit and loop.check_due(s, loop.counted_points(s))
        if elsewhere:
            say("The best stayed for two rounds, and a better one is still expected: one round more, a part of it in other places.")
        elif why:
            ended.append(why)
            if loop.next_settings(s)["stop"] is not None or why == "no_solution" or plan:
                loop.mark(s, stop=why)
            looked = loop.checked(s, loop.counted_points(s)) if why == "converged" else None
            say(f"Stopped: {STOP_WORDS.get(why, why)}" + (f"; {looked['sets']} more combinations were checked, a part of them elsewhere, none better" if looked else "") + ".")
            return code
    if not a.max_rounds and not plan:                     # the study said no number: the ceiling ended it, and it is said
        loop.mark(_load(a.study), stop="max_rounds")
        ended.append("max_rounds")
        say(f"Stopped: {STOP_WORDS['max_rounds']}.")
    return code


END_WORDS = {"runs_ended": "every run's program ended", "results_in": "every run's result came back",
             "time_limit": "its time limit (status.timeout_s)", "queue_gone": "its runs left the farm's queue",
             "stopped": "Stop now"}
STOP_WORDS = {"converged": "the best no longer improves", "no_solution": "no solution was found - no combination meets every limit, and the last rounds came no nearer", "target": "the goal's value was reached",
              "max_rounds": "the rounds the study allows were run", "max_runs": "the runs the study allows were run",
              "time": "the time the study allows is over"}


def cmd_demo(a: argparse.Namespace) -> int:
    from svcore import demo
    from svcore.launcher import LauncherError
    try:
        s, kept = demo.reset(a.study)
        if kept:
            print(f"The runs of before are kept in {kept}.", flush=True)
        ref = demo.reference(s)
        print(f"The full grid: {ref['values_count']:,} values x their runs = {ref['runs']:,} runs; its optimum "
              f"{ref['score']:.4f} at {_fmt_values(ref['values'])} ({ref['seconds']:.2f} s in-process)", flush=True)

        def line(out: dict) -> None:
            pt = out.get("point") or {}
            gap = pt.get("gap_pct")
            print(f"round {out['round']:>2}: {out['runs']:>4} runs ({out['candidates']} values), total {pt.get('runs', 0):>5}, "
                  f"best {pt.get('best') if pt.get('best') is None else format(pt['best'], '.4f')}, "
                  f"gap {'-' if gap is None else format(gap, '.2f') + ' %'}", flush=True)

        code = demo.run_until(s, a.max_rounds, on_round=line)
        p = demo.progress(demo.prepare(a.study))
    except LauncherError as e:
        return _err(str(e))
    if a.json:
        print(json.dumps(p))
    print(demo.sentence(p))
    return code


def cmd_demo_sim(a: argparse.Namespace) -> int:
    """One run of the demo simulator: the sim.py the parameters file names (else the bundled one)."""
    import importlib.util
    import os
    try:
        with open(a.params, encoding="utf-8") as f:
            sim_path = json.load(f).get("sim")
    except (OSError, ValueError) as e:
        return _err(f"{a.params}: {e}")
    if not sim_path or not os.path.isfile(sim_path):
        sim_path = os.path.join(_examples_dir(), "smart_sweep_demo", "sim.py")
    spec = importlib.util.spec_from_file_location("sv_demo_sim", sim_path)
    if spec is None or spec.loader is None:
        return _err(f"The demo simulator {sim_path} could not be loaded.")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.run(a.params)
    return EXIT_OK


def _examples_dir() -> str:
    from svcore.study_cases import examples_dir
    return examples_dir()


def cmd_example(a: argparse.Namespace) -> int:
    """SX8: a guided example of running from the app, written into a folder - then `study loop <its study> --local`."""
    import os
    from svcore import study_cases
    if a.name is None:
        print("\n".join(study_cases.names()))
        return EXIT_OK
    if a.name not in study_cases.CASES:
        return _err(f"No example '{a.name}'. The examples: {', '.join(study_cases.CASES)}.")
    if not a.out:
        return _err("Give the folder to write the example to: --out <folder> (what is in it is moved aside).")
    try:
        r = study_cases.make(a.name, os.path.join(_examples_dir(), "run_envelope"), a.out)
    except OSError as e:
        return _err(f"Could not write the example to {a.out}: {e}")
    r.pop("source")
    if a.json:
        print(json.dumps(r))
    else:
        if r["kind"] == "table":
            print(f"The table: {r['path']}\nOpen it in Signal Viewer: Sweeps > I have results > Open files or a folder…")
        else:
            print(f"The study: {r['path']}\nRun it: signalviewer-cli study loop \"{r['path']}\" --yes --local --max-rounds 1, "
                  "then again without --max-rounds (until its stop)")
    return EXIT_OK


def _takes_argv(fn: Callable) -> bool:
    """main(argv) - one argument (or an optional one): the wrapper's own way. Another main (e.g. main(state, out) of
    an optimizer) is the script's business: it runs as __main__."""
    import inspect
    try:
        ps = list(inspect.signature(fn).parameters.values())
    except (TypeError, ValueError):
        return False
    return len(ps) == 1 and ps[0].kind in (ps[0].POSITIONAL_ONLY, ps[0].POSITIONAL_OR_KEYWORD)


def _has_main_argv(path: str) -> bool:
    """Does the file define, at its top level, main(argv) - one positional argument? Read from its text (ast), so the
    question does not run the script. A file that cannot be parsed runs as __main__ and gives Python's own error."""
    import ast
    try:
        with open(path, "rb") as f:
            tree = ast.parse(f.read(), filename=path)
    except (OSError, SyntaxError, ValueError):
        return False
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == "main":
            ar = node.args
            return len(ar.posonlyargs) + len(ar.args) == 1 and not ar.kwonlyargs and not ar.vararg and not ar.kwarg
    return False


def cmd_wrap(a: argparse.Namespace) -> int:
    """A Python script run here (a sweep wrapper, a run, an optimizer, a merge - no Python of the user's needed): its
    main(argv) when it has one, else the script as __main__."""
    import importlib.util
    import os
    import runpy
    if not os.path.isfile(a.script):
        return _err(f"The wrapper {a.script} was not found: check the path in the study's run command.")
    # RB-1: the file is read, not run, to see whether it has main(argv) - importing it to look ran a plain script (no
    # main, no __main__ guard) once on import and again as __main__: a simulation twice per run, the first with our argv
    old = sys.argv
    sys.argv = [a.script, *a.args]
    try:
        if _has_main_argv(a.script):
            spec = importlib.util.spec_from_file_location("sv_sweep_wrapper", a.script)
            if spec is None or spec.loader is None:
                return _err(f"The wrapper {a.script} could not be loaded (a .py file is expected).")
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            main_fn = getattr(mod, "main", None)
            if callable(main_fn) and _takes_argv(main_fn):
                return int(main_fn(list(a.args)) or 0)
            return EXIT_OK      # main was replaced while the file ran: it has run, do not run it again
        runpy.run_path(a.script, run_name="__main__")
    except SystemExit as e:              # as Python ends: sys.exit() is a success, sys.exit("why") prints why and fails
        if e.code is not None and not isinstance(e.code, int):
            print(e.code, file=sys.stderr)
            return 1
        return int(e.code or 0)
    finally:
        sys.argv = old
    return EXIT_OK


def cmd_merge(a: argparse.Namespace) -> int:
    """EV4 / B2: the round's results merged now (the merge program too, when the study has one) and its report - a round
    still running (or stopped) too: a snapshot of what is there (partial); the round's own merge still runs at its end."""
    from svcore import launcher as L
    s = _load(a.study)
    try:
        rep = L.merge(s, a.round)
    except L.LauncherError as e:
        return _err(str(e))
    failed = rep["failed"]
    if a.json:
        print(json.dumps(rep))
    else:
        print(f"Round {rep['round']}: sent {rep['sent']}, back {rep['back']}, failed {len(failed)}"
              + (f" ({rep['timed_out']} over their time limit)" if rep["timed_out"] else "")
              + f", missing {rep['missing']}, rows of no run {rep['unmatched']}, duplicate rows {rep['duplicates']}")
        if rep["outputs_missing"]:
            print("Outputs no row has: " + ", ".join(rep["outputs_missing"]))
        if rep.get("partial"):
            print("Partial: the round has not ended - merged on what is there now; its own merge runs when it ends.")
        elif rep.get("ended"):
            print(f"The round ended: {END_WORDS.get(rep['ended']['reason'], rep['ended']['reason'])}.")
        if rep.get("kept"):
            print(f"Read before, their files have moved aside since: {rep['kept']['n']}" + (f" (kept in {rep['kept']['where']})" if rep["kept"]["where"] else "") + ".")
        if rep.get("no_result_count"):
            more = rep["no_result_count"] - len(rep["no_result"])
            print(f"Runs without a result ({rep['no_result_count']}): " + ", ".join(rep["no_result"]) + (f" and {more} more" if more > 0 else ""))
        sk = rep.get("skipped") or {}
        if sk.get("rows"):
            print(f"Skipped {sk['rows']} empty line(s) or row(s) of empty cells: "
                  + "; ".join(f"{w['file']} line {', '.join(map(str, w['lines']))}" for w in sk["where"]))
    return EXIT_OK if not failed and not rep["missing"] else EXIT_FAILED


def cmd_running(a: argparse.Namespace) -> int:
    """What runs in the background on this computer, and what the app's *Runs* window can change of it."""
    jobs = _loops()[1].jobs
    try:
        if a.computer_cores is not None:
            jobs.set_computer(None if a.computer_cores == "default" else int(a.computer_cores))
        if a.at_end_run and not a.yes:
            return _err("This command will be run on this computer whenever a study ends: add --yes to set it.")
        if a.notices or a.at_end_run is not None:
            jobs.set_told(None if a.notices is None else a.notices == "on", a.at_end_run)
        what: Dict[str, object] = {}
        if a.runs is not None:
            what["at_once"] = None if a.runs == "rule" else int(a.runs)
        if a.cores_per_run is not None:
            what["cores_per_run"] = a.cores_per_run
        if a.priority:
            what["priority"] = a.priority
        if a.pause or a.go_on:
            what["paused"] = bool(a.pause)
        if what or a.stop or a.stop_now:
            now = jobs.view()["running"]
            file = os.path.normcase(os.path.abspath(a.id)) if a.id else ""
            meant = [x for x in now if a.id in (x["id"], x["study"], x.get("name")) or file == os.path.normcase(x["study"])] if a.id else now[:1] if len(now) == 1 else []
            if len(meant) > 1:
                return _err(f"{len(meant)} studies are named {a.id}: say which by its id - " + ", ".join(f"{x['id']} ({x['study']})" for x in meant) + ".")
            e = meant[0] if meant else None
            if e is None:
                return _err("Say which study: its id, as study-running lists it." if now else "Nothing runs in the background.")
            if e.get("begin") and (a.go_on or a.stop or a.stop_now):
                jobs.change(e["id"], {"begin": "now" if a.go_on else "never"})
            if what:
                jobs.change(e["id"], what)
            if (a.stop or a.stop_now) and not e.get("begin"):
                if os.path.isfile(e["study"]):
                    _loops()[1].stop(studies_load(e["study"]), now=a.stop_now)
                else:                                # (renamed or deleted since: its manager hears it by its lock)
                    _loops()[1].study_lock.ask_stop(e["study"], a.stop_now)
    except ValueError as e2:
        return _err(str(e2))
    if a.history:
        ran = _loops()[1].told.history(a.id or "")
        if a.json:
            print(json.dumps({"history": ran}, ensure_ascii=False, default=str))
            return EXIT_OK
        for x in ran:
            at, took = float(x["ended_at"]), max(0, float(x["ended_at"]) - float(x.get("began") or x["ended_at"]))
            print(f"{time.strftime('%Y-%m-%d %H:%M', time.localtime(at))}  {x.get('name')}: {x.get('how')}, {took / 60:.0f} min, {x.get('runs') or 0} runs"
                  + (f" ({x['failed_runs']} failed)" if x.get("failed_runs") else "") + (f", best {x['best']}" if x.get("best") else ", no combination met the limits" if x.get("none_met") else "")
                  + (f" - {x['error']}" if x.get("error") else "") + f"  [{x.get('study')}]")
        if not ran:
            print("Nothing ran in the last 30 days" + (f" with {a.id} in its name or folder." if a.id else "."))
        return EXIT_OK
    out = {**jobs.view(), "computers": _loops()[1].remote.view()}
    if a.json:
        print(json.dumps(out, ensure_ascii=False, default=str))
        return EXIT_OK
    c = out["computer"]
    print(f"This computer: {c['cores']} of {c['of']} cores for runs; {out['used']} used now.")
    print(f"When a study ends: a notice {'on' if c['tell'] else 'off'}" + (f", then: {c['command']}" if c["command"] else "") + ".")
    for e in out["running"]:
        if e.get("begin"):
            b = e["begin"]
            print(f"  {e['id']}  {e.get('name')}: waits " + (f"until {time.strftime('%Y-%m-%d %H:%M', time.localtime(b['at']))}" if b.get("at") else f"for {b.get('name')} to end")
                  + " (--go-on: begin now, --stop-now: take it back)")
            continue
        print(f"  {e['id']}  {e.get('name')}: {e['state']}, round {e.get('round') or 0}, {e.get('done') or 0} of {e.get('sent') or 0} done, "
              f"runs at once {e.get('at_once') or 'by the rule'} x {e.get('cores_per_run') or 1} core(s), priority {e.get('priority')}")
    for e in out["ended"]:
        print(f"  {e['id']}  {e.get('name')}: ended ({e.get('how')})" + (f" - {e['error'].splitlines()[0]}" if e.get("error") else ""))
    if not out["running"]:
        print("Nothing runs in the background.")
    study_far.say_running(out["computers"])
    return EXIT_OK


def cmd_pack(a: argparse.Namespace) -> int:
    from svcore import study_pack
    _load(a.study)                                  # (said as for every command when it cannot be read)
    try:
        got = study_pack.pack(a.study, None, a.out, not a.no_results)
    except (OSError, ValueError) as e:
        return _err(f"The study could not be packed: {e}")
    if a.json:
        print(json.dumps(got, ensure_ascii=False))
        return EXIT_OK
    print(f"{got['path']}: {got['files']} files, {got['bytes'] / 1e6:.3g} MB" + (" (without results)" if a.no_results else ""))
    for x in got["not_in"]:
        print(f"  not in it: {PACK_SAID[x['code']].format(**x)}")
    for p in got["only_here"]:
        print(f"  only on this computer: {p}")
    return EXIT_OK


PACK_SAID = {"missing": "{path} was not found", "file_outside": "{path} (outside the study's folder)", "program_folder": "the program's folder {path}",
             "results_folder": "the results folder {path} - in the copy new rounds go beside the study", "results_outside": "the result files in {path}",
             "round_folder_outside": "round {round}'s folder {path}", "round_folder_gone": "round {round}'s folder {path}, which is not there"}


COMMANDS.update({"pack": cmd_pack, "running": cmd_running, "merge": cmd_merge, "submit": cmd_submit, "wait": cmd_wait, "loop": cmd_loop, "demo": cmd_demo, "demo-sim": cmd_demo_sim, "wrap": cmd_wrap,
                 "example": cmd_example})


HELPS = {
    "running": "the studies that run in the background on this computer, and how: runs at once, cores per run, priority, pause, stop",
    "pack": "one zip of a study to send - its file, programs, templates and results, with paths from its own folder; "
            "what could not go in is listed (--no-results: without the rounds)",
    "rank": "a study's values ranked over its tables (each value's worst case or the Pareto front)",
    "next": "write the next round near the best (W15) and add it to the study's history",
    "status": "a study's rounds, its proposals' states and the best value so far",
    "submit": "send a round to the study's launcher command (it runs the user's programs: --yes to run without asking)",
    "wait": "wait for a round's results to come back (exit 4: some failed, 5: timed out)",
    "loop": "run the study round after round until its stop condition (next.stop) - headless run until done (it runs the "
            "user's programs: --yes to run without asking)",
    "demo": "the smart-sweep demo study round after round, with the gap to the full-grid optimum",
    "merge": "merge a round's results now (the merge program too) and its check: sent, back, failed, missing - a round "
             "still running too (a snapshot: partial, the runs without a result listed)",
    "pool": "the envelope (the space) as a pool: its sets and runs, how many are left, what a round would take",
    "example": "a guided example study of running from the app, written fresh into a folder (no name: the list)",
    "demo-sim": "one run of the demo simulator (a parameters file)",
    "wrap": "run a Python script (a wrapper, a run, an optimizer, a merge) with this program's own Python",
}


def add_commands(sub, prefix: str = "") -> None:
    """Every study command on a subparsers object - `study` itself, and `signalviewer-cli` as `study-<name>` (SX10:
    so each is an MCP tool too, made from the same parser)."""
    def add(name: str):
        p = sub.add_parser(prefix + name, help=HELPS[name], description=HELPS[name])
        p.set_defaults(fn=COMMANDS[name])
        return p
    for name in ("rank", "next", "status", "submit", "wait", "loop", "demo", "merge"):
        p = add(name)
        p.add_argument("study", help="the .svstudy.json file")
        p.add_argument("--json", action="store_true", help="print JSON (the API's shape) instead of text")
        if name == "rank":
            p.add_argument("--csv", help="also write the ranking table to this CSV")
        if name == "next":
            p.add_argument("--missing", action="store_true", help="instead: a round of the scenarios the sets that ran "
                           "some scenarios miss (each set completed in every scenario combination of its table)")
            p.add_argument("--complete", action="store_true", help="instead: only the runs that complete combinations which were never "
                           "sent a scenario value added since, the best so far first, ten at a time (a round as usual has them beside its own)")
            p.add_argument("--left", action="store_true", help="instead: every combination typed that no round was sent for yet (very many: "
                           "the next spread of them, and how many are left in all)")
            p.add_argument("--around", metavar="best|A=1,B=2", help="instead: look closer around one combination only - each input half way to "
                           "what was run beside it, also at values not typed; nothing left there: it says so (exit 3)")
            p.add_argument("--not", dest="without", metavar="INPUT,...", help="with --around: inputs that are not moved (kept for the next time; "
                           "--not \"\": all are moved again)")
            p.add_argument("--dry-run", action="store_true", help="with --around or --left: only say what it would run")
            p.add_argument("--elsewhere", action="store_true", help="instead: a round that checks that no other place is better - a part of it far "
                           "from everything tried, a part in the other good places")
            p.add_argument("--steady", action="store_true", help="instead: is the best steady? Each parameter a little to both sides (5 %% unless "
                           "next.steady says otherwise), then some together; the answer is in study-show")
            p.add_argument("--samples", action="store_true", help="instead: Monte Carlo - a round of more samples (the "
                           "next seeds) for the leading sets only, to tell the best from the runner-up")
        if name in ("next", "loop"):
            p.add_argument("--again", action="store_true", help="also send the runs that came back already in a round that is not counted "
                           "(default: they are said and not sent)")
        if name in ("submit", "wait", "merge"):
            p.add_argument("--round", type=int, help="the round (default: the last)")
        if name in ("submit", "loop"):
            p.add_argument("--yes", action="store_true", help="run the study's command without asking (it runs the user's programs)")
        if name == "submit":
            p.add_argument("--here", action="store_true", help="on this computer, also when the study is set to run on another one")
        if name in ("wait", "loop"):
            p.add_argument("--timeout", type=float, help="seconds per round (default: the study's status.timeout_s)")
        if name in ("loop", "demo"):
            p.add_argument("--max-rounds", type=int, help="stop after this many rounds")
        if name == "loop":
            how = p.add_mutually_exclusive_group()
            how.add_argument("--rounds", type=int, metavar="N", help="exactly N rounds, also when the best no longer improves "
                             "(a target and hours still stop; default: the study's next.run)")
            how.add_argument("--total-runs", type=int, metavar="N", help="N runs in all, the last round smaller (whole combinations)")
        if name == "loop":
            p.add_argument("--complete", action="store_true", help="first a round of only the runs that complete combinations which were "
                           "never sent a scenario value added since")
            p.add_argument("--on", metavar="COMPUTER", help="start it on another computer of your list (study-computers) and return: it goes on there; "
                           "study-running shows it, study-stop stops it")
            p.add_argument("--local", action="store_true", help="run on this PC (local_workers), not the launcher")
            p.add_argument("--strategy", choices=["pool", "left", "near", "genetic", "external", "manual"],
                           help="how the next rounds are chosen (default: the study's next.strategy; none: near the best)")
        if name in ("submit", "loop"):
            p.add_argument("--clean", action=argparse.BooleanOptionalAction, default=None,
                           help="empty the results folder (the files its pattern finds) before each round; "
                                "default: as the study's results.clean says (always: yes; ask, never: no)")
    p = add("pack")
    p.add_argument("study", help="the .svstudy.json file")
    p.add_argument("out", help="the zip to write")
    p.add_argument("--no-results", action="store_true", help="the study as before its first round: no rounds, no results")
    p.add_argument("--json", action="store_true", help="print JSON (the API's shape) instead of text")
    p = add("running")
    p.add_argument("id", nargs="?", help="the study to change: its id (the list shows it), name or file; not needed when one runs")
    p.add_argument("--priority", choices=["first", "normal", "free"], help="first: takes what it needs; free: only what nobody else uses")
    p.add_argument("--runs", metavar="N|rule", help="runs at once (saved in the study too); rule: the cores are shared")
    p.add_argument("--cores-per-run", type=int, metavar="N", help="cores one run uses (saved in the study too)")
    p.add_argument("--pause", action="store_true", help="start no new run (those that run finish)")
    p.add_argument("--go-on", action="store_true", help="start runs again; a study that waits to begin begins now")
    p.add_argument("--stop", action="store_true", help="stop after the round")
    p.add_argument("--stop-now", action="store_true", help="end its runs now")
    p.add_argument("--computer-cores", metavar="N|default", help="the cores of this computer that are for runs (default: every core but one)")
    p.add_argument("--history", action="store_true", help="what ran in the last 30 days: when, how long, how it ended, the best (ID: words of its name or folder)")
    p.add_argument("--notices", choices=["on", "off"], help="a notice of the operating system when a study ends and the app is closed or not in sight")
    p.add_argument("--at-end-run", metavar="COMMAND", help="a command run when a study ends (not when you stop it); it is told SV_STUDY, SV_STUDY_NAME, "
                                                           "SV_ENDED, SV_BEST (on Windows write them in quotes: \"%%SV_STUDY%%\"). Needs --yes; \"\": none")
    p.add_argument("--yes", action="store_true", help="with --at-end-run: it may be run")
    p.add_argument("--json", action="store_true", help="print JSON (the API's shape) instead of text")
    p = add("pool")
    p.add_argument("study", help="the .svstudy.json file")
    p.add_argument("--json", action="store_true", help="print JSON (the API's shape) instead of text")
    p.add_argument("--pick", choices=["all", "first", "spread", "where"], help="what a round would take from the envelope")
    p.add_argument("--n", type=int, help="how many sets to take (first, spread; where: at most)")
    p.add_argument("--where", help="take where this expression over the inputs holds, e.g. \"Kd > 10 and wind == 5\"")
    p.add_argument("--preview", type=int, default=10, help="sets to print of what would be taken (default 10)")
    p = add("example")
    p.add_argument("name", nargs="?", help="the example's name (without one: list them)")
    p.add_argument("--out", help="the folder to write it to (what is in it is moved aside, to <folder>_old_<date>)")
    p.add_argument("--json", action="store_true", help="print JSON (the API's shape) instead of text")
    from .study_agents import add_agent_commands       # SX10: set / show
    add_agent_commands(sub, prefix, COMMANDS)
    study_far.add_commands(sub, prefix)
    p = add("demo-sim")
    p.add_argument("params", help="one run's parameters file (JSON)")
    p = add("wrap")
    p.add_argument("script", help="the sweep wrapper (.py)")
    p.add_argument("args", nargs=argparse.REMAINDER, help="the wrapper's own arguments")


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="study", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_commands(ap.add_subparsers(dest="cmd", required=True))
    return ap


def main(argv: Optional[List[str]] = None) -> int:
    from .cli import _utf8_streams    # Windows consoles: UTF-8 output (the 1.26.0 CI failure)
    _utf8_streams()
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["_manage"]:       # the app's own manager process (svcore/launch/manager.py): not a command of the user's
        demo, loop = _loops()
        return loop.manage(argv[1], argv[2] if len(argv) > 2 else "", {"demo": demo.measure}, far=argv[3:4] == ["far"])
    if argv[:1] == ["_far"]:          # another computer asks, by SSH (svcore/launch/remote.py)
        return study_far.there(argv[1:])
    if argv[:1] == ["_told"]:         # what is said when a study ends (svcore/launch/told.py)
        return _loops()[1].told.main()
    a = parser().parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
