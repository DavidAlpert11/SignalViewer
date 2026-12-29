"""COH-5: the report's [[sweep]] part - the Sweeps area's answer (a table's, or a study file's) in the one report
document, from what the page sends; the same numbers as the Sweeps reports, its figures as pictures in every format."""
import os

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.reportdoc import build_doc_docx, build_doc_html, build_doc_pdf
from app.reportparts import expand_all
from app.store import Store

HERE = os.path.dirname(__file__)
EXAMPLE = os.path.join(HERE, "data", "sweep_payload.csv")
DRONES = os.path.join(HERE, "..", "..", "examples", "drones", "drones.svstudy.json")
client = TestClient(app, base_url="http://127.0.0.1")


def _table_payload():
    r = client.post("/api/sweep/open", json={"path": EXAMPLE}).json()
    roles = {col["name"]: col["role"] for col in r["columns"]}
    q = {"roles": roles, "goal": {"column": "range_m"}, "conditions": [{"column": "max_roll_deg", "op": "<=", "value": 25}]}
    return {"id": r["id"], "question": q, "title": "Payload sweep",
            "sections": [{"title": "The question", "items": ["max_roll_deg <= 25 in every combination"]},
                         {"title": "The process", "items": ["Kept 12 sets (payload 0.5 - 1.0)"]}],
            "summary": [["Parameter sets", 150], ["Hold", 43]],
            "labels": {"#best": "The best parameter sets", "#provenance": "Where it comes from", "#plot": "Parallel plot",
                       "#hl": "Sweeps: {h} of {n} parameter sets hold"},
            "columns": ["#rank", "payload_kg", "kp_roll", "#goal", "#holds"], "axes": ["payload_kg", "kp_roll", "range_m"]}


def _expand(sweep, opts=None, lang="en", whole=True):
    items = [{"kind": "part", "part": "sweep", "arg": "", "opts": opts or [], "runs": [], "sweep": sweep},
             {"kind": "part", "part": "summary", "arg": "", "opts": [], "runs": []}]
    out, _ = expand_all(Store(), "⟦0⟧\n\n⟦1⟧", items, lang)
    broke = [x["error"] for x in items if x.get("kind") == "error"]          # (what a person sees as "⚠ sweep: 'bpMineBest'")
    assert not broke or not whole, broke
    return out, items


def test_the_tables_answer_in_the_report():
    out, _ = _expand({"table": _table_payload()})
    assert "### The question" in out and "Kept 12 sets" in out and "| Parameter sets | 150 |" in out
    assert "### The best parameter sets" in out and "✓" in out                     # the table, the sets that hold marked
    assert "### Where it comes from" in out and "SHA-256" in out and "Signal Viewer " in out
    assert "- Sweeps: Highest range_m: 1717, not known if solid. Solid: 1559" in out                     # its finding in [[summary]]
    try:
        import matplotlib  # noqa: F401
        assert "](data:image/png;base64," in out                                  # the figures, as pictures
    except ImportError:
        pass


def test_the_head_is_the_only_verdict():
    """J5, J6: the part opens with the conclusion's head, whatever its state; under it only numbers, each by the name of what it is -
    in English and Hebrew."""
    out, _ = _expand({"table": _table_payload()}, ["table"])
    out = out.strip()
    assert out.startswith("**No recommendation yet**\n\nNothing was chosen. The best so far: payload_kg 0.5, kp_roll 0.1, cruise_mps 14, controller LQR.")
    assert "**54 of 150 combinations meet** every limit where they were measured, 43 of them in all 18 scenarios." in out
    # R48-C5: each column with its own decimals, the same down the column
    best = [x for x in out.split("### The best parameter sets")[1].splitlines() if x.startswith("| 1 |")][0]
    assert best.startswith("| 1 | 0.5 | 0.10 | 1717 |") and "range_m at worst" in out
    assert out.index("**54 of 150") < out.index("| Parameter sets | 150 |")          # then the counts
    he, _ = _expand({"table": _table_payload()}, ["table"], lang="he")
    assert "**54 מתוך 150 הצירופים בתוך כל הגבולות** היכן שנמדדו, 43 מהם בכל 18 התרחישים." in he
    p = _table_payload()
    p["question"]["conditions"] = [{"column": "max_roll_deg", "op": "<=", "value": 5}, {"column": "battery_end_pct", "op": ">=", "value": 30}]
    out, _ = _expand({"table": p}, ["table"])
    assert out.strip().startswith("**No combination meets the limits**\n\nThe closest is ") and out.count("No combination meets") == 2      # (and in [[summary]])
    assert "## The 5 closest" in out and "The best 5" not in out


