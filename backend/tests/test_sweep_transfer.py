"""TR1: a Sweeps study across a column's values - the set chosen for one value, run on the others (svcore/sweep/transfer.py),
its report (app/sweep_transfer.py) in every format, the API, the [[sweep]] part and the command line."""
import json
import os

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app import sweep_decision, sweep_transfer
from app.main import app
from app.reportparts import expand_all
from app.store import Store
from svcore import sweep
from svcore.sweep.evaluate import QuestionError
from svcore.sweep.transfer import ROBUST, transfer

HERE = os.path.dirname(__file__)
EX = os.path.join(HERE, "..", "..", "examples", "sweeps")
TABLE = os.path.join(EX, "payload_transfer.csv")
STUDY = os.path.join(EX, "payload_transfer.svsweep")
client = TestClient(app, base_url="http://127.0.0.1")


def _q():
    q = sweep.question_of_study(json.load(open(STUDY, encoding="utf-8")))
    return q


@pytest.fixture(scope="module")
def r():
    return transfer(sweep.read_any(TABLE), _q(), "payload_kg")


def _first(r, anchor):
    return next(c for c in r["chosen"] if c["anchor"] == anchor and c["place"] == 1)


def test_each_value_alone_is_the_split_answer(r):
    df, q = sweep.read_any(TABLE), _q()
    for pv in r["perValue"]:                       # the same answer as the question asked with only that value kept
        a = sweep.answer(sweep.prepare(df, {**q, "holdValues": {"payload_kg": [pv["value"]]}}), q)
        assert pv["holding"] == a["counts"]["holding"] and pv["sets"] == a["counts"]["sets"]
    assert [pv["holding"] for pv in r["perValue"]] == [6, 16, 13]


def test_a_set_chosen_for_one_value_on_the_others(r):
    one = _first(r, 1)
    assert one["params"] == {"kp": 1.0, "kd": 0.1, "filter_hz": 20}
    assert [a["holds"] for a in one["at"]] == [True, False, False]
    labels = [c["label"] for c in r["conditions"]]
    assert [labels[a["binding"]] for a in one["at"][1:]] == ["tracking_error_deg <= 4"] * 2      # too soft when heavier
    three = _first(r, 3)
    assert not three["at"][0]["holds"] and labels[three["at"][0]["binding"]] == "overshoot_pct <= 12"
    for c in (one, three):                         # its own value: the best there, no loss, rank 1
        own = next(a for a in c["at"] if a["value"] == c["anchor"])
        assert own["loss"] == pytest.approx(0) and own["rank"] == 1
    held = [a for c in r["chosen"] for a in c["at"] if a.get("ran") and a["holds"]]
    assert all(a["loss"] >= -1e-9 for a in held)  # where it holds, never better than that value's best


def test_the_robust_choice_holds_everywhere_and_its_limit_moves(r):
    rob = _first(r, ROBUST)
    assert rob["holdsIn"] == 3 and rob["params"] == {"kp": 1.2, "kd": 0.15, "filter_hz": 40}
    labels = [c["label"] for c in r["conditions"]]
    assert [labels[a["binding"]] for a in rob["at"]] == ["overshoot_pct <= 12", "tracking_error_deg <= 4", "motor_temp_c <= 85"]
    assert rob["maxLoss"] == pytest.approx(1.78, abs=0.05)
    norm = [x["norm"] for x in rob["at"][2]["conditions"]]
    assert min(norm) == norm[rob["at"][2]["binding"]] and min(norm) >= 0


def test_each_run_of_a_chosen_set_at_each_value(r):
    one = _first(r, 1)
    at3 = one["at"][2]["runs"]                     # chosen for 1 kg, flown at 3 kg: one run per scenario
    assert len(at3["scenario"]) == 6 and at3["scenario"][0] == "wind_mps = 0, gusts = none"
    assert max(at3["goal"]) == pytest.approx(one["at"][2]["goal"])               # the goal's worst case is its worst run
    lim = r["conditions"][0]
    assert lim["op"] == "<=" and sum(v > lim["limit"] for v in at3["conditions"][0]) == 2   # 2 of 6 past the tracking limit
    assert max(at3["conditions"][0]) == pytest.approx(one["at"][2]["conditions"][0]["worst"])
    assert r["perValue"][0]["bestRuns"]["goal"] == one["at"][0]["runs"]["goal"]  # its own value: it is the best


