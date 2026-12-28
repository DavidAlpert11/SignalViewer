"""SWP-4 (the owner, 2026-12-28): the command shows a whole example made of the study's own values, the ready arguments and
the results folder say what they really become, the seed is added by the warning's press, and a column with a Hebrew name
does not reorder the line."""
import glob
import os
import sys
import textwrap

import pytest

pytest.importorskip("playwright.sync_api")
from columns_ui import new_column, set_kind  # noqa: E402
from test_features import env, pg, set_language  # noqa: E402,F401
from test_sweeps_workspace import _field, _flow, _to_sweeps  # noqa: E402

STUDY = "window.__svStudy.state().study"
SUBMIT = f"(({STUDY}).launcher?.submit ?? []).join(' ')"
PAIRS = "-o {{results_dir}} -per {{run_index}} -perdata {{param_count}} {{param_pairs}}"
MC = "-o {{results_dir}} -per {{run_index}} -mc 1 -seed {{seed}} -perdata {{param_count}} {{param_pairs}}"
PROGRAM = textwrap.dedent("""\
    import os, sys
    a = sys.argv[1:]
    out, per = a[a.index("-o") + 1], a[a.index("-per") + 1]
    os.makedirs(out, exist_ok=True)
    open(os.path.join(out, f"stat_{per}.csv"), "w").write(f"per,miss\\n{per},1\\n")
    """)


SHOTS = os.environ.get("SV_SHOTS")


def _shot(pg, name):
    if SHOTS:
        os.makedirs(SHOTS, exist_ok=True)
        pg.wait_for_timeout(400)
        pg.screenshot(path=os.path.join(SHOTS, f"{name}.png"))


def _new(pg, *columns):
    _to_sweeps(pg)
    pg.locator(".sw-start-nothing").click()
    for name, values in columns:
        new_column(pg, name)
        _field(pg, f".pl-cols tr[data-col='{name}'] .pl-text", values)
        if "," in values:
            set_kind(pg, name, "param")


def _program(tmp_path):
    (tmp_path / "project" / "bin").mkdir(parents=True)
    prog = tmp_path / "project" / "bin" / "prog.py"
    prog.write_text(f"#!{sys.executable}\n{PROGRAM}")
    prog.chmod(0o755)
    return str(prog)


def _type(pg, rest):
    _field(pg, ".sw-run .su-command", rest)
    pg.wait_for_function(f"{SUBMIT}.endsWith({rest!r})")


def _monte_carlo(pg):
    pg.evaluate("window.__svStudy.edit((s) => ({ ...s, monte_carlo: { count: 2 } }))")


@pytest.mark.parametrize("mc", [False, True])
def test_the_whole_example_is_at_hand_and_used_in_one_press(pg, tmp_path, mc):
    _new(pg, ("azimuth", "40, 50"), ("wind", "3"))
    if mc:
        _monte_carlo(pg)
    _flow(pg, "next")
    _field(pg, ".sw-run .su-program", _program(tmp_path))
    pg.wait_for_selector(".rn-program[data-found='1']")
    whole = MC if mc else PAIRS
    # nothing typed yet: the whole lines to start from, this one first, with what it becomes; no second line of it
    assert pg.locator(".su-ready-cmd code").first.inner_text().endswith(whole)
    assert pg.locator(".su-whole").count() == 0
    pg.wait_for_function("/-per 1 (-mc 1 -seed \\d+ )?-perdata 2 azimuth 40 wind 3/.test(document.querySelector('.su-cmds .su-cmd')?.textContent ?? '')")
    _type(pg, "-x 1")
    assert pg.locator(".su-whole-args").inner_text() == whole
    pg.wait_for_function("/-perdata 2 azimuth 40 wind 3/.test(document.querySelector('.su-whole .su-whole-filled')?.textContent ?? '')")
    # a ready argument says under its name what it becomes in run 1
    assert "-per 1" in pg.locator(".su-arg[data-arg=run_index] .su-arg-as").inner_text()
    assert pg.locator(".su-arg[data-arg=seed]").count() == (1 if mc else 0)
    pg.locator(".su-whole-use").click()
    pg.wait_for_function(f"{SUBMIT}.endsWith({whole!r})")
    pg.wait_for_selector(".su-whole-use:disabled")
    pg.keyboard.press("Control+z")
    pg.wait_for_function(f"{SUBMIT}.endsWith('-x 1')")


