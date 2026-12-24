"""TR14: the decision across working assumptions - transfer()'s grid, the rules (svcore/sweep/decision.py) on the
example study's verified numbers, the default answer equal to transfer()'s, and the page's rules (decision_core.js,
run with node) equal to Python's on several what-ifs."""
import json
import math
import re
import os
import shutil
import subprocess

import pytest

from svcore import sweep
from svcore.sweep.decision import DecisionError, decide, nice_up
from svcore.sweep.transfer import for_page, transfer, transfer_spec

HERE = os.path.dirname(__file__)
EX = os.path.join(HERE, "..", "..", "examples", "sweeps")
CORE = os.path.join(HERE, "..", "app", "report_assets", "decision_core.js")
NODE = shutil.which("node")


def _study():
    df = sweep.read_any(os.path.join(EX, "mission_assumptions.csv"))
    q = sweep.question_of_study(json.load(open(os.path.join(EX, "mission_assumptions.svsweep"), encoding="utf-8")))
    roles = {c["name"]: c["role"] for c in sweep.describe(df)}
    roles.update(q.get("roles") or {})
    q["roles"] = roles
    return df, q


@pytest.fixture(scope="module")
def payload():
    df, q = _study()
    q.pop("assume")
    return transfer(df, q, "payload_kg", order={"payload_kg": [2, 1, 3]})


@pytest.fixture(scope="module")
def three():
    """The study's own Across: three working assumptions (payload, wind, air temperature), 26 combinations."""
    df, q = _study()
    sp = q.pop("across")
    q.pop("assume")
    return transfer(df, q, sp["columns"], order=sp["order"], drop=sp["drop"])


@pytest.fixture(scope="module")
def tuning():
    """TR22 / TR23: *one tuning at every payload* - a setting holds at every payload: a front, the best trade (★)."""
    df = sweep.read_any(os.path.join(EX, "payload_transfer.csv"))
    q = sweep.question_of_study(json.load(open(os.path.join(EX, "payload_transfer.svsweep"), encoding="utf-8")))
    q.pop("across", None)
    q.pop("assume", None)
    return transfer(df, q, "payload_kg")


@pytest.fixture(scope="module")
def whole():
    """R48-B1: *a sweep: which settings hold* - no column studied value by value: the study as asked, one case."""
    df = sweep.read_any(os.path.join(EX, "drone_tuning.csv"))
    q = sweep.question_of_study(json.load(open(os.path.join(EX, "drone_tuning.svsweep"), encoding="utf-8")))
    roles = {c["name"]: c["role"] for c in sweep.describe(df)}
    roles.update(q.get("roles") or {})
    q["roles"] = roles
    return transfer_spec(df, q, {"column": "", "whole": True})


def _params(r, i):
    return dict(zip(r["grid"]["params"], r["grid"]["sets"][i]))


def _same_as_transfer(r):
    d = decide(r)
    s = d.summary()
    assert [r["grid"]["cases"][w]["value"] for w in s["cases"]] == r["values"]     # the order of the study
    for w, pv in zip(s["cases"], r["perValue"]):
        k = s["cases"].index(w)
        assert s["holding"][k] == pv["holding"]
        if pv["best"] is None:
            assert s["best"][k] == -1
        else:
            assert s["bestGoal"][k] == pytest.approx(pv["best"])
            assert _params(r, s["best"][k]) == pv["bestParams"]
    return d


def test_default_equals_transfer(payload, three):
    _same_as_transfer(payload)
    _same_as_transfer(three)


