"""SM-E19 (owner, 2026-12-22) / RN-2 / SWP-3: the Run screen's command and results - the line that is edited, the real line
under it, the results' folder resolved by the server, and the command's helpers: a line to start from, ready arguments, a
placeholder put in at the caret, the way to a saved set-up."""
import json
import os

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, pg  # noqa: E402,F401
from test_sweeps_workspace import _command, _field, _flow, _folds, _more, _new_study, _run_tab, _to_sweeps  # noqa: E402

CMD = "document.querySelector('.sw-run .su-command').value"
SUBMIT = "JSON.stringify(window.__svStudy.state().study.launcher.submit)"


def _menu(pg, button, text):
    pg.locator(f".su-args {button}").click()
    pg.locator(".menu.ctx button", has_text=text).first.click()


def test_a_ready_command_a_placeholder_a_set_up_and_the_folders(pg):
    _to_sweeps(pg)                                                                # the example, as a user meets it: no fold opened
    pg.locator(".sw-cases-open").click()
    pg.locator(".sw-case-pick[data-case=bin_xml]").click()
    pg.wait_for_selector(".sw-flow[data-flow=next] .sw-run .rc-next")
    side = pg.locator(".sw-run")
    # the command, what a run becomes, the results, over the whole width; the program with its folder in one field, found
    boxes = [pg.locator(c).bounding_box() for c in (".rn-program", ".su-becomes", ".rn-results")]
    assert boxes[0]["y"] < boxes[1]["y"] < boxes[2]["y"]
    assert pg.locator(".su-program").input_value().endswith("bin/program.py")
    pg.wait_for_selector(".rn-program[data-found='1']")
    # the real command of the first run is in sight, no {{...}} in it, and where round 1 writes
    pg.wait_for_selector(".su-cmds[data-run='1'] .su-cmd")
    said = pg.locator(".su-cmds .su-cmd").inner_text()
    assert "{{" not in said and "program.py -o" in said
    assert os.path.join("bin_xml", "stat", "round_1") in pg.locator(".fo-resolved").inner_text()
    assert side.locator(".rc-run").count() == 1 and side.locator(".btn.primary").count() == 1    # one main button
    assert not side.locator(".rc-write").is_visible()                              # the rest is behind More
    assert not pg.locator(".su-where").is_visible() and not pg.locator(".lp-run").is_visible()
    # the line is open to edit, what each {{...}} became is not; no example to press by mistake
    assert pg.locator(".su-command").is_visible() and pg.locator(".su-parts, .sw-run .sw-try").count() == 0
    # the runs begin in sight, under the example's own steps and all of the command (the owner: always open), and the bar never covers them:
    # scrolled to the end the whole table is above it
    pg.wait_for_selector(".rt-table tbody tr")
    page = pg.locator(".rb-page").bounding_box()
    second = pg.locator(".rt-table tbody tr").nth(1).bounding_box()
    assert second["y"] + second["height"] <= page["y"] + page["height"]
    pg.locator(".rb-page").evaluate("(e) => { e.scrollTop = e.scrollHeight; }")
    top = pg.locator(".rt-wrap").bounding_box()
    under = pg.evaluate("([x, y]) => !!document.elementFromPoint(x, y)?.closest('.rt-wrap')", [top["x"] + top["width"] / 2, top["y"] + top["height"] - 6])
    assert under and top["y"] + top["height"] <= page["y"] + page["height"]
    pg.locator(".rb-page").evaluate("(e) => { e.scrollTop = 0; }")
    # the help of a field: what goes there, an example, put in with one press - one Undo
    pg.locator(".rn-results .fh-open").first.click()
    pg.wait_for_selector(".fh-box .fh-what")
    pg.locator(".fh-box .fh-put").click()
    pg.wait_for_function("window.__svStudy.state().study.launcher.results.dir === '{{program_dir}}/stat/round_{{round}}'")
    pg.keyboard.press("Control+z")
    pg.wait_for_function("window.__svStudy.state().study.launcher.results.dir === 'stat/round_{{round}}'")
    # D4: a number typed as it is - said at the command, the button grey with the reason, one press puts it right
    _folds(pg)
    cmd = pg.evaluate(CMD)
    _field(pg, ".sw-run .su-command", cmd.replace("{{run_index}}", "7"))
    pg.wait_for_selector(".rn-command .rl[data-code=one_file]")
    pg.wait_for_selector(".rc-run[aria-disabled=true]")
    assert "-per 7" in pg.locator(".lp-why").inner_text()
    pg.locator(".rn-command .rl-fix[data-fix=put_words]").click()
    pg.wait_for_function(f"{CMD} === {json.dumps(cmd)}")
    pg.wait_for_selector(".rc-run[aria-disabled=false]")
    _command(pg, "Program.exe -x 1")
    pg.wait_for_function(f"{SUBMIT} === '[\"Program.exe\",\"-x\",\"1\"]'")
    pg.wait_for_selector(".rn-program[data-found='0']")
    # no argument left: Start from, a whole line around the program there is
    _field(pg, ".sw-run .su-command", "")
    pg.locator(".su-ready-cmd[data-preset=params_file]").click()
    pg.wait_for_function(f"{CMD} === '{{{{params_file}}}}'")
    assert pg.locator(".su-program").input_value() == "Program.exe"
    # an argument of Insert, at the caret; the study's own columns by name
    pg.locator(".sw-run .su-command").evaluate("e => { e.focus(); e.setSelectionRange(0, 0) }")
    _menu(pg, ".su-ins", "results folder")
    pg.wait_for_function(f"{CMD} === '-o {{{{results_dir}}}} {{{{params_file}}}}'")
    _field(pg, ".sw-run .su-command", "-o {{results_dir}}")
    pg.wait_for_function(f"{CMD} === '-o {{{{results_dir}}}}'")
    _menu(pg, ".su-ins", "each value by name")
    pg.wait_for_function(f"{CMD} === '-o {{{{results_dir}}}} --azimuth {{{{azimuth}}}} --distance {{{{distance}}}} --wind {{{{wind}}}}'")
    # Insert: at the caret, with its spaces
    pg.wait_for_timeout(200)                                                      # (the caret goes after what was put in, a moment later)
    pg.locator(".sw-run .su-command").evaluate("e => { e.focus(); e.setSelectionRange(0, 0) }")
    pg.locator(".su-args .su-ins").click()
    pg.locator(".menu.ctx button", has_text="A name alone").hover()
    pg.locator(".menu.ctx button", has_text="The run's number").click()
    pg.wait_for_function(f"{CMD}.startsWith('{{{{run_index}}}} -o {{{{results_dir}}}}')")
    pg.locator(".su-args .su-ins").click()                                   # a column's value, from the submenu
    pg.locator(".menu.ctx button", has_text="One input").hover()
    assert pg.locator(".menu.ctx button", has_text="{{program_dir}}").count() == 0     # not a name a command knows
    pg.locator(".menu.ctx button", has_text="The value of wind").click()
    pg.wait_for_function(f"{CMD}.startsWith('{{{{run_index}}}} {{{{wind}}}} -o')")
    # how another study runs: the saved set-ups, a line of the tools away
    pg.locator(".su-args .su-from-setup").click()
    pg.wait_for_selector(".su-setup .su-setup-list")
    pg.keyboard.press("Escape")
    pg.wait_for_selector(".su-setup", state="detached")
    assert "{{program_dir}}" not in pg.evaluate(CMD)
    # the folders: the results folder as the server resolves it - next to the study, in the program folder
    assert pg.locator(".su-results-where").get_attribute("data-choice") == "other"
    assert os.path.join("stat", "round_1") in pg.locator(".fo-resolved").inner_text()
    assert pg.locator(".su-results-where [data-results=program]").is_disabled()       # no program folder now
    _field(pg, ".su-program", os.path.join(os.path.dirname(pg.evaluate("window.__svStudy.state().path")), "bin", "program.py"))
    pg.wait_for_selector(".su-results-where [data-results=program]:not([disabled])")
    pg.locator(".su-results-where [data-results=program]").click()
    there = os.path.join("bin_xml", "bin", "stat", "round_1")
    pg.wait_for_function("p => document.querySelector('.fo-resolved > code')?.title.split('\\n')[0].endsWith(p)", arg=there)
    assert pg.locator(".fo-resolved > code").inner_text().endswith(os.path.join(there, "stat_*.csv"))          # the whole path, a file's name in it
    assert os.path.join("stat", "round_1") in pg.locator(".fo-resolved > code").get_attribute("title").splitlines()[1]     # as the command gets it
    assert pg.evaluate("window.__svStudy.state().study.launcher.results.dir") == "{{program_dir}}/stat/round_{{round}}"
    assert pg.locator(".su-results-dir").input_value() == "{{program_dir}}/stat/round_{{round}}"
    pg.wait_for_selector(".fo-clean[data-files='0']")                             # what emptying would delete, under the pointer
    assert "stat_*.csv" in pg.locator(".fo-clean").get_attribute("title") and pg.locator(".su-clean").is_visible()
    pg.locator(".su-results-where [data-results=study]").click()
    # E1: a folder of the study's own beside it - stat/<the study's name>/round_1
    pg.wait_for_function(r"/bin_xml[\\/]stat[\\/][^\\/]+[\\/]round_1[\\\\/]stat_\*\.csv$/.test(document.querySelector('.fo-resolved > code')?.innerText)")
    pg.keyboard.press("Control+z")                                                # one Undo per choice
    pg.wait_for_function("window.__svStudy.state().study.launcher.results.dir === '{{program_dir}}/stat/round_{{round}}'")


