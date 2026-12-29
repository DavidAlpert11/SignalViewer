"""J16: one maker of the page for the boss - the screen's, the command line's, its PDF and Word - and it says what the
conclusion says, about the chosen one also when it is not the best."""
import datetime
import json
import os
import re

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app import boss_file
from app.main import app
from signalviewer.cli import main
from svcore import study as S
from svcore.sweep import boss_page, boss_picture
from svcore.sweep.conclusion import conclusion
from svcore.sweep.evaluate import answer, prepare
from svcore.sweep.from_study import question_of_table

web = TestClient(app)
MINE = {"azimuth": 60, "distance": 1750, "gain": 1}


def program():
    """The people test's study: the best stands alone at gain 1.8; 60 / 1750 is solid, and payload 120 breaks it."""
    rows = []
    for a in range(20, 141, 20):
        for d in range(1000, 2251, 250):
            for g in (1, 1.4, 1.8):
                for w in (0, 5):
                    for y in (80, 100, 120):
                        miss = abs(a - 60) / 5 + abs(d - 1750) / 70 + abs(g - 1.4) * 9 + 14 + w * 0.1 + (23 if y == 120 else 0)
                        if (a, d, g) == (120, 1250, 1.8):
                            miss = 13 + (2 if y != 100 else 0) - (5 - w) * 0.1
                        rows.append({"azimuth": a, "distance": d, "gain": g, "wind": w, "payload": y, "miss": round(miss, 3)})
    return pd.DataFrame(rows)


@pytest.fixture(scope="module")
def made(tmp_path_factory):
    d = tmp_path_factory.mktemp("boss")
    df = program()
    runs = [f"r{i}" for i in range(len(df))]
    (d / "next").mkdir()
    df.assign(run_id=runs, round=1, state="done").to_csv(d / "next" / "collected_T1.csv", index=False)
    inputs = ["azimuth", "distance", "gain"]
    doc = {"version": 1, "name": "tune <b>& co</b>", "shared": [{"name": c} for c in inputs], "launcher": {"submit": ["Program", "{{azimuth}}"]},
           "tables": [{"id": "T1", "paths": ["next/collected_T1.csv"], "roles": {**{c: "shared" for c in inputs}, "wind": "scenario", "payload": "scenario", "miss": "output"},
                       "objective": {"expr": "miss", "sense": "min"}, "constraints": ["miss <= 30"], "assume": ["payload"]}],
           "search": {"params": {"azimuth": {"text": "20:20:140"}, "distance": {"text": "1000:250:2250"}, "gain": {"text": "1, 1.4, 1.8"}}}, "assumed": {"payload": 100},
           "chosen": {"set": MINE, "why": "gain 1 <script>alert(1)</script>", "when": "2026-12-24T10:00:00+00:00", "goal": 17.7, "best": None},
           "history": [{"round": 1, "proposals": [{"table": "T1", "run_id": i, "state": "done", "values": r} for i, r in zip(runs, df.drop(columns="miss").to_dict("records"))]}]}
    path = d / "s.svstudy.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    return str(path)


def asked(path):
    t = web.post("/api/sweep/open", json={"path": os.path.join(os.path.dirname(path), "next", "collected_T1.csv")}).json()
    return {"id": t["id"], "question": {"roles": {"azimuth": "param", "distance": "param", "gain": "param", "wind": "hold", "payload": "hold", "miss": "output", "run_id": "id", "round": "id", "state": "ignore"},
                                        "goal": {"column": "miss", "direction": "min"}, "conditions": [{"column": "miss", "op": "<=", "value": 30}], "study": {"path": path, "table": "T1"}}}


