# Contracts for the UP and MR rounds (W1-W8 build against this; manager, 2026-12-16)

Names, paths and signatures here are fixed. If one cannot work, stop and say why in the report; do not change it.
**Stage 0 (manager, before the workers start):** commit the code blocks in §2 and §3 marked *STAGE-0* together with
this file. Every worktree then has them, and a worker only imports them. W4 / W5 replace their insides later without
touching the signatures. Without that commit, a worker that needs a block copies it exactly as it is here, and the
manager keeps W4's / W5's version at merge.

## 1. Updates API (W1 builds; W3 calls; W2's helper is started by W1's apply)
**Backend:** `backend/app/updates.py` (logic) and `backend/app/routes/updates.py` (`router`, two lines in `app/main.py`).
- Version: `app.version.__version__`. Versions are compared as int tuples; only `X.Y.Z` names count.
- Offline: reuse `app.tiles.offline_forced()` / `network_allowed()`. Never add a second check.
- Settings go in `~/.signalviewer/ui_settings.json` through `prefs.update_ui_settings` (a lab's `settings.json` gives the
  defaults for free). Keys: `updatesMode` (`"folder"|"folder+online"|"off"`, default `"folder"`), `updatesFolder`
  (str, `""` allowed), `updatesAsked` (bool), `updatesSkip` (version str). These keys are NOT in `settings.ts` KEYS.
  Only the routes below write them. UP2b adds keys only the backend writes (after every real scan): `updatesLastCheck`
  (epoch seconds of the last automatic or manual scan), `updatesLastOffer` (that scan's offer with what fetch needs and the
  install `kind`, or absent), `updatesFolderFails` (missing / unreachable folder in a row; absent = 0),
  `updatesFolderProblem` (`"missing"|"unreachable"|"empty"|"unusable"`, absent = none; `"unusable"` (BF): the newest
  newer package is complete but packed with a method py7zr cannot unpack, e.g. 7-Zip's BCJ2 - never offered, not a failure). A change of `mode` or `folder` through
  `POST /settings` removes the four (a check is due at once).
- Install kind (decided once per process). `InstallKind` = `"windows-x64-installer"` (frozen, `unins000.exe` beside
  `sys.executable`), `"windows-x64-portable"` (not frozen, `_RUN_DIR` is named `app`, `../runtime/python.exe`), `"linux-x64-portable"` /
  `"macos-arm64-portable"` (frozen, on that OS), `"pip"` (not frozen, no `run.py` in `_RUN_DIR`), `"source"` (`run.py`, no
  runtime), `"unknown"` (anything else, e.g. frozen Windows without the uninstaller). The kinds match `latest.json`'s package keys.
  `app_dir`: the installer and the POSIX kinds use `dirname(sys.executable)`; the Windows portable uses the parent of `_RUN_DIR`.
- File names per kind (case-insensitive): `SignalViewer-Setup-<v>.exe`; `SignalViewer-<v>-Windows-x64-portable.zip`
  (**.zip**; UPl: **or .7z**, see the UPl notes below); `SignalViewer-<v>-Linux-x64-portable.7z`; `SignalViewer-<v>-macOS-arm64-portable.7z`;
  pip: any of them (only to learn the version). `"source"` / `"unknown"`: no check.
- The installer's record: `{app}\install.ini`, `[Install]`, `Source=<the folder Setup ran from>` (W2 writes it, W1 reads it).
- Env: `SV_UPDATES_DIR` (pre-fills the folder), `SV_NO_UPDATES=1` (no question, no check), `SV_OFFLINE=1`.
  Test-only: `SV_UPDATES_URL` (replaces the `latest.json` URL; plain http to 127.0.0.1 is allowed only through it),
  `SV_UPDATES_KIND` (pretend to be an install kind), `SV_UPDATES_SETTLE` (seconds a folder file must keep its size,
  default 2), `SV_UPDATES_NO_APPLY=1` (apply checks everything but neither starts the helper nor closes the app),
  `SV_UPDATES_DELAY` (UP2b: seconds after the server started before the first automatic scan, default 5; e2e set 0),
  `SV_UPDATES_NEEDS_ADMIN=1` (UPp: pretend the app's folder is not writable).
- Downloads: `file` is relative to the directory of the `latest.json` URL. They go to `~/.signalviewer/updates/<version>/<file>`.

| Route | Request JSON | Response JSON |
|---|---|---|
| `GET /api/updates/state` | - | `UpdatesState` |
| `POST /api/updates/settings` | `{mode?, folder?, asked?}` (any subset) | `UpdatesState` (400 for a bad mode) |
| `POST /api/updates/check` | `{manual?: bool}` (manual: a skipped version is offered too) | `{offer: UpdateOffer\|null, why: {folder: string, online: string}}` (not manual: answers at once, see UP2b) |
| `POST /api/updates/fetch` | `{version}` (must be the last check's offer) | `JobInfo` (the existing `app/jobs.py`, kind `"update-fetch"`) |
| `GET /api/jobs/{id}`, `POST /api/jobs/{id}/cancel` | existing | `phase`: `"copy"\|"download"\|"check"`; done: `result = {version, path, size}`; a failed size / sha256 / archive check gives `error`, and the file is deleted |
| `POST /api/updates/apply` | `{version}` (fetched and ready) | `{ok: true, closing: "window"\|"server"\|"none", dryRun: bool}` (409 with a readable `detail` otherwise) |
| `POST /api/updates/skip` | `{version}` | `UpdatesState` |
| `POST /api/updates/message/dismiss` | - | `{ok: true}` (deletes the message file) |

`why.*` is a short English log reason (`"no folder set"`, `"timeout"`, `"latest.json: missing version"`, `"ok"`…). The UI
does not show it to users.
The check runs both sources in parallel, each with a 3 s timeout plus the settle wait; the higher version wins. Equal or lower gives `offer: null`.

**UP2b - rare, and never in the way (owner, 2026-12-16).** No request touches the updates folder or the network except
`check` with `manual: true` (*Check now*), which always scans and waits (bounded as above).
- `GET /state` returns only kept values. `suggestedFolder` is found in a background thread (started by the first state
  call); until then it is `SV_UPDATES_DIR` or `null`, and so is `settings.folder` when none is saved. Read state again a
  moment later if the page needs it (known within ~3 s).
- `check` without `manual` answers at once: the kept result (the last scan's in this process, or `updatesLastOffer`
  read back at start, with `why: {folder: "cached", online: "cached"}`; `"not due"` when there is none), or
  `{offer: null, why: {folder: "pending", online: "pending"}}` when it has just started a background scan (or one runs).
  The page then asks again a few seconds later (the call is cheap and never starts a second scan) or reads `state.offer`.
  A background scan starts only when one is due: never before `updatesLastCheck` + 24 h (+ 7 days after 3 folder
  failures in a row), at most once per process, and no sooner than `SV_UPDATES_DELAY` s after the server started.
  A kept offer not newer than the running version, skipped, or for another install kind is not shown.
- Every folder access (listdir, stat, open, the settle wait) runs in one daemon thread at a time with a hard limit
  (3 s + settle); a folder that does not answer is `why.folder: "folder unreachable"`, and a thread still hanging from
  before means unreachable again, with no new thread. Missing / unreachable counts in `updatesFolderFails`; a folder that is
  there but holds no package of this kind is `why.folder: "no package of this kind"` (problem `"empty"`, not a failure).
  No popup for any of these.
- `UpdatesState` gains (additive; old pages ignore them): `lastCheck: number | null` (`updatesLastCheck`) and
  `folderProblem: "missing" | "unreachable" | "empty" | "unusable" | null` (the last scan's; the UI words it, e.g. *the folder was not
  reachable (last tried …)*).
- `--no-open` (no window, no browser loop): run.py watches `updates.QUIT` too, so apply's `closing: "server"` exits there.

**apply, by kind.** First `update_helper.launch(...)` (below), then the app closes the way it closes today. Window
mode: set `system.WINDOW_STATE["close_ok"] = True` and call every `system.CLOSE_WINDOW` (as `/api/window/close` does), in a
thread about 0.5 s later so the answer reaches the page. Browser mode: set `updates.QUIT` (a `threading.Event`); W1
adds `or updates.QUIT.is_set()` to run.py's browser loop, which then sets `server.should_exit`. `pip`: 409 (the notice
shows `pipCommand`). **The page** (W3) calls apply only after unsaved work was saved or let go through the existing W10
prompt (`unsaved.ts` `isDirty` / `saveAll`). Cancel there cancels the update. Browser mode: the page then says "the app
restarts in a new tab - you can close this one".

```ts
// W3 adds these to api.ts exactly so (types at the end of the file, functions at the end of `api`)
export type InstallKind = "windows-x64-installer" | "windows-x64-portable" | "linux-x64-portable" | "macos-arm64-portable" | "pip" | "source" | "unknown";
export type UpdatesMode = "folder" | "folder+online" | "off";
export interface UpdateOffer { version: string; source: "folder" | "online"; file: string; size: number | null;
  required: boolean; notes: string | null; pipCommand: string | null; skipped: boolean }
export interface UpdateMessage { ok: boolean; version: string; from: string; kind: InstallKind; message: string; log: string | null; at: number }
export interface UpdatesState { kind: InstallKind; version: string; settings: { mode: UpdatesMode; folder: string };
  asked: boolean; suggestedFolder: string | null; onlineAllowed: boolean; onlineReason: "" | "offlineForced" | "offlineOnly";
  noUpdates: boolean; noUpdatesReason: "" | "env" | "source" | "unknown"; offer: UpdateOffer | null; skipped: string | null;
  message: UpdateMessage | null; lastCheck?: number | null; folderProblem?: "missing" | "unreachable" | "empty" | "unusable" | null }
  updatesState: () => call<UpdatesState>("/api/updates/state"),
  updatesSettings: (s: { mode?: UpdatesMode; folder?: string; asked?: boolean }) => call<UpdatesState>("/api/updates/settings", s),
  updatesCheck: (manual = false) => call<{ offer: UpdateOffer | null; why: { folder: string; online: string } }>("/api/updates/check", { manual }),
  updatesFetch: (version: string) => call<JobInfo>("/api/updates/fetch", { version }),   // then api.job / api.cancelJob
  updatesApply: (version: string) => call<{ ok: boolean; closing: "window" | "server" | "none"; dryRun: boolean }>("/api/updates/apply", { version }),
  updatesSkip: (version: string) => call<UpdatesState>("/api/updates/skip", { version }),
  updatesDismissMessage: () => call<{ ok: boolean }>("/api/updates/message/dismiss", {}),
```
`suggestedFolder` is the first match of: `install.ini` Source (still there and holds a package of this kind), `SV_UPDATES_DIR`,
`prefs.lab_dir()/updates`. `settings.folder` before anything is saved: `suggestedFolder or ""`. `asked` is `updatesAsked`.
The page asks the first-start question when `!asked && !noUpdates`; closing it saves `{mode:"folder", folder, asked:true}`.
The page calls `updatesCheck()` once after start (never blocking the first render) when `asked && mode != "off" && !noUpdates`.
UPp (additive): `UpdateOffer` gains `needsAdmin?: boolean` and `adminPath?: string | null`. The app's folder (the
installer's, a portable folder's parent) not writable for this user - worked out once in a background thread, never on a
request - gives `needsAdmin: true` and `adminPath` = the folder's file (or the release page online); the notice then says
what to do (run the new Setup as administrator) instead of *Update now*. fetch's own check stays the safety net.
`UpdatesState` gains `updating?: boolean` (UPp): the helper's copies are fresh and its message is not written yet (it
writes it ~8 s after it started the new version) - the page reads the state again a few times to show the message at
this start. ui_settings gains `updatesLastFor` (backend only: `"<mode>|<folder>"` the kept result was found for).
`pipCommand` is `pip install -U signalviewer` (or `signalviewer-lite` when that distribution is installed).

