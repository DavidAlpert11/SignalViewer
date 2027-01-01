"""Rules L - O, the strip on top of Data and Results: a round ticked, *Only this*, the field from seven rounds, the sentence, a
table from outside only compared; ready tables join at once; the best exported and the page for the boss."""
import json
import os

import pytest

pytest.importorskip("playwright.sync_api")
from conftest import plain  # noqa: E402
from test_features import env, goto_folder, pg, save_as  # noqa: E402,F401
from test_sweeps_flow import _bar_menu, _checked, _close_studies, _idle, _open_table, _optimize, _step, _to_sweeps  # noqa: E402

COUNTED = "Array.from(document.querySelectorAll('.tp-chip')).filter((e) => e.dataset.counted === '1').map((e) => e.dataset.chip).join()"


def _study(folder, rounds, not_counted=()):
    """A study whose rounds ran already (run 1 of the last round failed)."""
    hist, n = [], 0
    for k in range(1, rounds + 1):
        at, runs, rows = f"next/round_{k}", [], []
        (folder / at).mkdir(parents=True)
        for i, az in enumerate((40 + k, 50 + k, 60 + k)):
            n += 1
            bad = k == rounds and i == 0
            runs.append({"run_id": f"r{n}", "run_index": n, "table": "T1", "values": {"azimuth": az}, "reason": "start", "state": "failed" if bad else "done"})
            rows.append(f"{'' if bad else abs(az - 53) + 1},{az},r{n},{k},{'failed' if bad else 'done'}\n")
        (folder / at / "collected_T1.csv").write_text("miss,azimuth,run_id,round,state\n" + "".join(rows))
        (folder / at / "submit.json").write_text(json.dumps({"ended": {"reason": "runs_ended"}}))
        hist.append({"round": k, "date": f"2026-12-{k:02d}T10:00:00", "folder": at, "proposals": runs})
    d = {"version": 1, "name": "strip", "tables": [{"id": "T1", "paths": ["next/round_*/collected_T1.csv"], "constraints": ["miss < 9"], "roles": {"miss": "output"},
                                                    "objective": {"expr": "miss", "sense": "min"}}],
         "shared": [{"name": "azimuth"}], "search": {"params": {"azimuth": {"text": "40:10:60"}}}, "launcher": {"mode": "run", "submit": ["sim", "--az", "{{azimuth}}"], "results": "res"},
         "history": hist, "next": {"batch": 3}, **({"not_counted": list(not_counted)} if not_counted else {})}
    (folder / "strip.svstudy.json").write_text(json.dumps(d))
    (folder / "old_runs.csv").write_text("azimuth_deg,miss\n53,0.5\n41,13\n")


def _open(pg, folder):
    _to_sweeps(pg)
    _close_studies(pg)
    _bar_menu(pg, "Open", "Open a saved study")
    goto_folder(pg, str(folder))
    pg.locator(".dialog .fs-row", has_text="strip.svstudy.json").click(); pg.click(".dialog-foot .btn.primary")
    pg.wait_for_function("(p) => window.__svStudy.state().study && window.__svStudy.state().path.includes(p)", arg=folder.name)
    pg.locator(".sw-step-btn[data-flow=results]").click()
    _checked(pg)                                                                 # T2.7: a closed line while all is counted and back
    pg.wait_for_selector(".tp-strip[data-kind=study]")
    _said(pg)


def _said(pg):
    pg.wait_for_function("document.querySelector('.tp-strip')?.dataset.busy === '0'", timeout=20000)
    _idle(pg)
    shut = pg.locator(".tp-sentence").count() == 0                              # the whole sentence is in Details
    if shut:
        pg.locator(".tp-details-btn").click()
    said = plain(pg.locator(".tp-sentence").inner_text())
    if shut:
        pg.locator(".tp-details-btn").click()
    return said


def _only(pg, chip):
    """*Only this*, in the pill's own menu."""
    pg.locator(f".tp-chip[data-chip='{chip}'] .tp-menu").click()
    pg.locator(".menu.ctx [data-cmd=tp-only]").click()


