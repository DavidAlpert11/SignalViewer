# Reports - how they work, what was decided, what is open

The report is a document the user writes (RE1, 1.31.0) with ready-made parts the app writes for them (RE2, 1.32.0).
User docs: `docs/reports.md`. The full plans as first written are in git: `git show 4f514f27:docs/dev/REPORT_EDITOR.md`
(RE1) and `git show 4f514f27:docs/dev/REPORT_AUTO.md` (RE2, with the study of what existed and the 10 questions).

## How it works (read this before changing a report)

1. **The text** (`ws.report.doc.text`, Markdown) is the one source - saved in the session, in a template (`report`),
   in the user's report templates (prefs `sv.reportTemplates`) and parts (`sv.reportMyParts`). Pictures pasted into
   it are kept in `ws.report.assets` and written `![name](asset:<id>)`.
2. **The app resolves** what only it knows (`frontend/src/reportDoc.ts prepareDoc`): each `[[…]]` / `{…}` becomes a
   marker ⟦n⟧ and `items[n]` - `[[tab.plot]]` plot specs (`plotSpec.ts`, the one rule for every page),
   `[[plot A, B]]` plots from names, `{ max(Roll) }` a formula with signal ids (`formulaRefs.resolveFormula`),
   `[[notes]]`-like specials, and **parts** `[[tracking | tol 2]]` -> `{kind: "part", part, arg, opts, runs, mapBase}`.
3. **The server** (`backend/app/reportdoc.py resolve`): pictures `asset:` -> data URLs; **parts expanded first**
   (`app/reportparts.py expand_all`: each part writes Markdown + plot items in place of its marker; `[[summary]]`
   after the others from their highlights, `[[toc]]` last from the headings); then the CommonMark subset is parsed,
   values computed on every sample (`svcore/docfields.py`), plots' data made (`report.plot_data`; a part's computed
   series through `WithExtra`, nothing added to the Store); then **one of three emitters** - the live page
   (`build_doc_html`, also the preview), PDF (matplotlib, flowing pages), Word (python-docx).
4. **The parts' numbers** are pure functions in `backend/svcore/reportparts.py` (pairs - the Python twin of
   `desired.ts`, shared cases `backend/tests/data/setpoint_cases.json`; tracking with steps; difference / region;
   timeline; path facts) and existing modules (`objcompare`, `overview`, `quality`, `firstchange.lag`, `ops`).
