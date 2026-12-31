"""`study-why`: why two runs of a study differ (svcore/which_input.py), from the command line."""
from __future__ import annotations

import argparse
import sys
from typing import Any, Callable, Dict, List

from svcore import study as studies
from svcore import which_input

from .study import EXIT_ERROR, EXIT_FAILED, EXIT_OK, _agreed
from .study_build import _out


def cmd_why(a: argparse.Namespace) -> int:
    """Why two runs differ: mixtures of the two (svcore/which_input.py). Without --runs: the answers kept."""
    s = studies.load(a.study)

    def lines(x: Dict[str, Any]) -> List[str]:
        w = which_input.said(x)
        shares = [f"  {r['label']}: " + ("not tried" if r["percent"] is None else r["text"]) for r in w["shares"]]
        proofs = [f"  {w['proofs'][r['role']]}: {x['output']} = {r['value']:g}" + "".join(f", {f['path']}" for f in r["files"])
                  for r in x.get("proofs") or [] if r["value"] is not None]
        return [w["head"], w["whose"], *([w["stale"]] if w["stale"] else []), *w["lines"], *shares, *proofs, "; ".join(w["facts"])]
    if not a.runs:
        kept = [which_input.looked(s, x) for x in which_input.answers(s)]
        _out(a, {"study": s.path, "answers": kept}, [t for x in kept for t in lines(x)] or ["Nothing was asked yet: say two runs with --runs 12,31."])
        return EXIT_OK
    try:
        runs = [{"run_index": int(k)} for k in a.runs.split(",")]
    except ValueError:
        raise ValueError(f"--runs takes two run numbers, such as 12,31 - not '{a.runs}'.") from None
    plan = which_input.plan(s, runs, output=a.output or "")
    got = which_input.shown(s, plan)
    num = which_input.number
    said = [f"A: run {got['a']['run_index']}, {plan.output} = {num(got['a']['value'], got['b']['value'])}",
            f"B: run {got['b']['run_index']}, {plan.output} = {num(got['b']['value'], got['a']['value'])}",
            "Inputs that differ: " + ("; ".join(f"{i['label']} {', '.join(map(num, i['a']))} -> {', '.join(map(num, i['b']))}" for i in got["inputs"]) or "none"),
            _runs(got)]
    if a.plan:
        _out(a, {"study": s.path, "plan": got}, said + ([got["refused"]["text"]] if got["refused"] else []))
        return EXIT_OK
    if got["count"]:
        if got["refused"]:
            raise ValueError(got["refused"]["text"])
        print("\n".join(said), file=sys.stderr if a.json else sys.stdout)
        if not _agreed(a):
            return EXIT_ERROR
    x = which_input.run(s, plan)
    x = which_input.looked(s, x)
    _out(a, {"study": s.path, "answer": x}, lines(x))
    return EXIT_FAILED if x["state"] in ("changed", "failed", "stopped") else EXIT_OK


def _runs(got: Dict[str, Any]) -> str:
    """How long it takes, and what may come on top."""
    if not got["count"]:
        return "No runs are needed."
    text = f"{got['count']} runs" + (f", about {round(got['seconds'])} s" if got["seconds"] else "")
    return text + (f", and up to about {got['more']} more {'if the results scatter' if got['random'] else 'to check the answer'}" if got["more"] else "")


def add_why(add: Callable[..., argparse.ArgumentParser]) -> None:
    """The command, as study_build registers its others."""
    p = add("why", cmd_why, "why two runs differ: runs mixtures of the two, each input swapped alone from both ends, and says which input carries the difference "
            "(2 runs for each input that differs and 2 more, and more to check a name or when the results scatter; it runs the user's program: --yes to run without asking); without --runs: the answers kept")
    p.add_argument("study", help="the .svstudy.json file")
    p.add_argument("--runs", metavar="A,B", help="two runs of the rounds by their numbers: 12,31")
    p.add_argument("--output", help="the output that differs (default: the goal)")
    p.add_argument("--plan", action="store_true", help="only say what differs between the two and how many runs it takes; nothing runs")
    p.add_argument("--yes", action="store_true", help="run the study's command without asking (it runs the user's programs)")