def test_a_round_is_ticked_and_the_sentence_follows(pg, tmp_path):
    folder = tmp_path / "three"; folder.mkdir()
    _study(folder, 3, [2])
    _open(pg, folder)
    assert pg.evaluate(COUNTED) == "r1,r3"
    assert "Computed on rounds 1, 3. 5 of 6 runs came back, 1 failed" in _said(pg) and "Round 2 is not counted." in _said(pg)
    # C1: amber and no star until the user goes on without the run that failed; why is one click
    pg.wait_for_selector(".rv-body[data-state=missing]")                          # Results' own answer (T2.5), its two ways beside it
    assert pg.locator(".tp-chips").inner_text().count("★") == 0
    pg.locator(".fr-say .tp-why").click()
    pg.wait_for_selector(".tp-why-runs tbody tr:has-text('azimuth = 43')")
    assert pg.locator(".tp-why-runs tbody tr").count() == 1
    pg.locator(".tp-go-on").click()
    pg.wait_for_selector(".tp-chip[data-star='1']:has-text('★')")
    # a tick, one Undo; the last one counted stays
    pg.locator(".tp-chip[data-chip=r2] .tp-tick").click()
    pg.wait_for_function(f"{COUNTED} === 'r1,r2,r3'")
    _only(pg, "r2")
    pg.wait_for_function(f"{COUNTED} === 'r2'")
    assert _said(pg).startswith("Computed on round 2. 3 of 3 runs came back. Rounds 1, 3 are not counted.")
    pg.locator(".tp-chip[data-chip=r2] .tp-tick").click(force=True)              # (it is greyed: the press does nothing)
    _idle(pg)
    assert pg.evaluate(COUNTED) == "r2"
    pg.locator(".topbar button[aria-label='Undo']").click()
    pg.wait_for_function(f"{COUNTED} === 'r1,r2,r3'")
    # looking is another thing: the plot shows round 1, the numbers stay
    assert pg.locator(".tp-show").count() == 0                                   # Results only decides: looking is Data's
    pg.locator(".tp-details-btn").click()
    pg.locator(".tp-rounds tr[data-round='1'] .linklike", has_text="Show in the plot").click()
    pg.wait_for_selector(".sw-flow[data-flow=data] .tp-show[data-show='round:1']")
    pg.wait_for_function("document.querySelector('.tp-show-note')?.innerText.includes('The calculation did not change')")
    pg.wait_for_selector(".sw-plotbar .sw-count:has-text('3 of 3 lines')")
    assert pg.evaluate(COUNTED) == "r1,r2,r3"


def _dot(pg):
    """What the work's name shows and what is said beside *Save*: the same, once the tables are in the file."""
    pg.wait_for_timeout(1500)
    dot = pg.locator(".sw-work-name .work-dot").count() > 0
    since = "changed since" in pg.locator(".sw-save-state").inner_text()
    return dot, since