**The helper (W2):** `backend/app/update_helper.py`, standard library at import time (`py7zr` imported only to read a `.7z`).
W1 imports it inside apply and mocks it in its tests; W1 does not create it.
```python
class UpdateError(Exception): ...          # its text is for the user (what happened, what to do)
def launch(kind: str, package: str, app_dir: str, pid: int, restart_cmd: List[str], version: str, from_version: str) -> None
```
`launch` copies what must run outside `app_dir` to `~/.signalviewer/updates/helper/`, starts it detached and returns.
`restart_cmd`: Windows portable `[<app_dir>\runtime\pythonw.exe, <app_dir>\app\run.py]`, POSIX `[<app_dir>/SignalViewer]`,
installer `[<app_dir>\SignalViewer.exe]`, plus the option flags this process was started with (never the file paths).
How each kind runs is up to W2, within these limits:
- Windows portable: `sv_update_helper.py` runs with copies of `runtime\`'s top-level files. Nothing is loaded from `app_dir`
  (a loaded DLL locks the folder).
- POSIX portable: `<exe> update-helper …`, a run.py subcommand next to `study` / `cli`. It imports everything before the
  first rename.
- Installer: a generated `.cmd` / PowerShell script. Setup itself replaces `SignalViewer.exe`.

The helper's command line is `--pid N --kind K --package P --app-dir D --restart-cmd '<JSON list>' --version V --from-version V0
--result ~/.signalviewer/updates/last-update.json --log ~/.signalviewer/logs/update.log`. It waits for `pid` to end (and
for `~/.signalviewer/starting.lock` to be absent), then: portable kinds extract to `D.new`, rename `D` to `D.old` and
`D.new` to `D`; the installer runs `/VERYSILENT /SUPPRESSMSGBOXES /CURRENTUSER /NORESTART /DIR="D"`. Then it starts
`restart-cmd`. It writes `--result` = `UpdateMessage` JSON, `ok:false` on any failure, after it has put `D` back and started
it. It keeps `D/lab` (move it into the new folder). **`.old` cleanup is W1's job**: at the first `GET /state` of a process,
in a thread, remove `<app_dir>.old` when it exists and `last-update.json` says `ok` for this version. `state.message` shows
that file until it is dismissed.

**UPl - no limitations left (owner, 2026-12-16; all additive, old pages and old helpers keep working):**
- Kinds: `InstallKind` gains `"windows-x64-onefile"` (`build.bat onefile`: frozen Windows, `sys._MEIPASS` outside the exe's
  folder). A frozen Windows folder without `unins000.exe` (`build.bat portable`) is `"windows-x64-portable"` (`app_dir` =
  the exe's folder; it updates from the Windows portable package - the helper runs from the extracted package's runtime).
  `"windows-x64-onefile"` and `"unknown"` are *manual* kinds: they check (onefile / unknown on Windows: the Setup, then the
  portable package; unknown elsewhere: this system's `.7z`; `latest.json`: that key), fetch, and apply answers
  `{ok: true, closing: "none", dryRun: false, manual: {path, folder}}` (the fetched local file) - also a portable copy
  whose parent folder is not writable. `noUpdatesReason` is now only `""|"env"|"source"`.
- Windows portable file name: `.zip` **or** `.7z` (the `.zip` first at one version). fetch extracts a portable package
  to `<app_dir>.new` as its last phase (`phase: "extract"`); apply passes it to `launch(..., extracted=DIR)` (keyword
  only) and the helper gets `--extracted DIR` (it still extracts `--package` without one). `<app_dir>.new` not used by a
  pending update is removed at the next start.
- A folder in use (the rename of `D` fails for `RENAME_WAIT` s, `SV_UPDATE_RENAME_WAIT`): `D` stays, the old version
  starts with `SV_UPDATE_PENDING_TRIED=1`, the helper writes `~/.signalviewer/updates/pending.json` = `{version, from,
  kind, package, appDir, extracted, tries, error, at}` and `--result` with `pending: true`. run.py's start (no files
  given, no `SV_UPDATE_PENDING_TRIED`, this user's app not running, tries < 3) calls `updates.apply_pending_at_start()`,
  which launches the helper and ends the process. Success or another failure removes `pending.json`.
- The installer kind's `update.ps1`: `/ALLUSERS` when the uninstall key is under HKLM (or the folder is in Program Files),
  else `/CURRENTUSER`; when `D` or its parent is not writable (`SV_UPDATES_NEEDS_ADMIN=1` pretends) the install step runs
  elevated (`Start-Process -Verb RunAs`, `-Phase install|restore`); it copies `D` to `D.old`, runs Setup, runs the new
  `SignalViewer.exe cli --version`, and puts `D.old` back on a non-zero code (or when the restarted app stops at once).
  A declined approval: the old version starts, `--result` says so with `path` = the Setup. `needsAdmin` stays the flag
  for the wording (installer: *Windows will ask for an administrator's approval*; portable: the manual install).
- `UpdateMessage` gains `pending?: boolean`, `path?: string | null` (a file to run by hand), `canRetry?: boolean` (a
  failed update whose package is kept). `UpdatesState` gains `pending?: {version, tries, maxTries, waiting, error, at} |
  null`. Routes: `POST /api/updates/retry {version}` -> `{offer}` (the kept package as the offer; the page runs Update
  now with it; the message and `pending.json` go), `POST /api/updates/pending/cancel` -> `UpdatesState`,
  `POST /api/updates/reveal {path}` -> `{folder}` (only inside `~/.signalviewer/updates/` or the logs folder; the app's
  one `common.reveal_folder`). Dismissing a failed message deletes its package; a newer version's package nobody
  installed goes after 7 days (not a pending one's).

**i18n:** area `app` (`i18n/app.ts`, `i18n/he/app.ts`), key prefix `upg` (`upd*` is taken).

## 2. The colour function (W4 builds; W5, W6, W7, W8 call)
`colorLines` in `store/selectors.ts`, re-exported from `store.ts`. **Call it inside `commit` after adding or removing
lines of a plot.** It may also be called on a plot that is not in `ws` yet (templates build plots first).
```ts
export function colorLines(plot: Plot, runs: RunInfo[], ws: Workspace): boolean   // true = the plot changed rule
```
- Plot lines (not states) from ONE recording (`recordings.ts` `recordingOf`) are coloured by name:
  `ws.nameColors[sameSignalKey(sig)]`. A name not in the map yet takes the next palette colour and is added.
- From TWO OR MORE recordings, with a signal that is there from two of them (NC2-G: different signals of one run's loggers are not a comparison - they keep their names' colours, unless the plot says `byRecording`: ⋯ ▸ View ▸ *Colour by recording*): the recording's colour (`Recording.color`), and `autoStyle` by name in the order the names came:
  `solid`, `dot`, `dashdot`, `longdash`… Never `dash`: it stays the setpoint's (desired.ts).
- A line with `colorSet` keeps its colour. A line with `lineStyle` or `dash` keeps its style.
- A change of rule shows the notice *Coloured by recording* with Undo, by itself (deferred, after the commit). Callers ignore the boolean.
- **Usage (W5/W6/W7/W8):** `plot.signals.push(newPlotSignal(id, ws)); colorLines(plot, useApp.getState().runs, ws);`.
  A feature that gives a line a colour with a meaning sets `colorSet: true` on it. Never call `colorByFile`,
  `colorAllocator`, `nextColor` or `TRACE_COLORS[i]` for a line.

*STAGE-0* model fields (store/model.ts). All are optional, so old files open unchanged:
```ts
// PlotSignal:
  /** MR1: the colour was chosen (by hand, or by a feature that gives it a meaning) - the colour rule keeps it.
   *  Absent in old sessions: W4 treats a colour that no automatic palette gives as chosen. */
  colorSet?: boolean;
  /** MR2: the style the colour rule gave (several recordings in one plot); `lineStyle` / `dash` by hand win */
  autoStyle?: LineStyle;