def test_the_run_screen_has_in_sight_what_fits(pg):
    """T2: after a good round - the answer on top, one black button, and outside *how to run* at most 19 controls and 125 words (SWP-3: how to run is
    all open and counted apart; before it, SWP-1's table tools had left the screen at 27 and 139 of the 18 and 100 here) (11 and 70 before SWP-1: the owner asked for
    the folders in sight, the plan line - the round's size and *one round / until it converges* - and what was reached of the limits on the screen;
    SWP-1, 2026-12-28: "why is everything behind *More*?" - the tabs above the runs, *Advanced* and the table's *Add a run* are on the screen); what is left in
    *More* is what destroys something, and each thing is one press away."""
    _to_sweeps(pg)
    pg.locator(".sw-cases-open").click()
    pg.locator(".sw-case-pick[data-case=bin_xml]").click()
    pg.wait_for_selector(".rc-run[data-runs='8']:enabled")
    pg.wait_for_selector(".su-cmds .su-cmd")                                     # before the first round: the real line is in sight
    pg.locator(".rc-run").click()
    pg.wait_for_function("window.__svStudy.state().loopProgress?.points.length === 1 && !window.__svStudy.state().loopProgress.running", timeout=90000)
    pg.wait_for_selector(".sw-flow[data-flow=results]", timeout=60000)
    pg.locator(".sw-step-btn[data-flow=next]").click()
    pg.wait_for_selector(".rc-run[data-runs][aria-disabled=false]")
    pg.wait_for_selector(".rt-table td.fresh")                                   # what is new, in the table
    assert pg.locator(".rn-answer").inner_text() == "Round 2" and pg.locator(".rb-said[data-runs]").is_visible()
    pg.wait_for_selector(".rn-program[data-found='1']")
    pg.mouse.move(700, 880)                                                      # (the program's "?" comes with the pointer)
    measure = """(part) => {
        const root = document.querySelector('.sw-run'), seen = (e) => e.checkVisibility({ visibilityProperty: true }) && !e.closest('tbody, option')
          && (e.closest('.rb') ? 'bar' : e.closest('.rc-how') ? 'how' : 'page') === part;
        const all = [...root.querySelectorAll('button, input, select, textarea, a[href], summary')].filter(seen);
        const walk = document.createTreeWalker(root, NodeFilter.SHOW_TEXT); let words = 0, big = ['', 0];
        while (walk.nextNode()) { const e = walk.currentNode.parentElement, x = walk.currentNode.textContent.trim(); if (!x || !seen(e)) continue;
          if (e.closest('.su-arg-as')) continue;       // (SWP-4: the examples the owner asked to see are values, not text to read)
          words += x.split(/\\s+/).length; const s = parseFloat(getComputedStyle(e).fontSize); if (s > big[1]) big = [e.className, s]; }
        return [all.map((e) => e.className || e.ariaLabel || e.tagName), words, big[0]]; }"""
    n, words, biggest = pg.evaluate(measure, "page")
    assert len(n) <= 19 and words <= 125 and "rn-answer" in biggest, (n, words, biggest)
    # SWP-3: how to run is all open (the owner, 2026-12-28), and low
    h, hwords, _big = pg.evaluate(measure, "how")
    tall = pg.locator(".rc-how").bounding_box()["height"]
    assert len(h) <= 30 and hwords <= 120 and tall <= 270, (len(h), hwords, tall, h)        # (SWP-4: written and becomes, a line each)
    # SWP-5: the run bar is counted apart too: the plan read as a sentence, the four ends, run, try one, Advanced, More
    b, bwords, _big = pg.evaluate(measure, "bar")
    assert len(b) <= 16 and bwords <= 60, (b, bwords)
    assert pg.locator(".sw-run .btn.primary").count() == 1
    pg.locator(".rm-more").click()
    assert [x.strip() for x in pg.locator(".menu.ctx button").all_inner_texts()] == ["Start over…"]
    pg.keyboard.press("Escape")
    for line, there, away in [("Advanced:", ".su-where", None), ("Advanced:", ".rc-write", None), ("Advanced:", ".su-where", ".rn-adv .rm-close"),
                              ("Rounds so far", ".lp-rounds", ".nr-tabbar [data-tab=next]"), ("Map and suggested", ".sw-next, .nx-round1", ".nr-tabbar [data-tab=next]"), ("The runs of round 1", ".nr-merge", ".nr-tabbar [data-tab=next]"),
                              ("Show each run", ".rt-table tr[data-n]", None)]:
        _more(pg, line)
        pg.wait_for_selector(f".sw-run {there}")
        if away:
            pg.locator(away).click()
    _more(pg, "Add a run")
    pg.wait_for_selector(".rt-said[data-added='1']")
    pg.keyboard.press("Escape")
    assert pg.locator(".su-command").is_visible() and pg.locator(".su-results-dir").is_visible()
    pg.wait_for_selector(".su-cmd, .su-cmd-none")                                # (the run just added has no values yet: it says so)
    pg.locator(".rn-program .su-program").focus()
    assert pg.locator(".rn-program .fh-open").is_visible()
    _run_tab(pg, "runs")


