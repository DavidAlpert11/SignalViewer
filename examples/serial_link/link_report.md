# A serial link, from bytes to signals

**The question:** what was on the vehicle's serial lines, and how did the link differ between the two days?

**The answer:** every frame was decoded and counted (a bad checksum is left out of the values, and counted); on the first day the RX went silent for 1.5 s (18 commands unanswered), on the next there was no dropout but five replies came 60 ms late instead of about 5 ms.

## What is on the line

One vehicle's wiring, recorded byte by byte - nothing but whole numbers 0..255 and their times:

- **The link** between the ground station and the vehicle (`link_tx_rx.csv`): TX and RX in two signals. Opened in
  *Messages*, the framing of each direction is found by itself - TX: header `AA 55`, a length byte, a type byte, sum8;
  RX: `EB 90`, CRC-16 CCITT - and the structure files beside it (`link_tx.svmsg.json`, `link_rx.svmsg.json`) name every
  field: the angles, the altitude, the battery, the bit fields `armed` and `auto`, the state `STATUS.mode`
  (MANUAL / AUTO).
- **The same link, both ways in one signal** (`link_mixed.csv`): a `dir` column says whose byte each one is; step 1 of
  the panel splits it.
- **A sensor board** (`sensor_uart.csv`): no length byte - each message ends with a footer `0D 0A`, xor8 before it.
- **The battery controller** (`power_uart.csv`): CRC-16 Modbus, a 24-bit voltage, a double, two texts back to back -
  the proposal reads the voltage as 16 bits (it jumps by 65.5 V when the pack sags) and the texts as one: a click on a
  byte, or the field's type in step 3, repairs it (`power.svmsg.json` is the answer).
- **The link the next day** (`link_tx_rx_day2.csv`): the same signals - the decoding template `link.svdecode.json`
  decodes it in one click, and the channel compares the two days.

## The link: its messages, requests and replies, anomalies

[[messages tx_byte, rx_byte]]

## The vehicle's state, decoded

The structure files turn `STATUS.mode` into a state (MANUAL / AUTO) and SETPOINT's flags byte into two bits, `armed`
and `auto` - plotted as lanes, used in a condition (`{STATUS.mode} == "AUTO"`), and here, once the recordings are
made (the guide's second step, or *Make the recording* in Messages):

[[states mode]]

## The sensor board

[[messages sensor_byte]]

## The battery controller

[[messages power_byte]]

## What to take from it

- Every message counts: a frame with a bad checksum is left out of the values **and counted** - none is sampled.
- The two days differ, and the channel's comparison says by what: the first day's RX went silent for 1.5 s (18
  commands unanswered, then the handshake again); the next day had no dropout, but five replies came 60 ms late
  instead of about 5 ms.
- A structure saved once - or the whole decoding, as a template - decodes the next recording of the link in one click.
