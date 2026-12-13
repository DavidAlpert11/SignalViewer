# Review: a university lecturer tries Signal Viewer (2026-12-13)

**Role:** a lecturer for a control / flight-dynamics / measurement lab who had never used the app. Tasks: prepare a lab
(data + a layout students open with one click), show things live in class, write requirements and grade a class's
submitted runs, make a handout (PDF / Word / PowerPoint, en + he), install on lab PCs, use it with an AI agent.

**Setup:** main at `eb89b17`, `python run.py --no-open` with a clean `HOME`, driven with Playwright (Chromium
1440×900), English and Hebrew. **Course dataset (my own):** lab 2 "servo step response": 6 students
(`s01_cohen.csv` … `s06_friedman.csv`, `Time, Pos_cmd [deg], Pos [deg], Rate [deg/s]`, a 0→10° step at t = 2 s,
2nd-order plant + noise). One student is wrong: `s05_biton` has ζ = 0.15 (62 % overshoot). A `checks.json` beside them
has 4 requirements (overshoot ≤ 20 %, settle 2 % in 2.5 s, rise < 1 s, steady-state error < 0.2). A second folder,
`class30/`, has 30 students (`student_NN_id3012NNNN.csv`, 3 of them failing) to test grading at class size.
Screenshots are in the session's scratchpad (`…/scratchpad/shots/NN_*.png`). The names are given per finding; they
are not committed.

**Verdict in one line:** the analysis is strong and correct, and the in-class demos are impressive (the flight map
with playback, the smart sweep converging, the step-response checks). But the three jobs a lecturer does every week
break down at class size or on a second computer: grading 30 students, giving out a lab file that opens on another
PC, and a grade sheet with numbers.

---

## What worked (keep it)

| Task | How | Notes |
|---|---|---|
| Grade from the command line | `signalviewer-cli check submissions/*.csv --checks lab2_checks.json --junit r.xml` | Each requirement has its measured value, e.g. "overshoot 62.04 % … (more than 20 %)". Exit code 1 on a fail. `--json` gives `value` / `limit` / `status`: good for a script or an AI agent. |
| Grade sheet from a folder | `summarize submissions --measures m.json --out grades.csv` and *Sweeps ▸ File ▸ From a folder of recordings…* | A row per student, `req: …` columns and `requirements met` (shot `25_folder_table.png`). Ticked rows open in Recordings. |
| See the wrong student | 6 files open ▸ the suggested view *Compare open files* | s05 stands out at once (shot `12_compare_open_files_view.png`). The *Opened: 6 files* card suggests the right view by itself. |
| Checks on one run | Checks panel, the `checks.json` beside the files found by itself | Clear pass/fail cards (shot `13_checks_panel.png`). |
| Live demo: a flight | *Help ▸ Examples ▸ A flight log* ▸ Play | Map (offline), modes lane, synced plots, guide line (shot `81_playing.png`). |
| Live demo: a sweep converging | *Sweeps ▸ Run from the app ▸ Examples ▾ ▸ Smart sweep demo ▸ Run until converged* | 5 rounds, 1,728 runs instead of 111,132. The table of rounds and the log-x curve are excellent for teaching (shot `73_smart_sweep_converged.png`). |
| Handout | Report ▸ *Verification against the requirements* ▸ *PDF, Word…* ▸ PDF / Word / Presentation ▸ PowerPoint | All three written. The PDF has a requirement × run pass/fail matrix and a plot of each failure where it failed (`60_pdf-1.png`, `60_pdf-2.png`). PPTX: 7 slides. |
| Hebrew | `lang: he` everywhere I looked | RTL layout correct in Recordings, Compare and Checks (`50_welcome_he.png`, `52_checks_he.png`). |
| The servo example as a lecture | *Help ▸ Examples ▸ servoStep* | A ready "question / answer / verdict" report. A good model for a lab sheet (`32_report_area.png`). |

---

## 1. Blockers (a lecturer's core job fails)

### B1. The requirements table in a report is unreadable at class size
Steps: `signalviewer-cli report --auto class30 --out class30.pdf` (or the same files in Report ▸ *Verification against
the requirements* ▸ PDF). Page 3: **a column per student**. 30 columns are squeezed until the file names wrap
4 characters a line and "pass" breaks into "pa/ss" (shot `61_class30_reqtable-03.png`). Even at 6 students the
table is tight. The whole PDF is 25 pages for 30 students.
Need: **a row per run (student), a column per requirement**, with the measured value in the cell
(`62.0 % ✖`). Switch to this layout above about 4 runs. Also a "failures only" option.
Where: `backend/app/reportparts.py:1009` `requirements()` (the docstring says "a column per run when there are several").