def test_a_round_that_is_not_whole(pg):
    """Rule V: the failed runs in one line - every one at one value: leave it out (one Undo), or run them again - and no star
    before they are back; a scenario value added later is completed in the next round, by a ticked line of its own."""
    import os
    st = "window.__svStudy.state()"
    _to_sweeps(pg)
    pg.locator(".sw-cases-open").click()
    pg.locator(".sw-case-pick[data-case=bin_xml]").click()
    pg.wait_for_selector(".rc-run[data-runs='8']:enabled")
    prog = os.path.join(os.path.dirname(pg.evaluate(f"{st}.path")), "bin", "program.py")
    with open(prog, encoding="utf-8") as f:
        good = f.read()
    at = good.index("\nimport ") + 1
    with open(prog, "w", encoding="utf-8") as f:
        f.write(good[:at] + "import sys\nif sys.argv[sys.argv.index('azimuth') + 1] == '140':\n    sys.exit('azimuth out of range')\n" + good[at:])
    ended = f"k => {st}.loopProgress?.points.length === k && !{st}.loopProgress.running"

    def back(k):
        pg.wait_for_function(ended, arg=k, timeout=90000)
        pg.wait_for_selector(".sw-flow[data-flow=results]", timeout=60000)
        pg.locator(".sw-step-btn[data-flow=next]").click()
    pg.locator(".rc-run").click()
    back(1)
    line = pg.locator(".rx-failed[data-n='2']")
    line.wait_for()
    assert "azimuth" in line.inner_text() and "140" in line.inner_text() and "out of range" in line.inner_text()
    assert pg.locator(".rx-star").count() == 0 and "miss_m" in pg.locator(".lp-best").inner_text()        # its own results, not a score
    assert pg.locator(".su-program").input_value() == "bin/program.py"
    pg.locator(".rx-leave-value").click()
    line.wait_for(state="detached")
    assert "140" not in pg.evaluate(f"{st}.study.search.params.azimuth.text").split(", ")
    pg.evaluate("document.activeElement?.blur()")
    pg.keyboard.press("Control+z")                                               # the value and the choice: one Undo
    line.wait_for()
    assert pg.evaluate(f"[{st}.study.search.params.azimuth.text, {st}.study.gone_on_without ?? null]") == ["0:10:180", None]
    pg.locator(".rx-leave-value").click()
    line.wait_for(state="detached")
    # another study is opened, and this one is taken back: what was left out is left out still, on Run as in Results
    from test_sweep_cases import _open_case
    _open_case(pg, "one_at_a_time", again=True)
    pg.wait_for_selector(".sw-back-to")
    pg.locator(".sw-back-to").first.click()
    pg.wait_for_function(f"{st}.study?.search?.params?.azimuth && {st}.loopProgress?.points.length === 1")
    pg.locator(".sw-step-btn[data-flow=next]").click()
    pg.wait_for_selector(".rx-star")
    pg.wait_for_timeout(1500)
    assert pg.evaluate(f"{st}.study.gone_on_without") == [1] and pg.locator(".rx-missing").count() == 0
    pg.evaluate("window.__svStudy.edit((s) => { const { gone_on_without: _g, ...x } = s; return { ...x, search: { ...x.search, params: { ...x.search.params, azimuth: { text: '0:10:180' } } } }; })")
    line.wait_for()
    with open(prog, "w", encoding="utf-8") as f:
        f.write(good)
    pg.locator(".rx-again").click()
    back(2)
    pg.wait_for_selector(".rx-star")                                             # they came back: nothing is missing
    assert pg.locator(".rx-missing").count() == 0
    pg.evaluate("window.__svStudy.edit(s => ({ ...s, start: { ...s.start, scenarios: { T1: { wind: [0, 5, 10] } } } }))")
    pg.wait_for_selector(".rt-complete[data-n='3'] input:checked")
    pg.wait_for_selector(".rc-run[data-runs='15']")
    pg.locator(".rt-complete input").uncheck()
    pg.wait_for_selector(".rc-run[data-runs='12']")
    pg.locator(".rt-complete input").check()
    pg.wait_for_selector(".rc-run[data-runs='15']:enabled")


