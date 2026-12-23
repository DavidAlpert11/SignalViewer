# night: long campaigns (runs of 1 to 20 s standing for 40 minutes)
**A night that ends by itself is good. An interrupted night cannot be continued.** *Seen* on /home/user/sfi unless marked *read* or *reasoned*. Not tested: Windows, the real app window.

**1. App killed (crash, power cut, Windows Update): the study is stuck. Fix first.**
- Round 1, 18 runs, `kill -9`, reopened: 6 results on disk, 12 runs "waiting" for ever, *Run round 2* grey.
- After *Merge now*: a green star at azimuth 20 (true best 60) and "every set of the values typed was run". False.
- *Stop now*, *Run*, *Re-run failed* ran nothing (API); only *Start over* is left.
- Killed in round 2: *Run* goes to round 3; the 11 runs that never ran are not offered again.
- Cause: `submit.json` keeps `finished: null`; only a round ended as "stopped" is sent again.
- **Fix:** on open, a round sent from this PC with no `finished` and no living runner is a stopped round. I wrote `finished` and `stopped_at` by hand: the next press ran exactly the missing 12. Say: "Interrupted at 02:14: 6 of 18 done. *Run the other 12*".

**2. App closed during a round: no question, and an invisible process.**
- The close question looks only at unsaved work (*read*).
- Browser mode, tab closed: the server stopped after 75 s. Its process stayed with no page, ran all the runs left, and died before writing the round's end: 18 results on disk, study stuck as in 1.
- The app window ends through the same code; a hung program would keep the hidden process for ever (*reasoned*).
- **Fix:** ask "12 runs left: keep running / stop and continue later / cancel"; a running round keeps the app open.

**3. The PC sleeps.**
- Nothing keeps it awake (*read*). **Fix:** ask the system to stay awake while a round runs.
- Browser mode, app and browser frozen 5.5 minutes, tab open: on waking the app closed itself ("No open browser tab"). **Fix:** after a jump in the clock, wait for a new ping.

**4. No time, before or during.**
- 600 x 40 min on 7 cores is 57 hours; nobody says so.
- "Running 12" when 3 run and 9 wait. The eight blue squares mean nothing: **remove them**.
- **Fix, one line:** "212 of 600 done, 7 running, about 31 h left (Sunday 14:00)". Before the press: from *Try one run* or the last round.

**5. A long round hides its results until its end.** During round 2, Results showed round 1's best and no sign of a running round. **Fix:** "best so far, 212 of 600", recomputed as results arrive.

**6. A bad start wastes the night.**
- Two licences, three workers: 10 of 12 failed within seconds.
- A hanging program took all 3 workers; the round stood still and nothing was said.
- **Fix:** the first 5 failures give the same last line: pause and show it. A run over 5 times the median: "run 5 may be stuck", *Stop this run*.

**7. Smaller**
- 10 of 12 failed: Run is amber (right), Results has a green star. *Re-run failed (10)* is behind *Why?*; make it the main button.
- Disk full: "[Errno 28] No space left on device", then stuck as in 1, also with space freed.
- Program output has no limit: 330 MB for 12 talkative runs. Cap it.
- Random program: the same round three times gave best 7.98, -0.95, 10.9, no warning.
- Program rebuilt between rounds: the server knows (`program_changed`), the page did not show it.
- *Until a stop condition*, what a night needs, is inside Advanced; its hours are checked only between rounds (*read*).

**Right already**
- *Stop now*, then *Run*: only what is missing runs.
- Failures: reason, last line, log per run. A half-written file is not a result.
- One runner per study: reopening during the hidden process showed "running" and refused a second start. A dead one's lock is released.
- Nothing was left behind after *Stop now*, hung programs included.

**Order:** 1, 2, 3, then 4 and 5 as one line.