@pytest.mark.parametrize("lang", ["en", "he"])
def test_the_screens_page_and_the_command_lines_are_one(made, tmp_path, capsys, lang):
    body = {**asked(made), "lang": lang, "name": "Dana", "mine": "take it", "how": True}
    page = web.post("/api/sweep/boss", json=body).json()
    out = tmp_path / "page.html"
    assert main(["study-report", made, "--out", str(out), "--lang", lang, "--name", "Dana", "--mine", "take it", "--how", "--json"]) == 0
    r = json.loads(capsys.readouterr().out)
    assert (r["page"], r["decided"], r["made"]) == ("boss", True, "page")
    assert out.read_text(encoding="utf-8") == page["html"]
    saved = web.post("/api/sweep/boss/save", json={**body, "path": str(tmp_path / "b.html")}).json()
    assert saved["made"] == "page" and (tmp_path / "b.html").read_text(encoding="utf-8") == page["html"]
    assert f'dir="{"rtl" if lang == "he" else "ltr"}"' in page["html"] and ("בחרנו" if lang == "he" else "We choose") in page["title"]


def test_it_is_about_the_chosen_one_and_nothing_of_the_users_runs(made):
    page = web.post("/api/sweep/boss", json=asked(made)).json()["html"]
    c = web.post("/api/sweep/conclusion", json=asked(made)).json()
    text = re.sub("[\u2066-\u2069]", "", re.sub(r"<[^>]+>", " ", page.split("</head>")[1])).replace("\u00a0", " ")
    now, best = c["chosen"]["now"], c["best"]
    assert now["set"] != best["set"]
    b = boss_picture.number
    # the chosen one's own number, the best's beside it, and what the chosen gives when payload is 80 and 120
    row = next(r for r in c["table"]["rows"] if r["who"] == "chosen")
    assert f'<b class="ok"><bdi>{b(now["goal"])}</bdi></b>' in page and f"★ is lower: {b(best['goal'])}" in text
    for cell in row["cells"]:
        assert f">{b(cell['goal'])}</bdi>" in page
    assert f'class="bad"><bdi class="n">{b(row["cells"][-1]["goal"])}' in page and "If payload is 120" in text
    assert text.count("We choose azimuth 60, distance 1750, gain 1") and 'data-mark="check"' in page and 'data-mark="star"' in page
    assert "<script" not in page and "&lt;script&gt;" in page and "<b>& co" not in page
    assert not re.search(r"(src|href)=|url\(|@import", page)                                 # one file, nothing fetched


def test_nothing_chosen_says_so(made):
    q = asked(made)
    q["question"]["chosen"] = {}
    s = S.load(made)
    s.extra.pop("chosen")
    table, qq = question_of_table(s)
    p = prepare(table, qq)
    a = answer(p, qq)
    g = boss_page.page(p, a, qq, conclusion(p, a, qq, s, s.tables[0]), boss_file.words("en"), "en", s, s.tables[0], when=datetime.datetime(2026, 12, 24))
    assert not g.decided and g.title == "No recommendation yet" and "24 December 2026" in g.by and "★ " in g.lead
    assert g.sections[-1][1][0].startswith("Choose one") and 'class="not"' in g.html()


