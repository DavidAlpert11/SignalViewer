---
description: "A serial link, from bytes to signals: one vehicle's wiring recorded byte by byte - the framing found by itself, the structure files, bit fields and states, the channel's anomalies, two days compared, a decoding template and the link's report."
---

# A serial link, from bytes to signals

**Help → Examples → Bytes, messages and buses → a serial link, from bytes to signals** opens five recordings of one
vehicle's wiring - nothing but bytes, whole numbers 0..255 with their times - on four prepared tabs and a written
report. A guide line under the tabs walks from the raw bytes to named signals, the channel and the report. Everything
is made by code (`tools/make_serial_link.py`, `tools/make_serial_link_example.py`) and works offline. How the
Messages page works: [Messages: from bytes to signals](../messages.md).

## What is in the folder (`examples/serial_link/`)

| File | What it is | What it teaches |
|---|---|---|
| `link_tx_rx.csv` | the link ground ↔ vehicle, TX and RX in two signals (`tx_byte`, `rx_byte`) | the framing found by itself: TX `AA 55`, a length byte, a type byte, sum8; RX `EB 90`, CRC-16 CCITT |
| `link_tx.svmsg.json`, `link_rx.svmsg.json` | the two directions' structures | fields MSB / LSB first, scales and units, the bit fields `SETPOINT.armed` / `SETPOINT.auto`, the state `STATUS.mode` (MANUAL / AUTO) |
| `link_mixed.csv` | the same link, both ways in one signal (`byte`) and a `dir` column (TX / RX) | step 1 of the panel: *Both - a column says the direction* |
| `sensor_uart.csv` + `sensor.svmsg.json` | a sensor board: `A5 5A`, type, payload, xor8, a footer `0D 0A`, no length byte | framing by a footer |
| `power_uart.csv` + `power.svmsg.json` | a battery controller: `C3 3C`, type, length, CRC-16 Modbus (LSB first) | the repair: a 24-bit voltage, a double, two texts back to back - see below |
| `link_tx_rx_day2.csv` | the same link the next day, the same signal names | a decoding template to try on a second file; two recordings of one channel compared |
| `link.svdecode.json` | the link's decoding template (signals `tx_byte` / `rx_byte`, both structures) | copy it to the structure library: every recording of this link decodes in one click |

## What it shows: the answer planted in the data

- **The first day** - 1829 TX and 1992 RX messages in 30 s; 2 + 2 checksum errors and one broken frame (counted, never
  in the values); RX silent for 1.5 s from 18 s - 18 commands unanswered - then the handshake again; one command sent
  again.
- **The next day** - no dropout, but **five replies 60 ms late** instead of about 5 ms, seven commands lost, two sent
  again. The channel's comparison says it by itself: the first day stands out for its silence and unanswered commands,
  the next day for its late replies.
- **The decoded state** - `STATUS.mode` goes MANUAL → AUTO at 10 s; `SETPOINT.armed` is set from 1 s and
  `SETPOINT.auto` from 10 s. The layout brings two conditions with it - *The vehicle in AUTO*
  (`{STATUS.mode} == "AUTO"`) and *Armed, AUTO commanded* (`{SETPOINT.armed} == 1 and {SETPOINT.auto} == 1`) - that
  hold in the recordings once they are made.
- **The battery controller** - its framing and CRC-16 Modbus are found by themselves, but the proposal reads the
  pack voltage as 16 bits: under load the 16-cell pack sags below 65.536 V and the reading jumps by 65.5 V. In step 3
  make `value_4` a `u24` (scale 0.001, V) and remove the byte after it; in step 2 click byte 4 of the second message (`0x12`) →
  *Text (ASCII) starts here → 8 bytes*, and byte 12 → *to the end*: the serial number `BP16-073` and the firmware
  `FW2.41` instead of one text. `power.svmsg.json` is the answer.

## The tabs

1. **The link's bytes** - TX and RX as the file holds them, and the histogram of their byte values; RX's gap at 18 s
   is visible before anything is decoded.
2. **Both ways in one signal** - `link_mixed.csv`'s bytes with the `dir` lane under them (TX / RX).
3. **Two more devices** - the sensor board and the battery controller, bytes and byte values.
4. **The next day** - the second recording of the link.

## The guide's steps

1. **Find the messages** - the Messages page on `link_mixed.csv`'s byte signal: the direction column splits it into
   TX and RX, and each direction's header, length, type and checksum are found by themselves.
2. **Name the fields** - the structure files beside `link_tx_rx.csv` become each direction's structure, and two
   recordings of named signals are made (*link TX*, *link RX*): the angles, the altitude, the battery, the bits and
   the state, one plot per message; the layout's two conditions now hold.
3. **Make one channel** - the two directions become one channel of requests and replies: the anomalies by kind on a
   time strip (RX silent from 18 s, the commands left unanswered), and the same channel in the next day's recording,
   compared - no silence, late replies. The decoding template (`link.svdecode.json`) is yours to try: copy it to the
   structure library and the next day's file decodes in one click.
4. **Open the report** - the written report: the framing, a table per message type, requests and replies, the two
   days' anomalies compared (`[[messages tx_byte, rx_byte]]`), the decoded MANUAL → AUTO (`[[states mode]]`) and the
   two devices (`[[messages sensor_byte]]`, `[[messages power_byte]]`).

## Try it on your own data

Open any recording with a byte signal (or byte columns) and the **Messages** page lists it with what it found. Name
the fields (step 3), save the structure to the library or the whole set-up as a decoding template, and the next
recording of the same link decodes in one click; `[[messages]]` puts the link in any report. A live link (serial,
UDP, TCP) is read the same way - see [Messages: from bytes to signals](../messages.md#live-listen-to-a-serial-port-udp-or-tcp).