def test_the_parallel_plot_runs_and_its_colour(r):
    axes, sets = sweep_transfer.parallel_runs(r)
    assert axes == ["kp", "kd", "filter_hz", "payload_kg", "wind_mps", "gusts", "tracking_error_deg", "overshoot_pct", "motor_temp_c", "energy_wh"]
    assert len(sets) == 4 and all(len(rows) == 18 for _, rows in sets)            # 3 payloads x 6 scenarios each
    assert all(row["#colour"] == row["energy_wh"] for _, rows in sets for row in rows)   # by default: the goal
    _, by_rank = sweep_transfer.parallel_runs(r, "#rank")
    one = by_rank[0][1]                            # chosen for 1 kg: rank 1 there, no rank where it fails
    assert {row["#colour"] for row in one if row["payload_kg"] == 1} == {1} and all(row["#colour"] is None for row in one if row["payload_kg"] != 1)
    pytest.importorskip("matplotlib")
    assert sweep_transfer.fig_parallel(r, sweep_transfer.S["en"], "overshoot_pct")[:4] == b"\x89PNG"


def test_the_words_are_the_study_s_own(r):
    opts = {"texts": {"he": {"summary": "תמצית", "holding": ""}, "en": {"summary": "In short"}}, "colour": "#rank"}
    he = sweep_transfer.markdown(r, "he", figures=False, opts=opts)
    assert "## תמצית" in he and "בתוך כל הגבולות" in he               # an empty word keeps the default
    assert "## In short" in sweep_transfer.markdown(r, "en", figures=False, opts=opts)
    assert "## Summary" in sweep_transfer.markdown(r, "en", figures=False)


def test_top_and_anchors():
    r = transfer(sweep.read_any(TABLE), _q(), "payload_kg", anchors=[2], top=3, robust=False)
    assert [(c["anchor"], c["place"]) for c in r["chosen"]] == [(2, 1), (2, 2), (2, 3)]
    goals = [c["at"][1]["goal"] for c in r["chosen"]]
    assert goals == sorted(goals)                  # the best first (energy: least)


def test_a_parameter_column_studied_value_by_value():
    r = transfer(sweep.read_any(TABLE), _q(), "filter_hz", top=1)
    assert r["values"] == [20, 40, 80] and r["params"] == ["kp", "kd"]           # no longer a parameter of the sets


def test_what_cannot_be_studied_says_why():
    df, q = sweep.read_any(TABLE), _q()
    with pytest.raises(QuestionError, match="output"):
        transfer(df, q, "energy_wh")
    with pytest.raises(QuestionError, match="goal"):
        transfer(df, {**q, "goal": None}, "payload_kg")
    with pytest.raises(QuestionError, match="No column"):
        transfer(df, q, "nope")
    with pytest.raises(QuestionError, match="not one of the values"):
        transfer(df, q, "payload_kg", anchors=[7])