### B2. A saved session does not open on another computer, or after its folder is moved
Steps: open `lab_handout/my_run.csv`, choose *Command and response*, *Save session* → `lab_handout/lab2.svsession`.
Copy or move the whole folder (as a lecturer does to a USB stick, a shared drive or 30 lab PCs) → *File ▸ Open
session…* → the workspace is **empty**, with the toast "1 file from the last workspace were not found · Locate…"
(shot `95_session_moved.png`). The data file sits **next to the session file**, but it is not found. The session
stores only absolute paths (`runs[].path`).
Also: the open dialog starts in the old folder and says only "Folder not found." with an empty path box
(`94_open_session_folder_not_found.png`).
Need: when a stored path is missing, look first beside the session file, by the same relative path and then by the
same name, before "Locate…". Better still, *Save session* could also store the path relative to the session file.
This is *the* way to give students "open this and you see the lab".
Where: `backend/app/routes/session.py:44` `session_load`; the restore in `frontend/src/files.ts` (`openSession` →
`applyState`); `locate_file` in `backend/app/routes/files.py:83` already searches roots, so the session's folder
could be the first root.

### B3. Text with a placeholder used twice shows the raw `{folder}` (41 strings)
Steps: *Sweeps ▸ File ▸ From a folder of recordings…* ▸ pick a folder with no `measures.json`. The hint reads
"Define the measures on this recording of submissions - … then **Summarize {folder}**." (shot `23_define_measures.png`).
Root cause: `translate()` uses `s.replace("{k}", v)`, which replaces only the **first** occurrence.
Where: `frontend/src/i18n/index.ts:79` (use `replaceAll` / a global regex; the singular rules on lines 76–77
already use `"g"`). A scan of the i18n files finds **41** keys with a repeated placeholder: `selDiff`,
`cmpUnitOne`, `sameWorkLead`, `chkNmUndo`, `chkNmFile`, `chkNmRemove`, `chkThrKept`, `evInactiveMode`,
`fxNeedsParen`, `err_wrongExt`, `clipDone`, `msgMade`… A unit test over all keys would catch this.

### B4. The "Settling time (2 %)" measure counts from the start of the recording, not from the step
Steps: in a folder table (or `summarize`), add the measure `Pos` + *Settling time (2 %)*. For s01 it gives
**3.5 s**. The requirement on the same file says "settles … after **1.5 s**", and the Checks card says "settled within
0.73 s". The step is at t = 2 s, so 3.5 = 1.5 + 2. With a step that is not at t = 0, a lecturer who grades by this
column gets wrong numbers.
Where: `backend/svcore/summary.py:70-71` returns `t[out[-1]+1] - t[0]`. It should start at the step: the first time
the signal leaves the band around y0, or the command's step time when a `ref` is given, as `svcore/requirements.py`
does. *Overshoot (%)* uses `y[0]` as the start value, so noise at t = 0 also moves it (4.82 % here against 4.897 %
from the requirement).

---

## 2. Missing features a lecturer needs

### M1. A real grade sheet
The folder table and `summarize` give `req: …` columns of **1 / 0** with no measured value, and `requirements met`
of 1 / 0, not a count (shot `25_folder_table.png`, `grades.csv`). For grading I need:
- the measured value per requirement (62.0 %), pass/fail as ✔/✖ or text,
- **a count or score** ("2 / 4", or weights per requirement → a grade),
- student name / ID columns that stay text. The pattern `s{id}_{student}` gives `id = 1.0` (a float). An ID such
  as `012345678` would lose its leading zero (`params_from_name`, "numbers as numbers", `svcore/summary.py`). Let a
  pattern field be marked as text, or keep a field as text when it has leading zeros.
- an export that opens in Excel / Moodle (a CSV with a UTF-8 BOM is fine).
Where: `svcore/summary.py`, the folder flow `frontend/src/folderSummary.ts`, `components/RunsMatrix.tsx`.

### M2. A reference solution, not "student 1", as the baseline
Compare's *Compare against* offers only the open runs. By default student 1 becomes the reference for everyone
(`15_compare_panel.png`). The similarity list gives one percentage per signal over all runs (Pos 83.5 %), not **which
student** differs. Need: "Compare every run against this file (my solution)", a per-run score, and the worst runs
first. The golden-run tick exists, but it is not offered as "the instructor's solution".

