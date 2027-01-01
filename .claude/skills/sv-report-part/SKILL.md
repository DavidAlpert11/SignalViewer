---
name: sv-report-part
description: Add or change a ready-made part of Signal Viewer's report ([[tracking]], [[navigation]], [[states]], [[trajectory]], [[moments]], [[differences]], [[overview]], [[summary]], [[toc]]) - where its numbers, its Markdown, its library entry, its strings, tests and docs go. Use for any work on the report's automatic parts or ready reports.
---

# A ready-made report part

How the report works end to end: `docs/dev/REPORTS.md` ("How it works") - read it first. A part is written in the
text as `[[name arg | opt, opt]]`; the server writes its Markdown in place of the marker **before** the document is
parsed, so the page, the PDF and Word draw it with no new emitter code.

`[[health]]` (1.50, the automatic check) says the Checks panel's sentences (`h_<code>_<level>`,
`frontend/src/i18n/flightlog.ts`) on the server: `python tools/report_words.py` copies them (and the automatic report's
headings) into `backend/app/report_words.py`; a test fails when the copy is stale - run the tool after changing one.

A part that judges by a threshold takes it from `app/thresholds.py` (`for_run(store, rid)`: the defaults, the user's
Settings ▸ Events found by themselves, the recording's thresholds file - `svcore/thresholds.py`), never from a constant,
and says `thresholds.words(res, lang)` under its first line (nothing when all are the defaults). A new threshold: its
default in the module that uses it (`chain.DEFAULTS`, `health.DEFAULTS`, `autocheck.DEFAULTS`), its unit in
`svcore/thresholds.py` UNITS, its row in `frontend/src/autoSettings.ts` (AUTO_DEFAULTS, AUTO_ROWS), `setAuto_<k>` +
`setAuto_<k>Hint` in `i18n/app.ts` and `i18n/he/app.ts`, then `python tools/report_words.py` (`tests/test_thresholds.py` keeps
the four equal).

The ready reports have ONE builder, the server's (TM0): `backend/app/autoreport.py ready_text` - the page asks it
(`/api/report/ready`), the command line's `report --auto` / `--runs` calls it (`auto_text`); a ready report that should
include a new part is changed there only (`tests/test_autoreport.py`). The command line makes reports without the page:
`prepare` resolves `[[part]]`, `[[plot A, B]]` and `{{ values }}`. A new part works there by itself.

**The catalogue and the automatic report's order (RP-1, owner 2026-12-22: "more relevant, keeping only what is needed").**
- Ready reports offered (`ready_list`): `auto` (always; not beside `sweeps` when no recording is open), `chain` (a
  recording with the chain), `compare` (exactly two files), `lab` (a checks file beside a recording), `sweeps` (tables
  open). `runs` and `combined` are out of the list and still build (`READY_IDS`; `--runs`, a saved choice).
- `auto` answers first (a manager had thirty seconds, 2026-12-25): `[[bottomline]]` (small: *Automatic - not reviewed* and what it is; the verdict or
  *No limit was given*; three sentences at most from `app/departures.py`; the target; what was not checked) -> the scene -> results -> `[[gaps]]`
  (every departure, a row each, `{#dep-1-2}` the row's anchor) -> `[[moments | run, quiet]]` -> `[[tracking]]` -> Notes / Conclusion -> **`## Reference`**,
  one fold with `###` sections: the chain's table, `[[health]]`, navigation, scenario, statistics, coverage, how to reproduce, how it was checked.
- **`app/departures.py` is the one list of what went wrong, in one order** (`app/tiers.py`: aims, navigation, tracking, limits and
  sensors; inside a tier the peak over the signal's own usual outside the event - never the length of the recording). The opening, the table, the scene's marks, `run_line.line` and the line over the app's map (`answer.front`) read it: a new finder adds an
  item there, never a sentence of its own. `tests/test_departures.py` and `tests/test_departure_order.py` measure it, `tests/test_report_one_number.py` walks a built report: one
  quantity, one number.
- Several recordings: `app/report_kinds.kinds` says which are runs of one kind (the Join question's test; no second rule). Of different kinds, `auto`
  is `_apart_text`: `[[bottomline]]` a line per recording (`_each`), then each one's own report as a section (`_of_some`: every part `| of NAME`).
  A sentence in a report of several names its recording; a count or a size is the list's. `tests/test_report_owners.py` walks reports for it
  (`SV_MORE=FOLDER`: random sets of a folder). A name in `| of` is `autoreport.part_name`'s (a comma would end the option).
- A time is written with `secs()` (a clock's time becomes 09:31:29.5 by itself; `svcore/time_axis.say_moment`).
- A section is written only when it applies - decide it in `ready_text` from `scan` / `choice`, or give the part a
  `quiet` option when only the data can tell (a quiet part that writes nothing takes its heading with it):
  Results / Coverage with criteria (`scan["checks"] or choice["profile"]`); `[[quality | quiet]]`; `[[profile]]` when
  guessed or chosen; Navigation with two objects in ONE recording (`two_in_one`); `[[campaign cpk]]` from `CPK_FROM`
  (30) runs; `[[verdicts | observations]]` under Observations when nothing is declared; `[[moments | flags, quiet]]`.
- From `CAMPAIGN_FROM` (3) files `auto` IS the several-runs report (`runs` gives the same text): nothing per file - no
  `[[states]]`, `[[overview]]`, `[[moments]]`, `[[tracking]]`, `[[chain table]]`; the observations in one table
  (`[[health | quiet, table]]`), the tracks on one map (`[[trajectory | map]]`). A new per-file part goes into the
  one / two files branch only.
- The library (`partCategories`) lists ONE entry per part: an option (`| table`, `| tol 2`) or a rarely used part goes
  into the `?` help (`rdHelpMore`, `i18n/report.ts`), not into the list; a part that needs something (criteria,
  tolerances, three runs) is offered only then; a category with nothing found is named in the one *Not in these
  files* line. Every name and option ever listed must keep reading: add it to `OLD_INSERTS`
  (`reportReady.test.ts`) and `OLD` (`tests/test_report_rp1.py`) when you take an entry out of the list.
- The Report screen's own words are in `frontend/src/i18n/report.ts` + `i18n/he/report.ts` (the older `rd…` / `rp…`
  keys in `live.ts`); a word the server says too is listed in `tools/report_words.py`.

**The answer on the signal (LEAP C):** what a requirement marks on its line, and its words, are decided once in `backend/app/on_the_line.py`
(a new kind: its places as `seen` in the check, a function in `DRAWN`, both languages in `W`). The page places and paints it
(`frontend/src/answerPlaces.ts`, `answerPaint.ts`), the report's page runs the same two files (`node tools/make_report_answer.mjs` after a change to them),
the pictures of PDF and Word are `app/answer_plot.py`, held to the same places (`tests/data/answer_places.json`).

Several runs: `backend/app/reportparts_runs.py` (`[[runs]]`, `why()` shared with `[[sweep why COLUMN]]` and the CLI's
`why`), the ranking in `backend/svcore/apart.py`.

## Where each piece goes

1. **Numbers** - a pure function over arrays in `backend/svcore/reportparts.py` (or an existing svcore module:
   `objcompare`, `overview`, `quality`, `firstchange`, `ops.compute_signal_stats`). Every number on **all** the
   samples (CLAUDE.md: no point left out); return plain dicts.
2. **The part** - a function `def name(p: Part, rids, arg, o)` in `backend/app/reportparts.py`, registered in `RUN` (its words in `S` and options in `KNOWN`: `app/reportparts_base.py`)
   and `PARTS`, its options in `KNOWN`. Write with `p.say(markdown)`, `table(head, rows)`, `p.plot(title,
   [sig_line(id, label, k, ...)], rng=, caption=)` (a computed series: `p.series(label, t, y)`), `p.map(title,
   objects)`; findings for `[[summary]]` with `p.hl(level, score, text)` (fail / warn / info). Nothing found: one
   italic line, never an empty section. Bad option: `options()` raises `PartError` -> a red ⚠ listing `KNOWN`.
   Strings in `S["en"]` and `S["he"]` (both, same keys). With several files: one plot per quantity with every
   file's line, not a plot per file.
3. **The app** - the name in `PARTS` (`frontend/src/reportDoc.ts`); the library entry in
   `frontend/src/reportReady.ts partCategories` (and `autoreport.ready_text` if a ready report should include it); what the
   library needs to know in `scan()` (`app/reportparts.py`) and `ReportScan` (`api.ts`). Labels in
   `frontend/src/i18n/live.ts` and `i18n/he/live.ts` (`rp…`; new ones in `i18n/report.ts`). The `?` help text (`rdHelpText`, and `rdHelpMore` for what is typed, not listed) lists the parts (a Vitest in `reportDoc.test.ts` fails when one is missing).
4. **Tests** - `backend/tests/test_report_parts.py`: the numbers on a signal whose answer is known (and a needle);
   the demo end to end (`examples/report_demo`); a part that finds nothing. Vitest `src/reportReady.test.ts`,
   `src/reportDoc.test.ts`. e2e `tests/e2e/test_report_parts.py` when the library or the screen changes.
5. **Demo data** - if the part needs signals the demo lacks, extend `backend/svcore/example_data/make_report_demo.py`
   (deterministic), run `python tools/make_report_demo.py`, commit the CSVs (`test_example_data` compares).
6. **Docs** - `docs/reports.md` (the parts table), CHANGELOG, `docs/dev/REPORTS.md` if a decision was made;
   pictures `python tools/make_readme_media.py --only 48 49 50 51`.

Check with skill `sv-checks` (mypy is strict on Optional - narrow it).
