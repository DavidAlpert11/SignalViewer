# Signal Viewer - the UP and MR rounds, run by one manager session (owner, 2026-12-16)

Open a new Claude Code session on the repository and paste this WHOLE file as the first message. Everything the
session needs is here: part A is the manager's instructions, part B the UPDATES spec, part C the SEVERAL-RECORDINGS
spec.

# PART A - THE MANAGER

You are the MANAGER of two rounds of Signal Viewer (repo davidalpert11/signalviewer, branch main): **UP** (updates,
SPEC UP below) and **MR** (several recordings, SPEC MR below). This whole text is one file; save it as
`docs/dev/RUN_UP_MR.md` (stage 0). Read CLAUDE.md, then this text to the end - both specs, all of them. The owner writes in Hebrew - answer him in Hebrew; code,
commits and docs in English. Your goal: both rounds built, merged to main, checked once at the end, and release
1.58.0 prepared (the owner tags) - as fast as possible.

## The working mode for this round (the owner's request, 2026-12-16 - it overrides CLAUDE.md / `sv-flow` where they differ)
1. **Parallel workers.** The work is split into workstreams (below); each runs as its own agent in its own git
   worktree and branch (`Agent` with `isolation: "worktree"`, in the background; or a new session where your tools
   offer one). Start every workstream that has no dependency at once.
2. **Few checks in the middle.** A worker runs only fast checks while it works: `npx tsc -b` for frontend changes,
   `mypy` once before it finishes for Python changes, and the unit tests it wrote or changed (`pytest -q <its test
   files>`, `npx vitest run <its files>`). **No e2e runs and no `tools/quick_check.py` by workers.** A worker WRITES
   the e2e tests its parts list, and checks only that they collect (`pytest --collect-only <file>`).
3. **No per-part bookkeeping by workers.** Workers do not edit `CHANGELOG.md`, `docs/dev/ROADMAP.md`,
   `docs/dev/TASKS.md` or the version. They end with a short report (below). You keep those files.
4. **No push to main by workers.** Commits on their branch, authored as the owner (`David Alpert
   <davidalpert11@gmail.com>`), small and per part. You merge.
5. **Never blocking on the owner.** Where a spec says "ask the owner", the worker uses the default the spec gives,
   goes on, and lists it in its report. You collect these and ask the owner ONCE, in the final summary. Only a real
   stop (a spec that contradicts the code, an invariant of CLAUDE.md that cannot hold) comes to you at once; decide
   from the specs and CLAUDE.md when you can, ask the owner only when you cannot.
6. **The full checks once, at the end** (stage 4), then the release preparation.

## Stage 0 - you, before any worker starts (short)
1. `git fetch origin && git status -sb` - on main, clean, up to date; set the owner as the commit author.
2. Save this whole text as `docs/dev/RUN_UP_MR.md` (if missing), add both specs to TASKS.md "Open specs", one row per round in Current state
   ("IN PROGRESS - manager, workstreams W1-W8"), ROADMAP entries UP1-UP9 and MR1-MR11. Commit, push.
3. **Write the shared contracts** the workstreams build against, as one short file `docs/dev/contracts_up_mr.md`
   (committed and pushed BEFORE starting the workers, so every worktree has it):
   - **Updates API** (W1 builds it, W3 uses it): the routes, their JSON (state: kind, version, settings, the offer;
     check; fetch progress; apply), the settings keys and where they are saved, the i18n area for the strings.
   - **The colour function** (W4 builds it; W5, W7, W8 call it): its name, module and signature - e.g.
     `colorLines(plot, runs, ws)` replacing the direct uses of `colorByFile` / `colorAllocator` / `nextColor` -
     and the workspace field for the name → colour map.
   - **The "recording" helpers** (W5 builds them; W6, W7 use them): how a joined recording and its parts are listed
     (a recording id, its tag, its files), and the *Join* offer as one callable action.
   - **The "Which recordings?" dialog** (W7 builds it; W6 may reuse its list): its props / store action.
   - **i18n**: each workstream adds its keys in a block at the END of the area file it uses, under a comment
     `// <workstream id>`, en and he - so merges are mechanical.
   Read the code the contracts touch before writing them; keep them minimal.
4. Create the task list (TaskCreate) with one task per workstream and the stages, so the owner can follow.

