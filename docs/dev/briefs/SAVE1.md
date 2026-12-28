# SAVE-1: nothing lost, nothing carried along in silence (brainstorm, 2026-12-28; INTO 1.65)

Found by a review and proved by scripts (scratchpad t1.py - t7.py); the manager confirmed the template's strip and the typo in the code. Each gets a test that fails without the fix.

## A. Wrong today
1. **A template carries the old study's results.** `study_templates._strip` keeps `tables[].paths`: a new study from it, saved beside the old one, ranked 108 old rows with 0 rounds; a study made from a results
   file keeps that file's full path. The paths go back to those of a study with no round; `next.folder` to the default.
2. **It carries choices about rounds and old places**: `next.branches` (an option stopped by hand never runs again), `not_typed`, `manual`, `around`, `clean: always`, an absolute `results.dir`, the old study's name inside a path
   (`stat/Alpha`: put `{{study}}` back). ONE strip rule for *Save as a template*, *From a template* (start screen) and *Take from a template* (`setup_file._left`), so the three never differ. What the plan of rounds
   says (size, number, how chosen, stop) IS part of a template; `emptied before a round: always` is not taken in silence (ask is).
3. **Save as to another folder loses the rounds.** The copy says "2 rounds, 72 done" and has no results, no script. With rounds in the study and another folder: ask *Take the rounds along (copies n MB)* / *Leave them where they are and read them
   there* / *Start without rounds*. The program's own files beside the study go along in the first and the last.
4. *Save as* in the same folder loses the progress points and the best (`loop_progress_<name>.json`): copied.
5. `params_template_file` given relative does not travel with a template: it does.
6. **Paths inside or beside the study's folder are written relative** on save, in `.svstudy.json` and `.svsweep` (open resolves both; old files with full paths open as before). A study and its CSV moved to another disk or system are found.
7. A missing file is told as "has no rows" / "No results yet". Say *results.csv was not found at <full path>* with *Locate...* (one folder chosen finds all the files of that folder) and *Leave it out*. Over Data and Results: how many files are missing.
8. **A typed mistake in a study file is swallowed**: `"constrains"` drops the limit in silence, so every run passes; `"paths": "r.csv"` is read letter by letter; a list in place of `roles` gives an error of the server. On open: types
   against `study.schema.json`, the key and its place named (*tables[0].constrains: not known - did you mean constraints?*). A wrong type refuses to open with what to change; an unknown key close to a known one opens with a line in sight that stays
   until it is answered; other unknown keys (a newer version's) are kept and not mentioned, as today.
9. `"version": "1"` says "is version 1; reads version 1; update": words of its own.

## B. Missing
1. After *Save as a template*: one line of what is not in it and what is only this computer's (*Only on this computer: C:\...\sim.exe*).
2. Start screen: *All my studies...* under the recent ones, with a search by name and folder (the list has 12, shows 5; keep 50).
3. File ▾ *Pack the study to send...*: one zip - the study, its scripts and templates, with or without the results (sizes said) - with relative paths; opened again by opening the zip's study file after unpacking. The same from the command line.
4. The name's tooltip and *File ▾* say which kind is in hand: *study file* / *view of a table*. When the second table turns a `.svsweep` into a study with a file of its own: say so once.

## C. One word
*Template* / *תבנית* everywhere for "template", "set-up", "from another study" (*Choose a set-up* -> *Start from a template or another study*). Old command names stay as aliases. The two dialogs (TemplatesDialog of a table, SetupDialog) are one if it is
less than a day's work for you; else the words and the one strip rule, and say so.

Order: A1-A2, A3-A5, A6-A7, A8-A9 (commit each), then B, then C. Done when: tests per line; e2e: template from a study with rounds -> new study in the same folder shows nothing old; Save as with rounds, each of the three answers; a file missing -> Locate -> the
numbers are back; the typo is said. Pictures of each new dialog, en and he.