def test_the_decision_opens_the_part_and_the_rest_is_under_one_heading():
    """The owner, 2026-12-24: the main thing first - nothing chosen: said so, with the best so far; chosen: the decision and its
    reason; the picture; everything else under *How it was done*."""
    p = _table_payload()
    out, _ = _expand({"table": p})
    first = [x for x in out.split("\n\n") if x.strip()]
    assert first[0] == "**No recommendation yet**" and first[1].startswith("Nothing was chosen. The best so far: payload_kg 0.5, ")
    assert first[2].startswith("Highest range_m: 1717, not known if solid. Solid: 1559. ")
    body = out[out.index("How it was done"):]
    assert "#### The best parameter sets" in body and "54 of 150 combinations meet" in body
    best = client.post("/api/sweep/conclusion", json={"id": p["id"], "question": p["question"]}).json()["best"]["values"]
    chosen = client.post("/api/sweep/choose", json={"id": p["id"], "question": p["question"], "set": best, "why": "it flies the farthest"}).json()
    png = "data:image/png;base64,AAAA"
    out, _ = _expand({"table": {**p, "decision": {"chosen": chosen}, "picture": {"png": png, "caption": "Each dot"}}})
    assert out.strip().startswith("**We choose payload_kg 0.5, ") and " - it flies the farthest" in out.strip().split("\n\n")[0]
    assert "![Each dot](%s)" % png in out and out.index(png) < out.index("How it was done")
    he, _ = _expand({"table": {**p, "decision": {"chosen": chosen}}}, lang="he")
    assert he.strip().startswith("**בחרנו payload_kg 0.5") and "איך זה נעשה" in he


def test_one_number_format_down_a_column():
    """R48-C5: a report table's column is written one way - the decimals of its typical value, exact values kept
    (0.01 / 0.02), whole numbers whole; no 0.833333 beside 0.4, no 132.556 beside 47.86."""
    from app.reportparts_base import fmt_column
    assert fmt_column([47.86, 48.28, 132.556, None]) == ["47.86", "48.28", "132.56", "–"]
    assert fmt_column([0.4, 0.5, 0.833333]) == ["0.4000", "0.5000", "0.8333"]
    assert fmt_column([0.01, 0.02, 0.04]) == ["0.01", "0.02", "0.04"]
    assert fmt_column([10, 20.0, 40]) == ["10", "20", "40"]
    assert fmt_column([0.05, 0.0, -0.0]) == ["0.05", "0.00", "0.00"]
    assert fmt_column([1.234e7, 3.4e6]) == ["12340000", "3400000"]
    assert fmt_column([15000000.5, 3250000.25]) == ["1.5e+07", "3.25e+06"]
    assert fmt_column(["LQR", float("nan"), "PID"]) == ["LQR", "–", "PID"]


def test_table_only_and_top():
    out, _ = _expand({"table": _table_payload()}, ["table", "top 3"])
    assert "### The question" not in out and "data:image" not in out
    rows = [x for x in out.split("### The best parameter sets")[1].splitlines() if x.startswith("| ") and "---" not in x]
    assert len(rows) == 1 + 3                                                       # the head and three sets


def test_nothing_open_or_a_closed_table_says_so():
    out, _ = _expand(None)
    assert "Nothing open in Sweeps" in out
    out, _ = _expand({"table": {**_table_payload(), "id": "no-such-table"}})
    assert "could not be made now" in out
    out, _ = _expand(None, lang="he")
    assert "מעטפות ריצה" in out


def test_a_study_files_answer_in_the_report():
    labels = {"answer": "The shared answer", "holds": "{n} of {of} hold", "setup": "Set-up", "rounds": "Rounds"}
    out, _ = _expand({"study": {"study_path": DRONES, "labels": labels}})
    assert "### Set-up" in out and "### The shared answer" in out and "14 of 150 hold" in out and "### Rounds" in out
    assert "Nothing was chosen. The best so far: Kp " in out                         # R48-C1: the best set said
    # a column per table, as the panel - and what its number is (SM-E18)
    assert "| # | Kp | Ki | Kd | Drone A - light quad · smallest settling_time | Drone B - heavy hexa · smallest energy | Drone C - VTOL · smallest settling_time |" in out
    assert out.index("### The shared answer") < out.index("### Set-up")              # the answer first, then how it was reached
    assert "| Kp | param | 0.5 – 5 · step 0.05 |" in out                            # the space, as a reader says it
    assert "fail a limit, most often:" in out and "| fails |" not in out             # the ones that hold; the rest counted, with why


