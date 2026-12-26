"""Tables as people and suppliers send them, made at random with the truth known beside each: a title above the header, units under it, a total at
the bottom, blanks that mean "as above", every separator, words where a number should be, repeats, names in Hebrew, several tables joined. Each is
opened and asked a random question through the app's own requests, and what every screen and the report say is held against the truth, by invariant:
  i    nothing crashes: every screen's answer, the page for the boss and the report are made
  ii   a combination whose needed result is no number is never the best, never "meets", and breaks a limit only by a number that breaks it
  iii  a title, a units line or a total is never a run, and never a name
  iv   a count is the same in the headline, Columns, Data, Decide, Design choices, the goals side by side and the report
  v    what was skipped or could not be read is said, by its row in the file, and in the report too
  vi   a sentence that says a limit is broken names that limit's own result and the right side of it
  vii  the file replaced by another of the same name: the numbers are the new file's
A table that can be read in two ways is asked about: the question must be the one that was planted, about the column it was planted in - the walk answers it as the person who
made the table would, and goes on; a question about anything else is a failure (iii), so a clean table that is asked is one too.
What is right is told by dirty_oracle.py, a script of its own over the raw file. A table that is refused in plain words, and a cell or a column that is
said to be unread, pass; a wrong number shown as right never does.
The suite walks a few of them; `python tests/test_dirty_tables.py 3000 50000` the long way (how many, the first seed: use seeds nobody developed on)."""
import collections
import itertools
import os
import random
import re
import shutil
import sys
import traceback

import numpy as np
import pandas as pd
import pytest

