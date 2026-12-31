# Adi's reading of agent/stands-out-2 (89c4e0761), 2026-12-31. Run through line() / kept(), both trees. Scripts beside this file.
MUST
1. app/departures.py:727 (ANSWER): hides every fault planted beside a command pulse, main 20/20 -> branch 0/20: two commands pulse then a power dip of 80 sigma, 1 s, 0.1 s later;
   the same 0.08 s BEFORE them; a one-sample glitch of 300 sigma 0.3 s after; a dropout of every column (15 -> 0: the commands' own garbage counts as "their answer").
   Commands are known by name only; nothing for SP_/PV_ or for steps; off, it changes nothing in 119 example files. test_departures.py:127 locks the silence in.
2. svcore/stands_out.py:89 `_returns`, ~:270 edge pairing: an ordinary step response is a false alarm with a false sentence (main 0 %). 10 -> 110 and stays, zeta 0.6, 1 s, 100 Hz: 100 % "jumped to 91.2 and back";
   zeta 0.4 97 %, 0.2 40-97 %. Three channels stepping once, zeta 0.2-0.7: 52/60. Two steps up 0.4 s apart: 37/40. Start-up with ringing: 0-97 %.
   The level after must equal the level before, relative to the event's size, on the edge and the box path.
3. Faults main finds, silent now: a one-sample 15 sigma spike on a signal with 2 / 3 level changes: 100 / 93 % -> 0 (stands_out.py:338 `lone(q) < 2`); 3 faults of 1 s in 60 s: 100 -> 0 % (`events()` before "too many";
   the fifth power in `_tails`); 9 or 12 one-sample glitches of 30 sigma in 60 s: 100 -> 0 (`BRIEF = 8`). Say "x jumped N times"; judge level changes apart; candidates out of the tails.
4. svcore/autocheck.py:154-180: the swing's sentence points where it does NOT swing: swings 0-30 s: "oscillates ... at 30.0 s", span 30-60; 0-22 -> 30; 20-45 -> 15. Both languages.
SHOULD
5. Short recordings: a 15 sigma fault of 5 % of the length and more, 300-1200 samples: 0-6 % found (100 % from 1800). Row 12 tests 3000 samples only.
6. run_line.py:18 "Looked at k of n" is not true for what is skipped: first and last 5 %, an event over 20 % long, whole-number signals of few values, signals still for over 20 %: add to "Not looked for", both languages.
7. stopped.py:198 `odd_one`: not "the same answers" (12 of 400); quiet groups with separate levels main 0/300, branch 14/300 false. Restore the pooled span.
NOTE
8. test_overview.py:64 was loosened: light_payload may have no flags, and nothing requires the new dips.
9. Student-t (5): 12-65 % false at 25-1000 Hz (main 15-80 %); ACCURACY.md says 13 % for one setting.
Quiet and right: white, drift, AR(1), warm-up, pump, press strokes, counter, rounded: 0 % false. Memory changes: 600 inputs identical, nothing changed in place.
