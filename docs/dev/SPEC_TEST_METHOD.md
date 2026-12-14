# TM - one test method for every report: clear verdict first, details on demand (SPEC, 2026-12-14) - AGREED, BEING BUILT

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

## ★ The agreed design (2026-12-14) - it overrides sections 2, 3, 6 and 7 where they differ

The owner (2026-12-14): "consult an academic, an engineer, a manager, a marketing person and a quality engineer on how
they would want to see the reports; then make them agree how reports should look; only then plan and build." Three
rounds: each wrote what they need (round 1), each accepted a draft with blockers (round 2: every blocker merged), all
five signed the final text (round 3). Notes left open (not blockers): the metric's initial value is estimated from a
stated window (Method); waivers in checks.json (`waived: reason`) and a requirement-id matrix CSV later; the baseline
named with its hash in Regression; "Findings only" stays calm and neutral in look.

Built from the five round-1 reviews (academic, engineer, manager, marketing, quality). Points marked [C] were disputed;
the line says the compromise.

### A. Rules every report obeys
1. **One verdict vocabulary**: Pass ✔ / Fail ✖ / Inconclusive ? / Not evaluated – (+ Waived, listed and counted apart).
   Worst wins. The same counts everywhere in the report (opening, tables, results.json), en + he: the badge, the
   counts and the table footers come from ONE function over ONE results model, and every number on the opening (worst
   value, time, count) is read from that model - a test fails the build when the opening and the Results table
   disagree; en and he are tested for the same counts and agreement ("נכשל 1"). Counts always as requirements ->
   events -> observations, each labelled ("2 of 4 requirements failed · 1 event · 13 observations"); requirement x run
   counts only in comparison / campaign tables, labelled.
2. **Normative vs advisory.** A Fail exists only against a *declared* criterion: a requirement (checks.json) or a
   profile threshold the user selected/approved (profile id + version stated). Heuristics (name-matched pairs, step
   detection on manoeuvres, spikes, stuck values, chain "error") are **observations** - shown, counted apart, never
   Fail. The badge and the ✔✖?– counts include only normative rows; observations are a separate muted line ("13
   observations, not counted as verdicts"). An auto-selected profile is stated and frozen (id + version) and is
   advisory unless approved. Without requirements the badge reads "Findings only - no requirements supplied (judged against <profile>
   defaults)"; no overall compliance verdict.