### M3. Lab-wide install: templates and settings per machine, not per user
Templates, profiles, sweep templates and settings all live in `~/.signalviewer` (`backend/app/prefs.py:19`, `:127`;
`routes/sweeps_templates.py:15`; `svcore/autocheck.py:225`). On a lab PC every student logs in as a different user,
so a lecturer's layout must be imported on each account. *Change folder…* in Templates is also per user. Need: a
machine- or package-level folder read as well, e.g. `templates/` beside the portable app or an env var such as
`SV_SHARED_TEMPLATES` read-only, plus a line about it in `docs/install.md` (a "Lab / classroom install" section:
portable on a network share, no admin, where students' data goes, how to preload the lab's templates and examples).

### M4. `check` on a folder
`signalviewer-cli check class30` → "ERROR (checks file) - no checks file for class30 (… checks.json in its folder …)",
although `class30/checks.json` exists. The folder is taken as a file. `summarize` and `report` accept folders, so
`check` should too (Windows `cmd` users may not have shell wildcards). Where: `cli.py` / `backend/app/batch.py`.

### M5. Using it with an AI agent (updated after `git pull`)
When I tested at `eb89b17` there was no agent page. The main branch now has `docs/agents.md`, skills
(`signalviewer-cli skills install`) and an MCP server (`signalviewer-cli mcp`). I have **not** tried these. Teaching
needs are a recipe there: "grade this folder against this checks file and write short feedback per student from
`check --json`" (`value` / `limit` / `status` per requirement is already enough), plus B1 / M1 so the agent's output
has a per-student table. A `signalviewer-check` skill line about a folder of submissions would also help with M4.

---

## 3. Confusing UI / wrong texts

1. **Three numbers for the same thing on one screen** (`13_checks_panel.png`): requirement "settles … after 1.5 s",
   the *Found by the app* card "settled within 0.73 s" (a different band?), the measure 3.5 s (B4). Overshoot: 4.897 %
   (requirement), 4.88 % (found), 4.82 % (measure). Students will ask which one is right. Say the band and the start
   time in each text, or use the same definition.
2. **Every student gets a tracking warning** in the report: "Pos followed Pos_cmd with RMS error 1.6 (max 10 at 2 s)"
   for all 6 runs. The answer line then says "2 problems … and **6 warnings**" (`42_report_verif_en.png`). The RMS
   error of a step response is mostly the transient; a step command should not be judged by plain tracking.
   (`svcore/autocheck.py` / the tracking part `reportparts_*`)
3. **Interactive leftovers in PDF / Word:** "and 1 more - show them" printed on paper (`60_pdf-1.png`; Hebrew
   "ועוד 6 - להצגה", `62_he_pdf-01.png`). Where: `backend/app/reportparts_base.py:188` `sum_more`. In a static
   export, list all of them.
4. **The "How to reproduce" command lists the files in load order**, not by name, and the order changes between
   runs: `s01 s03 s04 s02 s05 s06` in one run, `s01 s03 s02 s04 …` in the next (`46_export_fail_PDF_en.png`). Sort it.
5. **Export file name** defaults to `Verification report - 6 runs (s01_cohen.csv … s06_friedman.c.pdf`. It is cut
   in the middle of a name, holds a Unicode `…`, and is saved by default **into the students' submissions folder**
   (`45_export_dialog_PDF_en.png`). An LMS upload or a later folder summary picks up the stray files. Suggest
   `verification_6_runs.pdf` and the last export folder.
6. **Hebrew PDF:** generated check messages stay in English ("overshoot 62.04 % of the step … (more than 20 %)"),
   and the bidi order breaks around file names: the title shows "s01_cohen.csv-מ" for "מ-s01_cohen.csv"
   (`62_he_pdf-01.png`). The requirement names are English only because my checks file had no `names.he`, which is
   fine.
7. **Grammar:** "1 file from the last workspace **were** not found". It also says "last workspace" right after I
   opened a session (`frontend/src/i18n/files.ts:79` `missingFiles`).
8. **Student numbers read as a parameter:** Compare ▸ *Parameters* shows "s · from the file name: 1, 2, … 6" for
   `s01_…` to `s06_…` (`52_checks_he.png`, the lower part). Harmless but odd. Don't guess a parameter from a prefix
   letter.
9. **Legend chips say A … F,** not the student. With 6 runs on one plot I had to map letters to files in the list
   (`12_compare_open_files_view.png`). Show the file name (short) on hover at least, or as an option.
10. **Sweep words in a grading table:** the folder table's steps say "Measures: 0 scenarios · 0 parameters ·
    4 outputs" and "Limits 0 limits" (`25_folder_table.png`). The header colours (purple vs grey) are not explained.
11. **Smart sweep labels contradict the screen:** after 1,728 runs step 1 still says "Data · **no runs yet**".
    "Columns · envelope 27,783" is jargon to a newcomer (`73_smart_sweep_converged.png`). *Next round* is still
    active after it says it has converged.