// Workspace:
  /** MR1: the colour of each signal NAME (key: sameSignalKey) for plots of one recording. Absent: built from the plots as they are. */
  nameColors?: Record<string, string>;
```
*STAGE-0* stub appended to selectors.ts. It keeps today's behaviour. Add `colorLines` to the export list in store.ts.
```ts
/** MR1/MR2 (docs/dev/contracts_up_mr.md §2): THE colour rule for a plot's lines - call inside commit after adding or
 *  removing lines. Stage-0 stub (today's rule); W4 replaces the body, never the signature. */
export function colorLines(plot: Plot, runs: RunInfo[], _ws: Workspace): boolean {
  const auto = new Set(TRACE_COLORS.map((c) => c.toUpperCase()));
  colorByFile(plot, runs, false, (s) => !!s.colorSet || (!auto.has(s.color.toUpperCase()) && s.color.toUpperCase() !== fileMark(runs, s.sig)?.color.toUpperCase()));
  return false;
}
```
**Callers today (W4 migrates them, except where marked).**
- Rule: `store/selectors.ts` 120 `shade`, 129 `colorByFile`, 149 `newPlotSignal` (W4 makes it take the name's colour),
  179 `nextColor`, 186 `colorAllocator`.
- `store/actions/plots.ts`: 18-24 `sameNameByFile`; 105 / 125 / 185 / 206 / 211 / 231 / 252 / 270 / 458 / 472 / 495 / 615
  `newPlotSignal`; 200 `contrastColor` (the pairs); 281 `colorPlotByFile`; 725 and 785 `TRACE_COLORS[i]`. Also
  `updateSignal(s)` 299 / 477 and `styleLines` 686, which set `colorSet` when they get a colour.
- Elsewhere: `components/CompareTable.tsx` 54-55; `ComparePanel.tsx` 216, 431; `segments.ts` 29; `sync.ts` 56-67 (fixed
  meaning: `colorSet`); `peers.ts` 172; `reportDoc.ts` 244 (take the tab's line colours); `PlotView.tsx` 316
  (*Colour by file* menu); `styleLines.ts` 34; swatches in `Inspector.tsx` 394 / 439 and `StyleLinesDialog.tsx` 61.
- Tests: `sameColour.test.ts`, `lineDefaults.test.ts`, `styleLines.test.ts`.
- **W7 migrates** `templates.ts` 424 and 445-448 (the apply is W7's). **W6 migrates** `WhatChanged.tsx` 148 and 198.
- Outside the rule (map objects, conditions, chart fallbacks), left as they are: `InsSection.tsx` 165 / 174,
  `ObjectDialog.tsx` 233, `objectAdd.ts` 96-100, `templates.ts` 265, `conditions.ts` 92, `OccChart` 49, `EnvelopeChart` 56,
  `StepChart` 62, `relation.ts` 280, `WhatChanged.tsx` 476.
- Also W4: the recording colours in a fixed order in `backend/app/store.py` (`FILE_COLORS`, `mark()`); the new
  `LineStyle` `"longdash"` (model, `DASH`, `settings.ts` validation, `lineStyle_longdash`); `DEFAULT_LINE_WIDTH` set to 2.

## 3. The "recording" helpers (W5 owns; W4, W6, W7 use)
*STAGE-0* new file `frontend/src/recordings.ts`. It is pure (no store import, so selectors.ts can import it). W5 may add
exports; the ones below stay as they are.
```ts
/* MR (docs/dev/contracts_up_mr.md §3): a RECORDING is one run as the user sees it - a data file, or files joined into one
   (RG: the backend lists the joined one as a run of format "group" with group.members; its files stay open too). */
