"""W17: the one small placeholder engine of the launcher block - `{{name}}` filled from a run's values.

No Jinja, no new dependency: a placeholder is `{{ name }}` (spaces allowed); there are no loops or filters.
Values are escaped for the file format the template is written in:

* ``xml``  - & < > " ' as entities (a value is safe inside an element or an attribute);
* ``json`` - a whole JSON value, a text with its quotes: ``"Kp": {{Kp}}``, ``"wind": {{wind}}``; inside quotes the template has
  (``"out": "{{round_dir}}/{{run_id}}.csv"``, and ``"wind": "{{wind}}"`` of a study saved before): the inside of that string;
* ``raw``  - as it is (INI, plain text);
* ``arg``  - one argument of a command line (`render_args`): as raw, but a number written as the number it is - an
  integral one as an integer (`30`, not the `30.0` of the study's floats), any other repr-exact (it reads back to the
  same float).

An unknown placeholder is an error that names it and lists the names that are known.
"""
import json
import math
import numbers
import os
import re
from typing import Any, Dict, List, Mapping, Sequence
from xml.sax.saxutils import escape

# a column's name, whatever it holds (`feed rate [kg/s]`, `%flow`, a Hebrew one): a letter somewhere; not a piece of JSON or Python (quotes, `a: 1`)
PLACEHOLDER = re.compile(r"\{\{\s*(?=[^{}\"\n]*[^\W\d])(?![^{}\n]*:\s)([^\s{}\"\n](?:[^{}\"\n]*?[^\s{}\"\n])?)\s*\}\}")


class PlaceholderError(ValueError):
    pass


def ref(name: str) -> str:
    """The placeholder of a column: its name as it is, and one the braces cannot hold (a quote, a brace, `: `) with those characters as \\uXXXX."""
    plain = "{{" + name + "}}"
    m = PLACEHOLDER.fullmatch(plain)
    if m and m.group(1) == name and "\\" not in name:
        return plain
    return "{{" + "".join(c if c.isalpha() else f"\\u{ord(c):04x}" for c in name) + "}}"


def _name(m: "re.Match[str]") -> str:
    return re.sub(r"\\u([0-9a-f]{4})", lambda x: chr(int(x[1], 16)), m.group(1).strip())


def fmt_for(path: str) -> str:
    """The escaping a template file's name asks for: .xml -> xml, .json -> json, else raw."""
    ext = os.path.splitext(path)[1].lower()
    return "xml" if ext == ".xml" else "json" if ext == ".json" else "raw"


def _text(v: Any) -> str:
    if v is None:                                    # SX3: a parameter outside its branch - not applicable, empty
        return ""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float):
        return repr(v)
    return str(v)


def arg_text(v: Any) -> str:
    """A value as one command-line argument (A3): numbers without losing precision, an integral one as an integer."""
    if isinstance(v, bool) or not isinstance(v, numbers.Real):
        return _text(v)
    if isinstance(v, numbers.Integral):
        return str(int(v))
    f = float(v)
    # within 2**53 every integer is exact as a float: `30.0` is the 30 the user typed; beyond, repr keeps it exact
    return str(int(f)) if f.is_integer() and abs(f) < 2 ** 53 else repr(f)


def _escape(v: Any, fmt: str) -> str:
    if fmt == "arg":
        return arg_text(v)
    if fmt == "xml":
        return escape(_text(v), {'"': "&quot;", "'": "&apos;"})
    if fmt == "json":
        if v is None:
            return "null"
        if isinstance(v, bool):
            return "true" if v else "false"
        if isinstance(v, (int, float)):
            if isinstance(v, float) and not math.isfinite(v):
                raise PlaceholderError(f"{v} cannot be written in JSON.")
            return json.dumps(v)
        return json.dumps(str(v), ensure_ascii=False)[1:-1]
    return _text(v)


def names(template: str) -> List[str]:
    """The placeholders a template uses, each once, in order."""
    return list(dict.fromkeys(_name(m) for m in PLACEHOLDER.finditer(template)))


def render(template: str, values: Mapping[str, Any], fmt: str = "raw", where: str = "the template") -> str:
    """The template with every placeholder replaced; an unknown one is a PlaceholderError naming it."""
    unknown = [n for n in names(template) if n not in values]
    if unknown:
        known = ", ".join(sorted(values)) or "none"
        raise PlaceholderError(f"{where}: unknown placeholder {', '.join('{{' + u + '}}' for u in unknown)} "
                               f"(known here: {known}). Check the spelling against the table's column names.")
    if fmt == "json":
        return _render_json(template, values)
    return PLACEHOLDER.sub(lambda m: _escape(values[_name(m)], fmt), template)


def _render_json(template: str, values: Mapping[str, Any]) -> str:
    """JSON as a JSON writer writes it, whatever the value is: a place of its own gets the value whole ("PID" with its quotes, 4, true, null), one inside
    a string - `"run_{{run_id}}"`, or the `"wind": "{{wind}}"` of a study saved before - what it always gave: the value's text."""
    out: List[str] = []
    at, inside = 0, False
    for m in PLACEHOLDER.finditer(template):
        text = template[at:m.start()]
        out.append(text)
        inside ^= len(re.findall(r'(?<!\\)(?:\\\\)*"', text)) % 2 == 1
        v = values[_name(m)]
        if hasattr(v, "item"):
            v = v.item()
        out.append(json.dumps(v, ensure_ascii=False) if isinstance(v, str) and not inside else _escape(v, fmt="json"))
        at = m.end()
    return "".join([*out, template[at:]])


def render_args(args: Sequence[str], values: Mapping[str, Any], lists: Mapping[str, Sequence[str]] = {},
                where: str = "submit") -> List[str]:
    """A command line as an argument list (no shell): each argument rendered (`arg`: a value is never split or
    quoted - spaces, quotes and `;` stay inside its one argument); an argument that is exactly one list placeholder
    (`{{study_cli}}`, `{{param_pairs}}`) becomes several arguments."""
    out: List[str] = []
    for a in args:
        m = PLACEHOLDER.fullmatch(a.strip())
        if m and m.group(1).strip() in lists:
            out += list(lists[m.group(1).strip()])
            continue
        out.append(render(a, {**values, **{k: " ".join(v) for k, v in lists.items()}}, "arg", where))
    return out


def run_values(values: Dict[str, Any], run_id: str, table: str, round_no: int) -> Dict[str, Any]:
    """What a run's template may use: its columns (the table's own names) and run_id, table, round."""
    return {**values, "run_id": run_id, "table": table, "round": round_no}
