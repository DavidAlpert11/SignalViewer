---
name: signalviewer-report
description: Make reports for people with Signal Viewer - the automatic report of one or several recordings (what to look at, the verdict against requirements, the recording, the automatic check, phases, commanded vs actual, navigation, messages), the several-runs report, one per file from a template, a report written in Markdown with ready-made parts, plots and computed values, or the report (or a tab) of work saved in the app (.svsession); as HTML, PDF, Word or PowerPoint. Use when the user wants a report, a document or slides about recordings or test runs.
license: MIT
---

# Reports

Find the command as the `signalviewer` skill says. A report is for people; for your own answers use the numbers
(`stats`, `check --json`).

## Which report

| The user wants | Command |
|---|---|
| everything found, no setup | `signalviewer-cli report --auto FILES... --out report.html` (one report of all the files) |
| one report per file | `signalviewer-cli report --auto FOLDER --out reports/` (a folder as `--out`) |
| a simulation written one file per part | `signalviewer-cli report --auto sim_6dof.csv sim_nav.csv sim_ctrl.csv --out report.html` (files that are one recording - the same name stem, the same time span, different signals - are joined into one by themselves and the report reads them as one; `--group none` keeps each file alone) |
| what changed since the last report | `signalviewer-cli report --auto NEW_FILES... --against old_report.results.json --out report.html` (newly failing, fixed, still failing, moved - page 1 and a section; `against` in the new results file) |
| judged as a kind of vehicle | `signalviewer-cli report --auto FILES... --profile drone --out report.html` (aircraft, uav, drone, missile, ship, vehicle, generic, or a profile file's name with a `"base"`; without it the kind is only suggested and its limits are observations) |
| several runs - pass rate, worst run, intermittent checks, what sets some apart | `signalviewer-cli report --runs FILES... --out runs.pdf` (with three files or more `--auto` writes this same report; opens with the verdict and each check's pass rate across the runs; Cpk only from 30 runs, in the appendix) |
| two runs - what changed between them | `signalviewer-cli report --auto A B --out cmp.html` (opens with what fails only in B, only in A, in both, what moved most) |
| their template (made in the app) | `signalviewer-cli report --template NAME --out reports/ FILES...` (`signalviewer-cli templates` lists them) |
| a report you write for them | `signalviewer-cli report --doc report.md FILES... --out report.docx` |
| a new run against the reference, on every new version of a model | `signalviewer-cli report --doc report.md REF NEW --out report.html` with `[[parted]]` / `[[changed ...]]` in it (below) |
| the report they wrote in the app (a saved session) | `signalviewer-cli render work.svsession --out report.pdf` |
| one tab of their saved work as a page | `signalviewer-cli render work.svsession --tab Altitude --out altitude.html` (a name or 1, 2...) |
| slides | `--out deck.pptx` (`--deck short` or `lecture`), or `--format deck` for one HTML page of slides |

`--out` picks the format: `.html`, `.pdf`, `.docx`, `.pptx`, `.md` (Markdown, the plots as pictures in
`<name>_files/`: read it yourself to tell the user what the report found, or for a wiki / merge request). `--check`: each HTML report is opened by a headless Chrome /
Edge and pictured beside it (`.check.png`) - look at it before you say it is ready (exit 1: blank or broken). `--lang he` for Hebrew, `--theme dark`, `--title`.
`render` runs the app's own page headless (Chrome / Edge on the computer): the same report as the app's
Report button, made without a window and writing nothing of the user's; exit 1 also when it is not whole (a file of
the session not found, a reference naming nothing - listed in `problems`). A results table of many runs: `--sweep table.csv` (see `signalviewer-sweeps`). Exit 1 when a file cannot be read.

## Writing a report (`--doc`)

Markdown with:

- ready-made parts in double brackets: `[[overview]]`, `[[health]]`, `[[requirements]]`, `[[tracking | tol 2]]`,
  `[[navigation]]`, `[[states]]`, `[[stretches]]`, `[[trajectory]]`, `[[moments]]`, `[[runs]]`, `[[differences]]`,
  `[[messages]]`, `[[summary]]` (what to look at), `[[answer]]` (the answer in one sentence, put it first), `[[toc]]`;
  `[[chain]]` (a guidance-navigation-control recording end to end; `[[chain table]]` the verdict of each stage),
  `[[sweep auto]]` (a results table of many runs given with `--sweep table.csv`, read by itself); the verdict parts `[[bottomline]]`, `[[verdicts]]`, `[[coverage]]`,
  `[[quality]]`, `[[method]]`, `[[profile KIND]]`, `[[regression FILE]]`, `[[fidelity]]`, and for several runs
  `[[campaign]]`, `[[campaign cpk]]`, `[[comparison]]`;
- for two runs, computed again at every build: `[[parted]]` (where the first two files parted - what differs in the
  inputs, where to look first, what happened in order - the brief account, `story full` for every line, `reference B`
  when B is the run that is fine -, the signals ranked by when they came apart, a heat map; `[[parted A B | from 2, to 8,
  signals Torque; Speed, align auto, ignore 2%, top 10]]`) and `[[changed B | from 2, to 8, compare A]]` (what changed first between two
  moments). A and B are the files' tags in the order given (or their names), so one text works on any new pair.
  Earlier is a candidate, not a cause - say so when you report it;
- plots: `[[plot RPM, Speed | 10..60]]`;
- values computed on every sample: `{{ max(RPM) :.0f }} rpm`, `{{ mean(Speed) :.1f }}`.

Write the words around them for the reader (the question, the answer, what to do next). What a part could not fill
is said in its place and listed on stderr - read it and fix the text. The parts and their options:
[Writing a report](https://davidalpert11.github.io/SignalViewer/reports/).

## Try it

```bash
signalviewer-cli report --auto examples/bench/pump_run_08.parquet --out pump_report.html
signalviewer-cli report --doc examples/param_change/param_change_report.md examples/param_change/pump_kt050.csv examples/param_change/pump_kt055.csv --out parted.html
signalviewer-cli report --doc examples/nav_fault/nav_fault_report.md examples/nav_fault/ref.csv examples/nav_fault/fault.csv --out failed_run.html
```

## Tell the user

The verdict as the report says it: PASS / FAIL only against declared criteria (a checks file, a chosen
profile, tolerances); what the app found by itself is an observation - never call it a failure. Where the file is, what is in it (the parts made, `--json` gives the count) and anything not filled. Offer to open
it, or to open the recording in the app (`signalviewer-show`).