def test_the_verified_numbers(payload):
    d = _same_as_transfer(payload)
    s = d.summary()
    W = s["cases"]
    assert s["bestGoal"] == [pytest.approx(70.88), None, pytest.approx(82.05)]
    assert _params(payload, s["best"][0]) == {"kp": 1.4, "kd": 0.12, "filter_hz": 60}
    assert _params(payload, s["best"][2]) == {"kp": 1.7, "kd": 0.12, "filter_hz": 20}
    # payload 1 alone: tracking alone to 4.36 (+8.9 %) -> kp 1.1, kd 0.12, 60 Hz holds
    a = d.alone[W[1]][0]
    assert d.conds[a["k"]]["column"] == "tracking_error_deg" and a["nice"] == 4.36
    assert a["stretch"] == pytest.approx(0.089, abs=5e-4)
    assert _params(payload, a["set"]) == {"kp": 1.1, "kd": 0.12, "filter_hz": 60}
    # one set for payload 2 and 3: tracking 4 -> 4.21 (+5.2 %), overshoot 12 -> 12.2 (+1.2 %) -> kp 1.4, kd 0.12, 20 Hz
    r0 = d.relax[0]
    assert _params(payload, r0["set"]) == {"kp": 1.4, "kd": 0.12, "filter_hz": 20}
    needs = {d.conds[x["k"]]["column"]: x for x in r0["needs"]}
    assert needs["tracking_error_deg"]["nice"] == 4.21 and needs["tracking_error_deg"]["stretch"] == pytest.approx(0.052, abs=5e-4)
    assert needs["overshoot_pct"]["nice"] == 12.2 and needs["overshoot_pct"]["stretch"] == pytest.approx(0.0117, abs=5e-4)
    # payload 3 is the worst energy for 24 of 24 sets
    assert d.hardest == {"case": W[2], "count": 24, "of": 24}
    # tuned for payload 2: tracking broken by 6.2 % at payload 3, overshoot by 44.4 % at payload 1
    g = d.greedy
    assert [(d.conds[b["k"]]["column"], round(100 * b["past"], 1)) for b in d.broken(g, W[2])] == [("tracking_error_deg", 6.2)]
    assert [(d.conds[b["k"]]["column"], round(100 * b["past"], 1)) for b in d.broken(g, W[1])] == [("overshoot_pct", 44.4)]
    # the recommendation: tune for the most likely, and the decision asked: accept, or loosen, and payload 1 unsolvable
    assert s["recommended"] == "w:2" and s["decision"] == ["accept", "loosen", "unsolvable"]
    assert d.critical(g)[0]["k"] == 0 and d.critical(g)[0]["brokenIn"] == [W[2]]


def test_apply_the_loosened_limits(payload):
    d = decide(payload, {"limits": [4.21, 12.2, 85]})
    s = d.summary()
    assert s["recommended"] == "safe" and _params(payload, d.safest) == {"kp": 1.4, "kd": 0.12, "filter_hz": 20}
    W = s["cases"]
    assert [d.cell(d.safest, w)["g"] for w in (W[0], W[2])] == [pytest.approx(70.05), pytest.approx(81.11)]
    assert s["bestGoal"][0] == pytest.approx(70.05) and s["bestGoal"][2] == pytest.approx(81.11)   # the best for both
    crit = d.critical(d.safest)[0]
    assert d.conds[crit["k"]]["column"] == "tracking_error_deg" and 0 < crit["margin"] < 0.001        # < 0.1 % left


def test_what_ifs(payload):
    W = decide(payload).W
    assert decide(payload, {"scope": "all"}).summary()["scope"] == W                    # an unsolvable case counts
    assert decide(payload, {"offCases": [3]}).summary()["recommended"] == "safe"         # only payload 2 left solvable
    off = decide(payload, {"on": [False, True, True]})                                   # tracking off
    assert off.summary()["recommended"] == "safe"
    assert decide(payload, {"plan": 3}).plan == W[2]
    assert decide(payload, {"plan": "unknown"}).plan == W[0]                             # the best goal is possible at 2
    assert nice_up(4.208, "<=") == 4.21 and nice_up(12.14, "<=") == 12.2 and nice_up(0.4567, ">=") == 0.456


def test_grid_stats_and_for_page(payload):
    g = payload["grid"]
    assert g["carriesRuns"] and g["runs"] == 1296 and len(g["sets"]) == 24 and g["cells"] == 72
    c = g["cases"][0]
    runs = c["runs"]
    j, i = 0, c["set"][0]
    ys = sorted(v for v, s in zip(runs["values"]["energy_wh"], runs["set"]) if s == i)
    k = math.ceil(0.9 * len(ys)) - 1
    st = c["stats"]["energy_wh"]
    assert (st["lo"][j], st["hi"][j], st["p90hi"][j], st["p90lo"][j]) == (ys[0], ys[-1], ys[k], ys[len(ys) - 1 - k])
    assert st["mean"][j] == pytest.approx(sum(ys) / len(ys)) and st["nan"][j] == 0
    assert "grid" not in for_page(payload) and "grid" in payload                       # the tab never gets it