def test_the_report_in_every_format(r, tmp_path):
    md = sweep_transfer.markdown(r, "en", figures=False)
    assert "## Summary" in md and "**Robust (every value)**" in md and "fails at payload_kg = 2" in md
    assert "| payload_kg = 1 | 54.74 (+0.0 %) | ✗ 65.65 (tracking_error_deg <= 4) |" in md
    only = sweep_transfer.markdown(r, "en", {"goal": False, "matrix": False, "margins": False, "sets": False, "values": False}, figures=False)
    assert "## Summary" in only and "## The sets chosen" not in only
    assert "איזה כיוונון לבחור כש-payload_kg לא ידוע בוודאות" in sweep_transfer.markdown(r, "he", figures=False)   # R48-C6: the question, plainly
    p = sweep_transfer.write(r, "csv", str(tmp_path / "a"))
    head = open(p, encoding="utf-8").readline()
    assert p.endswith(".csv") and head.startswith("anchor,place,kp,kd,filter_hz,value,")
    assert json.load(open(sweep_transfer.write(r, "json", str(tmp_path / "a")), encoding="utf-8"))["column"] == "payload_kg"
    pytest.importorskip("matplotlib")
    one = open(sweep_transfer.write(r, "html", str(tmp_path / "a")), encoding="utf-8").read()
    assert 'class="sv-dec"' in one and "## " not in one          # TR16: one report - the document's page, the decision live
    page = sweep_transfer.html_page(r, "en")
    # TR12: every figure live in the page (SVG with each point's words), not a picture
    assert "The loss against each value" in page and page.count('<div class="svl"') == 7 and '<img class="pic"' not in page
    # TR4: the page's own parallel plot - the colour chosen and the runs filtered on the page, every run in it
    import re
    blob = json.loads(re.search(r'<script type="application/json" class="data">(.*?)</script>', page, re.S).group(1))
    assert blob["colour"] == "energy_wh" and blob["colours"][0] == "#rank" and "wind_mps" in blob["colours"]
    assert [len(x["runs"]) for x in blob["sets"]] == [18, 18, 18, 18] and blob["limits"]["overshoot_pct"]["limit"] == 12
    ev = [dict(zip(blob["every"]["cols"], row)) for row in blob["every"]["rows"]]    # REV B6: by columns, each name once
    assert len(ev) == 1080 and sum(x["#chosen"] for x in ev) == 72   # TR6: every set, the chosen ones marked
    pytest.importorskip("docx")
    for fmt in ("pdf", "docx"):
        assert os.path.getsize(sweep_transfer.write(r, fmt, str(tmp_path / "a"))) > 20000


def _open():
    o = client.post("/api/sweep/open", json={"path": TABLE}).json()
    return o["id"], _q()


def test_the_api_answers_and_saves():
    tid, q = _open()
    a = client.post("/api/sweep/across", json={"id": tid, "question": q, "across": {"column": "payload_kg"}})
    assert a.status_code == 200 and len(a.json()["chosen"]) == 4
    bad = client.post("/api/sweep/across", json={"id": tid, "question": q, "across": {"column": "energy_wh"}})
    assert bad.status_code == 400 and "output" in bad.json()["detail"]


def test_the_api_gives_the_words():
    he = client.get("/api/sweep/across/texts", params={"lang": "he"}).json()
    assert he["holding"] == "בתוך כל הגבולות" and "{c}" in he["title"]


def test_the_api_writes_the_report(tmp_path):
    tid, q = _open()
    s = client.post("/api/sweep/across", json={"id": tid, "question": q, "across": {"column": "payload_kg", "include": {"goal": False, "margins": False}},
                                               "format": "md", "path": str(tmp_path / "rep")}).json()
    text = open(s["path"], encoding="utf-8").read()
    assert s["path"].endswith(".md") and "## The loss against" in text and "## Which condition limits" not in text


def test_in_the_sweep_part_of_the_report():
    tid, q = _open()
    items = [{"kind": "part", "part": "sweep", "arg": "", "opts": [], "runs": [],
              "sweep": {"table": {"id": tid, "question": q, "labels": {}, "across": {"column": "payload_kg"}}}}]
    out, _ = expand_all(Store(), "⟦0⟧", items, "en")
    assert "### Which setting to choose when payload_kg is not known for sure" in out and "#### Summary" in out


def test_the_report_as_the_writer_s_own_text():
    """TR5: the headings and notes as words in the report document, each part a live [[sweep across KEY]]."""
    tid, q = _open()
    spec = {"column": "payload_kg", "include": {"goal": False}, "texts": {"he": {"summary": "תמצית"}}}
    text = client.post("/api/sweep/across", json={"id": tid, "question": q, "across": spec, "lang": "he", "skeleton": True}).json()["text"]
    assert "## תמצית\n\n[[sweep across summary]]" in text and "[[sweep across parallel]]" in text and "across goal]]" not in text
    table = {"id": tid, "question": q, "labels": {}, "across": spec}
    def part(arg):
        items = [{"kind": "part", "part": "sweep", "arg": arg, "opts": [], "runs": [], "sweep": {"table": table}}]
        return expand_all(Store(), "⟦0⟧", items, "en")[0]
    one = part("across summary")
    assert "Robust (every value)" in one and "##" not in one                 # the part alone: the words are the writer's
    assert "| payload_kg = 1 |" in part("across matrix") and "no such part" in part("across nope")
    table["across"] = {}
    assert "Across a column is not set" in part("across sets")


