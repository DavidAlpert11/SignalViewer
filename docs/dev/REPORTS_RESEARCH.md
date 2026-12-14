# Automatic reports in other tools - what Signal Viewer could take (2026-12-14)

The owner (2026-12-14): "look at how other tools make automatic reports, and whether we have something to take from
them into the app". This is the research and a ranked list of proposals. **Nothing here is built** - the owner chooses
(TASKS.md, *Open specs*, RX).

## What Signal Viewer already has (checked in the code, so it is not proposed again)

- Markdown report with ready-made parts (`[[tracking]]`, `[[requirements]]`, `[[health]]`, `[[summary]]`, `[[runs]]` …),
  inline values `{{ }}`, numbered figures and captions, ready reports (Lab sheet …), en + he.
- Outputs: HTML (interactive uPlot), PDF, DOCX, PPTX / HTML deck, LaTeX (the computer's TeX), Markdown, Confluence.
- Batch: `signalviewer-cli report --template / --auto` over a folder (one report per file), `check --junit`,
  `compare` against a golden run (`--junit`), `check --grades` (a CSV grade sheet), `history` (the rig's trend).
- A signature block (logo, organisation, author: `app/report_brand.py`); provenance - only for Sweeps.
- Requirements (`checks.json`) with verdicts - a `name` per requirement, **no requirement ID**.

## How other tools do it

| Tool | Template / data binding | Batch / parameters | Outputs | Stands out |
|---|---|---|---|---|
| MATLAB Report Generator, Simulink Test | DOM API: Word / PDF / HTML templates with named holes; Report Explorer's **Logical If / Elseif / Else** | scripted (`sltest.testmanager.report`); baseline criteria with abs / rel / lead / lag tolerances | DOCX, PDF, HTML | conditional sections; a separate *test-specification* report |
| Requirements Toolbox | `slreq.generateReport` | after the tests | DOCX / PDF / HTML | each requirement shows Implemented / Verified from the linked tests |
| NI DIAdem | report layouts (.TDR) reused over many files; VBS / Python scripts | a loop over files; SystemLink runs scripts on a server | PDF, HTML | define the layout once, open templates read-only |
| NI TestStand | fixed XML / ATML data + XSL style sheets | on the fly or after each unit | ATML, XML, HTML, text | **the data and its look are separate** (XSLT -> JUnit, -> HTML) |
| Vector CANoe / vTESTstudio | test modules -> Test Report Viewer (a timeline) | test units | viewer format, PDF | each test case links to its requirement IDs; traceability matrix |
| Vector vSignalyzer / CANape | print / report tools, CASL scripts | many large files overnight; data mining across files into one PDF | PDF | (details not verified) |
| dSPACE AutomationDesk / SYNECT | report library; templates | SYNECT collects results by itself; OData API | PDF, HTML, BI tools | a results database with an API |
| Simcenter Testlab | display layouts -> PowerPoint pages; *Active Pictures* | Batch Reporting: one page per group, a saved template | PPTX, Word | graphs that stay editable inside Office |
| HEAD ArtemiS SUITE | the report as a project object | automation projects | PDF, PPTX | a reporting library that edits reports without the main app |
| Altair HyperWorks Report | DOCX / PPTX templates + a session, from the command line | template + a folder | DOCX, PPTX | *Sync Live*: updates a deck already edited, keeps the user's edits |
| Quarto / papermill / nbconvert | a parameters cell; `-P key=val`, a YAML params file; one data-frame row per report | a loop over rows; a file name per row | HTML / PDF / DOCX | parameters as data; named values stored for later (scrapbook) |
| Allure / pytest-html | results files, then a generator | history of up to 20 runs: trends, flaky, retries; categories (regex rules) | static HTML, one self-contained file | trends, *known failure* categories, evidence attached to each test |
| Grafana / Panopticon | report variables over the dashboard's | scheduled PDF; a CSV per table | PDF + CSV | the raw table attached beside the picture |
| PX4 Flight Review | fixed automatic plots (tracking, FFT, PSD) | one per upload | web page | **what "healthy" looks like** written beside each plot |
| UAV Log Viewer, Foxglove | plot presets, typed events | - | - | no reports |

nCode GlyphWorks and ETAS MDA / EATB: no usable documentation found. Simcenter: from search snippets only (the
site is blocked in the research sandbox).

## Proposals, ranked by value

| # | Idea | From | Why it fits | Effort | Overlap |
|---|---|---|---|---|---|
| 1 | **Conditional sections** in the user's own text: `[[if failed]] … [[end]]`, `[[if has GPS]]`, `[[if {{ max(Roll) }} > 45]]` | MATLAB Logical If | one template fits every run: the failure analysis only when something failed | S-M | new (today only the parts drop themselves) |
| 2 | **Requirement IDs and coverage**: optional `id` / `source` / `link` per requirement; `[[requirements]]` shows requirement x run: Pass / Fail / Not evaluated (signal missing); `--junit` carries the IDs | vTESTstudio, Requirements Toolbox, TestStand | the question of every test review: which requirement, which run, was it covered | M | improvement (verdicts exist, IDs do not; optional fields - old files open) |
| 3 | **Parameters from a table**: `report --params runs.csv` - a row per report (files, output name, free values) used as `{{ param.tail }}` and in conditions; defaults in the report's front matter | Quarto, papermill, Grafana | a test campaign is a table (run, vehicle, config): one command makes all its reports | S-M | improvement (batch today: one report per file) |
| 4 | **A results file beside every report** (`<name>.results.json`): every `{{ }}` value, each verdict and finding, the input files' hashes, the version | TestStand (data apart from its look), scrapbook | feeds 5, 6, the agents (MCP), and an archive | M | new |
| 5 | **What changed since the last report**: `report --against old.results.json` adds verdicts that flipped, values beyond a tolerance, findings new / gone | Allure history, Simulink baselines | the question after every firmware / model change | M | new (`compare` compares signals, not reports) |
| 6 | **An index page for a batch**: one offline `index.html` - a row per report with its verdict, key values, link, a sparkline across runs; "intermittent" for a requirement that passes in some runs only | Allure overview, SYNECT | a campaign at a glance | M | partly `history` (CLI, the rig's trend) |
| 7 | **Known issues**: a `known_issues.json` (signal + rule + text pattern -> cause, ticket) splits *new* from *known* findings in `[[summary]]` | Allure categories | stops the same accepted finding looking like news | S-M | new (`setAside` exists per finding, not with a cause / ticket) |
| 8 | **Archive**: Export ▸ *Archive (.zip)* - the report, the session, the template, checks / thresholds, the inputs' SHA-256, the version, the exact CLI command | NI compliant reports, TestStand | audits, offline | S | provenance exists only for Sweeps |
| 9 | **Review / sign-off block**: Draft / Reviewed / Approved, reviewer, date, a content hash in the footer | NI compliance | a report that is a deliverable | S | improvement of the signature |
| 10 | **Evidence beside each failure**: a CSV excerpt of the window ±N s, linked or embedded | Allure attachments, Grafana CSV | the engineer opens the numbers, not only the picture | S | new |
| 11 | The user's own corporate DOCX / PPTX template: fill named placeholders (`Title`, `Verdict`, `Fig_Roll`) | MATLAB DOM holes, Altair | companies' report formats | M-L | improvement (our DOCX / PPTX have our own style) |
| 12 | Update an edited deck: shapes tagged with part ids; a later run replaces the numbers and figures, keeps the user's edits | Altair Sync Live, Simcenter Active Pictures | weekly decks | L | new |
| 13 | Watch a folder: `report --watch DIR` makes the report when a recording arrives | vSignalyzer overnight, SystemLink | a test bench's PC | S-M | new |
| 14 | A test-specification report: before the test, what will be checked (requirements, limits, windows) | Simulink Test spec reports | test plans | S | new |
| 15 | "What healthy looks like" beside automatic plots (spectra, PSD) + a `[[spectra]]` part with a peak table | PX4 Flight Review | students and new engineers | S | partly `[[health]]` |

**Recommended first round** (most value for little work, all offline): 1 (conditional sections), 2 (requirement
IDs and coverage), 3 (parameters from a table), 8 (archive), 10 (evidence beside a failure). Then 4 -> 5 -> 6 (a
results file makes the report comparison and the campaign index possible).

## Sources

MathWorks: sltest custom reports (mathworks.com/help/sltest/ug/generate-custom-reports.html), Logical If
(mathworks.com/help/rptgen/ug/logicalif.html), DOM templates (mathworks.com/help/rptgen/ug/mlreportgen.dom.template-class.html),
baseline comparison (mathworks.com/help/sltest/ug/regression-test-compare-simulation.html), slreq.generateReport
(mathworks.com/help/slrequirements/ref/slreq.generatereport.html). NI: compliant reports
(ni.com/en/shop/labview/labview-plus-suite/level-up-your-automation/best-practices-test-data-automated-compliant-reports.html),
TestStand report generation (ni.com/en/support/documentation/supplemental/06/report-generation-explained.html), ATML
style sheets (ni.com/docs/en-US/bundle/teststand/page/atml-report-style-sheets.html). Vector: vTESTstudio traceability
(vector.com/en/product/vteststudio/traceability/), vSignalyzer (vector.com/en/product/vsignalyzer/). dSPACE:
AutomationDesk, SYNECT (dspace.com). Siemens: Simcenter Testlab batch reporting, Active Picture (community / support
sites). HEAD acoustics: ArtemiS SUITE Report data sheet. Altair: HyperWorks report tutorial, PowerPoint publishing
(help.altair.com). Quarto parameters (quarto.org/docs/computations/parameters), papermill (github.com/nteract/papermill),
tar_quarto_rep (docs.ropensci.org/tarchetypes). Allure history and features (allurereport.org/docs). pytest-html user
guide. Grafana reporting (grafana.com/docs/grafana/latest/dashboards/create-reports/). PX4 Flight Review
(docs.px4.io/main/en/log/flight_review). UAV Log Viewer (ardupilot.org/dev/docs/common-uavlogviewer.html), Foxglove
events (foxglove.dev/blog/announcing-foxglove-events).
