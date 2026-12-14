# TM - the five reviewers' sign-off of the build (owner, 2026-12-14: "the reviewers must agree")

Each reviewer (a subagent briefed with its own round-1 file and `consensus_final.md`) read real reports made by the
current code: the copter flight log without and with `--profile drone` (en + he, HTML), the homework step, the pump
bench run 08, the sim_vs_flight pair, the folder of ten flights without and with a profile, run_013 `--against`
run_012's results, the comparison of run_012 and run_013, and `check` on the command line.

## Round 1 (on TM0-TM8, commit 7dfd385) - all five: CHANGES REQUIRED

| Reviewer | Verdict | Blockers (short) |
|---|---|---|
| Academic | changes required | chain section "✖ error" / "Verdict:"; copter asked for 6-DOF / mixer, IMU "sound" with no navigation; no profile version; step metrics: one time base, "from the step at t", definitions in Method, rule in the row; units / precision / sample period; 05 says "no check judged"; how-checked and identity lines incomplete |
| Engineer | changes required | chain as verdicts; unit / rule / window missing in rows, Coverage says "whole recording" for a state window; 05 no times + contradiction; step metrics undefined; data-quality gate not applied in 04 (2 s gap, passes stand); profile version + reproduce without --profile; opening incomplete (evidence plot, identity, how checked, top-3 times); 09 counts mixed; exponents in 05, statistics in the body; no events in results.json |
| Manager | changes required | counts disagree (01: 17 obs / "0 problems, 3 warnings" / "Verdict: 2 errors"); 05 contradiction; events not clustered (VibeX/Y/Z three lines); identity incomplete; how-checked incomplete; no evidence plot; units; ids differ between en and he; 09 counts; CLI --strict and counts |
| Marketing | changes required | no evidence plot on the opening; echoes on the opening; chain "✖ error"; wrong-domain rows; counts contradict (05, 09, 01, duplicate verdict table); profile version + reproduce; title / subtitle / identity / how-checked; units and numbers; no drill-down rule |
| Quality | changes required | chain as verdicts + wrong-domain stages; opening contradictions (09, 05, 01) + a test that the opening and the tables agree; data-quality gate (04); report id / revision / generated time, profile version + approved, date / duration / phases, reproduce = results.json's, events with ids; rows: unit, time, requirement id, step time base, rule + window, definitions, one precision, sample period; observations carry "fail" in results.json; how-checked line; statistics out of the body |

### The fixes for round 2 (one list from the five)

1. Chain section: observations (⚠, no ✖ / ✔ verdict words, no "Verdict:"); in the automatic report only the stages
   recorded (no 6-DOF / model / mixer asked of a copter); an element "sound" only by a stage that was not checked is partial.
2. One count everywhere: 05 has no "what changed between the runs" (a pair's checks); 09's how-checked counts criteria,
   not criterion × run; the at-a-glance requirement count labelled; the opening says where its observations come from;
   a test that the opening, the Results table and results.json agree.
3. Data-quality gate per check: a pass on a signal with a gap or missing values in its window becomes inconclusive,
   with the reason; Data quality names the verdicts it affected.
4. Identity: date, duration, phases, report id + revision, generated time (not in results.json), profile id + version +
   chosen / suggested; the reproduce command the same as results.json's (with --profile / --against).
5. How it was checked on the opening: time base, sample rate (period), the gate's result, not evaluated: none / which.
6. An evidence plot on the opening: the worst normative failure at its window with its limit (findings only: the worst
   event).
7. Events: failures that overlap in time are one event on the opening (id, time span, how many merged); counts
   criteria -> events -> observations; events with stable ids in results.json.
8. Numbers: a unit on measured / limit / margin; one precision per column; no exponent; m/s² written one way.
9. Rows: the rule and the window in the row; step metrics "from the step at t"; definitions in Method; the Coverage
   window as each criterion's own.
10. results.json: observations are "outside" / "inside", never "fail" / "pass"; ids independent of the language.
11. Statistics (the mean in each state, the moments' list) in the appendix; one Results table (no second verdict table).
12. The title's question as a subtitle; the top-3 with time and unit, not cut.
13. `check --strict`: said as the app's thresholds declared by the user (named, versioned), not as a requirement.

## Rounds 2-4 (2026-12-14)

| Reviewer | Round 2 | Round 3 | Round 4 |
|---|---|---|---|
| Academic | **SIGNED** | - | - |
| Quality | changes (04 at-a-glance counted inconclusive as met; 05 gate "in doubt" from an on-change channel) | **SIGNED** | - |
| Manager | changes (05 two clocks; exponents in the means per state) | changes (exponents left in 05) | **SIGNED** |
| Marketing | changes (05 evidence plot broken; 04 at-a-glance; copter named 6-DOF / mixer) | changes (no tolerance band on the 05 plot) | **SIGNED** |
| Engineer | changes (04 count, 05 clock / gate / exponents, top-3 without times, copter stages, units) | changes (exponents; tracking maxima at command steps on page 1) | changes: one left - 01's "What stands out" item merged spikes 78 s apart and repeated event 1; its id not in results.json |

**Round 5 (engineer only) - fixed, NOT yet shown to him:** an observation event on page 1 may not span more than
EVENT_SPAN (20 s) nor overlap another item of page 1; every page-1 item (failed events and observation events, with
their ids) is written into results.json as `opening` (app/reportparts_verdicts.py OPENING / _shown, autoreport.make,
verdict_rows.write_beside). Next: regenerate the reports (the list in README.md) and send the engineer round 5.

Non-blocking notes the reviewers left (later tasks): one spelling m/s² in criterion names and Hebrew; the copter's
"alt -197.8 m" (GPS altitude) in the scenario - height above the start; the 01 evidence plot vs event 1; the CLI
`check` numbers to the data's resolution ("step 0.001 → 1", "±0.01998"); `check --strict` lines marked "(strict)";
the event count spelled on the opening (criteria -> events -> observations); the 05 identity line per file; regression
listing shrinking margins; a measured climb rate instead of CTUN.CRt (a copy of its command); "near a step" hint on
model-vs-test rows; windows in one precision; the tolerance band once in the legend; the exponent test stricter (1e5,
E-05) and over the campaign / comparison / regression / Hebrew / HTML reports.
