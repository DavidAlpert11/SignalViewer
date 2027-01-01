---
name: sv-checks
description: Run Signal Viewer's checks after a change - set up the cloud sandbox, quick_check, the e2e files that touch the change (a map from area to test files), the whole suite at the end of a round. Use after every task, before handing work over or merging.
---

# Checks after a change (Signal Viewer)

The rules are in `/CLAUDE.md` ("After every change"); this is the practical sequence.

## 1. Set up (a fresh cloud container)

```bash
grep -vi pywebview requirements.txt > /tmp/r.txt && pip install -q -r /tmp/r.txt -r requirements-dev.txt
cd frontend && npm ci --no-audit --no-fund && cd ..
export SV_CHROMIUM=/opt/pw-browsers/chromium        # Claude's cloud container: the Chromium that is there (never `playwright install` in it)
```
Another machine (Python 3.9 - 3.13, Node 22): the same two installs, then `python -m playwright install chromium`, and no SV_CHROMIUM.

A clean probe of the app: `HOME=<tmp> python run.py ...` (no autosave). A server started inside a tool call may die
when the call ends: `setsid nohup ... &`. Never `pkill -f <pattern>` in a command line that contains the pattern.

## 2. Always

```bash
python tools/quick_check.py --fast   # while writing: only the side that changed; names the test files it left out
python tools/quick_check.py          # a finished task: every static check, then core + what the change touches
python tools/quick_check.py --all    # the whole backend: before a merge of several changes, at the end of a round
```
In the background, read its log. `--ref HEAD~1`: what counts as the change (default: all since origin/main).

**The layers of the backend tests** (`tools/layers.py`; every run on all cores, `-n auto --dist worksteal`):

| Layer | What | When |
|---|---|---|
| core | the tests that add most lines per second, chosen by a measured run; a test that run did not know is in core | every change (`pytest --layer core`) |
| the area | the test files that know what changed (`python tools/arch.py tests` names them, the e2e files too) | every change (quick_check adds them) |
| all | every test | `quick_check.py --all`; on three systems by hand before a release (`nightly.yml`); a release (`build.yml`) |
| system | the tests that start real programs, the updates, the packages (inside all; some are in core) | a change to those (`pytest --layer system`) |

`tools/test_layers.json` (the layers, each file's seconds) and `tools/test_map.json` (which test knows which function) are made by one
recorded run at the end of a round, never by hand: `python tools/make_test_map.py --keep DIR` (all of the backend with coverage, about
twice a plain run; a run cut off goes on with the same DIR). `python tools/layers.py check` fails when a test file is one pytest never reads.
A test must pass beside any other and in any order: no fixed port, no file outside `tmp_path`, no state left in the app.

**On GitHub, by hand:** `gh workflow run os-check -f os=windows-latest -f tests="backend/tests/test_x.py"` (some tests on one system, minutes;
no tests: all, in four parts), `gh workflow run nightly --ref BRANCH` (everything), `gh workflow run build --ref BRANCH` (the packages too;
publishes nothing). The jobs live once, in `ui / checks / tests / e2e / site .yml`; the others call them.
**The whole check, Linux only** (at least once a session; 15 jobs): `gh workflow run ci --ref BRANCH -f full=true`.
**The tests measured anew:** `gh workflow run measure --ref BRANCH`; `gh run download RUN -n test-measure -D tools` (a cloud session: the log of the job *result* to a file, `python tools/layers.py from-log FILE`), read the diff (the core's lines must not drop), commit.

## 3. The e2e files that touch the change

While working, only these (owner, 2026-11-21: push first, then check, fix forward - skill `sv-flow`); the whole
suite once at the end of the round (§4).

Build the UI first (`cd frontend && npm run build`) and **do not edit `frontend/src` while e2e runs** - `run.py`
rebuilds on a changed source and the fixture times out (*Connection refused*). The guide's pages count too (`docs/GUIDE.md`,
`docs/updates.md`, `docs/naming.md`). To go on working meanwhile, run them in a worktree nobody edits (`git worktree add --detach ../sv-e2e`). One file per process:

```bash
for f in test_report_parts test_report_doc; do python -m pytest -q tests/e2e/$f.py; done
```

| Changed | Run (tests/e2e/) |
|---|---|
| Report screen, parts, reportdoc.py, report.py (report_office.py PDF / Word, report_clip.py Confluence) | test_report_parts, test_report_doc, test_live_report, test_findings_report, test_confluence_copy |
| LaTeX (reportlatex.py, svcore/latex.py, the built-in Tectonic) | backend test_report_latex (the built-in tests run after `python tools/get_tectonic.py` and `python tools/make_tex_bundle.py --check`); e2e test_report_doc -k latex |
| The HTML page's plots (report_assets/viewer.js) | e2e test_report_xy_zoom, test_report_doc, test_confluence_copy, test_live_report |
| Messages panel, structures, byte streams, links | backend test_bytestream test_protocol test_msginspect test_messages_library test_rawlink; e2e test_messages |
| Templates, profiles | test_template_tabs, test_object_templates, test_templates_recent_badfiles |
| Examples, welcome, Help menu | test_welcome_cards, test_fresh_user |
| Sweeps | test_sweeps_*.py, test_needle, test_settings |
| Maps / 3D | test_globe3d, test_map_objects, test_needle |
| Plots, cursors, legend | test_features (-k), test_plot_*, test_cursor_labels, test_needle |
| What changed / Where they parted / Investigate | test_story_what_changed, test_story_where_parted, test_align_once, test_shift_screen, test_features -k investigate |
| Compare, tolerances, similar signals | test_story_compare, test_judge_a_run |
| Made signals (tree, menus, Make also for, steps, delete) | test_story_made, test_fx_quick_ops, test_link_set |
| Menus and lists that open and close | test_story_menus_close, test_plot_menus, test_span_menu |
| Anything that changes what is on screen by default | also the views that gain or lose room (CLAUDE.md, the T08 story) |

`grep -ln "<a selector or word you changed>" tests/e2e/*.py` finds the rest.

**Stories** (`tests/e2e/test_story_*.py`; how: the head of `stories.py`): a new check of these areas goes into its story, not into a new file. Working on one check: `SV_CHECK="part of its name" python -m
pytest -q tests/e2e/test_story_compare.py`. When a story replaces older files, they go only after the mutation check, which must end with *only the old tests 0* (10 - 20 minutes an area; three runs side by
side, nothing beside them; do not edit the tests meanwhile), and the commit lists them:
```bash
python tools/mutation_check.py --code src/components/WhereParted.tsx src/parted.ts --new test_story_where_parted --old test_where_parted test_parted_story --old-ref 14a9230 -n 40 --keep /tmp/mut
```

## 4. End of a round (before a version) - the whole suite, one file at a time (~35 min)

```bash
rm -rf /tmp/pytest-of-*
for f in tests/e2e/test_*.py; do echo "$(basename $f): $(python -m pytest -q "$f" 2>&1 | tail -1)"; done > /tmp/e2e_full.log
```
Or on GitHub, in eight parts beside each other: the nightly run (`gh workflow run nightly --ref BRANCH`). Its artifacts `e2e-times-*` hold what
each file took: download them into a folder and `python tools/layers.py times e2e FOLDER` makes the parts equal.

Run in the background. A file that fails under load is re-run alone before it is called a failure; say both in the
TASKS.md log.

## 5. Docs

```bash
pip install -q mkdocs==1.6.1 mkdocs-material==9.7.7 && mkdocs build --strict -d /tmp/site
```