def test_a_big_table_saves_and_says_why_no_live_block(payload, tmp_path, monkeypatch):
    """TR17 (owner: "with a file too large, Save the report said it does not work"): past GRID_CELLS the page has no
    live block - the save goes through, the picture stays and a line says why; the words and the table are the decision."""
    from app import sweep_decision, sweep_transfer
    monkeypatch.setattr(sweep_decision, "GRID_CELLS", 10)
    with pytest.raises(DecisionError, match="at most 10"):
        sweep_decision.spec(payload)
    for lang, why in (("en", "too many for the live decision block"), ("he", "יותר מדי לחלק החי")):
        p = sweep_transfer.write(payload, "html", str(tmp_path / f"big_{lang}"), lang)
        doc = open(p, encoding="utf-8").read()
        assert 'class="sv-dec"' not in doc and "sv-dec-note" in doc and why in doc
        assert doc.index("sv-dec-note") < doc.index("<table")                # the options table follows, shown
    assert os.path.getsize(sweep_transfer.write(payload, "pdf", str(tmp_path / "big"), "en")) > 0


def test_the_limits_say_what_to_do():
    """TR17: the Across limits a user meets first name the control that lifts them."""
    from svcore.sweep import transfer as T
    df, q = _study()
    sp = q.pop("across")
    q.pop("assume")
    with pytest.raises(sweep.QuestionError, match="Working assumption in the Columns step"):
        transfer(df, q, [f"c{i}" for i in range(T.MAX_COLUMNS + 1)])
    old = T.MAX_COMBOS
    T.MAX_COMBOS = 10
    try:
        with pytest.raises(sweep.QuestionError, match=r"at most 10: keep fewer values in the Columns step .*leave combinations out"):
            transfer(df, q, sp["columns"])
    finally:
        T.MAX_COMBOS = old


def test_refused_when_the_question_does_not_fit():
    df, q = _study()
    q.pop("assume")
    r = transfer(df, {**q, "combine": "or"}, "payload_kg")
    with pytest.raises(DecisionError, match="or"):
        decide(r)
    df2 = df.copy()
    df2.loc[df2.index[:5], "overshoot_pct"] = float("nan")                     # an empty output fails its condition
    r2 = transfer(df2, q, "payload_kg")
    _same_as_transfer(r2)


def test_memo_still_shared():
    df, q = _study()
    spec = {"columns": ["payload_kg"], "order": {"payload_kg": [2, 1, 3]}}
    assert transfer_spec(df, q, spec) is transfer_spec(df, q, spec)


WHATIFS = [{}, {"limits": [4.21, 12.2, 85]}, {"on": [False, True, True]}, {"plan": "unknown"}, {"scope": "all"},
           {"tol": 1}, {"offLevels": {"kp": [1.4]}}, {"goal": {"column": "energy_wh", "direction": "min", "stat": "p90"}},
           {"goal": {"column": "energy_wh", "direction": "min", "stat": "mean"}, "plan": "last"},
           {"goal": {"column": "motor_temp_c", "direction": "max", "stat": "worst"}}]


def _close(a, b):
    if isinstance(a, float) or isinstance(b, float):
        return a is not None and b is not None and math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-12)
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_close(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_close(x, y) for x, y in zip(a, b))
    return a == b


@pytest.mark.skipif(not NODE, reason="node is not installed")
@pytest.mark.parametrize("which", ["payload", "three", "tuning", "whole"])
def test_page_rules_equal_python(which, request, tmp_path):
    r = request.getfixturevalue(which)
    ws = [dict(w) for w in WHATIFS] + [{"offCases": [r["values"][0]]}]
    for w in ws:
        if w.get("plan") == "last":
            w["plan"] = r["values"][-1]
    script = tmp_path / "run.js"
    script.write_text(
        "const D=require(process.argv[2]);const I=JSON.parse(require('fs').readFileSync(0,'utf8'));"
        "const g2=D.gridFromRuns(I.g,{});"
        "console.log(JSON.stringify({s:I.w.map(s=>new D.Decision(I.g,Object.assign({order:I.o},s),I.c).summary()),"
        "again:g2.cases.map(c=>({stats:c.stats,complete:c.complete}))}))", encoding="utf-8")
    out = subprocess.run([NODE, str(script), os.path.abspath(CORE)], capture_output=True, text=True, check=True,
                         input=json.dumps({"g": r["grid"], "o": r.get("order"), "c": r["columns"], "w": ws}))
    js = json.loads(out.stdout)
    for w, j in zip(ws, js["s"]):
        py = json.loads(json.dumps(decide(r, w).summary()))
        assert _close(py, j), (w, py, j)
    for c, again in zip(r["grid"]["cases"], js["again"]):            # the page's own grid from the runs = Python's
        assert again["complete"] == c["complete"]
        assert _close(json.loads(json.dumps(c["stats"])), again["stats"])