def test_every_combination_is_in_the_picture():
    """The needle: a picture of thousands is drawn by how many fall in a cell, and the lone extreme one is a dot of its own."""
    rng = np.random.default_rng(0)
    n = 30_000
    df = pd.DataFrame({"a": np.arange(n) % 200 * 1.0, "b": np.arange(n) // 200 * 1.0, "miss": rng.random(n) + 5})
    df.loc[777, "miss"] = 90.0
    q = {"roles": {"a": "param", "b": "param", "miss": "output"}, "goal": {"column": "miss", "direction": "min"}, "conditions": [{"column": "miss", "op": "<=", "value": 80}]}
    p = prepare(df, q)
    a = answer(p, q)
    g = boss_page.page(p, a, q, conclusion(p, a, q), boss_file.words("en"), title="t")
    svg = g.svg()
    assert f'data-points="{n}"' in svg and 'data-dense="1"' in svg and len(svg) < 600_000
    lone = re.search(r'<path d="(M[^"]*a1\.7[^"]*)" fill="none" stroke="#5a6979"', svg)      # over the limit: the hollow grey one
    assert lone and lone[1].count("M") == 1
    assert len(boss_file.raster(svg)) > 5000


def test_ready_tables_where_nothing_ran_everywhere():
    df = pd.DataFrame({"_source": ["A.csv"] * 2 + ["B.csv"] * 2, "Kp": [1, 2, 3, 4], "wind": [0, 5, 0, 5], "fuel": [8.5, 9.0, 7.7, 9.6]})
    q = {"roles": {"_source": "param", "Kp": "param", "wind": "hold", "fuel": "output"}, "goal": {"column": "fuel", "direction": "min"}, "conditions": [{"column": "fuel", "op": "<=", "value": 9}]}
    p = prepare(df, q)
    a = answer(p, q)
    g = boss_page.page(p, a, q, conclusion(p, a, q), boss_file.words("en"), title="three", how=True)
    assert g.each and [r[0] for r in g.each.rows] == ["wind 0", "wind 5"] and g.each.rows[0][2:] == ["★ 7.7", "Kp 3 (B)"]
    assert g.number is None and g.shown is None and "4 rows read" in g.html()
    q["sources_not_counted"] = ["A.csv"]
    assert boss_page.called(None, "three", prepare(df, q), q) == "three · B"


def test_its_pdf_and_word(made, tmp_path, monkeypatch):
    from signalviewer import browser
    body = {**asked(made), "lang": "he"}
    monkeypatch.setattr(browser, "find", lambda: None)                          # no browser on this computer: the report's engine
    r = web.post("/api/sweep/boss/save", json={**body, "path": str(tmp_path / "b.pdf")}).json()
    assert r["made"] == "report" and open(r["path"], "rb").read(5) == b"%PDF-"
    r = web.post("/api/sweep/boss/save", json={**body, "path": str(tmp_path / "b.docx")}).json()
    import docx
    text = "\n".join(x.text for x in docx.Document(r["path"]).paragraphs)
    assert "בחרנו" in text and len(docx.Document(r["path"]).inline_shapes) == 1
    assert web.post("/api/sweep/boss/save", json={**body, "path": str(tmp_path / "b.txt")}).status_code == 400


@pytest.mark.parametrize("v,want", [(12.625, "12.63"), (17.714, "17.71"), (13.0, "13"), (0.00012345, "1.23e-4"), (1234567.0, "1234567"), (1152, "1152"), (0.1 + 0.2, "0.3"), (None, "–"), (float("nan"), "–")])
def test_numbers_as_the_page_writes_them(v, want):
    assert boss_picture.number(v) == want


def test_a_ready_table_from_the_command_line(tmp_path, capsys):
    t = tmp_path / "design.csv"
    pd.DataFrame({"Kp": [1, 2, 3], "fuel": [9.0, 7.0, 8.0]}).to_csv(t, index=False)
    out = tmp_path / "page.html"
    assert main(["sweep", str(t), "--role", "Kp=param", "--goal", "fuel:min", "--page", str(out), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["page"] == str(out)
    page = web.post("/api/sweep/boss", json={"id": web.post("/api/sweep/open", json={"path": str(t)}).json()["id"], "title": "design",
                                             "question": {"roles": {"Kp": "param", "fuel": "output"}, "goal": {"column": "fuel", "direction": "min"}}}).json()
    assert out.read_text(encoding="utf-8") == page["html"] and "design" in page["html"]


def test_a_card_is_short_and_why_not_the_best_is_whole(made):
    plain = lambda x: re.sub("[\u2066-\u2069]", "", x)                                        # noqa: E731
    page = plain(web.post("/api/sweep/boss", json={**asked(made), "lang": "he"}).json()["html"])
    whole = plain(web.post("/api/sweep/boss", json={**asked(made), "how": True}).json()["html"])
    for x in (page, whole):
        cards = re.findall(r"<section[^>]*>(.*?)</section>", x)
        assert len(cards) >= 3 and all(c.count("<p>") <= boss_page.LINES for c in cards)
    assert "neighbours: " in whole[whole.index("How it was done"):]                          # the long sentence is there
    # a name and its value never part, nor stand as "azimuth = 120"
    why = re.search(r'<p class="why">(.*?)</p>', page)
    assert why and "(azimuth\u00a0120, distance\u00a01250, gain\u00a01.8; miss\u00a013)" in why[1] and " = " not in why[1]


def test_a_chosen_one_that_is_not_counted_now(made):
    """J13: the head stays the chosen one, with the reason; that its round is not counted is said, and nothing is claimed for it."""
    body = asked(made)
    s = S.load(made)
    table, q = question_of_table(s)
    df = pd.concat([table, table.assign(round=2, run_id="b" + table["run_id"].astype(str), miss=table["miss"] + 1)], ignore_index=True)
    from svcore.counted import Counting
    q["counting"] = Counting(not_counted={1})
    q["chosen"] = {"set": {**MINE, "gain": 1}, "why": "ours", "goal": 17.6}
    keep = ~((df["azimuth"] == 60) & (df["distance"] == 1750) & (df["gain"] == 1) & (df["round"] == 2))
    p = prepare(df[keep], q)
    a = answer(p, q)
    g = boss_page.page(p, a, q, conclusion(p, a, q), boss_file.words("en"), title="t")
    text = re.sub("[\u2066-\u2069]", "", g.html())
    assert g.decided and g.lead == "ours" and "Its round, 1, is not counted" in text.split('class="lim"')[1][:200]
    assert not any(t == "Why it can be trusted" for t, _, _ in g.sections) and '<b class=""><bdi>17.6' in text and "★ " in text
    assert body["id"]


def test_an_input_not_used_is_said_and_no_best_is_called_the_best_too_early(made):
    """K1: wind "not used" is said, with where ✓ was measured; the truth signer's: with runs missing the mark is the head's ○."""
    table, q = question_of_table(S.load(made))
    q["roles"] = {**q["roles"], "wind": "ignore"}
    q.update(chosen={"set": MINE, "why": "ours", "goal": 17.7}, assume=["payload"], assumed={"payload": 100})
    p = prepare(table, q)
    a = answer(p, q)
    c = conclusion(p, a, q)
    plain = lambda g: re.sub("[\u2066-\u2069]", "", g.markdown()).replace("\u00a0", " ")              # noqa: E731
    text = plain(boss_page.page(p, a, q, c, boss_file.words("en"), title="t"))
    assert "wind was not taken into account; ✓ was measured at wind " in text and "★ The best:" in text
    c["head"]["state"] = "missing"
    text = plain(boss_page.page(p, a, q, c, boss_file.words("en"), title="t"))
    assert "○ The best so far:" in text and "★ The best" not in text
    assert "wind לא נלקח בחשבון; ✓ נמדד" in plain(boss_page.page(p, a, q, c, boss_file.words("he"), "he", title="t"))


def test_my_conclusion_is_one_text_of_the_study(made, tmp_path, capsys):
    """K6: written once, it is on the page, on the command line's, and in the full report; empty on purpose stays empty."""
    d = json.loads(open(made, encoding="utf-8").read())
    d["my_conclusion"] = "Fly it at 60."
    with open(made, "w", encoding="utf-8") as fh:
        json.dump(d, fh)
    body = asked(made)
    assert "Fly it at 60." in web.post("/api/sweep/boss", json=body).json()["html"]
    assert "Fly it at 60." not in web.post("/api/sweep/boss", json={**body, "mine": ""}).json()["html"]
    for more in ([], ["--full"]):
        assert main(["study-report", str(made), "--out", str(tmp_path / "x.html"), *more]) == 0
        assert "Fly it at 60." in (tmp_path / "x.html").read_text(encoding="utf-8"), more


def by_wind():
    """Ready tables whose combinations were each measured at one wind: no best over all."""
    d = pd.DataFrame([[f"design_{t}.csv", 1 + i / 4, (0, 5)[i % 2], 10 - i + k, i] for k, t in enumerate("AB") for i in range(6)], columns=["_source", "Kp", "wind", "fuel", "over"])
    q = {"roles": {"_source": "param", "Kp": "param", "wind": "hold", "fuel": "output", "over": "output"}, "goal": {"column": "fuel", "direction": "min"},
         "conditions": [{"column": "over", "op": "<=", "value": 4}]}
    return d, q


@pytest.mark.parametrize("wind", ["hold", "ignore"])
@pytest.mark.parametrize("lang", ["en", "he"])
def test_my_own_words_with_nothing_chosen_are_the_conclusion(wind, lang):
    """Yael: "recommended design_B" was typed, and stood under the big "no recommendation yet", with "choose one" as the next step - on the
    page and in the report. And the limits were left out where nothing was chosen."""
    from app.report_words import WORDS
    d, q = by_wind()
    q["roles"]["wind"] = wind
    p = prepare(d, q)
    a, W, mine = answer(p, q), WORDS[lang], "Take design_B at wind 5."
    c = conclusion(p, a, q)
    g, bare = boss_page.page(p, a, q, c, W, lang, title="t", mine=mine), boss_page.page(p, a, q, c, W, lang, title="t")
    for text in (g.html(), g.markdown()):
        assert W["bpNotYet"] not in text and W["bpNextChoose"] not in text and text.index(W["tpBossMine"]) < text.index(mine) < text.index("fuel")
    assert not g.decided and 'class="not"' not in g.html()
    assert bare.title == W["bpNotYet"] and W["bpNextChoose"] in bare.html()
    for x in (g, bare):
        assert re.sub("[\u2066-\u2069]", "", x.html()).count("over " + W["rvAtMost"].format(v=4)) == 1
    from app.routes.sweep import _register
    from test_report_sweep_part import _expand
    said = _expand({"table": {"id": _register(d, "", "t", 0)["id"], "question": q, "title": "t", "mine": mine, "ready": True}}, lang=lang)[0]
    assert W["bpNotYet"] not in said and W["bpNotYetWhy"].split(".")[0] not in said and said.index(mine) < said.index("fuel"), said[:500]


def test_what_is_not_counted_is_said(tmp_path):
    """A round unticked: "all 60 runs came back", and not a word of the round left out, whose results were better."""
    from app.report_words import WORDS
    rows = [[k, f"r{k}{i}", i, 10.0 * k + i] for k in (1, 2) for i in range(3)]
    d = pd.DataFrame(rows, columns=["round", "run_id", "gain", "miss"])
    d.to_csv(tmp_path / "t.csv", index=False)
    body = {"id": web.post("/api/sweep/open", json={"path": str(tmp_path / "t.csv")}).json()["id"],
            "question": {"roles": {"gain": "param", "miss": "output", "round": "id", "run_id": "id"}, "goal": {"column": "miss", "direction": "min"}, "conditions": [], "study": {"not_counted": [1]}}}
    for lang in ("en", "he"):
        said = re.sub("[\u2066-\u2069]", "", web.post("/api/sweep/boss", json={**body, "lang": lang}).json()["html"])
        assert WORDS[lang]["tpOut"].format(list=1) in said
    d, q = by_wind()
    p = prepare(d, q := {**q, "sources_not_counted": ["design_A.csv"]})
    a = answer(p, q)
    assert "Not counted: design_A." in re.sub("[\u2066-\u2069]", "", boss_page.page(p, a, q, conclusion(p, a, q), WORDS["en"], title="t").html())


def test_two_limits_on_one_column_are_said_once():
    """"flight_time at most 25, at most 30": the tighter says it all."""
    d, q = by_wind()
    d["fuel"] += 10.0
    lim = lambda c, o, v, **k: {"column": c, "op": o, "value": v, **k}                                    # noqa: E731
    q["conditions"] = [lim("fuel", "<=", 30), lim("over", "<=", 4), lim("fuel", "<=", 25), lim("fuel", ">=", 1)]
    assert [x["value"] for x in boss_page.tightest(q["conditions"])] == [25, 4, 1] and len(boss_page.tightest(q["conditions"], True)) == 4
    assert [x["op"] for x in boss_page.tightest([lim("a", "<=", 3), lim("a", "<", 3), lim("a", ">=", 3, mode="only")])] == ["<", ">="]
    p = prepare(d, q)
    a = answer(p, q)
    text = re.sub("[\u2066-\u2069]", "", boss_page.page(p, a, q, conclusion(p, a, q), boss_file.words("en"), title="t", how=True).html())
    assert "at most 25, over at most 4, fuel at least 1" in text and "at most 30" not in text and "30" not in text.split("The limits:")[1][:60]


def test_the_best_at_each_wind_by_two_goals_says_both():
    """The best by fuel and overshoot together stood under "fuel" alone, higher than another table's fuel."""
    d, q = by_wind()
    q["objectives"] = [{"column": "fuel", "direction": "min"}, {"column": "over", "direction": "min"}]
    p = prepare(d, q)
    a = answer(p, q)
    each = boss_page.page(p, a, q, conclusion(p, a, q), boss_file.words("en"), title="t").each
    assert each is not None and each.head[2] == "fuel + over" and all(re.search(r"★ .?fuel [\d.]+, over [\d.]+", r[2]) for r in each.rows), each


def test_the_next_step_is_the_one_results_offers():
    """Results says "Set the goal", and the page said "Choose one, with the reason"; none within the limits: there is none to choose."""
    d, q = by_wind()
    say = lambda q: boss_page.page(p := prepare(d, q), a := answer(p, q), q, conclusion(p, a, q), boss_file.words("en"), title="t").html()          # noqa: E731
    assert "Set the goal" in say({**q, "goal": None}) and "Choose one" not in say({**q, "goal": None})
    assert "Choose one" not in say({**q, "conditions": [{"column": "over", "op": "<=", "value": -1}]})


def test_a_column_of_the_apps_own_is_never_an_input_left_out(made):
    """Truth 4: with a failed run `state` varies, and the page said "state was not taken into account; ✓ was measured at state done"."""
    from svcore.sweep import describe
    from svcore.sweep.shape import left_out
    table, q = question_of_table(S.load(made))
    n = len(table)
    table = table.assign(state=["failed" if i % 9 == 0 else "done" for i in range(n)], matched=[i % 2 for i in range(n)], table=[f"T{i % 2}" for i in range(n)], _source=[f"f{i % 3}.csv" for i in range(n)], per=range(1, n + 1))
    for c in ("per", "state", "matched", "table", "_source", "run_id", "round"):
        q["roles"][c] = "ignore"
    q["roles"]["wind"] = "ignore"
    q.update(chosen={"set": MINE, "why": "ours", "goal": 17.7}, assume=["payload"], assumed={"payload": 100})
    p = prepare(table, q)
    a = answer(p, q)
    text = re.sub("[\u2066-\u2069]", "", boss_page.page(p, a, q, conclusion(p, a, q), boss_file.words("en"), title="t").markdown())
    assert re.findall(r"(\w+) was not taken into account", text) == ["wind"]
    assert [x["column"] for x in left_out(table, q["roles"], {x["name"]: x["role"] for x in describe(table)}, p, a["data"])] == ["wind"]


def _ranked(made, change):
    """The study changed and saved; its page's text, its ranking."""
    from svcore import sweeps_common
    d = json.loads(open(made, encoding="utf-8").read())
    change(d)
    with open(made, "w", encoding="utf-8") as fh:
        json.dump(d, fh)
    s = S.load(made)
    table, q = question_of_table(s)
    p = prepare(table, q)
    a = answer(p, q)
    g = boss_page.page(p, a, q, conclusion(p, a, q, s, s.tables[0]), boss_file.words("en"), study=s, table=s.tables[0], title="t", how=True)
    return re.sub("[\u2066-\u2069]", "", g.markdown()).replace("\u00a0", " "), a, sweeps_common.rank(s)


def test_the_chosen_one_that_fails_is_said_once_beside_the_number(made):
    """Truth 4, 3: it stood twice under *What would change it*, and nowhere else."""
    text, _, _ = _ranked(made, lambda d: d["tables"][0].update(constraints=["miss <= 15"]))
    assert text.count("does not meet the limit now") == 1
    assert text.index("does not meet the limit now") < text.index("What is known of it") and "Allowed: at most 15. The chosen one does not" in text


def test_with_nothing_chosen_a_limit_is_told_once(made):
    """Truth 4, 6: "time 21.5 of at most 24" in the head, and "time is 21.5, at most 24." again under the number."""
    path = os.path.join(os.path.dirname(made), "next", "collected_T1.csv")
    df = pd.read_csv(path)
    df.assign(time=21.5).to_csv(path, index=False)

    def change(d):
        d.pop("chosen")
        d["tables"][0]["constraints"].append("time <= 24")
        d["tables"][0]["roles"]["time"] = "output"
    text, _, _ = _ranked(made, change)
    head, rest = text.split("**13** ")
    assert "time 21.5 of at most 24" in head and "21.5" not in rest.split("**What is known of it")[0], text[:900]


def test_the_rows_left_out_are_counted_one_way(made):
    """Truth 4, 4: rows run again and rows of another payload: the command line split them 6 and 16, the page 2 and 20."""
    path = os.path.join(os.path.dirname(made), "next", "collected_T1.csv")
    df = pd.read_csv(path)
    old = df[(df["azimuth"] == 60) & (df["distance"] == 1750)]
    pd.concat([old.assign(run_id="old" + old["run_id"].astype(str), round=0), df]).to_csv(path, index=False)

    def change(d):
        d["history"].insert(0, {"round": 0, "proposals": [{"table": "T1", "run_id": f"old{i}", "state": "done", "values": v} for i, v in
                                                         zip(old["run_id"], old[["azimuth", "distance", "gain", "wind", "payload"]].to_dict("records"))]})
        d["tables"][0]["drop"] = {"payload": [80, 120]}
    _, a, r = _ranked(made, change)
    cuts = [{x["code"]: x["n"] for x in on["computed_on"]["cut"]} for on in (a, r)]
    assert cuts[0] == cuts[1] and len(cuts[0]) == 2, cuts


def test_how_it_was_done_tells_an_assumption_from_what_must_hold(made):
    """The truth signer: "Must hold at every wind, payload" of a payload that is assumed."""
    text, _, _ = _ranked(made, lambda d: None)
    assert "Must hold at every wind." in text and "Assumed: payload 100." in text


def test_a_places_number_is_not_read_as_a_value():
    """"4 flow 8, fan 1000": the number of the place stood like a value; in the report's text it is no numbered list either."""
    import dataclasses
    from svcore.sweep import boss_page
    made = {f.name: None for f in dataclasses.fields(boss_page.Page) if f.default is dataclasses.MISSING and f.default_factory is dataclasses.MISSING}
    page = boss_page.Page(**{**made, "title": "T", "by": "", "lead": "Lowest cost: 40\n4. flow 8, fan 1000", "limits": [], "sections": [], "small": None, "how": None, "number": None, "mine": "", "why": "", "each": None})
    assert "4\\. flow 8, fan 1000" in page.markdown()
