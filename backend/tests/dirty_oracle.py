"""What a careful person reads in a supplier's table: a small script of its own over the raw file, with nothing of the app's in it, that says what the
right answers are - so that the walk (test_dirty_tables.py) never checks the app's reader with itself. It is told the names of the columns the
question is about (as a person who asks it knows them) and reads the rest from the text."""
import csv
import io
import re

import pandas as pd

SUMMARY = ("total", "mean", "average", "sum", "median", 'סה"כ', "ממוצע")
NUMBER = re.compile(r"[-+]?(\d+(\.\d*)?|\.\d+)([eE][-+]?\d+)?")


def text_of(path):
    raw = open(path, "rb").read()
    for enc in ("utf-8-sig", "cp1255"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            pass
    return raw.decode("latin-1")


LIMIT = ("limit", "spec", "target", "\u05d2\u05d1\u05d5\u05dc", "max. allowed", "sollwert")


def _places(cells, above, wanted):
    """Which cell of this line is each wanted name; None: not the line of names. "Leak (column 4)" is the fourth, "Set / Gain" is Gain under Set."""
    out = {}
    for w in wanted:
        if w in cells:
            out[w] = cells.index(w)
        elif m := re.fullmatch(r"(.*) \(column (\d+)\)", w):
            i = int(m[2]) - 1
            if i >= len(cells) or cells[i] != m[1]:
                return None
            out[w] = i
        elif " / " in w and above:
            top, name = w.split(" / ", 1)
            i = next((i for i, c in enumerate(cells) if c == name and i < len(above) and above[i] == top), None)
            if i is None:
                return None
            out[w] = i
        else:
            return None
    return out


def table_of(path, inputs, results):
    """The runs as text cells: a frame of the wanted columns, `row` the line each stands on, and every other cell in `rest`. A run has something in front of its first
    result; a line of one or two words, one that begins with a word for a sum or a limit, the names again and what follows other names are none."""
    text = text_of(path).replace("\r\n", "\n")
    lines = places = sep = at = None
    for s in (",", ";", "\t"):
        rows, reader = [], csv.reader(io.StringIO(text), delimiter=s)
        for cells in reader:
            rows.append(([c.strip() for c in cells], reader.line_num))
        for k, (cells, _) in enumerate(rows):
            if x := _places(cells, rows[k - 1][0] if k else None, [*inputs, *results]):
                lines, places, sep, at = rows, x, s, k
                break
        if lines:
            break
    assert lines, f"no line of {path} has the names {inputs} {results}"
    names = lines[at][0]
    first = min(places[c] for c in results)
    out = []
    for cells, row in lines[at + 1:]:
        cells = (cells + [""] * len(names))[:len(names)]
        word = next((c for c in cells if c), "")
        if not any(cells[:first]) or word.lower().startswith(SUMMARY) or word.lower().startswith(LIMIT) or cells == names:
            continue
        full = [c for c in cells if c]
        if len(full) <= 2 and not any(cells[first:]) and (len(full) == 1 and not NUMBER.fullmatch(word) or re.search(r"[:*) ]", word)):
            continue                                      # a heading, a signature
        if not any(re.search(r"\d", c) for c in cells):
            if out and len(full) > 1:
                break                                     # the names of another table: what follows is not this one's
            if not out:
                continue                                  # the units: no run has no digit at all
        out.append({**{w: cells[i] for w, i in places.items()}, "rest": cells, "row": row})
    return pd.DataFrame(out, columns=[*places, "rest", "row"]), sep


KNOWN = {}                   # {path: whether its comma is the decimal mark}, of a file that can be read both ways: only the person who made it knows


def comma_decimal(sep, cells, path=""):
    """Whether 3,5 is three and a half in these cells: a comma stands in one, and no other shows a point as the decimal mark (15,400.0; 9.38)."""
    if path in KNOWN:
        return KNOWN[path]
    cells = [re.sub(r"\s*\u00b1.*| bar$|[()]", "", c.rstrip("%").strip()) for c in cells]
    point = any(re.fullmatch(r"[-+]?\d*\.(\d{1,2}|\d{4,})", c) or re.fullmatch(r"[-+]?\d*\.\d+[eE][-+]?\d+", c) or re.fullmatch(r"[-+]?\d{1,3}(,\d{3})+\.\d+", c) for c in cells)
    sure = any(re.fullmatch(r"\D?\d+,(\d{1,2}|\d{4,})|\D?0,\d+|\D?\d+,\d+[eE][-+]?\d+|\D?\d{1,3}(\.\d{3})+,\d+", c) for c in cells)
    return sep != "," and not point and (sure or any(re.search(r"\d,\d", c) for c in cells) and not any(re.fullmatch(r"[1-9]\d\d", c) for c in cells))


def numbers(cells, comma):
    """Text cells -> numbers; None: no number (a word, "<0.5", a blank)."""
    out = []
    comma = comma or any(re.fullmatch(r"[1-9]\d\d", c) for c in cells) and any(re.fullmatch(r"[1-9]\.\d{3}", c) for c in cells) and not any(re.search(r"^[^<>]*\.(\d{1,2}|\d{4,})$", c) for c in cells)
    for c in cells:
        c = c.rstrip("%").strip().replace("\u2212", "-")
        c = re.sub(r"\s*\u00b1.*| bar$", "", c)
        c = "-" + c[1:-1] if re.fullmatch(r"\([\d.,]+(e[-+]?\d+)?\)", c) else c
        c = c.replace(".", "").replace(",", ".") if comma else c.replace(",", "")
        out.append(float(c) if NUMBER.fullmatch(c) and c != "-999" else None)
    return out


def one_label(cells):
    """PID, "PID ", pid: one, as most of them are written; P20 beside P-20 too."""
    by = {}
    for c in cells:
        by.setdefault(re.sub(r"[\W_]", "", str(c)).lower(), []).append(c)
    to = {k: max(set(v), key=lambda x, v=v: (v.count(x), len(x), x)) for k, v in by.items()}
    return [to[re.sub(r"[\W_]", "", str(c)).lower()] for c in cells]


def runs_of(path, inputs, results):
    """[{column: value}] of every run: inputs filled down where a block's value stands once, results as numbers or None."""
    d, sep = table_of(path, inputs, results)
    for c in inputs:
        d[c] = one_label(d[c].replace("", None).ffill())
    comma = comma_decimal(sep, [x for xs in d["rest"] for x in xs], path)
    for c in results:
        d[c + "#"] = d[c]
        d[c] = pd.Series(numbers(d[c], comma), dtype=object)
    for c in inputs:
        n = numbers(d[c], comma)
        if None not in n:
            d[c] = [int(x) if float(x).is_integer() else x for x in n]
    return d


def bounds(cells, column, conds):
    """The numbers of the cells like "<0.5" whose bound alone decides every limit on this column."""
    out = []
    for w in cells:
        m = re.fullmatch(r"([<>])(\d+(?:\.\d+)?)", str(w))
        x = float(m[2]) if m else 0
        if not m:
            continue
        # some number it may be, just inside its bound, and one far from it: both within the limit, or neither (">100" is over "at most 100")
        near, far = x + (-1e-9 if m[1] == "<" else 1e-9) * max(1, x), -1e300 if m[1] == "<" else 1e300
        ok = lambda v, c: v <= c["value"] if c["op"] == "<=" else v >= c["value"]          # noqa: E731
        if all(ok(near, c) == ok(far, c) for c in conds if c["column"] == column):
            out.append(near)
    return out


def _goal(cells, found, up):
    """The goal's worst over a combination's runs; None: a bound among them may lie beyond every number ("<0.5" is not the largest beside 0.7)."""
    y = [x for x in found if x is not None]
    worst = (min(y) if up else max(y)) if y else None
    for w in cells:
        if m := re.fullmatch(r"([<>])(\d+(?:\.\d+)?)", str(w)):
            x = float(m[2])
            if worst is None or not (m[1] == "<" and not up and x <= worst or m[1] == ">" and up and x >= worst):
                return None
    return worst


def answer(files, q, only=None):
    """{(table, *the inputs' values, by the names' order): (state, the goal's worst, [each limit's worst], [each limit broken])}, over the runs with only's values. state: "fails" - a number
    breaks a limit; "open" - none does, and a result the question needs is not a number; "holds"."""
    goal, conds = q["goal"]["column"], q["conditions"]
    inputs = sorted(c for c, r in q["roles"].items() if r == "param" and c != "_source")
    needed = list(dict.fromkeys([goal, *(c["column"] for c in conds), *(o["column"] for o in q.get("objectives") or [])]))
    out = {}
    for name, path in files.items():
        d = runs_of(path, [*inputs, *(only or {})], [*needed, *(c for c, r in q["roles"].items() if r == "output" and c not in needed)])
        for c, v in (only or {}).items():
            d = d[d[c] == v]
        for key, g in d.groupby(inputs, sort=False):
            worst, broken = [], []
            for c in conds:                                   # ("<0.5" is within "at most 3" whatever it is, and over nothing: where every limit on the result is decided so, no goal)
                v = [x for x in [*g[c["column"]], *bounds(g[c["column"] + "#"], c["column"], conds)] if x is not None]
                w = (min(v) if c["op"] == ">=" else max(v)) if v else None
                worst.append(w)
                broken.append(w is not None and (w < c["value"] if c["op"] == ">=" else w > c["value"]))
            unknown = any(x is None and not bounds([w], c, conds) for c in needed for x, w in zip(g[c], g[c + "#"]))
            out[(name, *key)] = ("fails" if any(broken) else "open" if unknown else "holds", _goal(g[goal + "#"], g[goal], q["goal"]["direction"] != "min"), worst, broken,
                                 all(_goal(g[o["column"] + "#"], g[o["column"]], o.get("direction", "max") != "min") is not None for o in q.get("objectives") or []))
    return out


def summary(want, direction):
    """(how many hold, how many fail, how many are not known, the best goal of those that hold)"""
    state = [w[0] for w in want.values()]
    best = [w[1] for w in want.values() if w[0] == "holds" and w[1] is not None]
    return state.count("holds"), state.count("fails"), state.count("open"), (min(best) if direction == "min" else max(best)) if best else None


def words_at(path, column, inputs, results):
    """The file's rows whose cell of a column is a word where a number should be."""
    d, sep = table_of(path, inputs, results)
    comma = comma_decimal(sep, [x for xs in d["rest"] for x in xs], path)
    return [int(r) for r, c, n in zip(d["row"], d[column], numbers(d[column], comma)) if c and n is None]