def test_the_study_as_asked_is_one_case(whole):
    """R48-B1: the Decide tab of a plain sweep opens on the study's own answer - one case, the best set the study's."""
    g = whole["grid"]
    assert whole["kind"] == "whole" and len(g["cases"]) == 1 and whole["columns"] == []
    d = decide(whole)
    pv = whole["perValue"][0]
    assert pv["holding"] == 12 and d.holding[0] == 12
    b = d.best[0]
    assert dict(zip(g["params"], g["sets"][b])) == pv["bestParams"] == {"kp_roll": 0.2, "ki_roll": 0.02, "filter_hz": 10}
    assert d.cell(b, 0)["g"] == pytest.approx(pv["best"]) and d.rec["set"] == b


# ------------------------------------------------------------------ the page and its doors (app/sweep_decision.py)
def test_the_page_is_one_offline_file(payload, tmp_path):
    from app import sweep_decision
    p = sweep_decision.write(payload, str(tmp_path / "d"), "en", source="mission_assumptions.csv")
    doc = open(p, encoding="utf-8").read()
    # TR16: one report - the report document's page (the same writer as Put in the report), the decision page live in
    # its decision part, the part's printed words hidden by the block's script
    assert p.endswith(".html") and "Which setting to choose when payload_kg is not known for sure" in doc and 'class="sv-dec"' in doc
    assert doc.index('class="sv-dec"') < doc.index("Summary") and "sv-dec-static" in doc
    assert not re.search(r'(src|href)="https?:', doc)                        # nothing loaded from anywhere
    html = sweep_decision.page(payload, "en", source="mission_assumptions.csv")
    assert "__SV_DECISION" not in html and "SVDecision" in html
    spec = json.loads(html.split('id="sv-decision">', 1)[1].split("</script>", 1)[0])
    assert spec["recommended"] == "w:2" and spec["check"][0] == {"holding": 1, "best": 70.88}
    assert spec["title"] == "Choosing kp, kd, filter_hz when payload_kg is uncertain"
    he = sweep_decision.page(payload, "he")
    assert '<html lang="he" dir="rtl">' in he and "בחירת kp" in he
    own = sweep_decision.spec(payload, "en", opts={"texts": {"en": {"recommendation": "Our advice"}}})
    assert own["words"]["recommendation"] == "Our advice"                  # the study's own words over the page's


def test_the_words_are_in_both_languages():
    import re
    from app.sweep_decision import WORDS
    assert set(WORDS["en"]) == set(WORDS["he"])
    for k, v in WORDS["en"].items():
        assert set(re.findall(r"\{(\w+)\}", v)) == set(re.findall(r"\{(\w+)\}", WORDS["he"][k])), k
    view = open(os.path.join(HERE, "..", "app", "report_assets", "decision_view.js"), encoding="utf-8").read()
    used = set(re.findall(r'\bt\("([A-Za-z0-9_]+)"', view))
    assert used - set(WORDS["en"]) == {"stat_", "prop_"}                    # stat_ + worst / p90 / mean; prop_ + a kind


def test_the_report_part(payload):
    from app import sweep_decision, sweep_transfer
    md = sweep_decision.part(payload)
    assert "**Recommendation: Tune for payload_kg = 2: kp = 1.4, kd = 0.12, filter_hz = 60.**" in md
    assert "tracking_error_deg <= 4 → 4.21 (+5.2%), overshoot_pct <= 12 → 12.2 (+1.2%)" in md
    assert "| Tune for payload_kg = 2 (kp 1.4 · kd 0.12 · filter_hz 60) | ✓ 70.88 (best) |" in md
    assert "ההחלטה הנדרשת" in sweep_decision.part(payload, "he")
    T = sweep_transfer.texts_of("he")
    he = sweep_transfer.piece(payload, "decision", T, figures=False)
    assert he.startswith("**שלוש הצעות**") and he.index("**המלצה") > 0        # TR23: the offers first
    plain = sweep_transfer.markdown(payload, "en", figures=False)                # TR16: one report - the decision first
    assert plain.index("## The decision") < plain.index("## Summary")
    assert "## The decision" not in sweep_transfer.markdown(payload, "en", {"decision": False}, figures=False)