def test_a_table_from_outside_is_only_compared(pg, tmp_path):
    folder = tmp_path / "outside"; folder.mkdir()
    _study(folder, 2)
    _open(pg, folder)
    pg.locator(".tp-add").click()
    goto_folder(pg, str(folder))
    pg.locator(".dialog .fs-row", has_text="old_runs.csv").click(); pg.click(".dialog-foot .btn.primary")
    pg.wait_for_selector(".tp-card .tp-q[data-column=azimuth]")
    assert pg.locator(".tp-card .tp-join").is_disabled() and pg.locator(".tp-card .tp-compare").is_disabled()
    pg.locator(".tp-card [data-answer=same]").click()
    pg.wait_for_selector(".tp-line:has-text('2 rows join: 1 new')")
    pg.locator(".tp-told button", has_text="Change").click()                    # O3: the answer given stays, and is marked
    assert pg.locator(".tp-q[data-given] [data-answer=same]").get_attribute("aria-pressed") == "true" and pg.locator(".tp-card .tp-compare").is_enabled()
    pg.locator(".tp-card .tp-compare").click()
    chip = ".tp-chip[data-chip='t:old_runs']"
    pg.wait_for_selector(f"{chip}:has-text('to compare')", timeout=20000)
    pg.locator(".tp-details-btn").click()
    pg.wait_for_selector(".tp-beside:has-text('its best')")
    pg.locator(".tp-details-btn").click()
    assert "old_runs" not in _said(pg)                                          # never in the calculation
    assert _dot(pg) == (False, False)                                             # in the file already: nothing waits to be saved
    # joined instead: counted, and in the study's file at once; Undo takes it back
    pg.locator(f"{chip} .tp-menu").click()
    pg.locator(".menu.ctx button", has_text="Join").click()
    pg.wait_for_selector(f"{chip}[data-counted='1'][data-star='1']", timeout=20000)
    assert "Computed on rounds 1, 2 and old_runs." in _said(pg)
    assert _dot(pg) == (False, False)
    pg.locator(".topbar button[aria-label='Undo']").click()
    pg.wait_for_selector(f"{chip}:has-text('to compare')", timeout=20000)
    with open(folder / "strip.svstudy.json", encoding="utf-8") as f:
        assert [x["as"] for x in json.load(f)["ready_tables"]] == ["compare"]


def test_many_rounds_are_one_field(pg, tmp_path):
    folder = tmp_path / "many"; folder.mkdir()
    _study(folder, 9, [6, 7])
    _open(pg, folder)
    box = pg.locator(".tp-field input")
    assert box.input_value() == "1-5, 8, 9" and pg.locator(".tp-chip").count() == 0
    assert "Computed on 7 of 9 rounds (1-5, 8, 9)." in _said(pg)
    box.fill("1:2:9")
    pg.wait_for_selector(".tp-field-said:has-text('5 rounds, 15 runs')")
    box.press("Enter")
    pg.wait_for_selector(".tp-field[data-rounds='1, 3, 5, 7, 9']")
    box.fill("4-20"); box.press("Enter")
    pg.wait_for_selector(".tp-field-said .sw-error:has-text('10')")
    assert pg.locator(".tp-field").get_attribute("data-rounds") == "1, 3, 5, 7, 9"
    box.press("Escape")
    # the ticks of Details are the same state: Shift+click a range
    pg.locator(".tp-of").click()
    ticks = pg.locator(".tp-rounds tbody input")
    ticks.nth(1).click()
    pg.wait_for_selector(".tp-field[data-rounds='1-3, 5, 7, 9']")
    ticks.nth(5).click(modifiers=["Shift"])
    pg.wait_for_selector(".tp-field[data-rounds='1-7, 9']")