def test_look_closer_around_the_best(pg):
    """W4: Results' *Look closer around ★ (N runs)* opens Run on N runs, each ★ with one input moved; an input unticked stays as
    it is, and with none ticked it says so instead of running something else."""
    st = "window.__svStudy.state()"
    _to_sweeps(pg)
    pg.locator(".sw-cases-open").click()
    pg.locator(".sw-case-pick[data-case=bin_xml]").click()
    pg.locator(".rc-run[data-runs='8']:enabled").click()
    pg.wait_for_function(f"{st}.loopProgress?.points.length === 1 && !{st}.loopProgress.running", timeout=90000)
    closer = pg.locator(".sw-flow[data-flow=results] [data-act=closer]")
    closer.wait_for(timeout=60000)
    said = closer.inner_text()
    closer.click()
    pg.wait_for_selector(".rn-around [data-col=azimuth]")
    pg.wait_for_selector(".rc-run[data-runs][aria-disabled=false]")
    n = pg.locator(".rc-run").get_attribute("data-runs")
    assert f"({n} runs)" in said and "around ★" in pg.locator(".rn-why").inner_text()
    best = pg.evaluate(f"{st}.loopProgress.best.values")
    rows = pg.locator(".rt-table tbody tr")
    for k in range(rows.count()):                                                # one input moved, the other as in ★
        got = [float(rows.nth(k).locator(f"td[data-col={c}] input").input_value()) for c in ("azimuth", "distance")]
        assert sum(a == best[c] for a, c in zip(got, ("azimuth", "distance"))) == 1, (got, best)
    # all that are left: a line of its own in the list, and one press beside the answer
    left = pg.locator(".rn-run-all").get_attribute("data-runs")
    assert int(left) == 418 - 8
    pg.locator(".lp-strategy").select_option("left")
    pg.wait_for_selector(f".rc-run[data-runs='{left}']")
    assert "combinations that are left" in pg.locator(".rn-why").inner_text() and pg.locator(".rn-run-all").count() == 0
    pg.locator(".lp-strategy").select_option("around")
    pg.wait_for_selector(f".rc-run[data-runs='{n}']")
    pg.locator(".rn-around [data-col=azimuth] input").uncheck()
    pg.wait_for_function("n => +document.querySelector('.rc-run').dataset.runs < n", arg=int(n))
    pg.locator(".rn-around [data-col=distance] input").uncheck()
    pg.locator(".rt-exhausted", has_text="Every input is unticked").wait_for()
    assert pg.locator(".rc-run").count() == 0                                       # nothing to run: no button for it
    assert pg.evaluate(f"{st}.study.next.around") == {"of": "best", "not": ["azimuth", "distance"]}