def test_the_command_line(tmp_path, capsys):
    from signalviewer.cli import main
    assert main(["sweep-across", TABLE, "--question", STUDY, "--only", "summary"]) == 0       # the study's column
    assert "Robust (every value)" in capsys.readouterr().out
    out = tmp_path / "x.csv"
    assert main(["sweep-across", TABLE, "--question", STUDY, "--column", "payload_kg", "--anchors", "1,3", "--top", "2", "--out", str(out)]) == 0
    assert out.exists()
    cfg = tmp_path / "c.json"
    cfg.write_text(json.dumps({"texts": {"en": {"summary": "In short"}}}), encoding="utf-8")
    assert main(["sweep-across", TABLE, "--question", STUDY, "--config", str(cfg), "--colour", "#rank", "--only", "summary"]) == 0
    assert "## In short" in capsys.readouterr().out
    assert main(["sweep-across", TABLE, "--question", STUDY, "--column", "energy_wh"]) == 2


# ------------------------------------------------------------------------------- TR9: working assumptions
def test_one_column_given_as_a_list_is_the_same_answer(r):
    """TR9: one working assumption is Across a column as before - the same numbers, the same keys."""
    r1 = transfer(sweep.read_any(TABLE), _q(), ["payload_kg"])
    assert r1["values"] == r["values"] and r1["column"] == "payload_kg" and r1["columns"] == ["payload_kg"]
    assert [c["params"] for c in r1["chosen"]] == [c["params"] for c in r["chosen"]]
    assert all(c["sensitivity"] is None for c in r1["chosen"])


def test_two_assumptions_each_combination_against_each_other():
    """TR9: payload x wind - every combination the table has is a value; the set chosen for one is run at every other;
    each chosen set's sensitivity takes each assumption alone wrong."""
    df, q = sweep.read_any(TABLE), _q()
    r2 = transfer(df, q, ["payload_kg", "wind_mps"])
    assert r2["column"] == "payload_kg / wind_mps" and len(r2["values"]) == 9 and r2["values"][0] == "1 / 0"
    assert r2["combos"][0] == [1, 0]
    c = _first(r2, "2 / 6")
    assert len(c["at"]) == 9 and c["at"][4]["loss"] == pytest.approx(0)      # its own combination: the best there
    sens = {x["column"]: x for x in c["sensitivity"]}
    assert sens["payload_kg"]["cells"] == 2 and sens["wind_mps"]["cells"] == 2
    # payload alone wrong = 1 / 6 and 3 / 6: the same cells as the matrix row says
    want = [a for a, v in zip(c["at"], r2["values"]) if v in ("1 / 6", "3 / 6")]
    assert sens["payload_kg"]["fails"] == sum(1 for a in want if not a["holds"])
    rob = _first(r2, ROBUST)
    assert rob["holdsIn"] == 9 and rob["sensitivity"] is None
    # every run carries each assumption's own value (the parallel plot's axes)
    assert {"payload_kg", "wind_mps", "payload_kg / wind_mps"} <= set(r2["every"]["runs"][0])


def test_pairing_by_index_left_out_and_the_limits():
    df, q = sweep.read_any(TABLE), _q()
    assert transfer(df, q, ["payload_kg", "wind_mps"], pairing="index")["values"] == ["1 / 0", "2 / 6", "3 / 12"]
    r3 = transfer(df, q, ["payload_kg", "wind_mps"], drop=[[1, 0], [3, 12]])
    assert "1 / 0" not in r3["values"] and "3 / 12" not in r3["values"] and len(r3["values"]) == 7
    assert len(transfer(df, q, ["payload_kg", "wind_mps", "gusts"])["values"]) == 18
    with pytest.raises(QuestionError, match="as many values"):
        transfer(df, q, ["payload_kg", "gusts"], pairing="index")
    with pytest.raises(QuestionError, match="output"):
        transfer(df, q, ["payload_kg", "energy_wh"])


