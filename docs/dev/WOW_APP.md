# The whole app, wow (owner, 2026-12-24)

**His words (translated).** "I want it thorough and wow, also in the report itself. The wow for me is mainly focusing on the main thing and not on the trivial. If possible, run agents that simulate what a person does who tries to use the other areas of the app too. I would like a pass that makes the app wow in all the areas. Clean all the unnecessary and
inactive things, add something that is needed. Is each area cleaned separately? Today one can work in Recordings as if apart from Sweeps; that seems fine. In short: think with vision, what is the unknown that we do not know. Run agents that examine, and decide together with me what to do."

**State.** Sweeps is being finished in another session (its plan and rules: `RUN_SWEEPS_FLOW.md`; the approved look: `sketches/results/v2/`). This file is the task for the rest: **Recordings** (files, signals, plots, map and 3D, instruments, checks, compare, investigate, messages, live, log), the **Report**, and what all share (start, top bar, Settings, Help, dialogs, words, colours).

**Plan ready, waiting for the owner (2026-12-24).** The page he was given: `sketches/app_plan.html` (Hebrew: three facts, five screens today / proposed with counts, seven fixes before any design, ten removals, three additions, the order, nine questions). No product code was changed.
The seven agents' reports: `reviews/wow/` (`newcomer`, `comparer`, `editor`, `unreached` + `_lists`, `reporter`, `expert`, `oneapp`); the pictures they name stayed in that session. `reviews/wow/drive.py` runs the app as a separate user, step by step, with `shot()` and `count()`.
Run or seen by the manager, not only reported: the report whose text changed when other recordings were opened (`oneapp` 1); Align shifting twice (`comparer` 1); dates with `/` or `.` refused and the units row dropped (`newcomer` 1, 4); command / response warnings on unrelated noise, 100 of 100 (`expert` 1); two noise runs "Same 0, Close 4"; 28 / "Nothing found" / 3 on one flight log. The rest rests on one agent: run it before fixing.
Proposed order: trust (the seven fixes) - what all areas share - Recordings - Report. Maps, 3D, Messages, Live and Settings were hardly examined and have no proposal yet. The big sentences in the sketches were written by hand; short drops and slow drift have no finder today.
**Next:** his answers (first of all question 1, how he really works after a run); fresh agents read the corrected sketches; then build, only after the Sweeps session is done.

## How he really works (his answer to question 1, 2026-12-24, translated) - it wins over the first sketches
"I run. First of all I see the map on its own. I see the physical trajectory together with the navigation tracks if there are any, with the attitude and the target points on the way, and the mode transitions. This immediately shows me the bottom line, zoomed out. If the navigation looks close on the map itself, I go on to see what happened to the guidance and control commands: were they closed. If I notice a gap in the navigation, I examine the navigation first: sensors, the different solutions. The physical soundness of the 6dof model I check at the end. By the way, for the templates: the 6dof model may also be called `sixdof` in a recording."

