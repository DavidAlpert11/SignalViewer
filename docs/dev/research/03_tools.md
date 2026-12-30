# The leading tools, and where Signal Viewer 2.0 stands (2026-12-31)

Tags: **FACT** = read on a linked page; **VENDOR CLAIM** = the maker's own statement; **HYPOTHESIS** = my judgement;
**n/v** = not verified (not opened, or the page did not say). The web budget (20 calls) is used up: many cells are n/v,
and "no page said so" is not "the tool cannot". "(title)" = only a search-result title / URL was seen.
Reporting features are in [REPORTS_RESEARCH.md](../REPORTS_RESEARCH.md) and are not repeated.

## Comparison

| Tool | First minute | Does best (HYPOTHESIS) | Compare two runs | Find a cause | Very big files | New, last 18 months | Price / licence / offline |
|---|---|---|---|---|---|---|---|
| MATLAB Simulation Data Inspector [1] (Signal Analyzer: n/v) | n/v | comparison with a stated, exact tolerance rule | FACT: aligns by source / path / ID / name; union or intersection of time; absolute, relative and time tolerances, per signal; match / mismatch / unaligned | tolerance band; more n/v | no limit stated on the page; int64 not compared | n/v | n/v (MathWorks product) |
| NI DIAdem [2][3] | n/v | finding and processing test files in bulk (n/v here) | n/v | n/v | n/v | VENDOR CLAIM: NI's Nigel AI assistant [3] (title); Emerson announced more AI in test software, 2025 [4] (title) | n/v |
| Vector CANape / vSignalyzer [5][6] | n/v | ECU measurement and calibration context | n/v | n/v | n/v | CANape 24: real-time ADAS validation (title) [6] | n/v |
| asammdf [7] | n/v | open MDF4 tooling | n/v | n/v | publishes benchmarks [7] (not opened) | n/v | open source, offline (LGPL: our docs/limitations.md) |
| PlotJuggler 4.2 [8] | n/v | fast free exploration of robot logs, live and recorded | not mentioned | Lua / Python transforms, markers editor | VENDOR CLAIM: faster, low CPU; no numbers | FACT (2026-11-25): MCP "talk to PlotJuggler" with Claude Code / Codex; runs in a browser on the GPU | licence n/v; desktop |
| Foxglove [9] | n/v | multimodal fleet data with search over it | n/v | agent answers cite topic / timestamp / schema (VENDOR CLAIM) | "petabyte scale", no figures (VENDOR CLAIM) | FACT (2026-08-18): agent sidebar, MCP; semantic search by described behaviour, beta, hosted or own cloud storage | price n/v; self-hosted data plane offered; offline not addressed |
| Rerun [10] | n/v | log-from-code 3D + time series | not mentioned | n/v | experimental larger-than-RAM on web (0.36) | FACT: viewer MCP (0.34, Jul 2026), agent panel (0.44) | licence n/v on that page; local .rrd files |
| AiM Race Studio 3 [11] (MoTeC i2 [12], McLaren ATLAS: n/v) | FACT: pick session, open; best lap drawn, cursor mid-lap | lap against lap, by distance | laps overlaid by distance or time, shared cursor, track map, Delta button | lap statistics and split reports, XY (G-G) | n/v | n/v | desktop; price n/v |
| Sift / Sift Edge [13][14] | n/v | telemetry kept from the test stand to the cloud | n/v | AI agents (title) [14] | n/v | FACT (2026-08-03): Edge records and queries offline on one machine, syncs later | on request; price n/v |
| Nominal [15] | n/v | hardware-test data platform for teams | n/v | n/v | n/v | 2026-04: bought Fid Labs to add AI agents (title) [15] | n/v |
| Signal Viewer (our docs) | file opens with what stands out in one line; nothing plotted until chosen | offline run-to-verdict | ranked list, tolerances incl. time, *where they parted* | *What changed?*, events, cases | 20 M rows: 12.2 s first open, 0.06 s again, ~6 ms redraw | CLI + MCP | MIT, offline |

**Not covered (n/v):** Tacview, HEAD ArtemiS, Altair Compose / HyperGraph, dSPACE, Grafana, Marple (only software
directories came up [16]), Roboto AI, MoTeC i2 and ATLAS internals. No claim is made about them here.
No prices were verified for any commercial tool.

## Where Signal Viewer is ahead (HYPOTHESIS: none of the pages opened shows an equivalent)

- **Cause between two runs:** SDI says which signals leave tolerance [1]; *Where they parted* says which parted first,
  in what order, against each signal's own noise, what differs in the inputs, and keeps it as a re-checkable case.
- **The answer travels offline:** one HTML file, verdict first. Foxglove's semantic search needs hosted or own cloud storage [9].
- **Big-file numbers are published and reproducible** (`tools/benchmark.py`, docs/performance.md). No page I opened gave comparable figures.
- **Engineering judgement built in:** requirements, golden run, events found by itself, the guidance-control-navigation chain, sweeps to a decision.
- **Agents work locally:** CLI and MCP already there; MCP is now also in PlotJuggler [8], Foxglove [9] and Rerun [10], so it is no longer a differentiator by itself.