def test_the_study_s_assumptions_the_report_and_the_command_line(tmp_path, capsys):
    """TR9: the question's `assume` (the Columns step's role) is what Across studies when no column is given; the report
    has *Which wrong assumption costs most*; the command line takes --column twice."""
    from svcore.sweep.transfer import transfer_spec
    df, q = sweep.read_any(TABLE), {**_q(), "assume": ["payload_kg", "wind_mps"]}
    r2 = transfer_spec(df, q, {})
    assert r2["columns"] == ["payload_kg", "wind_mps"]
    md = sweep_transfer.markdown(r2, "en", figures=False)
    assert "Which wrong assumption costs most" in md and "payload_kg alone wrong" in md
    assert "איזו הנחה שגויה" in sweep_transfer.markdown(r2, "he", {"sensitivity": True}, figures=False)
    assert sweep_transfer.piece(transfer(df, _q(), "payload_kg"), "sensitivity", sweep_transfer.texts_of("en")) == ""
    from signalviewer import cli
    code = cli.main(["sweep-across", TABLE, "--question", STUDY, "--column", "payload_kg", "--column", "wind_mps",
                     "--drop", "1,0", "--only", "sensitivity"])
    out = capsys.readouterr().out
    assert code == 0 and "wind_mps alone wrong" in out and "| payload_kg / wind_mps = 1 / 0 |" not in out


def test_the_job_has_progress_and_its_answer():
    """TR9: Across as a background job (a big table: seconds per combination) - progress, then the same answer."""
    import time
    opened = client.post("/api/sweep/open", json={"path": TABLE}).json()
    q = {**_q(), "assume": ["payload_kg", "wind_mps"]}
    j = client.post("/api/jobs", json={"kind": "sweepAcross", "body": {"id": opened["id"], "question": q, "across": {}}}).json()
    for _ in range(200):
        j = client.get(f"/api/jobs/{j['id']}").json()
        if j["state"] != "running":
            break
        time.sleep(0.05)
    assert j["state"] == "done" and len(j["result"]["values"]) == 9


def test_the_three_assumptions_example():
    """TR9's example (owner, 2026-12-06: "an example with 3 variables as working assumptions"): the study names its
    assumptions and leaves one combination out; each assumption alone wrong has its own cost."""
    from svcore.sweep.transfer import transfer_spec
    study = json.load(open(os.path.join(EX, "mission_assumptions.svsweep"), encoding="utf-8"))
    df, q = sweep.read_any(os.path.join(EX, "mission_assumptions.csv")), sweep.question_of_study(study)
    spec = study["question"]["across"]
    assert study["question"]["assume"] == ["payload_kg", "wind_mps", "air_temp_c"]
    r = transfer_spec(df, q, spec)
    assert len(r["values"]) == 26 and "3 / 12 / 40" not in r["values"]          # 27 combinations, one left out
    planned = _first(r, "2 / 6 / 20")
    sens = {x["column"]: x for x in planned["sensitivity"]}
    assert list(sens) == ["payload_kg", "wind_mps", "air_temp_c"]
    assert sens["payload_kg"]["fails"] == 2 and sens["air_temp_c"]["fails"] == 1   # the payload costs most; a cold day too


def test_the_goal_at_every_value(r):
    """TR10 (owner, 2026-12-06: "a chart of what the optimized output gets in every option"): each value's range of the
    goal over the sets that hold, the part `level` with its picture."""
    for pv in r["perValue"]:
        lo, hi = pv["goalRange"]
        assert lo <= pv["best"] <= hi                      # least energy: the best is the bottom of the band
        assert pv["best"] == pytest.approx(lo)
    md = sweep_transfer.markdown(r, "en", {k: k == "level" for k in sweep_transfer.PARTS})
    assert "## energy_wh at every value" in md and md.count("data:image/png;base64,") == 1
    assert "## energy_wh בכל ערך" in sweep_transfer.markdown(r, "he", {k: k == "level" for k in sweep_transfer.PARTS})


