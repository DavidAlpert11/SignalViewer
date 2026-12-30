# What users of signal-analysis tools complain about and ask for

Researched 2026-12-31 for the 2.0 vision. 20 web calls, all used (WebSearch + WebFetch).

**Read this first.** The evidence is thin and uneven, and it does not measure demand.
- GitHub issue lists sorted by reactions could not be fetched (robots rules), so no reaction ranking exists here.
- "opened" = the page was read. "title" = only the title and URL seen in search results: no date, count or content.
- Many threads are old (2015-2021); some may be fixed since. Fixes were not checked.
- Tags: FACT = said or measured in the source, OPINION = someone's view, HYPOTHESIS = mine.

## Sources

Opened:
- S1 [MATLAB Answers: SDI slows during long sessions](https://se.mathworks.com/matlabcentral/answers/459842-simulation-data-inspector-perfomance-degrade-during-long-sessions) 2019, last update 2025; 12 votes, 3 answers, ~3,071 views; several users
- S2 [MATLAB Answers: reduce time to load runs in SDI](https://www.mathworks.com/matlabcentral/answers/231802) 2015; 0 votes, 0 answers, 215 views; 1 user
- S3 [PlotJuggler #160: stacked plots misaligned](https://github.com/PlotJuggler/PlotJuggler/issues/160) 2019; 1 reporter; closed unfixed
- S4 [ROS Discourse: Foxglove 2.0, pricing and open source](https://discourse.openrobotics.org/t/foxglove-2-0-integrated-ui-new-pricing-and-open-source-changes/36583) Mar 2024; 14 replies; top like count 15
- S5 [ArduPilot: Automatic log inspection](https://discuss.ardupilot.org/t/automatic-log-inspection/69562) Apr 2021; 7 replies; 4 people read here
- S6 [PX4: PlotJuggler experience sharing](https://discuss.px4.io/t/hands-on-experience-sharing-with-plotjuggler-the-open-source-flight-control-log-analysis-powerhouse/44583) Mar 2025; 4+ replies; little complaint in it

## Needs, ranked by strength of evidence

| # | Need | Evidence | Voices | Who |
|---|---|---|---|---|
| 1 | Big or many files load fast, without running out of memory | FACT: loads of 366-1306 s, up to 40-50 min, ~2,000 signals, one core used (S2). Titles: asammdf [#654](https://github.com/danielhrisca/asammdf/issues/654) performance on large MF4, [#319](https://github.com/danielhrisca/asammdf/issues/319) memory footprint, [#407](https://github.com/danielhrisca/asammdf/issues/407) 5 GB file asks for 24 TiB, [#818](https://github.com/danielhrisca/asammdf/issues/818) reading large files, [#865](https://github.com/danielhrisca/asammdf/issues/865) many small files slow; [ArduPilot MAVExplorer performance](https://discuss.ardupilot.org/t/mavexplorer-performance-problem-solved/55802) ("solved?") | ~7 separate threads | Simulink, automotive MDF, flight logs |
| 2 | Stays fast and stable through a long session; no crashes | FACT: unusable after ~15 min of plot/zoom, restart needed; repeated by others 2019-2024; no verified fix on page (S1). Titles: asammdf [#685](https://github.com/danielhrisca/asammdf/issues/685) crash reading a channel, [#1288](https://github.com/danielhrisca/asammdf/issues/1288) heap corruption; PlotJuggler [#934](https://github.com/facontidavide/PlotJuggler/issues/934) crash with old layouts | S1 several people, 12 votes; 3 more threads | Simulink, automotive, robotics |
| 3 | Saved layouts keep working on the next file and next version | Titles: PlotJuggler [#588](https://github.com/facontidavide/PlotJuggler/issues/588) layout with custom series will not load, [#934](https://github.com/facontidavide/PlotJuggler/issues/934), [#1170](https://github.com/PlotJuggler/PlotJuggler/issues/1170) fields missing after load, [#1457](https://github.com/PlotJuggler/PlotJuggler/issues/1457) load data apart from layout's sources. OPINION: wants open standards for layout descriptions (S4, 1 person) | ~5, mostly one tool | robotics, PlotJuggler users |
| 4 | Automatic "what is wrong" with few false alarms | FACT of the wish: analysis is the hardest part, tools still manual; an older analyzer is missed (S5, 2 people). OPINION: Pass/Fail checks give "too many false positives" (S5, 1 person) | 3 in one thread, 2021 | drone builders (ArduPilot) |
| 5 | Offline, local data, no forced login; licence that will not be taken away | FACT: a team working offline asked whether local files need login; vendor answered sign-in on first launch (S4, 1 person, 1 like). OPINION: regret or worry about closing the source (S4, about 4 people; 2-like posts). One accepts fair commercial pricing (15 likes). Titles: [HN 40639527](https://news.ycombinator.com/item?id=40639527), [HN 40640192](https://news.ycombinator.com/item?id=40640192), [HN 41377376](https://news.ycombinator.com/item?id=41377376) | ~5 in S4 | robotics / ROS teams |
| 6 | Read plots against each other: aligned axes, cursors, readable time | FACT: different y-label widths misalign stacked grids (S3, 1). Titles: PlotJuggler [#1274](https://github.com/PlotJuggler/PlotJuggler/issues/1274) align X ticks, [#481](https://github.com/facontidavide/PlotJuggler/issues/481) two cursors, [#570](https://github.com/PlotJuggler/PlotJuggler/issues/570) displayed time zone | 4 threads | robotics |
| 7 | Trust the time base and the values shown | Titles: PlotJuggler [#499](https://github.com/facontidavide/PlotJuggler/issues/499) UDP timestamp not applied, [#202](https://github.com/facontidavide/PlotJuggler/issues/202) timestamp not used as X, [#1456](https://github.com/PlotJuggler/PlotJuggler/issues/1456) data not updated after replacing a log; [openpilot #35020](https://github.com/commaai/openpilot/issues/35020) CAN values hidden when timestamps equal | 4 threads | robotics, automotive CAN |
| 8 | Tell which file a signal came from when comparing several | Title of a maintainer's fix, not a user post: [PlotJuggler #1825](https://github.com/PlotJuggler/PlotJuggler/pull/1825), [#1842](https://github.com/PlotJuggler/PlotJuggler/pull/1842) | indirect | robotics |
| 9 | Remove private data before sharing a log | FACT: built-in anonymizer removed too little (S5, 1 person) | 1 | drone builders |

HYPOTHESIS: needs 1 and 2 are one promise, "it never makes me wait or restart", and are the best supported.
HYPOTHESIS: need 3 matters more than its count: a team repeating a test reuses a layout on every run.
HYPOTHESIS: a finding should show why it fired and be dismissible, given the false-positive remark in S5.

## What Signal Viewer already answers

From README.md only; nothing here was run or tested.

| # | Need | Verdict | Basis |
|---|---|---|---|
| 1 | Big / many files | **Partly (unproven)** | README: numbers computed on all data; a folder becomes a table. It gives no file-size limit, load time or memory figure in the parts read. |
| 2 | Long session, crashes | **Partly (unproven)** | README: a screen that never waits behind an analysis; updates roll back on failure. Nothing on long-session soak, autosave or crash recovery. |
| 3 | Durable layouts / templates | **Partly** | README: report templates kept for the next flight; corrections kept in a file beside the recording; sessions hold cases. Layout survival across versions or missing signals is not stated. |
| 4 | Automatic findings | **Answers (accuracy unknown)** | README: health check, What changed?, your own rules and limits, a finding marked "not a problem" stays so. No false-positive rate. |
| 5 | Offline, no account, licence | **Answers** | README: no account, cloud or telemetry; maps and update checks online only by choice; MIT. |
| 6 | Reading plots together | **Partly** | README: two cursors, values with units, modes band, different clocks aligned. Axis alignment and time-zone / clock-time display not mentioned. |
| 7 | Trust in numbers and time | **Mostly** | README: 32 validation cases, all-data computation, raw data unchanged, offsets undoable, data-quality verdict, time column selectable (CSV, Parquet). Equal or bad timestamps not mentioned. |
| 8 | Which file is which | **Answers** | README: a colour per recording, a line style per signal, highlight one. |
| 9 | Sanitise before sharing | **Not found** | No redaction or anonymising mentioned in the parts read. |

## Looked for and not found

- Reaction-sorted issue lists for PlotJuggler, asammdf, Rerun (fetch refused). Foxglove, Flight Review, UAV Log Viewer: no usable user thread surfaced.
- Rerun complaints: none gathered.
- **Report and sharing complaints**: none. Searches returned vendor documentation only.
- **Comparing runs**: no complaint opened, apart from S2's need to load all runs to compare them.
- **Time alignment between recordings** (offset two logs): no direct request found.
- **Derived signals** and **UI clutter**: nothing found (clutter: nothing searched on its own).
- **Lost work** (autosave, unsaved session): nothing found.
- DIAdem / NI community: no user complaint; only a [vendor's alternatives page](https://testflowinc.com/blog/ni-diadem-alternatives) (title, not evidence).
- FSAE: only archive titles, e.g. [AIM to MoTeC conversion](http://www.fsae.com/forums/archive/index.php/t-5906.html?s=2f4ac3793225a1cc9fb6f05198249449) (not opened; hints at format conversion pain).
- Reddit, Eng-Tips, EEVblog, r/embedded, r/CarHacking, review sites: not searched directly or nothing surfaced.

## Worth doing before deciding

- Read the reaction-sorted issue lists by hand in a browser.
- Measure load time and memory on a 1 GB and a 5 GB file, and a long zoom/plot session (needs 1, 2).
- Ask 5-8 test engineers about reports, run comparison and alignment: the web gave nothing, which is not proof of no need.