def test_the_number_on_a_button_is_what_runs(pg):
    """G10: a run unticked, then each way to run - the button, *Run all*, *Look closer*, *Run all that are left*: as many runs are
    sent as it says, the unticked too where it says all."""
    import re
    st = "window.__svStudy.state()"
    _to_sweeps(pg)
    pg.locator(".sw-cases-open").click()
    pg.locator(".sw-case-pick[data-case=bin_xml]").click()
    pg.wait_for_selector(".rc-run[data-runs='8']:enabled")
    pg.evaluate("""window.__svStudy.edit(s => ({ ...s, start: { ...s.start, pick: { how: 'first', n: 3 } }, search: { ...s.search,
        params: { ...s.search.params, azimuth: { text: '20, 40, 60, 80' }, distance: { text: '1000, 1500, 2000' } } } }))""")
    sent = f"{st}.study.history.map(h => h.proposals.length)"

    def untick():
        pg.locator(".rt-table tbody .rt-tick input").first.uncheck()
        pg.wait_for_selector(".rt-said[data-off='2']")

    def press(sel, k):
        """The number said on it, pressed: the runs of round k that were sent."""
        b = pg.locator(sel)
        words = b.get_attribute("aria-label") if "rc-run" in sel else b.inner_text()          # (the round button's words are its label)
        n = int(re.search(r"([0-9,]+) runs", words).group(1).replace(",", ""))
        b.click()
        if pg.locator(".dialog.small", has_text="Save").count():
            pg.locator(".dialog.small .btn.primary").click()
        pg.wait_for_function(f"k => {st}.loopProgress?.points.length === k && !{st}.loopProgress.running && {st}.study.history.length === k", arg=k, timeout=90000)
        assert pg.evaluate(sent)[k - 1] == n, (sel, n, pg.evaluate(sent))
        pg.wait_for_selector(".sw-flow[data-flow=results]", timeout=60000)
        return n
    pg.wait_for_selector(".rc-run[data-runs='6']:enabled")
    untick()
    assert press(".rc-run", 1) == 4                                              # the button: without the unticked
    closer = pg.locator("[data-act=closer]")
    closer.wait_for()
    said = int(re.search(r"([0-9]+) runs", closer.inner_text()).group(1))
    closer.click()
    pg.wait_for_selector(f".rc-run[data-runs='{said}']:enabled")
    untick()                                                                     # a tick of this list ...
    pg.locator(".sw-step-btn[data-flow=results]").click()
    closer.click()
    pg.wait_for_selector(f".rc-run[data-runs='{said}']:enabled")                 # ... is not taken along when it is asked for again
    assert press(".rc-run", 2) == said
    pg.locator(".sw-step-btn[data-flow=next]").click()
    pg.locator(".lp-strategy").select_option("pool")
    pg.wait_for_function("document.querySelector('.rn-why')?.innerText.startsWith('The next')")
    untick()
    assert press(".rn-run-all", 3) > 6                                           # all that are left, the unticked too