1. **Order: map - navigation (when there is a gap; sensors and solutions in it) - guidance and control - servos - 6dof last.** A recording with a position opens on the map, the whole screen; one without (a pump) on the plain sketch of `app_plan.html`. The black button leads to the next step by what was found. Sketches with real numbers of `mission_run.csv`: `sketches/app_plan_run.html`.
2. **It is built already, hidden and in the opposite order** (run and seen): *End to end (7 stages)* stands behind the digit "6" of the *Found in* strip; it opens 8 tabs, *6-DOF on its own* first, *Navigation check* last, no tab of the map (`found.ts` endToEnd, `chainTabs.ts`, `svcore/chain.py`). The report's `CHAIN_FIRST` has his order, except that the model comes after the 6dof.
3. A 26 m navigation error is about 3 pixels on a 3 km track: "looks close" by eye is not enough. The map says the largest gap and its time, and shows the place enlarged.
4. **`sixdof` is not known as the truth** (run: `6dof`, `6DOF`, `true`, `model`, `sixdof_model` are; `sixdof`, `six_dof`, `SixDOF` are not, and the 6-DOF stage and every comparison with the truth disappear). Fix: the class words of `svcore/object_names.json`, and the places that read them; with a test, and a test that a template saved on `6dof.*` opens on `sixdof.*` (not checked yet).
5. To check: a fault-free run (`gnc_split/nominal_*` joined by the manager's own script, blanks where the rates differ) got errors in sensors and navigation. Perhaps the joining, perhaps false alarms; open the original files together before believing either.

## Building (branch `claude/wow-recordings`; to main only after "Sweeps is done")
Owner, 2026-12-24: "yes. But check the planning again, if there is a better idea; then start to carry it out. While doing it, think with vision about the wow that could be, and what we do not know that we do not know."

| Task | State |
|---|---|
| WA-1 dates as Excel writes them, a row of units, a clock's time shown as a clock, `sixdof` | done, tests |
| WA-2 a pair is judged only when its signals are related; a mode without a command is no lost data | done, tests |
| WA-3 a file is moved to line up once (one way: `sync.ts` moveFile) | done, e2e `test_align_once` |
| WA-4 a report stays about its recordings (`doc.about`) | done, e2e `test_report_about`. Left: a plot in the report still follows the zoom of the data view |
| WA-5 a file opens drawn; a run on the map, its stages in his order; Settings *When a file opens* | done, e2e `test_open_drawn` |
| WA-6 the bottom line over the map and each step (`chain_answer.py`, `runAnswer.ts`) | done, tests |
| WA-7 the map in space (`relief.ts`), modes and attitude along the track, seen from its side; the fall track hidden when a run ends at its target | done, tests |
| WA-8 the one line over ANY recording (`app/run_line.py`), short drops (`overview.py` dips) | done: 0 false on 300 noise, walk and wave signals, 200 of 200 planted drops; run on ~75 example recordings, none failed |
| WA-9 the report in 3D (`scene3d._relief`, `reportparts._scene3d`, the scene at the top of the automatic report, the still picture filled) | done: looked at on a mission, a multirotor log and a car; about 1.2 MB more where the map was flat |
| WA-10 the engine of gaps (`svcore/gaps.py`): episodes of any channel out of its own quiet level, what follows what against the recording shifted round the clock | done: `app/run_gaps.py` finds the channels of any recording (command and answer, navigation against the reference, flags, missing samples); said over the recording and at the top of the automatic report. A relation needs three times or more: 1 false in 1,000 generated runs of 8 channels, 92 % of the planted ones that happened three times or more found. On the examples: `heavy_payload.csv` - Motor3 at its limit, 0.13 s later Roll away from its command, 3 of 3 |
| WA-11 *Landscape* (`app/natural.py`; owner: "offline too, a made-up layer that looks beautiful"): fields, woods, towns, desert, snow, sea from the bundled heights and roads; no download | done: about 150 ms a tile, as the plain map; no seams (test); looked at in the app and in a report. Not the default: in a report that goes to others a made-up field must be somebody's choice; the choice is one press and the report follows the app's layer |
| WA-12 a gap that happened once (`gaps.foretold`, `run_gaps.during` / `reason`) | done: by chance 1.6 % (six other channels with gaps of their own); in such a crowded recording a real match is named a third of the time, else silence. On the examples: gps lost -> nav away (mission_gust), vibration with roll away (copter), Motor3 (heavy_payload), no false one seen. What is computed from the error (a controller's next command) explains nothing and is left out |
| WA-13 *Debrief* (`[[gaps]]`, `app/reportparts_gaps.py`), *Flight end to end* in the owner's order | done, on four recordings of different kinds |
| WA-14 the vehicle moves by the recording (`svcore/moving.py`, `tools/make_models.py`, `movingParts.ts`), app and report from one source | done; the models are made in Blender by our own script (`tools/make_models.py`, `model_kit.py`; `bpy` is the maker's tool only), the colour is on the material `accent`. The kind guessed only draws (`shownKind`), it never declares a profile. Known: which way is positive is a convention - a recording with the opposite sign is drawn the other way; a V-tail moves the two halves of the tail |
| WA-15 inspection in local metres (owner, 2026-12-24, a brief written in another session; INS-L in TASKS.md) | built with tests, not yet shown to the owner; what is left: `HANDOFF_APP.md` |
| next | no 2D map in the app; Compare against the noise; fewer controls; the whole e2e suite; merge when Sweeps is done |

**THE RULE (owner, 2026-12-24): "If it is manual and specific it is not wow. Anyone can analyse one scenario and edit it with an AI. The beauty is the automations, the automatic recognition, the automatic report."** So:
1. Nothing is written for one recording: every line, plot, gap, test of a cause and report comes from recognition and general rules. The sentences of the sketches are only what the engine must be able to write by itself.
2. Every new finder is measured before it goes in: false alarms on noise, walks and waves; planted faults of random place and size found; and a run over every example recording, each hit looked at.
3. Where it does not know, it says what was looked at and what was not.
4. The user's own words are optional: the report is whole without them.

**What a second look at the plan changed** (a fresh GNC critic; every number run again by the manager):
- His order of tabs stays. The better idea is taken into cause and effect: **the believed chain** - on one clock, where it was / where it thought it was / where it wanted to go / what it commanded / what moved; reached from any gap, not only at the end; the map stays beside it.
- The sketches had three wrong claims. The gps "noise" was mostly a delay of 0.25 s (so 7 x, not 3 x). "The commands were closed" hid that guidance believed it was 2.5 m from waypoint 3 when it was 150 m away - the run's largest fault. "`ctrl.q` explained: only the measurement" was too strong: the vehicle did not swing; where the swing in `ctrl.q` comes from is not known.
- **A test of a cause must first hold on a quiet stretch of the same recording**, else "not comparable" (`ctrl.q` is not the body rate `6dof.q`). Never say "caused by", "explained", or "not the cause" when only one path was tested.
- `6dof.alpha` jumps 5 to 24 degrees for 0.6 s while nothing else moves: the truth itself can be wrong. The model's soundness is read last but must be checked, silently, first.
**Ideas with vision, not promised:** two ghosts on the map (where it was, where guidance thought it was); the recording opens by itself when the run ends, with what changed since the last run; "what was not looked at" (signals no check reads) and "the smallest fault that would have been seen" in this very recording, by planting small faults in a copy of it.
**Models from Blender? (owner's question, 2026-12-24.)** Checked: the six models of the map are made by `tools/make_models.py`, 60 - 520 triangles, one piece each, nothing moves; `bpy` (Blender as a Python package) can be fetched here, so models can be made by a script, offline, kept small. The manager's opinion, for him to decide: not the toolbar's icons (they are fine as line drawings), but the vehicles on the map, and only with parts that move by themselves from the recording - ailerons, elevator, rudder from the actuators' signals, rotors by the motor outputs - recognised by name as everything else. After the engine of gaps and the report.

**And in the report too (owner, 2026-12-24): "there is the app, and there is the report that goes out to others afterwards and makes the wow as well."** A requirement: whatever is made for the map (the better models, the parts that move, the photo of the ground, the curtain, attitude and modes) is done only when the report has it: live in the page (`report_assets/scene3d.html`), and as a good still picture in PDF and Word. The report reads the same `.glb` files (`scene3d.model`), but as one merged body: named parts have to be kept there, with their angles by time in the scene's data. The page stays one file that opens offline: its size is measured with every change.

**A realistic layer of the world on the map? (owner, 2026-12-24.)** It is there and nobody meets it: *Satellite* over the terrain's heights in the *Map* picker (from the internet), and *My maps* (an MBTiles orthophoto, wholly offline). The default stays the offline drawing. What would make it automatic: a photo already on this computer that covers the recording's place (his own map, or tiles kept from before) is used by itself; when there is none, one offer on the map. Never fetched by itself: a request for tiles tells the server where he flew. Kept for offline use by a press ("keep this area"). Real buildings in 3D have no offline source here: not proposed.

**Not known:** same name, other quantity (body rate or angle rate, height above the sea or the ellipsoid, a command before or after its limiter); which version and parameters really flew.

## His second answer (2026-12-24, translated) and what follows
"1. A 3D map. In the report too, 3D and not 2D; there is no reason at all for a 2D map. Every 3D map can be seen from above. 2. A navigation gap depends on the situation, the flight's speed and so on; hard to give an ordered rule. 3. Right, a real flight has none. One compares with the GNSS, or with a more accurate GNSS module that rides as a hitchhiker on the flight. 4. When I finish I arrange a report exactly by what I said. But sometimes the debrief is meant to focus accordingly: were there faults and what caused them. So at the end of the round over all the models I focus on the gaps and try to find cause and effect, to explain unusual phenomena."

Sketches with the run's real numbers: `sketches/app_plan_cause.html` (they win over the maps and the report of the two earlier pages).
1. **No 2D map anywhere.** In the app the Map is 3D already. Left: the automatic report's page (`Track of 6dof`, flat, the truth only), Settings *Always flat*, the fallback without WebGL (`GeoChart.tsx`, 1,103 lines), the CLI's `map` without `--3d`, `report_assets/map.html`. Proposed: all removed; a computer that cannot draw 3D gets the still 3D picture of `app/scene3d.py`. "From above" is a camera. Old sessions with a flat map must still open (as 3D). The still picture itself needs work: names pile up, the gps hides the tracks, the credits run into the scale.
2. **No threshold decides "close".** The gap is said in metres, in seconds of flight at that moment's speed, and against the reference's own usual noise (here 26 m, 1.1 s, 3 x the gps p95 of 8.6 m). The 10 m of `chain.py` stays only as an optional limit of the user's.
3. **The reference**: 6dof, else a precise GNSS that rode along, else the vehicle's GNSS; the choice is said and can be changed. A rider has its own clock and its own place: line up the clocks first, state the lever arm, do not count it as an error. His file's shape and names: asked.
4. **A last step, "cause and effect"**: every gap of every stage on one clock; for the chosen one what came before it, and a test: what we should have seen if that were the cause, against what was measured. Extends the cases of Investigate (status, notes, conclusion are there). The app never writes the explanation; where it has no test it says so. Found on `mission_run.csv` by the manager's script: the ins velocity error of 170-176 s would have moved the position by 36 m, it moved 0.2 (not the cause of the drift of 185-200 s); `ctrl.q` rings at 1.5 Hz while `6dof.q` does not move; waypoint 3 is missed because the course command stayed 30° until 100 s, 20 s after waypoint 2, with the bearing 54° (it began before MANUAL).
5. **Two reports of one work**: *Run* (his order) and *Debrief* (only the gaps, what was tested, the conclusion).
6. The automatic report opens today with "280 samples are not numbers" of `gdn.acc_y_cmd`: these are MANUAL and ATT_HOLD, where no command exists. Not a finding.
Order of building, after his yes and after Sweeps: the fixes with `sixdof`; the map and the path; cause and effect; the reports.

## How to work
1. **First a plan, no product code**, with fresh agents that run the app and look at pictures; then one page with sketches and all the questions to the owner at once; he approves; then building in small steps. A step a person sees or presses is shown to the agents before it is built.
2. Not all agents at once (the usage limit is shared with the Sweeps session, and the machine has 4 cores): three or four at a time.
3. Answer the owner in Hebrew, short and plain. Show him pictures of the app itself. Say what is a fact that was run and what is an opinion.
4. **Do not touch** `frontend/src/sweeps`, `components/sweeps`, `backend/svcore/{loop,launcher,counted,...}` nor push product code until the Sweeps session says it is done (its last merges are close). Docs under `docs/dev/` may be pushed. `git fetch` before every push; never rewrite main; never change the version.

## What was learned in Sweeps (it cost a day; start from it)
- The screen must answer **one question**, and the answer is the biggest thing on it. In Sweeps the best was written in 12 px and a count in 24. For each screen: what is the ONE question the person has here?
- **Count**: visible controls and words per screen (`checkVisibility()`, 1440x900). Results went from 26 controls to 12. A budget with a test keeps the load from coming back. Nothing vanishes: what leaves the page is reached in two presses; `reviews/sf/vanished.py` prints what is gone.
- **Ask the owner how he really works, early.** One paragraph of his (rule T) was worth more than all the agents: we built "which is best?" and he asks seven questions, up to a decision. Ask him the same for Recordings: *after a flight / a run, what do you open first, what do you look for, how do you know you are done, whom do you tell?*
- Roles that found what others missed: the editor who only removes; the operator of a long night; the colleague on another PC; the one who comes back after six weeks; the manager with 30 seconds; the expert who knows the truth of the data (the same confident star was shown on pure noise); the writer of the guide (every sentence checked on the screen). Agents who sign out of politeness are worth nothing: ask for exact replacement text.
- An example inside a field disappears when one types (rule S; `components/sweeps/Example.tsx`; 93 fields are left in the rest of the app). `placeholder=` is for words one does not need to remember.
- Check what exists before proposing: twice something "new" was there already, or had only lost its button.
- Checks: minimum while building, everything at the end; a run counts only when every file has a green result (a killed test is not a passed one). Never `pkill` by name, never `npm ci` inside a linked `node_modules`.

## Questions to open with (what we may not know that we do not know)
- What does a person do in the first five minutes with **his own** file, not the example? What does he never find? Which of the panels were never opened by anyone in a test?
- Which abilities are there twice, or serve one old request? What can go behind *More*, what can go altogether (code that nothing reaches: components, routes, strings, settings, commands)? A list with proof for each, and the owner decides on what is an ability.
- What is missing that every person asks for in the first minute?
- The Report: would a manager read page one and know the decision? What in it is written because it can be, not because someone asks?
- Is it one app? The same word, the same place, the same button for the same thing in Recordings, Sweeps and Report (Sweeps' new frame: the answer in 24, its reason in 15, one black button, *More*).
- Big files, slow PCs, two screens, a projector, Hebrew, dark; closing in the middle; a file that changed; a colleague without the map pictures.
- What does the app claim that is not true, or not known (automatic findings, checks, "similar", "where they parted")? On noise, does it say something confident?

## Each area apart?
A first opinion to challenge: yes, Recordings, Sweeps and the Report are cleaned one after another, each a whole that works. But what they share (top bar, start screen, Settings, Help, dialogs, words, sizes and colours) is decided **once, first**, or the app becomes three apps; and the Report last, since both others feed it.

## The first page to bring to the owner
At most: five pictures (today / proposed), the one question of each main screen, the count of controls today and proposed, ten things to remove (with proof), three to add (with who needs them), three facts he does not know, and the questions only he can answer, together.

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