def test_the_part_goes_into_every_format(tmp_path):
    pytest.importorskip("matplotlib")
    pytest.importorskip("docx")
    items = [{"kind": "part", "part": "sweep", "arg": "", "opts": [], "runs": [], "sweep": {"table": _table_payload()}}]
    req = {"text": "# Sweep\n\n⟦0⟧", "items": items, "lang": "en"}
    page = build_doc_html(Store(), dict(req, items=[dict(x) for x in items]))
    # R48-C3: the page draws the figures live, as the Across charts (the picture stays for PDF and Word)
    assert "The best parameter sets" in page and 'class="svl"' in page and "#2f9e68" in page
    build_doc_pdf(Store(), dict(req, items=[dict(x) for x in items]), str(tmp_path / "r.pdf"))
    build_doc_docx(Store(), dict(req, items=[dict(x) for x in items]), str(tmp_path / "r.docx"))
    assert (tmp_path / "r.pdf").stat().st_size > 20000 and (tmp_path / "r.docx").stat().st_size > 20000
    # R48-Z2: the page draws the figures live (SVG) but PDF and Word keep every one as a picture - none is lost
    out, _ = _expand({"table": _table_payload()})
    n = out.count("](data:image/png;base64,")
    assert n >= 1 and page.count('class="svl"') >= 1
    import zipfile
    media = [x for x in zipfile.ZipFile(tmp_path / "r.docx").namelist() if x.startswith("word/media/")]
    assert len(media) >= n
    assert (tmp_path / "r.pdf").read_bytes().count(b"/Subtype /Image") >= n


def test_a_chart_that_cannot_be_drawn_says_so(monkeypatch):
    """A point chart that fails is replaced by one line saying which and why (in the report's language), the rest stays."""
    pytest.importorskip("matplotlib")
    from app import sweep_report

    def boom(*a, **k):
        raise ValueError("no finite values")
    monkeypatch.setattr(sweep_report, "fig_scatter", boom)
    sweep = _table_payload()
    sweep["scatters"] = [{"x": "payload_kg", "y": "kp_roll"}]
    for lang, template, line in (("en", "This chart could not be drawn: {cols} ({why})", "This chart could not be drawn: kp_roll / payload_kg (no finite values)"),
                                 ("he", "אי אפשר היה לצייר את התרשים: {cols} ({why})", "אי אפשר היה לצייר את התרשים: kp_roll / payload_kg (no finite values)")):
        sweep["labels"] = {**sweep["labels"], "#pointsFailed": template}
        out, _ = _expand({"table": sweep}, lang=lang)
        assert line in out and "### The best parameter sets" in out


def test_the_answer_by_the_questions_shape():
    """RG10 (owner, 2026-12-16: "much simpler"): plainly the best N (`| top N`) with each one's distance from every
    limit (its own numbers and a share of the limit); two objectives: the Pareto front, the balanced set ★; a design
    choice: the best of each option; the long details after them under one heading"""
    pl = _table_payload()
    out, _ = _expand({"table": pl}, ["top 3"])
    best = out[out.index("## The best 3"):out.index("## The details")]
    assert "| # | payload_kg | kp_roll | cruise_mps | controller | range_m at worst (highest is best) | max_roll_deg ≤ 25 |" in best
    assert "| 1 | 0.5 | 0.10 | 14 | LQR | 1717 | +2.75 (+11 %) |" in best and "| 4 |" not in best
    assert out.index("## The best 3") < out.index("## The details") < out.index("### The question") < out.index("### The best parameter sets")
    q2 = dict(pl["question"], objectives=[{"column": "range_m", "direction": "max"}, {"column": "max_roll_deg", "direction": "min"}])
    two, _ = _expand({"table": dict(pl, question=q2)})
    front = two[two.index("## The Pareto front"):two.index("## The details")]
    assert ("combinations where no objective can be bettered" in front or "One combination is the best in every objective" in front) and front.count("| ◆ |") <= 1
    assert "range_m at worst (highest is best)" in front and "max_roll_deg at worst (lowest is best)" in front
    q3 = dict(pl["question"], options={"column": "controller", "values": {"LQR": {"params": []}, "PID": {"params": []}}})
    opt, _ = _expand({"table": dict(pl, question=q3)})
    each = opt[opt.index("## The best of each option"):opt.index("## The details")]
    rows = [x for x in each.splitlines() if x.startswith("| ") and "---" not in x][1:]
    assert len(rows) == 2 and sum(r.startswith("| ★ ") for r in rows) == 1
    he, _ = _expand({"table": pl}, ["top 2"], "he")
    assert "## 2 הטובים ביותר" in he and "## הפרטים" in he