def test_a_big_table_every_run_counted_and_asked_once(monkeypatch):
    """Owner, 2026-12-06 ("an 800 MB CSV - Across and Put in the report took long"): the runs read as whole columns,
    the page gets each cell's runs as height steps with counts past PAGE_RUNS (every run counted), the same question
    is answered once, the report's pictures keep every run (dots per pixel, lines as density)."""
    import numpy as np
    import pandas as pd
    from svcore.sweep import transfer as tr
    base = sweep.read_any(TABLE)
    df = pd.concat([base.assign(seed=s) for s in range(4)], ignore_index=True)
    df["energy_wh"] = df["energy_wh"] + np.repeat(np.arange(4) * 0.01, len(base))
    q = {**_q(), "roles": {**_q()["roles"], "seed": "hold"}}
    monkeypatch.setattr(tr, "PAGE_RUNS", 10)                       # 6 scenarios x 4 seeds = 24 runs a cell
    r = tr.transfer_spec(df, q, {"column": "payload_kg"})
    assert tr.transfer_spec(df, q, {"column": "payload_kg", "include": {"matrix": False}}) is r   # asked once
    a = _first(r, 1)["at"][1]
    assert len(a["runs"]["goal"]) == 24 and a["runs"]["scenario"][0].startswith("wind_mps = ")
    page = tr.for_page(r, cap=10)
    b = _first(page, 1)["at"][1]
    assert sum(b["runs"]["w"]["goal"]) == 24 == b["runs"]["n"] and b["runs"]["values"] == {}
    assert min(b["runs"]["goal"]) == min(a["runs"]["goal"]) and max(b["runs"]["goal"]) == max(a["runs"]["goal"])
    assert _first(r, 1)["at"][1]["runs"]["values"]                  # the shared answer is not changed
    dots = sweep_transfer._pixel_dots(list(np.linspace(0, 1, 5000)) + [7.0])
    assert len(dots) <= sweep_transfer.PIXELS and dots[0] == 0 and dots[-1] == 7.0
    monkeypatch.setattr(sweep_transfer, "DENSE_LINES", 10)
    assert sweep_transfer.fig_parallel(r, sweep_transfer.texts_of("en")).startswith(b"\x89PNG")
    assert sweep_transfer.piece(r, "violins", sweep_transfer.texts_of("en")) is sweep_transfer.piece(r, "violins", sweep_transfer.texts_of("en"))


def test_assumptions_in_the_order_of_likelihood():
    """Owner, 2026-12-06: "order the assumptions from the likely to the less likely" - each assumption's values most
    likely first; the combinations (and so the charts and tables) follow, the most likely first."""
    from svcore.sweep.transfer import transfer_spec, likely_order
    study = json.load(open(os.path.join(EX, "mission_assumptions.svsweep"), encoding="utf-8"))
    df, q = sweep.read_any(os.path.join(EX, "mission_assumptions.csv")), sweep.question_of_study(study)
    spec = {**study["question"]["across"], "order": {"payload_kg": [2, 1, 3], "wind_mps": [6, 0, 12], "air_temp_c": [20, 0, 40]}}
    r = transfer_spec(df, q, spec)
    assert r["values"][0] == "2 / 6 / 20"                                  # every assumption at its most likely
    assert set(r["values"][1:4]) == {"1 / 6 / 20", "2 / 0 / 20", "2 / 6 / 0"}  # one step from it
    assert r["values"][-1] == "3 / 12 / 40" or "3 / 12 / 40" not in r["values"]
    assert [p["value"] for p in r["perValue"]] == r["values"] and r["order"]["payload_kg"] == [2, 1, 3]
    assert len(r["values"]) == len(transfer_spec(df, q, study["question"]["across"])["values"])   # the same, reordered
    # a value not listed goes after the listed ones; one column alone
    assert likely_order([1, 2, 3], None, ["c"], {"c": [3]}) == [2, 0, 1]


def test_the_figures_live_in_the_page_and_pictures_elsewhere(r, tmp_path):
    """TR12 (owner, 2026-12-06: "I want it interactive"): in the HTML page each figure is an SVG whose points carry their
    words (the mouse shows them), its legend turns a set off; Markdown, PDF and Word keep the PNG."""
    pytest.importorskip("matplotlib")
    import re
    from app import live_figure
    md = sweep_transfer.markdown(r, "he", {k: k == "violins" for k in sweep_transfer.PARTS})
    src = re.search(r"\((data:image/png;base64,[^)]+)\)", md).group(1)
    live = live_figure.live_html(src)
    assert live and "<svg" in live and 'dir="ltr"' in live
    items = json.loads(re.search(r'class="svl-data">(.*?)</script>', live, re.S).group(1))
    dots = [it for it in items if it.get("tips")]
    every = sum(len(c["at"][j]["runs"]["goal"]) for c in r["chosen"] if c["place"] == 1 for j in range(len(r["values"]))
                if c["at"][j].get("ran"))
    assert sum(len(it["tips"]) for it in dots) >= every * 0.5               # the dots, each with its words
    assert any("·" in t for it in dots for t in it["tips"]) and any(it.get("legend") for it in items)
    assert all(it["set"] for it in dots)                                    # each dot names its set
    assert re.search(r'direction: rtl[^"]*"[^>]*>[^<]*[֐-׿]', live)   # Hebrew laid out by the browser
    assert live_figure.live_html("data:image/png;base64,AAAA") is None     # not ours: the picture stays


