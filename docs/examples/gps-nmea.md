---
description: "A GPS receiver under a bridge: its raw NMEA opened as a recording at once - the track coloured by HDOP, the satellites, the fix lost and the position that jumps when it comes back, found by its requirements - and the same receiver's serial port decoded byte by byte."
---

# A GPS receiver under a bridge

**Help → Examples → Bytes, messages and buses → a GPS receiver under a bridge** opens a car's GPS receiver on a 2.3-minute
city drive: its NMEA log as a recording, four prepared tabs and a written report. A guide line under the tabs leads to
the checks, the report and, last, the receiver's serial port decoded byte by byte. Everything is made by code
(`tools/make_gps_drive.py`) and works offline. How text sentences are decoded: [Messages: from bytes to
signals](../messages.md).

## What is in the folder (`examples/gps_nmea/`)

| File | What it is |
|---|---|
| `city_drive.nmea` | the receiver's output as it was logged: `$GNGGA` / `$GNRMC` at 5 Hz, `$GNVTG`, `$GNGSA`, `$GPGSV` and `$PRCVS` (the maker's own status sentence) at 1 Hz. It opens as a recording at once: `GGA.lat`, `GGA.sats`, `GGA.hdop`, `RMC.status`... |
| `city_drive_uart.csv` | the same receiver's serial port, byte by byte (`time`, `rx_byte`, 38400 baud), for 50 - 110 s, on the drive's own clock |
| `city_drive.checks.json` | the receiver's requirements: at least 6 satellites, HDOP at most 2.5, a valid fix, the altitude changing at most 4 m/s, the speed at most 60 km/h, the altitude between 0 and 80 m |
| `city_drive.template.json` / `.he.json`, `city_drive_report.md` / `.he.md` | the layout (en / he) and its report text (also for `signalviewer-cli report --doc`) |

(`receiver.nmea` and `receiver_uart.csv` beside them are an older, plainer drive kept for the tests.)

## What it shows: the answer planted in the data

- **Before the bridge** (from about 64 s) the street narrows: the satellites in use fall from 12 to 7, the HDOP climbs
  past 2.5, the fix drops from differential (quality 2) to plain (1).
- **Under it** (71.0 - 75.0 s) there is no position at all: GGA's fields are empty, `RMC.status` is `V`.
- **After it** the first fixes jump about 30 m off the road and about 15 m up, then settle within about 7 s - the
  requirement on the altitude's rate catches it.
- **On the serial port** one sentence has a bit error (its checksum fails), and `$PRCVS` - which the NMEA reader counts
  but does not know - holds the mean C/N0: it falls from about 41 to 14 dB-Hz under the bridge while the jamming
  indicator stays flat. The sky was blocked; nobody jammed the receiver.

## The tabs

1. **The drive** - the track on the map coloured by HDOP (yellow where it jumps), the satellites in use with the HDOP,
   the speed and the altitude; the fix status (`A` / `V`) as a lane over every plot.
2. **Under the bridge** - the fix quality (GGA) and fix mode (GSA), satellites in use and in view, the three DOPs, and
   the HDOP against the number of satellites (X-Y).
3. **Speed and course** - RMC at 5 Hz against VTG at 1 Hz: the same speed and course, and the gap under the bridge.
4. **The serial port** - `rx_byte` as the logger caught it: nothing but bytes.

## The guide's steps

1. **Check the receiver** - Checks opens on `city_drive.checks.json`: four requirements fail, all between 64 and 84 s.
2. **Open the report** - the written report: the drive on a map, the requirements, what happened under the bridge,
   the fix as a time line.
3. **Decode the serial port** - `rx_byte` is read as NMEA-like text messages (proposed by itself, checksum included)
   and made a recording of its own: the same sentences, the one with the bad checksum counted, and `$PRCVS`'s fields
   by place - its C/N0 falling under the bridge.

## Try it on your own data

Drop any `.nmea` file (or a text log of `$...*HH` sentences) on the window: it opens as a recording, and a group with
`lat` / `lon` goes on the map. A serial capture (a byte per row) opens in **Messages**, which proposes the sentences
and their fields. Put a `<name>.checks.json` beside the log and Checks and `[[requirements]]` judge every drive by it.