def test_ready_tables_join_at_once_and_the_best_goes_out(pg, tmp_path):
    for k, x in (("A", 8), ("B", 7)):
        (tmp_path / f"design_{k}.csv").write_bytes(("Kp,fuel,over\n" + "".join(f"{i},{abs(i - 4) + x},{i * 7 % 5 + i / 9:.3f}\n" for i in range(1, 7))).encode())
    _to_sweeps(pg)
    _close_studies(pg)
    _open_table(pg, tmp_path, "design_A.csv")
    pg.locator(".fr-acts [data-act=more]").click()
    pg.locator(".menu.ctx [data-cmd=sw-table]").click()                          # Data's More: the file is asked at once
    goto_folder(pg, str(tmp_path))
    pg.locator(".dialog .fs-row", has_text="design_B.csv").click(); pg.click(".dialog-foot .btn.primary")
    pg.wait_for_function("document.querySelectorAll('.tp-chip').length === 2", timeout=20000)
    assert "Computed on design_A.csv" not in _said(pg) and "Computed on design_A and design_B. 12 rows read." in _said(pg)
    _step(pg, "roles")
    _optimize(pg, "fuel", "min")
    _step(pg, "results")
    pg.wait_for_selector(".tp-chip[data-chip='t:design_B.csv'][data-star='1']")
    _only(pg, "t:design_A.csv")
    pg.wait_for_function(f"{COUNTED} === 't:design_A.csv'")
    pg.wait_for_selector(".tp-warn[data-warn=uncounted_better] .tp-count-it")
    pg.locator(".tp-count-it").click()
    pg.wait_for_function(f"{COUNTED} === 't:design_A.csv,t:design_B.csv'")
    _said(pg)
    pg.locator(".fr-acts [data-act=export]").click()
    pg.locator(".menu.ctx button", has_text="The best 10").hover()
    pg.locator(".menu.ctx button", has_text="CSV").last.click()
    save_as(pg, "best10.csv", str(tmp_path))
    pg.wait_for_selector(".toast:has-text('best10.csv')")
    assert (tmp_path / "best10.csv").read_text(encoding="utf-8-sig").splitlines()[0].startswith("rank,Kp,fuel")
    pg.locator(".fr-acts [data-act=export]").click()
    pg.locator(".menu.ctx [data-cmd=sw-boss]").click()
    pg.locator(".tp-boss-mine textarea").fill("Take B.")
    pg.wait_for_selector(".tp-boss-page[data-busy='0']")
    page = pg.frame_locator("iframe.tp-boss-frame")
    page.locator("h1:has-text('My conclusion')").wait_for(timeout=30000)
    page.locator("text=Take B.").first.wait_for(timeout=30000)
    assert page.locator("details").count() == 0                                          # W6: how it was done, only when asked
    pg.locator(".tp-boss-how input").check()
    page.locator("details p", has_text="give the smallest").first.wait_for()
    assert "Computed on design_A and design_B." in plain(page.locator("body").inner_text())


def test_the_program_changed_is_said_whole_and_details_are_over_the_page(pg, tmp_path):
    """G15, G14: with three rounds the words and the button of *The program changed* are whole at 1440 in both languages; Details
    move nothing under them, and a press beside them or Escape closes them."""
    folder = tmp_path / "programs"; folder.mkdir()
    _study(folder, 3)
    d = json.loads((folder / "strip.svstudy.json").read_text())
    for r in d["history"]:
        r["program"] = {"name": "sim.py", "size": 10, "sha256": ("a" if r["round"] < 3 else "b") * 64}
    (folder / "strip.svstudy.json").write_text(json.dumps(d))
    pg.set_viewport_size({"width": 1440, "height": 900})
    _open(pg, folder)
    whole = "() => { const w = document.querySelector('.tp-chips .tp-warn'), x = w.querySelector('.tp-warn-text'), b = w.querySelector('.tp-program-out').getBoundingClientRect(), f = document.querySelector('.fr-head').getBoundingClientRect(); return x.scrollWidth <= x.clientWidth + 1 && b.left >= f.left && b.right <= f.right + 1; }"
    for lang in ("he", "en"):
        pg.evaluate("(lang) => window.__sv.setState({ lang })", lang)
        pg.wait_for_function("(d) => document.documentElement.dir === d", arg="rtl" if lang == "he" else "ltr")
        pg.wait_for_selector(".tp-chips .tp-program-out")
        assert pg.evaluate(whole), lang
    top = "() => document.querySelector('.fr-answer').getBoundingClientRect().top"
    was = pg.evaluate(top)
    pg.locator(".tp-details-btn").click()
    pg.wait_for_selector(".tp-details")
    assert pg.evaluate(top) == was
    pg.keyboard.press("Escape")
    pg.wait_for_selector(".tp-details", state="detached")
    pg.locator(".tp-details-btn").click()
    pg.locator(".ck-line").click()
    pg.wait_for_selector(".tp-details", state="detached")
    # G4: the page for the boss says it too
    pg.locator("[data-act=export]").click()
    pg.locator(".menu.ctx [data-cmd=sw-boss]").click()
    pg.wait_for_selector(".tp-boss-page[data-busy='0']")
    assert "The program changed between round 2 and round 3" in plain(pg.locator(".tp-boss-frame").get_attribute("srcdoc"))
    pg.keyboard.press("Escape")


