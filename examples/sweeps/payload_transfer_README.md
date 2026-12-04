# One tuning at every payload - the example and its report

`payload_transfer.csv` is a generated sweep of a drone's attitude tuning: the parameters `kp`, `kd`, `filter_hz`
(60 sets), the scenarios `wind_mps` (0 / 6 / 12) x `gusts` (none / strong), and the payload `payload_kg` (1 / 2 / 3)
- 1080 runs. `payload_transfer.svsweep` is the study: the conditions `tracking_error_deg <= 4`,
`overshoot_pct <= 12`, `motor_temp_c <= 85`, the goal *least* `energy_wh`, and *Across a column* set on
`payload_kg`. `payload_transfer_report.html` (and `payload_transfer_report_he.html`, in Hebrew) is the report it
makes - open it in any browser. Its parallel plots are live there: *Colour by* (any column or the rank), the sets
to show, and a drag along an axis keeps only the runs in that range, on every plot at once.

The question: the parameters are chosen for one payload; what does it cost when the drone flies with another?
For each payload the best set that holds is chosen on that payload's runs alone, then run at the other payloads:
the goal and each condition scenario by scenario (violins coloured by the payload the set was chosen for), the
loss against each payload's own best, each chosen set run by run as a parallel plot (coloured by the goal, the rank
or any column), which condition limits it and the robust set that fits every payload.

## In the app

1. *Help ▸ Examples ▸ a sweep: one tuning at every payload* - Sweeps opens on *Results ▸ Across a column*.
2. Above the charts: the column, *Choose a set for* (the payloads), *Best sets per value*, the robust choice, and
   *The report shows* (the parts).
3. *Colour by* - what colours the parallel plot: the goal, *rank at that value*, or any output or scenario.
4. *The report's words* (below the charts) - your own words over any heading or note, in the app's language; empty
   keeps the default.
5. *Save the report…* - choose a name ending in `.html` (or `.pdf`, `.docx`, `.md`, `.csv`).

## The same report for another table (a template)

Every setting above - the column, the parts, the colour, your words - is kept in the study. *File ▾ ▸ Save as
template…* keeps it for the next table: open the new table, apply the template, and *Results ▸ Across a column* is
the same report on the new numbers (the column names must be the same; otherwise choose the column again). A study
saved as `.svsweep` does the same from the command line, for any table with those columns.

## From the command line

```bash
signalviewer-cli sweep-across examples/sweeps/payload_transfer.csv --question examples/sweeps/payload_transfer.svsweep --out across.html
```

`--lang he` writes it in Hebrew, `--only summary,violins,constraints,parallel` keeps some parts, `--colour '#rank'`
colours the parallel plot by the rank, `--anchors 2 --top 3` follows the best three sets chosen for 2 kg, and
`--config words.json` brings settings and words of your own (`{"colour": "overshoot_pct", "texts": {"he":
{"summary": "תמצית"}}}` - the keys are those of *The report's words* in the app). Exit code 0 when one set holds at
every payload, 1 when none does.

## Making these files again

```bash
python tools/make_payload_transfer.py --report
```

writes the table and the study (the same bytes every time) and the two reports beside them.
