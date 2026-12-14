# Quality / verification engineer - round 1

Needs: verdicts I can rely on (an unchecked item never looks like a pass; criterion + basis); traceability (req ID -> check -> evidence -> verdict); configuration identification (input / checks hashes, app + profile version, result-changing settings); reproducibility (command, deterministic output, results.json); deviations / waivers kept visible; report ID, revision, draft/reviewed.

Works: hw requirements table first with verdict/measured/limit; "judged on every sample"; the sampling statement ("plots reduced for drawing only"); the chain's "not checked ... record: ..." (coverage with a remedy - but last); the hand-written homework (theory | sim | measured | required).

Bothers: partial checks as passes ("Actuators RCOU.C1 ✔ sound - no feedback, only saturation checked"); trivial checks as evidence ("CTUN.CRt RMS 0, delay 0 ✔" - self comparison); contradictions ("Data quality: nothing to say" vs "GPS[0].VZ stuck 15.6 s"; "2 problems, 13 warnings" vs "0 problems, 3 warnings"); no criterion on the main failures (RATE.R error); ambiguous counts ("5 requirements ... 8 passed" = requirement x run); no duration rule (one sample vs sustained); mixed time references (overshoot at 1.74 s absolute vs 0.74 s from the step; "first failed at 2.73" for settling = settled at); pass on degraded data (gust GPS 6.7 % NaN, 20 s gap, navigation ✔); no identification; Hebrew "1 נכשלו", "120.800" vs "120.8".

Agrees: Not evaluated never a pass; data quality gate; one row per check with source; partial coverage; coverage up; statistics to appendix; reproduce + hashes; results.json; one builder.

Would change: Marginal not a verdict with an invented 10 % band - Pass + numeric margin; Marginal only when the requirement defines a guard band. Separate NORMATIVE verdicts (user requirements: Pass/Fail) from ADVISORY findings (heuristics, chain "error", spikes, unapproved profile defaults). Without requirements: "No requirements supplied - findings only, no compliance verdict" - no overall Pass/Fail. Severity 1 only from requirement/profile. Standard nouns for headings (Results, Deficiencies, Coverage, Method, Configuration), not questions. Auto-selected profile stated and frozen (id + version).

Missing: requirement IDs + traceability matrix; configuration block on page one; waivers in checks.json (still listed); report ID / revision / prepared / reviewed / DRAFT; evaluation rule per check (window, any-sample vs sustained, time reference); tool-confidence pointer (validated algorithms); detection of trivial / self comparisons.

MUST: (1) missing / partial / trivial check = Not evaluated / Partial, never ✔, counted on page one; (2) every row: criterion, source, measured, explicit time reference + window, evidence; (3) configuration identification on page one (hashes, versions, report ID/revision); (4) normative verdicts apart from advisory findings; no overall verdict without user criteria; (5) deterministic results.json + reproduce command.
NICE: waivers; req-ID matrix CSV; regression vs hashed baseline; reviewer / approver + DRAFT; data-quality impact column.
Can do without: Cpk, the long sim metric list.

Opening: title, report ID / revision, DRAFT, generated; configuration line (inputs + short hashes, checks revision + hash, profile id + version, app version); verdict badge by basis ("✖ NOT COMPLIANT - 2 of 4 requirements failed" / "Findings only - no requirements supplied"); counts (✔ ✖ ? – waived); coverage line ("4 requirements on 1,002 samples; 0 not evaluated; quality gate clean"); failures max 3 (REQ-ID · criterion (source) · measured · margin · t (reference) · link); advisory findings as a muted count line.
Folded: results (requirement x run rows -> plot + evaluation rule); coverage; deficiencies + waivers; data quality + affected verdicts; method + criteria; test article + conditions; advisory findings (chain, tracking, moments); appendix.
