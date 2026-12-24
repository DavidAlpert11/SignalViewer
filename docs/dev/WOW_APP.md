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
6. Asked again: from above or 3D; the gap that is no longer "close" (10 m today); what stands for the truth in a real flight; whom he tells and in what form.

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
