"""FIN-1 B1: two studies side by side - ticked in *All my studies*, or from File ▾ with the open one first: which is better, what
differs, the limits by the first one's, a missing one said, the piece of the report."""
import json
import os

import pytest

pytest.importorskip("playwright.sync_api")
from conftest import plain  # noqa: E402
from test_features import env, pg  # noqa: E402,F401
from test_sweeps_flow import _bar_menu, _to_sweeps  # noqa: E402
from test_sweeps_strip import _close_studies  # noqa: E402


def _make(folder, name, cost, limit=135, version="1", gears=(1, 2)):
    """A study whose round ran: power x gear at two winds."""
    at = folder / name / "next" / "round_1"
    at.mkdir(parents=True)
    rows, runs = [], []
    for p in (10, 20, 30, 40):
        for g in gears:
            for w in (0, 5):
                n = len(rows) + 1
                rows.append(f"{p},{g},{w},{cost(p, g, w)},{100 + p + w},r{n},1,done")
                runs.append({"run_id": f"r{n}", "run_index": n, "table": "T1", "state": "done", "values": {"power": p, "gear": g, "wind": w}})
    (at / "collected_T1.csv").write_text("power,gear,wind,cost,temp,run_id,round,state\n" + "\n".join(rows) + "\n")
    d = {"version": 1, "name": name, "tables": [{"id": "T1", "paths": ["next/round_*/collected_T1.csv"], "constraints": [f"temp <= {limit}"], "objective": {"expr": "cost", "sense": "min"},
                                                 "roles": {"wind": "scenario", "cost": "output", "temp": "output"}}],
         "shared": [{"name": "power"}, {"name": "gear"}], "search": {"params": {"power": {"text": "10:10:40"}, "gear": {"text": ", ".join(map(str, gears))}}},
         "start": {"scenarios": {"T1": {"wind": [0, 5]}}}, "launcher": {"submit": ["sim.exe", "-o", "{{results_dir}}", "-version", version]}, "next": {"batch": 8},
         "history": [{"round": 1, "folder": "next/round_1", "proposals": runs}]}
    p = folder / name / f"{name}.svstudy.json"
    p.write_text(json.dumps(d))
    return p


def _known(pg, *paths):
    """Opened lately: the list of *All my studies* has them."""
    for p in paths:
        r = pg.request.post(pg.evaluate("location.origin") + "/api/sweeps/study/open", data={"study_path": str(p)})
        assert r.ok


@pytest.fixture
def three(pg, tmp_path):
    a = _make(tmp_path, "autopilot_v1", lambda p, g, w: (p - 25) ** 2 / 100 + g + w / 10)
    b = _make(tmp_path, "autopilot_v2", lambda p, g, w: (p - 25) ** 2 / 100 + g + w / 10 - 0.5, version="2")
    c = _make(tmp_path, "hot_limits", lambda p, g, w: 50 - p + g, limit=160, gears=(1, 2, 3))
    _to_sweeps(pg)
    _close_studies(pg)
    _known(pg, a, b, c)
    return a, b, c


def _said(pg):
    pg.wait_for_selector(".dialog.stc[aria-busy=false] .stc-says")
    return plain(pg.locator(".stc-says").inner_text())


def _row(pg, path):
    """A study's row in the list, by its file."""
    return pg.locator(".stc-pick", has=pg.locator(f'button[title="{path}"]'))


