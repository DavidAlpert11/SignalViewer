---
description: "Decode a raw serial, UDP or TCP link from bytes to signals: the messages found by themselves, their fields named, a structure saved, the channel's anomalies counted."
---

# Messages: from bytes to signals

A serial port, a radio or a bus is often recorded **byte by byte** - one signal of whole numbers 0..255, or a
logger's columns `byte_0 … byte_N` with one message per row - or as a receiver's raw text (`$GPGGA,…`). Signal
Viewer finds the messages in it, says what it found, and - with a **structure** that says what each message
holds - turns them into a **recording**: each value a signal, with its own times, ready for plots, the map, Compare
and the report.

## The Messages panel - one place for all of it

**Messages** on the left (beside *Investigate* and *Report*; Ctrl+K → *Messages*) holds everything about messages:

- **Byte streams** - the bytes in the open files, found by themselves (a signal of bytes, byte columns, a link
  recording) or as you defined them, each with its messages at a glance: its count in one wording used everywhere (*1,830
  found: 1,827 good, 2 bad checksum, 1 broken* - by the stream's structure once it has one), the header, the
  checksum, each message type and its rate. Click one to open it: what it carries, its structure and the actions -
  **Plot the messages**, **Make the recording**, **Add to the report** (`[[messages <its name>]]` in the report - above its
  closing *Summary* / *Conclusions* when it ends with one, else at the end; the definition kept).
- **Logs with messages** - every message type of the open logs and recordings - MAVLink `.tlog`, ArduPilot `.bin`,
  PX4 `.ulg`, a link's recording, a recording made from messages - with its fields, how many and how often. A click
  plots that message's fields in a new tab.
- **Running now** - a link being listened to, MAVLink being received (started and stopped in *File ▾ → Live links and settings…*): bytes,
  messages and the rate.
- **Structure library** - NMEA 0183 built in, your structures (`.svmsg.json` files in `~/.signalviewer/structures`;
  *Open the folder* to copy one to a colleague or add one) and the ICD layouts of the readers folder (`.icd.json`,
  the same packets read as a structure). Offered in the panel (*From the library…*) and in *File ▾ → Live links and settings…* (*The messages*).

![The Messages panel: a serial link's two byte streams with their message types and rates, a flight log's message types, the structure library](images/55_messages_panel.png){ .sv-shot loading=lazy }

Right-click a byte signal in the list (or select the byte columns) → **Decode as messages…** opens the panel on it.
**Add a stream** at the top of *Byte streams* does the same for any signal of the open files - another TX, another
link - with the signals named like bytes (`byte`, `rx`, `tx`, `raw`…) first.

Each stream's **⋯**: *Fold*, *Save as a decoding template…* (below), *Start over* (what was defined forgotten, the editor back to what the app finds),
*Forget the definition* (a stream the app found by itself stays listed) or *Remove from the list* (a stream added by
hand). They ask first and are one *Undo*. A recording already made from the stream stays open, but it is not made
again when the session opens.
A link recording (`.svraw`) opened without its structure says so, with a button to the panel.

## From the raw signal to the variables - four steps

Open the stream in the panel (click it, or right-click the byte signal → **Decode as messages…**). It opens on four
numbered steps; each says what to do, and steps 2 and 3 follow every change at once.

### Step 1 - what the signal carries

| Choice | When | Example |
|---|---|---|
| Only TX / only RX | one direction in one signal | `tx_byte` |
| Both - a column says the direction of each byte | one signal with both ways, and **any column beside it with 2 to 32 values** (`dir` = TX / RX, a node address 5 / 9 / 12, a port...); choose it, then which of its values is TX and which is RX (each value shown with how many samples have it). Bytes with the column's other values are in neither direction - the panel says how many | `byte` + `dir` in `link_mixed.csv` |
| TX and RX - one signal each | two signals selected | `tx_byte` and `rx_byte` in `link_tx_rx.csv` |

With two directions, steps 2-3 are looked at for each (the TX / RX switch at the top of step 2); step 4 makes both.
When the answer is certain - a definition kept in the session, two signals as TX and RX, a direction column whose
texts say TX and RX, a signal named `tx…` / `rx…` - the step is one line (*Both ways - dir: TX = TX (0), RX = RX
(1)* · **change**), so step 2 starts at the top.

### Step 2 - find the messages in the bytes

The app looks for **byte patterns that repeat** and proposes the message's template by itself - nothing to press:

- **Repeating patterns** - the sequences of 2-4 bytes that recur, with how often: the header (`EB 90 · header`), a
  message's start (the header and the type / length bytes that always follow it), the footer (`0D 0A · footer`) and
  any other. Click one: **Use as the header** or **Use as the footer** - the template is proposed again around it.
- **By the time** - when the stream pauses between messages (the line quiet longer than between a message's own
  bytes, or bytes stamped one time per packet), a header comes right after a pause and a footer right before one. The
  app uses that to tell them apart - from the bytes alone a recording that starts inside a message frames as well from
  its footer as from its header. Each pattern's tooltip says how often it comes right after / right before a pause,
  and a pattern that is not the header or the footer yet is marked *starts a message* / *ends a message (by the
  time)*. A stream sent back to back with no pauses: the time says nothing, and nothing is read from it.
- **The template in one line** - `Each message: header EB90 · length byte at 3 (message = it + 6) · type byte at 2 ·
  checksum crc16ccitt · footer -`.
- **The frame, under that line** - the one place where it is set by hand: *Kind* (binary / text sentences), *Header
  (hex)*, **Length** (at byte, message = it + …, its size in bytes; or *always N bytes*), **Type** (at byte, its
  size), **Checksum** (the scheme, from byte, to byte), *Footer (hex)*, *Stuffing*. The line, the coloured bytes and
  the counts follow every change; a header that is not hex is marked and the step says so. When the stream itself is
  read with a forced header (*A message starts here*, an older session, a decoding template) a line says it, with
  **find it by itself again**.
- **The first messages byte by byte**, each byte coloured by what it is: header, length, type, a value (field),
  checksum, footer - grey: not described yet. **Click a byte to say what it is**: *The header is these bytes*, *The
  length byte*, *The type byte*, *The footer: from here to the end*, *A value starts here* (8 / 16 / 32-bit, signed or
  not, LSB first or MSB first, float, double - each choice shows the value it reads there), *Text (ASCII) starts here*
  (to the end of the values, or 4 / 8 / 16 bytes) or *Not a value*. A type byte proposed where there is none: *Not the
  type byte* - one kind of message, the clicked message's values kept.
- **Hex · Dec · ASCII · Hex + ASCII** (above the bytes) - each byte as hex, as a number, as its character, or hex with
  the character under it. Point at a byte: what the bytes from it read as - 16 / 32-bit LSB and MSB first, float,
  double, text - before anything is defined. A text stream (`$GPGGA,…`) shows each sentence's parts
  between the commas; click a part to make it a field (number, text, latitude, longitude, time of day).
- When no message is found yet, the stream's first bytes are shown: click the byte where a message starts.
- Below: **the whole stream by this template** - *1,830 found: 1,827 good, 2 bad checksum, 1 broken*, and how many
  are of types not described (every message counts; the list on the left and the report say the same). A template
  that finds nothing says what happened and what to do - *No message starts with 12 34: set the header in step 2
  (click the byte where a message starts), or use Propose again*. **Save the messages as a table…** writes every message as a CSV
  row: its time, message, id, length, status (ok / bad / unknown) and its bytes in hex (as sent) - the bad ones too.
- **Find bytes**: a byte pattern in hex, `??` for any byte (`EB 90 A0 ??`), looked for in the whole stream - how many
  places, how regularly they come (the usual interval and the share at it), the message each one is in (or a bad
  message, or outside any), and the first places with the bytes around them.

![The Messages panel's steps: the repeating patterns with the header first, the first messages byte by byte coloured by role](images/56_messages_steps.png){ .sv-shot loading=lazy }

### Step 3 - the variables in each message

Each message's values in the first messages, read with the template - a wrong byte order, offset or scale shows at
once - and the messages' fields as a **form** (the frame itself is set in step 2) or the whole template as its
**JSON**: name the values, fix a type, the byte order
(LSB / MSB first), a scale, an add, a **formula** on the raw value `x` (`x*0.01 - 40`), a unit. A value of several
bytes is one field: 2 bytes LSB or MSB first (`u16` / `i16`), 3, 4, or 8 for a double (`f64`); text is `ascii` with
its length in bytes. The proposal guesses each value from how it moves from one message to the
next - a 16-bit value **LSB first or MSB first** (whichever reads smooth), **signed** when it crosses zero, a 32-bit
integer, a 32-bit float, a **double** (8 bytes), **text** (3 or more printable characters), a counter (8 or 16-bit), flags,
else a byte - and names it by place (`value_4`, `b10`). Text sentences
(`$…,…*HH`) are proposed as **NMEA** - the sentences it knows with their fields, any other sentence's fields by place.

In the form each message is a card - its id and name, how many fields, ▾ to fold it - and each field one row: name,
byte (or index), type, byte order, unit, then its conversion (`ƒ`, or what it is: `×0.01 -40`, a formula) that opens
the scale, add and formula under the row, and its own **✕**. A field removed comes back with *Undo* in the notice; a
whole message goes only from its own 🗑, after a question that says how many fields go with it.

- **Propose again** - forget the edits and propose from the stream.
- **From the library…** - NMEA 0183 (built in: GGA, RMC, VTG, GSA, GSV, GLL, ZDA), yours, an ICD layout - or
  *A structure file…* anywhere on the disk.
- **Save to the library** - under a name, as a `.svmsg.json` file, for the next recording or a live link.

### Step 4 - make the recording

- **The messages in the stream** - every message with how many times it came and its share of the stream, the most
  first (a histogram of the messages), the types the structure does not describe yet too (*type 0x20 - not described,
  step 3*). Untick a message to leave its values out of the recording - it is still counted and still in the order.
  **Plot** beside a message puts its variables in a tab of their own, a plot per variable (the recording is made first
  when it is not yet).
- **Which message passed when** - the recording has a signal `message`: at each message's time, its name (a state, like
  a flight mode). Its tab shows it as a lane under every plot - the messages in order; zoom in to read each name. Like
  any signal it can be plotted, compared, exported or used in a condition (`message == "MSG_A0"`).
- **Make the recording** - the values become a recording of their own (*rx_byte - messages*), plotted one plot per
  message, in the file list like any opened file: plots, Compare, the map, the report. With two directions one click
  makes both (a direction not looked at yet is made with the template the app proposes) and the line under the
  buttons says each: *TX ✓ "byte TX - messages" - 38 signals · RX ✓ …*. The new tab opens and the Messages page
  becomes the panel beside the plots, the stream still open at step 4. The button waits while step 2 finds no good
  message. The definition is kept in the
  session: opening the session makes the recording again.
- **Each message's timing (1.43)** - the recording also has, per message type, under `<message>.timing`: **duration**
  (its first byte to its last - header to footer - the time it took on the line), **interval** (since the previous
  message of the same type: its rate and jitter), **gap_before** (the line's silence before it, since the previous
  frame's last byte, of any type) and **bytes** (its length) - for every message, from the bytes' own receive times
  (a capture that stamps a block of bytes at once gives a duration of 0). **Message timing** opens a tab of
  histograms - per message type, how long it took and its interval; the others are in the Data list for any plot, a
  condition (`MSG_A0.timing.duration > 0.002`) or Checks. The report's table per type has the duration (median /
  longest) beside the jitter.
- **The sequence counter and the device's time** - a field's *ƒ* menu says what it is: *a value*, *the sequence
  counter* (+1 each message of its type, wrapping at its width - 8, 16, 32 bits) or *the device's time* (its own clock;
  one count = 1 ms, 1 µs... found by itself). A proposed structure marks both by itself (a clock only when it follows
  the receive time and never runs ahead of it - an angle that ramps at the same rate is not taken for one). The
  recording then has `<message>.timing.lost` (the messages missing before each one) and `<message>.timing.delay` (how
  much later than the quickest each message came from the device); step 4's list says *counted by seq: 4 missing, 1
  repeated* and *device time: delay up to 4.2 ms, clock drift 20 ppm* (the device's clock against the capture's), and
  *Message timing* adds their plots.