## The workstreams (start W1, W2, W4, W5, W6, W8 at once; W3 and W7 too - they code against the contracts)
| Id | Parts | Owns (mostly) | Depends on |
|---|---|---|---|
| **W1** updates backend | UP1, UP2 | a new `backend/app` module + `app/routes/<area>.py`, backend tests | contracts |
| **W2** updates packaging | UP5, UP6, UP7 | the helper, `installer/SignalViewer.iss`, `.github/workflows/build.yml`, skill `sv-release` | contracts (the helper's arguments) |
| **W3** updates UI | UP3, UP4 | Settings ▸ Updates, the first-start question, the notice, Help / Ctrl+K | contracts (API) |
| **W4** colours and width | MR1, MR2, MR3, MR4 | `store/selectors.ts` colour code, `backend/app/store.py` `FILE_COLORS`, `TimeChart.tsx`, Settings default width | contracts (colour function) |
| **W5** strips and joining | MR5, MR6 | the overview strip, the tab's states strip, the file list's join actions | contracts (recording helpers) |
| **W6** What changed | MR7 | `WhatChanged.tsx`, `svcore/firstchange.py`, its route | contracts (recording helpers) |
| **W7** Which recordings | MR8 | `templates.ts` apply, the pairs / Quick look generators, the new dialog | contracts (dialog, colour function) |
| **W8** ƒ and quick operations | MR9, MR10 | `PlotView.tsx` `chipMenu`, the file list's right-click, the Inspector's ƒ items, the operations | contracts (colour function) |
| **W9** docs | UP8, MR11 docs | `docs/`, README (en + he), the guide | after W1-W8 are merged |

Where two workstreams must touch the same file (e.g. `DataPanel.tsx` by W5 and W8, `PlotView.tsx` by W4 and W8), each
changes only its own lines and says so in its report; you merge them.

## The prompt you give each worker (fill in the <…>)
> You are a worker on Signal Viewer (repo davidalpert11/signalviewer), workstream **<id> - <name>**, in your own git
> worktree on branch `<id>-<short-name>`. Read CLAUDE.md, `docs/dev/contracts_up_mr.md`, the working mode in
> `docs/dev/RUN_UP_MR.md` and, in its section `<SPEC UP or SPEC MR>`, the parts **<parts>** and every section they refer to. Build only those
> parts. Before changing a symbol, grep every caller (CLAUDE.md "Before changing anything"). Keep to the contracts; if
> one cannot work, stop and say why in your report instead of changing it. Checks while working: only the fast ones of
> the working mode (tsc, mypy once, the unit tests you wrote or changed); write the e2e tests the parts list and check
> they collect - do not run e2e or `tools/quick_check.py`. Do not edit CHANGELOG.md, ROADMAP.md, TASKS.md or the
> version. Small commits authored as `David Alpert <davidalpert11@gmail.com>`; do not push to main. Where the spec says
> "ask the owner", use its default and go on. End with a report of at most 25 lines: the branch and its last commit;
> what was built, part by part; files outside your "owns" column that you changed; the tests written (unit run and
> green / e2e written, not run); the defaults you took instead of asking; anything left or risky; one CHANGELOG line
> per user-facing change (user-facing wording), for the manager.

## Stage 2 - merge as workers finish (you)
- Merge each finished branch into main in order of finishing (`git merge --no-ff <branch>`; or rebase first if the
  history is simpler). Resolve conflicts by keeping both sides' intent (i18n blocks are mechanical). After each merge:
  `cd frontend && npx tsc -b` and `cd backend && mypy …` only - fix what the merge broke (a small commit), push to main.
- Add the worker's CHANGELOG lines (under *Next*), tick its parts in ROADMAP, update TASKS (status, a Log line per
  workstream - not per part).
- A worker's report that says a contract did not work: decide, update `contracts_up_mr.md`, tell the affected workers
  (SendMessage to a running one; a note in the prompt of one not yet started).
- When W1-W8 are merged: start **W9 (docs)** with the merged main, plus a worker for the README pictures if colours
  changed what they show (skill `sv-media`) - both in parallel.

## Stage 3 - one integration check (you)
`python tools/quick_check.py` once (tsc, lint baseline, Vitest, backend pytest, mypy). Fix every failure - in parallel
by area if there are many (a fix worker per area, each told the failing tests, the same working mode). Repeat until
green.

## Stage 4 - the full checks, once (you; the owner's "only at the end, before the release")
1. The **whole e2e suite** in one run (skill `sv-checks`; ~30 min) - the new e2e tests of every workstream run here
   for the first time. Collect the failures; fix them in parallel by area (fix workers, as in stage 3); then run only
   the failed files again; then the whole suite once more only if a fix touched shared code (colours, store, the
   strip, menus).