def test_a_table_alone_with_rounds_and_a_filter_on_them(pg, tmp_path):
    """G7: no study is open, its rounds are ticked all the same. G6: `round == 3` - only 3 is ticked, a tick changes the condition."""
    (tmp_path / "with_rounds.csv").write_text("round,run_id,Kp,miss\n" + "".join(f"{k},r{k}{i},{i * 10 + k},{abs(i * 10 + k - 23) + k}\n" for k in (1, 2, 3) for i in range(1, 5)))
    _to_sweeps(pg)
    _close_studies(pg)
    _open_table(pg, tmp_path, "with_rounds.csv")
    _step(pg, "roles")
    _optimize(pg, "miss", "min")
    _step(pg, "results")
    pg.wait_for_function(f"{COUNTED} === 'r1,r2,r3'")
    pg.locator(".tp-chip[data-chip=r1] .tp-tick").click()
    pg.wait_for_function(f"{COUNTED} === 'r2,r3'")
    pg.locator(".tp-details-btn").click()
    row = pg.locator(".tp-rounds tr[data-round='2']").inner_text()
    assert "near the best" not in row and "Merge" not in row, row
    pg.locator(".topbar button[aria-label='Undo']").click()
    pg.wait_for_function(f"{COUNTED} === 'r1,r2,r3'")
    pg.evaluate("window.__svSweeps.ask({ rowFilter: 'round == 3' })")
    pg.wait_for_function(f"{COUNTED} === 'r3'")
    pg.locator(".tp-chip[data-chip=r1] .tp-tick").click()
    pg.wait_for_function(f"{COUNTED} === 'r1,r3'")
    q = "window.__svSweeps.doc().question.rowFilter"
    assert pg.evaluate(q) == "round in (1, 3)"
    pg.locator(".tp-chip[data-chip=r2] .tp-tick").click()
    pg.wait_for_function(f"{COUNTED} === 'r1,r2,r3'")
    assert not pg.evaluate(q)


def test_a_filter_on_the_rounds_of_the_study_in_hand(pg, tmp_path):
    folder = tmp_path / "filtered"; folder.mkdir()
    _study(folder, 3)
    _open(pg, folder)
    pg.evaluate("window.__svSweeps.ask({ rowFilter: 'round == 3' })")
    pg.wait_for_function(f"{COUNTED} === 'r3'")
    pg.locator(".tp-chip[data-chip=r2] .tp-tick").click()
    pg.wait_for_function(f"{COUNTED} === 'r2,r3'")
    assert pg.evaluate("window.__svSweeps.doc().question.rowFilter") == "round in (2, 3)"
    assert not pg.evaluate("window.__svStudy.state().study.not_counted")          # one thing says it, not two