5. **The library** beside the text: `/api/report/parts` (`scan`) -> `frontend/src/reportReady.ts` (categories,
   ready reports, the user's templates and parts) -> `components/ReportParts.tsx`. Paste / pictures:
   `reportPaste.ts`. The demo: `examples/report_demo` (`svcore/example_data/make_report_demo.py`), Help -> Examples.

**Adding a part:** see the `sv-report-part` skill (`.claude/skills/sv-report-part/SKILL.md`).

## Speed (RG11, owner 2026-12-16: "the reports must not slow the app")

- A report works in a lane of its own (`app/common.py heavy(..., lane="report")`, one at a time): the preview, the
  library's scan, the LaTeX preview, the Confluence page. It never holds a slot a plot's FFT, statistics, histogram or
  new signal waits for (`heavy`'s *plots* lane, 2-4); a saved report is a job (`/api/jobs` kind `report`). Test
  `tests/test_concurrency.py::test_a_report_never_holds_a_plots_slot`.
- `python tools/report_speed.py` times every part of each example's ready report (the slowest first) and the whole
  document; `--responsive` times `/api/data` (the plots' request) before and while the three flights' report is made.
- Measured 2026-12-16 (warm; this container): a document 0.6 - 3.6 s; the slowest part is the first `[[chain …]]` of
  a recording (it runs the chain once for the document, `doc_chain`). `/api/data` (8 signals) 5 ms before, 20 ms
  (median) while the three-flight report was made; the longest wait 0.2 s - one garbage collection inside matplotlib
  (the 3D scene's fallback picture); the first report of a process also reads the map's ground data once (0.3 s).

| Example | Open | Scan | Document | Parts | Plots + page | Size | Slowest part |
|---|---|---|---|---|---|---|---|
| gnc_split (one flight, 5 files joined) | 0.0 s | 0.0 s | 3.1 s | 0.3 s | 2.8 s | 2.6 MB | `[[chain strip]]` 0.29 s |
| gnc_split (three flights) | 0.1 s | 0.0 s | 3.6 s | 1.7 s | 1.9 s | 8.4 MB | `[[chain strip \| of faults]]` 0.97 s |
| gnc_end_to_end | 0.0 s | 0.0 s | 1.2 s | 0.7 s | 0.5 s | 3.9 MB | `[[chain strip]]` 0.53 s |
| ardupilot (automatic report) | 0.0 s | 0.0 s | 0.6 s | 0.3 s | 0.3 s | 1.4 MB | `[[chain table \| recorded]]` 0.15 s |
| serial_link (automatic report) | 0.0 s | 0.6 s | 0.8 s | 0.1 s | 0.7 s | 0.5 MB | `[[messages]]` 0.09 s |
| report_demo (automatic report) | 0.1 s | 0.0 s | 1.1 s | 0.5 s | 0.5 s | 2.3 MB | `[[chain table \| recorded]]` 0.28 s |

## RE1 decisions (2026-11-18)

| # | Question | Decided | Why |
|---|---|---|---|
| 1 | Where | A screen of the Recordings area: the rail's *Report* shows it in place of the plots | the report belongs to the session |
| 2 | One or several documents | One per session (`ws.report.doc`) | simple; several can come later as a list |
| 3 | The old panel | Removed; an old report opens as the document its form made (`reportDoc.defaultDocText`) | one way to make a report |
| 4 | Math | matplotlib mathtext (SVG in the page, PNG in Word, native in PDF) | no dependency, the same everywhere |
| 5 | Editor | A plain textarea + toolbar + Insert list + suggestions strip (no CodeMirror) | no dependency; enough for Markdown |
| 6 | Markdown parser | Our own CommonMark subset (`app/reportdoc.py`, ~250 lines, tested) | no dependency |
| 7 | A closed file | A red ⚠ with the reason (no stale value kept) | never a wrong number |
| 8 | Order | Templates / CLI batch with the written text: next round (RE1.3) | the editor first |
| 9 | Sweeps | Later (RE1.6) | |
| 10 | PDF | matplotlib, now flowing (headings, lists, tables, math, plots); Hebrew fixed (libraqm) | no dependency |

## RE2 decisions (2026-11-19)

| # | Question | Decided | Why |
|---|---|---|---|
| 1 | Source of truth | Markdown stays; a part is a `[[name args \| options]]` line in it | old sessions open; diffs; one parser for the three outputs |
| 2 | Editor | The plain textarea stays this round; the block editor (§2.2 B) is RE2.6, later | the owner's ask was the parts library - built first |
| 3 | Where parts are made | The server writes each part as ordinary Markdown + plot items **in place of its marker before parsing** (`app/reportparts.py expand_all`) | the page, PDF and Word draw it with the code that draws everything; *Expand to text* later is the same Markdown |
| 4 | The library | The Report screen's *Insert* list starts with **Ready reports** (auto / control / navigation / compare, offered when they fit), the user's own report templates, then **Ready-made parts by category** (commanded vs actual · navigation, reference guessed + a select · the scenario · comparing files, baseline guessed + a select · what to look at) - built from `/api/report/parts` (scan) | the owner: "click a template on the side and it is added; sub-templates by category" |
| 5 | A ready report on a written report | Replaces a report nobody wrote yet; else goes in at the caret without its title | no dialog, nothing lost (Undo) |
| 6 | Pictures | In the session (`ws.report.assets`, downscaled to 2000 px, 5 MB each / 20 MB all), `![name](asset:<id>)`; a template carries the ones its text uses; PDF now draws pictures | one file travels |
| 7 | Paste | HTML (Word / web) and TSV (Excel) -> Markdown tables in the browser, merged cells repeated; Ctrl+Shift+V plain | no dependency |
| 8 | The comparison measure | RMS(d) / S, S = the baseline's 1st-99th percentile span; **overall** and **in its region** (the largest RMS in 1 % slices); region above 1/4 of the peak; first divergence = |d|/S above max(2 %, 5 x its median) for 0.2 % of the samples; levels same < 2 % < small < 10 % < large (by the larger of the two) | the owner's "mostly the same, a central region different" must stand out |
| 9 | Baseline / reference guess | Baseline: the file named ref / baseline / golden / nominal..., else the first; reference: truth, else receiver, else navigation; with several files and no `ref`, each file against its own | what an engineer would pick; always shown and changeable |
| 10 | My report templates | The app's settings (`sv.reportTemplates`), any session; a session template (library *Save*) also carries `report` (optional field) and brings it to a session with no report | the user's, not one session's |
| 11 | CLI batch with the written report (RE1.3's rest) | Not this round - the name resolver of `{{ }}` and `[[tab.plot]]` is in the browser; the parts themselves are server-side already | next |
| 12 | Demo | `examples/report_demo` (generic names, deterministic; `tools/make_report_demo.py`) | shows every part, not a flight log |

Later (round 2, 2026-11-19, owner): the trajectory as a map (`mode: geo`, `app/mapimage.py`); a second value axis
titled with its lines' names, the right one in its colour (viewer.js, `report.draw_axes`); `[[toc]]`; My parts;
navigation errors one plot per axis, every object of every file a line, the noisiest underneath; `[[overview]]` - a
review of any recording (signals, rate, quality, statistics, plots), first in the automatic report.

## RE3 decisions (2026-11-21, owner: "full LaTeX like Overleaf, everything offline")

| # | Question | Decided | Why |
|---|---|---|---|
| 1 | Where TeX comes from | The computer's own (TeX Live / MiKTeX / MacTeX), found on the PATH, the installers' folders, `SV_TEX`, `texDir` (svcore/latex.py) | a TeX in the app would be hundreds of MB; tectonic fetches packages from the internet |
| 2 | Source of truth | Still `ws.report.doc.text`; LaTeX when its first line (not a comment) is `\documentclass` | nothing new saved; old sessions open; one Undo |
| 3 | The app's references in LaTeX | The same `[[…]]` / `{{…}}` (prepareDoc), written by the server as LaTeX (`reportlatex._latex_doc`): values as text, plots as figures (vector PDF), parts' Markdown parsed and written as LaTeX | one resolver for both; parts written once |
| 4 | `{{` in LaTeX | A value's `{{` is the last pair of a brace run (`\textbf{{{ max(Roll) }}}`) | LaTeX's own `{{` stay LaTeX |
| 5 | Preview | Markdown: the page (a formula mathtext cannot read, a ```latex block: TeX's picture - dvisvgm SVG, else pdftoppm / Ghostscript PNG). LaTeX: the PDF (latexmk, else the engine twice), served by a token; errors at the user's line (a line map; *File ended* found by the runaway's words) | Overleaf's way |
| 6 | Engine | XeLaTeX > LuaLaTeX > pdfLaTeX (English only); Hebrew by polyglossia + the first Hebrew font found; `latexmkrc` in the project | Unicode and system fonts; Overleaf honours latexmkrc |
| 7 | Packages | Only what basic TeX Live / MiKTeX carry; the app's needs loaded when the user's preamble has not (`NEEDS`, on the `\begin{document}` line so the lines stay) | offline: nothing to fetch |
| 8 | Exports | *PDF (LaTeX)* (typeset here) and *LaTeX (.zip)* (Overleaf) beside HTML / PDF / Word; a LaTeX report keeps only those two | a LaTeX report is a PDF document |

## The examples' reports at the bar (RP 7, 2026-12-10)

Each example's report is written by its generator (`backend/svcore/example_data/make_*.py`, en + he; regenerate
with `python tools/make_<name>.py`, never edit the `.md` by hand). The rule: the first screen answers - a
**question** (the goal in one sentence; the lecture: *what you will learn*) and **the answer** (the verdict and what
to do), before the first `##`, which the HTML folds (RP 2); no `[[toc]]` on top (it only repeated the folded
headings); the Conclusion stays last, for reading in full. Before RP 7 ten of the 13 opened with `[[toc]]` and all
13 put their answer in the last section, folded: the first screen answered in none. Test:
`backend/tests/test_example_reports_answer.py`.

| Example (report) | Goal | Reader | Take-away (the answer on the first screen) |
|---|---|---|---|
| ardupilot (`flight_report`) | was the flight sound? | the pilot / the field engineer | sound; inspect the propellers - one vibration burst mid-mission |
| ballistics (`lecture_report`) | check a model against a firing (lecture) | students | right as a program, incomplete as a prediction: the miss in range without / with the met message |
| bench (`pump_run_08_report`) | does run 08 meet its requirements? | the test engineer | fail: flow and motor temperature late in the hold; inspect the impeller and inlet |
| bridge_inspection | does the plan that passed in simulation hold in the field? | the mission planner | no: fewer points, too close - the navigation without GPS and the response worse than the model |
| can_bus (`vehicle_report`) | what does the bus say about the drive? | the vehicle engineer | the front-left wheel-speed sensor dropped out at 95 s, the ABS off after it |
| engine_dyno | where is the least fuel, what makes it vibrate? | the powertrain engineer | the map's island; the hump is the mount; a bearing defect |
| gnc_end_to_end (`mission_run_report`) | is the whole chain valid on this run? | the GNC engineer | not as it is: five faults named; the strip gives each stage |
| gps_nmea (`city_drive_report`) | can the position be trusted under a bridge? | the navigation engineer | under it yes (it says so), just after it no (30 m off for seconds) |
| investigate | why is the roll lost in the gusts, does the fix hold? | the engineer chasing the fault | motor 3 saturates with 2.4 kg; larger propellers hold |
| report_demo (`mission_report`) | does the mission meet its requirements, calm and gusty? | the test lead | reference: all but the bank angle; gust: the roll, the navigation drift, the bank limit |
| serial_link (`link_report`) | what was on the lines, how did the days differ? | the integration engineer | every frame counted; day 1 a 1.5 s RX dropout, day 2 five late replies |
| sim_vs_flight | does the model fly like the vehicle? | the modelling engineer | pitch yes; roll less damped and 25 ms late |
| simulation (`servo_step_report`) | do two simulations meet their requirements? | the control engineer | each fails one: the servo's overshoot, the tank's 1 °C band |

## Closed (2026-11-30, the completion round)

None of the items below is open: each was closed with its reason in ROADMAP (RE1.3-RE1.6, RE2.6, RE2.7) and TASKS
(RE3 next). Kept as the record.

- RE3: a LaTeX editor with syntax colours (no dependency so far); SyncTeX (click in the PDF -> the line); the CLI making
  the LaTeX report.

- The command line makes the written report (`cli.py report --template`): the `{ }` / `[[tab.plot]]` resolver is
  in the browser only - port it to Python (as L12 ported objectDetect, with shared cases).
- RE2.6 a block editor (per-paragraph RTL while typing, a table grid, cards, drag, outline).
- RE2.7 *Expand to text* (a part -> its Markdown, editable); report checks before export; figure / table numbering;
  Copy for Confluence of the whole document; Markdown + images export; Sweeps results as parts / fields.
- One written report per session.
