# TM - one test method for every report: clear verdict first, details on demand (SPEC, 2026-12-14) - WAITING FOR THE OWNER

The owner (2026-12-14): "first look at how others build reports and good test methods. The aim is a comprehensive and
generic test; each kind of platform gets its own adaptations; reports for one platform, for a comparison, etc. Look at
the examples, then what you would plan, then whether you would change something so it is clear and focused - with
opening and diving into the details."

Sources: `docs/dev/REPORTS_RESEARCH.md` (the tools: MATLAB / Simulink Test, NI, Vector, dSPACE, Allure …) and the test
method research of the same day (ISO/IEC/IEEE 29119-3 and IEEE 829 test summary / incident reports, DO-178C
verification results and accomplishment summary, ISO 26262-8 verification, ECSS test reports, flight-test reporting
(BLUF, deficiencies by severity), ASME V&V 20 and NASA-STD-7009 model credibility, ISO/TS 18571 / CORA / Sprague-Geers /
Theil's U for time histories, Allure history and stability, Cpk). Parts of the standards are paywalled: their
structure is from previews and secondary sources - the spec takes only what is common to all of them.

## 0. The audit of what exists (owner, 2026-12-14: "look at the templates; clean what is less good; rebuild them in
## order, part by part; keep what is good, delete what is old or does not meet the criteria; start the templates from
## zero, using the tools already built")

**Two families, not one.** A *verification* report answers "did it meet the criteria?" (the test method below). An
*investigation* report answers "what happened / why?" (engine_dyno, serial_link, investigate, sim_vs_flight's
first look). Both lead with the question and the answer; only the first has verdicts. Today they are mixed.

### 0.1 Ready reports - 12 today -> 8

| Today | Decision | Why |
|---|---|---|
| Automatic report (`auto`) | **rebuild** as *Test report - one run* on the skeleton (section 3) | the main report; today description before verdicts, no criteria / sources / coverage |
| Verification (`verification`) | **delete** - merged into the one-run report | the one-run report already starts with the requirements when a checks file is there; its *Reproduce* goes to every report's appendix |
| Full flight / test (`fullTest`) | **delete** | the automatic report + notes + reproduce, built by a second copy of the same code |
| Control review, Navigation review, Messages (`control`, `navigation`, `messages`) | **delete** as ready reports | each is one part of the one-run report; the parts stay in *Insert* for a report someone writes |
| End to end (`chain`) | **keep, align** | the most method-like report (method first, stage by stage, a final table); its opening becomes the common bottom-line box, `[[chain method]]` becomes the generic `[[method]]` |
| Comparison of the files (`compare`) | **rebuild** as *Comparison* (section 4) | today differences only: no conditions first, no check x run |
| Several runs (`runs`) | **rebuild** as *Campaign* | today side by side means; no pass rate, spread, intermittent checks |
| Lab sheet (`lab`) | **keep, align** (bottom line = the requirements' verdict) | new, fits the method |
| Sweeps (`sweeps`), Recordings + Sweeps (`combined`) | **keep** | Sweeps' own answer-first report; `combined` gets the common bottom line |
| - | **new**: *Sim vs test* (validation), *Regression* (against a baseline), *Investigation* (question -> answer -> evidence, no verdicts) | section 4 |

### 0.2 Ready-made parts - 22 today

| Part | Decision |
|---|---|
| `[[answer]]` + `[[summary]]` | **merge** into `[[bottomline]]` (verdict, counts, how it was checked, top 3, recommendation); the old names keep working in reports people wrote (they draw the bottom line) |
| `[[overview]]` | **split**: data quality -> `[[quality]]` (the gate); the statistics table and every-signal plots -> the appendix (`[[overview]]` keeps working) |
| `[[requirements]]` | **keep, improve**: the threshold's source, the margin, the requirement's id when given, Marginal / Not evaluated |
| `[[health]]`, `[[tracking]]`, `[[navigation]]`, `[[messages]]`, `[[chain …]]` | **keep**; each gives verdict rows (criterion, measured, margin, source) to `svcore/verdicts.py` - the tolerance and its source said |
| `[[moments]]` | **keep** as *observations* (severity 4) - never the bottom line's top 3 while a real finding exists |
| `[[states]]`, `[[trajectory]]`, `[[stretches]]` | **keep** - *Test article and conditions* |
| `[[differences]]`, `[[runs]]`, `[[runs why]]` | **keep** inside Comparison / Campaign |
| `[[chain method]]` | **generalize** into `[[method]]` for every profile (the idea came from here) |
| `[[toc]]`, `[[plot …]]`, `[[findings]]`, `[[notes]]`, `[[sweep …]]` | **keep** |
| - | **new**: `[[bottomline]]`, `[[verdicts]]` (rows that fold to their plot), `[[coverage]]`, `[[method]]`, `[[quality]]`, `[[conditions]]`, `[[appendix]]` |

### 0.3 Code and strings to delete
- **The second builder of the same reports**: the automatic / several-runs report is written twice - `backend/app/autoreport.auto_text`
  (the CLI) and `frontend/src/reportReady.ts readyText` (the app); they have drifted (order, `fullTest`). **One builder, in
  the backend** (`/api/report/ready/<id>` gives the text; the CLI calls it directly); `readyText`'s copies go.
- The ready reports deleted above, their titles / hints / intros (en + he), their e2e steps and docs lines.
- Headings and words of the four vocabularies, replaced by one (section 2.1).

### 0.4 The example reports (10 written by hand)
All start with the question and the answer (good). Verification ones (report_demo, homework, simulation, can_bus,
gps_nmea, ballistics): **align** - the bottom line box, *How it was checked*, criteria with sources. Investigation ones
(engine_dyno, serial_link, investigate, sim_vs_flight): **keep** their shape (question -> answer -> evidence), check
each states its method and data; sim_vs_flight gains the validation metrics (TM6). Their templates (`*.template.json`)
follow. None deleted: each is an example the welcome page or Help opens.

## 1. What the reports do today (checked on two real reports, 2026-12-14)

Good: the answer first (*The answer*, *At a glance*, *What to look at*), every section folded with a status dot and a
one-line gist, *Open all / Close all*, a finding's *details* link opens its section; with a `checks.json` the
requirements come first, judged on every sample; PDF / Word print everything.

Not yet a test method:
1. **The criterion is not said.** "RATE.R: error - off its command 1× for 6 s": no tolerance, no source (Settings? the
   vehicle kind? a file?). A reader cannot judge the judgment.
2. **No "how it was checked / what was not checked" up front.** The coverage table (stage by stage, *not checked -
   no truth to compare with*) is the last section of the flight report.
3. **Description before verdicts.** The first folded section is *The recording* (a 73-row statistics table).
4. **Four vocabularies.** Requirements: pass / fail; Checks: problems / warnings; the chain: sound / limitation /
   doubtful / error; moments: "worth a look". No roll-up rule a reader can rely on; a missing signal is silent.
5. **Platforms adapt only thresholds** (vehicle kind: generic, aeroplane, multirotor, missile, ground). Not the
   objectives, the checks, the conditions to record, or the order of the report. No dyno, bench / HIL, network or
   simulation-only profile.
6. **Report kinds** exist for one run, several runs (side by side), compare (differences), but not sim-vs-test
   validation (standard metrics), regression against a baseline, or a campaign (pass rate, worst case, flaky checks).

## 2. The method (generic; domain content only in profiles)

### 2.1 One verdict model, everywhere
| Verdict | Meaning | Mark |
|---|---|---|
| Pass | criterion met | ✔ |
| Marginal | met, inside a guard band (default 10 % of the limit) | ✔! |
| Fail | criterion not met | ✖ |
| Inconclusive | evaluated, the data cannot decide (a gap, a saturated sensor, too short) | ? |
| Not evaluated | should have run, could not (signal not recorded, condition never reached) - **never a pass** | – |
| Info | measured, no criterion (a statistic, a moment worth a look) | · |

Severity of a failure / finding: **1 critical** (safety, objective not reached) · **2 major** (a requirement not met)
· **3 minor** · **4 observation**. Roll-up: worst wins (Fail > Inconclusive > Not evaluated > Pass), always with the
counts beside it; a Pass with checks not evaluated reads **"Pass - partial coverage (9 of 12 checked)"**.
The existing words map onto it (sound = Pass, limitation = Marginal, doubtful = Inconclusive, error = Fail,
not checked = Not evaluated; Checks' problem = severity 2, warning = 3; a moment = Info / 4).

### 2.2 One row per check (every source emits it)
`criterion -> measured -> margin -> verdict -> evidence`, plus **the source of the threshold**: a requirement
(`checks.json`, its id if given), the lab folder, a thresholds file beside the recording, the platform profile's
default, or Settings. Sources: requirements, the user's profiles, the automatic check (health / autocheck), tracking
pairs, the chain's stages, messages (timing), data quality. Backend: `svcore/verdicts.py` gathers them into one list;
the report parts and the Checks panel read it (one way to do a thing).

### 2.3 Data quality is a gate
A gap, a stuck or saturated signal, a rate change inside a check's window turns that check into **Inconclusive**
with the reason - not a pass, not a fail.

## 3. The report - the same skeleton for every kind

**Open (one screen) - the bottom line:**
- the verdict badge and the counts (✔ 9 · ✖ 2 · ? 1 · – 3);
- *How it was checked*, one line: "12 checks from the *multirotor* profile and checks.json; thresholds: 4 from the
  requirements, 8 profile defaults; 3 not evaluated (no airspeed recorded)";
- the top 3 findings by severity, each `criterion · measured · where` and a link;
- one recommendation line when something failed (from the check's own advice).

**Folded, in this order** (each with its status dot and a one-line gist; inside, each row folds too):
1. **Results against the criteria** - the verdict table; a row opens to its plot at the event window and the numbers.
2. **Deficiencies** - severity, what, where (run, time), the requirement affected, the advice.
3. **What was not checked, and why** - coverage: missing signals, conditions never reached, with what to record.
4. **Method and criteria** - per check: the signals, the window, the computation, the threshold and its source.
5. **Data quality** - rates, gaps, stuck / saturated values, time sync; which checks it made inconclusive.
6. **Test article and conditions** - the file(s), configuration and versions found, the scenario (modes, phases,
   trajectory), the conditions the profile asks for (wind, temperature, load …) or "not recorded".
7. **Details by area** - tracking, navigation, messages, special moments (the existing parts, unchanged).
8. **Appendix** - every signal's statistics (today's *The recording* table), reproduce (the CLI command), input hashes,
   app and profile version.

PDF / Word / slides: the same order, all unfolded.

## 4. The report kinds (one skeleton; what changes)

| Kind | When | What changes |
|---|---|---|
| **One run** | one file | the skeleton |
| **Comparison** | 2 files (A / B, or more side by side) | conditions side by side first (unlike conditions flagged before results); the verdict table becomes check x run with the deltas; how the runs were aligned |
| **Sim vs test** (model validation) | a simulation + a measurement (the pairing exists: Compare) | per signal: NRMSE, r, Theil's U with its bias / variance / covariance shares, Sprague-Geers M / P / C, phase lag (cross-correlation), share inside a corridor; the parameters printed; verdict "valid within the tested conditions" + what the test did not cover |
| **Regression** | a run + a baseline (`--against`, or a reference file) | each check: unchanged / improved / regressed / new / gone, beyond a tolerance; regressions first in the bottom line; the baseline named with its hash. Needs `<report>.results.json` beside every report (also an archive and the agents' input) |
| **Campaign** | a folder of runs | pass rate per check, the worst run with its link, the spread (min / P5 / median / P95 / max), checks that flip between runs ("intermittent"), Cpk when enough runs and two limits; the run x check matrix as the drill-down |

## 5. Platform profiles (domain content - data, not code)

`svcore/test_profiles/<id>.json`: the objectives, the checks with their default thresholds, the conditions to record,
what the bottom line's numbers are, the order of the details. Chosen by itself from the file (a flight log: its
vehicle type; CAN + DBC: network; a .mat with no measurement: simulation), or in Settings / the report panel / the
CLI (`--profile`); the lab folder and a thresholds file override thresholds as today. The existing vehicle kinds
become profiles (old settings open).

| Profile | Objectives (examples) | Checks (examples) | Conditions to record |
|---|---|---|---|
| Generic | the requirements given | limits, steps, tracking found by names, data quality | - |
| Fixed wing / multirotor / missile | envelope, tracking, navigation, vibration, power | attitude / rate tracking, overshoot / settling, EKF / GPS health, vibration, battery sag, envelope limits | altitude, airspeed, weight, wind, temperature, mode / phase |
| Ground vehicle | handling, braking, acceleration | yaw-rate gain and response time, lateral acceleration, stopping distance | surface, tyres, load, temperature, warm-up |
| Engine / powertrain (dyno) | power / torque curve, consumption, limits, stability | corrected power vs rated (the correction factor shown), temperature / pressure limits, stability at each point | inlet air pressure / temperature / humidity, fuel, coolant / oil temperatures, stabilisation time |
| Bench / HIL | requirement verification, timing, fault injection | step verdicts, latency / timing limits, behaviour under an injected fault | rig configuration, model / firmware versions |
| Network (CAN) | timing and integrity | cycle time and jitter per ID against the DBC, missing / late frames, bus load, error frames, counters / CRC, values out of range | bitrate, nodes, DBC version |
| Simulation only | requirements in simulation, numerical health | requirement limits, solver step, energy / mass balance, sensitivity (Sweeps) | model version, solver, step, parameter set |

## 6. Would I change something so it is clear and focused - yes

- **One bottom-line box** instead of three blocks (*The answer*, *At a glance*, *What to look at*): verdict, counts,
  how it was checked, top 3, recommendation. The rest of *What to look at* moves into *Deficiencies*.
- **Headings that ask the reader's questions**: "Did it meet the criteria?", "What failed, and how badly?", "What was not
  checked?", "How was it checked?", "Can the data be trusted?", "What was tested, and in what conditions?".
- **One vocabulary** (2.1) in the report, the Checks panel and the CLI.
- **Heuristic findings stay out of the verdict**: a spike "worth a look" is an *observation* (severity 4), listed under
  Deficiencies, never in the bottom line's top 3 unless nothing else was found.
- **The statistics table goes to the appendix.**
- Nothing is removed: every existing `[[part]]` still works in a report someone wrote; old sessions and templates open.

## 7. The build, in parts (each pushed and checked on its own)

| Part | What | Done when |
|---|---|---|
| TM0 | **Cleanup first**: one builder for the ready reports (backend); delete `verification`, `fullTest`, `control`, `navigation`, `messages` and their strings / tests / docs; the remaining ones unchanged until rebuilt | the app and the CLI give the same text for a ready report; nothing deleted is offered |
| TM1 | `svcore/verdicts.py`: the verdict model + one row per check from every source, **with the threshold's source** (owner's a); the tracking tolerance and the chain's bounds said | each existing check gives a row with criterion, measured, margin, verdict, severity, source; tests |
| TM2 | the bottom line `[[bottomline]]` with *How it was checked* (owner's b) and the new order (owner's c); `[[verdicts]]` (rows that fold to their plot), `[[coverage]]`, `[[method]]`, `[[quality]]`; the auto report and the ready reports on the skeleton; en + he | the copter and homework reports read as section 3; e2e for the fold / open |
| TM3 | platform profiles (JSON) + choosing them by themselves / in Settings / `--profile`; the vehicle kinds as profiles | each profile's checks and conditions show in the report; old settings open |
| TM4 | comparison: conditions side by side, check x run with deltas | a 2-file report |
| TM5 | `<report>.results.json` beside every report; regression `--against` | a run against its baseline: regressed first |
| TM6 | sim vs test: the metric set and the validity verdict | sim_vs_flight example's report |
| TM7 | campaign: pass rate, spread, intermittent checks, Cpk, the matrix | folder_of_flights example's report |
| TM8 | the Checks panel and the CLI on the same vocabulary; docs (reports.md, he), CHANGELOG; the whole e2e suite | - |

Order: TM0 (cleanup) -> TM1 -> TM2 (the owner's a, b, c) first and shown; TM3 next; TM4 - TM7 each on its own; TM8 at the end.