- **What the timing shows** - step 4's list of messages says beside each one, from all its messages, what the time
  between them shows: **one rate** (every 20 ms, with its jitter - one narrow hump in the interval histogram), **two
  rates** (a while at one, a while at the other), **bursts** (n messages a short time apart, every so long - a short
  hump and a long one), or **no steady rate** (sent when something happens); and the **gaps** at whole multiples of
  the period, with how many messages are missing in them. The same words are on each interval histogram of *Message
  timing* (and its caption in the report). The serial-link example opens the RX timing in its second step.
- **Save as a file (CSV, Parquet, MAT, HDF5)…** - the recording's values written as a file the app (or anything else)
  opens like any input.
- **Plot the messages** - a tab of the stream itself: the bytes, the message type, the length, the interval,
  checksum good / bad, and with both directions the reply latency.
- **Add to the report** - `[[messages <its name>]]` in the report (above its closing *Summary* when it has one, else
  at the end): the framing, a table per message type,
  the order, rates, gaps, requests and replies, the handshake; a stream of NMEA-like text gets the same table by
  sentence id (`GNGGA`, `GPGSV`…) with the sentences whose checksum is wrong (see
  [Writing a report](reports.md#messages-in-a-byte-stream)). *Report → Ready reports → Automatic report* writes it all (its *Messages* section).

## A communication channel: patterns, anomalies, similar files

A link has more in it than its messages' values: a **header**, a **length** or **type** byte and a **checksum** in
every message, **requests** answered by **replies**, a **handshake** that opens the link. Signal Viewer finds these
by itself and then reads what breaks them.

**At a glance in the list.** Each stream in *Byte streams* says at once how many anomalies it has (⚠ *18 anomalies
(6 capture)*, or ✓ *No anomaly found*; its tooltip lists the kinds) - one file by itself, before anything is opened.

**One channel from TX and RX.** Both directions in one signal with a direction column are split by themselves (step
1 says which value is TX and which RX). When TX and RX are **two signals**, the list offers them as one channel of
requests and replies:

- by their **names** in one file (`tx_byte` / `rx_byte`, `uplink` / `downlink`, `cmd` / `tlm`…);
- because one **answers** the other (a reply echoes its request's id, or a handshake) - whatever their names, in one
  file or in **two files** (two loggers on one link);
- with **two clocks**: when the two files' clocks disagree, hardly any request reads as answered in time - but the
  echoed ids still pair them, at one steady delay. The offer says how far apart the clocks look, and the channel
  then says it again with **Move <file> by … s** (the file's own time offset, with *Undo*).

**Make one channel** keeps the pair in the session at once (one *Undo*); the same pair of names in several files is
offered once - **Make one channel in each**. Any other two signals, from any open files: **Add a stream → TX and RX**.

**The channel** follows the four steps of a stream (folded until step 2 has found the messages, then open). With two
directions its first line is **Reply within (s)** - how long a request waits for its reply before it counts as
unanswered (0.5 s when empty; a slow device: give it more), kept with the stream. It leads with what breaks the link's patterns:

- **The anomalies**, counted on **every** message, with *Whose:* (below) and a chip per kind with its count:

| Kind | What it means |
|---|---|
| Bad checksum | the message's checksum fails |
| Broken frame | a message broke off (its length ran past the next header); the bytes up to the next header are lost |
| Wrong length | a message of a length its type never has otherwise (≥ 90 % of the type share one length) |
| Unknown type | a type the structure does not describe (once a recording was made from it); before that, a type seen once or twice in ≥ 200 messages that is not a handshake step |
| Counter skip | a byte that counts up by one from message to message of a type (≥ 90 %) jumps (messages lost) or repeats (one sent again). A step next to a bad message or across a silence is that anomaly's, not counted twice |
| Silence | a type sent on its own clock is silent for more than 3 × its period |
| No reply | a request whose reply never came (within 0.5 s) |
| Sent again | a request sent again before its reply came |
| Late reply | a reply far later than usual: over the median + 6 × the median deviation, and over twice the median |
| Reconnect | the handshake again after the first one |
| Handshake differs | a handshake whose steps differ from the first one (a step missing, out of order) |

  A **time strip** draws each anomaly in a lane of its kind - several in one pixel make one taller mark whose
  tooltip says how many, so none is left out. A click on a chip shows only that kind; a click on a mark, or on a row
  of **the list**, puts the cursor there on the plots. **Plot the messages** adds an **Anomalies** plot: the count so
  far, a step at each one, under the data on the same time axis.
- **What repeats beyond the content** - one line (*header AA 55 / EB 90 · 3 kinds of request answered by a reply · a
  handshake of 4 steps (2 ×)*); a click opens it: each direction's header, how its length is known, the type byte,
  the checksum; each request → reply pair (paired by an id the reply echoes, or by the next reply), how many were
  answered, the mean and the longest reply time; the handshake's steps and each time it came.
- **The same channel in the other open files** with the same signals, read the same way and **by itself** (up to
  eight files; more: *Compare with similar files*): a row per file with a small strip of its anomalies over its own
  time, a bar for each count, each count against this file's (more in red, fewer in green), a count far above the
  other files' (over twice their median and 3 more) marked ⚠ - and **what differs between the files**: the file that
  stands out, a message type only one file has (or one file lacks), a type's rate more than a fifth off the others',
  a reply time more than half off, another header, checksum or framing. The report's `[[messages]]` adds the same
  table and the same list (with one file: the channel's anomalies by kind and cause).

A lost reply is also a step missing from the reply's own sequence number, a retry repeats the request's: the counter
says so too - each kind is what that part of the link saw.

![The channel on the Messages page: every anomaly by kind and whose it is on a time strip, and the second recording of the same link compared by itself](images/58_channel.png){ .sv-shot loading=lazy }

### The link's, or the sniffer's?

A recording made by a **sniffer** (a tap on the line, a logger beside the devices) can have glitches of its own: a
byte misread, a message missed, a moment not captured - while the bytes between the devices were fine. The recording
holds only what the sniffer saw, so the app reads the **link's own behaviour** around each anomaly and gives it a
cause (*Whose:* above the strip; a click shows only that cause):

| Cause | When | Drawn |
|---|---|---|
| **the link's** | the link shows it: the request was sent again, no reply came until the handshake came again, a silence where the device's own counter stopped (it did not send), a late reply, a reconnect | solid |
| **likely the capture's** | the link shows the bytes were fine: a request captured with a bad checksum was **answered** (its id echoed), a request missing from the capture has its **reply**, a broken frame got a reply, through a silence the device's **counter ran on** (it kept sending; the replies missing then follow that silence) | hollow |
| **no effect seen** | nothing reacted - the link carried on as if nothing happened. Most likely the capture's too (the pattern went on despite the anomaly), but the recording alone cannot prove it, so it is said apart | faint |

The list gives each anomaly's cause and why; the chips say how many of each kind are likely the capture's; the
Messages list, *Compare with similar files* and the report's table count the three causes.

## Decoding templates (1.40)

A structure says what is inside each message; a **decoding template** keeps a whole stream's set-up, so the next
recording is decoded in one click: which signals carry the bytes (by name), TX / RX or a direction column and its
values, each direction's structure, and the messages left out.

- **Save:** a defined stream's ⋯ → *Save as a decoding template…* (its structures made, its signals in one file). It is
  written as `<name>.svdecode.json` in the structure library's folder - a file to copy to a colleague.
- **Use:** a file with the same signal names is offered the template as it opens (a note with **Decode**) and at the
  top of the Messages page. *Decode* defines the stream (one Undo) and makes a recording for each direction.
- **Beside the recording:** a `.svdecode.json` in the recording's own folder is offered too (before the library's) -
  the template travels with the files it was made for.
- **In a layout template:** a template saved from the tabs keeps the streams defined on its files; opened on the next
  file with the same signal names, it decodes them and makes their recordings by itself.
- The library lists the decoding templates under the structures (*Decoding templates*); a broken file is listed with
  what is wrong.

## The structure file

### A binary structure

```json
{"kind": "binary", "name": "Vehicle -> ground", "header": "EB90",
 "length": {"offset": 3, "add": 6},          "type": {"offset": 2},
 "checksum": {"scheme": "crc16ccitt", "from": 2},
 "messages": [
  {"id": 160, "name": "ATTITUDE", "fields": [
    {"name": "roll",  "offset": 4,  "type": "i16", "endian": "be", "scale": 0.01, "unit": "deg"},
    {"name": "yaw",   "offset": 8,  "type": "u16", "endian": "be", "scale": 0.01, "unit": "deg"},
    {"name": "alt",   "offset": 10, "type": "i32", "endian": "le", "scale": 0.01, "unit": "m"}]},
  {"id": 161, "name": "STATUS", "fields": [
    {"name": "mode",  "offset": 10, "type": "u8", "labels": {"1": "MANUAL", "2": "AUTO"}},
    {"name": "armed", "offset": 11, "type": "u8", "bits": [0, 1]}]}]}
```

- Offsets count from **0 at the header's first byte**.
- `length`: the frame's length = that byte + `add` (no length byte: `"size"` for all, a `"size"` per message, or a
  footer it ends with). A length of 2-4 bytes: `{"offset": 2, "size": 2, "endian": "be", "add": 4}` - a 2-byte one,
  either order, is found by itself (frames longer than 255 bytes); in step 2's frame, *size (bytes)* in the Length box.
- `footer`: fixed bytes every message ends with, in hex (`"0D0A"`, `"03"`). A message whose end is not its footer is
  broken (left out, counted); without a length byte or a size, a message ends at its footer. A checksum sits just
  before the footer. The app proposes a footer when every message ends with the same bytes.
- `stuffing`: a link whose packets sit between delimiters, with escapes for the bytes that look like them -
  `"slip"` (C0 between packets, DB DC / DB DD for C0 / DB), `"hdlc"` (7E flags, 7D x for x ^ 20: PPP, many radios),
  `"cobs"` (00 between packets). The stuffing is undone first and every packet is a message: no header, length or
  size is needed (offsets count from 0 at the packet's first byte, the bytes as sent). Found by itself, or chosen in
  step 2's frame (*Stuffing*; and `stuffing slip` in `[[messages]]`). A packet whose stuffing is broken (an escape with
  nothing valid after it, a COBS chain that runs past its 00) is a broken message, counted.
- `type`: the byte that tells the messages apart (`id` is its value); a 2-byte id: `{"offset": 4, "size": 2,
  "endian": "be"}`.
- `when` (on a message): one id with several layouts, chosen by a mode byte - `{"id": 258, "name": "POS", "when":
  {"offset": 6, "value": 1}, ...}` and `{"id": 258, "name": "STAT", "when": {"offset": 6, "value": 2}, ...}`; a message of
  the id without `when` is the usual layout. In the form: *if byte … = …* beside the message's name.
- `count` (on a field): an array - `{"name": "snr", "type": "u8", "offset": 7, "count": "n_sats"}` repeats it as many
  times as the field `n_sats` says (or a number: `"count": 4`), `stride` bytes apart (its size by default). Each
  element is a signal of its own (`snr[0]`, `snr[1]`…), empty in a message that has fewer. In the form: *ƒ ▸ Repeats*.
- `role` (on a whole-number field): `"counter"` - the sequence counter, or `"time"` - the device's clock (`tick`: the
  seconds of one count); see *The sequence counter and the device's time* above.
- `checksum`: in the last 1, 2 or 4 bytes, over the bytes from `from` up to it (or up to `to`, counted from the
  message's start, when a few bytes between are not covered) - `sum8`, `xor8`, `negsum8`, `notsum8`, `fletcher16`
  (as UBX) and the common CRCs, each found by itself: `crc8`, `crc8maxim`, `crc16ccitt` (CCITT-FALSE, MSB first),
  `crc16xmodem`, `crc16kermit`, `crc16x25`, `crc16modbus`, `crc16arc` (LSB first), `crc32`, `crc32c`. Any other CRC
  by its parameters - in the form, *Checksum ▸ CRC by its parameters…*:
  `{"scheme": "crc", "width": 16, "poly": "0x3D65", "init": "0", "refin": false, "refout": false, "xorout": "0xFFFF",
  "order": "big", "from": 3}` (width 8, 16 or 32; `order` the bytes on the wire: `big` = MSB first). A message whose
  checksum fails is left out and counted.
- Field types: `u8 i8 u16 i16 u24 i24 u32 i32 f32 f64` (f64: a **double**, 8 bytes) and `ascii` (text of `size` bytes -
  up to a NUL; a recording's text value, like a flight mode); `endian`: `le` = **LSB first** (little-endian), `be` =
  **MSB first** (big-endian). The value = raw × `scale` + `add`, or a **`formula`** on the raw value `x` - any formula
  the app knows: `"x*0.01 - 40"`, `"(x - 32) / 1.8"`, `"where(x > 32767, x - 65536, x)"` (then scale and add are not used); `bits: [first, how many]` takes bits out of it;
  `labels` gives text to values.

### Imported from the definition you have

Step 3's library menu, *Import a definition (C header, ICD table, MAVLink XML)…*, reads the messages from the file
the protocol is already written in:

- **A C header** (`.h`) - every `struct` is a message, its fields in order (packed: no padding), `uint8_t mode : 3`
  bit fields in their byte, `char name[16]` as text, `float q[4]` as an array, a struct inside a struct as
  `outer.inner`. The id: `#define <NAME>_ID 0x20` (or `MSG_<NAME>`, an enum constant) or a `// id: 0x20` comment on the
  struct. A struct named like a header (`frame_header_t`) frames the rest: its `len` / `length` field the length, its
  `id` / `type` field the type, a `#define ..._SYNC 0xAA55` the header (as written: the bytes on the wire).
- **An ICD table** (`.csv`, `,` `;` or tab) - a row per field; the columns by their names in any order: message, id,
  field (or signal / name), offset (or byte), type (`uint16`, `int32`, `float`, `u8`...), scale (factor), add (bias,
  offset value), unit, order (LSB / MSB, le / be), count.
- **A MAVLink definition** (`common.xml` and the like) - every `<message>` in MAVLink's wire order (largest type
  first, the `<extensions/>` after), `char[N]` as text, arrays, enums as labels; the frame (MAVLink 1 `FE`, or 2 `FD`
  with its 3-byte id and the trailing zeros it drops - read as 0) and its CRC with each message's *crc_extra*, so a
  corrupted message is counted like any bad checksum. MAVLink 1 when the frame found starts with FE.

What the file does not say - most headers and tables say nothing of the frame - comes from the frame the app found (or
yours): its header, length, type and checksum stay, the fields are moved to after its payload's start. A message
says what was assumed (*the fields start at byte 4*) and what is still missing.

### A text structure (NMEA and the like)

```json
{"kind": "text", "name": "NMEA 0183", "start": "$", "sep": ",", "checksum": "nmea",
 "messages": [
  {"id": "GGA", "name": "GGA", "fields": [
    {"name": "time", "index": 1, "type": "hhmmss", "unit": "s"},
    {"name": "lat",  "index": 2, "type": "lat", "hemi": 3, "unit": "deg"},
    {"name": "lon",  "index": 4, "type": "lon", "hemi": 5, "unit": "deg"},
    {"name": "alt",  "index": 9, "type": "number", "unit": "m"}]}]}
```

- A sentence starts with `start`, ends at the end of its line (or at `end` when given, e.g. `"#"`), and its values are
  separated by `sep`; `index` is a value's place (the sentence's
  name is 0); `"checksum": "nmea"` checks `*HH` (a sentence that fails is left out and counted).
- A message's `id` matches the sentence's name whole or without its two-letter talker: `GGA` reads `$GPGGA` and
  `$GNGGA`.
- Types: `number`, `int`, `text` (text values), `lat` / `lon` (`ddmm.mmmm` / `dddmm.mmmm` with the hemisphere's
  place in `hemi` - S and W negative), `hhmmss` (seconds of the day), `ddmmyy` (days since 2000-01-01).
- The time of a sentence is the time of its first byte in a recorded stream; in a `.nmea` file, its own time field
  (a sentence without one takes the last seen).

## Captures and raw dumps

A **`.pcap` / `.pcapng`** (Wireshark, tcpdump) opens as a recording of bytes: each UDP or TCP stream is one signal,
named by its ports (`udp 14550>14555`; with the addresses when two hosts use the same ports), each byte at its
packet's time - the Messages panel then finds the messages in it as in any byte signal. Ethernet, VLAN, Linux
"cooked" and raw IP captures are read; other packets (ARP and the like) are counted in the load report.

A **raw dump** - `.raw`, `.dump`, or a `.bin` that is not an ArduPilot log - opens as one signal `byte`. It has no
times, so the bytes are timed as a 115200-baud line would send them (the load report says so); the order of the
messages and their counts are exact, their times are not.

## A raw NMEA file

A **`.nmea`** file opens like any recording: its sentences by the NMEA structure, the time from their own clock -
`GGA.lat`, `GGA.lon`, `GGA.alt`, `RMC.speed`, `GSA.hdop`… - and its position is a track on the map. A sentence with
a wrong checksum is left out; one the structure does not know is counted (the load report says which).

![A GPS receiver's raw NMEA opened as a recording: the track on the map, the fix status as a lane above it](images/54_gps_nmea.png){ .sv-shot loading=lazy }

## Live: listen to a serial port, UDP or TCP

*File ▾ → Live links and settings…* → **Connect a link** (the messages, then the connection):

| Connection | Means |
|---|---|
| `COM5`, `/dev/ttyUSB0` + baud | a serial port (UART) - with pyserial installed |
| `udp:127.0.0.1:5600` | listen on a UDP port of this PC (the default) |
| `udp:0.0.0.0:5600` | the same from other computers too: every network interface |
| `tcp:192.168.1.10:4001` | connect to a device or a serial-to-network server |
| `tcpin:127.0.0.1:4001` | wait for a program on this PC to connect (`0.0.0.0`: a device on the network) |

Choose **the messages**: a structure of the library (NMEA 0183, yours, an ICD layout), a structure file
(`.svmsg.json`), a structure kept in this session, or *bytes - decode them later*. **Listen**: what comes in is recorded to a file in the
recordings folder (`link-<date>-<time>.svraw` - each chunk with its receive time, the structure beside it as
`.svmsg.json`), and as soon as the first bytes arrive the app opens it and follows it live: the messages' signals
grow on the plots and the map as they come; a pill beside **Live** shows the link while it runs, and its card names the
file with *Show in folder* and *Copy the path*. While a link is connected live mode does not stop by itself, and the
recording's data quality is judged when the link stops. Nothing is ever sent. **Stop** keeps the file - a recording like any
other: open it again, compare it, export it (*Export recording*: CSV, Parquet…), put it in a report.

To try it without a device, the examples' streams can be played over the network in real time:

```bash
python tools/send_link_demo.py                          # the sensor board -> udp 127.0.0.1:5600
python tools/send_link_demo.py --what nmea              # the GPS receiver's NMEA
python tools/send_link_demo.py --what tx --to tcp:0.0.0.0:4001   # serve TCP; the app connects to tcp:127.0.0.1:4001
```

then *Listen* on `udp:127.0.0.1:5600` with `examples/serial_link/sensor.svmsg.json` (or NMEA 0183).

## The examples (Help → Examples → Bytes, messages and buses)

| Example | What it shows |
|---|---|
| **a serial link, from bytes to signals** ([its page](examples/serial-link.md)) | one vehicle's wiring byte by byte, on a prepared layout with its report: the link's framing found by itself (TX: header AA 55, a length byte, sum8; RX: EB 90, CRC-16), both ways in one signal with a direction column (`link_mixed.csv`), the structure files (`link_tx.svmsg.json`, `link_rx.svmsg.json`: angles MSB / LSB first, a 32-bit altitude, a float, the bits `armed` / `auto`, the state `STATUS.mode`), a sensor board with a **footer** (`sensor_uart.csv`, xor8), a battery controller to repair by clicking bytes (`power_uart.csv`: CRC-16 Modbus, a 24-bit value, a double, texts), the next day's recording decoded by a decoding template (`link.svdecode.json`) and compared - a handshake, commands and their ACKs, lost ones, retries, a dropout, late replies |
| **a GPS receiver under a bridge** ([its page](examples/gps-nmea.md)) | `city_drive.nmea` opens as a recording at once (the track coloured by HDOP, the fix lost for 4 s, the position jumping when it comes back, its checks beside it); `city_drive_uart.csv` is the same receiver byte by byte - open it in *Messages*: step 2 proposes NMEA and reads the maker's own `$PRCVS` by place. |
| **a CAN bus with its DBC** ([its page](examples/can-bus.md)) | a car's candump log decoded by the `.dbc` beside it: named signals with units, value tables as states, a multiplexed message, Motorola byte order, a wheel-speed dropout found by the requirements; see [CAN log viewer with DBC](can-log-viewer.md) |

The channel's last step of the serial-link example (its next-day recording) shows the same; the older `examples/channel/link_run1.csv` and `link_run2.csv` (no longer a menu entry; open them with *File → Open*) are one
link recorded twice with every kind of anomaly injected (the generator's table:
`backend/svcore/example_data/make_channel.py`): 23 in the first, 42 in the second, with the sniffer's own glitches beside the link's (a misread request that was
answered, a request missed with its reply there, an RX dropout through which the device's counter ran on): make one
channel, compare the two, write the report.