def test_charts_readable_with_many_combinations():
    """Owner, 2026-12-07: the legend had more entries than the chart had colours, and nothing may overlap - each drawn
    set its own colour (never the "fails" red), the loss table a row per combination when there are many."""
    study = json.load(open(os.path.join(EX, "mission_assumptions.svsweep"), encoding="utf-8"))
    df, q = sweep.read_any(os.path.join(EX, "mission_assumptions.csv")), sweep.question_of_study(study)
    from svcore.sweep.transfer import transfer_spec
    r = transfer_spec(df, q, dict(q.get("across") or {}))
    drawn = sweep_transfer._drawn(r, sweep_transfer.texts_of("en"))
    colours = [sweep_transfer._colour(r, c["anchor"]) for c, _ in drawn]
    assert len(colours) == len(set(colours)) >= 2 and sweep_transfer.FAILC not in colours
    assert not set(colours) & set(sweep_transfer.COND_SERIES)
    from PIL import Image
    import io
    png = sweep_transfer.fig_matrix(r, sweep_transfer.texts_of("en"))
    w, h = Image.open(io.BytesIO(png)).size
    assert h > w                                    # 26 combinations: a row each, not 26 crowded columns


# ---------------------------------------------------------------- TR21: a parameter's options (a choice, not a guess)
def _drone():
    df = sweep.read_any(os.path.join(EX, "drone_tuning.csv"))
    q = sweep.question_of_study(json.load(open(os.path.join(EX, "drone_tuning.svsweep"), encoding="utf-8")))
    q.pop("across", None)
    q.pop("assume", None)
    return df, q


def test_a_parameter_is_compared_as_options():
    """TR21 (owner: "a parameter we hesitate to choose - the set of the other parameters best for one option and for
    another; no 'what if we are wrong'"): each option its own best sets, the price against the best option, what else
    changes with it; nothing run at the other options, no robust choice, no decision grid."""
    df, q = _drone()
    r = transfer(df, q, "filter_hz", top=3)
    assert r["kind"] == "options" and r["chosen"] == [] and "grid" not in r and r["every"] is None
    assert r["bestOption"] == 10 and r["differs"] == ["ki_roll"] and r["params"] == ["kp_roll", "ki_roll"]
    by = {o["value"]: o for o in r["options"]}
    assert by[10]["best"] == pytest.approx(47.86) and by[10]["price"] == pytest.approx(0)
    assert by[20]["pricePct"] == pytest.approx(100 * (48.41 - 47.86) / 47.86, abs=0.05)
    assert by[40]["top"][0]["params"] == {"kp_roll": 0.2, "ki_roll": 0.04} and by[40]["pricePct"] > by[20]["pricePct"]
    assert [s["place"] for s in by[20]["top"]] == [1, 2, 3] and by[20]["top"][1]["pricePct"] > by[20]["top"][0]["pricePct"]
    for o in r["options"]:                         # each option's answer is the question asked on its runs alone
        alone = transfer(df, q, "filter_hz")["perValue"]
        assert o["best"] == next(pv["best"] for pv in alone if pv["value"] == o["value"])
    md = sweep_transfer.markdown(r, "en", figures=False)
    assert md.startswith("# Which filter_hz to choose") and "## The options side by side" in md
    assert "The best option: **filter_hz = 10**" in md and "**ki_roll** (10: 0.02, 20: 0.02, 40: 0.04)" in md
    for gone in ("The decision", "Summary", "The loss against", "Robust"):
        assert gone not in md
    assert "האפשרויות זו לצד זו" in sweep_transfer.markdown(r, "he", figures=False)
    assert sweep_transfer.fig_options(r, sweep_transfer.texts_of("en"))[:4] == b"\x89PNG"
    assert "[[sweep across options]]" in sweep_transfer.skeleton(r, "en")
    # a scenario column is still an assumption (TR1): the set chosen for one value, run at the others
    assert transfer(sweep.read_any(TABLE), _q(), "payload_kg")["kind"] == "assume"


