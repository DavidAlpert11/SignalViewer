# newcomer - Maya, pump bench, one CSV, "was Monday's test OK?"
Pictures: `lab/newcomer/`. v1.62.0, English, light, 1440x900. Minutes are my estimates.

## 1. My path
| Step | What happened | Lost |
|---|---|---|
| Start (`01_start`) | A tour I did not ask for covers the "Drop data files" text. It stays on top of the Open dialog too (`02_open`). | 0.5 |
| Open my file (`04_opened`) | **Refused**: "The column taken as the time holds no numbers or times. Open the file with another column as the time". | 1 |
| Import options (`05_import`) | The preview looks perfect: names, units, `21/12/2026 09:14:03.000`. I chose Time column = Time: same error (`07_after`). The toast then vanished, with its *Import options* button. | 3 |
| Header row = 1, a guess (`08_hdr1_after`) | Opens. Signals are now called `rpm, bar, bar_1, degC, l/min, A, -`. My dates are gone; it says "8,999 s". | 3 |
| Time = Speed, as the error advises (`14_speed_as_time_after`) | Right names, but rpm is the clock and rows are sorted by speed: healthy-looking nonsense. | 2 |
| Header row = 1 again, *Quick look* (`16_quick`, `20_ql2`) | Very good: the outlet-pressure drop is visible at once. | 0 |
| Zoom, read, two signals, PNG (`19_zoom`, `22_plotmenu`, `Plot 1.png`) | All worked first time. | 1 |
| Automatic report (`26_auto`) | Only the flow dropout "stands out". | 1 |
| Reload / second start (`28_reload`, `29_nextday`) | Reload restores all; next day, one click on *Recent*. | 0 |

**Goal: half reached.** Opinion: most would go to Excel at the refusal. By eye I concluded: a drop in outlet pressure, and from about 4,000 the pump gets worse. I would have told my boss "an 11-second drop, 85 minutes in".

**What is in the raw file** (Python, afterwards): Monday 21/12/2026, 09:14:03-09:29:02.9, 10 Hz, 9,000 rows, no time gaps.
| | Truth | App |
|---|---|---|
| Length | 15 min | "8,999 s" (2.5 h) |
| P out drops 7.4 -> 5.1 bar | 1.1 s at 09:22:35.5 | drawn; never mentioned; 11 "s" long |
| From ~09:20:43, speed steady: P out 7.50 -> 7.20, flow 41.5 -> 38.8, current 17.2 -> 18.1 A, bearing temperature turns upward | the real answer: getting worse | drawn; never mentioned |
| Flow blank, 79 rows | 7.9 s at 09:17:43 | its only finding |
| Flow -3.8 l/min when stopped | sensor drift or back-flow? | never mentioned |

## 2. One question per screen
| Screen | My question | Biggest thing instead |
|---|---|---|
| Start (40 controls, 292 words) | Where do I put my file? | Six example cards, also on day two. |
| Refusal | What is wrong with my file? | The examples; the error is a corner toast. |
| File open (`08`) | Was it read right? | An empty plot. No start date, rate or units. |
| Quick look (68) | What is odd? | The curves. Right. |
| Checks (`17`) | Is it OK? | "79 samples missing". |
| Report | Yes or no? | "No declared criteria". |

## 3. Findings, worst first
1. **BUG: slash dates are not read.** Open the file. Copies in `newcomer/v/` isolate it: day-first and month-first without the units row fail (`33_b`, `33_c`); ISO dates with it open correctly, 10 Hz, 899.9 s (`34_iso_quick`).
2. **BUG: an invented clock is reported as fact.** Header row = 1, then Automatic report (text in `auto_report.txt`): "time base: the recording's own clock, s · sampled at 1 Hz (a time is good to ±1 s) · data quality: usable". It is the row number. It also says Col0 "has no values"; it holds 9,000 dates.
3. **The error's advice produces wrong data.** Time = Speed is accepted; the only hint is "rows sorted by time" in a toast that is cut short.
4. **BUG: units are thrown away.** Even in the ISO copy every signal's unit is empty (read from state); the units row is reported as "1 row without a valid time dropped".
5. **The app is silent about what matters.** Even on the correctly read copy: one finding, the blank flow. Ctrl+K "spike", "outlier", "unusual": no match (`35_search_spike`).
6. **BUG: with real dates the moment cannot be read.** `34_iso_quick`, pointer on P out: "t = 1.798e+9"; timeline "1797845342.9"; the report says "At 1797844663.10 s".
7. **BUG: new import options are ignored for an open file.** With the file open, open it again with Time column = Col0 (`11_col0`): "read again from the disk", nothing changed (`12_col0_after`). After Remove, the same options fail (`13_hdr1_col0_after`).
8. "1 finding" on the plots, "2 findings" in the panel: one thing counted twice (`17_finding`).

**Leave alone:** Quick look, drag-zoom, value under the pointer, the visible gap in Flow, image saving, restore.

## 4. Remove / add
**Remove or hide**
1. The tour that starts by itself.
2. Example cards once there is a recent file; "Open the last work" takes their place.
3. "Open the file with another column as the time". Replace with: "The dates in column "Time" could not be read (first: 21/12/2026 09:14:03.000). Choose their format: day/month/year or month/day/year."
4. Auto-hiding of errors that carry a button.
5. "1 text column skipped (Col0) · 1 text column skipped (too many different values)". Replace with: "No time was read: the axis shows row numbers, not seconds."

**Add**
1. A date format choice in Import options (not there).
2. After opening, one line: "Mon 21/12/2026 09:14:03 - 09:29:02 · 15 min · 10 Hz · 7 signals".
3. An observation for short drops and for slow drift while speed is steady (not found).

## 5. What we do not know that we do not know
- How many people met a refusal and never came back? 
- How many saved reports already carry row numbers called seconds?
- Does "1 finding" calm people? I read it as "the rest was checked and is fine".
