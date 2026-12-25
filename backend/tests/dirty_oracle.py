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


def table_of(path, wanted):
    """The runs as text cells: a frame of the file's own columns, `row` the line each stands on. wanted: names that are in the line of names."""
    text = text_of(path)
    names = sep = None
    for line in csv.reader(io.StringIO(text.replace("\r\n", "\n")), delimiter="\x01"):
        for s in (",", ";", "\t"):
            cells = [c.strip().strip('"') for c in (line[0] if line else "").split(s)]
            if set(wanted) <= set(cells):
                names, sep = cells, s
        if names:
            break
    assert names, f"no line of {path} has the names {wanted}"
    out, at = [], False
    reader = csv.reader(io.StringIO(text.replace("\r\n", "\n")), delimiter=sep)
    for cells in reader:
        cells = [c.strip() for c in cells]
        if not at:
            at = [c.strip('"') for c in cells] == names
            continue
        cells = (cells + [""] * len(names))[:len(names)]
        first = next((c for c in cells if c), "")
        if not first or any(first.lower().startswith(w) for w in SUMMARY):
            continue                                      # an empty line; a line that sums the others up
        if [c.strip('"') for c in cells] == names:
            continue                                      # the names once more: two files one after the other
        if out and sum(bool(c) for c in cells) > 1 and not any(re.search(r"\d", c) for c in cells):
            break                                         # the names of another table: what follows is not this one's
        if not out and not any(re.search(r"\d", c) for c in cells):
            continue                                      # the units: no run has no digit at all
        out.append([*cells, reader.line_num])
    return pd.DataFrame(out, columns=[*names, "row"]), sep


def comma_decimal(sep, cells):
    """Whether 3,5 is three and a half in these cells: a comma stands in one, and no other shows a point as the decimal mark (15,400.0; 9.38)."""
    cells = [c.rstrip("%").strip() for c in cells]
    point = any(re.fullmatch(r"[-+]?\d*\.(\d{1,2}|\d{4,})", c) or re.fullmatch(r"[-+]?\d*\.\d+[eE][-+]?\d+", c) or re.fullmatch(r"[-+]?\d{1,3}(,\d{3})+\.\d+", c) for c in cells)
    return sep != "," and not point and any(re.search(r"\d,\d", c) for c in cells)


def numbers(cells, comma):
    """Text cells -> numbers; None: no number (a word, "<0.5", a blank)."""
    out = []
    for c in cells:
        c = c.rstrip("%").strip()
        c = c.replace(".", "").replace(",", ".") if comma and "," in c else c if comma else c.replace(",", "")
        out.append(float(c) if NUMBER.fullmatch(c) else None)
    return out


def runs_of(path, inputs, results):
    """[{column: value}] of every run: inputs filled down where a block's value stands once, results as numbers or None."""
    d, sep = table_of(path, [*inputs, *results])
    for c in inputs:
        d[c] = d[c].replace("", None).ffill()
    comma = comma_decimal(sep, [x for c in d.columns if c != "row" for x in d[c]])
    for c in results:
        d[c] = pd.Series(numbers(d[c], comma), dtype=object)
    for c in inputs:
        n = numbers(d[c], comma)
        if None not in n:
            d[c] = [int(x) if float(x).is_integer() else x for x in n]
    return d


def answer(files, q, only=None):
    """{(table, *the inputs' values, by the names' order): (state, the goal's worst, [each limit's worst], [each limit broken])}, over the runs with only's values. state: "fails" - a number
    breaks a limit; "open" - none does, and a result the question needs is not a number; "holds"."""
    goal, conds = q["goal"]["column"], q["conditions"]
    inputs = sorted(c for c, r in q["roles"].items() if r == "param" and c != "_source")
    needed = list(dict.fromkeys([goal, *(c["column"] for c in conds), *(o["column"] for o in q.get("objectives") or [])]))
    out = {}
    for name, path in files.items():
        d = runs_of(path, [*inputs, *(only or {})], needed)
        for c, v in (only or {}).items():
            d = d[d[c] == v]
        for key, g in d.groupby(inputs, sort=False):
            worst, broken = [], []
            for c in conds:
                v = [x for x in g[c["column"]] if x is not None]
                w = (min(v) if c["op"] == ">=" else max(v)) if v else None
                worst.append(w)
                broken.append(w is not None and (w < c["value"] if c["op"] == ">=" else w > c["value"]))
            y = [x for x in g[goal] if x is not None]
            unknown = any(x is None for c in needed for x in g[c])
            out[(name, *key)] = ("fails" if any(broken) else "open" if unknown else "holds", (max(y) if q["goal"]["direction"] == "min" else min(y)) if y else None, worst, broken)
    return out


def summary(want, direction):
    """(how many hold, how many fail, how many are not known, the best goal of those that hold)"""
    state = [w[0] for w in want.values()]
    best = [w[1] for w in want.values() if w[0] == "holds"]
    return state.count("holds"), state.count("fails"), state.count("open"), (min(best) if direction == "min" else max(best)) if best else None


def words_at(path, column, inputs):
    """The file's rows whose cell of a column is a word where a number should be."""
    d, sep = table_of(path, [*inputs, column])
    comma = comma_decimal(sep, [x for c in d.columns if c != "row" for x in d[c]])
    return [int(r) for r, c, n in zip(d["row"], d[column], numbers(d[column], comma)) if c and n is None]