import type { RunInfo } from "./api";
import { runLabels } from "./names";

export interface Recording { id: string; tag: string; color: string; label: string;
  runIds: string[];   // every run id whose signals belong to it: [id], or [groupId, ...members]
  members: string[];  // its files: [id], or the group's members
  joined: boolean }

export function listRecordings(runs: RunInfo[]): Recording[] {
  const inGroup = new Set(runs.flatMap((r) => (r.format === "group" ? r.group?.members ?? [] : [])));
  const labels = runLabels(runs);
  return runs.filter((r) => r.format !== "derived" && !inGroup.has(r.id)).map((r) => {
    const members = r.format === "group" ? r.group?.members ?? [] : [r.id];
    return { id: r.id, tag: r.tag ?? "", color: r.color ?? "", label: labels.get(r.id) ?? r.name,
      runIds: r.format === "group" ? [r.id, ...members] : [r.id], members, joined: r.format === "group" };
  });
}

/** The recording a run id or signal id ("<runId>/<name>") belongs to; null for derived signals and unknown runs. */
export function recordingOf(runs: RunInfo[], runOrSig: string): string | null {
  const rid = runOrSig.split("/")[0];
  const r = runs.find((x) => x.id === rid);
  if (!r || r.format === "derived") return null;
  return runs.find((x) => x.format === "group" && x.group?.members.includes(rid))?.id ?? rid;
}