sys.path[:0] = [x for x in (os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."), os.path.dirname(os.path.abspath(__file__))) if x not in sys.path]

import dirty_oracle as oracle  # noqa: E402

INVARIANTS = ("i", "ii", "iii", "iv", "v", "vi", "vii")
WORDS = ["n/a", "FAIL", "<0.5", "None", "grip slipped", "timeout", "-", ">900", "NA"]
# (a name, its unit): inputs, then what a thing is tested at, then results
INPUTS = [("Gain", ""), ("Cure time", "min"), ("עובי אלקטרודה", "µm"), ("Plate (top)", "mm"), ("Fill %", ""), ("Bolt #", ""), ("לחץ כבישה", "MPa"), ("speed", "rpm")]
TEXTS_ = [("Primer", ["P-10", "P-20", "P-30"]), ("תוסף", ["VC", "FEC"]), ("Impeller", ["A3", "C7", "B1"]), ("maker", ["A", "B"]), ("Cure window", ["10-12", "14-16"]), ("control", ["PID", "LQR", "MPC"])]
TESTED = [("Humidity", "% RH", [30, 85]), ("Temperature", "°C", [-20, 25, 60]), ("טמפרטורה", "°C", [-10, 45]), ("Load [kN]", "", [10, 20, 30])]
RESULTS = [("Leak", "A"), ("זליגה", "A"), ("Peel force", "N/mm"), ("קיבולת (mAh)", ""), ("Efficiency", "%"), ("Mass (kg)", ""), ("NPSH_m", ""), ("Pressure_bar", ""), ("דעיכה %", "")]
TOTALS = ["Mean", "Total / mean", "Average", "Total", 'סה"כ', "ממוצע", "Sum"]


DIRT = {"title": .3, "units": .3, "total": .35, "fill": .3, "bom": .3, "crlf": .4, "semi_end": .15, "blank": .2, "thousands": .4, "percent": .3, "path": .2, "date": .15, "id": .5, "two units": .15, "again": .08, "second": .08, "ansi": .06,
        # what the seventh checker's tables had (2026-12-25)
        "dots": .2, "sums": .15, "block means": .1, "limits": .12, "headings": .12, "spelled": .25, "nearly": .06, "dressed": .3, "code": .12, "one name": .12, "group line": .1, "two lines": .1, "signed": .15, "verdict": .12}
LIMITS = ["Limit", "Spec", "Target", "\u05d2\u05d1\u05d5\u05dc", "Max. allowed", "Sollwert"]
SIGNED = [["* measured on rig 3"], ["Approved: R. Maier", "12.03.2026"], ["1) in parentheses: below zero"]]


class Made:
    """One supplier's table: the lines of the file, and the truth of them."""

    def __init__(self, g, name, cols=None, rows=None, dirt=None):
        self.g, self.name = g, name
        self.dirt = dirt or {k: g.random() < p for k, p in DIRT.items()}
        d = self.dirt
        for a, bs in (("total", ("sums",)), ("block means", ("headings",)), ("second", ("signed", "sums")), ("two lines", ("group line",)), ("nearly", ("spelled",)), ("fill", ("spelled",)), ("code", ("thousands",))):
            for b in bs if d[a] else ():
                d[b] = False
        self.sep = g.choice([",", ";", "\t"])
        self.comma = self.sep != "," and g.random() < .4
        if cols is None:
            self.draw()
        else:
            self.__dict__.update(cols)
            d.update({k: self.first[k] for k in ("id", "one name", "two lines")})
        self.first = d
        self.asked = {}                                   # what of it can be read in two ways: {the question's code: [columns]}
        self.excel = g.random() < .12
        if self.excel:
            self.dirt["percent"] = False
        if rows is None:
            self.fill_rows()

    def draw(self):
        g = self.g
        self.params = [(n, u, sorted(g.sample([1, 2, 3, 5, 8, 12, 20], g.choice([2, 3])))) for n, u in g.sample(INPUTS, g.choice([1, 2]))]
        if g.random() < .6 or len(self.params) == 1:
            n, vs = g.choice(TEXTS_)
            self.params.insert(0, (n, "", vs))
        self.tested = [(n, u, v if g.random() < .8 else v[:1]) for n, u, v in g.sample(TESTED, g.choice([0, 1, 1, 2]))]
        self.repeats = g.choice([1, 1, 2, 3])
        self.outs = g.sample(RESULTS, g.choice([2, 3]))
        self.scale = {n: g.choice([1, 1, 10, 3000, 1e-5]) for n, _ in self.outs}
        self.bad = g.choice([0, .03, .1, .25])
        self.style = {n: g.random() for n, _ in self.outs}
        d = self.dirt
        if d["two lines"]:                                # Set over Gain, Measured over Leak
            at = {n: f"Set / {n}" for n, *_ in [*self.params, *self.tested]} | {n: f"Measured / {n}" for n, _ in self.outs}
            self.params, self.tested = [[(at[x[0]], *x[1:]) for x in xs] for xs in (self.params, self.tested)]
            self.outs = [(at[n], u) for n, u in self.outs]
            self.scale, self.style = [{at[k]: v for k, v in x.items()} for x in (self.scale, self.style)]
        elif d["one name"]:
            k = d["id"] + len(self.params) + len(self.tested) + (self.repeats > 1)
            a, b = self.outs[0][0], self.outs[1][0]
            at = {a: f"{a} (column {k + 1})", b: f"{a} (column {k + 2})"}
            self.outs = [(at.get(n, n), u) for n, u in self.outs]
            self.scale, self.style = [{at.get(k, k): v for k, v in x.items()} for x in (self.scale, self.style)]

    def dress(self):
        """How each result is written in this file: with its tolerance, a unit in the cell, below zero in parentheses or with the long minus; whole thousands with a mark."""
        g, d = self.g, self.dirt
        self.dressed = {n: g.choice(["pm", "paren", "minus", "unit"]) if d["dressed"] and g.random() < .6 and not (d["percent"] and self.style[n] < .5) else "" for n, _ in self.outs}
        whole = [n for n, _ in self.outs if self.scale[n] in (1, 10) and not self.dressed[n]]
        # (a column whose every number is over a thousand, 1.120, 1.319, in a file where nothing else has a mark, is left out: nobody can tell, and nothing is asked)
        self.dots = g.choice(whole) if d["dots"] and whole and self.sep != "," and not self.dirt["percent"] else ""

    def fill_rows(self):
        """rows: [{inputs, tested, rep, outs: {name: number or None}, words: {name: the word written}}] in the file's order."""
        g, self.rows = self.g, []
        self.dress()
        for vs in itertools.product(*[v for *_, v in self.params]):
            for ts in itertools.product(*[v for *_, v in self.tested]):
                for k in range(self.repeats):
                    r = {"in": dict(zip([n for n, *_ in self.params], vs)), "at": dict(zip([n for n, *_ in self.tested], ts)), "rep": k + 1, "out": {}, "word": {}}
                    for n, _ in self.outs:
                        y = float(f"{(2 + g.random() * 7 - (5.5 if self.dressed[n] in ('paren', 'minus') else 0)) * self.scale[n]:.4g}")
                        if n == self.dots:                 # 780 and 1.340: the same press
                            y = float(round(700 + g.random() * (900 if len(self.rows) else 250)))
                        if set(f"{abs(y):.10g}") == {"9"}:     # (a result that happens to be 9999 is nobody's sign for nothing)
                            y += 1
                        if g.random() < self.bad:
                            y, r["word"][n] = None, "-999" if self.dirt["code"] else g.choice([*WORDS, ""])
                        r["out"][n] = y
                    self.rows.append(r)

    # ---- as it is written
    def num(self, n, y):
        if n == self.dots:
            return f"{y:,.0f}".replace(",", "." if self.comma else ",")
        how = self.dressed[n]
        below, y = y < 0, abs(y) if how in ("paren", "minus") else y
        s = f"{y:.4g}" if abs(y) < 1e-3 else f"{y:.10g}"
        if self.dirt["thousands"] and abs(y) >= 1000:
            s = f"{y:,.1f}"
            s = s.replace(",", "\0").replace(".", ",").replace("\0", ".") if self.comma else s
        elif self.comma:
            s = s.replace(".", ",")
        if how == "pm":
            return s + " \u00b1 " + ("0,2" if self.comma else "0.2")
        if how in ("paren", "minus"):
            return s if not below else f"({s})" if how == "paren" else "\u2212" + s
        if how == "unit":
            return s + " bar"
        return s + ("%" if self.dirt["percent"] and self.style[n] < .5 and abs(y) >= .01 else "")

    def write(self, folder):
        g, d = self.g, self.dirt
        names = ["Run" if g.random() < .5 else "#"] if d["id"] else []
        keys = [*[("in", n) for n, *_ in self.params], *[("at", n) for n, *_ in self.tested], *([("rep", "Repeat")] if self.repeats > 1 else [])]
        units = ["No."] if d["id"] else []
        for k, n in keys:
            names.append(n)
            units.append(next((u for m, u, _ in [*self.params, *self.tested] if m == n), ""))
        for n, u in self.outs:
            names.append(n)
            units.append(u)
        two = self.outs[0][0] if d["two units"] else None
        for on, n in ((two, f"{two} (psi)"), (d["path"], "Report file"), (d["date"], "Test date")):
            if on:
                names.append(n)
                units.append("")
        if d["verdict"]:
            names.append("ok")
            units.append("")
        spelled = {}
        for n, _, vs in self.params if d["spelled"] else ():
            if isinstance(vs[0], str):
                for v in vs:
                    at = [i for i, r in enumerate(self.rows) if r["in"][n] == v]
                    for i in g.sample(at, len(at) // 4):
                        spelled[i, n] = g.choice([v + " ", v.lower(), v.upper(), " " + v, v + "."])
        word = next((n for n, _, vs in self.params if vs[0] == "P-10"), None)
        if d["nearly"] and word and len(self.params) > 1 and self.repeats == 1:      # one cell: the grid is full only when it is the same label
            i = next(i for i, r in enumerate(self.rows) if r["in"][word] == "P-20")
            spelled[i, word] = "P20"
            self.asked["q_similar"] = [word]
        table, was = [], None
        for i, r in enumerate(self.rows):
            line = [str(i + 1)] if d["id"] else []
            now = [r["rep"] if k == "rep" else r[k][n] for k, n in keys]
            for j, v in enumerate(now):
                same = d["fill"] and self.repeats > 1 and was is not None and keys[j][0] != "rep" and now[:j + 1] == was[:j + 1]
                line.append("" if same else str(spelled.get((i, keys[j][1]), v)))
            was = now
            line += [r["word"].get(n, "") if r["out"][n] is None else self.num(n, r["out"][n]) for n, _ in self.outs]
            if two:
                line.append("" if r["out"][two] is None else f"{r['out'][two] * 14.504:.4g}".replace(".", "," if self.comma else "."))
            line += [rf"\\srv\rigs\run_{i + 1:03d}.pdf"] if d["path"] else []
            line += [f"{i % 27 + 1:02d}/11/2026"] if d["date"] else []
            line += [g.choice(["yes", "no"])] if d["verdict"] else []
            table.append(line)
        lines, self.at, self.off = [], [], {}
        if d["title"]:
            lines += [["Report 2281 - acceptance, series K"], *([[]] if g.random() < .6 else [])]
        shown = [n.split(" / ")[-1] if d["two lines"] else re.sub(r" \(column \d+\)$", "", n) for n in names]
        if d["two lines"]:
            lines.append(["Measured" if n.startswith("Measured / ") else "Set" for n in names])
            names = [f"{a} / {b}" for a, b in zip(lines[-1], shown)]
        elif d["group line"] and len(keys) > 1:
            lines.append(["Inputs", *[""] * (len(keys) + d["id"] - 1), "Results"])
        if len(lines):
            self.off["title"] = len(lines) + 1            # (said by where the names are)
        lines.append(shown)
        if d["units"] and any(units[1 if d["id"] else 0:]):
            self.off["units"] = len(lines) + 1
            lines.append(units)
        k = len(names) - len(self.outs) - sum(bool(x) for x in (two, d["path"], d["date"], d["verdict"]))
        def stat(f, rows):
            return [self.num(n, float(f"{f(v):.10g}")) if (v := [r["out"][n] for r in rows if r["out"][n] is not None]) and n != self.dots else "" for n, _ in self.outs]
        if d["limits"] and k:
            self.off["limits"] = len(lines) + 1
            lines.append([g.choice(LIMITS), *[""] * (k - 1), *[self.num(n, self.scale[n] * 5.) if n != self.dots else "1000" for n, _ in self.outs]])
        head, block = self.params[0][0], 0
        for i, line in enumerate(table):
            if i and self.rows[i]["in"][head] != self.rows[i - 1]["in"][head]:
                if d["block means"] and k and any(x := stat(lambda v: float(f"{sum(v) / len(v):.5g}"), self.rows[block:i])):
                    self.off.setdefault("block means", len(lines) + 1)
                    lines.append([*[""] * k, *x])
                block = i
            if d["headings"] and k and (not i or block == i):
                self.off.setdefault("headings", len(lines) + 1)
                lines.append([f"Config {len(lines)}"])
            if d["blank"] and i == len(table) // 2:
                lines.append([])
            if d["again"] and i == len(table) // 3 and i:
                self.off["again"] = len(lines) + 1
                lines.append(shown)
            self.at.append(len(lines) + 1)                # the row of the file, as a spreadsheet counts
            lines.append(line)
        if d["total"]:
            if g.random() < .4:
                lines.append([])
            self.off["total"] = len(lines) + 1
            mean = [self.num(n, float(f"{sum(v) / len(v):.4g}")) if (v := [r["out"][n] for r in self.rows if r["out"][n] is not None]) else "" for n, _ in self.outs]
            lines.append([g.choice(TOTALS), *[""] * (k - 1), *mean] if k else ["", *mean])
            if not k:
                self.off.pop("total")
                lines.pop()
        if d["second"] and len(names) > 2:
            lines += [[], ["Rig", "Operator", "Room", *["Shift", "Lamp", "Fan", "Door", "Desk", "Key", "Bell", "Cup", "Hat"]][:len(names)]]
            self.off["second"] = len(lines)
            lines += [[str(k), *[str(k * 7 + j) for j in range(len(names) - 1)]] for k in (1, 2, 3)]
        if d["sums"] and k and any(x := stat(g.choice([sum, lambda v: float(f"{sum(v) / len(v):.5g}"), max]), self.rows)):
            self.off["sums"] = len(lines) + 1
            lines.append([*[""] * k, *x])
        if d["signed"]:
            self.off["signed"] = len(lines) + 1
            lines += g.sample(SIGNED, g.choice([1, 2])) if len(names) > 3 else SIGNED[:1]
        if d["code"] and any(r["word"] for r in self.rows):
            self.asked["q_code"] = [n for n, _ in self.outs]
        # (1,357 can be read in two ways where no cell of its column can only be read one way - whatever the other columns say)
        both = [n for n, _ in self.outs if self.comma and not self.excel
                and (cells := [re.sub(r"\s*\u00b1.*|[()%]| bar$", "", x[names.index(n)]).strip() for x in table]) and any(re.fullmatch(r"[-\u2212]?[1-9]\d{0,2},\d{3}", x) for x in cells)
                and not any(re.fullmatch(r"\D?(\d+,(\d{1,2}|\d{4,})|0,\d+|\d+,\d+[eE][-+]?\d+|\d{1,3}(\.\d{3})+,\d+)", x) for x in cells)]
        if self.dots or self.excel or both:
            self.asked["q_mark"] = [n for n, _ in self.outs]
        if d["fill"]:
            self.asked["q_blanks"] = [n for _, n in keys]
        q = (lambda c: '"' + c.replace('"', '""') + '"' if self.sep in c or '"' in c else c)
        end = "\r\n" if d["crlf"] else "\n"
        text = end.join(self.sep.join(map(q, [*x, *[""] * ((len(names) - len(x)) if x or g.random() < .5 else 0)])) + (self.sep if d["semi_end"] and x else "") for x in lines) + end
        self.names = names
        path = os.path.join(folder, self.name)
        with open(path, "wb") as f:
            f.write(text.encode("cp1255") if d["ansi"] and not d["bom"] and not self.excel and "\u2212" not in text else (b"\xef\xbb\xbf" if d["bom"] else b"") + text.encode("utf-8"))
        self.text = text
        oracle.KNOWN.pop(path, None)
        if "q_mark" in self.asked:
            oracle.KNOWN[path] = self.comma
        if self.excel:                                    # the same as a sheet, numbers as numbers (the raw text stays beside it for the oracle)
            from openpyxl import Workbook
            book = Workbook()
            for i, x in enumerate(lines, 1):
                for j, c in enumerate(x, 1):
                    v = c.replace(".", "").replace(",", ".") if self.comma and ("," in c or self.dots) else c.replace(",", "") if not self.comma else c
                    book.active.cell(i, j, None if c == "" else float(v) if i in self.at and re.fullmatch(r"-?\d+(\.\d+)?(e[-+]?\d+)?", v) else c)
            self.sheet = path[:-4] + ".xlsx"
            book.save(self.sheet)
        return path


def ask(g, tables, roles):
    """A random question of these tables, in the words the page sends."""
    outs = [n for n, _ in tables[0].outs]
    both = [(n, [r["out"][n] for t in tables for r in t.rows if r["out"][n] is not None]) for n in outs]
    both = [(n, v) for n, v in both if len(v) > 3]
    if not both:
        return None
    goal = g.choice(both)[0]
    conds = []
    for n, v in g.sample(both, min(len(both), g.choice([0, 1, 1, 2]))):
        op = g.choice(["<=", ">="])
        conds.append({"column": n, "op": op, "value": float(f"{sorted(v)[int(len(v) * (g.choice([.5, .75, .9]) if op == '<=' else g.choice([.1, .25, .5])))]:.4g}")})
    q = {"roles": roles, "goal": {"column": goal, "direction": g.choice(["min", "max"])}, "conditions": conds}
    other = [n for n, _ in both if n != goal]
    if other and g.random() < .25:
        q["objectives"] = [{"column": goal, "direction": q["goal"]["direction"], "weight": 1}, {"column": g.choice(other), "direction": g.choice(["min", "max"]), "weight": 1}]
    return q


class Walk:
    def __init__(self, seed, folder, tame=False, whole=True):
        self.seed, self.g, self.folder, self.bad, self.tame = seed, random.Random(seed), str(folder), [], tame
        self.whole = whole                                # the pages and the report too (most of the time goes there)
        self.asked, self.said_no = collections.Counter(), set()
        self.refused = ""                                 # the app's own words, where it would not read the file

    def no(self, inv, text, *what):
        self.bad.append((inv, f"seed {self.seed}: {text}" + (f" {what!r}"[:400] if what else "")))

    def do(self, what, f, *a, **k):
        try:
            return f(*a, **k)
        except Exception as e:                            # (whatever a person would see as an error)
            at = traceback.extract_tb(e.__traceback__)[-1]
            self.no("i", f"{what}: {type(e).__name__} {getattr(e, 'detail', e)} ({os.path.basename(at.filename)}:{at.lineno})")
            return None

    def run(self):
        from app.routes.sweep import _get, open_table
        from app.routes.sweep_tables import CombineReq, sweep_combine
        g = self.g
        tame = {k: False for k in DIRT} if self.tame else None
        first = Made(g, "sup_A.csv", dirt=tame)
        self.tables = [first]
        if g.random() < .25:                              # the same rig at another supplier: the same columns, results of its own, dirt of its own
            keep = {k: getattr(first, k) for k in ("params", "tested", "repeats", "outs", "scale", "bad", "style", "first")}
            self.tables.append(Made(g, "sup_B.csv", keep, dirt=tame))
        ids, self.files = [], {}
        for t in self.tables:
            path = self.files[t.name] = t.write(self.folder)
            r = self.do("open", open_table, t.sheet if t.excel else path)
            if r is None:
                if "Could not read the table" not in self.bad[-1][1] and "SweepError" in self.bad[-1][1]:
                    self.refused = self.bad.pop()[1]
                return self.bad
            ids.append(r)
            r = self.answered(t, r)
            if r is None:
                return self.bad
            if self.opened(t, r, _get(r["id"])["df"]) == "asked":
                self.refused = "asked, or said to be unread"
                return self.bad
        if any(b[0] == "iii" for b in self.bad):          # (read wrongly: what follows would count the same fault again)
            return self.bad
        self.id = ids[0]["id"]
        self.joined = len(ids) > 1
        if self.joined:
            r = self.do("join", sweep_combine, CombineReq(ids=[x["id"] for x in ids], names=[t.name for t in self.tables], source="_source"))
            if r is None:
                return self.bad
            self.id = r["id"]
        t = first
        have = set(_get(self.id)["df"].columns)
        self.used = {n for n, *_ in t.tested if g.random() < .8}
        roles = {c: "ignore" for c in have}
        roles.update({n: "param" for n, *_ in t.params}, **{n: "hold" for n in self.used if n in have}, **{n: "output" for n, _ in t.outs}, **({"_source": "param"} if self.joined else {}))
        q = ask(g, self.tables, roles)
        if q is None:
            return self.bad
        self.answers(q)
        self.replaced(q)
        return self.bad

    def replaced(self, q):
        """The files written again with other results - a new delivery under the old names - and the table read again."""
        from app.routes.sweep import OpenReq, QuestionReq, sweep_evaluate
        from app.routes.sweep_tables import sweep_reload
        for t in self.tables:
            for r in t.rows:
                r["out"] = {n: None if y is None else float(f"{y * self.g.uniform(.5, 1.6):.4g}") for n, y in r["out"].items()}
                r["out"] = {n: y + 1 if y is not None and set(f"{abs(y):.10g}") == {"9"} else y for n, y in r["out"].items()}
            self.files[t.name] = t.write(self.folder)
        r = self.do("read again", sweep_reload, OpenReq(path=self.id))
        if r is None or any(x["ask"]["code"] == "q_mark" for x in r["summary"].get("asks") or []):
            return                                        # (other numbers: a column nobody was asked about can now be read in two ways, and it is asked - an answer is of its own columns)
        a = self.do("evaluate the new file", sweep_evaluate, QuestionReq(id=self.id, question=q))
        if a is None:
            return
        want = oracle.answer(self.files, q)
        got = (a["counts"]["holding"], a["counts"]["sets"], [x.get("broken") for x in a["conditions"]])
        if got != (oracle.summary(want, q["goal"]["direction"])[0], len(want), [sum(w[3][k] for w in want.values()) for k in range(len(q["conditions"]))]):
            self.no("vii", "after the file was replaced", got, oracle.summary(want, q["goal"]["direction"]))

    # ---- how the file was read
    def answered(self, t, r):
        """What is asked is something that was planted here, and in the column it was planted in: then the person, who knows, answers. Anything else is a question too many."""
        from app.routes.sweep import _get
        from app.routes.sweep_tables import ReadAsReq, sweep_read_as
        for _ in range(6):
            asks = r["summary"].get("asks") or []
            asks = [q for q in asks if q["ask"]["code"] not in self.said_no]
            if not asks:
                return r
            code, args, ways = asks[0]["ask"]["code"], asks[0]["ask"]["args"], [o["read"] for o in asks[0]["options"]]
            mine = t.asked.get(code, [])
            if not {args.get("column"), *(args.get("columns") or [])} & set(mine):
                self.no("iii", "asked for nothing", asks[0]["ask"]["text"])
                self.said_no.add(code)
                continue
            self.asked[code] += 1
            right = {"q_mark": lambda o: set((o.get("marks") or {}).values()) == {"," if t.comma else "."}, "q_code": lambda o: -999 in o["missing"], "q_similar": lambda o: o["similar"], "q_blanks": lambda o: o["fill"]}[code]
            before = _get(r["id"])["df"]
            r = self.do("answer", sweep_read_as, ReadAsReq(id=r["id"], read=next(o for o in ways if right(o)), add=True))
            if r is None:
                return None
            # an answer changes what was asked about, and nothing else
            after, about = _get(r["id"])["df"], {args.get("column"), *(args.get("columns") or [])}
            if len(before) == len(after):
                for c in before.columns:
                    if c in after.columns and c not in about and not before[c].astype(object).where(before[c].notna(), None).equals(after[c].astype(object).where(after[c].notna(), None)):
                        self.no("iii", f"the answer about {sorted(map(str, about - {None}))} ({code}) changed {c}", before[c].tolist()[:4], after[c].tolist()[:4])
        return r

    def opened(self, t, r, df):
        if len(df) != len(t.rows):
            return self.no("iii", f"{len(df)} runs are read, {len(t.rows)} are there; dirt {[k for k, v in t.dirt.items() if v]}")
        got = [c for c in df.columns if not str(c).startswith("column ")]
        if got != t.names:
            return self.no("iii", "the names are", got, t.names)
        for n, _ in t.outs:
            v = pd.to_numeric(df[n], errors="coerce") if not pd.api.types.is_numeric_dtype(df[n]) else df[n]
            if not pd.api.types.is_numeric_dtype(df[n]):
                if n in [x["column"] for x in (df.attrs.get("layout") or {}).get("words", [])]:
                    return "asked"
                if not any(r["out"][n] is not None for r in t.rows):
                    return "asked"                        # (there is no number in it to read)
                self.no("iii", f"{n} is read as words", df[n].dropna().iloc[:3].tolist())
                return None
            for i, (x, y) in enumerate(zip(v, [r["out"][n] for r in t.rows])):
                if (x == x) != (y is not None) or y is not None and abs(x - y) > 1e-9 * max(1, abs(y)):
                    self.no("iii", f"{n}, run {i + 1}: {x} is read, {y} is there")
                    return None
        units = {c["name"]: c.get("unit") for c in r["columns"]}
        for n, _ in t.outs:
            if t.dressed[n] == "unit" and any(x["out"][n] is not None for x in t.rows) and units[n] != "bar" and "bar" not in n:
                self.no("iii", f"the unit in the cells of {n} is lost")
        guessed = {c["name"]: c["role"] for c in r["columns"]}
        for n, _ in t.outs:                               # (a result is never one of the inputs: each would be a combination of its own)
            if guessed[n] == "param" and sum(x["out"][n] is not None for x in t.rows) > 8:
                self.no("iii", f"{n}, a result, is taken for an input")
        for n, _ in t.outs:                               # 54.6% is 54.6 of something: the sign is kept with the column
            if any(x["out"][n] is not None and t.num(n, x["out"][n]).endswith("%") for x in t.rows) and units[n] != "%" and "%" not in n:
                self.no("iii", f"the % of {n} is lost")
        for n, *_ in [*t.params, *t.tested]:
            want = [r["in"].get(n, r["at"].get(n)) for r in t.rows]
            if [str(x).removesuffix(".0") for x in df[n]] != [str(x) for x in want]:
                if n in ((df.attrs.get("layout") or {}).get("blanks") or {}).get("columns", []):
                    return "asked"                        # (it is said, with what to do: nothing further is right or wrong)
                self.no("iii", f"{n} is read as", df[n].tolist()[:8], want[:8])
        return None

    # ---- every screen
    def answers(self, q):
        from app import boss_file  # noqa: F401
        from app.report_words import WORDS as SAID
        from app.routes.sweep import OptionsReq, QuestionReq, sweep_evaluate, sweep_options
        from app.routes.sweep_boss import BossReq, sweep_boss
        from app.routes.sweep_conclusion import ConclusionReq, WhatIfReq, sweep_conclusion, sweep_what_if
        from app.routes.sweep_strip import StripReq, sweep_strip
        from app.routes.sweep_tables import VariantsReq, sweep_variants
        from app.routes.sweeps_report import AcrossReq, sweep_across
        want = oracle.answer(self.files, q)
        count = collections.Counter(s for s, *_ in want.values())
        if self.joined and self.g.random() < .7:
            q["options"] = {"column": "_source", "values": {t.name: {"params": []} for t in self.tables}}
        def key(values, table=None):
            t = table or values.get("_source") or self.tables[0].name
            return (str(t), *(int(v) if isinstance(v, float) and v.is_integer() else v for k, v in sorted(values.items()) if k != "_source"))
        goal = q["goal"]["column"]
        # Results
        a = self.do("evaluate", sweep_evaluate, QuestionReq(id=self.id, question=q))
        c = self.do("conclusion", sweep_conclusion, ConclusionReq(id=self.id, question=q))
        if a is None or c is None:
            return
        n = a["counts"]
        if (n["sets"], n["holding"], n.get("unknown", 0)) != (len(want), count["holds"], count["open"]):
            self.no("ii" if n["holding"] > count["holds"] else "iv", "Results counts", {k: n.get(k) for k in ("sets", "holding", "unknown")}, dict(count))
        for k, x in enumerate(a["conditions"]):
            if x.get("broken") != sum(w[3][k] for w in want.values()):
                self.no("iv", f"{x['label']} is broken by {x.get('broken')}", sum(w[3][k] for w in want.values()))
        self.best("Results", c.get("best"), want, q, key)
        for x in c["places"]:
            if (s := want.get(key(x["values"], x["table"]), ("?",))[0]) != "holds":
                self.no("ii", f"a place on Results is {s}", x["values"])
        self.said(c, want, q)
        texts = " ".join(re.findall(r"'text': '([^']*)'|\"text\": \"([^\"]*)\"", str(c)) and [x for y in re.findall(r"'text': '([^']*)'|\"text\": \"([^\"]*)\"", str(c)) for x in y])
        for k, of in re.findall(r"(\d+) of (\d+) combinations meets? ", texts):
            if (int(k), int(of)) != (count["holds"], len(want)):
                self.no("iv", f"a sentence counts {k} of {of}", dict(count))
        # Data, the goals side by side
        s = self.do("strip", sweep_strip, StripReq(id=self.id, question=q))
        for x in (s or {}).get("chips") or []:
            if x.get("holding") is not None and x.get("table") and x["holding"] != sum(w[0] == "holds" for k, w in want.items() if k[0] == x["table"]):
                self.no("iv", f"the chip of {x['table']} counts {x['holding']}")
        v = self.do("goals side by side", sweep_variants, VariantsReq(id=self.id, question=q, variants=[{k: q.get(k) for k in ("goal", "conditions", "objectives")}]))
        if v and v["variants"][0].get("holding") != count["holds"]:
            self.no("iv", "the goals side by side count", v["variants"][0], dict(count))
        # Design choices
        col = "_source" if self.joined else next((m for m, _, vs in self.tables[0].params if isinstance(vs[0], str)), None)
        if col:
            vals = [t.name for t in self.tables] if self.joined else next(vs for m, _, vs in self.tables[0].params if m == col)
            tree = {"column": col, "values": {str(x): {"params": []} for x in vals}}
            o = self.do("design choices", sweep_options, OptionsReq(id=self.id, question={**q, "options": tree}))
            if o:
                if sum(x["holding"] for x in o["children"]) != count["holds"] or sum(x.get("open") or 0 for x in o["children"]) != count["open"]:
                    self.no("ii" if sum(x["holding"] for x in o["children"]) > count["holds"] else "iv", "Design choices count", [(x["value"], x["holding"], x.get("open")) for x in o["children"]], dict(count))
                for x in o["children"]:
                    if x.get("best"):
                        full = {m: x["value"] if m == col else x["best"]["params"].get(m) for m, *_ in self.tables[0].params}
                        if (st := want.get(key(full, x["value"] if self.joined else None), ("?",))[0]) != "holds":
                            self.no("ii", f"the best of {x['value']} in Design choices is {st}", full)
        # What if, Decide
        for m in [x for x, _, vs in self.tables[0].tested if x in self.used and len(vs) > 1]:
            vs = next(v_ for x, _, v_ in self.tables[0].tested if x == m)
            per = {x: oracle.answer(self.files, q, {m: x}) for x in vs}
            if c.get("best"):
                for x in vs:
                    w = self.do("what if", sweep_what_if, WhatIfReq(id=self.id, question=q, column=m, value=x))
                    if w:
                        self.said(w, per[x], q, m)
            if self.joined:
                continue
            d = self.do("Decide", sweep_across, AcrossReq(id=self.id, question=q, across={"column": m}))
            for y in (d or {}).get("perValue") or []:
                mine = per[int(y["value"])]
                got = (y.get("holding"), y.get("open"))
                if got != (sum(s[0] == "holds" for s in mine.values()), sum(s[0] == "open" for s in mine.values())):
                    self.no("iv", f"Decide at {m} {y['value']} counts", got, dict(collections.Counter(s[0] for s in mine.values())))
            for lang in ("en", "he") if self.whole else ():
                p = self.do(f"Decide's page ({lang})", sweep_across, AcrossReq(id=self.id, question=q, across={"column": m}, format="html", path=os.path.join(self.folder, "d.html"), lang=lang))
                if p:
                    self.clean(open(p["path"], encoding="utf-8").read(), "Decide's page", lang)
        # the page for the boss, the report
        for lang in ("en", "he") if self.whole else ():
            b = self.do(f"boss ({lang})", sweep_boss, BossReq(id=self.id, question=q, lang=lang))
            if b:
                self.clean(b["html"], "the page for the boss", lang)
            r = self.do(f"report ({lang})", self.report, q, lang)
            if r is None:
                continue
            self.clean(r, "the report", lang)
            for x in c["noticed"]:
                if SAID[lang]["cc_" + x["code"]].split("{")[0][:12] not in r:
                    self.no("v", f"the report ({lang}) does not say", x["text"])
            if lang == "en":
                for k, of in re.findall(r"(\d+) of (\d+) combinations meets? every limit", r.replace("*", "")):
                    if (int(k), int(of)) != (count["holds"], len(want)):
                        self.no("iv", f"the report counts {k} of {of}", dict(count))
        # what was not read is said, with its row in the file
        text = " ".join(x["text"] for x in c["noticed"])
        used = {goal, *[x["column"] for x in q["conditions"]]}
        for t in self.tables:
            for name in used:
                rows = oracle.words_at(self.files[t.name], name, [n for n, *_ in t.params], [n for n, _ in t.outs])
                if rows and not re.search(rf"row {rows[0]}\b", text):
                    self.no("v", f"{name} of {t.name}: row {rows[0]} is not said", text)
            for what, row in t.off.items():
                if not re.search(rf"\b{row}\b", text):
                    self.no("v", f"the {what} at row {row} of {t.name} is not said", text)

    def best(self, where, b, want, q, key):
        good = {k: w for k, w in want.items() if w[0] == "holds" and w[1] is not None and w[4]}          # (one a goal of which is only "<0.5" has no rank)
        if b is None:
            if good:
                self.no("ii", f"{where}: no best, though {len(good)} hold")
            return
        k = key(b["values"], b.get("table"))
        if k not in good:
            self.no("ii", f"{where}: ★ is {want.get(k, ('no combination',))[:2]}", k)
        elif not q.get("objectives"):
            top = (min if q["goal"]["direction"] == "min" else max)(w[1] for w in good.values())
            if abs(good[k][1] - top) > 1e-9 * max(1, abs(top)):
                self.no("ii", f"{where}: ★ gives {good[k][1]}, the best is {top}")

    def said(self, c, want, q, at=None):
        """vi: each sentence that says a limit is broken names a result, and there that result breaks its limit."""
        cols = {x["column"] for x in q["conditions"]}
        def walk(x):
            if isinstance(x, dict):
                if isinstance(x.get("text"), str) and "code" in x:
                    t = x["text"]
                    if re.search(r"\bIf .* breaks|outside the limit|over the limit if|breaks the limits? if", t) and not any(m in t.split(" is ", 1)[-1] or f"({m}" in t or f": {m}" in t for m in cols):
                        self.no("vi", "names no limit that is broken", t)
                    for m, v, side, lim in re.findall(r"(\S+) is (\S+): (over|under) the limit of (\S+) by", t):
                        if (float(v) > float(lim)) != (side == "over"):
                            self.no("vi", "the wrong side", t)
                for y in x.values():
                    walk(y)
            elif isinstance(x, list):
                for y in x:
                    walk(y)
        walk(c)

    def clean(self, text, what, lang):
        body = re.sub(r"<(script|style)\b.*?</\1>", " ", text, flags=re.S)
        body = re.sub(r"data:[^\"')]+", " ", body)
        body = re.sub(r"<[^>]+>", " ", body)
        if self.folder in text:
            self.no("v", f"{what} ({lang}) tells the folder it was made in")
        if m := re.search(r"⚠[^\n]{0,80}|\bundefined\b|\bNaN\b|\{\w+\}|\[your name\]|\[השם שלך\]", body):
            self.no("i", f"{what} ({lang}) prints", body[max(0, m.start() - 60): m.end() + 20])

    def report(self, q, lang):
        from test_report_sweep_part import _expand
        params = [n for n, *_ in self.tables[0].params]
        held = next((x for x, _, vs in self.tables[0].tested if x in self.used and len(vs) > 1), None)
        return _expand({"table": {"id": self.id, "question": q, "title": "t", "sections": [], "summary": [], "ready": True, "labels": {}, "columns": ["#rank", *params, "#goal", "#holds"], "axes": params[:1],
                                  "decision": {}, **({"across": {"column": held}} if held else {}), "include": {"plot": False, "map": False, "points": False, "contour": False, "table": True, "provenance": False}}}, ["top 4"], lang)[0]


ASKED: collections.Counter = collections.Counter()       # how many tables were asked each question


def failures(seeds, tmp, tame=False, whole=lambda s: True, tell=None):
    out = []
    for s in seeds:
        d = os.path.join(str(tmp), str(s))
        os.makedirs(d, exist_ok=True)
        w = Walk(s, d, tame, whole(s))
        found = w.run()
        out += found
        ASKED.update({k: 1 for k in w.asked})
        ASKED["tables"] += bool(w.asked)
        if tell:
            tell(s, found, w.refused)
        shutil.rmtree(d, ignore_errors=True)
    return out


@pytest.mark.parametrize("part", range(4))
def test_a_table_as_a_supplier_sends_it(part, tmp_path):
    bad = failures(range(part * 6, part * 6 + 6), tmp_path, whole=lambda s: s % 3 == 0)
    assert not bad, "\n".join(f"[{k}] {t}" for k, t in bad)


def _ranked_words(m):
    """FAIL, n/a and "<0.5" taken for 0"""
    from svcore import number_text
    real = number_text.numbers_of
    m.setattr("svcore.sweep.io.numbers_of", lambda cells, comma=False: (lambda n: n.where(n.notna() | cells.isna(), 0.) if n.notna().any() else n)(real(cells, comma)))


def _stale(m):
    """The table is not read again, only said to be: the rows of the file that was there before."""
    from app.routes import sweep as routes
    from svcore import sweep
    kept, real, opened = {}, sweep.build, routes.open_table

    def build(recipe):
        if str(recipe) not in kept:
            kept[str(recipe)] = real(recipe)
        return kept[str(recipe)]

    def first(path, progress=None):
        out = opened(path, progress)
        t = routes._get(out["id"])
        kept[str(routes._recipe(t))] = t["df"]
        return out
    m.setattr(sweep, "build", build)
    m.setattr(routes, "open_table", first)


def _all_by_one(m):
    from svcore.sweep import io
    real = io._own_marks

    def every(df, text, own, names, given):
        # (of the walk's files every column is written alike: the harm is seen where the others are read the other way)
        other = {",": ".", ".": ","}.get(next(iter((given or {}).values()), ""))
        return real(df, text, {**({i: other for i in range(df.shape[1])} if other else {}), **own}, names, given)
    m.setattr(io, "_own_marks", every)


PLANTED = {
    "a total is counted as a run": ("iii", lambda m: m.setattr("svcore.sweep.layout.left_out", lambda df, numbers: {})),
    "a percent is read without its sign": ("iii", lambda m: m.setattr("svcore.sweep.io.sign_of", lambda cells: "")),
    "a percent is read as words": ("iii", lambda m: m.setattr("svcore.number_text.sign_of", lambda cells: "")),
    "a word among the results is ranked": ("iii", _ranked_words),
    "a missing result is not looked at": ("ii", lambda m: (m.setattr("svcore.sweep.evaluate._goal_blank", lambda p, q: np.zeros(len(p.df), bool)), m.setattr("svcore.sweep.evaluate.breaks_one", lambda p, c: None))),
    "a point between thousands is a decimal mark": ("iii", lambda m: (m.setattr("svcore.number_text.point_thousands", lambda cells: False), m.setattr("svcore.sweep.io.point_thousands", lambda cells: False), m.setattr("svcore.sweep.readings.marks", lambda *a, **k: (None, {}, [])))),
    "an answer about one column is taken for the others too": ("iii", _all_by_one),
    "a result with its tolerance is words": ("iii", lambda m: m.setattr("svcore.sweep.io.undressed", lambda *a: ({}, {}))),
    "two spellings are two combinations": ("iii", lambda m: m.setattr("svcore.sweep.readings.join_labels", lambda *a: ([], []))),
    "-999 is a result": ("iii", lambda m: m.setattr("svcore.sweep.readings.codes", lambda *a: ([], [], {}))),
    "something is asked that nobody would ask": ("iii", lambda m: m.setattr("svcore.sweep.readings.grid", lambda df, join: [{"code": "q_similar", "args": {"column": str(df.columns[0]), "a": "a", "b": "b"}, "options": [{"similar": True}, {"similar": False}], "now": 1}] if join is None else [])),
    "the file of before is used again": ("vii", _stale),
}


@pytest.mark.parametrize("fault", PLANTED)
def test_a_planted_fault_turns_the_walk_red(fault, tmp_path, monkeypatch):
    """The walk could fail: each of these, put into the app, is caught - and by the invariant that is about it."""
    inv, plant = PLANTED[fault]
    plant(monkeypatch)
    for s in range(60):
        if any(k == inv for k, _ in failures([s], tmp_path, whole=lambda s: False)):
            return
    raise AssertionError(f"60 tables, and nobody saw that {fault}")


if __name__ == "__main__":
    import tempfile
    import warnings
    warnings.simplefilter("ignore")
    many, at = int(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 1000
    count, tables_, refused_ = collections.Counter(), collections.defaultdict(set), []

    def told(s, found, refused):
        for k, t in found:
            count[k] += 1
            tables_[k].add(s)
            print(f"[{k}] {t}", flush=True)
        if refused:
            refused_.append(refused)
            print("refused:", refused, flush=True)
        if (s - at) % 100 == 99:
            print(f"... {s - at + 1} tables, {sum(count.values())} failures, {len(refused_)} refused", flush=True)
    with tempfile.TemporaryDirectory() as tmp_:
        failures(range(at, at + many), tmp_, "tame" in sys.argv, lambda s: s % 10 == 0, told)         # (a page and a report each tenth: most of the time goes there)
    print({k: f"{count[k]} in {len(tables_[k])} tables" for k in INVARIANTS}, "refused:", len(refused_), "asked:", dict(ASKED))