def test_a_contour_chart_in_the_report_with_its_slice():
    """WP-D2: a Charts contour pane goes into the report like the point charts - z over x and y from every set of its
    slice (the other parameters held as on the page), the held values said, the boundary and the best set drawn."""
    pytest.importorskip("matplotlib")
    from app import sweep_report
    sweep = _table_payload()
    sweep["labels"] = {**sweep["labels"], "#contourTitle": "Contours: {z} over {x} and {y}", "#contourHeld": "Held: {list}"}
    sweep["contours"] = [{"x": "payload_kg", "y": "kp_roll", "z": "#goal", "levels": 8, "hold": {"cruise_mps": 12}}]
    out, _ = _expand({"table": sweep})
    assert "Contours: #goal over payload_kg and kp_roll" in out and "could not be drawn" not in out
    seen = {}
    real = sweep_report.fig_contour

    def spy(a, spec, labels, params):
        fig = real(a, spec, labels, params)
        seen["title"] = fig.axes[0].get_title(loc="left")
        seen["n"] = int(sweep_report.contour_slice(a["data"], spec.get("hold")).sum())
        seen["all"] = len(a["data"]["#holds"])
        return fig
    import unittest.mock as um
    with um.patch.object(sweep_report, "fig_contour", spy):
        _expand({"table": sweep})
    assert seen["title"] == "Held: cruise_mps = 12" and 0 < seen["n"] < seen["all"]


def test_the_choices_of_tables_measured_in_some_scenarios_only(monkeypatch):
    """K3: the report compares them where each was measured, by the tables' names - no best over all, no price"""
    from app import reportparts_sweep as rs
    from app.reportparts_base import Part
    from test_sweep_options import BY_TABLE, _by_table
    monkeypatch.setattr(rs, "_table_df", lambda _id: _by_table())
    for lang in ("en", "he"):
        p = Part(None, [], {}, lang)
        rs.options_best(p, {"id": "x"}, BY_TABLE, {}, "##")
        md = "\n".join(p.md)
        assert "design_B" in md and "_source" not in md and ".csv" not in md and md.count("★ ") >= 2
        assert "wind 5" in md and "| 1 / 2 |" in md


def test_my_conclusion_is_in_the_part_above_how_it_was_done():
    out, _ = _expand({"table": {**_table_payload(), "mine": "Fly it at 60."}})
    assert "**My conclusion:** Fly it at 60." in out and out.index("Fly it at 60.") < out.index("How it was done")


def test_the_part_says_what_it_was_computed_on_and_which_round_is_not_counted(tmp_path):
    """Truth 4, 2 and 5: round 1, not counted, stood in the report with its runs and no word, and nothing said what the answer was
    computed on; a run that came back with no value for the goal "failed a limit"."""
    import json
    d = tmp_path / "next"
    d.mkdir()
    rows = [(1, "a", 1, 9), (1, "b", 2, 8), (2, "c", 1, 7), (2, "e", 2, ""), (2, "f", 3, 5)]
    (d / "collected_T1.csv").write_text("round,run_id,state,az,miss\n" + "".join(f"{r},{i},done,{az},{m}\n" for r, i, az, m in rows))
    doc = {"version": 1, "name": "tune", "shared": [{"name": "az"}], "launcher": {"submit": ["Program", "{{az}}"]}, "not_counted": [1],
           "tables": [{"id": "T1", "paths": ["next/collected_T1.csv"], "roles": {"miss": "output"}, "objective": {"expr": "miss", "sense": "min"}, "constraints": ["miss <= 30"]}],
           "search": {"params": {"az": {"text": "1, 2, 3"}}},
           "history": [{"round": k, "proposals": [{"table": "T1", "run_id": i, "state": "done", "values": {"az": az}} for r, i, az, _ in rows if r == k]} for k in (1, 2)]}
    path = tmp_path / "s.svstudy.json"
    path.write_text(json.dumps(doc))
    out, _ = _expand({"study": {"study_path": str(path), "labels": {}}})
    assert "Computed on round 2. 3 of 3 runs came back. Round 1 is not counted." in out
    assert out.index("Computed on round 2") < out.index("| # |") and "| 1 (not counted) |" in out and "| 2 |" in out
    assert "no value for miss" not in out and "fail a limit" not in out
    he, _ = _expand({"study": {"study_path": str(path), "labels": {}}}, lang="he")
    assert "החישוב על סבב 2." in he and "| 1 (לא נספר) |" in he
    from svcore import study as S
    from svcore import sweeps_common
    s = S.load(str(path))
    html = sweeps_common.report_html(s, sweeps_common.rank(s), {})
    assert "1 (not counted)" in html and "not known" in html