def test_run_all_is_all_the_unticked_too(pg):
    """G10 as it was found: round 1 is all there is, one combination unticked - *Run all* runs all of it, and says so."""
    st = "window.__svStudy.state()"
    _to_sweeps(pg)
    pg.locator(".sw-cases-open").click()
    pg.locator(".sw-case-pick[data-case=bin_xml]").click()
    pg.wait_for_selector(".rc-run[data-runs='8']:enabled")
    pg.evaluate("""window.__svStudy.edit(s => ({ ...s, start: { ...s.start, pick: { how: 'all' } }, search: { ...s.search,
        params: { ...s.search.params, azimuth: { text: '20, 40' }, distance: { text: '1000, 1500' } } } }))""")
    pg.wait_for_selector(".rc-run[data-runs='8']:enabled")
    pg.wait_for_function("document.querySelectorAll('.rt-table tbody tr').length === 4 && document.querySelector('.rn-why').innerText.startsWith('All 4')")
    assert pg.locator(".rn-run-all").count() == 0                                # the button is all of it
    pg.locator(".rt-table tbody .rt-tick input").first.uncheck()
    pg.wait_for_selector(".rc-run[data-runs='6']")
    assert "Run all: 8 runs, the unticked too" in pg.locator(".rn-run-all").inner_text()
    pg.locator(".rn-run-all").click()
    if pg.locator(".dialog.small", has_text="Save").count():
        pg.locator(".dialog.small .btn.primary").click()
    pg.wait_for_function(f"{st}.loopProgress?.points.length === 1 && !{st}.loopProgress.running", timeout=90000)
    pg.wait_for_function(f"{st}.study.history?.[0]?.proposals.length === 8")


