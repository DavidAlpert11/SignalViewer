---
name: signalviewer-messages
description: Decode bytes into signals with Signal Viewer - a serial link, a UART capture, a pcap, raw binary packets by an ICD layout, a C header or a MAVLink XML, CAN logs with their DBC (candump, Vector ASC / BLF, MF4), and file formats of the user's own via a Python reader. Use when the user has a byte stream, packets, a bus log or a format Signal Viewer does not read yet, or wants message checks (bad checksums, unknown types) in CI.
license: MIT
---

# Bytes, messages and formats of your own

Find the command as the `signalviewer` skill says.

## A byte stream -> messages -> signals

1. Find the byte signal: `signalviewer-cli info FILE --json` - its `kind` is `bytes`.
2. Decode: `signalviewer-cli messages FILE [--signal NAME] [--structure S | --decode T] --json` -
   - `--structure`: a `.svmsg.json`, an `.icd.json` layout, a C header, an ICD table (`.csv`) or a MAVLink `.xml`;
   - `--decode`: a decoding template (`.svdecode.json` - its signals, directions, structures), as saved by the app;
   - neither: the structure saved beside the file, else the one found by itself.
   The answer: messages by type, the bad ones (checksum, footer), the unknown ones, missing by sequence counter.
3. `--out decoded.parquet` writes the signals (one file per stream when several). For CI: `--max-bad N`,
   `--max-unknown N` (exit 1 beyond), `--junit m.xml`.

## Raw binary packets, CAN

- An ICD layout `<name>.icd.json` in the readers folder makes files with its extensions open as
  `<packet>.<field> [unit]` - fields with type, offset, scale, unit, enum, bits. `signalviewer-cli readers` shows the
  folder; only with the user's OK write an example there (`readers --example-icd`).
- CAN: a `.log` / `.asc` / `.blf` / `.mf4` opens with every `.dbc` next to it or in the readers folder; signals are
  `<Message>.<Signal> [unit]`. Nothing to run: `info` lists them.

## A format of the user's own

A Python file in the readers folder (`~/.signalviewer/readers`) with `@reader(extensions=[".kv"])` returning
`{"time": t, "signals": {...}, "labels": {...}}` makes Signal Viewer read it everywhere (app, CLI, Python). Write it
with the user (it runs their code), then check it with `info`.

## Try it

```bash
signalviewer-cli messages examples/serial_link/link_tx_rx.csv --decode examples/serial_link/link.svdecode.json
signalviewer-cli info examples/can_bus/vehicle.log --match "*Speed*"
```

## Tell the user

How many messages of each type, how many bad or unknown and where the first was, and the file of signals written.