3. **Every verdict row**: criterion · measured (with unit) · limit · margin · threshold source · time (one stated time
   base: absolute recording time; step metrics say "from the step at t") · evaluation rule (window, any-sample vs
   sustained N s - stated for every limit check) in the row's drill-down · evidence link/plot · Basis (Requirement /
   Profile / —). Pass rows show the measured value too (no "✔ —"). The threshold source is explicit ("R2 in
   checks.json rev 3 / a1b2c3", "profile multirotor v1, approved"). The time base is stated once in the header. Each
   metric names its definition (id) kept once in Method (step start and how it is detected, initial / final windows,
   band basis, reference time, formula); a metric whose definition cannot be stated is an observation, never a verdict.
   If two checks judge the same signal and window differently, the worse wins and the row names both sources.
4. **Coverage is honest**: a partial check (servo with no feedback) is "Partial / Not evaluated", a trivial check
   (a signal against itself / identical pair) is excluded and flagged as a data observation; never ✔. Coverage lists only
   what the platform profile expects (a copter is never asked for 6-DOF / mixer signals). A partial check never
   contributes to ✔; partial is counted on the opening ("–1, of which partial 1").
5. **Data quality is a gate**: a check on degraded data (NaN, gaps, stuck inside its window) becomes Inconclusive with
   the reason and the affected requirement ids; data-quality findings say which verdicts they affected. The
   stuck-value tolerance is a profile setting: a numeric zero in level flight is not a fault, a real stuck sensor is.
6. **Validity masks (binding)**: checks that need flight / run conditions (tracking error, overshoot, vibration,
   stuck value) are evaluated only inside the armed / airborne / phase window the profile defines; step transients are
   excluded; data outside is never judged. The windows appear in the identity line and in Method.
7. **Events, not echoes**: findings that overlap in time are clustered into one *event* (all signals involved, first
   mover, peak values); multi-run reports group "both runs / only A / only B". The opening's top 3 are 3 different
   events. An event shows its time span and how many findings were merged into it (the clustering can be audited).
8. **Severity** 1 (critical / safety) only when a requirement or profile declares it. **Marginal** only when the
   criterion defines a guard band (configurable per check; default none); the band's basis is shown in the row.
9. **Numbers**: units always; significant figures to the data's resolution (sample period stated beside timings: "±0.01 s
   at 100 Hz"; a timing equal to one sample period is labelled so); below resolution prints 0 with its unit, never
   an exponent; one precision per column. Hebrew agreement and units
   ("נכשל 1", "מ'") correct.
10. **Recommendation** lines only when the check has a specific one, labelled "suggested (automatic)". [C: academic
    wanted none, manager wanted labelled - labelled + specific only.]
11. **Identity + reproducibility**: identity line on the opening; configuration block (inputs + short hashes, checks
    file revision + hash, profile id + version, app version, result-changing settings), report id, generated time,
    stamp "Automatic - not reviewed" with empty Reviewed by / Disposition fields; results.json (stable finding / event
    ids, requirement ids, deficiencies listed apart) + the reproduce command (with profile id + version).
    Deterministic: the same inputs + checks file give a byte-identical results.json (no timestamps in the verdict data).
12. **Statistics** (per-signal tables, all-signals plots) only in the appendix; plots in the body are chosen by finding.

### B. The skeleton (same in every kind; HTML folds, print/PDF unfolds in the same order)
**Opening (always open, one screen):**
1. Title = what was tested (+ the question as a subtitle: "Did this flight meet the multirotor checks?") [C: academic
   wanted question headings; others nouns - nouns for sections, the question once as a subtitle].
2. Identity line (one line; no raw paths in the title, a human noun phrase): article / files · date (UTC if known) ·
   duration · profile id + version · app version · phases ("takeoff 30.0 s - land 230.8 s") · report id + revision ·
   configuration hash (one short hash of inputs + checks file + profile; the full block with each hash in the
   appendix) · stamp "Automatic - not reviewed" · Reviewed by / Disposition (empty). [C: quality wanted every hash on
   page one, marketing one line - one combined hash on the line, the full block in the appendix.]
3. Verdict badge + counts: "✖ NOT MET - 2 of 4 requirements failed · ✔2 ✖2 ?0 –0" (requirement counts; requirement ×
   run counts separate and labelled) or "Findings only - ..." (neutral, not red). Only three colours here: fail red /
   inconclusive and not evaluated amber / pass green; ✔! · and info only inside the folds, never counted here.
4. How it was checked, one line: sources of checks and thresholds, time base, sample rate, quality gate result, what
   was not evaluated and why (never empty: "none").
5. Top 3 events / failures, one line each: id · criterion (source) · measured vs limit · margin · when (recording
   time; UTC when GPS time is known) · [plot].
6. One evidence plot (HTML; ~300 px; the same style, size and colours in every kind and language): the worst failure
   at its window with the limit line. [C: marketing must; others
   accept as long as it is the worst *normative* failure, or the worst event if findings-only.]
7. Change vs baseline (only when a baseline is given) - one line.
8. At a glance: <= 5 numbers chosen by the profile.

The opening prints as a self-contained page 1 (the one-page forward).

**Folded (each with a dot + gist):**
1. **Results** - one table of verdicts sorted by severity then verdict [C: quality wanted Results and Deficiencies
   apart; compromise: one table, a Deficiencies filter / column "disposition / waiver", and results.json lists
   deficiencies separately]. Each row opens to: plot at the window, numbers, evaluation rule, threshold source, related
   observations.
2. **Coverage** - evaluated / partial / not evaluated with the reason and how to record it.
3. **Data quality** - issues and the verdicts they affected.
4. **Method and criteria** - definitions shared by all rows (time base, step start, windows, masks, metric formulas,
   profile thresholds table). [C: engineer/manager: per row; quality/academic: section - both: rule in the row, shared
   definitions here.]
5. **Test article and conditions** - configuration, modes / phases timeline (findings marked), track.
6. **Observations** - by area (tracking, navigation, moments), advisory, clustered into events.
7. **Appendix** - statistics, all-signal plots, configuration block, hashes, reproduce command, results.json link.

### C. Kinds (one skeleton)
One run (auto) · Comparison (A vs B: delta first, both/only) · Campaign (N runs: pass rate per requirement, worst run,
intermittent; Cpk only with >= 30 runs, appendix) · Sim vs test (overlay, NRMSE, lag up front; S&G / Theil in the
fold; verdict only vs acceptance thresholds declared beforehand) · Regression (vs baseline results.json: new / fixed /
changed) · Investigation (no verdicts: findings and events only) · plus the kept lab / chain / sweeps / combined aligned.
Platform profiles: generic + multirotor first (+ control-step / sim as the second), the rest later as data.

### D. Build order [C: manager regression first, marketing sim-vs-test first, academic regression low]
TM0 cleanup (12 -> 8, one builder) → TM1 verdict model + rows + normative/advisory + numbers + results.json with the
configuration block and a byte-identical determinism test + the first reference-report tests → TM2 events + masks +
self-pair / plausibility → TM3 skeleton (opening, identity, evidence plot, coverage, folds) + results.json + reproduce →
TM4 profiles (generic, multirotor) → TM5 Regression (cheap once results.json exists) → TM6 Sim vs test → TM7 Campaign
→ TM8 docs, Checks panel / CLI on the same vocabulary. Reference reports (copter, homework, two runs, CAN) are tested
from TM1 and the tests grow: the build fails on a self-pair finding, an exponent-noise number, opening vs table
disagreement, a duplicate event on the opening, or a domain-wrong item; a reference report is not shown on the site
or in demos until it passes.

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

## 7. The build, in parts (each pushed and checked on its own) - the agreed order

| Part | What | Done when |
|---|---|---|
| TM0 | **Cleanup**: one builder for the ready reports - the backend's (`app/autoreport.py`), the page asks it; delete `verification`, `fullTest`, `control`, `navigation`, `messages` and their strings / tests / docs | the app and the CLI give the same text for a ready report; nothing deleted is offered; old sessions open |
| TM1 | `svcore/verdicts.py`: the verdict model (A1-A3, A8-A9) - one row per check from every source with basis, source, measured + unit, limit, margin, rule; normative vs observations; `<report>.results.json` with the configuration block, deterministic; the first reference-report tests | each existing check gives a row; byte-identical results.json; counts from one function |
| TM2 | events (A7), validity masks (A6), self-pair / stuck plausibility (A4-A5) | copter 137-143 s is one event; no ground finding; no self pair |
| TM3 | the skeleton: `[[bottomline]]` (opening: identity, badge, how checked, top 3, evidence plot), `[[verdicts]]`, `[[coverage]]`, `[[quality]]`, `[[method]]`, appendix; the auto report and the kept ready reports on it; page 1 prints alone; en + he | reference reports read as section ★B; e2e for fold / open |
| TM4 | profiles as data: generic + one per object kind of the map's icons (owner, 2026-12-14: "each its own fit"): aircraft (airspeed / stall margin, bank and pitch envelope, altitude hold, L1 / TECS tracking), uav (as aircraft + link loss, failsafe, geofence), drone (multirotor: attitude / rate loops, hover throttle, motor balance, vibration, battery sag), missile (boost / burn time, max Mach / g, miss distance, fin saturation, guidance), ship (heading hold, cross-track error, speed over ground, roll period), vehicle (ground: path / cross-track, speed tracking, lateral acceleration, slip, braking); plus control-step / sim; `--profile`, and the kind of an object on the map picks the profile | old settings open; a copter is not asked for 6-DOF; a ship is not asked for altitude |
| TM5 | Regression `--against <results.json>`: new / fixed / changed, the baseline's hash | a run against its baseline |
| TM6 | Sim vs test (overlay, NRMSE, lag; S&G / Theil folded; verdict only vs declared thresholds) | sim_vs_flight report |
| TM7 | Campaign (pass rate, worst run, intermittent; Cpk >= 30 runs, appendix) and Comparison delta-first | folder_of_flights report |
| TM8 | the Checks panel and the CLI on the same vocabulary; docs, CHANGELOG; the whole e2e suite | - |
