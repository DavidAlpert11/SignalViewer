# The owner's standing words

What he has said that outlives the task it was said in. His words are translated from Hebrew; quotes are as they were written down. `/CLAUDE.md` holds the rules; where the two differ, his newest word wins.

## How he really works (2026-12-24) - it wins over sketches and plans
"I run. First of all I see the map on its own. I see the physical trajectory together with the navigation tracks if there are any, with the attitude and the target points on the way, and the mode transitions. This immediately shows me the bottom line, zoomed out. If the navigation looks close on the map itself, I go on to see what happened to the guidance and control commands: were they closed. If I notice a gap in the navigation, I examine the navigation first: sensors, the different solutions. The physical soundness of the 6dof model I check at the end. By the way, for the templates: the 6dof model may also be called `sixdof` in a recording."

1. **Order: map - navigation (when there is a gap; sensors and solutions in it) - guidance and control - servos - 6dof last.** A recording with a position opens on the map, the whole screen; one without (a pump) on the plain sketch of `app_plan.html`. The black button leads to the next step by what was found.

His second answer, the same day: "1. A 3D map. In the report too, 3D and not 2D; there is no reason at all for a 2D map. Every 3D map can be seen from above. 2. A navigation gap depends on the situation, the flight's speed and so on; hard to give an ordered rule. 3. Right, a real flight has none. One compares with the GNSS, or with a more accurate GNSS module that rides as a hitchhiker on the flight. 4. When I finish I arrange a report exactly by what I said. But sometimes the debrief is meant to focus accordingly: were there faults and what caused them. So at the end of the round over all the models I focus on the gaps and try to find cause and effect, to explain unusual phenomena."

## THE RULE
**THE RULE (owner, 2026-12-24): "If it is manual and specific it is not wow. Anyone can analyse one scenario and edit it with an AI. The beauty is the automations, the automatic recognition, the automatic report."** So:
1. Nothing is written for one recording: every line, plot, gap, test of a cause and report comes from recognition and general rules. The sentences of the sketches are only what the engine must be able to write by itself.
2. Every new finder is measured before it goes in: false alarms on noise, walks and waves; planted faults of random place and size found; and a run over every example recording, each hit looked at.
3. Where it does not know, it says what was looked at and what was not.
4. The user's own words are optional: the report is whole without them.

## How he wants the screens
- **A clock that starts again (2026-12-31):** "I tried to choose a variable as the time axis whose values rise and then fall. The app gave an error and no way to do it [...] it rose once, was reset, and rose again. I wanted to make a specific comparison on a stretch of time that rises." Never an error with no way on.
- **How a file opens (2026-12-31, wins over what stands above):** "I think the default of opening files should be empty, without plots and so on. With suggestions to the user (and the default can be changed). Many times one opens only for a small study of a recording. Opening lots of plots on every recording may load very much." Once asked for, his order above holds: the map first.
- "I want it thorough and wow, also in the report itself. The wow for me is mainly focusing on the main thing and not on the trivial." (2026-12-24) His measure of every screen: **"wow, how beautiful, how simple"**.
- "Clean all the unnecessary and inactive things, add something that is needed."
- Nothing useful behind *More* when there is room; no menu with one thing in it; what fits is in sight, tidy, not crowded; a menu holds only what is rare. ("the screen is almost empty, so why are all the options hidden in *More*?", 2026-12-28)
- Taken away for lack of room or not, some things must be found easily. Human engineering first: each question has one answer in one place, in sight.
- An example is always in the form one writes, it does not disappear when one types and it can be copied; under it, read only, what it really becomes.
- One clear ▶ with the whole plan beside it. What is a control must be seen at once. Everything by keyboard. The command and the results folder stay always open to edit.
- 3D maps only, in the report too: a 2D map has no reason; a 3D map can be seen from above. A made-up ground is a choice, never the default: a report goes to others.
- Agents that play people test the screens, and the agents must agree on a solution before a visible change is built. A step a person sees is shown to them first.
- Never "caused by" (*followed*, *came and went with*, *a match in time*). Never a fixed threshold for a navigation gap: it depends on the flight.
- "These must be general - it is a general app": nothing made for one recording; a threshold, a method or a mode is found from the data or set by the user, never a list in code.
- A new finder is measured before it goes in (false alarms, planted faults, every example).

## How to work with him
- He writes in Hebrew: answer in short, simple Hebrew, the result first; code, commits and docs in English. Say what was run and what is opinion; say plainly what was not checked.
- Ask him early how he really works; all the questions at once, with pictures. After each finished part: what changed for the user, what was checked, what was not, what is next. He tries main in parallel: push what is ready, say what to try.
- "Every fault you see, fix." Ideas of similar tools may be taken. "Never skip or weaken a test to get green." "If a case does not work, tell me plainly; do not tune the test to pass."
- "Do not loosen any permission."
- "The tests have to be fast and the build has to be fast and so on, so that the development is fast." (2026-12-31)
- "The aim of quick tests is to make later development easier": so the code too is to be simple and modular where it slows a change. (2026-12-31)
- "A version comes out only after we finish going over everything by the plan, or if I have a specific need." (2026-12-31)
- **Why did this jump here (2026-12-31):** one wants to mark a signal, or a set of signals, with the stretch of the change, not the stretch alone (`briefs/WHY_HERE.md`). In the same words: he has not seen yet the round of vision and boldness that makes the app a flagship product.
- **What the screens lose or change does not have to come to him for approval** (2026-12-31): "I trust you to use your judgment [...] It is important that the decision comes from what people need and see, not from how an AI knows everything." So: a change to a screen names the person, what they saw and where they stopped; the people here are simulated, and that is said. (Tags, releases, permissions and data stay his.)
- "If the context begins to fill and it is not efficient, open a new session, and so for the company's workers. Everybody should be proud to be in the company, with a logo for each" (2027-01-01; skill `sv-company`).
- Everything the development needs is in GitHub, so that any AI agent can go on at any time and knows the company; everything is always backed up (2027-01-01: `AGENTS.md`, `tools/backup_work.py`).
- **A more realistic offline map** (2027-01-01): textures, geometry, buildings, trees, bridges by rules, as in games, if it is not heavy on memory; "if you have an idea: decide, and develop" (`briefs/MAP_2_0.md`, M6).
- **The map is general, not for one area** (2027-01-01): "an app anyone can use". No feature, and no data in the package, made for one country; he has no building heights to give.
- **The realistic map works entirely offline, by generic rules** (2027-01-01), anywhere in the world: a download may add to it, never be needed for it (`briefs/MAP_2_0.md`, M7).
- Windows is released as `.7z` and the Setup `.exe`; no `.zip`. (2026-12-31)
- "Frustrating that every small change drags so many tests": the fewest checks while building, the thorough ones at the end.

## What is his alone to decide
- A release: the version, the tag, publishing a preview. Force push and pull requests. (Pushing to main: CLAUDE.md "Publishing" and the brief of the round.)
- Removing features or controls; screens that are a second way to something are not removed without him.
- Material of others: no results, numbers or code of a paper or of repositories with no licence; synthetic data only.

Sources, as they were: `git show 087c21c:docs/dev/<name>` for `WOW_APP.md`, `HANDOFF_APP.md`, `HANDOFF_SWEEPS.md`, `briefs/HANDOFF_1_65.md`, `briefs/SWP1_in_sight.md`, `GN_SESSION_PROMPT.md`, `TASKS.md`.