2. **ci**: a commit with `[ci]` (frontend, backend 3.9 / 3.12, e2e) - green.
3. **The build workflow** (`build.yml`, *Run workflow* - `gh workflow run build.yml` if `gh` is available; otherwise ask
   the owner to click it) - it is the only place the Windows / macOS / Linux update and the installer upgrade (UP5,
   UP6) are tried. Green, or fix and run it again.
4. `mkdocs build --strict` for the docs.

## Stage 5 - the release (the owner asked for it with this round; CLAUDE.md's "do not change the version" does not hold here)
With the skill `sv-release`: version **1.58.0** in every file it lists, CHANGELOG `## 1.58.0` with highlights, the
README / docs review against the CHANGELOG, the validation page. Do not tag - the owner tags.

## The end - one message to the owner, in Hebrew (short)
- What each round added, and how to try it in a minute (the updates folder: copy a Setup in, start the app; two
  recordings: their colours, *What changed?*, ƒ in the legend, A − B).
- The decisions taken by default that he should look at: the palette (a picture of it in light and dark themes, sent
  as a file), the line-width / fast-path numbers, anything else the workers listed.
- What he does now: tag `v1.58.0` (the commands), publish the draft release, then copy
  `SignalViewer-Setup-1.58.0.exe` into the lab's updates folder.
- Update TASKS.md (both rounds DONE, REL 1.58.0 PREPARED) before you send it.

## If your context fills
At a clean point (nothing half merged): push, write in TASKS.md exactly where the manager stopped (the stage, which
workstreams are merged, which are running and their branches, the open questions for the owner), and start a new
manager session with this same text - it continues from TASKS.md. Tell the owner in Hebrew in one line.

# PART B - SPEC UP (updates)

### UP - the app finds a newer version and updates itself (owner, 2026-12-16)

#### Why
Today a lab keeps a `.7z` on a network share; every user copies it, extracts it and makes a shortcut by hand, again
for every version. The owner wants: install once per computer, and from then on every start of the app knows that a
newer version exists, offers to update, and does it - on Windows, Linux and macOS. **Updating the network folder must
be as simple as copying one file into it**: no script, no manifest to write, nothing to install on the server.

#### The owner's decisions (2026-12-16)
1. **Offline by default.** At the first start the app asks how to check for updates; the default is *only from a
   folder*. Checking online is the user's choice, changeable later in Settings. CLAUDE.md "The app works fully
   offline" and the README's "nothing needs the internet" stay true.
2. **The network folder holds only the release's own files**, copied as they are from the GitHub release page. The
   app reads the version from the file's name. No `latest.json`, no hash file, no script for the folder.
3. **Windows: the installer (`SignalViewer-Setup-X.Y.Z.exe`) is the recommended way** - run straight from the network
   folder, it installs on the local computer for the current user (no administrator). The portable `.zip` is also
   supported. On Windows prefer `.zip` to `.7z` (Windows 10 opens `.7z` only with 7-Zip).
4. **Every kind of install and every system** gets the check; each updates the way its kind allows.
5. **The app always runs from the local computer.** The network folder is only where files are taken from: an update
   is copied to the local computer first, then installed there.
6. No server-side automation: the server never reaches the internet; the owner copies the new file by hand.

#### The owner's routine at a release (what the docs must say, in this order)
1. Publish the GitHub release (the build already attached every file and `latest.json`).
2. Copy the new file(s) for his machines - e.g. `SignalViewer-Setup-1.58.0.exe` - into the network folder.
Old files may stay; the app takes the highest version. Nothing else.

#### First install on a computer
- **Installer**: double-click `SignalViewer-Setup-X.Y.Z.exe` in the network folder. Many users may do it at the same
  time (the folder is only read). It installs into `{autopf}\Signal Viewer` (per user:
  `%LOCALAPPDATA%\Programs\Signal Viewer`), shortcuts as today. **The installer records the folder it was run from**
  (`{src}`, e.g. an `[INI]` entry in `{app}`) so the first-start question can offer it as the updates folder.
- **Portable**: extract the `.zip` to a local folder, run `Create desktop shortcut.bat` (as today).

#### The first-start question (once per user; also in Settings → Updates later)
A short dialog at the first start of a version that has this feature (also for users upgrading from an older
version - they have never answered it):

> **How should Signal Viewer look for new versions?**
> ◉ **In a folder** (default) - path `[ … ] [Browse]`
> ○ **In a folder and online** (GitHub)
> ○ **Do not check**

