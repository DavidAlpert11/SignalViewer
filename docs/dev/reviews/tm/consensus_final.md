# Report design - final consensus (round 3)

Built from the five round-1 reviews (academic, engineer, manager, marketing, quality). Points marked [C] were disputed;
the line says the compromise.

## A. Rules every report obeys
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

## B. The skeleton (same in every kind; HTML folds, print/PDF unfolds in the same order)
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

## C. Kinds (one skeleton)
One run (auto) · Comparison (A vs B: delta first, both/only) · Campaign (N runs: pass rate per requirement, worst run,
intermittent; Cpk only with >= 30 runs, appendix) · Sim vs test (overlay, NRMSE, lag up front; S&G / Theil in the
fold; verdict only vs acceptance thresholds declared beforehand) · Regression (vs baseline results.json: new / fixed /
changed) · Investigation (no verdicts: findings and events only) · plus the kept lab / chain / sweeps / combined aligned.
Platform profiles: generic + multirotor first (+ control-step / sim as the second), the rest later as data.

## D. Build order [C: manager regression first, marketing sim-vs-test first, academic regression low]
TM0 cleanup (12 -> 8, one builder) → TM1 verdict model + rows + normative/advisory + numbers + results.json with the
configuration block and a byte-identical determinism test + the first reference-report tests → TM2 events + masks +
self-pair / plausibility → TM3 skeleton (opening, identity, evidence plot, coverage, folds) + results.json + reproduce →
TM4 profiles (generic, multirotor) → TM5 Regression (cheap once results.json exists) → TM6 Sim vs test → TM7 Campaign
→ TM8 docs, Checks panel / CLI on the same vocabulary. Reference reports (copter, homework, two runs, CAN) are tested
from TM1 and the tests grow: the build fails on a self-pair finding, an exponent-noise number, opening vs table
disagreement, a duplicate event on the opening, or a domain-wrong item; a reference report is not shown on the site
or in demos until it passes.