def test_the_api_and_the_command_line(tmp_path):
    from fastapi.testclient import TestClient
    from app.main import app
    from signalviewer import cli
    client = TestClient(app, base_url="http://127.0.0.1")
    table = os.path.join(EX, "mission_assumptions.csv")
    tid = client.post("/api/sweep/open", json={"path": table}).json()["id"]
    df, q = _study()
    q.pop("assume")
    s = client.post("/api/sweep/across", json={"id": tid, "question": q, "format": "decision", "lang": "he",
                                               "across": {"column": "payload_kg", "order": {"payload_kg": [2, 1, 3]}},
                                               "path": str(tmp_path / "page")})
    assert s.status_code == 200 and s.json()["path"].endswith("page.html")
    assert 'dir="rtl"' in open(s.json()["path"], encoding="utf-8").read()
    bad = client.post("/api/sweep/across", json={"id": tid, "question": {**q, "combine": "or"}, "format": "decision",
                                                 "across": {"column": "payload_kg"}, "path": str(tmp_path / "x")})
    assert bad.status_code == 200                       # TR16: a question the decision cannot answer - the report alone, why said
    alone = open(bad.json()["path"], encoding="utf-8").read()
    assert "Save the Across report instead" in alone and 'class="sv-dec"' not in alone
    out, conf = tmp_path / "cli.html", tmp_path / "one.json"
    conf.write_text(json.dumps({"anchors": [], "drop": []}), encoding="utf-8")     # the study's are for 3 columns
    code = cli.main(["sweep-across", table, "--question", os.path.join(EX, "mission_assumptions.svsweep"), "--config",
                     str(conf), "--column", "payload_kg", "--order", "payload_kg=2,1,3", "--format", "decision", "--out", str(out)])
    assert code in (0, 1) and out.exists() and 'class="sv-dec"' in out.read_text(encoding="utf-8")


def test_the_trade_off_between_the_plan_and_the_rest():
    """TR22 (owner, 2026-12-07: "the 2nd or 3rd best in one assumption may fall less in the other and be better
    overall"): on the example *one tuning at every payload* (the plan: payload 1, the most likely as listed) the best
    for 1 breaks a limit at 2 and 3; the best trade is the 4th best for 1 - 3.25 % given up there, at most 1.5 % lost at
    the others, every limit held. Python's rule = the page's (test_page_rules_equal_python carries `trade` too)."""
    from app import sweep_decision
    df = sweep.read_any(os.path.join(EX, "payload_transfer.csv"))
    q = sweep.question_of_study(json.load(open(os.path.join(EX, "payload_transfer.svsweep"), encoding="utf-8")))
    q.pop("across", None)
    q.pop("assume", None)
    r = transfer(df, q, "payload_kg")
    t = decide(r).trade
    P = r["grid"]["params"]
    params = lambda i: dict(zip(P, r["grid"]["sets"][i]))
    assert r["grid"]["cases"][t["plan"]]["value"] == 1 and params(t["greedy"]) == {"kp": 1.0, "kd": 0.1, "filter_hz": 20}
    pts = {p["set"]: p for p in t["points"]}
    assert pts[t["greedy"]]["x"] == 0 and pts[t["greedy"]]["fails"] == 2
    assert t["front"] == [t["knee"]] and params(t["knee"]) == {"kp": 1.2, "kd": 0.15, "filter_hz": 40} and t["kneeRank"] == 4
    k = pts[t["knee"]]
    assert k["x"] == pytest.approx(0.0325, abs=5e-4) and k["y"] == pytest.approx(0.015, abs=5e-4) and k["fails"] == 0
    assert len(t["points"]) == 9 and all(p["x"] is None or p["fails"] or p["set"] in t["front"] for p in t["points"])
    md = sweep_decision.part(r, "en", figures=False)
    assert "The #4 combination for payload_kg = 1 (**kp 1.2 · kd 0.15 · filter_hz 40**) gives up **3.3%** there and loses at most **1.5%**" in md
    assert decide(r, {"plan": 2}).trade["plan"] != t["plan"]                   # another plan, another trade
    one = transfer(df, q, "payload_kg", values=[1, 2])
    assert decide(one, {"offCases": [2]}).trade is None                         # one case: nothing to trade


