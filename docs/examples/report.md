---
description: "A report and its template: two runs of one test mission, the report the app writes from its ready-made parts, how to edit it, keep it as your template, and use it again on the next recording - and on a Sweeps table."
---

# A report and its template

**Help → Examples → Reports → a report and its template** opens one test mission flown twice, four prepared tabs and the
written report - with every number filled in from the data. It is an example of the whole round: the report comes
from *parts* (`[[requirements]]`, `[[overview]]`, `[[tracking]]`...), you edit it, keep it as **your template**, and the same
template writes the report of the next recording - or of a Sweeps table. It works offline.

The vehicle is generic - a controller with commands and measured values, a simulated truth, a navigation estimate and a
GPS receiver - not a flight log's names: the parts find their signals by rules, so the same report fits any test.

## What it shows: the two runs and the answer planted in them

| File | What it is |
|---|---|
| `mission_ref.csv` | the reference run: idle, take-off, cruise, a turn, cruise, descent, landing (300 s, 10 Hz) |
| `mission_gust.csv` | the same mission with a **gust at 140 - 160 s** and the **GPS receiver lost at 150 - 170 s** |
| `mission_ref.checks.json`, `mission_gust.checks.json` | the five requirements - one file beside each run, so the report judges both |

Four of the five requirements pass in both runs (altitude follows its command, cruise speed, elevator travel, navigation
altitude). The fifth, **bank angle at most 25°**, fails in both - in the reference by a little (26.8° in the turn, 1.8° over),
in the gust run by much more (34.2°, 9.2° over, at 148.8 s). The gust also shows in the navigation: while the receiver is
lost the estimate drifts - 11 m from the truth at 170 s against 1.2 m in the reference - and `[[differences]]` finds the
central region of the change (141 - 171 s) by itself.

## The tabs

1. **Two runs** - roll commanded and flown, altitude and speed, the reference over the run with the gust, with the phases as
   a band: the runs agree everywhere except the roll at 140 - 160 s.
2. **Track** - the truth, the navigation estimate and the receiver on the map; the error between them is on the map's panel.
3. **Navigation in the gust** - altitude, north and east velocity and roll of the truth, the navigation and the receiver, with
   the receiver's status as a band: the `LOST` stretch.
4. **Requirements** - roll, elevator and speed with their limits drawn on them: the roll of the gust run goes through its line.

## The guide's steps

1. **Open the report** - a draft written for you from the parts that fit these files: the verdict, the recordings, the automatic
   check, the scenario and its moments, commanded against actual, navigation, what changed between the runs, and three
   conclusions to edit.
2. **Keep as my template…** - *Save as my report template…* (now in the report's ⚙) keeps the text under a name; it is offered again, in any session,
   under **Ready reports (★)**. Edit first: the sentences about this mission are yours to change, the parts stay.
3. **Add the Sweeps table** - the same report with a second kind of data: the tuning table of the next example
   (*the settings that meet the limits in every scenario*) is opened in Sweeps and its answer, `[[sweep drone_tuning]]`, joins the report beside the recordings.
   Several tables sit in one report; changing the table in Sweeps does not change what is written.

## Try it on your own data

Open your recordings (and, for a verdict, a `<name>.checks.json` beside each), open the Report, pick your template under
**Ready reports ★** - every part fills from what is open now, and a part with nothing to find says so in its place. From the
command line the same text makes the report without the window:

```text
signalviewer-cli report --doc examples/report_demo/mission_report.md examples/report_demo/mission_ref.csv \
    examples/report_demo/mission_gust.csv --out report.html
```

`mission_report.md` (and `mission_report.he.md`, the Hebrew one) is the text the example opens with; the
templates are `mission.template.json` / `mission.template.he.json`. See [Writing a report](../reports.md) for every part,
`{{ values }}`, LaTeX and Word, and [Sweeps](sweeps.md) for the table's side.
