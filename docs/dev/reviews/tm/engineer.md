# Flight / test engineer - round 1

Needs: verdict + worst event in 10 s (when, how bad vs limit with units, which signals); one incident = one finding; checks judged only where meaningful (armed / airborne / phase; step transients out); threshold + source on every verdict; coverage only of what the platform should have; jump to data (plot at event window, signal names, absolute time GPS/UTC).

Works: hw requirements table ("20.22 (limit 10)", first-failure time, one screen, plot per failure); "Vibration above 30 m/s² - highest 49.3 (VibeZ)" as the model finding; mode table, moments timeline, "every number uses all samples"; folding + Open all.

Bothers: copter 137-143 s scattered over ~8 findings; ground data judged (RATE.R overshoot at 26.4 s, takeoff 30.0 s; RATE.P at 240.4 s, landing 230.8 s); headline vs table (answer: max RATE.R error 73.5 at 139.9; table: 107.2 at 152.2, in no finding); units missing, "-4.712e-09"; CTUN self pair ✔ (suspicious, not pass); servos "✔ sound - no feedback" = partial; GPS VZ stuck at -2e-14 = level-flight false alarm; copter chain asks for 6dof / mixer signals; statistics table (60 rows) + alphabetical plots before analysis; two_runs: 23 bullets duplicated per file, gust ctrl.roll ✓ in check but ✖ in chain, GPS-lost causal chain in 6 places, step instant reported as largest error, bank fail ref over by 1.76 vs gust 9.2 shown alike (ref commands exactly the limit - test design issue); pass rows "✔ —" without measured value.

Agrees: one verdict model; source per row; quality gate -> Inconclusive; coverage up; stats to appendix; one builder; results.json + regression; profiles drive checks and conditions.

Would change: merge Results + Deficiencies (one table sorted by severity, row folds to plot); method/criteria as a column / tooltip per row, not only a section; severity 1 never automatic; Marginal band configurable per check (10 % of a near-zero limit meaningless); comparison delta first ("both / only A / only B"); recommendation factual or dropped.

Missing: event clustering (all signals, first mover, candidate causes); validity masks (armed / airborne / phase, transients excluded; windows reported); units everywhere + rounding; absolute time + test-point / run IDs; self-consistency (one signal never two verdicts); plots chosen by finding.

Unnecessary: Cpk; question headings (nouns scan faster); sim-vs-test S&G / Theil only in a fold (NRMSE, lag, overlay up front).

MUST: (1) row = measured, limit, unit, margin, source, time; (2) incidents; (3) phase / armed masks + transient exclusion; (4) no contradictory verdicts, headline matches tables; (5) coverage limited to the profile, not evaluated never ✔.
NICE: regression; absolute time; plots per finding; campaign pass rate / intermittent; reproduce line + hashes.

Opening: file, profile, date / UTC, duration, phases ("takeoff 30.0 s - land 230.8 s"); badge + counts ("FAIL · ✔9 ✖2 ?1 –3 (partial 9/12)"); how checked one line; top 3 incidents one line each with [plot]; requirements table if any.
Folded: verdicts/deficiencies one table; coverage; data quality; scenario; details by area; appendix. Print = everything unfolded in the same order.
