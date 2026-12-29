"""SF-2 (I1): the help beside a field - what goes here in one sentence, one example made of the study's own columns and
program, the common mistake, and what *Put it in* writes. The page says the words by `code` and `args`; the English here
is the command line's (and what the page's own words were written from).

    help_for(study, "values", "azimuth") -> {field, column, code, args, what, example, becomes, mistake, put}
    put     the value for the field itself; None when there is nothing to put in
    example what one writes, in the written form ({{...}} and all)
    becomes SWP-4: what it turns into for run 1 of this study (launch/sample.py); "" where nothing turns into anything
"""
from __future__ import annotations

import re
from typing import Any, Callable, Dict, List, Optional, Tuple

from svcore import command_reader as cr
from svcore import study_edit as se
from svcore import values_reader
from svcore.launch import sample

Study = Dict[str, Any]
# field: (what goes here, the common mistake)
WORDS: Dict[str, Tuple[str, str]] = {
    "values": ("The values of {column} to run: a list, or from - to with a step.", "20-80 alone does not say in which step to go."),
    "scenario_values": ("Every value of {column} the answer must hold in; each chosen combination is run in all of them.", "One value alone means the answer is known for that value only."),
    "name": ("The input's name, exactly as the program knows it.", "Another spelling than the program's: it would not know the value is for it."),
    "role": ("What is {column}? A parameter to tune (one best value is looked for), a scenario (must hold in all), a design option (each at its own best), or a result your program writes.", "A wind is seldom chosen: it is there, and the answer must hold in it."),
    "file": ("Only when {column} is a field inside a file the program reads: that file, as the program is given it.", "Left empty for an input sent by its name alone."),
    "at_least": ("The least {column} that is still good. Judges the results; it does not change what is run.", "To change what is run, change the values to run."),
    "at_most": ("The most {column} that is still good. Judges the results; it does not change what is run.", "To change what is run, change the values to run."),
    "optimize": ("What is better for {column}: smallest or largest.", "A requirement that only has to be met is a limit, not something to make smallest."),
    "weight": ("How much {column} counts beside the other results: 2 counts twice as much as 1.", "Only matters when two results or more are optimised."),
    "judge": ("How a combination is judged over {scenarios}: by the worst of them, or by their average.", "By the average, a combination may fail in one of them and still win."),
    "conditions": ("Which combinations may run at all, one condition per line, on the inputs.", "A condition on a result goes to the limits: it is not known before the run."),
    "links": ("Inputs that change together: the first value of one with the first of the other.", "They must have the same number of values."),
    "program": ("The program one run starts, with its folder.", "The line you type in the terminal goes in the command, not here."),
    "program_folder": ("The folder you are in when you type the line in the terminal; names like ../model are counted from it.", "Not always the folder the program is in."),
    "command": ("One line that works, as you type it in the terminal. What changes from run to run is marked for you. {{{{results_dir}}}} is the results folder of this round, the round is in it already: stat/round_1, then stat/round_2.", "A number or a folder left as typed is the same in every run: the runs write over each other."),
    "results_folder": ("Where the program writes its results; every round gets a folder of its own, and {{{{results_dir}}}} in the command is that folder, the round in it already.", "The folder must be the one the command tells the program."),
    "results_pattern": ("The names of the result files in that folder; * stands for any text.", "A log written there with the same ending is read as a result."),
    "workers": ("How many runs go at the same time on this PC.", "A program that writes a temporary file of a fixed name must run one at a time."),
    "time_limit": ("Seconds after which a run that has not ended is stopped and counts as failed.", "Too short, and slow but good runs are lost."),
    "round_size": ("How many combinations the next round tries; each is run in {scenarios}.", "The number of runs is larger: combinations times scenarios."),
    "stop_target": ("Stop when the best reaches this value.", "It is a value of what is optimised, not of an input."),
    "seeds": ("How many times each combination is run with other noise, or the seeds themselves.", "With one seed, a lucky run looks like a good set."),
}
FIELDS = tuple(WORDS)
_FOR_COLUMN = ("values", "scenario_values", "role", "file", "at_least", "at_most", "optimize", "weight")


def _cols(d: Study, *roles: str) -> List[str]:
    return [c["name"] for c in se.columns(d) if c["role"] in roles]


def example_values(c: Optional[Dict[str, Any]]) -> str:
    """Values round the one there is: 40 -> 20:10:60; with none, a range that reads by itself."""
    if c:
        r = values_reader.read(c["text"], words=True)
        if r["ask"] and r["ask"]["choices"]:                      # typed from - to: the same, with a step
            return r["ask"]["choices"][min(1, len(r["ask"]["choices"]) - 1)]["text"]
        if r["error"] and r["error"]["fix"]:
            return r["error"]["fix"]
        if r["kind"] == "list" and r["count"] == 1 and isinstance(r["last"], (int, float)):
            v = r["last"]
            if v:
                steps = values_reader.steps_for(min(v * 0.5, v * 1.5), max(v * 0.5, v * 1.5), whole=bool(r["whole"]))
                pick = next((s for s in steps if 5 <= s["count"] <= 12), steps[0] if steps else None)
                if pick:
                    return pick["text"]
            return "0, 5, 10"
        if r["text"] and (r["count"] or 0) > 1:
            return r["text"]
    return "20:10:80"