def test_an_option_where_nothing_holds_names_the_closest_set():
    q = _q()
    q.pop("across", None)
    q.pop("assume", None)
    r = transfer(sweep.read_any(TABLE), q, "filter_hz")
    o = next(o for o in r["options"] if o["value"] == 20)
    assert o["top"] == [] and o["closest"]["params"] == {"kp": 1.2, "kd": 0.15} and not o["closest"]["holds"]
    md = sweep_transfer.markdown(r, "en", figures=False)
    assert "✗ none meets the limits" in md and "closest: kp = 1.2, kd = 0.15 - overshoot_pct <= 12 (-6.8 %)" in md


def test_the_across_report_reads_plainly(r):
    """R48-C6: the title states the question; the summary is one readable line per set - no code marks, a
    condition's values together; an axis's labels are round numbers."""
    md = sweep_transfer.markdown(r, "en", figures=False)
    assert md.startswith("# Which setting to choose when payload_kg is not known for sure")
    summary = md.split("## Summary")[1].split("\n## ")[0]
    assert "`" not in summary and "tracking_error_deg ≤ 4" in summary
    assert "fails at payload_kg = 2, 3 (limited by tracking_error_deg ≤ 4)" in summary
    from app.reportparts_base import nice_ticks
    assert nice_ticks(45.52, 80.91) == [50.0, 60.0, 70.0, 80.0]
    assert nice_ticks(0.0523, 0.311) == [0.1, 0.2, 0.3]


def test_a_live_chart_keeps_its_text_readable_on_a_phone(r):
    """R48-H1: at 420 px the saved page's chart is not squeezed (text of 4 px): it keeps a minimum width and scrolls
    inside its own box (the browser check is in tests/e2e/test_report_parts)."""
    pytest.importorskip("matplotlib")
    import re
    from app import live_figure
    md = sweep_transfer.markdown(r, "en", {k: k == "violins" for k in sweep_transfer.PARTS})
    live = live_figure.live_html(re.search(r"\((data:image/png;base64,[^)]+)\)", md).group(1))
    need = float(re.search(r'min-width:(\d+)px', live).group(1))
    assert need >= 300
    assert 'overflow-x:auto' in live and live.count('min-width:') == live.count('class="svl-svg"')


def test_decide_plans_by_what_the_study_assumes_and_stars_nothing_beside_the_chosen_one():
    """It planned by payload 80 - the lowest value - though the study assumes 100, and called another than the chosen one "★ recommended"."""
    from svcore.sweep.transfer import transfer_spec
    df = pd.DataFrame([(k, p, 10. * abs(k - (1 if p == 80 else 2)) + p / 10) for k in range(4) for p in (80, 100, 120)], columns=["kp", "payload", "miss"])
    q = {"roles": {"kp": "param", "payload": "hold", "miss": "output"}, "goal": {"column": "miss", "direction": "min"}, "conditions": [{"column": "miss", "op": "<=", "value": 30}],
         "assume": ["payload"]}
    assert sweep_decision.spec(transfer_spec(df, q, {}))["grid"]["cases"][0]["value"] == 80
    r = transfer_spec(df, {**q, "assumed": {"payload": 100}}, {"order": {"payload": [120, 100, 80]}})
    s = sweep_decision.spec(r)
    assert [c["value"] for c in s["grid"]["cases"]][0] == 100 and s["order"]["payload"][0] == 100 and s["chosen"] is None
    assert "★" in sweep_decision.part(r, figures=False)
    r = transfer_spec(df, {**q, "assumed": {"payload": 100}, "chosen": {"set": {"kp": 1}}}, {})
    s = sweep_decision.spec(r)
    md = sweep_decision.part(r, figures=False)
    assert s["grid"]["sets"][s["chosen"]] == [1] and "★" not in md
    assert "**Decided:** ✓ " in md and "Decision needed" not in md         # somebody chose: nothing is needed any more