def test_the_seed_is_added_by_the_warnings_press(pg, tmp_path):
    _new(pg, ("azimuth", "40, 50"))
    _monte_carlo(pg)
    _flow(pg, "next")
    _field(pg, ".sw-run .su-program", _program(tmp_path))
    _type(pg, PAIRS)
    pg.locator(".su-add-seed").click()
    pg.wait_for_function(f"{SUBMIT}.endsWith({MC!r})")
    pg.wait_for_selector(".su-add-seed", state="detached")


def test_the_folder_shown_is_the_one_the_run_writes_to(pg, tmp_path):
    _new(pg, ("azimuth", "40, 50"))
    _flow(pg, "next")
    _field(pg, ".sw-run .su-program", _program(tmp_path))
    _type(pg, PAIRS)
    # not saved yet: the whole path of the place the first save offers, and said when it holds
    pg.wait_for_function("p => document.querySelector('.fo-resolved > code')?.textContent.startsWith(p)", arg=str(tmp_path / "project"))
    pg.wait_for_selector(".fo-resolved .fo-later")
    shown = pg.locator(".fo-resolved > code").inner_text()
    assert shown.startswith(str(tmp_path / "project")) and shown.endswith("*.csv") and "{{" not in shown, shown
    for c in ("study", "program", "one"):
        assert pg.locator(f".su-results-where [data-results={c}] .su-arg-as").inner_text(), c
    pg.locator(".rn-go .rc-run:not([disabled])").click()
    pg.locator(".dialog:has(.savename) .dialog-foot .btn.primary").click()
    pg.wait_for_function("window.__svStudy.state().loopProgress?.points.length === 1 && !window.__svStudy.state().loopProgress.running", timeout=90000)
    assert len(glob.glob(shown)) == 2, (shown, glob.glob(str(tmp_path / "project" / "**" / "*.csv"), recursive=True))
    pg.wait_for_selector(".sw-flow[data-flow=results]", timeout=60000)             # (the first round opens its results by itself)
    _flow(pg, "next")
    pg.wait_for_selector(".fo-later", state="detached")
    # saved: the round about to be sent, the same folder with its own number
    now = shown.replace(os.sep + "round_1" + os.sep, os.sep + "round_2" + os.sep)
    pg.wait_for_function("p => document.querySelector('.fo-resolved > code')?.textContent === p", arg=now)


def test_a_hebrew_column_name_reads_in_order(pg, tmp_path):
    _new(pg, ("עצכעג", "2"), ("גדשגנ", "1"))
    _flow(pg, "next")
    _field(pg, ".sw-run .su-program", _program(tmp_path))
    _type(pg, PAIRS)
    pg.wait_for_function("document.querySelector('.su-cmds .su-cmd')?.textContent.includes('גדשגנ')")
    # each word on the screen stands after the one before it: further right on its line, or on a later line
    words = pg.locator(".su-cmds .su-cmd").evaluate("e => [...e.querySelectorAll('bdi')].map((w) => { const r = w.getClientRects()[0]; return [w.textContent, r.left, r.top]; })")
    for (a, x, y), (b, x2, y2) in zip(words, words[1:]):
        assert y2 > y + 4 or x2 > x, (a, b, words)
    said = [w[0] for w in words]
    assert said[-6:] == ["-perdata", "2", "'עצכעג'", "2", "'גדשגנ'", "1"], said
    # what is copied is the line itself, with no marks put into it
    text = pg.locator(".su-cmds .su-cmd").evaluate("e => e.textContent")
    assert not any(c in text for c in "\u2066\u2067\u2068\u2069\u200e\u200f") and text.endswith("-perdata 2 'עצכעג' 2 'גדשגנ' 1"), text