def _values(d: Study, c: Optional[Dict[str, Any]]) -> Tuple[str, Any]:
    text = example_values(c)
    r = values_reader.read(text, words=True)
    seen = ", ".join(str(v) for v in r["values"][:3]) + (f" ... {r['last']}" if (r["count"] or 0) > 3 else "")
    return f"{text} = {r['count']} values: {seen}" if r["kind"] == "range" else text, text


def _program(d: Study) -> str:
    from svcore import launcher
    sub = (d.get("launcher") or {}).get("submit") or []
    return cr.join(sub[:launcher._program_words(sub)]) if sub else "Program.exe"


def _command(d: Study, c: Any) -> Tuple[str, Any]:
    """The line as one writes it for this study: where to write, the run's number, the seed of a Monte Carlo study, the
    pairs."""
    seed = " -mc 1 -seed {{seed}}" if d.get("monte_carlo") else ""
    line = f"{_program(d)} -o {{{{results_dir}}}} -per {{{{run_index}}}}{seed} -perdata {{{{param_count}}}} {{{{param_pairs}}}}"
    return line, line


def _limit(op: str) -> Callable[[Study, Any], Tuple[str, Any]]:
    def f(d: Study, c: Any) -> Tuple[str, Any]:
        n = c["name"] if c else (_cols(d, "output") or ["miss"])[0]
        return f"30: only results with {n} {op} 30 are good", None          # the number is the user's: nothing to put in
    return f


def _conditions(d: Study, c: Any) -> Tuple[str, Any]:
    ps = [r for r in se.columns(d) if r["role"] == "param"]
    if len(ps) > 1:
        return f"{ps[0]['name']} * {ps[1]['name']} < 3000", None
    return f"{ps[0]['name'] if ps else 'azimuth'} < 60", None


def _folder(d: Study, c: Any) -> Tuple[str, Any]:
    f = ((d.get("launcher") or {}).get("workdir") or {}).get("folder")
    return (f, None) if f else (r"C:\Tools\MySim\bin", None)


_EXAMPLES: Dict[str, Callable[[Study, Any], Tuple[str, Any]]] = {
    "values": _values,
    "scenario_values": lambda d, c: (c["text"], c["text"]) if c and (c["count"] or 0) > 1 else ("0, 5, 10", "0, 5, 10"),
    "name": lambda d, c: (c["name"] if c else "azimuth", None),
    "role": lambda d, c: ("azimuth is chosen; the wind must hold in all its values; miss is a result", None),
    "file": lambda d, c: next(((f, f) for f in ((d.get("launcher") or {}).get("sources") or {}).values()), ("../model/config.xml", None)),
    "at_least": _limit(">="),
    "at_most": _limit("<="),
    "optimize": lambda d, c: (f"{(c or {}).get('name') or 'miss'}: smallest", "min"),
    "weight": lambda d, c: ("3", None),
    "judge": lambda d, c: ("worst", "worst"),
    "conditions": _conditions,
    "links": lambda d, c: (" + ".join(_cols(d, "param")[:2] or ["kp", "ki"]), None),
    "program": lambda d, c: (_program(d), None),
    "program_folder": _folder,
    "command": _command,
    "results_folder": lambda d, c: ("{{program_dir}}/stat/round_{{round}}", "{{program_dir}}/stat/round_{{round}}"),
    "results_pattern": lambda d, c: ("result_*.csv", "*.csv"),
    "workers": lambda d, c: ("4", 4),
    "time_limit": lambda d, c: ("60", 60),
    "round_size": lambda d, c: ("20", 20),
    "stop_target": lambda d, c: (f"{(se.goal_terms(d) or [{'column': 'miss'}])[0]['column']} of 5", None),
    "seeds": lambda d, c: ("20, or 1:20", "1:20"),
}


def help_for(study: Study, field: str, column: str = "", path: str = "") -> Dict[str, Any]:
    """One field's help. ValueError for a field there is no help for. A column not in the study yet is fine: its name
    is being typed."""
    if field not in WORDS:
        raise ValueError(f"There is no help for '{field}' (there is for: {', '.join(FIELDS)}).")
    c = next((r for r in se.columns(study) if r["name"] == column), None)
    code = "scenario_values" if field == "values" and c and c["role"] in ("hold", "assume") else field
    held = _cols(study, "hold", "assume")
    args = {"column": column or ("this column" if code in _FOR_COLUMN else ""), "scenarios": ("every " + ", ".join(held)) if held else "every scenario",
            "columns": [r["name"] for r in se.columns(study)], "program": re.split(r"[\\/]", _program(study))[-1]}
    example, put = _EXAMPLES[code](study, c)
    what, mistake = WORDS[code]
    return {"field": field, "column": column or None, "code": code, "args": args, "what": what.format(**args), "example": example,
            "becomes": _becomes(study, field, put, path), "mistake": mistake, "put": put}


def _becomes(d: Study, field: str, put: Any, path: str) -> str:
    """What the written example turns into for run 1, by the code that makes a run's line and its folders."""
    if field == "command":
        return sample.line_of(d, cr.split(str(put))[0], path) or ""
    if field == "results_folder":
        return sample.results_of(d, str(put), path) or ""
    return ""
