# Signal Viewer 2.0: research literature and standards

Searched 2026-12-31, 20 web calls. Marks: FACT (measured / normative), OPINION (authors'), HYPOTHESIS (mine).
"(opened)" = page read, through a tool that returns a summary, so check numbers before quoting outside.
"(seen)" = title and link appeared in a search only; no content is claimed from it.

## 1. Visual analysis of time series

- FACT: controlled study, 16 people, line graph / small multiples / horizon / braided: technique changed speed, not correctness; more series hurt both; smaller charts hurt correctness. https://cs.au.dk/~elm/pdf/multilinevis.pdf (opened)
  so for Signal Viewer: offer layouts by task; do not promise one best chart.
- FACT: same study: shared axes were faster for local comparison (who is highest now); split charts for far-apart comparison and scaled better with many series; horizon was slowest for finding the maximum. Same link.
  so for Signal Viewer: overlay at the cursor, small multiples for "which of 12"; horizon only as an opt-in overview.
- OPINION: a comparison design starts by naming what is compared and why it is hard (too many, too big, too complex), then scan / select / summarise, then juxtapose, superpose or draw the computed relation. https://pages.graphics.cs.wisc.edu/VisSnacks/papers/comparison (opened)
  so for Signal Viewer: in run comparison, make the computed difference (A−B, time offset, first divergence) a first-class view.
- FACT: downsampling study (EveryNth, MinMax, LTTB, M4): MinMax was the most stable under pan and zoom; M4 cannot be pixel-exact with anti-aliasing. https://arxiv.org/pdf/2304.00900 (opened)
  so for Signal Viewer: keep the server's min/max decimation; never claim "pixel exact".
- FACT: same paper: MinMax and LTTB need fewer points than M4; wider lines lower the number of points needed. Same link.
  so for Signal Viewer: add a fidelity test (rendered decimated vs full, spikes and gaps) and publish it.
- OPINION: a MinMax preselection before LTTB keeps quality at much lower cost. https://arxiv.org/pdf/2305.00332 (seen, title "Leveraging MinMax-preselection to scale LTTB")
  so for Signal Viewer: relevant only if LTTB is ever wanted for smooth overviews.
- Seen, not read (read before deciding): horizon chart size and layering https://hci.stanford.edu/publications/paper.php?id=65 ; comparative layouts revisited https://arxiv.org/pdf/2009.00192 ; aspect-ratio guidance https://data.europa.eu/apps/data-visualisation-guide/line-chart-aspect-ratios ; provenance and analysis hand-off https://arxiv.org/pdf/2208.03900
- HYPOTHESIS: for comparing two runs, three stacked strips on one time axis (overlay, difference with tolerance, event marks) beats a second y axis.
  so for Signal Viewer: test it with 5 engineers; no evidence on dual axes was obtained.

## 2. Trust in automatic findings

- OPINION (2013 systematic review): evidence on whether false alarms or misses harm more is mixed; the reviewers lean to false alarms for detection. https://pmc.ncbi.nlm.nih.gov/articles/PMC4221095 (opened, first part)
  so for Signal Viewer: measure both rates per detector on the examples with known answers.
- FACT (reported in that review, from Wickens and Dixon 2007): below roughly 70 % reliability, aided performance was predicted/found worse than unaided. Same link.
  so for Signal Viewer: a detector that cannot be shown well above this stays off by default. The threshold is from other domains.
- FACT (in the same review): more trust went with fewer automation misses being caught (Bailey and Scerbo 2007). Same link.
  so for Signal Viewer: say what was NOT checked beside every verdict, so silence is not read as "all good".
- OPINION: the review suggests feedback that makes the automation's behaviour visible and practice with its errors. Same link.
  so for Signal Viewer: each finding shows rule, threshold, data span and value; one click to the samples.
- Seen, not read: human-in-the-loop time-series anomaly detection https://arxiv.org/html/2405.03234v4 ; cognitive cost of explanations in security operations https://arxiv.org/html/2503.02065v2 ; uncertainty granularity and verification https://arxiv.org/pdf/2605.28571
- HYPOTHESIS: a percentage "confidence" without calibration data invites over-trust; three worded levels tied to stated criteria, plus the margin to the threshold, are safer.
  so for Signal Viewer: no percent unless measured; keep "not a problem" marks visible, counted and reversible.

## 3. First use and novices

- Evidence here is weak: only titles were obtained; no timing or drop-off numbers. Nothing below is a measured result.
- Seen: how visualization novices construct visualizations (Grammel et al.) https://tableau.com/research/publications/how-information-visualization-novices-construct-visualizations
- Seen: comparative evaluation of visualization onboarding (Stoiber) https://repositum.tuwien.at/bitstream/20.500.12708/192830/2/Stoiber%20Christina%20-%202022%20-%20Comparative%20evaluations%20of%20visualization%20onboarding...pdf
- HYPOTHESIS: Signal Viewer's users are domain experts and tool novices; the README lists very many capabilities, so finding the right one is the likely sticking point, not reading charts.
  so for Signal Viewer: run a first-use test (own file, "what went wrong?", time to first correct answer, 5-8 engineers) before choosing 2.0's scope.
- HYPOTHESIS: progressive disclosure by intent (open, compare, judge, report) helps more than hiding features by "expert level".
  so for Signal Viewer: test it in the same sessions.

## 4. WCAG 2.2 AA and accessible charts

All FACT (normative), https://www.w3.org/TR/WCAG22/ (opened). The levels include A, which AA conformance requires.
- 1.4.1 (A) colour is never the only cue. so: colour per recording and style per signal exist; check markers, verdict tints, map tracks, heatmaps, exported reports.
- 1.4.3 (AA) text 4.5:1, large text 3:1. so: tick labels, legends, cursor readouts, both themes.
- 1.4.11 (AA) 3:1 for controls, states and graphics needed to understand. so: series lines, cursors, tolerance bands, grid where needed; thinned "other recordings" grey is a risk (HYPOTHESIS).
- 1.4.13 (AA) hover/focus content is dismissible, hoverable, persistent. so: chart tooltips and value bubbles.
- 2.1.1 (A) all functions by keyboard; the path-input exception does not cover endpoint drags. so: cursors, zoom, pan, splitters, moving signals between plots.
- 2.1.4 (A) single-character shortcuts can be turned off, remapped or are focus-only. so: audit plot hotkeys.
- 2.4.7 (AA) visible focus; 2.4.11 (AA) focused control not wholly hidden by app content. so: canvases, floating panels, toasts.
- 2.5.7 (AA) every drag has a single-pointer non-drag way. so: click-to-place cursors, "add to plot" menu, numeric range entry.
- 2.5.8 (AA) targets 24×24 CSS px, or enough spacing, or an equivalent control. so: legend icons, cursor handles, toolbar.
- 4.1.3 (AA) status messages exposed without moving focus. so: aria-live/role=status already appear in places; cover job ends, verdicts, errors.
- FACT (13 blind / low-vision participants): data tables were the main access route but tedious for trends; hierarchical overview-then-detail and orientation aids helped. https://arxiv.org/pdf/2205.04917 (opened)
  so for Signal Viewer: per plot, a text summary (from the findings), a data table, and keyboard stepping by event, not only by sample.
- Seen, not read: Chartability was searched; no primary page of its heuristics came back. https://ar5iv.arxiv.org/html/2307.08773 and https://homes.cs.washington.edu/~jessejm/data/ThompsonMartinezCHI2023.pdf appeared (contents unchecked).

## 5. Model-validation and reporting standards

- FACT: ISO/TS 18571:2024 (2nd edition) gives an objective rating of agreement between test and simulation time histories, written for road-vehicle safety; other uses are outside its scope. https://www.iso.org/standard/85791.html (opened: abstract only)
  so for Signal Viewer: offer it as a named optional metric only after buying the text; say "outside its domain" for flight data.
- Its component scores and grade bands are not on that page; do not implement from secondary memory. The ISO page also restricts feeding its content to AI tools; a person should read the standard.
- Seen, not read: ASME VVUQ 20 material https://www.asme.org/getmedia/71addc6f-5939-4948-aed8-283a8fd0228a/c-t_vvuq_20_1_2024.pdf ; ASME VVUQ portfolio (2026) https://www.asme.org/getmedia/c9d712f3-cc5b-4326-b6e4-bd53c50ed9a6/ASME-VVUQ-Standards-Portfolio-Brochure-3-2026_FINAL.pdf ; V&V 10 preview https://webstore.ansi.org/preview-pages/ASME/preview_VV-10_2006_R2016.pdf ; NIST report https://nvlpubs.nist.gov/nistpubs/ams/NIST.AMS.100-85.pdf
- Not obtained: GUM's own text, ISO 18431, Sprague-Geers formulas. Nothing is claimed about them.
- HYPOTHESIS: a report an engineer can defend states units, data source and file hash, app version, processing (resampling, alignment shift, filtering, decimation), tolerance and its origin, measurement uncertainty if the user gave it, and three outcomes: pass, fail, cannot tell.
  so for Signal Viewer: an automatic "how this was computed" appendix; check what reports already record.

## The 8 most consequential, ranked

1. FACT: WCAG 2.5.7, 2.1.1 and 2.5.8 bite the core gestures (drag cursors, drop signals, small legend targets). Audit first.
2. FACT: trust depends on detector reliability (rough 70 % floor, other domains); measure false alarms and misses per detector and publish them.
3. HYPOTHESIS: show "not checked" and "cannot tell" beside pass/fail; evidence that high trust hides misses supports the need.
4. FACT: no single time-series layout wins; choose overlay vs small multiples by task and series count.
5. OPINION: comparison of runs should show the computed difference and divergence, not only two lines.
6. FACT: chart access needs text summary, table and structured keyboard navigation, not alt text alone.
7. FACT: min/max decimation is well supported for stability; prove fidelity with a test, avoid "pixel exact".
8. FACT/HYPOTHESIS: ISO/TS 18571 is a candidate named metric but domain-limited; ASME V&V texts need reading before any "compliant" wording.

## Looked for and not found (within 20 calls)

Controlled evidence on dual axes, linked views, overview+detail and aspect ratio (links only); explaining change points or run differences; how certainty should be shown for anomaly findings; novice time-to-insight; colour-blind-safe palettes or line-identification studies (not searched); contents of Chartability, Olli, GUM, ASME, ISO 18431, Sprague-Geers.