def test_a_reason_stands_only_beside_the_one_it_was_given_for(pg, tmp_path):
    """J13: a combination of round 2 is chosen with a reason, then round 2 is unticked - the reason, *Edit* and *Undo the choice* are
    never under another one's headline; ticked again it is all back."""
    folder = tmp_path / "chosen"; folder.mkdir()
    _study(folder, 3)
    _open(pg, folder)
    if pg.locator(".tp-go-on").count():                                          # (a run of round 3 failed)
        pg.locator(".tp-go-on").click()
    pg.wait_for_selector(".rv-body[data-busy='0']:not([data-state=missing])")
    pg.locator("[data-act=all]").first.click()
    pg.locator(".sw-sets-table tbody tr", has_text="52").first.locator("input").check()
    pg.locator("[data-act=choose-ticked]").click()
    pg.fill(".cho-why .input", "the quiet one")
    pg.locator(".cho-ok").click()
    pg.wait_for_selector("[data-testid=sw-chosen]:has-text('the quiet one')")
    top = lambda: plain(pg.locator(".fr-say").inner_text())
    assert "✓" in top() and "azimuth 52" in top()
    pg.locator(".tp-chip[data-chip=r2] .tp-tick").click()
    pg.wait_for_selector(".tp-chip[data-chip=r2][data-counted='0']")
    _idle(pg)
    pg.wait_for_selector(".rv-body[data-busy='0']")
    if pg.locator(".fr-answer").get_attribute("data-mark") == "check":           # the headline is still the chosen one's: its reason, and the way back
        assert "azimuth 52" in pg.locator(".fr-answer").inner_text() and "the quiet one" in top()
        pg.locator("[data-act=edit]").click()
        assert "is not counted" in pg.locator(".cho-way").first.inner_text() and pg.locator(".cho-ok").is_disabled()
        pg.locator("[data-act=count-it]").wait_for()
        pg.keyboard.press("Escape")
        assert pg.locator(".fr .btn.primary").get_attribute("data-act") == "tick"      # ... and it is the first button
        pg.locator("[data-act=edit]").click()
        pg.locator("[data-act=count-it]").click()
    else:
        assert pg.locator("[data-testid=sw-chosen]").count() == 0 and "the quiet one" not in top() and pg.locator("[data-act=edit], [data-act=unchoose]").count() == 0
        assert "chosen one is not among" in pg.locator(".tp-warn[data-warn=note]").inner_text()
        pg.locator(".tp-chip[data-chip=r2] .tp-tick").click()
    pg.wait_for_selector(".tp-chip[data-chip=r2][data-counted='1']")
    pg.wait_for_selector("[data-testid=sw-chosen]:has-text('the quiet one')")
    assert "azimuth 52" in pg.locator(".fr-answer").inner_text()


HEADLINES = """() => { window.__heads = []; const look = () => { const h = document.querySelector('.fr-answer'), said = [h?.innerText.replace(/[^\\w ]/g, '').trim(), h?.dataset.mark];
  if (String(window.__heads.at(-1)) !== String(said)) window.__heads.push(said); requestAnimationFrame(look); }; look(); }"""


def test_the_headline_stays_the_chosen_ones_while_the_answer_is_worked_out(pg, tmp_path):
    """Round 2 unticked and ticked again: until the new conclusion came, the headline was the best's - another combination than the one chosen, for
    half a second and as long as the server took - and then the chosen one's again. Every frame is looked at, and the conclusion is held until the page waits for it."""
    folder = tmp_path / "chosen"; folder.mkdir()
    _study(folder, 3)
    _open(pg, folder)
    if pg.locator(".tp-go-on").count():
        pg.locator(".tp-go-on").click()
    pg.wait_for_selector(".rv-body[data-busy='0']:not([data-state=missing])")
    pg.locator("[data-act=all]").first.click()
    pg.locator(".sw-sets-table tbody tr", has_text="52").first.locator("input").check()
    pg.locator("[data-act=choose-ticked]").click()
    pg.fill(".cho-why .input", "the quiet one")
    pg.locator(".cho-ok").click()
    pg.wait_for_selector("[data-testid=sw-chosen]:has-text('the quiet one')")
    held, go = [], []
    pg.route("**/api/sweep/conclusion", lambda r: r.continue_() if go else held.append(r))
    pg.evaluate(HEADLINES)
    for counted in ("0", "1"):
        go.clear()
        pg.locator(".tp-chip[data-chip=r2] .tp-tick").click()
        pg.wait_for_selector(f".tp-chip[data-chip=r2][data-counted='{counted}']")
        pg.wait_for_selector(".fr-answer[data-mark=wait]")
        assert pg.locator("[data-testid=sw-chosen]").count() == 0
        go.append(1)                                                              # (asked again when a later answer came: those go through)
        while held:
            held.pop().continue_()
        pg.wait_for_selector(".rv-body[data-busy='0']")
        pg.wait_for_selector("[data-testid=sw-chosen]:has-text('the quiet one')")
    heads = pg.evaluate("window.__heads")
    assert {h[0] for h in heads} == {"azimuth 52"} and {h[1] for h in heads} == {"check", "wait"}, heads