def test_run_1_is_seen_before_any_value_is_typed(pg):
    """The owner's own case (2026-12-28): a new study never saved, one column with no values, 1416 wide - the "?" shows what
    one writes, with its {{...}}, and run 1's line is on the screen with no press; typed values take the sample's place."""
    pg.set_viewport_size({"width": 1416, "height": 900})
    _new(pg)
    new_column(pg, "kp")
    pg.locator(".sw-step-btn[data-flow=next]").click()
    pg.wait_for_selector(".sw-run .su-sample")
    line, label = pg.locator(".su-sample"), pg.locator(".su-sample-label")
    # no program yet: a sample word, dimmed
    pg.wait_for_function("document.querySelector('.su-sample')?.textContent.endsWith('-per 1 -perdata 1 kp 10')")
    assert line.inner_text().startswith("Program.exe -o ") and line.locator("bdi.su-cmd-dim").inner_text() == "Program.exe"
    assert "kp has no values yet, 10 is shown" in label.inner_text()
    _field(pg, ".sw-run .su-program", "C:/Tools/bin/Program.exe")
    pg.wait_for_function("!document.querySelector('.su-sample .su-cmd-dim') && document.querySelector('.su-sample')?.textContent.endsWith('-perdata 1 kp 10')")
    assert "{{" not in line.inner_text()
    # a line to read, not a field; the same values under each ready argument and where the round writes
    assert line.evaluate("e => getComputedStyle(e).borderTopWidth") == "0px"
    pg.wait_for_function("document.querySelector('.su-arg[data-arg=run_index] .su-arg-as')?.textContent.includes('-per 1')")
    assert pg.locator(".su-arg[data-arg=run_index] .su-arg-written").inner_text() == "-per {{run_index}}"
    pg.wait_for_selector(".fo-resolved > code")
    assert "{{" not in pg.locator(".fo-resolved > code").inner_text()
    # the "?" of the command: written form, under it what it becomes, and the box clear of the line it explains
    pg.locator(".rn-command .fh-open").first.click()
    pg.wait_for_selector(".fh-becomes")
    written = pg.locator(".fh-example code").inner_text()
    assert written.endswith("-o {{results_dir}} -per {{run_index}} -perdata {{param_count}} {{param_pairs}}"), written
    pg.wait_for_function("document.querySelector('.fh-becomes')?.textContent.endsWith('-perdata 1 kp 10')")
    box, explained = pg.locator(".fh-box").bounding_box(), pg.locator(".rn-program .rn-line").bounding_box()
    assert box["y"] + box["height"] <= explained["y"] or box["y"] >= explained["y"] + explained["height"], (box, explained)
    _shot(pg, "help_command_en")
    pg.locator(".fh-put").click()
    pg.wait_for_function(f"{SUBMIT}.endsWith({PAIRS!r})")
    pg.locator(".rn-results .fh-open").first.click()
    pg.wait_for_selector(".fh-becomes")
    assert pg.locator(".fh-example code").inner_text() == "{{program_dir}}/stat/round_{{round}}"
    assert "{{" not in pg.locator(".fh-becomes > span.num").inner_text()
    _shot(pg, "help_folder_en")
    set_language(pg, "he")
    pg.locator(".rn-command .fh-open").first.click()
    pg.wait_for_selector(".fh-becomes")
    _shot(pg, "help_command_he")
    pg.keyboard.press("Escape")
    pg.locator(".rn-results .fh-open").first.click()
    pg.wait_for_selector(".fh-becomes")
    _shot(pg, "help_folder_he")
    pg.keyboard.press("Escape")
    set_language(pg, "en")
    # values typed: run 1 as it will be
    _flow(pg, "columns")
    _field(pg, ".pl-cols tr[data-col='kp'] .pl-text", "1, 2")
    set_kind(pg, "kp", "param")
    pg.locator(".sw-step-btn[data-flow=next]").click()
    pg.wait_for_function("document.querySelector('.sw-run .su-cmds .rn-becomes')?.textContent === 'Run 1 becomes:'")
    pg.wait_for_function("document.querySelector('.su-cmds .su-cmd')?.textContent.endsWith('-perdata 1 kp 1')")
    assert pg.locator(".su-sample").count() == 0


def test_with_no_column_the_sample_names_are_shown(pg):
    _to_sweeps(pg)
    pg.locator(".sw-start-nothing").click()
    pg.locator(".sw-step-btn[data-flow=next]").click()
    pg.wait_for_function("document.querySelector('.su-sample')?.textContent.endsWith('-perdata 2 azimuth 40 wind 0')")
    assert "no columns yet" in pg.locator(".su-sample-label").inner_text()
