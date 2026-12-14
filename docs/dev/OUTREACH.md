# Getting Signal Viewer found (FD, 1.54.0) - the steps only the owner can take

The repository side is done (llms.txt, the results schema, a live report, `signalviewer-cli examples`, `server.json`).
These need the owner's accounts.

**First check PyPI.** pypi.org has `signalviewer` 1.52.0 (2026-12-14): 1.53.0 did not get there. The README's `uvx` line
needs 1.54.0 there (`examples` is new). After tagging, see that the build's *pypi* job ran (the repository variable
`PYPI_PUBLISH` = `true`) and pypi.org shows 1.54.0.

## 1. GitHub topics (Settings ▸ the gear beside *About*)
Add: `mcp-server`, `data-validation`, `ai-agents` (17 topics now; GitHub allows 20).

## 2. MCP Registry (after `signalviewer` 1.54.0 is on PyPI - the tag's build publishes it)
The registry checks that the PyPI package names the server: the README carries
`<!-- mcp-name: io.github.DavidAlpert11/signalviewer -->`, and PyPI shows the README.

```
# install mcp-publisher: https://github.com/modelcontextprotocol/registry/releases
mcp-publisher login github        # as DavidAlpert11
mcp-publisher publish             # in the repository's root, reads server.json
```

## 3. Lists
- **awesome-mcp-servers** (github.com/punkpeye/awesome-mcp-servers), section *Data Science Tools*, one line:
  `- [DavidAlpert11/SignalViewer](https://github.com/DavidAlpert11/SignalViewer) 🐍 🏠 - Analyse and validate time-series
  and measurement data (flight logs, CAN, MATLAB .mat, CSV, Parquet, ROS 2): plots, checks against requirements, reports
  with a results file. Offline.`
- **Smithery** (smithery.ai): *Add server* ▸ the GitHub repository; it reads `server.json`.

## 4. Short posts (pick the place: r/flighttesting, r/ardupilot, r/ControlTheory, LinkedIn, Hacker News *Show HN*)

**Show HN: Signal Viewer - an offline workbench that turns a test log into a signed-off report**
> I test and simulate flying things. Every run ends with the same chore: open the log, plot, compare against the
> requirements, write it up. Signal Viewer does that locally (no account, no cloud): open a flight log, CAN capture,
> MATLAB .mat or CSV, and get a report whose first page answers - pass/fail against what you declared, the events with
> time, value, unit and margin - plus a results.json you can diff in CI. It also runs as an MCP server, so an AI agent
> can check a recording for you, with every number computed on all the samples.
> A live report (no install): https://davidalpert11.github.io/SignalViewer/live/flight_report.html
> Try it: `uvx --from signalviewer signalviewer-cli examples`

**LinkedIn (Hebrew)**
> שחררתי את Signal Viewer 1.54: סביבת עבודה לניתוח ואימות של נתוני ניסוי וסימולציה - לוגי טיסה, CAN, MATLAB, CSV.
> הדוח נפתח בתשובה: עובר / נכשל מול מה שהגדרתם, האירועים עם זמן, ערך, יחידה ומרווח, וקובץ תוצאות שאפשר להשוות ב-CI.
> הכול על המחשב שלכם, בלי ענן; ועובד גם עם סוכני AI (MCP).
> דוח חי, בלי להתקין: https://davidalpert11.github.io/SignalViewer/live/flight_report.he.html