def test_two_ticked_in_all_my_studies_and_the_better_one_is_read(pg, three):
    pg.reload()
    _to_sweeps(pg)
    pg.locator(".sw-all-studies").click()
    go = pg.locator(".stc-go")
    a, b, _ = three
    _row(pg, a).locator("input").check()
    assert go.is_disabled()
    _row(pg, b).locator("input").check()
    go.click()
    assert _said(pg) == "B (autopilot_v2) gave the better answer: min cost: A 1.75, B 1.25"
    assert pg.locator(".stc-table thead th[data-better='1']").inner_text().find("autopilot_v2") >= 0
    assert [plain(x) for x in pg.locator(".stc-differs tr[data-row] th").all_inner_texts()] == ["Program"]     # only what differs
    assert pg.locator(".stc-cmd mark").all_inner_texts() == ["1", "2"]
    assert "Nothing differs in: the parameters, the scenarios, the limits" in plain(pg.locator(".stc-same").inner_text())
    assert [plain(x) for x in pg.locator("tr[data-row='limit:temp <= 135'] td").all_inner_texts()] == ["met, 125, 10 inside"] * 2
    # every combination of both is in the picture, along any parameter
    assert pg.locator(".stc-pic").get_attribute("data-points") == "16"
    pg.locator(".stc-pic select").select_option("gear")
    assert pg.locator(".stc-pic").get_attribute("data-along") == "gear" and pg.locator(".stc-of").evaluate_all("(xs) => xs.map((x) => x.dataset.points)") == ["8", "8"]
    pg.locator(".stc-report").click()
    text = pg.evaluate("window.__sv.state().ws.report.doc.text")
    assert "B (autopilot_v2) gave the better answer" in text and "| Program |" in text and pg.locator(".dialog.stc").count() == 0


def test_from_the_file_menu_the_open_study_is_the_first_as_it_is_now(pg, three):
    a, b, c = three
    pg.evaluate("(p) => window.__svRequestStudy(p)", str(a))
    pg.wait_for_function("(p) => window.__svStudy.state().path === p && window.__svStudy.state().study", arg=str(a))
    _bar_menu(pg, "Study", "Compare with another study…")
    pg.wait_for_selector(".stc-first")
    assert "autopilot_v1" in plain(pg.locator(".stc-first").inner_text()) and _row(pg, a).count() == 0
    _row(pg, c).locator("button").click()                  # a press on the row ticks it: nothing is opened
    pg.locator(".stc-go").click()
    assert _said(pg) == "Which is better cannot be said"
    why = plain(pg.locator(".stc-verdict ul").inner_text())
    assert why == "The limits differ: temp was allowed ≤ 135 in A and ≤ 160 in B"
    first = [plain(x) for x in pg.locator("tr[data-row='first:this'] td").all_inner_texts()]
    assert first == ["meets them", "temp ≤ 135: broken, 145, over by 10"]
    assert "By the limits of A, A (autopilot_v1) is better" in plain(pg.locator(".stc-by-first").inner_text())
    pg.keyboard.press("Escape")
    pg.wait_for_selector(".dialog.stc", state="detached")
    # an edit that was not saved counts, and is said; a file that is gone is said with its path, the others stay
    pg.evaluate("""() => window.__svSweeps.setState((x) => { const d = structuredClone(x.common.study); d.tables[0].constraints = ["temp <= 115"];
        return { common: { ...x.common, study: d } }; })""")
    os.remove(c)
    _bar_menu(pg, "Study", "Compare with another study…")
    _row(pg, b).locator("input").check()
    pg.locator(".stc-go").click()
    _said(pg)
    assert "with what was not saved" in plain(pg.locator(".stc-note").first.inner_text())
    assert "≤ 115" in plain(pg.locator("tr[data-row='at_most:temp'] td").first.inner_text())
    assert "115" not in a.read_text()


def test_ctrl_k_finds_it_and_a_missing_file_is_said(pg, three):
    a, b, c = three
    pg.keyboard.press("Control+k")
    pg.keyboard.type("compare two studies")
    pg.locator(".palette, .cmdk, .dialog", has_text="Compare with another study").first.wait_for()
    pg.keyboard.press("Enter")
    pg.wait_for_selector(".stc-go")
    _row(pg, a).locator("input").check()
    _row(pg, b).locator("input").check()
    _row(pg, c).locator("input").check()
    os.remove(b)
    pg.locator(".stc-go").click()
    assert _said(pg) == "Which is better cannot be said"
    bad = pg.locator(".stc-note[data-bad]")
    assert bad.count() == 1 and str(b) in plain(bad.inner_text()) and pg.locator(".stc-of").count() == 3