- The path is pre-filled, first found: the folder the installer was run from (if it still exists and holds a Signal
  Viewer package), `SV_UPDATES_DIR`, `<lab folder>/updates` (`prefs.lab_dir()`). Empty is allowed (then only online,
  if chosen).
- Closing the dialog without answering = the default; it is not asked again.
- `SV_NO_UPDATES=1` (an administrator who updates machines himself): no question, no checking.
- `SV_OFFLINE=1` or `offlineOnly`: the online choice is shown disabled with the reason (reuse the check in
  `app/tiles.py`, do not add a second one).
- Saved with the user's settings (`~/.signalviewer/ui_settings.json` or where such settings live - check); old
  settings files keep opening (CLAUDE.md invariants).

#### How the check runs (every start, in the background - the window never waits for it)
1. **The folder** (if one is set): list the files whose names match the kind of this install (table below), read the
   version from each name, take the highest. A file counts only when it is complete: its size has not changed for
   ~2 s and it opens (a `.zip` / `.7z` lists its contents; the installer checks itself when it runs - Inno Setup
   refuses a damaged setup). A file still being copied is simply not offered yet.
2. **Online** (only if chosen and the network is allowed):
   `https://github.com/DavidAlpert11/SignalViewer/releases/latest/download/latest.json` (not the GitHub API: 60
   requests an hour per address; a lab behind one address runs out). `releases/latest` is the latest *published*
   release - a draft is never offered.
3. Each source has a 3 s timeout. Both answer: the higher version wins. Neither: nothing is shown; the log says why.
4. Versions compare as numbers (1.10.0 > 1.9.0), never as text. Equal or lower: nothing is shown.

**File names** (check them against `build.yml`; ask the owner before renaming any):
| This install | Looks for |
|---|---|
| Windows installer | `SignalViewer-Setup-<v>.exe` |
| Windows portable | `SignalViewer-<v>-Windows-x64-portable.zip` (also `.7z`) |
| Linux portable | `SignalViewer-<v>-Linux-x64-portable.7z` |
| macOS portable | `SignalViewer-<v>-macOS-arm64-portable.7z` |
| pip | either (only to know the version; see below) |
| Source checkout | no check |

#### `latest.json` (online only, written by `build.yml`, never by hand)
```json
{
  "version": "1.58.0",
  "required": false,
  "notes": "https://github.com/DavidAlpert11/SignalViewer/releases/tag/v1.58.0",
  "packages": {
    "windows-x64-installer": {"file": "SignalViewer-Setup-1.58.0.exe", "sha256": "…", "size": 123},
    "windows-x64-portable":  {"file": "SignalViewer-1.58.0-Windows-x64-portable.zip", "sha256": "…", "size": 123},
    "linux-x64-portable":    {"file": "SignalViewer-1.58.0-Linux-x64-portable.7z", "sha256": "…", "size": 123},
    "macos-arm64-portable":  {"file": "SignalViewer-1.58.0-macOS-arm64-portable.7z", "sha256": "…", "size": 123}
  }
}
```
`file` is relative to the release's download URL. Unknown keys are ignored; a missing or broken field = no online
offer, and the log says which. A download from online must match its `size` and `sha256`, or it is deleted and
nothing runs. (`required` exists only online; a folder file is never required.)