def test_a_round_not_counted_is_not_run_again_in_silence(pg):
    """K7: round 2 taken out of the calculation - all that are left are listed with its combinations: said, unticked, apart from
    the number on the button; ticked, one is sent; *Count it* counts the round again."""
    st = "window.__svStudy.state()"
    _to_sweeps(pg)
    pg.locator(".sw-cases-open").click()
    pg.locator(".sw-case-pick[data-case=bin_xml]").click()
    pg.wait_for_selector(".rc-run[data-runs='8']:enabled")
    for k in (1, 2):
        pg.locator(".rc-run[data-runs][aria-disabled=false]").click()
        if pg.locator(".dialog.small", has_text="Save").count():
            pg.locator(".dialog.small .btn.primary").click()
        pg.wait_for_function(f"k => {st}.loopProgress?.points.length === k && !{st}.loopProgress.running", arg=k, timeout=90000)
        pg.wait_for_selector(".sw-flow[data-flow=results]", timeout=60000)
        pg.locator(".sw-step-btn[data-flow=next]").click()
    pg.evaluate("window.__svStudy.edit(s => ({ ...s, not_counted: [2] }))")
    # all that are left: the new ones, and those of round 2 said apart from the number on the button
    pg.locator(".lp-strategy").select_option("left")
    pg.wait_for_selector(".rc-run[data-runs][aria-disabled=false]")
    pg.wait_for_function("+document.querySelector('.rc-run').dataset.runs > 100")
    held = pg.locator(".rn-held")
    held.wait_for()
    assert int(held.get_attribute("data-n")) > 0 and "of round 2, which is not counted" in held.inner_text()
    n, runs = int(held.get_attribute("data-n")), int(pg.locator(".rc-run").get_attribute("data-runs"))
    row = pg.locator(".rt-table tbody tr", has=pg.locator(".rt-count-it")).first
    row.scroll_into_view_if_needed()
    assert not row.locator(".rt-tick input").is_checked()
    row.locator(".rt-tick input").check()                                        # possible to run again: one tick
    pg.wait_for_selector(f".rc-run[data-runs='{runs + 2}']")
    pg.wait_for_function("n => +document.querySelector('.rn-held').dataset.n === n", arg=n - 2)
    pg.locator(".rt-count-it").first.click()
    held.wait_for(state="detached")
    assert pg.evaluate(f"{st}.study.not_counted ?? null") is None and pg.locator(".rt-count-it").count() == 0


def test_an_empty_study_shows_no_error_and_the_command_can_come_first(pg):
    _new_study(pg)
    pg.locator(".sw-start-nothing").click()
    _flow(pg, "next")
    pg.wait_for_selector(".sw-run .rc-next[data-missing~=command]")
    assert pg.locator(".rc-how .sw-error").count() == 0                           # nothing is red before a word is typed
    assert pg.locator(".su-results-where [data-results=program]").is_disabled()   # no program folder yet
    pg.wait_for_selector(".su-cmds .su-sample")                                  # never an empty place: an example's run 1
    _command(pg, "Program.exe {{azimuth}}")
    pg.wait_for_function("!document.querySelector('.sw-run .rc-next').dataset.missing.includes('command')")
    assert "the command" not in " ".join(pg.locator(".rb-why").all_inner_texts())
    assert pg.locator(".su-program").input_value() == "Program.exe" and pg.evaluate(CMD) == "{{azimuth}}"
