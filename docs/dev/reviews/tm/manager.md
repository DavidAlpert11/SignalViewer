# Manager (engineering / program manager) - round 1

Needs: a forwardable disposition (ready / not ready / conditional, against what, who signs); trust (every red names its limit and source; counts agree everywhere; nothing double counted); coverage on the first screen; traceability (test ID, article, configuration, firmware, test date, input hash, report revision); change since last time; stable finding IDs.

Bothers: counts contradict (copter: answer "2 problems, 13 warnings" vs automatic check "0 problems, 3 warnings" vs chain "2 errors, 3 limitations"); one event (137-143 s vibration episode) counted ~7 times; "✖ error" with no requirements file - limits nobody agreed; noise (two_runs 18 warnings, the same per run twice, "X differs from mission_ref" x6); mixed units "5 requirements ... 8 passed, 2 failed"; passes without a measured value ("—"); no disposition; no identity block; Hebrew "1 נכשלו"; scenario "alt -197.8 m" looks wrong.

Agrees: one verdict model, Not evaluated never a pass, "Pass - partial coverage", threshold source, coverage up, statistics to appendix, one bottom-line box, one builder, 12 -> 8 ready reports, moments out of the top.

Would change: defaults are not requirements - without a requirements file never "Fail": "No requirements given - judged against generic multirotor defaults: 2 findings"; Fail only for agreed criteria. Severity 1 critical only when a requirement/profile declares it. Recommendation = labelled "suggested (automatic)" + empty "Disposition / reviewed by" + stamp "automatic - not reviewed". Too many states/sections: merge "Results against criteria" and "Deficiencies" into one table sorted by severity; "Method and criteria" into each row's drill-down. Build regression + results.json before sim-vs-test.

Missing: grouping findings into events (time + root cause); identity header; stable finding IDs; one-page summary export; dedup in campaign ("same in both runs" once); "what we can't say" line.

Doesn't need: Theil / Sprague-Geers near the top; Cpk (campaign appendix ok); question-style headings.

MUST: (1) same counts everywhere; (2) every verdict: criterion, measured + margin, source; Fail only vs agreed criteria; (3) coverage on the first screen; (4) findings grouped into events; (5) identity block + "automatic, not reviewed" stamp + reviewer / disposition field.
NICE: regression first; stable IDs in results.json; one-page PDF of the opening; campaign pass rate + worst run; profiles set the opening numbers.

Opening screen: identity line; verdict badge ("✖ NOT MET - 2 of 4 requirements failed" / "No requirements - 1 event, 2 findings vs multirotor defaults"); counts; how checked (sources); not checked; top 3 EVENTS (ID · what · measured vs limit · run/time · link); change vs baseline; suggested action + Disposition / Reviewed by; key numbers last.
Drill-down: findings/results one table by severity (row -> plot at window, method, threshold source, related lower findings); coverage; data quality; conditions + scenario; details by area; appendix.
