# Signals at different rates - how to record them

One recorder, the same samples written three ways. Open any of them: the same seven signals come out, each on its
own time (IMU 50 Hz, barometer 10 Hz, GPS 5 Hz, the radio's signal strength whenever a packet arrived).

| File | Layout | |
|---|---|---|
| `recorder.h5` | HDF5: a group per source, each with its own `time` and its signals (`/GPS/time`, `/GPS/lat` ...) | **recommended** |
| `recorder_own_time.csv` | CSV: each group's own time column (`GPS.time, GPS.lat, GPS.lon`), its columns as long as its samples | **recommended for text** |
| `recorder_empty_cells.csv` | CSV: one `Time` column (every moment something came), each row only the signals that came then | supported |

## What to write

- **Every sample with the time it was taken** (the sensor's or the autopilot's clock), not the time the recorder wrote it.
- **One time per source**: signals that come together (one message, one sensor) share a time column; give it the
  group's name - `GPS.time`, `GPS.lat`, `GPS.lon` (or `GPS_time`, `Speed` + `Speed_time`). The app pairs them by name.
- **Never repeat a value to fill a faster table.** A value held until the next one looks like a signal at the
  table's rate: its derivative is zero, then a spike. Leave the cell empty, or give the signal its own time column.
  A recorder that can only write a full table at one rate: add a 0 / 1 *updated* column beside the signal - *Create
  signals → Updates of the signal → Where another signal is 1* takes only its real updates (or give its rate).
- Numbers in seconds (or say the unit in the name: `GPS.time_ms`, `time_us`); one header row; `.` for decimals.
- A big or long recording: HDF5 or Parquet (Parquet: one file per rate, since its columns are one length).

## The empty-cells table

One `Time` column with every moment anything came, each signal only in the rows it came in. The app tells a
signal at its own rate (many empty cells between its values, or holes only where other signals came) from a real
dropout of a dense signal (a long stretch empty), which stays a gap. A dropout of a slower signal is drawn as a gap
too. *Import options → Signals at different rates in one table* turns it off.

Written by `tools/make_multirate.py`.