/** The distinct recordings of these signal ids, in listRecordings' order. */
export function recordingsOf(runs: RunInfo[], sigs: string[]): string[] {
  const got = new Set(sigs.map((s) => recordingOf(runs, s)));
  return listRecordings(runs).map((r) => r.id).filter((id) => got.has(id));
}
```
*STAGE-0* appended to the existing `frontend/src/recGroups.ts`. This is the Join offer as one callable action.
```ts
export interface JoinSet { ids: string[]; name: string; labels: string[] }
/** MR: open files that look like one recording but are not joined (only sets touching `among` - run ids - when given). */
export async function joinCandidates(among?: string[]): Promise<JoinSet[]> {
  let found: Awaited<ReturnType<typeof api.groupsSuggest>>;
  try { found = await api.groupsSuggest(); } catch { return []; }
  return found.groups.filter((g) => !g.ids.some((x) => groupOf(x)) && (!among || g.ids.some((x) => among.includes(x))))
    .map((g) => ({ ids: g.ids, name: g.name, labels: g.labels }));
}
/** MR: the Join offer's one click - join these sets (one Undo) and say so. The joined recording is in `runs` once the
 *  backend answers (pushGroups): re-read listRecordings when `runs` changes. */
export function joinOffered(sets: JoinSet[]): string[] {
  const ids = joinAll(sets);
  if (ids.length) useApp.getState().toast({ kind: "info", key: "rg-offer", text: translate(useApp.getState().lang, "rgJoined", { n: ids.length }) });
  return ids;
}
```
**Joined recording's tag and colour (W4, in `store.py` `mark()`):** the group run takes its first member's tag and
colour. Files inside a group do not use up a place in the fixed order. FX (2026-12-17): a join or a split renumbers every recording by its
place among the recordings (`store._renumber`: A, B, C... and palette colours 1, 2, 3...; a joined recording stands in its
first file's place) - a tag / colour chosen by hand stays (`markHand`, saved with the session). FX2: the page sends a join / split to
the backend first and commits the groups together with every tab's plots recoloured (`recGroups.changeGroups`, as LY4's
`moveRecording`): one Undo step; a line's colour chosen by hand (`keepsColour`) stays.

## 4. The "Which recordings?" dialog (W7)
- `frontend/src/whichRecordings.ts` holds a module-level resolver:
  `export interface RecordingChoice { recordings: string[]; layout: "tabs" | "together" }` and
  `export function askRecordings(o: { preselect?: string; candidates?: string[] } = {}): Promise<RecordingChoice | null>`.
  `candidates` defaults to all `listRecordings` ids. With 1 candidate or fewer it resolves at once, without a dialog,
  to `{recordings: candidates, layout: "tabs"}`. Cancel gives `null`.
- ui slice: `whichRec: { preselect?: string; candidates: string[] } | null` (open), `whichRecLast: RecordingChoice | null` (the
  last answer, kept for the app's session and offered first).
- `components/WhichRecordingsDialog.tsx` (default export) is lazy in `shell/Dialogs.tsx` (`{whichRec && <WhichRecordingsDialog />}`).
- W6 does not wait for it: *What changed?* gets its own single-choice `<select>` over `listRecordings`.

## 5. i18n
Keys are flat and every area is merged into one object, so a duplicate key silently wins. Each workstream adds its keys
in ONE block at the END of the area file, with the same keys in `i18n/he/<area>.ts`, under `// W<n> (UP|MR)`. Prefixes:
| W3 | W4 | W5 | W6 | W7 | W8 |
|---|---|---|---|---|---|
| `upg*` in app | `mrc*` in plots (colours, width, Highlight) | `mrj*` in files (join), `mrs*` in the area of the strip's existing strings | `mrw*` in investigate | `mrr*` in templates | `mrf*` (ƒ) / `mro*` (operations) in signals |

