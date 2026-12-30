# The whole app, wow (owner, 2026-12-24): what code and tests point to

**THE RULE (owner)** and **How he really works** are in `OWNER.md`. The plan, the building table (WA-1 - WA-15) and the rest: `git show 087c21c:docs/dev/WOW_APP.md`.

## A newcomer's file (2026-12-25): the finders that came of it, measured

A pump engineer's own Excel file: he found by eye what the app had not said. Each finder is general (values and units only) and measured before it went in; the tests keep the numbers (`backend/tests/test_frozen.py`, `test_worth_knowing.py`, `test_firstchange.py`).

| Finder | False alarms | Planted, found | Over the examples (129 recordings, 2,042 signals) |
|---|---|---|---|
| A sensor that froze (`svcore/frozen.py`): one value, or one short pattern, 8 times longer than it ever held | 0 of 6,900 (noise, walks, waves, steps, integers, counters, ramps that arrive, limits, coarse readings) | 392 of 400, at the moment it began | none |
| A level that changed and stayed (`svcore/worth_knowing.py`) | 0 of 7,500 without one | none up to 5 times its noise, 63 % at 8, 96 % at 15, all at 40 | 2 at first, both one step of a coarse reading (a battery's %, a temperature read to 0.5): left out since |
| One quantity in two units (`worth_knowing.py`) | 3 of 3,000 unrelated pairs at one level | 2,931 of 3,000 | true pairs in flight logs and NMEA only (rad/s and deg/s of one gyro): not said there, those formats write both by definition |
| *What changed?*: a slow drift that goes on is not a change | 0 of 60 (it was 36) | 58 of 60 steps of ten times the noise on a drift | the investigate example as before |

The report's builder had written a rule of his own for a sensor frozen to the end; on one bench (600 plants) this one found 197 of 200 held to the end, 197 of 197 held for a while and 194 of 200 repeating patterns, his 150, 0 and 0, both with no false alarm in 6,900. This rule stayed (`svcore/frozen.py`), his `frozen_end` went; his guard stayed: where most other signals stopped too, the machine came to rest. Both feed the one list, `app/departures.py`.

Not looked for, and said so on the screen: a slow drift, a wrong scale, a smooth line (no noise) that stops.