12. **"Try it with an example"** (re-tested on main `716d3e1` after a pull; the first pass at `eb89b17` did not
    have it). *Sweeps ▸ Run from the app ▸ Try it with an example* ▸ *One run at a time* ▸ *Send round 1*: 24 runs of
    the built-in PID model, the checklist ticks step 1 by itself, the table fills (`103_case_round1.png`). Good for a
    class. Notes: (a) only **2** cases were listed for me (*One run at a time*, *Runs in parallel*), not 14. They may be
    behind a group, or newer than my build. (b) The start screen now has **two** buttons labelled "Examples ▾", plus
    "From a template ▾" and "Try it with an example". A newcomer can't tell which is the demo (`100_sweeps_start_new.png`).
    (c) "Columns · **1 scenarios** · 3 parameters" is a plural slip. (d) One console error, a 400 from the server, on the
    first run of a case. I didn't trace it.
13. The **Runs matrix** dialog (folder flow) opens over the Investigate panel, which stays visible behind it. The
    only control is "+ Measure", with no example row, until a measure is added (`23_define_measures.png`).
14. *Found in s06_friedman.csv:* with 6 files open, the "Found" box names only the last one (`11_six_open.png`).

---

## 4. Nice to have (teaching)

- **Smart sweep: the optimum sits on the edge of the range** (Kp = 5 is the upper bound, shot 73) with no remark. "The
  best is at the edge of Kp's range - widen it" is both good engineering and a perfect teaching moment.
- **A "lab sheet" template kind:** a report with the question, an empty *Your answer* section and
  `[[requirements]]`, saved with the layout. The student opens it, runs, and exports one PDF to submit. The servo
  example's report is almost this already.
- **A presenter view** for the class: bigger fonts and line widths in one toggle (projectors at 1024×768). The
  PowerPoint export carries the report, not a live plot.
- **Per-student feedback:** one short PDF per student (`report --auto folder --out dir/` does one per file). A
  verification report per file with the class's checks file would serve as written feedback; say so in
  `docs/command-line.md` as a recipe.
- **The class history** (Checks ▸ *History of this kind of recording*) mixes all students' files as "runs of this
  kind". Fine, but a lecturer would like to mark the solution as *the* good run from Compare too.

---

## Exact environment / reproduction
- Server: `HOME=<tmp> python run.py --no-open --port 8871`, the UI built with `npm run build`.
- Data generator (scipy `lsim`, 2nd-order, ωn 3.8–4.2, ζ 0.65–0.72, s05 ζ 0.15). It is in the session scratchpad, not
  committed. Any 0→10 step at t = 2 s reproduces B1–B4.
- CLI: `python cli.py check …/submissions/*.csv --checks lab2_checks.json` → 22 passed, 2 failed, exit 1.
  `python cli.py report --auto …/class30 --out class30.pdf` → 25 pages, the table on page 3.
- No console errors in any UI flow, except one expected 404 when the moved session's file was missing.

---

## סיכום קצר בעברית
בחנתי את התוכנה בתור מרצה למעבדת בקרה: מערך נתונים של 6 סטודנטים (אחד שגוי) ושל 30 סטודנטים, בדיקות, השוואה, דוח
וייצוא PDF / Word / PowerPoint בעברית ובאנגלית, ושתי הדגמות לכיתה (טיסה על מפה וסוויפ חכם). הניתוח עצמו מצוין
וההדגמות מרשימות. החסמים העיקריים:
1. **טבלת הדרישות בדוח** שמה עמודה לכל סטודנט, ובכיתה של 30 היא לא קריאה. צריך שורה לכל סטודנט.
2. **סשן שהועתק יחד עם הנתונים** לתיקייה או למחשב אחר נפתח ריק. הוא לא מחפש את הקובץ שלידו, ולכן אי אפשר לחלק
   לסטודנטים "קובץ מעבדה".
3. **`translate()` מחליף רק את המופע הראשון** של משתנה, ו־41 מחרוזות מציגות `{folder}` וכדומה גולמי.
4. **מדד "זמן התייצבות"** נמדד מתחילת ההקלטה ולא מהמדרגה (3.5 ש׳ במקום 1.5 ש׳), כך שהציון שגוי.
5. **אין גיליון ציונים אמיתי:** אין ערך נמדד, אין ספירה או ציון, ומספר הסטודנט הופך ל־float. גם התקנה במעבדה לא
   נתמכת: התבניות נשמרות לכל משתמש בנפרד.

הקובץ המלא: `docs/dev/review_lecturer.md`.
