# The built app, second signatures (189a19a)
**architect: SIGNED** (1.62's study, four .svsweep, templates and a session give the same answers as 1.62's own code; 172 strings gone since v1.62.0 are renames or decisions). tables and truth: their first failures are fixed; left:
| # | From | Seen | Right | Who |
|---|---|---|---|---|
| J1 | tables | two tables opened beside an open study keep the STUDY's Run step ("Round 2" of `wind`, live *Try one*): the wrong program could be started; the study's tab says collected_T1.csv | a tables' tab has no Run, no "round 1", no SET-UP 3/3 (`hasRun`, sweeps/flow.ts:16); the study's tab has the study's name | start / flow |
| J2 | tables | the page for the boss with only B counted, saved as `three_b`: headed "merged (3 tables)" | "three_b · design_B" | page |
| J3 | tables | a report made with all three keeps "design_A + design_B + design_C" after *Only this* | its own title follows what is counted, unless typed | page |
| J4 | tables | CLI: after a round came back with `miss`, `study-set --goal miss:min` says "There is no column 'miss'" | found from the round's results | server |
| J5 | truth, architect | the whole report: "miss · mean (lowest)" holds the WORST case (reportparts_sweep.py:243, 277; also in 1.62) | the name of what it is | server |
| J6 | truth | the whole report when every wind-5 run crashed: "No combination meets miss <= 30: that is what blocks", "the closest ones..." | nothing the head does not say (reportparts_base.py:136, 152) | server |
| J7 | truth | the report's opening does not say that 2 of 10 runs did not come back | the head's notes | server |
| J8 | truth | a neighbour with an empty miss at wind 5: "does not meet the limit" | "has no miss at wind 5: not known" (conclude.py:250); Results says the empty value | server |
| J9 | truth | the good ones crash at wind 5 while 8 others did not: "look outside them (a licence, the disk)" | say nothing there | server |
| J10 | truth | round 1's chip "best 21.31" and its rows hold 2.348 | the best of its rows, or says why not | server |
| J11 | truth | equal bests 40 and 80: only 40 named | "azimuth 80 gives the same" | server |
| J12 | architect | the changelog does not say that *tolerance (steps)* is gone | one line | docs |
**exe** (their five are fixed; one break of the headline):
| J13 | exe | gain 0.8 chosen with a reason, then its round unticked: the head is ★ gain 1 and the user's reason stands under it; the chosen one is named nowhere; *Edit > This is the one*: "No combination was run" | the head stays ✓ "azimuth 60, distance 1800, gain 0.8: its round is not counted", the reason on that line, ★ on its own; *Edit*: "its round is not counted", with the tick | server head, page |
| J14 | exe | 20.00005 and 20.0001: "Lowest miss: 20 ... Solid: 20"; "breaks miss <= 30 (30)" | digits enough to tell the two apart | server |
| J15 | exe | "4 of 10 runs did not come back" beside "16 of 20 runs came back" | the study's count, or "in round 3" | server |
**ai** (4 of 5; did the whole task by the skill alone, same numbers as the page):
| J16 | ai | `study-choose` then `study-report T --out page.html` ("for their boss" in the skill): an old table with 120/1250/1.8 first; no choice, reason, solid, payload 120 | THE page for the boss, one maker on the server for the page, its PDF / Word, the CLI and MCP | server + page |
| J17 | ai | after a round without outputs `study-try --take-outputs miss` refuses ("no goal yet"), `--goal` too; only `--column miss=output` works | each works | CLI |
| J18 | ai | `-o stat/run1` explained as "stat/round_1"; the files go to stat/run1/round_1 | the real folder | reader |
| J19 | ai | `study-show --json`: `head` null once there are results (it is in `conclusion.head`); `computed_on` and `warnings`, promised in the skill, are missing | there, as the skill says | CLI |
| J20 | ai | the first goal after round 1: "The goal changed... chosen by: min" | nothing changed: "goal set" | server |
**h2 Noam** (4 of 5; "simple, beautiful for the pasted line, Columns and Results. I no longer trust Save"):
| J21 | h2 | a new study from a template is offered last week's file name and writes over it, four rounds gone, no question | done by the lead: the save dialog of the whole app asks before it replaces, a new study gets a free name, one with rounds that is replaced all the same is kept beside it | done |
| J22 | h2 | after J21's save: the plan became azimuth 59, 63 (typed 58, 61, 64), *OK* ran nothing, old results shown | with a free name all is right; check that a save over another study never mixes the two | start |
| J23 | h2 | Data in Hebrew: the colour key's yellow is at 4.472 while yellow lines are 40 (sweeps.css:157 does not flip in RTL) | the key matches the lines in both directions | page |
| J24 | h2 | after round 4 (6 of 6 back): headline still "2 of 4", the reason gone, black button "Run the 2 again" which will fail again | J15; a round that came back whole after it: the lost ones are of round 3 and said so; the first button is not one that will fail the same way | server |
| J25 | h2 | the study reopened by its link: Results "no table is open", a button *Show it in Results* | opens it by itself | start |
| J26 | h2 | "all 10 tried" beside "all 16" on Results | one count, or both named | server / page |
| J27 | h2 | Hebrew: "עדיין לא ידוע מה התוכנית כותבת" after 8 results (remove); "הסבבים עד 1 נבחרו לפי: min. תיבת הסבב..." -> "המטרה השתנתה; הכול דורג מחדש"; "אף אחד לא נשפט" -> "לא נקבע גבול"; "עוד אין ערכים להריץ" after 50-70 -> "חסרה הקפיצה של azimuth"; "כל ה-2 ב-azimuth 180" -> "שתי הריצות"; "./Program" shown "Program/." in the folder window | those | server / page |