Existing keys may be reused, never renamed. W4 adds `lineStyle_longdash` next to the other `lineStyle_*` keys (the one
exception to the end-of-file rule).

## 6. Shared files (each touches only its region; the manager merges)
- `run.py`: W1 adds the browser loop's `updates.QUIT` check. W2 adds the `update-helper` subcommand in `main()`.
- `backend/app/main.py`: W1 and W6 each add an import and an `include_router` line (when they add a router).
- `backend/app/store.py`: W4 only (`FILE_COLORS`, `mark`).
- `requirements.txt`, `SignalViewer.spec`, `installer/SignalViewer.iss`, `.github/workflows/build.yml`, skill `sv-release`: W2 only.
- `frontend/src/api.ts`: W3 adds the §1 block at the ends. W6 extends the first-change call (args only). Others add at
  the end, if they need anything.
- `store/model.ts`: stage-0 fields, then W4 (`LineStyle`). Others add nothing without saying so in the report.
- `store/selectors.ts`: W4 only.
- `store.ts`: stage-0 adds `colorLines`. A worker's new re-exports go in a NEW `export {…}` line at the end, under its comment.
- `store/slices/ui.ts`: W3 (update dialog state), W4 (highlighted recording, UI only), W5 (strip picks), W7 (`whichRec*`).
  Each appends at the end of the interface and of the initial values.
