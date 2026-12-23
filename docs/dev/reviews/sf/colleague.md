# Colleague, six weeks later, the manager
Run on sfi 9001599 unless marked *reasoned*. Study: 2 rounds, 38 runs; round 1 not counted (it holds the better set: 9.848 against 11.52).

## Before any release
1. **A round in which every run fails kills the study**, also at home. `TypeError: can't multiply sequence by non-int of type 'float'` in rank, study-rounds, study-loop. The page stays "running"; reopened, Results has no star and no reason. 1.62.0's code fails on the same file. Cause: the failed round's `miss` is all empty, read as text. Fix: `sweeps_common.read_table_files` (line 145), all-empty columns to float before `concat`; tried, the broken study ranks again.
2. **A missing program does not stop a round.** study-preview says "There is no program folder", yet *Run 18 runs* and `study-loop --yes` send it; all fail, then 1. It also creates the sender's folder tree on the colleague's disk. Fix: the preview's errors block the round everywhere, with *Where is the program on this PC?*
3. **Two stars on one screen** (Run > Rounds): 9.848 and 11.52. Run reads `loop_progress.json`, which ignores `not_counted`. Fix: every star from the one ranking.

## 1. The colleague
4. **The program's folder is saved absolute.** Study and program copied together: the copy still runs the *original's* program. `../proj/bin` by hand resolves. Fix: save it relative when on one drive; templates too.
5. **An older app gives another best, silently** (code of the 1.62.0 release commit): it ignores `not_counted`, says 9.848. Fix: write `version: 2` only when such a choice is present; 1.62 then refuses, "Update Signal Viewer". Cost: that study does not open in 1.62 at all. Owner decides.
6. **Only the .svstudy.json mailed:** "38 results", then "Run a round first". Say: "The results were not sent: ask for the folder `next`".
7. **Read-only share:** star yes, table no: `[Errno 13] ... .tmp.csv`, though `collected_T1.csv` is there. Fix: open that one.
8. **best.xlsx alone:** no goal, direction, limits, study, date, or "a better set was left out". Fix: a second sheet with these. Its command covers only the deciding wind and would write over that run's original file (reasoned).

Fine: spaces, Hebrew, a 486-character path (Linux; Windows not tested).

## Leaks
9. User name and folders: the report's last lines (the table's full path), the study file, the template, 86 files under `next/`. No secrets found, but the command is kept as typed, so a password in it travels (reasoned). Fix: file name + SHA-256 in what is sent.

## 2. Six weeks later
10. *Open the last studies* works, but lands on "No table open" and a toast whose only button is **Start over**. Open the rounds' table by itself; **remove the toast** on opening.
11. Rounds shows how, sent, best; no date, no values, no "not counted". **Why, and what was concluded: nowhere** (journal: 0 lines). Smallest: one optional line per round, "why / what I learned", shown in Rounds and the report.
12. **Nobody notices that the program changed.** I changed its formula between rounds: "Computed on rounds 1, 2: 18 of 18", one star over two programs. The most dangerous one, as it looks right. Fix: keep the program file's size, time and hash per round; "the program changed after round 1", *Count only the rounds since*. A changed DLL or config stays unseen: say so in the guide.

## 3. The manager
13. Today's report opens with "**Conclusion: not written yet**", never says a better round was left out, calls 60 / 1700 "the lowest" though 60 / 1900 ties, prints `{{param_pairs}}`, and ends with an empty *Summary*.

**First screen must hold:** the decision in one sentence by the engineer (none: "no recommendation yet", large); the value against the limit and against today's; trust: runs back of sent, worst case over which winds, what was left out, ties; what next; name and date.
**Must not:** commands, `{{...}}`, paths, ranking, rounds, parallel plot, "sets": below a fold.
