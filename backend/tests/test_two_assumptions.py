"""A person's table with TWO columns it must hold in - loads and temperatures -, one combination lacking one of its cases and a cell that is
text ("overload"): what *Decide* by one of them, its report and Results say, against the rows counted the plain way (a checker's own table,
2026-12-25: "8.38 is the best at 60 degrees" of a combination never run at 30 kN there; "10 of 38 break it" where 9 do)."""
import json
import random
import shutil

import pandas as pd
import pytest

from svcore.sweep.conclusion import conclusion
from svcore.sweep.decision import decide
from svcore.sweep.evaluate import answer, prepare
from svcore.sweep.transfer import transfer_spec

LOADS, TEMPS = (10, 20, 30), (-20, 60)


def made(g):
    rows = []
    lose, text = g.choice([0, .05, .2]), g.choice([0, .05, .15])
    for a in (4, 6, 8):
        for b in ("X12", "Z40"):
            mass = round(a + (b == "Z40") * .3 + g.random(), 2)
            for w in LOADS:
                for t in TEMPS:
                    if g.random() >= lose:
                        rows.append([a, b, w, t, "overload" if g.random() < text else round(a * 9 - w * g.uniform(.6, 1.4) + g.random() * 9, 1), mass])
    df = pd.DataFrame(rows, columns=["a", "b", "load", "temp", "cycles", "mass"])
    q = {"roles": {"a": "param", "b": "param", "load": "hold", "temp": "hold", "cycles": "output", "mass": "output"},
         "goal": {"column": "mass", "direction": "min"}, "conditions": [{"column": "cycles", "op": ">=", "value": g.choice([15, 25])}]}
    return df, q


def truth(df, limit, temps):
    """{(a, b): (state, mass)} over these temperatures: fails - a number breaks the limit; holds - a number within it in every case; else open."""
    out, cases = {}, set(map(tuple, df[df.temp.isin(temps)][["load", "temp"]].drop_duplicates().to_numpy()))
    for k, x in df[df.temp.isin(temps)].groupby(["a", "b"]):
        v = pd.to_numeric(x.cycles, errors="coerce")
        known = set(map(tuple, x[v.notna()][["load", "temp"]].to_numpy()))
        out[k] = ("fails" if (v < limit).any() else "holds" if known == cases else "open", x.mass.iloc[0])
    return out


@pytest.mark.parametrize("seed", range(24))
def test_a_missing_case_or_a_text_is_not_known_on_every_screen(seed):
    from app.sweep_transfer import markdown
    df, q = made(random.Random(seed))
    limit = q["conditions"][0]["value"]
    p = prepare(df, q)
    a = answer(p, q)
    c = conclusion(p, a, q)
    all_ = truth(df, limit, TEMPS)
    if any(s == "holds" for s, _ in all_.values()):
        best = min(m for s, m in all_.values() if s == "holds")
        assert c["best"]["goal"] == best, (c["best"], all_)
    broken = sum(s == "fails" for s, _ in all_.values())
    assert a["conditions"][0]["broken"] == broken, (a["conditions"][0], all_)
    r = transfer_spec(df, {**q, "assume": ["temp"]}, {"columns": ["temp"]})
    d, sets = decide(r), r["grid"]["sets"]
    for w in d.W:
        t = r["grid"]["cases"][w]["value"]
        mine = truth(df, limit, [t])
        whole = {m: k for k, (s, m) in reversed(mine.items()) if s == "holds"}      # (equal masses: the first)
        got = None if d.best[w] < 0 else tuple(sets[d.best[w]])
        if whole:
            assert got == whole[min(whole)], (t, got, mine)
        for i, k in enumerate(map(tuple, sets)):
            if whole and k in mine:
                assert d.ok(i, w) == (mine[k][0] == "holds"), (t, k, mine[k])
                assert d.judged(i, w) or mine[k][0] != "holds"
        per = next(x for x in r["perValue"] if x["value"] == t)
        if whole:
            assert (per["holding"], per["open"]) == (sum(s == "holds" for s, _ in mine.values()), sum(s == "open" for s, _ in mine.values())), (per, mine)
    # the page's own rules, with the same answer
    text = markdown(r, "en", figures=False)
    for line in text.splitlines():
        for t in TEMPS:
            mine = truth(df, limit, [t])
            if any(s == "holds" for s, _ in mine.values()) and line.startswith(f"| Tune for temp = {t} "):
                assert f"a {[k for k, (s, m) in mine.items() if s == 'holds' and m == min(m for s, m in mine.values() if s == 'holds')][0][0]}" in line, (line, mine)


def test_the_one_that_lacks_a_case_is_named():
    df = pd.DataFrame([[a, b, w, t, 50, a + (b == "Z40")] for a in (4, 6) for b in ("X12", "Z40") for w in LOADS for t in TEMPS if (a, b, w, t) != (6, "X12", 30, 60)],
                      columns=["a", "b", "load", "temp", "cycles", "mass"])
    q = made(random.Random(1))[1]
    c = conclusion((p := prepare(df, q)), answer(p, q), q)
    assert "a 6, b X12 has no result at load 30, temp 60: it is not compared with the best" in [x["text"] for x in c["head"]["notes"]]


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_the_page_decides_the_same_with_a_load_left_out():
    import os
    import subprocess
    core = os.path.join(os.path.dirname(__file__), "..", "app", "report_assets", "decision_core.js")
    asked = []
    for seed in range(25):
        df, q = made(random.Random(seed))
        r = transfer_spec(df, {**q, "assume": ["temp"]}, {"columns": ["temp"]})
        less = transfer_spec(df[df.load != 30], {**q, "assume": ["temp"]}, {"columns": ["temp"]})
        d, e = decide(r), decide(less)
        asked.append({"grid": r["grid"], "whole": [d.g["sets"][d.best[w]] if d.best[w] >= 0 else None for w in d.W], "less": [e.g["sets"][e.best[w]] if e.best[w] >= 0 else None for w in e.W]})
    js = ("const C = require(process.argv[1]); let s = ''; process.stdin.on('data', x => s += x).on('end', () => { const out = JSON.parse(s).map(x => ["
          "{}, { offScen: { load: [30] } }].map(o => { const g = o.offScen ? C.gridFromRuns(x.grid, o.offScen) : x.grid; const D = new C.Decision(g, Object.assign(C.defaults(g), o), ['temp']);"
          " return D.W.map(w => D.best[w] >= 0 ? g.sets[D.best[w]] : null); })); console.log(JSON.stringify(out)); });")
    out = json.loads(subprocess.run(["node", "-e", js, core], input=json.dumps(asked), capture_output=True, text=True, check=True).stdout)
    for n, (x, (whole, less)) in enumerate(zip(asked, out)):
        assert (whole, less) == (x["whole"], x["less"]), n