## Where it is behind

- **Ask in words, inside the app.** Foxglove has an agent panel [9] and Rerun too [10]; our Ctrl+K finds commands, and
  agents come in from outside (CLI / MCP).
- **Search across many recordings by meaning or condition.** Foxglove: semantic search (beta) [9]. We have a folder
  table with "where" conditions, *Find ▸* per line and CLI `when` per file; no "which of my 500 runs did this, and when" screen.
- **Larger than memory, streamed.** Rerun has an experimental path [10]. Our measured *parted* case of 300 x 1 M samples
  takes 91-98 s and up to 7.9 GB (docs/performance.md).
- **Capture to analysis.** Sift Edge records at the stand and queries during the test [13]; our live mode follows files,
  serial / UDP / TCP and MAVLink, with no managed store of recordings.
- **Camera / point-cloud data** (Foxglove, Rerun): we play a local video beside the signals; no image or point-cloud streams. HYPOTHESIS: not our market.
- **Running in a browser with nothing installed** (PlotJuggler 4.2 [8]); ours installs locally (the report does open in any browser).

## Table stakes it may miss (grep of docs/features.md and docs/GUIDE.md)

| Gap | What the grep found | Why it matters (HYPOTHESIS) |
|---|---|---|
| NI **TDMS** files | no mention (README formats: only via a user's Python reader) | the usual file of LabVIEW / NI benches |
| **MF4 out of the box** | opens numeric channels, but only with `pip install "signalviewer[can]"`; not in installer or portable (limitations.md) | automotive users download the installer; first open fails them |
| **Compare by distance / lap** (not time) | no "over distance" / lap comparison; segment compare is by a state's occurrence | vehicle tests at different speeds; standard in motorsport [11] |
| **Audio / WAV, order tracking, octave bands** | no mention (spectra and spectrogram exist) | NVH and rotating-machine benches (HEAD ArtemiS territory, n/v) |
| **A2L / XCP, live ECU measurement** | no mention | Vector's ground; HYPOTHESIS: leave it out, we are an analysis tool |

Checked and **present**, so not gaps: notes on moments, video synced to the cursor, time alignment, golden run and
tolerances, events list, CAN + DBC, MCAP, live mode.

## The empty space (HYPOTHESIS)

1. **An offline, evidence-backed "why did this run differ?"** The AI work seen is agents that search, lay out and
   answer [8][9][10]. None of the pages shows one that works with no network and ends in a ranked, checkable cause.
   We have the deterministic part (parted, changed, cases); the step is a plain-words account where every sentence
   links to a moment, with a local or user-chosen model optional and never required.
2. **Verdicts that stay with the lab:** every past run, its findings, what was accepted as not a problem, and the known
   causes, searchable offline ("have we seen this before?"). We have the rig history; a search over it is missing.
3. **Air-gapped teams** (defence, automotive prototypes): platforms move to cloud or hybrid [9][13]; a single-PC or
   network-share workbench with these abilities is thinly served. The size of this group was **not** verified.
4. **Simulation and test as one question:** not seen on the pages read; we already have the fidelity part and sweeps.

## Links

1. https://ch.mathworks.com/help/simulink/ug/how-the-simulation-data-inspector-tool-compares-time-series-data.html (opened)
2. https://www.ni.com/diadem
3. https://www.ni.com/en/shop/software-portfolio/nigel.html
4. https://www.emerson.com/en/corporate/news/2025/07-emerson-expands-ai-capabilities-into-test-and-measurement-software-portfolio
5. https://www.vector.com/en/product/vsignalyzer/
6. https://www.vector.com/en/company/press/press-releases/vector-launches-canape-24-advanced-measurement-calibration-and-adas-validation-for-modern-vehicle-architectures/
7. https://asammdf.readthedocs.io/en/latest/benchmarks.html
8. https://discourse.openrobotics.org/t/plotjuggler-4-2-this-is-the-release-i-dreamed-to-share-with-you-folks/60263 (opened)
9. https://foxglove.dev/blog/introducing-the-agentic-data-platform-for-physical-ai (opened)
10. https://rerun.com/docs/changelog (opened; index only)
11. https://www.aim-sportline.com/docs/racestudio3/manual/html/analysis.html (opened; first part)
12. https://www.motec.com.au/i2/
13. https://www.engineering.com/?p=149997 (opened)
14. https://www.webull.com/news/15576995291071488
15. https://www.globenewswire.com/news-release/2026/04/30/3284606/0/en/Nominal-Acquires-Fid-Labs-to-Bring-AI-to-the-Full-Hardware-Engineering-Lifecycle.html
16. https://www.capterra.com/p/10030046/Marple-DB/
