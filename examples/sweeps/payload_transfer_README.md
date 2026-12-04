# One tuning at every payload - the example and its report

`payload_transfer.csv` is a generated sweep of a drone's attitude tuning: the parameters `kp`, `kd`, `filter_hz`
(60 sets), the scenarios `wind_mps` (0 / 6 / 12) x `gusts` (none / strong), and the payload `payload_kg` (1 / 2 / 3)
- 1080 runs. `payload_transfer.svsweep` is the study: the conditions `tracking_error_deg <= 4`,
`overshoot_pct <= 12`, `motor_temp_c <= 85`, the goal *least* `energy_wh`, and *Across a column* set on
`payload_kg`. `payload_transfer_report.html` is the report it makes - open it in any browser.

The question: the parameters are chosen for one payload; what does it cost when the drone flies with another?
For each payload the best set that holds is chosen on that payload's runs alone, then run at the other payloads:
the goal and each condition scenario by scenario (violins coloured by the payload the set was chosen for), the
loss against each payload's own best, which condition limits it and the robust set that fits every payload.

## In the app

1. *Help ▸ Examples ▸ a sweep: one tuning at every payload* - Sweeps opens on *Results ▸ Across a column*.
2. Above the charts: the column, *Choose a set for* (the payloads), *Best sets per value*, the robust choice, and
   *The report shows* (the parts).
3. *Save the report…* - choose a name ending in `.html` (or `.pdf`, `.docx`, `.md`, `.csv`).

Your own table: open it in Sweeps, set the roles (parameters, scenarios, outputs), the conditions and the goal,
then *Results ▸ Across a column* and the column to study.

## From the command line

```bash
signalviewer-cli sweep-across examples/sweeps/payload_transfer.csv --question examples/sweeps/payload_transfer.svsweep --out across.html
```

`--lang he` writes it in Hebrew, `--only summary,violins,constraints` keeps some parts, `--anchors 2 --top 3`
follows the best three sets chosen for 2 kg. Exit code 0 when one set holds at every payload, 1 when none does.

## Making these files again

```bash
python tools/make_payload_transfer.py --report
```

writes the table and the study (the same bytes every time) and the report beside them.