- `DataPanel.tsx`: W5 owns the file rows (join chip, folded parts, the multi-select *These are one recording*). W8 owns the
  signal rows' right-click (ƒ items, quick operations; the `tf-badge` at 672 stays).
- `PlotView.tsx`: W4 owns the plot menu (316, *Highlight one recording*) and the chip swatch's style. W8 owns `chipMenu`
  (91) and the ƒ badge on the chip (542). Put the badge after the swatch, as its own element.
- `Inspector.tsx`: W4 owns the colour / style fields (sets `colorSet`). W8 owns a new ƒ section.
- `SettingsDialog.tsx`: W3 adds a new *Updates* section. W4 changes only the *New lines* width.
- `CommandPalette.tsx`: W3 (*Check for updates*), W5 (*Join*), W8 (operations, if any). Each is a block in the list.
- `TopBar.tsx`: W3 (Help ▸ *Check for updates*). `shell/Dialogs.tsx`: W3 (first-start question), W7 (§4).
- `templates.ts`: W7. `WhatChanged.tsx`, `svcore/firstchange.py`: W6. `OverviewStrip.tsx` and the tab's states strip: W5.
  `TimeChart.tsx`: W4.
- UP3b (the version shown in the app, RUN_UP_MR.md addendum): W3 only - it extends the one place that shows the version today.