def test_three_proposals_and_the_best_trade_recommended(tuning):
    """TR23 (owner, 2026-12-07: "one greedy offer with a good result and sometimes a risk, one really safe with lower
    performance, and a compromise in between" - "★"): the recommendation is the best trade; the decision says use it,
    or the greedy one with its risk, or the safest with its price."""
    d = decide(tuning)
    P = tuning["grid"]["params"]
    params = lambda i: dict(zip(P, tuning["grid"]["sets"][i]))
    g, c, s = d.proposals
    assert (g["kind"], c["kind"], s["kind"]) == ("greedy", "compromise", "safe")
    assert params(g["set"]) == {"kp": 1.0, "kd": 0.1, "filter_hz": 20} and g["x"] == 0 and g["fails"] == 2
    assert c["set"] == d.trade["knee"] and params(c["set"]) == {"kp": 1.2, "kd": 0.15, "filter_hz": 40} and c["fails"] == 0
    assert d.rec["set"] == c["set"]                                   # ★ recommended
    assert s["set"] == d.safest and (s["same"] == "compromise") == (s["set"] == c["set"])
    kinds = [x["kind"] for x in d.decision]
    assert kinds[:2] == ["use", "greedy"] and d.decision[1]["breaks"] and len(d.decision[1]["breaks"]) == 2


def test_without_a_front_the_rule_is_as_before(payload):
    d = decide(payload)                                                # no setting holds at every payload
    assert d.trade["knee"] is None and d.rec["key"] == "w:2" and [x["kind"] for x in d.decision][0] == "accept"
    assert [p["kind"] for p in d.proposals] == ["greedy", "compromise", "safe"] and d.proposals[2]["set"] is None


def _tables(chosen=None):
    from test_sweep_options import BY_TABLE, _by_table
    q = {k: v for k, v in BY_TABLE.items() if k != "options"}
    return transfer_spec(_by_table(), {**q, **({"chosen": {"set": chosen}} if chosen else {})}, {"column": "", "whole": True})


def test_measured_in_one_scenario_only_the_page_says_what_the_study_says():
    """K2: no *recommended*, no *every scenario*, no *worst case* of a combination measured at one wind; the conclusion's words, the best at
    each wind, and the tables by their names."""
    from app import sweep_decision
    r = _tables()
    s = sweep_decision.spec(r, "en")
    h = s["head"]
    assert h["star"] is None and not h["final"] and re.sub("[\u2066-\u2069]", "", h["title"]).replace("\u00a0", " ") == "Lowest fuel that meets the limit: 3 at wind 0, 6 at 5"
    assert [(re.sub("[\u2066-\u2069]", "", x["at"]).replace("\u00a0", " "), x["goal"], x["holding"], x["sets"]) for x in h["each"]] == [("wind 0", 3.0, 3, 3), ("wind 5", 6.0, 2, 3)]
    assert "(design_B)" in h["each"][0]["set"] and "_source" not in json.dumps(s["grid"]) and ".csv" not in json.dumps(h)
    for lang, no in (("en", ("ecommended", "every scenario", "worst case", "_source", ".csv")), ("he", ("מומלץ", "בכל תרחיש", "בכל מצב", "המקרה הגרוע", "סט", "_source", ".csv"))):
        text = sweep_decision.part(r, lang)
        assert not [x for x in no if x in text], (lang, text)


def test_a_choice_that_is_not_the_best_is_the_one_marked(whole):
    """K2: once something was chosen, ✓ is that one, and the best is not called the one to take."""
    from app import sweep_decision
    assert sweep_decision.spec(whole, "en")["head"]["star"] is not None
    g = whole["grid"]
    best = sweep_decision.spec(whole, "en")["head"]["star"]
    other = next(i for i in range(len(g["sets"])) if i != best)
    s = sweep_decision.spec({**whole, "decided": dict(zip(g["params"], g["sets"][other]))}, "en")
    assert s["chosen"] == other