#### What the user sees
- **A newer version found**: a notice - *Version 1.58.0 is available (you have 1.57.0).* (+ *What's new* when online)
  - with **Update now**, **Later** (asks again at the next start) and **Skip this version**. `required: true`: no
  *Later*, no *Skip*. Where it lives: CLAUDE.md "Before changing anything" 3 (an existing notice mechanism first).
- **Settings → Updates**: the same three choices and the folder as in the first-start question, the version you have
  and the kind of install, and **Check now** (says the result also when there is nothing new). *Check for updates*
  also in Help and in Ctrl+K.
- **Update now**: copy (folder) or download (online) the file to `~/.signalviewer/updates/<version>/` with progress,
  check it (complete; online also sha256). Then the app closes the way it closes today (anything that asks to save on
  exit still asks; Cancel there cancels the update), the update runs (below), and the app starts again by itself in
  the new version. Any failure says what happened and what to do, and the old version still starts.
- English and Hebrew for every string (`frontend/src/i18n/`), RTL checked, light and dark themes.

#### How each kind of install updates (decide the kind once at start; show it in Settings → Updates and the log)
| Kind | How it is recognised (check against the code) | Update |
|---|---|---|
| Windows installer | frozen, `unins000.exe` beside `SignalViewer.exe` | run the local copy of the new Setup: `/VERYSILENT /SUPPRESSMSGBOXES /CURRENTUSER /NORESTART /DIR="<current folder>"`, then start the app |
| Windows portable | `runtime/python.exe` + `app/run.py` | the helper: extract beside, swap folders, start |
| Linux / macOS portable | frozen PyInstaller folder | the helper: extract beside, swap folders, start |
| pip | not frozen, no `run.py` beside | no download: the notice shows `pip install -U signalviewer` (or `signalviewer-lite`) to copy |
| Source checkout | `run.py` beside | no check at all |

**The helper** (portable kinds): a small script the app starts just before it exits, from a copy outside the app's
folder (that folder is about to be replaced). It waits for the app's process to end (and for the single-instance
lock, `app/instance.py`), extracts the package to `<folder>.new`, renames the current folder to `<folder>.old` and
`<folder>.new` to `<folder>`, starts the app, and removes `.old` at the next good start. Any failure: put the old
folder back, start it, and leave a message the app shows at its next start. Keep what the user put inside the app's
folder (a `lab/` beside the app, `prefs._beside_app`); the desktop shortcut must still work. `~/.signalviewer` is never
touched. It must run on all three systems and read `.7z` without 7-Zip installed (check what the build already uses,
e.g. py7zr, or the package's own Python).

**The installer**: check `installer/SignalViewer.iss` for what a silent upgrade needs (`CloseApplications`, the app's
background server process, `[Run]` with `skipifsilent`): the app must have exited before Setup replaces files, and
must start again after it. Add the `{src}` record (above).

macOS: a file the app copies or downloads itself is not marked as from the internet; check that the restarted app is
not stopped by Gatekeeper, and write in `docs/limitations.md` what is true.

#### Safety
- Never copy, download or run anything without the user's *Update now* (no silent installs).
- Online: HTTPS only, only `github.com` and its download redirect; nothing runs unless its sha256 matched.
- The folder is trusted as the lab's own (whoever can write to it already manages the computers); the app never
  writes to it.
- Tests and e2e never reach the internet: the online URL can be pointed at a local fake (as `tests/fake_confluence.py`).

#### Parts
- **UP0** (the manager) - the spec into TASKS.md (Open specs, the round's row in Current state), ROADMAP entries
  UP1 - UP9 (this file is `docs/dev/RUN_UP_MR.md`).
- **UP1** - backend module: install kind, version from a file name, version compare, the folder scan with the
  "complete" test, `latest.json` parsing, both sources with order, timeouts and gating (`SV_OFFLINE`, `offlineOnly`,
  `SV_NO_UPDATES`). Done when: backend tests for every row of both tables, a half-copied file, a broken archive, a
  higher version in the folder than online, a broken `latest.json`.
- **UP2** - routes (`app/routes/<area>.py`): state, check, fetch with progress (copy or download), apply. Done when:
  backend tests with a fake folder and a fake online server, a sha256 mismatch, a cancelled fetch.
- **UP3** - the first-start question and Settings → Updates (+ Help / Ctrl+K *Check for updates*). Done when: e2e for
  the question (default, each choice, pre-filled folder, not asked twice, `SV_NO_UPDATES`, offline gating) and Check now.
- **UP4** - the notice at start (Update now / Later / Skip / required). Done when: e2e with a fake newer version; the
  start is not slower (measure it).
- **UP5** - the helper for the portable kinds, with rollback. Done when: tests that update a fake portable folder from
  A to B and a failed update that restores A; `build.yml` runs a real update on Windows, Linux and macOS (the built
  package to a copy of itself with a higher version number, from a local folder).
- **UP6** - the Windows installer: the `{src}` record, a silent upgrade over the running app. Done when: `build.yml`'s
  installer smoke test installs, then updates from a local folder over the running app, and the app answers in the
  new version.
- **UP7** - the release side: `build.yml` writes `latest.json` from the files it uploads (sizes and sha256 computed
  there) and attaches it; skill `sv-release` gets the owner's two-step routine (above).
- **UP8** - docs: `docs/install.md` (*Updates*: the first-start question, the folder, the owner's routine, a lab's
  setup - one folder on a share, the installer run from it), the lab section, `docs/limitations.md`, README (en + he:
  "nothing needs the internet" stays true - online checking is the user's choice), the Hebrew guide, CHANGELOG.
- **UP9** (the manager, final stage) - the whole e2e suite, `[ci]`, the build workflow, the Hebrew summary.

#### Ask the owner (through the manager, never blocking: use the default and go on)
- Renaming a release asset: default - do not rename; read the names as `build.yml` writes them.
- *Skip this version*: default - yes, built.
- If a silent upgrade of the installer over the running app cannot be made reliable: default - the app exits first,
  starts the Setup without `/VERYSILENT` (the user sees it and clicks once), and says so; the manager reports it.

#### Not in this round
Code signing, delta updates, updates without asking, a beta / pre-release channel, any script or service on the server.

# PART C - SPEC MR (several recordings)

### MR - several recordings open: colours, which recording, quick operations (owner, 2026-12-16)

#### Why (what the owner hit on 2026-12-16)
He compared two runs of one simulation (two CSV files) and:
- the same signal had different colours in the plot of run A and the plot of run B; in one plot with both files,
  several signals of one file were shades of one colour - hard to tell apart; the lines were thin;
- in the overview strip he added two phase signals (the flight's phase and the control's phase) and got one row;
- *What changed?* with "this file only" still showed rows of the other file;
- he did not know that files of one flight can be joined (1.57.0) - it was not clear where;
- undoing a change on a signal, and simple operations on two or more signals (difference, sum, magnitude), are not
  where he looks for them: the legend's right-click.

#### Words
A **recording** is what the user thinks of as one run: one file, or files joined into one (1.57.0, RG - *Join into one
recording*). Every rule below that says "file" means a recording: a joined recording has one colour and one tag.

#### 1. Colours (owner's rule)
| What is in the plot | Each line's colour |
|---|---|
| Lines from ONE recording | **by the signal's name**: the first time a name is plotted (from any recording) it takes the next colour of the palette; from then on that name has that colour in every plot, tab and recording. Run A's `Roll` and run B's `Roll` in two plots: the same colour |
| Lines from TWO OR MORE recordings | **by the recording**: its own colour (its tag A, B, C… as today) |
| A colour set by hand | stays, always (as today) |

- The name → colour map lives in the workspace (saved in the session; an old session without it: built from its
  plots as they are - nothing changes colour when an old session opens). Same name = `sameSignalKey` (FR4: the unit
  after the name does not count).
- **The recording colours go in a fixed order** A, B, C… - not "the least used" (`store.py` `FILE_COLORS`): the first
  recording is always the same colour. The order is chosen for the most separation (light and dark themes, colour
  blindness - check with the `dataviz` skill / its validator): about blue, vermilion, green, purple, sky blue, amber,
  then darker variants. No light yellow on a white background.
- **Several signals of one recording in a plot coloured by recording** (Roll and Pitch from A and B: four lines): the
  recording's colour, and **the line style by signal** - solid, dotted, dash-dot, long dash… in the order the names
  came; **dashed stays reserved for a setpoint** (today's rule beside its measured value); the legend's swatch shows the
  style. This replaces today's shades (`selectors.ts` `shade`). A style set by hand stays.
- **When a plot changes rule** (a line from a second recording joins it, or the last one leaves): the lines recolour at
  once, one Undo, and a small notice *Coloured by recording* (with Undo).
- **Many recordings** (more than the palette's distinct colours, ~7): the colours repeat with a different line
  width/style, and the plot menu offers **Highlight one recording**: one recording in its colour and thicker, the rest
  thin grey (UI only, also from the legend's right-click on a line). Three or more: also point to the existing envelope
  (`env`) view.
- Everything that colours lines follows the same two rules - one function, not one per feature: adding by hand,
  templates (`templates.ts`), Compare (`CompareTable.tsx`), the pairs, the demos/examples, reports and saved pictures
  (they draw what the tab shows). Read every caller of `colorByFile`, `colorAllocator`, `nextColor` first.

#### 2. Line width
- The default width of a new line becomes **2** (`DEFAULT_LINE_WIDTH`, Settings ▸ *New lines*). A width the user set
  in Settings, and the widths saved in sessions and templates, stay.
- **The dense-line fast path** (`TimeChart.tsx`: a dense line at the default width is drawn 1 device pixel wide) must
  not make the new default look thin. Measure (`tools/benchmark.py --synthetic`) drawing dense lines at width 2; if the
  cost is acceptable, draw them at their width; if not, propose a threshold to the owner with the numbers (**ask**).
- Check dotted / dash-dot lines at width 2 on dense data (they must stay recognisable - they carry rule 1's styles).

#### 3. Several state rows at once in the strips
Both strips: the overview strip (*The run at a glance*, its **+**) and the tab's states strip (RP10, *+ state*).
- **Picking several signals in one go** (the + picker with several ticked, a multi-selection dragged from the signal
  list, Ctrl+K) adds **a row for each**, one Undo. Today it adds one - find out why and fix it.
- **A numeric phase signal** (a few whole numbers, `is_discrete`) is accepted in both strips as a state - as the
  overview strip already does - and is offered first in the picker with the text signals.
- A signal that cannot be a row says why (a toast), never vanishes silently.
- The tab's strip draws each row lined up with the time axis, as today; reports draw every row.

#### 4. Joining files of one flight - simple and visible
The feature exists (RG, 1.57.0); make it found:
- **Select two or more files in the file list → right-click → *These are one recording (join)*.** Also in the file
  menu as today, and in Ctrl+K.
- The automatic offer (`rgOffer`) stays; when it was dismissed, a small *Join?* chip stays on those files' rows.
- Wherever the app needs to know "same flight or not" (What changed?, the *Which recordings?* choice below) and two
  open files look like one recording but are not joined, it offers *Join* there, in one click.
- A joined recording shows its parts under it in the file list (folded), with *Split into its files*.
- Docs: a short "One flight in several files" section in the user guide (en + he) with a picture (skill `sv-media`).

#### 5. *What changed?* - one recording at a time (owner's rule)
"Which came first" is meaningful only inside one flight. Separate recordings are not mixed into one ranking.
- **Which recording**: a list of the open recordings; the default is the one the event is in (today's detection),
  marked *(the event is here)*; the user may pick another. The scope list stays (*this recording* / *the tab's signals
  of this recording* / *every signal of this recording*) - all of it within the chosen recording.
- **No other recording's rows by default** (today the same signal in the other open files is shown under each row -
  `otherFiles` in `WhatChanged.tsx`). Instead an option **Compare with ▾ (none / B / C…)**: the same analysis run on
  that recording **against its own usual level**, shown as its own column (↑ 18× · +0.2 s / no change), with how the
  two are lined up in time: *from the start*, *as aligned* (when the files were aligned), or *from a state's start*
  (e.g. the start of AUTO). Off unless chosen; remembered while the panel stays open.
- The header says what was looked at: *240 signals of A* (and *compared with B*).
- Two open files that look like one flight but are not joined: the panel says so and offers *Join* (section 4) -
  because a split flight gives a partial answer.
- The command line / MCP equivalent (if *What changed* has one - check) gets the same choice.

#### 6. *Which recordings?* - the same choice for every automation
Templates, the commanded / measured pairs, Quick look, the objects generator, the spectrum / effort tabs - everything
that today binds a file (`applyTemplate` `bind`, `*all`, the pairs from a file's menu vs Ctrl+K):
- One recording open: no question (as today).
- Two or more: one dialog, the same everywhere:
  **On which recordings?** ◉ this one ○ chosen ☐A ☐B ☐C ○ all that fit
  **How?** ◉ a tab for each (*Attitude · A*, *Attitude · B* - colours by rule 1, so a signal looks the same in every
  tab) ○ together in one tab (rule 1 for two or more: colour by recording, style by signal; setpoints dashed)
- Started from a recording's own menu: that recording is preselected. The last answer is remembered for the session.
- A template's existing per-slot binding (one file per source file) still works; this dialog replaces only the choice
  of which recordings, not the slot matching.

#### 7. Changes on a signal (ƒ) - from the legend
Today a change on a signal (ƒ) is marked only in the file list (`tf-badge` in `DataPanel.tsx`), and the legend's
right-click offers only *Change this signal…* (`PlotView.tsx` `chipMenu`).
- The legend chip shows **ƒ** when its signal is changed (hover: the steps, `describeTransform`).
- Its right-click: **ƒ Changed: ×57.3, −offset… ▸** *Edit the change…* / *Remove the last step* / **Back to the
  original** (all steps removed) - each one Undo; with several chips selected, for all of them.
- A signal made by an operation (`derived/…`): *Edit how it is made…* (the dialog that made it, filled in) and *Delete
  this signal* (from every plot; signals made from it: ask, as the file list does - check).
- The same items in the file list's right-click and in the Inspector, so it is one set of actions with three entry
  points (CLAUDE.md: one control, one place + shortcuts; the legend is where the line is - check with the owner's rule
  "Before changing anything" 3 and say in the task notes why it is allowed here).

#### 8. Quick operations on two or more signals - from the legend and the file list
Today they exist (MT6: *Create signal ▸* and *Create signals ▸ Two signals ▸ Pairs*) but take several steps.
- **Two signals selected** (Ctrl+click chips or rows) → right-click shows at the top, one click each: **A − B**,
  **B − A**, **A + B**, **A × B**, **A ÷ B**, **|A − B|** - A and B named in the items (`Roll·A − Roll·B`). The result is
  added to the same plot (and named so), one Undo.
- **Three or more selected**: **Sum**, **Mean**, **Magnitude ‖·‖**, **RMS across**, and *Difference of each from …* (the
  first, or a chosen one - the baseline), one group.
- **The same signals from two or more recordings** (e.g. a tab with A's and B's): *Differences in pairs* /
  *Difference from A* in one click (the existing Pairs operation, preset).
- Different sample times: the existing rule for operations across files (resampling as Create signals does) - say in
  the result's tooltip which grid it is on.
- Everything else stays in *Create signal ▸* / *Create signals…* as today.

#### Parts
- **MR0** (the manager) - the spec into TASKS.md (Open specs, the round's row), ROADMAP MR1 - MR11 (this file is `docs/dev/RUN_UP_MR.md`).
- **MR1** - colours rule 1 (by name, the map in the workspace, old sessions unchanged) and the fixed recording order.
  Done when: Vitest for the rule and the map; backend test for the order; e2e: A's Roll and B's Roll in two plots, one
  colour; an old session opens with its colours.
- **MR2** - colours for two or more recordings: by recording + style by signal, setpoints dashed, the switch with its
  notice and Undo, every caller on the one function. Done when: e2e for a plot that gains and loses a second recording,
  four lines (two signals × two recordings), a template over two recordings, Compare; reports draw the styles.
- **MR3** - many recordings: repeat rule and *Highlight one recording*. Done when: e2e with 8 recordings.
- **MR4** - line width 2 and the fast path (with the measurement). Done when: benchmark numbers in the task notes;
  e2e/visual check that a dense line is drawn at its width (or the owner's threshold).
- **MR5** - several state rows at once, numeric phases, a reason when refused. Done when: e2e adding two phases at once
  in both strips (one text, one numeric), one Undo.
- **MR6** - joining made visible (multi-select right-click, the chip, parts under it, the guide section).
- **MR7** - *What changed?*: choose the recording, no other rows by default, *Compare with ▾* with the time alignment,
  the header, the *Join* hint. Done when: backend tests for the per-recording run and the compared column; e2e with two
  separate files (no B rows unless chosen) and with two files of one flight (joined: one ranking).
- **MR8** - *Which recordings?* for every automation. Done when: e2e for a template and the pairs with two recordings,
  both layouts; one recording: no dialog.
- **MR9** - ƒ in the legend: badge, the change's submenu, back to the original, derived edit/delete; the same items in
  the file list and the Inspector. Done when: e2e for each item with one and with several selected chips.
- **MR10** - quick operations for two / three+ signals and across recordings. Done when: e2e for A − B from two chips
  of two recordings, a mean of three, a difference from a baseline; one Undo each.
- **MR11** (the docs worker, then the manager) - docs (features, the guide en + he), the README's pictures if they show
  colours that changed (skill `sv-media`); the whole e2e suite, `[ci]`, the Hebrew summary in the manager's final stage.

#### Ask the owner (through the manager, never blocking: use the default and go on)
- The palette: the worker picks it with the `dataviz` validator; the manager shows it to the owner in both themes in
  the final summary (a picture), and changes it if he asks.
- The fast-path threshold if width 2 for dense lines costs too much (MR4): the worker keeps the fast path above the
  measured threshold and writes the numbers; the owner decides at the end.
- Anything in an existing feature that these rules would change in a way he may not expect (e.g. a built-in template
  that sets its own colours).

#### Not in this round
Choosing colour rules per tab, a user-defined palette editor, joining recordings from the command line (exists),
changing how files are aligned in time (exists).

# ADDENDUM (owner, 2026-12-16, while the round started)

**UP3b - the version number (the tag) must be clearly shown in the app itself** (W3). Find where the version is shown
today (Help ▸ About, the status bar, the window title - grep) and make it visible without opening a dialog: one fixed
place in the window (extend what exists; CLAUDE.md "one control, one place"), e.g. `v1.58.0` in the status bar /
beside the app's name, readable in both themes and in RTL; a click opens Settings ▸ Updates. It is the version the
backend reports (the same value the updates state returns). Done when: an e2e test reads the version on screen and it
equals the backend's.