## Notes for the manager
1. **Windows portable `.7z` is not offered** (the spec says "also `.7z`"). The helper cannot read `.7z` with the standard
   library. Loading py7zr from the app's own `runtime\` would lock the folder it must rename. Every release ships the
   `.zip`, so nothing is lost.
2. **New dependency `py7zr`** (Linux / macOS packages are `.7z`; the update must read them without 7-Zip). W2 adds it to
   `requirements.txt` and the PyInstaller spec, with the reason in the task notes. W1 imports it lazily, and its `.7z`
   tests use `pytest.importorskip("py7zr")`. Please confirm.
3. **Joined recordings and the fixed colour order:** today members get A and B and the group gets C (`mark()` runs per
   run). §3's rule (the group takes its first member's mark) gives "a joined recording has one colour and one tag". A
   member still keeps its mark where it is shown alone (inside its group's folded parts).
4. **Installer upgrade over the running app**: apply exits first, and the installer kind's script waits for the pid. The
   spec's fallback (a Setup without `/VERYSILENT`) is W2's call if this is not reliable in `build.yml`.
5. **The notice's three buttons**: a toast has `action` and `action2` only. W3 may use Update now = `action`, Skip =
   `action2`, Later = close, with no timeout. Or W3 can make a small banner; W3 decides (CLAUDE.md "existing mechanism first").
6. The fetch reuses `app/jobs.py`. It reports a progress fraction and a phase, not bytes. The UI shows %.
7. **Old sessions' colours:** W4 keeps the old `TRACE_COLORS` / `FILE_COLORS` as a legacy list, so that "a colour no
   automatic palette gives" (= chosen by hand) still holds after the palette changes.
