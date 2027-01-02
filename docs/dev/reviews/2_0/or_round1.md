# Or's opinion at the end of round 1 (2027-01-02; adopted by the manager)

Or used the app (`agent/spread-bands` 0bca43a6b, a clean home, 1440x900, he + en) as five people. They are simulated. Software drawing, a busy machine. Not tried: a large file, *Landscape*, the dark theme, a screen reader.
Seen = seen on the screen; read = read in the documents; the rest is opinion and says so.

## First, before anything else (each with a test that fails today)
- **A. One jump gets two opposite answers.** `heavy_payload.csv`, Roll at 38.44 s: a stretch of up to 2 s says *Wind moved before it, more often than chance*; one of 4 s and more says *nothing can be told from chance*. The same rows, 3 of 3 jumps. Confirmed by the manager on main, by the command line (`--from 37.5 --to 39.4`, `--from 36 --to 42`).
  The window of the count is taken from the stretch (`jump_here.py`, `w = max(1.0, b - a, ...)`). The answer may depend on the jump, never on how widely it was marked. It is the engine: row 16 is scored again (seeds from 10,000,000).
- **B. Story on `mission_run.csv`, step 2 of 11 (*Takeoff*): purple over 80 % of the map,** 3 of 3 times; without the object `wp` it is gone (its mark, near the camera).
- **C. *Map and full check* on `field_test.csv` and `sim_run.csv` ends on the tab *Mission: coverage*,** after 8 - 12 s (`missionSignals`, `found.ts:529`). The CHANGELOG says that the map stays in front.
- **D. *Highest: 363 m above the ground*, later 147 m** (1 of 2 openings of `mission_run.csv`): said before its ground had arrived. A height waits for its ground.

## One product?
The new screens are one; the old ones stand beside them and contradict them.
- Wind to Motor3 in the same gust: 0.22 s in the picture of *why*, 0.16 s in the line over the plots and the report, 0.06 s in *What changed?*.
- *Which came first* has five places: *Why did it jump here?*, *What changed?*, *Where two runs parted*, Compare's *In what order did they come apart?*, the report's sentence. With two cursors round a jump, the black button still asks *What changed?*.
- `mission_run.csv`: the strip has 7 findings, Story 11 steps. Story: *ctrl.p not following ctrl.p_cmd, off by up to 10.71*; Checks: a tick, *ctrl.p follows ctrl.p_cmd*. The lost GPS is told in five places.
- *Map and full check* on a recording with no position opens *Control* and no map.
- The map's first look (`mission_run.csv`, the whole page): 116 controls, 204 words. The picture of *why*: 52 and 262, of which 14 and 204 are its own; it is calm.

## The five people (simulated)
| Who, task | Finished | Steps | Stuck |
|---|---|---|---|
| Student, `step_measured.csv` | yes | 4 | nowhere |
| Test engineer, two flights | half | 3 | C, B |
| Simulation: why are two runs different (Sweeps) | yes, 6.4 s | 4 | - |
| Simulation: did the new props help | **no** | 5 | told of the battery and the motors, asked about Roll |
| Manager: an example / two files of their own | yes / half | 2 / 4 | the answer is item 2 of the report, never said as one |
| Keyboard alone, why did Roll jump | a wrong answer (A) | about 8 | after Esc the focus is lost; 24 Tabs to the plot |

## Against the vision and the conditions of 2.0.0
1 *never wait*: half (opens in 0.4 s; the track after 3.5 - 6.5 s; the line over 20 M rows 165 s). 2 *why are they different*: met in Sweeps; two loose files get the old screen. 3 *where else*: the search works; the check on the next file not tried. 4 *why here*: half (A); *is it gone*: not there.
The conditions: the first minute half; whole flagships half; the personas not (stage 3 has not begun, and these five are no substitute); accuracy half (row 16 has misses, the third trial 7 of 60); faster development met.

## Remove or join (who would miss it)
1. *What changed?* round the cursors goes into the picture of *why*; with no signal chosen: a list *what moved here*, no order, no arrows (who does not know which signal).
2. The arrow diagram and *Who leads whom* (nobody: it contradicts the picture).
3. *Where two runs parted* and Compare's *in what order* become one page; settings at the foot (the alignment stays, under *How this was worked out*).
4. *Found by the app* joins *Findings*, one line a matter (*Not a problem here* moves to the line).
5. Story takes its steps from the findings, with take-off, highest, end (nobody: it is a second judge).
6. *Limits* when empty, *What the names told*, *Thresholds* of Checks go to Settings (a link stays).
7. *Coloured by recording*, the *last file* notice, *1 tab, 2 plots opened* (nobody: Undo is in the top bar).
Of LEAP's *What nobody would miss*, 2, 4 - 10 are all still there.

## *Is it gone?* - yes, but smaller than LEAP drew it
It needs no order. On the asked signal's plot, both runs drawn, one sentence: *Roll left its command 3 times, up to 16.3. In the new run: none, at most 1.6. Wind rose 3 times in both, to 10.6 and 11.3.* Never *gone* or *fixed*: *did not come again*. If the gust did not come: *not tested*. If nothing repeatable came before: the counts
alone, and *whether it was provoked is not known*; the person may choose the signal that provokes. One false *did not come again* over planted pairs stops it.

## The next round, in this order
1. A - D. 2. Stage 3, the personas, measured on main before new screens (there is no baseline). 3. One answer to *what came first* (1 - 3 above). 4. *Did it come again*. 5. One list of findings for the strip, Checks, Story and the report (4, 5). 6. The map's first look: one headline, with the largest gap in it when it is the worst.
