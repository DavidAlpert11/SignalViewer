# Roadmap

Audience: flight-test / drone engineers and simulation engineers (MATLAB and Python).
Rules for every task: see `/CLAUDE.md`. Tick `[x]` only when "Done when" is met.
The order of work and the detailed specs are in `TASKS.md` (the work queue).
Spec files named below for finished milestones (SWEEPS_MODEFRONTIER, NAVIGATION, REVIEW_2026-11-16, E2E_MAP,
OUTREACH) were removed on 2026-11-18: `git show 7b16eef:docs/dev/<name>`.

---

## Milestone 1 — 1.1.0: fixes, file finding, cleaner screen

- [x] **T01 Decimation outside the data range** — *re-assessed: not a bug.*
  `decimate_for_view` deliberately keeps coarse context on both sides of the window (so
  panning never blanks and lines reach the edges). Clipping it would have broken panning.
  Done: behaviour documented in the docstring + `test_decimation_keeps_context_outside_the_window`.

- [x] **T02 Faster, safer folder listing**
  `list_dir` calls `stat()` twice per entry; drive listing on Windows probes A–Z with
  `os.path.exists`, which can hang on a disconnected network drive. Stat once; list drives
  with `GetLogicalDrives` (ctypes) and never touch them.
  Done when: test for listing; no behaviour change in the browser.
  Done: `_windows_drives` (bitmask, never touches a drive), `_entry` stats once;
  `~` is expanded in typed paths. Test: `test_fs_list_and_complete`.

- [x] **T03 Path autocomplete in the file browser** (user request)
  New `POST /api/fs/complete {text, exts}` → folders/files whose names start with the
  last path segment (case-insensitive on Windows), max 50, folders first.
  UI: dropdown under the path box while typing (debounced), ↑/↓ + Enter to choose,
  **Tab completes** the longest common prefix, a chosen folder continues completing
  (`C:\Us` → `C:\Users`), a chosen file selects it. Also:
  - typing while the list has focus filters the current folder (type-to-filter);
  - clickable breadcrumbs above the list (each segment opens that folder).
  Impact: FileBrowser is shared by open / save / folder pickers (`pickPath`) — all three
  must keep working; folder mode lists folders only; RTL; Hebrew strings.
  Done when: backend tests for complete; manual check in all three picker modes.
  Done: `/api/fs/complete`; dropdown (combobox, ↑/↓/Enter/Tab/Esc), breadcrumbs,
  type-to-filter (first Esc clears the filter, the second closes). A lone letter is a
  drive only when no folder is shown. Found by the e2e test: a filtered-away row took the
  focus with it - the dialog now keeps the focus. Tests: backend + e2e
  `test_file_browser_autocomplete`; open / save / folder pickers covered by the existing
  e2e files (all green, run per file).

- [x] **T04 Investigate `/api/files/open` dropping the connection** when the server is
  started on its own (`uvicorn app.main:app`). Find the cause, fix, add a test.
  Done: *not a bug.* The server in that check had been started with `timeout 8` / in a
  shell that ended, so it was already gone. Started and called in one process, opening
  two files returns 200 with all signals. Existing tests already open files through the API.

- [x] **T05 One Follow control** — the "show last N seconds" select exists twice
  (Live settings popover and StageBar). Extract `<FollowSelect/>`; show it only in the
  StageBar while live (where it acts on the plots). Remove it from the popover.
  Done: removed from the Live settings popover; the StageBar select (live only) is the one place.

- [x] **T06 Two different "clear" actions, two different looks** — TopBar trash =
  "close all files" (asks first); StageBar trash = "clear plots of this tab". Give them
  distinct icons and labels; make "clear plots" undoable feedback (toast with Undo).
  Done: StageBar "Clear all plots" has its own eraser icon, a hint that files stay open,
  an Undo toast and a Ctrl+K entry. "Clear everything" keeps the trash and its confirmation.
  Found by the test: an old Undo toast undid the LATEST change. Toasts that undo the last
  workspace change (`undoesWs`) now go away on the next change / undo / redo, and the same
  message replaces the previous one instead of stacking.

- [x] **T07 Packaging and tests run from anywhere** — `pyproject.toml` with pytest
  `pythonpath = backend`, so `pytest` works from the repo root; silence the httpx warning.
  Done: `pyproject.toml` (pytest `testpaths`/`pythonpath`). The httpx warning is not
  silenced: `requirements-dev.txt` already installs `httpx2`, which removes it.

- [x] **T08 Inspector starts closed** and opens by itself the first time a signal chip is
  selected or the cursor is turned on. The user's own open/close choice is remembered
  (localStorage) and then wins. Impact: e2e S04/S05 click a chip first → still open.
  Done: `sv3.inspector` in localStorage (UI state, not in sessions); the cursor / dual
  cursor open it unless the user closed it; a chip click always opens it. e2e test added.

- [x] **T09 "Open an example" on the welcome screen** — bundle `examples/` in the
  PyInstaller spec, `GET /api/examples`, buttons on the welcome card (flight + car runs).
  Done: `GET /api/examples` (missing files left out; `SV_EXAMPLES` for the exe, set in run.py;
  examples bundled in the spec). Welcome line with two links that use `openPaths`. Tests: backend + e2e.

- [x] **T10 Flight segments** - any state signal (flight mode, gear, a text column), not only
  flight logs, so it lives in the Inspector (properties of the selection) when the signal is
  shown as states: total time per value + the list of segments. A row calls the existing
  `showSpan` (zoom + both cursors), so the existing "Between cursors" statistics are the
  per-segment statistics - no second mechanism. Backend: `/api/segments`; the stretch logic was
  moved out of `/api/stats` into `_stretches` and is shared by both. Tests: backend + e2e.
- [x] **T10b Same segment across runs** (e.g. the 2nd AUTO of every open flight, side by side
  in the comparison table).
  Done: `segment_windows` + `POST /api/segments/across {runs, state, value, occurrence}` (1-based,
  -1 = last) on the existing `_stretches`. `/api/compare` and `/api/compare/all` take optional
  `windows {runId: [t0, t1]}`: `_windowed` cuts each signal to its run's window and puts it on
  time since t0, so `compare_runs` and the per-file statistics work unchanged. UI: Compare runs >
  "Compare over: The whole runs | A segment" (state signals shared by >= 2 chosen files, value
  with its text, occurrence), per-file window list; only files with the segment take part.
  `segments.ts` `showSegmentPlot`: the files' lines with the existing per-signal `tOffset` =
  -t0, in a tab named after the segment, x range [0, longest]; used by the list and the table.
  "Plot differences" and "align in time" are hidden in segment mode (both work on absolute
  time). Tests: backend `test_segments_across.py`; e2e `test_compare_same_segment_across_runs`.

- [x] **T11a Python API and command line** (MATLAB and Python users)
  `import signalviewer as sv; rec = sv.load(path)` -> `.signals`, `.signal(name)` (numpy),
  `.table()` / `.to_dataframe()` (one time base, same rule as Export CSV, reuses `align_to`).
  `python cli.py info FILE [--json]`, `python cli.py export FILE --out x.csv|x.mat
  [--signals a,b --t0 --t1]`; MATLAB: `system(...)` + `load`. Reuses `Store.open_file`, so
  every format and its auto-detection behave as in the app. Loader prints go to stderr so
  `--json` stays parseable. Tests: `backend/tests/test_cli_api.py`.
- [x] **T11b Batch reports from a template** (`cli.py report --template T --out DIR files…`).
  Needs the template matching (`autoBind` / `applyTemplate`, now only in `templates.ts`)
  in ONE place: move it to the backend, have the UI call it, then the CLI uses the same code.
  Not duplicated in Python on purpose (CLAUDE.md: one way to do a thing).
  Done: `svcore/templates.py` is the one implementation of name matching, `expand`, `auto_bind`,
  `fit`, `slot_report` and `resolve` (a template's tabs with real signal ids; colour None = the
  caller picks). Pinned to the old TypeScript answers: `tests/data/template_matching_ts.json`
  (208 cases recorded from `templates.ts` before the move) + `test_template_matching.py`.
  Built-in templates are data now: `svcore/builtin_templates.json`, sent with `GET
  /api/templates` (`builtin`) and bundled in the spec. API `/api/templates/fit|bind|resolve`;
  the UI (TemplateStrip, TemplateLibrary, `applyTemplate`, now async) calls them. Kept in the UI:
  capturing tabs as a template, `expand` / `slotNames` / `includers` for showing a template's
  structure, and the three generators (their tabs go to `resolve` as `extraTabs`; the objects
  generator's fit stays in the UI because it uses `guessRoles`). Batch: `app/batch.py`
  (fresh `Store` per file, `auto_bind` + `resolve` + `fill_colors` -> report specs like
  `plotSpec.ts`, the same `report.build_*`), `cli.py report` / `cli.py templates`. Generator
  templates are refused with a message (their tabs come from what the app shows). Tests:
  `test_template_matching.py`, `test_batch_reports.py`; template e2e files all green.

### Found while working
- [x] **F03 3D measure test broke after T08** - not an app bug: with the Inspector closed the 3D
  view is wider, Cesium's field of view then shows less height, and one of the test's two fixed
  places fell below the canvas. The test now zooms out until both are on screen (a ground
  distance does not depend on zoom). CLAUDE.md: run every e2e file after a layout change.
- [x] **F01 Blank window with a POSIX locale** (`en-US@posix`, `C`): uPlot builds
  `Intl.NumberFormat(navigator.language)` at load and throws. `localeGuard.ts` (first import)
  normalises the tag. Verified with Node: those tags throw, `en-US` does not.
- [x] **F09 run.py served an old UI after git rewrote frontend/dist** (found by T38's e2e test in
  the whole-suite run): `committed_dist_is_current` trusted file times first, and git checkout /
  pull / clone give files fresh times - a dist restored or cloned after newer UI sources counted
  as "built later". Git history decides now; file times only for local changes (a dist built by
  hand, edited sources); no git: trust the committed UI. Tests: `test_launcher.py` (the old code
  fails `test_git_history_decides_not_file_times`); e2e `test_error_details.py` passes with the
  old dist in place (run.py builds the UI).
- [x] **F02 Whole e2e suite hangs when run in one process** (every file passes on its own).
  Closed 2026-10-18 (Q17): not reproducible - the whole suite in ONE process, detached from any
  terminal, passed 152/152 twice; the single failure in an earlier run was F09 (an old UI served).
  Earlier "stuck" runs overlapped heavy work on a 1-CPU sandbox. `pytest tests/e2e` is documented.
  Narrowed down: the same files hang only when pytest runs detached from a terminal
  (background / nohup) in the build sandbox; in the foreground every file passes. Check on a
  developer machine / CI before changing the fixtures.

## Milestone 2 — 1.2.0: flight-test tools
- [x] **T12 Live MAVLink** (UDP / TCP / serial) as a source, next to file following. Shipped (reconciled 2026-11-18;
  the check on a real radio / SITL stays with the owner).
  Works with SITL too. *Implemented, waiting for the SITL / radio check (see TASKS.md Q1).*
  `svcore/mavlive.py` `Receiver`: pymavlink connection (MAVLink 2, robust parsing,
  autoreconnect) in a thread; every frame is written as a .tlog record (8-byte BE µs + frame,
  batched ~5×/s) to `~/.signalviewer/recordings/mavlink-<date>-<time>.tlog`. No parser of its
  own: the UI (`mavlink.ts`) opens the file with `openPaths` once data is written and starts
  live mode, which reads it with the existing `append_tlog`. API `/api/mavlink/start|stop|
  status|ports`; one link at a time (409). Read-only unless `request` (GCS heartbeat 1 Hz +
  one REQUEST_DATA_STREAM ALL). UI: section in the Live popover (open state moved to the store
  `liveMenuOpen` for Ctrl+K), pill next to Live. New dependency pyserial (serial radios, pure
  Python); PyInstaller hidden imports for pymavlink.mavutil / serial. Tests: backend
  `test_mavlink_live.py` (fake vehicle over UDP: record, open, follow, reopen; read-only vs
  request; errors); e2e `test_live_mavlink`.
- [x] **T13 Limits (pass / fail)** - optional `limits {lo, hi}` on a plot signal (workspace ->
  undo, sessions, autosave; saved in templates and applied with them). Checked on the plotted
  value (scale, offset, time offset) by `svcore/limits.py` / `/api/limits`: violations, time
  outside, worst excess. Inspector: two fields + result; a violation row -> `showSpan`. Chart:
  dashed lines in the signal colour. Reports: a Limits column (pass / fail) in HTML, PDF and
  Word through one helper, only when a signal has limits. New theme colour `--ok`.
  Tests: backend (check, API, all three report formats) + e2e.
- [x] **T14 Monte-Carlo view** - plot mode "Envelope" (`env`): the plot's signals (one
  quantity from many runs - "Link files" adds it from all of them) on one time grid over their
  overlap: min-max, 5-95 % band, median (`svcore/envelope.py`, `/api/envelope`; scale, offset
  and time offset as plotted; between the cursors when both are on). Outliers: the biggest
  (> 3x) jump in the ranking of the runs' RMS distance from the median - ratios to the median
  distance flagged ordinary runs in testing (those distances are skewed). Own component
  `EnvelopeChart` (TimeChart untouched). Tests: backend (bands, one / two / no outliers) + e2e.
- [x] **T14b Envelope in reports** - the report computes the envelope with the same
  `svcore/envelope.py`: matplotlib `fill_between` (PDF, Word, images), uPlot bands in the HTML
  viewer (`viewer.js`), and the summary (runs, band, outliers named) as the plot's caption in
  every format and language. Found by the test: `_collect` dropped plots without `signals`, so
  the PDF / Word left the plot out while returning 200 - now checked by reading the PDF back
  (`pypdf`, tests only). Checked in Chromium: the HTML report draws it with no script errors.
- [x] **T14c** Zoom of an Envelope plot is its own (not linked with the tab's time plots). Done 2026-10-19 (Q56): the tab's range.
- [x] **T15 Video synchronised to the timeline** (local file, offset by a cursor pair).
  Done (2026-10-18): a plot MODE "video" (fits the grid, saved with the tab, in undo, left out of
  reports - no signals). `Plot.video = {path, offset}`, data time = video time + offset;
  `actions.setVideo / setVideoOffset`. Backend `app/routes/video.py`: `/api/video?path=` with its
  OWN Range handling (206 / 416 / suffix ranges; older Starlette sends the whole file and the
  player cannot seek), mp4 / m4v / mov / webm / ogv / mkv. `VideoView.tsx` (lazy): LOCKED - the
  cursor moves the video (> 0.04 s apart; while playing > 0.3 s), timeline playback plays it at
  `playSpeed` (<= 16x; faster it follows by seeking), the video's own play / seek moves the cursor
  (own seeks remembered so they do not echo back); "Line up..." unlocks so the video and the cursor
  can each be put on the same moment, "Lock here" sets offset = cursor - video time and locks; offset
  also typed; "No video at this time" outside the clip. Design note: with only a "Sync here"
  button the two were always coupled, so a new offset could never be set - found while writing
  the e2e test. Tests: `test_video.py` (backend, ranges, 10), e2e `test_video.py` (a real VP8
  clip made with ffmpeg; skipped without it). Not done: audio (muted, so autoplay is allowed);
  several videos stay independent plots.
- [x] **T16 Vibration: Welch PSD** - FFT plots get "Spectrum: FFT | Welch PSD" (averaged power
  spectral density, units²/Hz, ~8 pieces with 50 % overlap). New optional plot field
  `fftMethod` (absent = fft, so old sessions/templates are unchanged), carried everywhere
  `fftWindow` goes: plot, FFTChart, api, template save + apply, plotSpec, report (PSD scales
  with scale²), server. Test: `test_welch_psd_finds_the_tone_and_is_smoother`.
- [x] **T16b Motor-order marks** on spectra (needs the RPM / ESC signal chosen per plot).
  Done: optional plot field `fftOrders {sig, unit: rpm | hz, blades?}`; FFT controls get a picker
  of the plotted files' rotation signals (`ORDER_NAME`: rpm, ESC rpm / erpm, motor / rotor / prop
  speed; unit rpm when the name says so) and a blades select. `FFTChart` takes the signal's mean
  over the spectrum's window from `/api/stats` and draws 1x / 2x / 3x (+ blade pass) with a
  uPlot draw hook; `data-orders` on the canvas holds the base frequency. Not in reports or
  templates yet (the report's FFT has no marks). e2e `test_fft_motor_orders`.
  `q2roll` / `q2pitch` / `q2yaw` (Hamilton w-first quaternions, aerospace order, degrees).
  In the server list and in `formulaHelp.ts` (suggestions while typing; the sync test enforces
  both). Test: `test_formula_angles_and_quaternions`.
- [x] **T17b Frames NED / ENU / body / ECEF / LLA** - Create signals > "Frames": three components
  in, three derived signals out. Design: operation `frame` with `params.axis` 0 / 1 / 2 - one
  output axis per derived signal, so sessions, autosave, restore and live recompute need nothing
  new (old files unchanged). `params.qty` separates the two kinds of maths:
  - "vector" (velocity, acceleration...): rotation only. NED / ENU / body / ECEF. Body needs the
    attitude (body -> NED as PX4 / ArduPilot log it): roll / pitch / yaw (deg or rad, same
    convention as `q2roll`...) or a w-first quaternion (normalised). ECEF needs the vehicle's
    lat / lon per sample (north depends on where you are). Never a reference point.
  - "position": LLA (WGS84 ellipsoid, iterative inverse) / ECEF / NED / ENU. NED / ENU are
    metres from a reference point: `ref` "first" (first valid sample - only from LLA / ECEF) or
    "manual" (`ref_lat`, `ref_lon`, `ref_alt` above the ellipsoid). NED <-> ENU needs none.
    Body is refused (not a place).
  Aligned onto the first component's samples; yaw and longitude are unwrapped and quaternion sign
  flips removed BEFORE interpolating (otherwise a sample between 179 and -179 deg points the
  wrong way / a track across the antimeridian sweeps the globe). Kind tabs wrap in a narrow
  panel. Tests: `test_frame_*` (8, backend) + e2e `test_frame_conversion`.
- [x] **T17c Plain 3D plot (XYZ) + place on map** - plot mode "XYZ": the plot's signals in threes
  (X, Y, Z, ...), any units, nothing geographic. Y / Z aligned onto X's samples by the server
  (`svcore/xyz.py`, `/api/xyz`). Drawn on a 2D canvas with its own orthographic camera
  (`XYZCanvas` - no new library): back walls with grid and ticks, the track's shadow on the floor,
  start mark, the cursor's point with a drop line, values at the cursor; drag rotates, Shift+drag
  moves, wheel zooms, double click resets; the timeline's draw / window modes apply. "Equal
  scale" (default, for positions) and "Z down" (NED down, depth). "Place on map": NED / ENU
  metres + an origin (first valid sample of lat / lon / alt signals - the GPS of the track's file
  is guessed - or typed in) -> three derived `frame` signals per track (new `ref: "signals"`, also
  offered in Create signals > Frames) and a map object on an existing or new map / 3D plot.
  Reports: matplotlib 3D axes in PDF / Word / images, an image in HTML (viewer.js skips it).
  Found: `placePlot` treated a map plot with only objects as empty and could overwrite it.
  Tests: `test_xyz_*`, `test_frame_reference_from_signals` + e2e `test_xyz_plot_and_place_on_map`.
- [x] **T17d 3D view without WebGL** - Chrome / Edge 139+ no longer fall back to software WebGL
  (SwiftShader), so old / virtual / remote-desktop machines with a blocked or missing GPU driver
  get no WebGL at all and the 3D view showed only an error. Now it checks first (no CesiumJS
  download then) and shows the objects as tracks in metres east / north / up from the first
  position on the XYZ canvas, with a note. The Map plot never needed WebGL (Canvas 2D, offline
  tiles). e2e `test_globe_without_webgl_falls_back` (WebGL blocked by an init script).
- [x] **T17e `run.py` serves the current UI** - from the source folder, a fingerprint of the UI
  sources (paths + contents) is compared with the one stored in `frontend/.local-dist` (git
  ignores it); when they differ and `frontend/dist` is older than the sources (its index.html
  is not newer than every UI source file - a hand / CI `npm run build` is - and by git:
  uncommitted UI changes, or a UI commit after the last `frontend/dist` commit) it runs
  `npm ci` (only when needed) and `npm run build -- --outDir .local-dist` once and sets
  `SV_DIST`. Packaged app, an explicit `SV_DIST`, `--no-build` / `SV_NO_BUILD`: untouched; no npm:
  a message and the last build. Tests: `backend/tests/test_launcher.py`.
- [x] **T17f Frames as one nested group + preview** - the three axes of a conversion are
  created by `frames.ts` `createFrameGroup` (also used by "Place on map") as `<group>.<axis>`
  with `params.group` (default `<to>_<Pos|Vec>_<from>`, numbered `_2`… when taken, all or
  nothing). `signalGroups.groupDerived` nests them in the file list and the Create signals list;
  old sessions have no group and stay flat. Added to the plot with `actions.addSignals` (one
  undo step); group menu: all to the active plot / `addSignalsToNewPlots`. Preview: the store's
  `preview` holds several lines (`lines[]`, told apart by `PREVIEW_DASH`) in a time plot (the
  active one, else the tab's first), or with `separate` `PreviewPlots` shows a plot per line under
  the grid: TimeChart with `previewOnly` and index -1, not in `ws` (no undo, not saved). TimeChart
  also draws a preview in an empty plot. "Add the result to": active plot / a new plot each
  (`actions.addSignalsToNewPlots`) / none. Touches TimeChart (preview series), App (stage),
  DataPanel, AnalysisPanel, PlaceOnMapDialog. Tests: backend
  `test_frame_group_nested_names`; e2e `test_frame_conversion` extended.

## Milestone 3 — 1.3.0: smoother work
- [x] T18 Settings dialog (language, theme, map layer, live defaults); language and theme
  leave the TopBar. Done 2026-10-20 (Q34): theme, text size, time format in Settings; the language
  stays a top-bar button and live choices stay in Live (one place each), all kept in ui_settings.json.
- [x] T19 Zoom mode by modifier keys (Shift = Y, Ctrl = XY); X/Y/XY moves to a menu.
  Done: TimeChart decides each drag's mode on mousedown (Shift y, Ctrl / Cmd xy, else the zoom
  mode) and writes it into `u.cursor.drag` (uPlot reads x / y / uni live); `gestRef` feeds
  `setSelect`. Pan moved from Shift + drag to **Alt + drag** (middle button still pans); wheel:
  Shift = values, Ctrl = both, Alt = time. StageBar: one zoom button (magnifier + mode) opening a
  menu with X / Y / XY and the keys. Help lists Shift / Ctrl + drag.
- [x] T20 One layout button (grid picker) instead of seven icons; split a plot by dragging a
  signal to its edge.
  Done: one `.layout-btn` (icon + "r × c"); `GridPicker` got the 7 common layouts on top (same
  aria-labels "Layout r × c"; e2e helper `set_layout`). Edge drop: PlotView `edgeOf` (end band
  min(48 px, 15 %), bottom band min(40 px, 15 %), RTL-aware) -> `actions.splitPlot` (new plot
  after it, grid +1 column / row when full, sizes reset; a chip is moved, Ctrl / Alt copies).
- [x] **F06 Middle click on a tab did not close it on Windows** (owner report): the tab strip
  scrolls, so a middle press started the browser's autoscroll and no `auxclick` followed. Now
  mousedown(button 1) prevents autoscroll and mouseup closes. e2e
  `test_middle_click_closes_tab_and_clear_selection_bar`.
- [x] **F07 List checkboxes nobody understood** (owner report): every row got a checkbox as soon
  as one typed in the search box. Now they show only while there is a selection; the search bar
  (`.pick-bar`, "N results · select all") is the way to select results. The selection bar:
  "N signals selected", "Plot them" (`actions.addSignals`, one undo step, was one per signal),
  "Change them…", "New signals from them…", and the Ctrl / Shift hint.
- [x] T21 Clearer names: Analysis → "Create signals", Compare → "Compare runs" (rail, panel
  titles, command palette; he: "יצירת סיגנלים" / "השוואת ריצות"). e2e selectors updated; the
  panel's button is now found by role, since "text=Create signal" also matched the new title.
- [x] T21b Signal context menus: one "Create signal ▸" entry instead of repeated operations.
  Done: menus get submenus (`MenuItem.items`; `ContextMenu` opens one on hover, click or the arrow
  toward it - ArrowLeft in Hebrew; beside its item, the other side / higher when out of room). One
  builder, `createSignalMenu.ts` `createSignalItem(sig, plotId?)`, used by the file list's and the legend's
  menus (each had its own Derivative / Integral code): Derivative, Integral, "Other operations…" -> the
  panel through its existing `analysisSeed`. e2e S06 updated, new
  `test_create_signal_submenu_from_the_file_list`; en + he checked by screenshot.
- [x] T22 Signal list: unit, sample rate and a sparkline per signal.
  Done: `Store.describe` adds `n` and `rate` per signal (`_rate_of`: length and the two ends of the
  signal's own time vector - O(1), also for wide files). `POST /api/sparks {signals, points}` ->
  min / max of equal slices (`store.spark`, spikes and NaN gaps kept), at most 200 per call.
  `sparks.ts` `useSpark`: rows on screen queue, one batched request after 60 ms, cache per signal
  + version (samples, change). Row: name without the unit (`unitOf`), unit badge, rate (container
  query: from 300 px panel width) and a 40x14 band; text signals get no picture. Measured: a
  352-signal list scrolls at 60 fps (p95 16.8 ms/frame). Tests: `test_signal_list_info.py`; e2e
  `test_signal_list_unit_rate_and_picture` (and only the visible rows ask).
- [x] T23 Notes over a time range (shaded span), listed in reports. Done 2026-10-20 (Q31): two cursors + N.
- [x] T24 Favourite folders and quick open (Ctrl+P, fuzzy over recent folders). Done 2026-10-19 with the extension below.
- [x] T25 Sim-vs-flight error signal with RMS per segment. Done 2026-10-20 (Q32): Create signals > Two signals, /api/error-segments.
- [x] T26 Parameter diff between two logs. *Re-assessed: already there* - the Log panel's
  Parameters tab has a "differences from another file" filter.
- [x] T27 Formats: MCAP (ROS 2), HDF5 (generic).
  Done 2026-10-18: `svcore/mcap_loader.py` (mcap + mcap-ros2-support, MIT, Foxglove, pure Python;
  lz4 / zstandard for compressed chunks): read record by record with `StreamReader` (the
  library's message iterator reads and SORTS everything first, so a damaged end lost the whole
  file - found by the cut-off test); decoders per channel, bulk types skipped BEFORE decoding;
  `_flatten` (ROS time -> seconds, text -> state labels, arrays <= 16, blobs listed); log_time from
  the first message. `svcore/hdf5_loader.py` (h5py): own walk object by object (h5py's visititems
  raises RuntimeError on the first damaged object - found by the damaged-files test, 48 cases now
  in it); main time = the root group's, else the one fitting the most signals (not the longest - the
  first version left a 10 Hz table without time next to a 100 Hz sensor). `check_file`: HDF5 and
  MCAP signatures (HDF5 was taken for ".mat with the wrong extension"). Live mode: read again when
  the file has settled. UI: DATA_EXTS, ROS 2 / HDF5 badges, report notes. Tests:
  `test_mcap_hdf5.py` (9), the damaged-files test. New dependencies: mcap, mcap-ros2-support,
  lz4, zstandard (requirements.txt says why).
- [x] T29 Smart start: offer a fitting template when a file opens (built-in ArduPilot / PX4
  ones) and a short health summary with jump-to-time links. Spec: TASKS.md Q4.
  Done: `smartStart.ts` `offerStart` (from `openPaths`, only when the workspace had nothing
  plotted and no MAVLink link is recording): the backend fits (`/api/templates/fit`), ranked by
  `rankTemplates` (now shared with the library's first selection), suggested only at fit >= 0.5;
  for bin / tlog / ulg with a log, the health check's errors then warnings, at most 3. Store
  `startCard` (UI only). `StartCard.tsx` floats bottom-left over the plot area (no room taken
  from the plots); "Open it" = `api.bindTemplate` + `applyTemplate`, "Other templates…" opens the
  library on it. `HealthRow.tsx` extracted from the Log panel and shared. Built-in templates were
  already there (ArduPilot, MAVLink, PX4) - none added. Tests: e2e `test_smart_start_card`;
  all e2e files run (see TASKS.md log).
- [x] **F04 Opening in a folder with remembered import settings** (found by T29's e2e test, when
  it ran after the import-options test): `open_with_prefs` read `auto.run.load_report`, which only
  the CSV loader sets - a .bin / .tlog / .mat there opened and was ALSO reported as an error, so
  nothing after the open (toasts, the start card) ran. Now `LoadedRun.load_report` (all formats).
  Test: `test_open_remembered.py` (fails without the fix).
- [x] **F05 Template "Open" before the files were bound** (T11b made binding a server call):
  "Open" is disabled until the binding for that template and those files has arrived. Found by
  `test_object_templates.py` in the full e2e run.
- [x] T30 Frames: suggest the conversion and its signals from the names. Spec: TASKS.md Q10.
  Done: `frames.ts` `suggestFrames(run)`: LLA -> NED from `guessRoles` (the map's lat / lon /
  alt guess); NED velocity (VN/VE/VD, VelN.., vel_n.., x/y/z velocity of LOCAL_POSITION_NED /
  vehicle_local_position) -> body and body acceleration (AccX.., xacc.., acc_x..) -> NED, both
  with the attitude from `guessRoles` (Euler, else quaternion; unit from "[deg]" / "[rad]", MAVLink
  ATTITUDE = rad). Frames tab: the first suggestion fills the fields when they are empty, chips
  switch; without suggestions the old start (the active plot's signals) stays. e2e
  `test_frames_suggested_from_names`.
- [x] T31 User Python operations from a local folder (decided: only a folder the user chooses).
  Done 2026-10-18 - backend: see TASKS.md Q11 (worker process, timeout / crash recovery, op "py").
  UI: `PyOpsSection.tsx` in Create signals (kind "Python"): the operations with their description,
  parameters typed by their defaults (number / text / checkbox), source pickers by `inputs`
  (1: Signal, 2: A and B, more: the multi picker), the folder (path as LTR inside RTL), Reload,
  Open folder, Make an example, Change folder / Default folder, the files that did not load.
  Tests: backend `test_pyops.py` (10), e2e `test_pyops.py`. Checked in Hebrew by screenshot
  (fixed: the description and errors are LTR text, a SyntaxError named its line twice).
  Spec: TASKS.md Q11.
- [x] T28 `worldCountries.ts` → JSON loaded with the map. *Re-assessed: already done* -
  GeoChart loads it with `import()` into its own chunk (not in the main bundle).

## Milestone 4 — 1.4.0: trust, robustness, reach
1.4.0 (2026-10-18) shipped T32-T36, T38, F08, F09; the open items here continue toward 1.5.0.
- [x] **F08 CI warned "Node.js 20 is deprecated"** (owner, manual build 2026-10-18):
  `upload-artifact@v4` -> `@v6`, `download-artifact@v4` -> `@v7` - the first majors on Node 24
  (checked each tag's action.yml; v5 / v6 of download-artifact are still Node 20). The inputs used
  (name, path, if-no-files-found, compression-level; path, merge-multiple) exist unchanged; the v5
  change (single artifact by id) does not apply to a merge-multiple download.
Spec and order: TASKS.md "Review 2026-10-17" (Q12–Q24).
- [x] T32 Licence file (MIT) + README section. Spec: TASKS.md Q12.
  Done: `LICENSE` (MIT, David Alpert); README badge + "License" section with the bundled parts'
  licences (uPlot, OFL fonts, Cesium, map data); installer licence page (`LicenseFile`);
  `LICENSE` in the PyInstaller build and the portable zip.
- [x] T33 Loaders survive damaged files (fuzz tests). Spec: TASKS.md Q13.
  Done: `tests/test_damaged_files.py` - 126 damaged copies (truncate / bit flips / zero block /
  junk / duplicated block, fixed seeds) of CSV, .mat v5, .mat v7.3, .bin, .tlog, .ulg: each opens
  or raises LoadError, within 10 s. Found and fixed: (1) CSV - an invalid UTF-8 byte that also
  breaks a row made Arrow's bad-row handler fail, then pandas failed on the same byte: 42 of 150
  damaged CSVs did not open at all. `_parse_pyarrow` now repairs ONLY a part that fails
  (`_repair_text_bytes`: drop NULs, invalid bytes -> U+FFFD) and reads it again; pandas gets
  `encoding_errors="replace"`; report `damagedText`. (2) `check_file` refused a CSV with a zero
  block in its first 4 KB as binary - now `_text_with_zero_block` (printable without the zeros).
  (3) .mat v5 cut off: `_read_v5_until_damage` keeps the complete variables; report `cutOff`; cut
  before the first one -> `badMat` saying so. Flight logs (.bin / .tlog / .ulg): no failure found.
- [x] T34 Review the broad `except Exception` handlers. Spec: TASKS.md Q14.
  Done: found that `ops.apply_filter` was a moving average and returned the RAW data on any
  failure (and for any type but low/high-pass) -> real zero-phase Butterworth (`sosfiltfilt`,
  median sample interval, NaN bridged and restored, short-signal padding) raising `FilterError`,
  turned into `OpError` / `FormulaError` (`tests/test_filters.py`, 15). ~500 dead lines removed
  from `ops.py` (Dash-era `apply_unary/binary/multi`, `align_two_signals`, `get_xy_plot_data`,
  `compute_psd`, `create_filtered_signal`). Every other silent handler narrowed to the expected
  errors (decimate, is_discrete, describe_derived, sparks, autosave, prefs, delimiter, drives) or
  kept broad AND logged with a comment why (live append fallback, restore, sync methods, bidi,
  templates folder, MAVLink close / heartbeat, PX4 defaults, live Arrow fallback). One logger
  tree, `signalviewer.*` - T38 attaches the file handler to it.
- [x] T35 Split `backend/app/main.py` into routers. Spec: TASKS.md Q15.
  Done: `app/main.py` 2,130 -> ~170 lines (app, local-only guard, JSON response, includes, static
  UI). `app/common.py` (paths, `b64`, `fail`, `open_with_prefs`, `_load_error`, log names) and
  `app/routes/`: files, live, data, analysis, compare, export, maps, jobs, system, templates, fs,
  session - one `APIRouter` each. Moved by an AST script (functions with their decorators and
  comments, cross-module imports computed; graph acyclic). Checks: OpenAPI (paths, methods,
  models) identical before / after; all 80 routes and the 14 pairs that can match the same request
  in the same order; the UI catch-all last. Found by the tests: `EXAMPLES` was built from
  `__file__`, now one folder deeper - fixed (the bundled app sets SV_EXAMPLES, source runs lost
  the examples). Guard: `tests/test_routes_layout.py`. `app.main` still exports `app`,
  `WATCHDOG`, `idle_too_long`, `_hostname` (run.py, tests).
- [x] T36 mypy for the backend in CI. Spec: TASKS.md Q16.
  Done: `[tool.mypy]` in pyproject.toml, a CI step (Linux), `mypy` in requirements-dev, the check
  in CLAUDE.md. 104 findings -> 0 with a baseline. Real bugs it found (tests in
  `test_prefs_damaged.py`, 9 - all fail on the old code): a settings file holding `null` / a list
  crashed remembering import settings (`prefs._read` now refuses the wrong shape); a template file
  of non-objects gave a server error (now "does not hold Signal Viewer templates"). Also: `Run`
  declares `load_report`, `_flightlog`, `_dataflash`, `_tlog` (were set from outside);
  `fail() -> NoReturn`; Pillow `Image.Resampling.LANCZOS`; local annotations for mixed dicts.
  Baseline: 12 modules x the error codes they have today (22 pairs) - a new kind of finding there,
  or any finding elsewhere, fails (checked with deliberate errors in both).
- [x] T36b Shrink the mypy baseline (pyproject.toml overrides): mostly `Signal.time` Optional
  Done 2026-10-18: the baseline is GONE (12 module overrides, 39 hidden findings -> 0). None was
  a real bug - each was a value the code knows is set where mypy cannot follow; narrowed with an
  `is None` branch, a type, or an assert for an invariant (frames: R_nb / R_ne exist when body / ECEF is
  converted). Also clearer: `fft_display` returns Optional peak (it always could; callers handled it),
  `_refresh_derived` returns (t, y), `transitions` no longer reuses `lo` as int then float,
  `_main_boot_arrays` returns None before any frame. backend 642, mypy clean with no overrides, e2e
  subset (frames, FFT, derived, templates, logs) 15.
  narrowed where mypy cannot follow (bin / ulog / tlog loaders), `analysis.py` frame maths.
- [x] T37 CSV first open meets the 20M-row target. Spec: TASKS.md Q18. **CLOSED 2026-11-30 (completion round): measured - docs/benchmark_20M_rows.md: 20 M rows, 1675 MB, first open 12.16 s against 11.5 s (one CPU, building the cache), from the cache 0.06 s, memory 1.03x, redraw 11 ms. The first open is bound by the disk and one pass of parsing; the cache makes every later open instant. Not worth a second parser for 0.7 s; the owner: nothing.**
- [x] T38 Local crash report. Spec: TASKS.md Q19.
  Done: `app/crashlog.py` - rotating `~/.signalviewer/logs/signalviewer.log` (1 MB x 4,
  `SV_LOG_DIR` overrides; tests use a temp folder) on the `signalviewer.*` logger tree (T34), a
  console copy of warnings, `sys.excepthook` / `threading.excepthook`; failed background jobs log
  their traceback; an unexpected error in a request answers 500 with a readable message (was "Internal
  Server Error") and is logged with the traceback. UI: `errorReport.ts` (window errors, unhandled
  promises, PlotBoundary) -> `/api/client-error` (20 per session in the UI, 50 per run in the
  backend). Help: "Copy error details" -> `/api/diagnostics` (version, packaged / source, OS,
  Python, the last ~48 KB of the log - covers the session that crashed). `app/version.py` (a test
  keeps it equal to build.bat). Tests: `test_crashlog.py` (7), e2e `test_error_details.py`.
- [x] T39 Python API: push arrays into the open app. Spec: TASKS.md Q20.
  Done 2026-10-18: client `backend/signalviewer/push_client.py` (one file, numpy only;
  `show(t, {name: y})`, `show(t, y)`, `show(df)`, `show(None, ...)` = sample numbers; checks
  lengths before sending; "not running" when push.json is missing). Server `app/push.py` +
  `routes/push.py`: POST `/api/push?name&replace&plot` with header `X-SV-Token` (hmac compare;
  token from `secrets`, new each start), body .npz read with `allow_pickle=False`; time sorted
  if needed; `store.add_pushed` - the same name keeps its run id (plots, derived signals follow by
  version). `run.py` writes `~/.signalviewer/push.json` {url, token, pid} 0600 after the server
  starts and removes it at exit only if it is still its own. Events `/api/push/events?since`
  with their age: the UI asks every second, refreshes runs + `dataVersion`, puts a NEW run in the
  active plot (up to 8 signals) with a toast; on its first ask only events < 10 s old count (so
  data sent while the page loaded is shown, and a page reload does not plot old pushes again -
  the first design skipped them all, found by the e2e test). Pushed runs: F5 skips them, live
  mode ignores them, reload says "send it again". "Save the Python client..." copies the file
  (bundled as data in the PyInstaller build: modules are archived there). Tests: backend
  `test_push.py` (8, the real client against the app on a real port), e2e `test_push.py`.
- [x] T40 Parquet, MF4, CAN + DBC. Spec: TASKS.md Q21. (2026-11-18: Parquet and CAN + DBC done; MF4 open.) **CLOSED 2026-11-30: Parquet and CAN + DBC done; MF4 not built - it needs asammdf (LGPL-3.0, with its dependencies tens of MB in the package) for one format that every MF4 tool (CANape, asammdf's own GUI, MDF4 viewers) exports to CSV / Parquet / MAT, which open here. The owner: if a user needs MF4 directly, `pip install asammdf` and a 40-line loader in svcore beside parquet_loader.py.**
  Parquet done 2026-10-18: `svcore/parquet_loader.py` (pyarrow): time = the chosen column, else the
  pandas index (from the file's pandas metadata), else a time-named column, else the first
  timestamp column; date-times -> seconds from the first; dictionary / text -> states (<= 1000
  values); lists / structs listed as left out; sorted by time; signature PAR1. Tests:
  `test_parquet.py` (5), 24 damaged copies in the damaged-files test.
  CAN + DBC and MF4: WAITING FOR THE OWNER - licences (2026-10-18): cantools is MIT but requires
  python-can (LGPL-3.0-only); asammdf (MF4) is LGPLv3+ with heavy dependencies. Options: (A) use
  them, bundled with LGPL compliance (licence texts, source, replaceable); (B) our own DBC decoder +
  candump / ASC readers (MIT; cantools only in tests as a reference) and MF4 only when the user
  installs asammdf; (C) both optional (pip install), nothing LGPL in the installer.
  -> 2026-10-18: the owner POSTPONED CAN / MF4.
- [x] T41 Fleet view (index of many logs). Spec: TASKS.md Q22. Backend: see TASKS Q22.
  UI done 2026-10-18: `FleetPanel.tsx` (rail "Fleet", lazy; also in the command palette): folders
  (Add -> built-in folder picker -> a job via `followJob`, the jobs bar shows it; Update all;
  remove), search (text, level, finding by the health titles, a number above / below), the list
  (date - * when from the file -, name, error / warning badges, the number), a row opens to vehicle,
  firmware, duration, modes and the findings in the Log panel's own words with **Open here**
  (opens or reuses the file, cursor at the finding, Log panel). Trend: a small SVG of the chosen
  number by date, the limit dashed, points over it red, click -> open. `files.ts` `followJob`
  (runJob's loop for jobs other endpoints start). e2e `test_fleet.py`. Hebrew checked by
  screenshot (fixed: the intro's extension list in RTL, "1 flight" wording).
- [x] T42 Split `store.ts` into slices. Spec: TASKS.md Q23.
  Done: `store.ts` -> `frontend/src/store/` (model, types, slices/{workspace,data,view,live,ui},
  state, selectors, inspector, actions/{plots,layout,view,notes}); `store.ts` re-exports it (no importer
  changed). Mechanical: cut by line ranges with a script; every action line identical, all old exports
  kept; comment fixes only (geoBase / compareTable carried other fields' comments). CLAUDE.md points
  to the new layout. tsc, build, whole e2e suite (158) green. Found on the way: F12.
- [x] T43 Release & reach (signing, docs site, public benchmark). Spec: TASKS.md Q24. (2026-11-18: the docs site is **CLOSED 2026-11-30: the docs site done; the public benchmark is docs/performance.md and the benchmark pages (5 M / 20 M rows, 5000 columns, the browser); code signing needs the owner's own certificate - the owner: buy a code-signing certificate (or Azure Trusted Signing) and add `signtool sign` to build.yml's Windows job; nothing else waits on it.**
  done; code signing and a public benchmark are open.)

## Milestone 5 — 1.6.0: examples, fixes, cleaner code (released 2026-10-18)
v1.5.0 was tagged 2026-10-18 on T41 (T15, T27, T31, T39, T40 Parquet, T41) without the release
patch; 1.6.0 releases properly. Order and specs: TASKS.md "Plan 2026-10-18". In 1.6.0: F10, T44,
T45, F11, T42, F12, T36b, T21b (above / below).

## Milestone 6 — 1.7.0: usability
The open T24, T23, T25, T14c, T18 above (TASKS.md Q30-Q34; moved from 1.6.0 by the owner).
- [x] **F10 Examples missing from the Windows portable package**. Spec: TASKS.md Q25.
  Done: `make_windows_portable.py` copies `examples/` to `app/examples` (where `routes/fs.py`
  looks from source) and checks every file is in the package. Test
  `test_every_example_ships_in_every_package`: the files of `EXAMPLE_SETS` exist and both packagings
  (portable script, PyInstaller spec) ship `examples/` - fails without the fix. Not run here: the
  portable build itself (python.org is not reachable from this sandbox) - the owner's next build shows it.
- [x] **T44 Example: two flights of the same mission**. Spec: TASKS.md Q26.
  Done: `tools/make_demo_data.py` `uav_flight(..., wind=...)` - with wind=None the original
  `uav_flight.csv` is byte-identical (tests and README media use it); `uav_flight_windy.csv`: 9 m/s toward
  the east, per-leg drift smoothed and faded in after the climb (an earlier version took the drift
  from the track at hover speed - roll / yaw spikes at take-off), crab angle, gusts on roll, heading
  held while slow, drain 2.6 V, take-off 12 s later. `EXAMPLE_SETS` "twoFlights"; a set is offered only
  when ALL its files exist (a half set would be wrong). UI: `ExampleId` in api.ts, a label map in
  App.tsx (tsc enforces a label per id), en + he. Tests: backend
  `test_two_flights_example_is_ready_to_compare`, e2e `test_open_the_two_flights_example`; Hebrew line
  checked by screenshot (fits one line).
- [x] **T45 Example: an ArduPilot .bin flight**. Spec: TASKS.md Q27.
  Done: `tools/make_example_bin.py` (called by `make_demo_data.py`; deterministic, 1.0 MB, 246 s):
  a point-mass quad model at 25 Hz - tilt from acceleration + drag in a 3 m/s westerly, the attitude
  following the desired with lag, quad-X motor mix, current from throttle, 4S battery; FMTU as the
  firmware writes it (that is how F11 was found). Ein Gev, 2026-09-14 06:30 UTC by GPS time. Modes
  STABILIZE / ALT_HOLD / LOITER / AUTO (5 waypoints, "Reached command #n") / RTL / LAND, EV
  ARMED / LAND_COMPLETE / DISARMED. Planted: vibration 137-143 s mid-leg (an earlier version put it
  in a turn), clipping, "Vibration compensation ON/OFF"; everything else healthy. Fixed on the way:
  yaw flicker at 0/360 (now parked at 35 deg), take-off pitch -25 deg (drag / accel limit). Guards
  in the generator: the mission ends before RTL, it lands before the log ends. `EXAMPLE_SETS`
  "ardupilot"; welcome title / hint and the empty-list hint name every format (were "CSV or MAT";
  the Hebrew hint without the extension list - bidi). Tests: backend
  `test_ardupilot_example_health_and_modes`, fleet `test_flight_date_of_the_ardupilot_example`, e2e
  `test_open_the_ardupilot_example` (smart-start card, template + warning). Checked by screenshot:
  the card, the Full review template, en + he welcome.
- [x] **F12 The Undo of "Delete all derived" could wipe later changes** (found while splitting
  store.ts - it was the only direct write of the workspace that was not deliberate): the toast kept its
  Undo after other changes and wrote the old workspace back directly (no undo step). Done: the toast is
  `undoesWs` (goes with the next workspace change, like the other Undo toasts) and the restore is a
  `commit`. e2e `test_delete_all_derived_undo_never_overwrites_later_changes` (fails without the fix;
  the change and the check in one call - toasts also leave by themselves after 4 s).
- [x] **F11 Fleet gave modern ArduPilot logs the FILE's date** (found by T45's example, written like
  real firmware): `flight_date` read only `GPS.GWk` / `GPS.GMS` in ms, but an instanced GPS with FMTU
  arrives as `GPS[0].GWk` / `GPS[0].GMS [s]` - the loader applies GMS's 1e-3 multiplier. The old test
  built the names by hand. Done: `_ap_field` finds a field under any instance / unit suffix (first
  instance), GMS scaled by its unit. Test: `test_flight_date_from_gps_time` (+ the real naming, a
  second receiver) and, with T45, the example's date. At the release (Q35): an index already holding
  such logs would keep the file date (a scan skips unchanged files) - `fleet.INDEX_VERSION` 2 in
  `PRAGMA user_version`; an older index marks its file-dated .bin rows stale, read again once. Test
  `test_an_index_from_before_f11_reads_its_bin_logs_again`.

## Milestone 7 — 1.6.1: polish (review 2026-10-18) — prepared 2026-10-19
Found by the review after 1.6.0 (TASKS.md "Review 2026-10-18"). Order there.
- [x] **F13 Templates without colours draw every signal in one colour**. Spec: TASKS.md Q36.
  Done: `colorAllocator(ws)` in `store/selectors.ts` (nextColor uses it) counts the colours it gives out, so a template's plots built before they are in the workspace get different colours; `applyTemplate` uses one allocator for signals and map objects. A plot holding the same signal from several files colours by FILE (its order among the open files), so a run keeps its colour in every plot of Compare open files. e2e `test_compare_open_files_gives_each_file_its_colour`.
- [x] **F14 First run: "templates folder is not available"**. Spec: TASKS.md Q37.
  Done: `prefs.template_folder_info()` makes the DEFAULT folder when it is missing (a first run had none until the first save); a folder the user chose is never created there, so a missing network / USB folder is still reported. Test `test_first_run_default_folder_is_available` (fails without the fix). The e2e of a fresh profile (Q51) will cover the screen.
- [x] **F15 Backend tests write to the real ~/.signalviewer; one app folder (SV_HOME)**. Spec: TASKS.md Q38.
  Done: the app folder is defined once (`prefs.APP_DIR`; common, store's uploads, tiles take it from there - store and tiles had their own `expanduser`). `tests/conftest.py` points HOME / USERPROFILE (and SV_CACHE_DIR) at a temporary folder before the app is imported, as the e2e servers already did. Test `test_app_folder.py`: no app path under the real home, every module under the one folder. Checked: a whole backend run with no ~/.signalviewer leaves none behind.
- [x] **F16 Compare runs: angles without 0/360 wrapping**. Spec: TASKS.md Q39.
  Done: `svcore/compare.py`: `angle_period(name, values)` - unit deg / rad (not deg/s, degC) AND named like a direction (yaw, heading, hdg, course, cog, bearing, azimuth, psi, track, direction) or sweeping 3/4 of a turn; for an angle the series are unwrapped before resampling (no 359 -> 1 step through 180), differences wrapped to ±half a turn, the mean baseline is the circular mean, range / correlation on the unwrapped shape, the result carries `angle`. The example's yaw: RMS 75.8 -> 21.8, max 315 -> 68.4. Tests `test_compare_angles.py` (detection, across north, circular mean, the example, other signals unchanged).
- [x] **F17 Plot options menu does not close (Esc / click outside)**. Spec: TASKS.md Q40.
  Done: `PlotView.tsx`: the ⋯ menu closes on Esc (focus back to ⋯), a mouse-down anywhere outside it, the window losing focus; the close-on-mouse-leave is gone; the first item takes the focus. It was the only hand-made menu left (`grep 'className="menu"'`). e2e `test_plot_menu_closes_like_every_menu`.
- [x] **F18 File dialog keyboard focus (Esc, Tab)**. Spec: TASKS.md Q41.
  Done: one watcher for every modal dialog, `ModalFocus` in `Overlays.tsx` (mounted once in App): a new `.scrim > .dialog` (MutationObserver) takes the focus unless a field inside already has it, Tab / Shift+Tab cycle inside the top dialog (a picker over another dialog is the top), on close the focus returns where it was. Probed: file dialog, templates, help, the confirmation dialogs (Templates and Clear everything had the same problem). The StageBar popovers (layout, zoom) close on Esc wherever the focus is. e2e `test_dialogs_take_the_keyboard`.
- [x] **F19 An open file opens again silently**. Spec: TASKS.md Q42.
  Done: `openPaths` (files.ts) splits the paths: a file already open (same path, case-insensitive, not a dragged-in copy) is read again from the disk (`api.reload`) and one toast says so with *Open another copy* (`openPaths(..., { copy: true })`); the rest open as before. Covers the dialog, recent files, Ctrl+P later and examples. en + he. e2e `test_opening_an_open_file_reads_it_again`.
- [x] **F20 Several files at once: one-file suggestion, a toast per file**. Spec: TASKS.md Q43.
  Done: `openPaths` passes the number of files opened to `offerStart`; with 2+ the card offers the built-in Compare open files (`generator: compare`) - header "Opened: N files", line "the same signals of every file, side by side"; one file: as before. The reading notes are grouped: one toast per distinct note, naming the files (or "N files"); `textColsRead` says "text read as states: DriveMode" (no more "1 text columns"). en + he. e2e `test_several_files_at_once_suggest_compare`.
- [x] **F21 File dialog: Shift range, Ctrl+A, last folder per purpose**. Spec: TASKS.md Q44.
  Done: `FileBrowser.tsx`: Shift+click = the range from the last clicked file in the order shown, Ctrl+click toggles one, Ctrl+A = every file shown (after the filter); the last folder is kept per use (`sv3.lastDir` for data - unchanged, `sv3.lastDir:<mode>:<exts>` for each picker); a use with no folder yet starts in the folder of the last opened file, then the data folder, then the newest recent file's folder, then home. e2e `test_file_dialog_range_select_and_own_folders`.
- [x] **F22 Many tabs: the hidden tabs cannot be reached** (owner). Spec: TASKS.md Q52.
  Done: `TopBar.tsx`: the strip in `.tabs-wrap` with "+" and an "All tabs (n)" button (`.tabs-all`, shown when the tabs overflow - ResizeObserver) that lists every tab (✓ the active); the active tab `scrollIntoView` on every switch; wheel over the strip scrolls it (RTL sign); `actions.cycleTab` on Ctrl+PageUp / PageDown and Ctrl+Tab (App.tsx; Help row); palette "Go to tab: …" per tab; CSS: the strip shrinks, the right-side controls do not, the search box keeps 150 px; ContextMenu: a menu of more than 14 items without submenus scrolls (`.menu.ctx.long`). en + he; checked in Hebrew by screenshot. e2e `test_every_tab_is_reachable_with_many_tabs`.

## Milestone 6b — 1.7.0 additions from the review — in 1.7.0 (prepared 2026-10-19): all but T49 part 2; T50 mostly
- [x] T24 extended: places in the file dialog (recent folders, favourites, open files' folders). Spec: TASKS.md Q30+.
  Done 2026-10-19: `routes/fs.py` `GET /api/fs/places` (folders of the open files, favourites,
  recent folders from recent.json - `prefs.recent_folders`, home / desktop / documents / downloads
  incl. OneDrive and Hebrew folder names, drives from the OS bitmask / `/Volumes` `/media` `/mnt`)
  and `PUT /api/fs/favourites` (the whole ordered list, `settings.json` `favouriteFolders`, max 30);
  `/api/fs/list` also returns `hidden` (files of other types). `FileBrowser.tsx`: a places column
  (hidden under 720 px; a recent folder already listed as open / favourite is not repeated), ★ in
  the path bar pins / unpins the folder shown, × unpins, drag reorders; an empty folder says so and
  how many other files it holds. Ctrl+P = quick open in the palette (`paletteMode: "open"`):
  favourites, recent files, recent folders; a folder opens the dialog there (`browserStart`).
  Tests: `test_places.py`; e2e `test_file_dialog_places`, `test_file_dialog_recent_folders_and_empty_folder`, `test_quick_open`.
- [x] T46 File identity: colour + short tag per file, colour by file. Spec: TASKS.md Q45.
  Done 2026-10-19: `store.py` `Store.mark / set_mark` (tag A.., colour from FILE_COLORS, by id),
  in `describe`, `PATCH /api/runs/{id}` (tag, color), saved / restored with sessions; UI: tag in the
  file colour on the file header (click: colour picker; File options > Short tag…), on legend
  chips instead of the file name (tooltip: name + path), in the Inspector and the signal pickers;
  same-name signals from several files in a plot are coloured by file (`colorByFile`, shades),
  Plot ⋯ > Colour by file; Compare runs / Compare open files use the file colour. Left for later:
  map / 3D track colours and the report legend. **Closed 2026-11-30: not built - a track takes its object's colour
  (or a signal's, UR2) and its name, which already tells two files' objects apart; the report's plots draw the lines
  as the app does.**
- [x] T47 Second value axis for different units. Spec: TASKS.md Q46.
  Done 2026-10-19: `PlotSignal.axis` "right"; TimeChart scale `y2` with its own unit label, cursor
  values and limits on it; chip menu to move a signal between the axes, a toast offering it when a
  signal in other units is added; reports: HTML (viewer.js), PDF / Word / images (matplotlib twinx).
  The value zoom, pan, limits and linked value axes stay on the left axis.
- [x] T48 First impression: examples open ready, one-click template chips. Spec: TASKS.md Q47.
  Done 2026-10-19: examples apply their suggested view (Undo to the empty plot), the start card
  keeps the findings after a view opens; chips open at once when every slot has a clear file
  (`openTemplateNow`), else the library; right-click a chip for the library.
- [x] T49 Duplicate and unclear controls (13 items). Spec: TASKS.md Q48. Done 2026-11-13 (item 10: the cursor buttons by the zoom, round 2026-11-13 L7).
- [x] T50 Small windows and crowded headers. Spec: TASKS.md Q49. Done 2026-11-13 (the "too many plots" hint, round 2026-11-13 L8).
- [x] T51 Built-in templates in Hebrew. Spec: TASKS.md Q50. Done 2026-10-19: `tx()` / `BUILTIN_HE` in templates.ts.
- [x] T52 e2e "fresh user" with an empty profile. Spec: TASKS.md Q51. Done 2026-10-19: `tests/e2e/test_fresh_user.py`.

## Milestone 8 — 1.8.0: toward wide use (review 2026-10-19). Spec: TASKS.md Q53-Q63
- [x] F23 Statistics cache returns another signal's numbers (Q53). Done 2026-10-19: weak references to the arrays in each cache entry.
- [x] T53 Release assets: installer + zip on GitHub Releases (Q54). Done 2026-10-20: CI green on GitHub.
- [x] T54 Open files from outside: command line, file associations, one instance (Q55). Done 2026-10-19: app/instance.py, "open" push events, installer task "openwith".
- [x] F24 Linked time plots not lined up; spectrogram range (Q56, with T14c). Done 2026-10-19: column gutters (chartUtil `useGutter`).
- [x] F25 Menus clipped by the plot card (Q57, with T49 items 9, 12). Done 2026-10-19: the app's menu; type button; right-click menu.
- [x] F26 Shortcuts dialog describes the wheel wrongly (Q58, with T49 items 2, 13). Done 2026-10-19: File and Help menus.
- [x] F27 Mouse wheel on trackpads / sideways swipe (Q59). Done 2026-10-19: chartUtil wheelZoom.
- [~] T55 User guide and a 3-minute tour (Q60). Guide done 2026-10-19 (docs/GUIDE*.md, Help > User guide); the tour video: owner.
- [~] T56 PyPI package (Q61). Built and checked 2026-10-19 (tools/make_pypi.py, CI jobs); publishing after the owner's one-time PyPI setup.
- [x] F28 One time format (Q34, with T18). Done 2026-10-20: seconds as recorded by default.
- [x] F30 Choices forgotten at every start (localStorage per port). Done 2026-10-20 (Q34): ui_settings.json.
- [x] F29 Small labels, precision, autosave backup (Q63). Done 2026-10-20 (+ the push client without proxy).

## Milestone 9 — 1.9.0: into the test process (review 2026-10-20). Spec: TASKS.md Q65-Q79. Released 2026-10-20.
- [x] F31 Python API / CLI: names without the unit, "did you mean", `sv.show` (Q65). Done 2026-10-20: svcore/naming.py `resolve_signal_name`.
- [x] F32 Packaging consistency (Q66). Done 2026-10-20: make_pypi.py `pypi_readme` (pictures on PyPI), URLs, classifiers; badge 3.9+.
- [x] T57 `signalviewer-cli check`: requirement checks, exit code, JUnit XML (Q67). Done 2026-10-20: app/checks.py, examples/checks.json.
- [x] T58 Golden-run regression from the command line (Q68). Done 2026-10-20: `signalviewer-cli compare`, app/checks.py.
- [x] T59 Lighter pip install with extras (Q69). Done 2026-10-20: svcore/extras.py, 764 -> 346 MB.
- [x] T60 Reader plugins in the user's folder (Q70). Done 2026-10-20: svcore/readers.py, app/userreaders.py.
- [x] T61 Binary ICD decoder from a layout (Q71). Done 2026-10-20: svcore/icd.py, layouts in the readers folder.
- [x] T40b CAN logs (candump, ASC, CSV) with our own .dbc decoder, option B (Q72). Done 2026-10-20: svcore/dbc.py, can_loader.py.
- [x] T43 part: docs site and a shorter README (Q73). Done 2026-10-20: mkdocs.yml, docs/*.md, .github/workflows/docs.yml.

## Milestone 10 — 1.10.0: numbers you can trust (external review 2026-10-21). Prepared 2026-10-21.
- [x] A1 Spectra of signals with gaps / lost samples / NaN on an even time grid (svcore/ops.py `uniform_samples`, `isolated_gaps`); the plot says how many gaps were bridged.
- [x] A2 Low- / high-pass: the cut-off is the -3 dB point of the zero-phase result (`zero_phase_design_cutoff`).
- [x] A3 Mean / RMS / std weighted by time on uneven sampling (`time_weights`), ⏱ in the Inspector; evenly sampled results unchanged.
- [x] A4 Numerical validation: 23 cases (svcore/validation.py), `signalviewer-cli validate`, docs/validation.md (tools/make_validation_doc.py).
- [x] A5 Real-vehicle logs against pymavlink / pyulog (tests/test_real_logs.py, tools/fetch_real_logs.py); fixed: .tlog boots told apart by radio delay.
- [x] A6 `python -m signalviewer.cli` runs.
- [x] B7 Social preview (tools/make_social_preview.py); the GitHub About fields are the owner's (`gh repo edit`).
- [x] B8 README: download line, who it is for, short bullets, "Where it fits" table.
- [x] B9 Docs site on Material for MkDocs: front page, search, light / dark, Hebrew guide right to left (tools/mkdocs_hooks.py).
- [x] B10 docs/features.md as sections with pictures (no item dropped).
- [x] C13 Simulation against flight: examples/sim_vs_flight (tools/make_sim_vs_flight.py), docs/sim-vs-flight.md, `compare --align / --align-on`, `{"as": ...}`; fixed: names matched without the unit in Compare / Align / CLI, xcorr on flat overlaps.

## Milestone 11 — 1.11.0: adoption (review 2026-10-21, after 1.10.0). Spec: TASKS.md Q80-Q84. Prepared 2026-10-21.
- [x] F37 Small fixes (Q80). Done 2026-10-21: `sv.load()` progress to stderr, PyPI Documentation link, README / docs/install.md (desktop extra, shallow clone, unsigned packages).
- [x] T64 CI on every push and pull request (Q81). Done 2026-10-21: .github/workflows/ci.yml, README badge.
- [x] T65 `compare`: a share of samples allowed outside the tolerance (Q82). Done 2026-10-21: `outside_pct`, `--allow-outside`, app/checks.py `_share`.
- [x] T66 Help → Report a problem (Q83). Done 2026-10-21: /api/report-problem, errorReport.ts `reportProblem`.
- [x] T67 Contributor and community files, outreach steps (Q84). Done 2026-10-21: CONTRIBUTING, SECURITY, CITATION.cff, issue / PR templates, docs/dev/OUTREACH.md.

## Milestone 12 — 1.12.0: several signals at once (owner's report 2026-10-22). Spec: TASKS.md Q85-Q87. Prepared 2026-10-22.
- [x] F38 Several signals at once (Q85). Done 2026-10-22: groups close while searching (DataPanel `sClosed`), the selection's right-click menu (file list and legend), x = each target in the change dialog, *Expression in x* in Analysis (`exprx`, opToStep), group checkboxes, `listSelUsed` (the next pick starts a new selection), Esc / *Clear selection*.
- [x] T68 One piece of work for many runs (Q87). Done 2026-10-22: peers.ts (the same signal in another file, derived signals by operation + mapped sources), Link operations (`linkEdits`: transforms.ts, Analysis, *Create signal ▸*), Link plots through peers (derived too), *Add a run with the same work* (sameWork.ts, SameWorkDialog: edits, derived in order, overlay or tab copies).
- [x] F39 Shift ranges that add up, Shift + drag (Q86). Done 2026-10-22: DataPanel `shiftPress` / `rangeTo` (a new press of Shift starts a new range on top of the selection), the range on mousedown (no native drag of the row), hover extends while the button is held, auto-scroll at the edges.

## Sweeps, the owner's spec (2026-11-02) — 1.19.0
The Claude Doc "מפרט Sweeps: מסכי Data ו-Columns" (general, Data, Columns, Goal, Results, Next runs, Split by), with two
requests of 2026-11-03 for Recordings:
- [x] General: side panel 220-320 px, folded below 900 px; sticky name columns; names cut with …; the step's button kept in view; the parallel plots zoom / pan / pick a line.
- [x] Data: tables apart, merge into a new table (concat / join, source column, duplicates, preview), Continue with, export CSV / HTML with the view.
- [x] Columns: roles renamed (Conditions, Identifiers) with tooltips, tool row, numbers row, condition cards (search, +N more, range), new columns (completion, preview, edit), Template as a JSON file with a summary.
- [x] Goal: new columns marked, unused limits said, several rows edited together, the column search.
- [x] Results: Show ▾, the re-run list in Next runs, Charts (add / duplicate / remove / export / In report), Next runs' split (equal / proportional / manual).
- [x] Split by: All together / one value, best set per value, a group of each value, re-runs with their value, the report.
- [x] Recordings: derivative / integral of a signal's real updates (its rate, or a 0/1 flag); images for a report (2× PNG) and as an interactive page (HTML).
- [x] Left: the report's charts reordered in the Report tab; a suggestion moved to the re-run list in one click; open questions - Next runs vs the re-run list, Goal limits vs Must meet. **CLOSED 2026-11-30: superseded - the Sweeps report is written in the one Report editor now (RE1 / RE2: parts and plots placed in the text by moving their lines, Alt+up / Alt+down), a suggestion goes to the re-run list from Next runs; the two open questions were answered by SF1 / CC19 (Next runs holds the re-run list; Goal limits are the Must meet).**

## Sweeps redesign (owner, 2026-11-01) — 1.18.0: a clean, simple area - not more and more
The owner opened Sweeps after Milestone 23 and found it a mess. Redone, and the old things taken out:
- [x] Four steps, no areas: **Data** (load, merge, the table as CSV and as lines), **Columns** (parameter /
  output / scenario / run id / recording / not used - the old "clean columns" step is "not used"; constant
  columns marked in one click; new columns), **Goal** (one table: at least / at most on any column - a filter
  on it, an output in every scenario - and what to optimize; the rest under "More options"), **Results**
  (Parameter sets, All runs - both as lines with Keep / Exclude / undo / redo / export CSV -, Charts, Next
  runs, Report).
- [x] Taken out of the UI (owner: "remove the old things, only a clean new design"): Explore / Decide and its
  ranking methods (MF10), Which parameter matters (MF05), Model (MF04), the Map and Points tabs (still chart
  kinds in Charts), Data health, the Run area (MF06 / MF11 run step, MF03 DOE, MF07 optimisers, MF08 robust
  sheet), Compare studies. Then (owner: "delete everything old that is not used, clean the code") their
  code too: svcore/sweep/{doe,surrogate,sensitivity,runner,optimise,robust,mcdm,compare,quality}.py, their
  endpoints and tests, scikit-learn (requirements.txt and the extra sweeps-opt - only Kriging used it), the
  page's unused API calls, types, view fields (runStep, exploreAs, explore), strings (307) and styles.
  Kept because the new design uses them: the map and points as chart kinds, clusters / PCA / SOM (Charts),
  next runs, the report. Saved studies on an old step / tab open on its place in the four steps.
- [x] The report (owner, 2026-11-02): *Which parameter matters* out (not about a sweep's question);
  Map and Points kept - they draw the Charts' map / points / bubble panes on screen and next runs' maps.
- [x] Live in the Recordings bar (owner, 2026-11-02): it follows the open files and MAVLink.

## Milestone 24 — 1.18.0 (Q130-Q134): investigating signals: clusters of changes, the likely first, a plot beside each (owner's notes 2026-11-01, 3). Spec: TASKS.md Q130-Q138. After Milestone 23.
- [x] Q130 Changes that happen together, as clusters. Done 2026-11-01: firstchange.clusters (gap > max(3 x the coarser period, 2 % of the search window)); /api/firstchange returns `clusters` (the page does not recompute them); closed to one line (time, n, 3 names), the likeliest open; the reference runs (`refs`: the other open files) mark a member and sort it last.
- [x] Q131 The more likely first (a score with its parts). Done 2026-11-01: firstchange.WEIGHTS / score_parts (strength, timing, stays, unique, shape - the lag against the event signal for the 30 likeliest, leads); clusters by their best member (By time as an option), the event's own signal last; the parts in the row's tooltip.
- [x] Q132 A plot beside each cluster (normalised, the span, the change ticks). Done 2026-11-01: ClusterPlot from the 120-point pictures ((y - level) / noise, the span shaded, a tick per change, the pointer = names and real values); Open as a tab (the cursors on the span, in view from the earliest change), Add to the investigation (journal).
- [x] Q133 Less to wade through (counters, clocks, constants left out; groups by message; keyboard). Done 2026-11-01: firstchange.uninformative (constant; sequence number = the same step; clock = one s / ms / µs / ns per second - an accumulator stays in; heartbeat = toggling at an unchanged period), counted and shown on request; names grouped by message (ATT.*) with the best score, closed; ↑ ↓ → ← Enter.
- [x] Q134 Who leads whom - a small chain of lags. Done 2026-11-01: store._chain (the clusters' best members and the event's signal, a lag per pair bounded to the window, an edge only when positive, clear and a match >= 0.5, in time order); Chain above the clusters (a click opens the cluster); "leads", never "causes". Demo: Motor3 -> Roll +0.12 s.
- [x] Q135 What is different in this run (against the other runs' envelope). **CLOSED 2026-11-30: done another way - the Envelope plot names the runs far from the rest (median, 5-95 % band, min-max) and *Many runs as an envelope* builds it for every shared signal; What changed first runs on the event's file beside the other runs (Q113-Q119).**
- [x] Q136 The same event elsewhere: a consistent precursor. **CLOSED 2026-11-30: done another way - name the event and *Find similar* finds every time it happened, and What changed first on each finds what led it (Q113-Q119, Q130-Q134: clusters, the likely first, who leads whom).**
- [x] Q137 The investigation in the report. **CLOSED 2026-11-30: done - investigation.ts investigationSections (findings, rejected hypotheses, the steps, conditions per run) in the report; RE2's ready parts.**

## Milestone 23 — Sweeps toward modeFRONTIER. Spec: docs/dev/SWEEPS_MODEFRONTIER.md (findings verified 2026-11-01, MF00-MF11, brief in §6). Order: MF00, MF01, MF02, MF05, MF03, MF04, MF11, MF06, MF07, MF10, MF08, MF09.
- [x] MF00 Groups of designs (rule or ids, automatic groups, brush → group) and design status (feasible / fails / error / virtual).
  Done 2026-11-01. Model: `svcore/sweep/groups.py` + `frontend/src/sweeps/groups.ts` (set ids from parameter values, live rule / frozen ids, automatic groups, ∪ ∩ ∖); `view.groups` / `view.activeGroup` optional in .svsweep, undoable. UI: `GroupsPanel` in the results side (automatic groups with counts, marked = the ticked sets, Save as group - Shift frozen -, rename by double-click, freeze, ∪ ∩ ∖ with the active group, eye, delete); colour by group (`#group`, in the colour menu); a hidden group leaves plots and table (through `scopeMask`). Table: status stripe (fails amber, error red), ≈ virtual, the failing condition's cells marked, tooltip "fails in k of n" (`needed` now in the answer's conditions), group chips. Tests: tests/test_sweep_groups.py, tests/e2e/test_sweeps_groups.py (e2e NOT run in this container: no browser - CI / the owner).
- [x] MF01 The problem as one table (parameters incl. categorical, objectives, conditions).
  Done 2026-11-01 (with Q129). `NumField` (click → field, Enter / blur commits, Esc restores, arrows step, Shift ×10; outside the results kept and marked) on every Explore value; *Sliders | Table* in Explore (`view.exploreAs`), `ProblemTable` = the same `Draft` (parameters: type, from / to, in the results, n values, cuts; objectives: direction, weight, threshold, best; conditions: column, op, value, where, cuts). Categorical parameters: levels chosen as checkboxes (`Draft.levels`), saved as a condition `in: [...]` (new optional field; evaluate.py `_condition_in`, set_rows' why). Tests: test_sweep_groups.py (one-of), tests/e2e/test_sweeps_problem.py (not run here: no browser). Not yet: min / max / step / base / on-off columns - they belong to MF03 (DOE) and are added there.
- [x] MF02 More charts, all linked, colour by group.
  Part 1 done 2026-11-01: *Charts* tab = the desktop (`Desk.tsx`, `view.desk`, undoable): 1 / 2 / 4 panes, each a kind - points, bubble (size column), histogram (stacked by the colouring; a dragged range = the one brush), box (per group / holds), scatter matrix (Pearson / Spearman, histograms on the diagonal, coloured points above), broken conditions (fails per condition; a click keeps those that fail it) - and *show large*. `sweeps/stats.ts` (ranks, Pearson, Spearman, histogram, box). e2e tests/e2e/test_sweeps_charts.py (not run here). Part 2 done 2026-11-01: pane kinds lines (the same brush on its axes), map, history (the sets' order, best so far for the goal), Pareto, compare sets (the marked ones, else the group's best; differing values marked); a group per pane (`DeskPane.group`, `groupRows` in view.ts; a deleted group falls back to all). The tabs stay until the three areas (next task in TASKS.md).
- [x] MF02b The three areas (M23 §4): Problem | Run | Explore above the steps; each area shows its own steps (Problem: raw, clean, roles, goals; Explore: results, report); Run is quiet (no run step yet: how the loop closes today - next runs, your own tool, merge back) until MF06 / MF11. Today's *Explore* tab is named *Decide* (it becomes MF10's tool). The Lines / Map / Points... tabs stay inside Explore for this version beside *Charts* (owner's choice taken as recommended: drop them in a later version). Done 2026-11-01; e2e helpers (`_step` through the area) and test_three_areas_and_a_quiet_run updated / added, not run here.
- [x] MF05 Sensitivity (variance share per term, screening).
  Done 2026-11-01. `svcore/sweep/sensitivity.py` (numpy only - no SALib needed): per parameter Pearson / Spearman, ANOVA of the sets (main effect, pair interactions, the rest) as variance shares, first-order and total Sobol indices from the data (total = 1 - Var(E[y|x~i]) / Var(y), None when the others' combinations do not repeat), quantile bins above 12 values, text parameters by level; weak = main + interactions under the threshold. `/api/sweep/sensitivity` (column, sets = a group, threshold). UI: *How much each parameter matters* on top of *Which parameter matters* - for the active group, any per-set column; threshold typed; *take the weak ones off the lines* (undoable). Tests: Ishigami's indices on a grid (S1, ST within 0.02 / 0.03), additive shares, categorical, endpoint; e2e test_sweeps_sensitivity.py (not run here). Not done: disabling a parameter in the problem table (comes with MF03's on / off column); Sobol on a surrogate (MF04); §1's [U] items not re-checked against ESTECO (no web search in this session).
- [x] MF03 DOE (output = a group).
  Done 2026-11-01. `svcore/sweep/doe.py` (scipy.stats.qmc, already a dependency, BSD-3): space-filling (Latin hypercube, random-cd), Sobol, random, full factorial, Box-Behnken, face-centred CCD, fill the gaps (max-min from a space-filling pool); kinds continuous (6 significant digits, so ids round-trip) / integer / categorical / fixed; duplicates dropped; discrepancy and closest pair reported. `/api/sweep/doe`. UI: the Run area's *New sets to run* - vary / hold per parameter (held at the best set's value: the problem's on / off), range typed, method, how many (hint 2 x varied x objectives), preview pairs (new on the sets run), export through the next-runs exporter (every scenario or the sets alone), *Save as a group* (`source: "doe"`, frozen ids via `idOfParams` - fills when the results are merged in). Tests: test_sweep_doe.py (counts, bounds, kinds, discrepancy below random, BB 13 / CCD 15 points, gaps), e2e test_sweeps_doe.py (not run here). Not done: D-optimal, Taguchi.
- [x] MF04 Surrogates (validation table, virtual group, re-run).
  Done 2026-11-01. `svcore/sweep/surrogate.py`: quadratic polynomial (numpy), radial basis functions (scipy RBFInterpolator), nearest sets (numpy), Kriging (scikit-learn GP, ARD - the optional extra `sweeps-opt`: `requirements-sweeps-opt.txt`, licence BSD-3-Clause read in the 1.9.1 wheel's COPYING; joblib / threadpoolctl BSD-3; kept optional in both PyPI packages via `extras.ALWAYS_OPTIONAL`; not in the installer). k-fold CV (LOO under 20 sets): MAE, relative, normalised, R², best = R². Models kept by key (last 8) for `/api/sweep/surrogate/grid` (surface / cut, base values) and `/optimise` (LHS pool + L-BFGS-B, conditions as their own models). UI: *Model* tab - validation table with ★, predicted vs real, 2x2 (surface, contour bands, two cuts, base typed), virtual optimisation → group `source: "virtual"` and export to run for real. Kriging capped at 800 sets so a request stays seconds (not a job). Tests: test_sweep_surrogate.py (quadratic R² > 0.999, sine needs RBF, Kriging if installed, missing → message, categorical, grid, known optimum, constraint, endpoints); e2e test_sweeps_model.py (not run here). Not done: stepwise regression, neural network; residual plot (predicted vs real covers it); long training as a job with progress.
- [x] MF06 Runner.
  Done 2026-11-01 (part 1: local processes). `svcore/sweep/runner.py`: a command template split first (shlex; Windows quotes stripped) then each argument filled ({param}, {scenario}, {out}, {run}, {workdir}) - no shell; parsers JSON at {out}, CSV first row, printed `name = value`; parallel workers, time limit, kill on Stop; each run a row of the results CSV (inputs, outputs, run_status, run_seconds), ok rows not run again (resume / cache). `/api/sweep/run/{preview,start}`, a job (`app/jobs.py`) with live state at `/api/sweep/run/{job}`. UI: Run area *Run them from here* - template, folder, results, parser, at once, time limit, which sets (any group: designs and virtual sets by their ids), the first command shown before running; kept as `view.runStep`. Not done: queues (SLURM / PBS), a run on another machine, MATLAB engine (a template calling matlab -batch works).
- [x] MF07 Optimisers in the loop.
  Done 2026-11-01. Licence gate: pymoo (Apache-2.0) REJECTED - its required dependency moocore is LGPL-2.1-or-later (read in the released wheels' metadata; autograd, alive_progress, Deprecated MIT, cma BSD-3). Written here instead (`svcore/sweep/optimise.py`, numpy / scipy only): differential evolution rand/1/bin, NSGA-II (vectorised constrained non-dominated sort, crowding, SBX, bounded polynomial mutation), model-assisted (RBF of all runs: half best-predicted spread by max-min, half around the best); auto choice (objectives > 1 → NSGA-II; budget < 15 × parameters → model-assisted; else DE); Deb's rules for the conditions; worst case over scenarios per set; failed runs worst. `/api/sweep/optimise/start` runs each generation through MF06's runner (resume / cache, results file), live at `/api/sweep/run/{job}` (generation, best so far). UI: Run area *Optimise by running* - parameters, method, budget, the goal's objectives and conditions; the run monitor; at the end a group "Optimiser n" (all sets run) and the merge. Tests: sphere (DE, model-assisted), Rosenbrock, ZDT1 front (median error < 0.05, spread > 0.7), a constraint, failed runs, categorical / integer, the loop end to end through a script. Not done: CMA-ES, gradient methods, a group per generation.
- [x] MF08 Robust design / reliability. Done 2026-11-01: svcore/sweep/robust.py extends `question.robust` (the same tolerance band) with an optional `dist` (uniform / triangular / normal = band ±2σ); samples by Latin hypercube (scipy.stats.qmc) or Monte Carlo; mean, σ, percentile on the bad side, probability of failure; /api/sweep/robust/{sample,model,stats}; RobustSheet in the Run area (the 5 best sets on the best trained model, mean-vs-σ plot; *Run for real* = the samples as a group for the run step; a group's statistics), the distribution chosen in *Robust to*. No new dependency. Tests: test_sweep_robust (analytic: U / triangle / normal moments, a linear model), e2e test_sweeps_robust.
- [x] MF09 Clusters, SOM, PCA, MDS. Done 2026-11-01: svcore/sweep/clusters.py (numpy / scipy, no new dependency - the SOM is written here, so MiniSom needed no licence check): k-means++ (best of 8 starts), Ward hierarchical, PCA by SVD (signs fixed), classical MDS with its stress, a SOM with U-matrix and hits; columns standardised, cluster 0 = the largest; /api/sweep/clusters on a group's sets. Charts pane kinds *Principal components / clusters* (k-means / hierarchical / MDS, k, colour by cluster, the clusters kept as groups - source "cluster") and *Self-organising map* (a click keeps a node as a group). Tests: test_sweep_clusters (blobs, a line, a plane, two blobs on a SOM), e2e test_principal_components_clusters_as_groups_and_a_som.
- [x] MF10 Decide (weighted, TOPSIS, Hurwicz, Savage, pairwise). Done 2026-11-01: svcore/sweep/mcdm.py (numpy; every method on the same 0-1 utilities so "A above B because" is one arithmetic; AHP eigenvector, CI / CR with Saaty's RI, warning above 0.1; indifference margin = a share of the score range, ties with the run's leader), /api/sweep/mcdm; DecidePanel in the Decide tab (method, α, margin, pairwise matrix, top 10 explained, keep as a group); the *Explore this goal* button is now *Decide on this goal*; `Draft.decide` optional. Tests: test_sweep_mcdm (tables worked by hand, AHP consistent / contradicting), e2e test_decide_ranking_methods_pairwise_and_a_group. The table / best set still rank by the weighted sum (the panel's ranking is its own, kept as a group).
- [x] MF11 Run monitor (live history, Pareto, status counts, stop).
  Done 2026-11-01 with MF06: progress, counts by status (ok / errors / too long / done before), each output's history with the best so far (the goal's / an objective's direction), the Pareto front growing (two objectives), the last 20 failures with their message's end, Stop; when the runs end the results file is merged into the study (or by hand) - the design's group then holds its sets. Tests: test_sweep_runner.py (no shell injection, parsers, statuses, resume, stop, Windows split, endpoints); e2e test_sweeps_run.py (preview; not run here).

## Milestone 22 — work on a selection; typed values in Explore (owner's notes 2026-11-01, 2). Spec: TASKS.md Q127-Q129.
- [x] Q127 Operations chosen by the selection (2: difference…, 3+: norm, 2N: difference per pair). **CLOSED 2026-11-30: done another way - *New signals from these…* on a selection opens Create signals with them chosen (difference, sum, norm of several); *One into each plot* pairs a selection with the plots.**
- [x] Q128 The same formula for the other indices. **CLOSED 2026-11-30: done another way - *Change the N selected…* applies one expression of x to every selected signal (X[0], X[1], X[2] at once).**
- [x] Q129 Explore: type a value, not only slide.

## Milestone 21 — new signals in the investigation; a signal's real updates (owner's notes 2026-11-01). Spec: TASKS.md Q124-Q126.
- [x] Q124 A signal made with an operation, in What changed first and the other investigation steps. **CLOSED 2026-11-30: done - a created signal is a signal of its run in the store (store.add_derived), so What changed first, conditions and the other investigation steps read it as any other.**
- [x] Q125 A signal slower than its recording: detected, its updates (when it changes / N Hz), operations over them. **CLOSED 2026-11-30: done (1.17.0) - Create signals' *Updates of the signal*: every sample, at its own slower rate (Hz), or where a 0 / 1 flag marks each update; derivative / integral computed on those samples.**
- [x] Q126 An update clock: a flag (set / rises / changes) or the updates of another signal; set for a selection. **CLOSED 2026-11-30: done (1.17.0) with Q125 - the update clock is a flag signal (*where another signal is 1*) or the signal's own rate, set in Create signals for the selection.**

## Milestone 20 — Sweeps, round 4: Explore, what S23 left. Spec: TASKS.md S24-S27. Closed 2026-11-02 (owner): Explore left with the Sweeps redesign.
- [x] S24 A condition added in Explore starts where it keeps every set. Closed, not done: no Explore any more.
- [x] S25 Explore's table: its own sort and columns? Closed, not done: no Explore any more.
- [x] S26 The axes in Explore's lines. Closed, not done: no Explore any more.
- [x] S27 Explore on Windows and macOS. Closed, not done: no Explore any more (the four steps on Windows / macOS: CI and the owner, as every release).

## Milestone 19 — 1.17.0: Sweeps, round 3. Spec: TASKS.md S20-S23. Prepared 2026-11-01.
- [x] S20 The journal for the report: the final story, hide lines, "the analysis starts here".
- [x] S21 Explore: a draft of a goal - conditions, limits and objectives together.
- [x] S22 Goals: the best set while editing.
- [x] S23 Explore visible, reachable and live in the plot and the table. Done 2026-11-01: ExploreButton (Goals side, Results side), every parameter's range / every objective's weight and threshold on screen, conditions added in Explore, `draftStudy` (explore.ts) feeds the existing ParallelPlot (`keep`) and SetsTable (`draft`), exports of what is left through the table's menu.

## Milestone 18 — 1.17.0: Sweeps, round 2 (the owner's notes after using S00-S08). Spec: TASKS.md S09-S18.
- [x] S09 Nothing overlaps in a small window.
- [x] S10 Where the optimization shows (best set, maps by the goal, what the numbers are).
- [x] S11 Points: axis titles, in the report.
- [x] S12 How the plots look (colour map, point size, grid...).
- [x] S13 Many columns: fit, or a slider to move along them.
- [x] S14 The sets that hold as an interactive plot.
- [x] S15 An axis taken off the plot comes back.
- [x] S16 Next runs: numbers that add up.
- [x] S17 Next runs: a compact view, more than CSV.
- [x] S18 Which parameter matters: titles, grid, in the report.
- [x] S19 The optimization in the plots; choosing on a Pareto plot.

## Milestone 17 — 1.17.0: the Sweeps area, the owner's requests (2026-10-31). Spec: TASKS.md S00-S08.
- [x] S00 Groundwork: Sweeps strings in `sweeps/i18n.ts`; `PanelResizer` / `usePanelWidth` shared.
- [x] S01 Fixes: removed parameters in the map / next runs / report; next runs' marks on the map's axes; a goal's weight; template save / delete errors.
- [x] S02 Undo / redo, autosave, messages, Ctrl+K.
- [x] S03 Resizable panels, many columns (scroll, ColumnPicker).
- [x] S04 Sets table: only holding, columns, export.
- [x] S05 Several maps and point plots.
- [x] S06 Next runs: parameters to explore, robustness.
- [x] S07 Templates dialog.
- [x] S08 The whole process in the report.

## Milestone 16 — 1.16.0: fixes to the investigation; when the file on screen was saved (review of 2026-10-28). Spec: TASKS.md Q122-Q123. Prepared 2026-10-29.
- [x] The review fixes (Q122). Done 2026-10-28: What changed first reads the usual level inside the data (and says when there is nothing before the span), exponent numbers in conditions and formulas, a state going down shown ↓, Hebrew in What changed first, "1 stretch".
- [x] When the file was saved (Q123). Done 2026-10-28: the saved time of the version on screen on each file row, amber when the file on the disk is newer (click / F5 reads it), a message per file after a refresh.
- [x] Q120 a flag shows its signal; Q121 any signal in the stretches table (from Milestone 15). **CLOSED 2026-11-30: superseded - the investigation was rebuilt since (CC7 Checks, AU1 *Found in this file*, What changed?): a flag's card goes to its signal and moment, and conditions on any signal make the stretches; no separate stretches-table column is planned.**

## Milestone 15 — 1.15.0: Investigate; time axis while working; blank window offline (owner's report 2026-10-26 and the review of 2026-10-28). Spec: TASKS.md Q98-Q121. Prepared 2026-10-28.
- [x] F45 A blank white window offline (Q98). Done 2026-10-26: build target Chromium 87 / Firefox 78, polyfills, the WebView2 version check, safe graphics, the engine in About.
- [x] T74 Time axis while working (Q99). Done 2026-10-26.
- [x] Map objects from ECEF / NED / ENU, vector smoothing, the object dialog (Q101-Q103). Done 2026-10-26.
- [x] Investigate, the spec's steps 1-7 (Q104-Q112). Done 2026-10-26 - 2026-10-27: state lanes, conditions, stretches together and what differs, what changed first and lag, the example and tutorial, runs x conditions, findings and the report, the run at a glance and its rows.
- [x] The review of the investigation (Q113-Q119). Done 2026-10-28: Find similar on the signal that changed, What changed first on the event's file beside the other runs and on long logs, one into each plot, the error per axis, a candidate in a plot of its own, steps grouped, templates keep the conditions.
- [x] Q120 a flag shows its signal; Q121 any signal in the stretches table. **CLOSED 2026-11-30: as the line in Milestone 16 above (superseded).**

## Milestone 14 — 1.14.0: big logs, live map, cache, typed signal choice (owner's report 2026-10-25). Spec: TASKS.md Q92-Q97. Prepared 2026-10-26.
- [x] T73 Very large ArduPilot logs (Q92). Done 2026-10-26: bin_loader `_find_heads` (blocks, threads), run-by-run chain, `LazyField` / models `LazySignal` + `LAZY_BUDGET`, float32 fields, index cache (`_index_save` / `_index_load`).
- [x] F40 The browser-mode server stopping (Q93). Done 2026-10-26: any request alive, `/api/bye`, 5 min, never during a job; `reload` job; "server stopped" message.
- [x] F41 Live / refresh on the map (Q94). Done 2026-10-26: `pinTimeToEnd`, `trackTime`.
- [x] F42 The cache (Q95). Done 2026-10-26: `prune_cache`, app/storage.py, Settings → Disk space used, `cli cache`; is_discrete / FFT cache / poll overlap fixed.
- [x] F43 Native window on Windows (Q96). Done 2026-10-26: unblock DLLs, WebView2 by folder, `/api/window_note`. Not checked on Windows.
- [x] F44 Typed signal choice, unit conversions (Q97). Done 2026-10-26: SignalField, Esc stack, units.ts `CONVERSIONS`, transform `unit`; tools/live_demo.py.

## Milestone 13 — 1.13.0: the work of one file, part by part (owner's report 2026-10-23). Spec: TASKS.md Q88-Q91. Prepared 2026-10-24.
- [x] T72 New signals of two files belong to one (Q91). Done 2026-10-24: `params.pinned` (source indexes kept when made for another file) from Expression in x `{file:Name}`, Formula `{file:name}`, Compare's baseline; peers.ts `pinnedOf` in homeRun / mapTo / copyDerived, `crossFileOf`; Copy the work's "Signals made from this file and another" (parts.cross).
- [x] T71 A signal of one particular file in an expression of x (Q90). Done 2026-10-24: `{file:Name}` -> stored `{@<run id>:Name}` (kept by sessions and Replace), shown by the file's name (displayX); backend reads that file, its data version in the edit's cache key; a closed file: not shown (KeyError), never made up.
- [x] T70 Other signals in an expression of x (Q89). Done 2026-10-24: `{Name}` in an edit's expression = that signal of the same file, as read (backend `apply_transform(..., ref)`, `_ref_reader`); xRefs.ts `canonX` (names -> `{Name}`, checked in every target's file) in the change dialog and Expression in x (new signals: the names become sources).
- [x] T69 Copy the work to another file, part by part; Clear this file (Q88). Done 2026-10-23: sameWork.ts `copyWork(from, {run} | {path}, parts)`, SameWorkDialog (open files first, the three parts - plots: same / beside each plot / new tabs / none - two link boxes), clearing.ts `fileWork` / `clearFileWork` / `clearFileItem`.

## Later
- [x] "copy as pandas code". **DONE 2026-11-30: a plot's *Save / export ▸ Copy as pandas code* (pandasCode.ts; Vitest; e2e test_features -k pandas).**

## The owner's review notes (2026-11-03) — 1.20.0
- [x] Legend: beside the plot when many (auto / above / beside / hidden, filter, width), values in a fixed place, the header not lower while hovering, the time in the plot's corner, the unit once, the line under the pointer in front, 20 colours.
- [x] Made signals in the signal list: rename (`/api/derived/rename`, references follow), change the formula, delete (dependents asked, one Undo; `derivedOps.ts`, also Create signals).
- [x] Groups: named, nested by `/` (`ws.sigGroups`, *My groups*), drag onto a group; big automatic groups nest a second level.
- [x] Map / 3D: track colour by the object, a state (the lanes' colours) or a value, with a key; the plain track in the object's colour.
- [x] Fleet: the example (two copters, ten flights), *Try the example fleet*, the trend follows the typed search, the search kept across panels; tutorial (en / he).
- [x] Sweeps: All runs while loading, counts in the tabs; several objectives ranked by score or Pareto, *Show the Pareto front*, the Pareto chart (any pair, the balanced set, levels), fast fronts; *Clear ▾*.

## Milestone 25 — opening a file, first impression, smaller files (owner's plan 2026-11-07). Spec: TASKS.md "Owner's plan (2026-11-07)". Order: U1, U3, U2, M1, A1, U6, U4, U5, U7, A2, A3, U8.
- [x] U1 Choose which tabs a template opens: a dialog when opened by hand, optional `defaultTabs`, auto-open without a dialog, "+N more from <template> ▾", a Settings option. Done 2026-11-07: `defaultTabs` (built-in full reviews: Attitude + Flight), `ws.moreTabs`, TabChoice.tsx, Settings `tplTabChoice`, the editor's *Opened by default*; test_template_tabs.py.
- [x] U3 One flight-mode band per tab (cursors and hover on it, the mode under the cursor labelled; a plot can turn its own back on). Done 2026-11-07: TabBand.tsx, `tabBandLanes`, `plot.ownBand`; the overview strip shows the cursors and hover too (owner); test_tab_band.py.
- [x] U2 Health findings do not cover data: a docked, collapsible card; markers on the bottom timeline. Done 2026-11-07: FindingsDock beside the timeline, `findingMarks` (◆, a click plots), clustered.
- [x] M1 Hero image (2×2, dark, 2x) and a 1280×640 social preview from make_readme_media.py; README order; tagline (owner confirms the wording).
- [x] A1 Split backend/app/store.py: svcore/investigate.py (pure functions, a signal getter) and a LiveWatcher; store.py < 900 lines. Done 2026-11-07: 850 lines; also app/filecheck.py, svcore/transforms.py; tests/test_investigate.py.
- [x] U6 Hover moves a ghost point on the map / 3D (`s.hover.t`). Done 2026-11-07: `s.pointer` (also with the cursors on), GeoChart / Globe3D ghosts; test_hover_ghost.py.
- [x] U4 Desired vs actual: `Des<X>` / `<X>` and `*_sp` pairs - desired dashed and muted unless styled by hand. Done 2026-11-07: desired.ts, `PlotSignal.dash`, Inspector ▸ Line; test_setpoint_style.py.
- [x] U5 SDI-style difference view in Compare: difference plot with the tolerance band, out-of-tolerance in red, ✓ / ✗ per signal. Done 2026-11-07: `/api/compare` `trace`, DiffChart.tsx; test_compare_trace.py, test_compare_diff.py.
- [x] U7 Less clutter: help line as a tooltip, labelled or grouped icons, plurals, the points wording; < 70 visible buttons in the ArduPilot example; automatic flags and log events told apart (owner, 2026-11-07). 2026-11-07: 107 -> 85 buttons (59 controls + the log's data); owner: the strip's mode rows stay (they mark regions of interest); measured as controls < 70.
- [x] A2 Split frontend/src/i18n.ts by area (same key count, no file > 600 lines). Done 2026-11-07: frontend/src/i18n/ (11 areas + index), 1,785 keys.
- [x] A3 App.tsx cleanup: Welcome, RAIL, EXAMPLE_* to their own files; App.tsx < 450 lines. Done 2026-11-07: 434 lines; Welcome.tsx, rail.ts, PlotGrid.tsx, shortcuts.ts.
- [x] U8 Navigation design only (no code): Recordings / Sweeps, view tabs, left rail. Done 2026-11-07: docs/dev/NAVIGATION.md; the owner chose A.
- [x] U9 Navigation option A: the areas as a switch (Recordings · Sweeps · Fleet), Fleet an area, one views menu "+ ▾", Log greyed in the rail. Done 2026-11-07; test_navigation.py.
- Not decided (owner's approval first): M2 flight summary card; M3 forum-help export; finding Mission Planner / QGC log folders; opt-in update check; renaming.

## Milestone 26 — the offline judge: correctness, trust, performance, a calm UI (owner's plan 2026-11-08). Spec: TASKS.md "Owner's plan (2026-11-08)". IDs that collide with Milestone 25 are written 26.<id>.
- [x] C1 Compare judged at full resolution, in both directions. Done 2026-11-08: pass / withinPct / maxAbsDiff on the union of both runs' samples, descriptive numbers on all the baseline's samples, trace decimated only for drawing; CLI = UI; test_compare_fullres.py, test_checks.py (+1).
- [x] C2 Zero-order hold for state signals in formulas and conditions. Done 2026-11-08: `analysis.hold_to`; compute(states), formula.evaluate(holds), conditions(is_state); optional `params.hold: false`; test_state_hold.py.
- [x] C3 Explicit missing-data policy (`params.nan`: propagate | skip | legacy). Done 2026-11-08: NAN_OPS, compute report, cumulative_trapezoid policy, three-valued formula logic, restored recipes without `nan` = legacy; test_missing_policy.py.
- [x] C4 Validation cases V24-V28 in `cli.py validate` and docs/validation.md (28 cases). Done 2026-11-08; V29 (offset timing) moves to P1.
- [x] O1 Offline by default; "Never use the network" (pref + `SV_OFFLINE=1`); an indicator for online tiles. Done 2026-11-08: mapBase.ts, `offlineOnly` / `offlineForced`, tiles.network_allowed(); test_offline_switch.py, e2e test_offline_map (+2).
- [x] C2b Old sessions: derived signals restored without `hold` get `"hold": false` (owner's decision 2). Done 2026-11-08: `analysis.HOLD_OPS`, new recipes store `true`; test_state_hold.py (+1).
- [x] C3b Create signals: the missing-data choice (propagate / skip) for sum, mean, min, max, norm, integral; derived signals marked with what was skipped / bridged. Done 2026-11-08; e2e test_missing_choice.py.
- [x] O2 Honest damaged-file handling. Done 2026-11-08: .bin - the message before a damaged block and damage-only instances left out (`droppedMessages`, `phantomInstances`); .ulg - damaged parameters / messages / time stamps left out (`damagedParams`, `badTimestamps`); `unexpected_load_error`; test_damaged_files.py (+20), e2e test_damaged_note.py.
- [x] O3 Atomic writes for sessions, templates, settings, readers / layouts, reports and Recordings' saves. Done 2026-11-08: app/atomic.py (`atomic_path`, `atomic_open`, `atomic_write`, re-exported by app/common.py); test_atomic_write.py.
- [x] P1 Run time offsets without copying. Done 2026-11-08: `Run.signal_parts`, `Store.signal_parts`, `decimate.view_shifted` in /api/data, cursor, neighbor, stats, limits, envelope, sparks, spectrogram; V29; test_offset_nocopy.py. - [x] P2 One byte-bounded locked LRU. Done 2026-11-08: svcore/memcache.py for transforms, derived, FFT, summaries, stats; Settings ▸ Storage row; test_memcache.py. - [x] P3 Frontend data path. Done 2026-11-08: AbortController, binary /api/data, float32 relative to a float64 reference (/api/data, /api/xy), joinTables.ts; e2e test_data_path.py. - [x] P4 Concurrent open. Done 2026-11-08: app/openmany.py, common.open_paths (memory budget SV_OPEN_BUDGET_MB); test_open_many.py. - [x] P5 Benchmarks. Done 2026-11-09: `tools/benchmark.py --synthetic` (targets in SYNTH_ROWS, `--json`); the file mode works again.
- [x] 26.A1 Dead code in models.py. Done 2026-11-09 (with the unused SignalType / signal_type). - [x] 26.A2 Readers in a worker. Done 2026-11-09: app/subproc.py (also pyops), svcore/readerworker.py, SV_READER_TIMEOUT; test_readers.py (+2), e2e test_user_reader.py. - [x] 26.A3 Consistent sampling. Done 2026-11-09: filters in time (gaps, rate changes), smooth / RMS windows in seconds, `smooth_s()`, old recipes `sampling: samples`; test_sampling.py. - [x] 26.A4 Transforms in the workspace (assessed 2026-11-09: larger than the task, waiting for the owner). **CLOSED 2026-11-30: not built - a signal's transform is saved with the session and restored, and Clear → All the work removes it; moving it into the workspace would rewrite every reader of the data for the same result.** - [x] 26.A5 Heuristics visible. Done 2026-11-09: "Read between samples as" (ws.readAs, /api/read_as), the automatic angle unit's why; test_heuristics.py, e2e test_heuristics.py.
- [x] 26.U1 Design tokens (done 2026-11-09: scale, radii, spacing, semantic colours; test_design_tokens.py). - [x] 26.U2 plot styling (done 2026-11-09). - [x] 26.U3 less clutter (done 2026-11-09: 58 -> 54 / 80 -> 71 controls). - [x] 26.U5 per-signal tolerances, the CLI's file (done 2026-11-09). - [x] 26.U4 judge a run: golden runs, verdict, report (done 2026-11-09). - [x] 26.U6 trust badges + the network in the status bar (done 2026-11-09). - [x] 26.U7 data quality per signal on open (done 2026-11-09). - [x] 26.U8 event navigation: one list, ] / [ (done 2026-11-09).
- [x] T1 Vitest (done 2026-11-09: 24 tests of the frontend's logic). - [x] T2 De-flake e2e (done 2026-11-09: 78 -> 30 sleeps, each left has a reason). - [x] T3 CI subset + validation + benchmarks (done 2026-11-09).
- Not started (owner's approval first): F1 test specs, F2 multi-run envelope, F3 measurement export, F4 reports from a spec.

## Milestone 27 — map objects, smooth motion, primary / secondary (owner's plan 2026-11-09, with a Tacview user's review). Spec: docs/dev/AGENT_PROMPT_2026-11-09.md; board and decisions: TASKS.md "Owner's plan (2026-11-09)". Order: N1, N5, N6, N7, N2, N3, N4, (N8), N9.
- [x] N0 Plan, baseline, fixture (examples/three_objects.csv, tools/make_objects_fixture.py), the prompt in docs/dev. Done 2026-11-09.
- [x] N1 Dot nesting, always and at any depth. Done 2026-11-09: `signalGroups.nameTree` / `pathCuts` (`.` and `/` between identifier-like segments, a trailing unit ignored, a leading `/` skipped, single-child chains folded, no group of one signal, the rest of the name as the label), the heuristics kept for `_` / `:` only (`HEURISTIC_SEPS`), flight logs (`LOG_FORMATS`: bin, tlog, ulg, can) on the old path; DataPanel walks the tree (`Row.label`); signalGroups.test.ts (11), e2e test_name_tree.py (3).
- [x] N5 Map objects (done 2026-11-09: objectDetect.ts, the found list with Add all / Why?, the template, the suggestion bar, looks by class, attitude source own / motion / borrowed; follow-up: motion from velocity signals): every nested prefix with lat / lon proposed (also position-only), classified (truth / navigation / receiver), Add all / Add selected, *Why?* with near misses, the naming convention, the attitude source (own / motion / another object), the suggestion bar on open.
- [x] N6 (done 2026-11-10; reverse playback not done) Smooth motion and an easy map: measured first; pan by transform, inertia, animated zoom, map controls, follow with offset, map keys, the hint; 3D camera modes (Chase, Orbit, Look at); a frame-time benchmark.
- [x] N7 (done 2026-11-10) Primary / secondary objects, the relation panel and line, relation and error signals in svcore, comparison and difference plots in NED / ENU / ECEF / LLA / track frame.
- [x] N2 (done 2026-11-10) Move plots: swap by drag, *Move to…*, a shortcut (`layoutActions.swapPlots`).
- [x] N3 (done 2026-11-10; opacity left out) Line defaults in Settings, `newPlotSignal`, `PlotSignal.lineStyle`, *Apply to all open plots*.
- [x] N4 (done 2026-11-10) Style a whole group of signals at once (group menu, legend multi-select, Inspector batch).
- [x] N8 (done 2026-11-10; approved by the owner) Export to Tacview `.acmi` (svcore/acmi.py, /api/export/acmi, the plot menu).
- [x] N9 (done 2026-11-10) Release 1.24.0 prepared: version, CHANGELOG, README, guides; the full checks green; `frontend/dist` committed; the owner tags.

## Milestone 28 — local-position objects, comparisons, moving plots, map export, an API (owner's plan 2026-11-10). Spec: docs/dev/AGENT_PROMPT_2026-11-10.md; board and decisions: TASKS.md "Owner's plan (2026-11-10)". Groups A L0-L6, B L7-L9, C L10-L11, D L12, E L13.
- [x] L0 Baseline, fixtures (tools/make_local_objects_fixture.py → examples/ardupilot_lanes.csv, local_frames.csv), notes. Done 2026-11-10.
- [x] L1 Metric positions by name: x / y / z under a frame word in any form (ned.x, x_ned, pos_ned_x, ecefX, X_ECEF), the frame decided per group, n / e / d under a position sub-group, flat velocities (shared `NED_VEL`), units flagged. Done 2026-11-10.
- [x] L2 Known groups with local positions: XKF1 / NKF1 lanes (own angles, VN / VE / VD, ORGN), vehicle_local_position, LOCAL_POSITION_NED (`NED_XYZ_GROUPS` shared with frames.ts); order POS → lanes → AHR2. Done 2026-11-10 (names from the loaders' code).
- [x] L3 Origins (own → known → sibling), origin groups never objects, NED / ENU addable through `ref: "signals"`, *Why?* explains the origin. Done 2026-11-10.
- [x] L4 One chain walk (`objectSources`) and one "already on the map" rule (`isAdded`, first recorded source). Done 2026-11-10.
- [x] L5 Rows show frame and origin; Advanced… fills the found origin or suggests the file's receiver. Done 2026-11-10.
- [x] L6 Downstream verified (relations, 3D, templates, Tacview path, old sessions). Done 2026-11-10.
- [x] L7 The rings explained (tooltip, icons, Help) and the pair chosen in one place - Reference ⇄ Compared with, in the relation box and the 3D bar; Ctrl+K. Done 2026-11-10.
- [x] L8 Compare objects… - positions, velocities, angles; values and errors; statistics (CSV); the relation box's four actions as presets; plotsInNewTab never drops silently. Done 2026-11-10.
- [x] L9 Compare with similar… - families of nested names (instance / number / class word, looser on request); angle-wrapped `sub`, the same rule in Errors between two lines. Done 2026-11-10.
- [x] L10 Move a plot to another tab / into another plot (drag onto a tab, Move to…, Add its lines to…, Shift+drop, Ctrl+K). Done 2026-11-10.
- [x] L11 Map export: PNG (this view / all tracks), standalone offline HTML, maps in HTML / PDF / Word reports. Done 2026-11-10.
- [x] L12 API: Python (objects, compare_objects, similar, maps, report), CLI (objects, compare-objects with --tolerance / JUnit, compare-similar, map), REST (/api/objects/*); one detection table and shared test vectors; parity to 1e-9. Done 2026-11-10.
- [x] L13 Docs (guides en + he: the naming convention for metre positions and origins, the rings, Compare objects…, Compare with similar…, moving plots, map export, the API; features.md, limitations.md, README), version 1.25.0, CHANGELOG 1.25.0, `frontend/dist` built. Done 2026-11-11, together with a human-factors review (docs/dev/UX_REVIEW_2026-11-11.md).

## Milestone 29 — one live HTML page, the 3D view in reports, one Map with 2D | 3D (owner's round 2026-11-11). Spec: docs/dev/AGENT_PROMPT_2026-11-11.md.
- [x] One Map with a 2D | 3D switch; "3D (XYZ)" for three plain signals. Done 2026-11-11.
- [x] One rule for what goes into a page (`pagePlot`); what cannot is listed with the reason. Done 2026-11-11.
- [x] The 3D view in reports: picture (PDF / Word / PNG) and live three.js page (HTML, replay, its own file). Done 2026-11-11.
- [x] Every HTML report is live (one time bar; tables and a zoom per plot kept). Done 2026-11-11.
- [x] Python / CLI (`scene_image`, `scene_html`, `map --3d`), docs, README. Done 2026-11-11.
- [x] XYZ live in the page; shared tiles and a size budget per page; the app's screenshot as the static 3D picture (next round). **CLOSED 2026-11-30: not worth it - the 3D page is live (three.js, replay) since 1.26; shared tiles and a size budget would save megabytes only for reports with many maps, and the static picture is the server's render already (no screenshot of a GPU view possible headless). The owner: nothing.**

## Milestone 30 — the Map in 3D worth a "wow", Tacview that opens, damaged logs that still load (owner's round 2026-11-12). Spec: docs/dev/AGENT_PROMPT_2026-11-12.md.
- [x] P1 Tacview: `Name` a model Tacview draws, `CallSign` the name, 3-field `T=` without attitude, the ACMI checker; Tacview CSV and KML in one *Export the flight* submenu. Done 2026-11-12.
- [x] P2 One "is this a position" rule (0, 0 / out of range / not finite is a gap); *Add all* leaves such objects out. Done 2026-11-12.
- [x] P3 A .bin with one faulty message type loads (a mis-written length, an FMT whose names do not match, no FMT). Done 2026-11-12.
- [x] P4 One Map, drawn in 3D (From above for 2D; flat only where 3D cannot draw); the mouse readout. Done 2026-11-12.
- [x] P5 Relief anywhere (terrarium tiles when the network is allowed, `.hgt` files); the page's far ground, sky, fog. Done 2026-11-12.
- [x] P6 Hide / show objects (the eye; the pages' legend). Done 2026-11-12.
- [x] P7 Places: My places + the session's, the Places panel, import / export, drawn everywhere, the readout and relation box know them. Done 2026-11-12.
- [x] P8 Settings > Map and objects (`mapDefaults.ts`; m-km / ft-NM, decimal / DMS / MGRS). Done 2026-11-12.
- [x] P9 The wow: sun, sky, shadows, drop lines, the last 10 s, flights, Cockpit, the flight display, the mini-map, the error surface. Done 2026-11-12.
- [x] P10 Story mode: moments (`svcore/story.py`), the live page's player, the app's Story, PDF / Word "The flight in N moments". Done 2026-11-12.
- [x] P11 Docs, guides, README pictures 36 / 37, the full backend and e2e runs. Done 2026-11-12.
- [x] Next (owner to choose): the default theme / language of an exported page, *Ask before closing with unsaved changes*, the app's *Heights* (Cesium exaggeration with the tracks), arrows in 3D, the mouse readout in the offline 3D page, the frame-rate check of P9 on a real graphics card; the ideas of the spec's §H. **CLOSED 2026-11-30: each decided - an exported page takes the report's own theme and language (⚙ in the report) - done; *Ask before closing with unsaved changes* - done (Settings, W10); Heights - the 3D page has ×1 / ×2 / ×5 (docs/maps-and-3d.md); arrows in 3D and the readout in the offline page - not worth their weight for the user (the app's 3D has both); the frame rate on a real graphics card - impossible here (the owner: tools/measure_maps.py --gpu on his PC if he wants the number); the spec's §H ideas - superseded by Milestones 31-32.**

## Milestone 31 — welcome pictures, the first minute, one gain set for many systems, the farm, a calmer screen, a "wow" pass (owner's round 2026-11-13). Spec: docs/dev/AGENT_PROMPT_2026-11-13.md; plan: docs/dev/PLAN_2026-11-13.md.
- [x] W11 The two flaky e2e files (wait on state, not a sleep), `tools/quick_check.py`, `docs/dev/E2E_MAP.md`. Code done 2026-11-13; the 10-of-10 measurement is FINAL's.

- [x] W1 Example cards with a picture (both themes, fallback to the icon card, 3 / 2 / 1 columns). Done 2026-11-13.
- [x] W2 The pictures made by the tool (`make_readme_media.py --only examples`). Done 2026-11-13 (FINAL reruns it for all cards).

- [x] W3 The chips in the empty plot (one place at a time; the start card's Quick look removed). Done 2026-11-13.
- [x] W4 The start card's next step. Done 2026-11-13.
- [x] W5 *Click places the cursor* (default off). Done 2026-11-13.
- [x] W6 The status bar's sentence. Done 2026-11-13.
- [x] W13.5 Empty states (plot, file list, findings). Done 2026-11-13.

- [x] W14 core: `svcore/sweeps_common.py` (vectorised; reference with loops in the tests), mapping, `/api/sweeps/common`, `study rank`; the drone example. Done 2026-11-13 (panel: L5).
- [x] W15 core: `svcore/sweeps_next.py`, `/api/sweeps/next-runs`, `study next / status`; the CLI loop finds the fine-grid optimum in 4 rounds of 20. Done 2026-11-13 (button: L5).

- [x] W17 engine: `svcore/placeholders.py`, `svcore/launcher.py`, `/api/sweeps/launcher/*`, `study submit / wait / loop`, `tools/launcher_mock.py`, run.py `study` routing. Done 2026-11-13 (button: L5; the Portable and a real launcher: owner).
- [x] W18 engine: `examples/smart_sweep_demo/`, `svcore/demo.py`, `/api/sweeps/demo/*`, `study demo / demo-sim`. Done 2026-11-13 (view: L5, card: L1).

- [x] W14 panel, W15 *Suggest next runs*, W17 *Send to launcher* + run states, W18 demo view (`StudyPanel.tsx`, `DemoView.tsx`, `SpaceView.tsx`, `ConvergenceChart.tsx`, `sweeps/studyStore.ts`). Done 2026-11-13.

- [x] W8 Command palette: recent first, group headers, keys column, icons. Done 2026-11-13.
- [x] W10 Ask before closing with unsaved changes (revision counter, browser prompt, window dialog, setting). Done 2026-11-13 (the pywebview close: needs a manual check).

- [x] W7 Two cursors' bar in the plot's head. Done 2026-11-13.
- [x] W9 "+8 views", dimmed message part, 3D labels declutter by priority. Done 2026-11-13.
- [x] W13.2 draw-in, W13.4 skeletons, W13.6 readout, W13.9 performance test (threshold set in FINAL). Done 2026-11-13.
- [x] W13.3 Smooth zoom / pan easing - not shipped: 60 fps on a 1M-sample signal cannot be measured in a headless browser (software rendering, no real frame rate). **CLOSED 2026-11-30: impossible to measure here (headless, software rendering) and the zoom is already instant (UR18 / PF1: 0.13 s per step); easing would add a lag to every zoom. Not built.**
- [x] T49 item 10 the cursor buttons next to the zoom (icons + tooltips). Done 2026-11-13.

- [x] W16 A calmer screen: the audit (`tools/count_controls.py`, before → after: welcome 44 → 42, plotted 118 → 116, Settings 59 → 58, Sweeps 14 → 12), the moved controls; T49 ticked (item 10 in L7), T50's hint. Done 2026-11-13.
- [x] W13.7 Focus-visible and pressed states, card lift. Done 2026-11-13.
- [x] W13.8 The tour. Done 2026-11-13.
- [x] Owner's notes after the round (2026-11-13): the loop for any study (`svcore/loop.py`, *Run the loop*, the command / results fields), the demo explained with its real input / output and *Copy the demo to a folder*; What changed at a glance (a sentence + onset rows); the Fleet's questions, summary and first-past-the-limit; the Map story keeps a chosen camera. Done 2026-11-13.
- [x] The owner's review of every area (2026-11-13, R1-R13): each area screened light / dark, en / he, 1280 / 1920; fixes per area (TASKS.md Log). Done 2026-11-13.
- [x] A demo for every area: the welcome's cards grouped by area, *a sweep: which settings hold* (`examples/sweeps/drone_tuning.svsweep`) and *a fleet of flights*. Done 2026-11-13.
- [x] Reports open with *The process in brief* (`reportProcess.ts`, kind "process" first in HTML / PDF / Word). Done 2026-11-13.
- [x] Sweeps on 1M runs: the answer reused across Parameter sets / All runs, a 50k sample keeping every set, mark arrays for (set, combination); All runs shows the scenario axes. Done 2026-11-13.
- [x] README and the documentation site rewritten for 1.27; the design pass (segmented controls, hovers, the Sweeps ways in); texts and styles by area. Done 2026-11-13.

## Milestone 32 — the redesign: Sweeps as one workspace, modern plots and look (owner's round 2026-11-14). Spec: docs/dev/AGENT_PROMPT_2026-11-14.md; plan: docs/dev/PLAN_2026-11-14.md.
- [x] Phase 1: the plan – inventory and acceptance checklist, ArduDeck and other tools, the Sweeps model and layout options, the design system, mock-ups, phases. Done 2026-11-14; approved by the owner the same day (every recommendation); §3.6 (any data, not only ArduPilot) added at his request.
- [x] A1–A4 Tokens and components (new values, `--warn` and tints, elevation, IBM Plex Mono, one definition per component, cards / tables / KPI). A1 done 2026-11-14 (tokens + `--select` accent split, `src/tokens.test.ts` AA check). A2 done 2026-11-14 (Plex Mono for numbers, `@fontsource/ibm-plex-mono` – reason: decision 6, offline). A3 done 2026-11-14 (one definition per component in `index.css`, `test_components_are_defined_once`). A4 done 2026-11-14 (eyebrow, panel head, card, table, KPI, empty state; the Log's health rows as cards). Done 2026-11-14.
- [x] C1–C11 Sweeps as one study for both flows (results first / runs first, continue later): `start` for any study, tables by round, set-up from a table, one vocabulary, the Goal step writes the study, one store and Undo, `.svstudy.json` + `workspace`, New study + Set up, the navigator, the Run column, one Next runs, entry points, three walkthroughs as e2e. Done 2026-11-15 (L2): with L1 / L3's requests (the tables as top-row pills, `--role-output`).
  - [x] C1 `start` (start grid per parameter + scenarios) for any study; `demo.*` still read; a one-table study is ranked on its own. Done 2026-11-14 (L2): test_study_start.py.
  - [x] C2 The tables by round (`GET /api/sweeps/study/tables`) and the set-up guessed from a table (`POST /api/sweeps/setup/from-table`). Done 2026-11-14 (L2): test_study_tables.py.
  - [x] C3 One vocabulary both ways and the Goal step ↔ the study table (`sweeps/studyRoles.ts`; what cannot be written is *this table only*). Done 2026-11-14 (L2): studyRoles.test.ts.
  - [x] C4 One store (`useSweeps().common`, `useStudyPanel` a view on it) and one Undo order for the study file and its tables. Done 2026-11-14 (L2): oneUndo.test.ts; e2e study_common / study_loop / study_demo / sweeps_flow.
  - [x] C5 One study file: `.svstudy.json` + optional `workspace`; one table without Set up stays `.svsweep`; every example and its 1.27 copy round-trips. Done 2026-11-14 (L2): test_study_files.py, studyFile.test.ts.
  - [x] C6 *New study* (*I have results* / *Start from nothing*) and the Set up view (what varies, scenarios, outputs and goal, how to run). Done 2026-11-14 (L2): setup.test.ts, e2e test_sweeps_workspace.py.
  - [x] C7 The navigator: the study's name, Set up (✓ n/4), Together (≥ 2 systems), Tables (every open table, its merged parts, the study file's tables and rounds, *new* marked; Add table, Merge); the Data step's list and *Continue with* gone. Done 2026-11-15 (L2): e2e test_sweeps_workspace (+ rounds), test_sweeps_flow, test_sweeps_data_columns.
  - [x] C8 The Run column (right, beside every part of a study file): the next round - what round 1 runs (sets × scenarios = runs) or what is missing, a click to Set up -, *Only write the files* (W15, moved from the ranking's head), the loop (Next round / Until converged / Stop / Start over, the command, progress, convergence, rounds); the demo's controls, strip and chart too. Folds; remembered (`sv3.swRunHidden`). Done 2026-11-15 (L2): e2e test_sweeps_workspace, test_study_loop, test_study_demo, test_study_common.
  - [x] C9 One place for each next-runs action: one table - the Results step's *Next runs* (six kinds, *Export…*); several systems - W15's proposals on Together's ranking and space, written (*Only write the files*) and run (*Run them*, was *Send to launcher* above the ranking, with the runs' states) in the Run column; Together = the ranking + the space (+ its CSV); a demo study's explanation is its *About* page in the navigator. Done 2026-11-15 (L2): e2e test_study_common, test_study_loop, test_study_demo, test_sweeps_workspace, test_sweeps_charts.
  - [x] C10 Entry points (done 2026-11-15, L2): one Open ▾ (New study… · a table · a folder · a saved study of either kind - the *Common parameters* submenu and the welcome's second *Open study…* gone); one Save (Study ▾ / the palette save the study file when one is open); the study panel's own Undo / Redo / Save / × gone (the area bar's; *Close the study* in Clear ▾ and the palette); each palette command once (`sw-new-study`, no `cp-*`); the status line *Study: name · n tables · shown: part*. `count_controls` Sweeps 16 → 15. One report: Study ▾ → *Report of the study…* with a study file open (`POST /api/sweeps/study/report`: set-up, each table's goal, the shared answer with each table's verdict, the rounds; a table's own report stays in its Results). Open: the study pills in the top bar (TopBar is not L2's - requested from L3 / Final).
  - [x] B7 The Sweeps charts on the same styles: amber is the cursor's and time's only - a selection / active / the best (filters on the parallel plot, the brush, steps, goal tabs, the best value, the balanced choice) in `--select`, warnings (fails, to check, the edge kind, the deciding scenario) in `--warn`, proposals / changes / the convergence line in `--info`; the area's palette's amber moved from 2nd to 6th and *holds* is green (as the plots' traces, A1). The outputs' role colour waits for an L1 token (`TODO(L1 token)`). Done 2026-11-15 (L2): test_design_tokens, e2e test_sweeps_charts, test_study_demo, test_sweeps_groups; pictures dark / light.
  - [x] C11 The §4.7 walkthroughs as e2e (2026-11-15, L2): `test_sweeps_workspace.py` 10 / 10 green (1-2, 4, the rounds listed, the Run column, one Open, a study round read as its table with its goal + Undo, an old study file; walkthrough 3 - the example's question typed → 12 of 45, Next runs → Near the best → Export CSV, Save → `.svsweep`, reopened at the same step; 5 - a test program, Next round saves the `.svstudy.json`, Round 1 opens with the Set up's goal, Round 2 marked new; 6 - a table's goal edited in the area is the study table's, Together follows, one Ctrl+Z takes both back). Fixed on the way: Save after *I have results* wrote a `.svstudy.json` (C5's `fileKind` was never asked - now it routes the one Save); a round was never *new* (the loop rewrites the study file each round - *new* is now "written since you last looked": `seenAt`, UI only); a study table's goal edited in the four steps reaches the study file's table with no step of its own (`followTableGoals`; Undo gives back the table's own words). The demo has no Together ranking of its own, so 6's Together half runs on the three-drones study.
- [x] B1–B7 Plots (the plot card, legend with values, mode band, uPlot theme, timeline, Map / 3D chrome, Sweeps charts).
<!-- lane L3 -->
  - [x] B1 The plot card head: an eyebrow (*Plot n* when the plot has its own title, *Active* with several plots), the title, a muted meta (*n signals · two y axes*), the actions; the legend on a line of its own under the head; the card radius `--r-card`, the active ring `--select`. One head for every plot kind (time, X-Y, X-Y-Z, FFT, spectrogram, map, 3D). Done 2026-11-14 (L3).
  - [x] B2 The legend carries the cursor's values: the number in mono and ink (amber stays the cursor's), the unit muted after it (a span of its own, so a value reads as a number), Δ between the two cursors a quiet tag. The Inspector's cursor table stays (it has T2, Δ and the slope per signal - more than the legend); it is reviewed with D8. Done 2026-11-14 (L3).
  - [x] B3 The mode band inside the card: the tab's state lanes (TabBand) drawn as a thin strip inside the top time plot's card, between its legend and the plot, still lined up with the time axis and still once per tab (U3); a setting `bandInCard` (default on; off = above the plots as in 1.27). The overview strip keeps the lane it shows (no second mode row). Settings' row asked from L1. Done 2026-11-14 (L3).
  - [x] B4 The uPlot theme: axes' numbers in Plex Mono 10 px (`--mono`), PLOT_THEME synced with A1's token values (plot background, grid one step off it, axis), both cursors dashed amber with a dot where cursor 1 meets each line (its value in the legend; the value flags still on request), limits a dashed `--danger` line with a short tick in the signal's colour. No change to decimation or the data path: test_perf_budget 0.7–1.0 s before and after (budget 30 s). Done 2026-11-14 (L3).
  - [x] B5 Timeline: the run's modes as colour along the track (the lane the overview strip shows, else the tab's first state lane; one request over the whole recording), under the overview line (R3) and the amber window (R3). Done 2026-11-14 (L3).
  - [x] F2's legend (L3): the plot's ⋯ > Legend > *Statistics of the shown window* puts min · mean · max of the time on screen beside each line (L5's `/api/stats/window`, asked again 150 ms after a pan / zoom settles; a line's own time offset and scale applied; a view choice, not saved). Done 2026-11-14 (L3).
  - [x] D2 Files / signals panel: the head counts the open signals (`.ph-count`, A4); from 40 signals on, while the search is in use (focused, or a chip chosen), quick chips under it (`.chipbtn`, A3) – the groups the tab uses first, then the largest, any format (a log's messages, a .mat's structs, a table's prefixes); a click filters to the group, a second shows all. count_controls unchanged (welcome 42, plotted 105, settings 58, sweeps 16 – the plotted example has 9 signals: no chips). Done 2026-11-14 (L3).
  - [x] D1 One top row + the stage bar (decision 5): in Recordings the top row holds the area's tools (`.area-tools`: open / save session, Templates, Live, Undo / Redo, Clear, Inspector) beside the search and the app's own buttons; the area's second row is gone (the plots get its 40 px; `.app` drops the row when no `.areabar`); the plot tabs (`PlotTabs`: rename, reorder, close, drop a plot on a tab, + and the views menu) open the stage bar. Sweeps / Fleet keep their own bars (their lanes). Open files as pills in the top row: not done (it would add controls; the file panel lists them). count_controls 42 / 105 / 58 / 16 (unchanged). Done 2026-11-14 (L3).
  - [x] D8 Inspector, timeline findings, notes: the Inspector's section titles as eyebrows (A4), the numbers of its value and statistics tables in mono, end-aligned; each line's statistics can be pinned to the run at a glance (☆ on the line's row → min / max / mean / range, by the signal's name, Undo-able – L5's D14 request (3)); the timeline's warnings and findings ◆ in `--warn` (amber stays the cursor's), errors `--danger`, notes `--info`. The Inspector's cursor table stays (T2, Δ, the slope – more than the legend). count_controls 42 / 107 / 60 / 16 – the same with and without D8 (the +2 / +2 since D1 came with other lanes' merged work). Done 2026-11-15 (L3).
<!-- end lane L3 -->
- [x] M1–M6 The map, offline first (cameras named by what they do; a background picker, Satellite + roads, keep an area offline, My maps: MBTiles / own tile server, the offline map's look).
<!-- lane L4 -->
  - [x] M2 Satellite + roads – one composed layer (`app/tiles.py` `COMPOSITES`), in 2D, 3D, the exported picture and the offline page; Esri's terms noted (no bulk download). 2026-11-14.
  - [x] M3 Keep this area offline – `app/tilekeep.py` (terms per source in `tiles.BULK`), the dialog `KeepAreaDialog.tsx`. 2026-11-14.
  - [x] M4 My maps – `app/mymaps.py` (raster MBTiles, a user's XYZ / TMS server, `my:<id>` layers), *Add a map…* and the list in the picker (not Settings: one place). 2026-11-14.
  - [x] B6 Map / 3D chrome – one glass bar top-start, the bottom docks (data box as an instrument, attitude and relation box bottom-end), `styles/map.css`. 2026-11-14.
  - [x] M1 Map background picker – `MapLayers.tsx` done 2026-11-14; the plot head's old select removed (E1–E4, 2026-11-15).
  - [x] M6 Cameras named by what they do (Free · From above · Around it · Behind it · Cockpit 3D only), a picture each, Track up folded into Behind it; old sessions unchanged. 2026-11-15.
  - [x] M7 Two cameras (owner, 2026-11-16: "enough to mark whether the camera is free or on the object") – Free · On the object (2D and 3D); On the object: drag turns around it, wheel / + − towards it down to sitting on it (its model hidden within 15 m), the distance kept in the object's frame as the time jumps. From above, Around it, Behind it, Cockpit, Look at removed; old sessions read by `followObject` alone (`mapCamera`), an old *Behind it* setting = On the object; the flat drawing's N button = track up. The offline pages (`report_assets`) have the same two (an old link's `#cam=close / cockpit` reads as On the object, `top` as Free); the report's picture is always the 3D scene (the flat From above picture is gone). A double-click elsewhere (and 0) fits everything and sets Free; a double-click on an object, F and Ctrl+K *Map camera: on … / Free* put the camera (`actions.setMapCamera` - the one way); the 3D view's keys (arrows look around the object / move Free, + −, 0, F); the flight display a picture the wheel goes through, shown by default while sitting on the object (app and page). 2026-11-16.
  - [x] M5 The offline map's look: a quiet palette from the tokens' surfaces, roads wider close up, places under the tracks (2D). 2026-11-15.
  - [x] F5 Height profile – `app/heightprofile.py`, `/api/profile`, `HeightProfile.tsx` (*Profile* in the map bar); any format with positions; says why when the ground is coarse. 2026-11-15.
  - [x] F6 Vectors along the path – any two signals (north, east) as arrows on the track in 2D and 3D; a log's wind / a file's velocity offered by itself. 2026-11-15.
<!-- end lane L4 -->
- [x] D1–D14 Every area adopts the look (pictures and a recount per area); D13 wording / icons audit; D14 profiles (templates with their at-a-glance numbers and chips). D11 (welcome) done 2026-11-14. D12 (Settings, palette, dialogs, library, Help, tour) done 2026-11-14. D13 (wording / icons audit; requests to L3 / L5 for their strings) done 2026-11-14.
- [x] E1–E4 Docs, pictures, a test-bench example, 1.28.0 (the owner tags). Done 2026-11-15 (coordinator): E2 guides en + he and the
  positioning (any data), E4 `examples/bench` (Parquet + checks.json, welcome card), the lanes' requests finished (M1's last step, the
  Checks chip's run), dead backend code removed, CHANGELOG by theme, version 1.28.0, validation page, `frontend/dist`. Full e2e 460 / 461
  (the 3D click test then made robust: 13 / 13), quick_check, mkdocs --strict, test_perf_budget, the 1M-run measure (L2) green. E1: only the
  new card's pictures were made - the README pictures were not retaken this round.
- [x] F1–F7 New capabilities (2026-11-18: F1–F6 done; F7 the pop-out window not started; F8 dropped with the Fleet in FL1) the owner picks (messages, window statistics, parameters + two logs compared, live instruments, height profile, vectors along the path, pop-out; F8 the Fleet for any format – later), all format-neutral (§3.6). **CLOSED 2026-11-30: F1-F6 done; F7 the pop-out window superseded by CP5 (drag a plot or a tab out of the window: its picture / its live HTML page) and *Save as an interactive page*; a second native window in pywebview is a second app state to keep in step. Not built.**
<!-- lane L5 -->
  - [x] F3 (backend) Parameters of a run for every format + two runs compared. Done 2026-11-14: `svcore/runinfo.py` (log PARM / PARAM_VALUE / PX4 · MAT scalars, texts, struct fields (`Run.file_params`, v5 and v7.3) · constant signals · file-name numbers; one source - `investigate.run_params` (Runs × conditions) reads it), `GET /api/runs/{id}/parameters`, `POST /api/runs/parameters/compare`; test_run_parameters.py. Its screens come with D7 (Log / Checks) and D4 (Compare), after S1.
  - [x] F1 (backend) *The file* - the structure of any recording. Done 2026-11-14: `svcore/filestruct.py` (groups = a log's message types / an MCAP's topics / MAT-HDF5 structs / a table's column prefixes; per group and column: samples, rate, unit, gaps, state, own time; the time base), `GET /api/runs/{id}/structure` (a followed file is read as it is now); values at the cursor stay `/api/cursor`'s. test_file_structure.py (CSV, .mat, .bin, .ulg, .mcap, a followed MAVLink .tlog). The panel comes with D7 (the Log panel's place), after S1.
  - [x] F2 (backend) Statistics of the visible window. Done 2026-11-14: `svcore/windowstats.py` (min / mean / max / samples over the window, NaN skipped; block summaries cached with the arrays, so a 20M-sample signal answers in < 5 ms per pan / zoom), `POST /api/stats/window` (shown time, each run's offset; states left out). test_window_stats.py (= numpy on the window). The legend's display is L3's (B2); the Inspector's third choice with D3 / D8.
  - [x] D10 Fleet in the new look. Done 2026-11-15: the fleet at a glance as the app's numbers (`.kpis` / `.kpi`, errors / warnings tinted only when not 0), section heads as `.eyebrow` (Folders, Find flights, Ask the fleet, the count), a flight's findings as tinted `.hrow` cards (error / warning), the trend in a `.card` with its limit line in the danger colour (amber is the cursor's / the time's alone). No logic or control changed (count unchanged); rules in `styles/panels.css`, 2 i18n keys. Pictures `docs/dev/mockups/D10/{before,after}`; e2e test_fleet, test_navigation, test_owner_notes_1_20, test_welcome_cards, test_file_help_menus.
  - [x] D9 + F4 Live instruments for any live source. Done 2026-11-15: *Instruments* - a tab of the Checks panel (no new rail button): tiles = each signal's value IN FORCE at the time (the last sample at or before it, never interpolated; a state shows its label), flagged *n s old* when older than 3 s and 5 of its own intervals (a state never: its age is how long it holds); the attitude indicator (FlightDisplay) of the object the map draws for the file (objectDetect / the user's map object: angles to degrees by the Automatic rule, a quaternion too, heading 0-360, ground speed from the positions). While live the time stays at the newest data, so one view serves MAVLink, *Send data from Python*, a followed file and a recording. Tiles: `ws.instruments` (names, "a|b"; ≤ 8; Undo), else the template's at-a-glance names; templates carry them (ArduPilot / MAVLink / PX4 review templates: altitude, speed, battery, GPS fix, satellites, mode). `svcore/instruments.py`, `POST /api/runs/{id}/instruments` (routes/live.py), `components/Instruments.tsx`. D9's look: the popovers' chosen values in `--ink` (were muted like their labels). Tests: test_instruments (4), profile.test.ts (+1), e2e test_live_report (3 new: a recording, a followed file, data from Python).
  - [x] D6 Report + preview in the new look. Done 2026-11-15: *Send it as a replay* a `.card.info` (was amber - plan decision: amber only for the cursor and time), the plots' head an `.eyebrow` with its `.ph-count` (the plots that go in), the empty report an `.empty-state`, inline sizes moved to `styles/panels.css` (`.r-summary`, `.r-preview`, `.r-htmlhint`); the preview dialog unchanged (it shows the report itself). Pictures `docs/dev/mockups/D6/{before,after}`; e2e test_replay, test_findings_report, test_judge_a_run, test_features -k report (test_live_report::test_one_map fails on main without D6 too - the map's mode menu, written under L4).
  - [x] D5 Investigate + What changed in the new look (the mock-up `what-changed.html`). Done 2026-11-15: What changed - the verdict first as one `.card.warn` (the summary sentence, moved out of the onset strip; the caveat folded in it), the onset rows with their time in mono, *Stack* the one primary action; Investigate - *how to start* a `.card.info`, the conditions' head an `.eyebrow`, empty states `.empty-state`, the occurrences `table.data` with `.num` columns and the statistic translated (was raw "max" / "min"). Pictures `docs/dev/mockups/D5/{before,after}`; e2e test_what_changed, test_conditions, test_occurrences, test_runs_matrix (21).
  - [x] D4 Compare (+ Compare objects) in the new look. Done 2026-11-15: the verdict a `.card` (ok / bad tint, `.card-list`, `.card-next`), the selected signal's numbers `table.data` with `.num` columns, the similarity head an `.eyebrow`; *Table of all signals* and Compare objects' statistics `table.data` (CompareObjectsDialog.tsx: one line, marked `L5 D4`); F3's *two runs compared* in the panel: per file the parameters that differ from the baseline file (read-only, follows the panel's choice - no new control). L1's D13 wording (compare / investigate). The old `table.vals.cmp2` rules in index.css are unused now. Pictures `docs/dev/mockups/D4/{before,after}`; e2e test_compare_params (new), test_compare_diff, test_compare_tolerances, test_judge_a_run, test_compare_similar, test_features -k compare/same_flight.
  - [x] D3 Analysis (Create signals) in the new look. Done 2026-11-15: the frame suggestions use `.chipbtn` (the old `.frame-sugs .chip-btn` rules in index.css are now unused - L1 may drop them), the derived list's head a `.ph-count`, its empty state `.empty-state`. No statistics live in this panel, so *pin to at a glance* is the Inspector's (L3, asked). Pictures `docs/dev/mockups/D3/{before,after}`; e2e test_features (create / formula / frame / derived), test_trust_badges, test_missing_choice, test_pyops.
  - [x] D14 Profiles (templates with their at-a-glance numbers and chips). Done 2026-11-14: optional template / workspace fields `glance` ({name, stat, label?}, ≤ 4; stats min · max · mean (plain sample mean) · first · final · range) and `searches` ({q, label?}); `POST /api/runs/{id}/glance` (by name, loose match, unit from the name, shown time; a missing name returned with sig null); the built-in ArduPilot / MAVLink / PX4 templates carry theirs; opening a template merges its own then its parts' (Undo), saving one keeps the session's; `actions.pinGlance / unpinGlance / pinSearch / unpinSearch`; `prefs._validate` drops malformed entries (old templates unchanged). Shown by L3 (strip, signal list chips – asked under L3); *Pin to at a glance* in Analysis comes with D3. test_glance.py, Vitest store/profile.test.ts.
  - [x] D7 One *Checks* view for any file. Done 2026-11-14: the Log panel's place is *Checks* for every open file (rail button enabled once any file is open): a verdict, then tinted cards – Limits (every tab's limits on the file's signals, `/api/limits`), Data quality (`svcore/quality.py`), the log's Health check; tabs Checks · Events (logs) · Parameters (a log's own view; other files F3's list + *compare with* another file) · The file (F1: groups, rates, gaps, units, values at the cursor, click to plot) · Hardware (logs). `components/ChecksView.tsx`, `styles/panels.css`; App.tsx / rail.ts: 4 lines (marked `L5 D7`). The *at a glance* strip's counts are L3's (OverviewStrip) – asked under L3. e2e test_checks_view.py (new); selectors / label updated in test_features, test_navigation, test_event_navigation, test_release_1_21. count_controls unchanged (42 / 105 / 58 / 16).
<!-- end lane L5 -->

## Milestone 33 — clear to a human: the fixes of the fresh review (owner, 2026-11-16). Spec: docs/dev/REVIEW_2026-11-16.md §6; board: TASKS.md "Current state".

- [x] RV1 A drag zooms by its direction (sideways = time, up / down = values, diagonal = a box) - the zoom-mode button, its menu, the Z key and the palette's three zoom commands removed (the owner); the link button says *Link time*, not "X"
- [x] RV2 Checks says what was checked: "no limits set" instead of "0 failed"; the pump demo opens with its limits (S1)
- [x] RV3 A file's name is never squeezed away by its badges (B1)
- [x] RV4 Notices do not cover the data (place, life, the informational ones quieter)
- [x] RV5 Each demo opens what its card promises, with one line saying what to do next (B4, B5, §4.4)
- [-] RV6 Fleet counts airframes, one line per vehicle, no duplicate numbers (B2, B3, B10) - cancelled: the Fleet area is dropped (FL1, owner 2026-11-16)
- [x] RV7 One count of a log's findings (B6: pill / findings chip / report); the line of instructions above the plots shown once, not always (§4.2). Done 2026-11-16: the chip `findingsN` reads "{n} to look at" (the pill's word); `rpLog` names the log's own messages; OverviewStrip `hintShown` stores `ovHintSeen` once shown. test_workflows (chip text), test_less_clutter (closes RV5's demo line before counting: 57 -> 55 controls).
- [x] RV8 Report: one offline page instead of *Make a replay page…* and *Create interactive HTML* (§4.7). Done 2026-11-16: the replay card's button runs the HTML report (`make("html")`, named after the recording without a title, *Open it* in its notice); the bottom HTML button and `makeHtml` / `htmlHint` gone (`reportOther` for PDF / Word); `report.py` the brand footer on every live page; Ctrl+K's compact replay kept. Tests: backend test_replay (+1); e2e test_replay, test_live_report, test_workflows, test_features -k report.
- [x] RV9 Map bar: Camera, Fit, Story always; the rest under one ⋯ (no second row with the Inspector open) (§4.6). Done 2026-11-16: MapBar `extras` (Globe3D's) + Profile + Relation in `.map-more-pop` under `.map-more-btn` (closes on a click away / Escape); `children` stay on the bar (2D: N / track up, back to the object); + − kept beside fit. Tests: e2e test_globe3d, test_height_profile, test_live_report (a `more()` helper), test_map_objects.
- [x] BR1 (owner's idea, 2026-11-16) Position the app as one process: a run -> a group of runs and their recordings -> a sweep's results (README, the docs' home, the welcome screen's three groups). Proposed wording in TASKS.md; waits for the owner's yes. **DONE 2026-11-30 (decided yes, the owner's "close everything, decide"): README (en + he) and the docs' home say it in one line; the welcome screen kept as CC made it (its examples already lead from a recording to Sweeps).**
- [x] RV10 Runs A / B colours further apart; a set point drawn above its measurement (§4.5). Done 2026-11-16: `store.FILE_COLORS` B = #E5677A (rose; teal-green third); TimeChart draws setpoints last (`setpointsIn` order in `aligned`), findSimilarHere reads the drawn order. e2e: test_setpoint_pairs, test_setpoint_style, test_plot_style, test_plot_polish, test_tab_band, test_what_changed, test_round_1112, test_release_1_21, test_compare_diff, test_runs_matrix.
- [x] RV11 Small ones: Space = the same meaning in the app and the report pages (B7); a formula's syntax error at its real position, an unknown function named (B8); *Camera following an object* under Map in Settings (B9). Done 2026-11-16: B7 - the app's Space keyup no longer reaches a focused button (`spaceTaken`), the pages take P for Play as the app (Space = cursor in the app, Play in a page - kept; asked the owner whether to change it); B8 - `formula._syntax_message` / `syntax_message_for` (the typed text, `{names}` kept) / `_unknown_function` (difflib); B9 - SettingsDialog MapSection. Tests: backend test_formula_messages (new, 4); e2e test_space_and_settings (new, 2), test_settings, test_replay, test_features -k cursor/fx.
- [x] SW1 (owner, 2026-11-16) Sweeps: a sweep wrapper - one simulation per set of inputs (one JSON file each, one row back); the inputs as `name: 1,2,5,8:0.1:9` lines (MATLAB-style), a table of rows or the app's round; *How to run* → A wrapper on this PC; the smart-sweep demo runs through it and shows how to run it by hand
- [x] FL1 (owner, 2026-11-16) Drop the Fleet area from the code and every doc; the many-recordings need through *Summarize a folder -> Sweeps* (a clear way in from Sweeps, the example folder as a Recordings demo card) and the rows' recordings opened together in Recordings (plan: TASKS.md Current state). Done 2026-11-16: app/fleet.py, routes/fleet.py, FleetPanel, the area, its strings (i18n/liveAndFleet.ts -> live.ts), styles, tests, tutorials and docs removed; `svcore.summary.read_measures` / `folder_measures` (a folder's measures.json, also the CLI), the summarizeFolder job falls back to it, `GET /api/summary/folder`; `folderSummary.ts` (summarizeFolder / fromFolder / openRecordings - the one way, used by the Runs matrix, Sweeps' Data and empty screen, the card, SetDetail); `ui.matrixFolder` (the Runs matrix defines on the folder's first file, saves measures.json there); RawTable ticks + *Open n in Recordings*; examples/folder_of_flights + measures.json, card `folderOfFlights` (open "summary"); tools/make_folder_example.py. e2e test_folder_of_recordings (new, 2).
- [x] SF1 (owner, 2026-11-16) Sweeps: one flow of five steps; *Send runs* in the side panel (what varies, scenarios, how to run - no outputs / goal for round 1); the first results open the usual flow (Columns, Goal, Results); the loop in Next runs once a goal exists; Clear everything closes the study (spec: TASKS.md Current state). Before SW2. Done 2026-11-16: `setup.readiness` missing = params / range / command, `hasGoal`, `setupDone` 3 parts; SetupView = Send runs (1 what varies, 2 scenarios, 3 How to run - RunHow moved from Next runs -, a sticky *Send round 1* card = loopAction next, saved first); `studyStore.showStudyFile` (the navigator's rounds and the first results), `firstResultsIn` (round 1 finished, no table open: its file opened as the study table, shown when on Send runs, marked seen); `applyStudyTable` - a study naming no output: every other number = output, run_id = id; RunPanel `LoopGoal` (linked table: its Goal step; else rank by / smallest-largest / must hold), above the proposal while missing (NextRunsView `lead`); LoopSection Next round / Until converged need a goal; Clear ▾ › Everything closes the study file too (one Undo restores it). Tests: Vitest setup.test (+1); e2e test_sweeps_workspace (start from nothing, runs first -> round 2 + Clear, one flow; the Open menu list fixed for FL1), test_study_loop.
- [x] SW2 (owner, 2026-11-16) Sweeps: investigate chosen scenarios on demand - open several rows' recordings together in Recordings, or *Run again with recording* (the same inputs + `"record"`: the simulation writes its time series; the demo's sim.py too), then open them (plan: TASKS.md Current state). (a) done by FL1 (ticked rows -> *Open n in Recordings*). Owner's answers (2026-11-16, chat): (1) which runs record is a **rule set in advance**, default *no recording*; (2) a simulation file takes **one run**, the wrapper **a parameter set** - choose accordingly; (3) the re-runs are **chained**, then a notice says a run is **ready to load** (not opened by itself); (4) a re-run whose summary row differs from the original is **loaded as another layer of results**. **CLOSED 2026-11-30: (a) done by FL1; (b) as a recipe with today's placeholders - docs/launcher.md *Run the interesting ones again, with a recording* (`"record": "{{round_dir}}/record/{{run_id}}.csv"` in the template, the re-run list, Open n in Recordings). The chained rule and merged statistic files were not built: a second runner and a new file contract for every simulation.**

## Milestone 34 — the window back to the data, one way for each thing (owner's review, 2026-11-16). Board: TASKS.md "Current state". This round adds NO features: no new ways to run, formats or demos; SW2 (b) is not started.

- [x] FR1 Plots take the window. The plot card's header and legend share one row when they fit; a plot with one signal does not repeat its name as title and chip; "PLOT n - ACTIVE" is removed (the ring stays); the time axis shows its unit. Done when: on the ArduPilot demo at 1440x900, Inspector closed, the summed area of the plots inside their axes (.u-over) is at least 35 % of the window (21 % today) and an e2e test measures it; the same test passes in Hebrew and in dark; test_plot_polish, test_plot_menus, test_tab_band, test_overview_strip and the files of views that gain space are green. Code done 2026-11-16 (32.4 % alone; the 35 % with FR2's rows - ticked there): PlotView - the eyebrow (`plotActive`) and `.head-break` gone, `.plot-head .legend` flex-basis auto (shares the row when its chips fit), the head 28 px, a lone line's repeated title not shown (`titleShown`; *Rename the plot…* in the plot's menu then); TimeChart - time axis `xAxisSize()` 22 px (was 34) with the unit after its last number (`chartUtil.timeTicks`, `timeAxis.timeUnitOf`: the column's unit through the Time axis conversion, none when files differ), value axis ticks 4 px (gutter 82 -> 74), top padding 6. Callers read: .plot-head (TimeChart's sel-slot, PreviewPlots' own head, tools/make_readme_media EX_NO_TEXT), reportGutter / useGutter (Spec / Envelope share the column's gutter - unchanged), test_features V05 (renames an empty plot: title still there). Tests: e2e test_plot_room (new), Vitest chartUtil. Ticked with FR2: 36.3 % measured (test_plot_room's floor 35).
- [x] FR2 One row above the plots. The demo line, the run at a glance, Auto flags and the mode band take at most two rows by default. A demo's line changes to its next step, or goes away, once its button was pressed. Done when: on the ArduPilot demo the first curve starts no lower than 200 px from the top of the window; after "Open Checks" the line no longer offers "Open Checks"; e2e for both; old sessions open unchanged. Done 2026-11-16: OverviewStrip - the automatic flags are drawn on the strip's first lane (`.ov-flags.over` inside the first `.ov-row`; a file with no lane keeps the flags' row and its label); while a demo's line is up the strip's head (`.ov-head`: the run at a glance, +, ×) is not drawn and comes back when the line goes (`demoGuide.demoLineUp` - the one rule DemoGuide and the strip share; App no longer repeats it); DemoGuide - after its button a step with a `done` text shows it, any other line closes (was: kept offering the same button). Nothing saved changed (`overviewRows`, prefs): old sessions open as before. Callers read: demoGuide state (Welcome.openExample, ui slice), `.ov-head` users in e2e (test_tab_band closes the line before the strip's ×), tools/make_readme_media (guards with count). ArduPilot demo: first curve at 184 px (was 271), rows above the plots 2 (were 4). e2e: test_plot_room +3.
- [x] FR3 Cursor labels off the curve; double-click plots a signal. The two cursors' labels sit in the axis margin or above the plot, not on the data. A double-click on a signal in the list adds it once (today it adds and removes). Done when: in the "Find out what went wrong" demo after "Put the cursors there", no label box overlaps the plot area between the cursors (e2e checks the boxes); a double-click on an unplotted signal leaves exactly one new legend chip (e2e); a single click behaves as before. Done 2026-11-16: TimeChart.drawCursor writes the cursors' times in the time axis' margin under the plot (one cursor: centred on its line; two: each on the outer side of its line) - `chartUtil.flag` takes a placement and returns its box, the layer keeps the boxes in `data-flags` (CSS px) for the tests; the values beside the curves (*Values on the plot*, off by default, the user's choice) are unchanged. DataPanel: the second click of a double-click does nothing when the signal is already in the active plot. Callers read: flag (drawCursor, drawValues; sweeps/groups.ts' flag is another function), the signal row's onClick (Ctrl / Shift / Alt paths unchanged), actions.toggleSignal (AnalysisPanel's own button unchanged). e2e test_cursor_labels (new).
- [x] FR4 One colour rule for two runs. Wherever one plot holds the same signal from two or more files, each line takes its file's colour (A blue, B rose...), in every way such a tab is made (Compare tabs, the sim-against-flight demo, templates over several files). Find why the sim demo colours by signal and remove that second path. Done when: in the "A simulation against its flight" demo every line of A is the file's blue and every line of B its rose, matching the A / B badges; a Vitest case covers it; a colour chosen by hand and a saved session keep their colours. Done 2026-11-16. Why the sim demo coloured by signal: templates.ts had its own same-signal test (the exact name after the file id) - the model's `ATT.Roll` and its log's `ATT.Roll [deg]` never matched, so every line got the next palette colour. Removed: that second path (`byFile` in applyTemplate); now one rule, `selectors.colorByFile` with one key `sameSignalKey` (the name without the file and without a trailing unit - `units.withoutUnit`, which DataPanel's `nameOnly` now is too), used by: applyTemplate (Compare tabs, templates over several files, the demo; a colour the template gives is kept), a signal joining its namesake (`sameNameByFile`: a colour not from the automatic palette nor the file's - set by hand - stays), *Colour by file* in the plot menu, CompareTable's plot (was palette by order), showSegmentPlot's fallback (the file's colour). ComparePanel's runColor already was the file's. Saved sessions keep their stored colours (nothing recolours on open). Tests: Vitest sameColour.test.ts, e2e test_file_colours.
- [x] FR5 A folder of recordings reads as recordings. A Sweeps table made by "From a folder of recordings" shows the steps Data -> Columns -> Limits -> Results; "Send runs", "Next runs" and the words "sets hold" are not shown for it; the status line counts recordings. The welcome demo opens with a next-step line and its answer is pointed at (X8-A's vibration: 18 -> 67 over six flights). Done when: the "A folder of recordings" demo shows no text about sets, sending or next runs; its line names the copter and has one button that shows it; test_folder_of_recordings and test_sweeps_flow are green; a results table and a study behave as before; en + he. Done 2026-11-16: `Study.recordings` (UI only, not saved - neither are the handed-over rows) set by `openRows` (its two callers: folderSummary.summarizeFolder and RunsMatrix - both tables of recordings); `isRecordings` = it and no study file open. Read by: FlowNav / StepFoot (`flow.flowSteps`: Data, Columns, Limits, Results - no Next runs), Navigator (no Send runs; the list's column *recordings*), SweepsStatus (*n recordings*, *n of N within the limits* only with limits), ResultsSide (no *Next runs suggests where*). The words: one mechanism - `i18n.Words` (a context of key -> key that useT reads), given by SweepsArea with `RECORDING_WORDS` (sweeps/i18n.ts: 18 keys, en + he) while such a table is shown. The demo: DEMO_STEPS.folderOfFlights (`area: "sweeps"` - its line is drawn in Sweeps, the recordings stage leaves it out), started by Welcome.openExample after the summary; *Show X8-A* asks the Data table (`rawAsk`, UI only) to sort by vibration_max descending and tick X8-A's rows (its six flights, 18 -> 67), then says *Open 6 in Recordings*. e2e: test_folder_of_recordings +3 (en + he; a results table keeps 5 steps and Send runs).
- [x] FR6 Sweeps: the answer in words, three equal starts. At convergence the loop's page writes the best set in words (Kp = ..., Ki = ..., Kd = ... and its value). The empty Sweeps screen offers three equal buttons - "I have results", "Start from nothing", "A folder of recordings" - with the examples under them. Steps 2 and 3 of a study with tables do not read "needs a table". The status line does not say "1 tables" with none open. The "Send runs" design of SF1 stays as it is. Done when: after "Run until converged" in the smart-sweep demo the page contains the three gains as text; each of the three starts is one click from the empty screen; test_study_demo, test_study_loop and test_sweeps_workspace are green; en + he. Done 2026-11-16: `LoopAnswer` (components/sweeps/LoopAnswer.tsx; the existing BestSet.tsx is another thing) - the best set as "Kp = …, Ki = …, Kd = …" and its value, a sentence once converged; used by the demo's loop (RunPanel.DemoControls) and a study's own (LoopSection - it replaced the strip's inline best). The empty screen (SweepsWelcome): three equal cards `.sw-way[data-start=have|nothing|folder]`, each one `.sw-start` button - *I have results* (opens a results table, as *Open a table* did; Send runs is filled from it when opened), *Start from nothing* (`startFromNothing`: Send runs at once), *A folder of recordings* (`fromFolder`) - with the examples under them (example table, two sweeps merged, three drones / the converging demo / the folder demo); New study… stays in Open ▾ and Ctrl+K; the old two cards' strings removed. FlowNav: a study with tables and none open says *open one of its n tables (Data)* (`flOpenOne`), not *needs a table*. SweepsStatus: *Study: name · 1 table / n tables · none open*. SF1's Send runs unchanged. Tests: test_study_demo +2 (en / he), test_sweeps_workspace +2 (its _new_study helper goes through Open ▾), test_calm_screen and test_sweeps_flow follow the new labels.
- [x] FR7 One formula evaluator. svcore/sweep/derived.py and svcore/sweeps_common.py evaluate through the whitelist of svcore/formula.py (extended with what Sweeps needs: if, in, text, bins, rank, pct) instead of walking the AST themselves. Every caller read first and listed in the task notes. Done when: one module owns the AST whitelist and the other two import it; every existing formula test passes unchanged; a new test proves that a name refused by one (__import__, an attribute, a dunder) is refused by all three entry points; mypy clean. Done 2026-11-16. One module owns the AST whitelist: `svcore.formula.check(tree, rows=…)` - the nodes, operators, constants, calls and no name with __ (anywhere), for a signal formula (`parse`, unchanged messages) and a Sweeps row formula (`parse_rows`: text in quotes, in / not in, lists, `if(` read as `_if(`, `ROW_FUNCTIONS` incl. where, between, contains, text, bins, rank, pct, col); `split_and` / `margin_of` (a constraint's parts and margins) moved there from sweeps_common. derived.row_formula parses through parse_rows (FormulaError -> DerivedError "Formula: …") and only gives values (its FUNCTIONS asserted equal to ROW_FUNCTIONS); sweeps_common no longer imports ast. Closed a gap: a dunder name was read as a column of that name. Callers read (all unchanged): formula.evaluate / parse / FUNCTION_NAMES / syntax_message_for - conditions.py, transforms.py, analysis.py; row_formula - routes/sweep.py (preview, new column), sweep/evaluate.py (new columns, goals), sweeps_next.py (constraints of the next runs), sweeps_common.py (check, objective); _BIN / _CMP / bool_op - derived.py. Tests: every existing formula test unchanged and green (test_sweep_formula, test_formula_messages, test_sweeps_common, test_sweeps_next, test_sweep, test_conditions, test_backend, test_missing_policy, test_sweep_table_tools); new tests/test_one_whitelist.py (__import__, attributes, dunder names - also as a real column -, subscripts, lambdas, keywords, generators refused by formula.evaluate, row_formula and sweeps_common.check). mypy clean.
- [x] FR8 The handoff reads in five seconds. "Current state" in docs/dev/TASKS.md becomes a table of what is open (task, status, next step) of at most 30 lines; finished history moves to the Log or stays in git. Done when: the section is 30 lines or fewer and a reader can name the next task from it alone. Done 2026-11-16: the section is a 12-row table of open items (19 lines); SW2 (b) and BR1 kept whole under "Open specs"; the history in git (the Log names the commit).

Decisions, not code - ask the owner before doing any of these:

- [-] FR9 (ask) Run quick_check and the short e2e list in CI on every push to main (today CI is manual). Owner (2026-11-16): not now - CI stays manual.
- [x] FR10 (ask) Take frontend/dist and site/ out of git and build them in the release job; this changes the installer and pip builds and removes the "no build in a parallel lane" rule from CLAUDE.md. Owner: yes (2026-11-16). Done 2026-11-16: `frontend/dist/` and `site/` untracked and ignored (site/ was a committed MkDocs build nothing read - docs.yml builds its own for Pages; build.yml already built the UI before every package and the wheel). run.py: one rule, `ui_is_current` (its stamp in frontend/dist names the sources, or a hand build newer than every source) - the git-history check (`committed_dist_is_current`, `_git`) and `.local-dist` removed; a fresh clone builds on the first start, and says what to do without Node.js. build.bat / build.sh / make_windows_portable build the UI when it is missing. CLAUDE.md: the "no build in a parallel lane" rule replaced. Docs: install, development, CONTRIBUTING, the PR template, ci.yml comment, TASKS Releasing / practical notes. Tests: backend test_launcher rewritten (fresh clone, hand build, --no-build, no npm); a fresh-clone start checked by hand (built, served).
- [x] FR11 (ask) Cut the welcome cards from eleven to six, the rest under Help -> Examples. Owner: "six is ok but one of them needs to be a Sweeps example" (2026-11-16). Done 2026-11-16: `Welcome.FEATURED` = ardupilot, investigate, simVsFlight, twoFlights, folderOfFlights, smartSweepDemo (the Sweeps one), in that order, still grouped Recordings / Sweeps; a line under them points to Help → Examples, which already listed every example (the TopBar menu, unchanged). Callers: tests click cards by `data-example` - one helper `test_features.open_example` (card, else Help → Examples) used by 12 e2e files; tools make_readme_media / make_demo_video / count_controls open the moved ones from Help. Docs: GUIDE en + he, command-line, features. Open: the welcome picture (38_welcome_cards) shows eleven - retake with the release's pictures.
- [x] FR12 (ask) Rename the e2e files named after rounds (test_release_1_21, test_round_1112, test_owner_notes_1_20) by the feature they cover, and update docs/dev/E2E_MAP.md. Owner: yes (2026-11-16). Done 2026-11-16: `test_release_1_21` -> `test_tuning_tools` (filter review, step response, Hardware tab, Compare's time tolerance); `test_round_1112` -> `test_map_places_story_export` (all the Map: export, hidden objects, flat map, places, icons, the 3D page, the story); `test_owner_notes_1_20` (four unrelated features) split into the feature files: test_plot_polish, test_name_tree, test_map_objects, test_sweeps_flow. Tests unchanged; references updated (E2E_MAP top note, tools/make_live_report_media). The Log keeps the old names of its time.

End of the round: `npm run build`, the whole e2e suite, quick_check; the Log says which e2e ran. The version is not updated - the owner tags.

## Milestone 35 — 1.29.0: Sweeps - exact numbers and the whole table drawn (owner, 2026-11-17). Board: TASKS.md "Current state".

On a big table Sweeps drew a random sample of the runs (above 50,000) and several things the user sees or does were computed from that sample without saying so. Decided with the owner (2026-11-17): HiPlot's approach in our own code (not the hiplot package: unmaintained, no RTL / themes / groups) - every row sent to the page once up to a cap set in Settings, filtered there, drawn progressively; above the cap a sample of the rows the filters keep, said on screen; every action that turns the brush into a result is resolved by the server on the whole table. **An owner-approved exception to CLAUDE.md's "the UI receives decimated data only", for the Sweeps tables (owner, 2026-11-17).**

- [x] FT1 Correctness: the brush of All runs resolved on the whole table. Keep, Exclude, Save as group and Export shown in All runs send a selection description and the server resolves it on every run - no set or row list collected from what is drawn. Done when: a guard test runs the flows with the cap forced tiny (300) and with none and gets identical results (sets kept, runs exported, counts); e2e on a 200,000-row table: a brush on a run's own columns -> Keep keeps exactly the right sets, Export shown writes every matching run; Parameter sets behave as before. Done 2026-11-17: `svcore/sweep/select.py` (`run_mask`, `selection`: the filters on the runs' columns, a text column's by its labels, numbers compared as Float32 like the page, plus the sets the page shows) - one function for `/api/sweep/select` (new: the sets and the count) and `/api/sweep/export-rows` (`select`: the runs a description selects). The page: `sweeps/selection.ts` (`describeRuns` / `runSelection`: Show, the keep / exclude steps, hidden groups and the per-set columns #set / #holds / #group decided over every set - exact, the answer has every set; the other filters sent; `saveBrushGroup`). ResultsCenter's Keep / Exclude / Export shown and GroupsPanel's Save as group use it in All runs; Parameter sets keep the page's own (exact) path. Save as group in All runs with a filter on a run's own column (a scenario, an output per run) saves the sets the server finds, frozen - a live rule is over the sets and could not mean "has such a run"; a brush on parameters only stays live as before. Category codes now come from the whole column (`encode(values, whole)`, `category_labels`: FT3 needs it; the labels are the same as before for an unsampled column). `RUNS_MAX` in routes/sweep.py (the cap of All runs; FT3 makes it the Settings value). Callers read: narrow (ResultsCenter only), exportRows (ResultsCenter; RerunList / ReportDialog use sets), saveGroup (GroupsPanel; tests), encode (every route that sends columns - the labels of an unsampled column unchanged), run_rows (evaluate). Tests: backend test_sweep_select (selection = brute force, codes from the whole column, the tiny-cap guard); Vitest selection.test.ts; e2e test_sweeps_big_table (new, 200,000 rows; `__svSweeps.filter` sets an exact brush).
- [x] FT2 Drawing: ParallelPlot in layers, progressive. Two canvas layers - background (lines not kept, drawn once per data / axes / zoom / filter end, itself progressive) and foreground (kept lines) - drawn in chunks per animation frame, cancelled when the inputs change; hover and the picked line on a third small layer; while a brush is dragged only the foreground is redrawn; lower alpha when many lines are kept. Done when: measured in the real app (Playwright, 200,000 rows, DPR 1 and 2): time to the first picture, the full picture, the brush's response, the longest frame - written in the task's Log; no frame over ~50 ms while brushing. Done 2026-11-17: ParallelPlot - the lines left out and the lines kept are drawn into two detached canvases (`lineLayer`), 500 lines a stroke, ~6 ms a frame each (`sweeps/progressive.ts` `runProgressive`: the first frame at once, cancelled when its inputs change; `flush` - a 1-pixel read after each chunk - because a canvas only records strokes and draws them when shown, so without it the budget measured the recording and the frame that showed it was long), in a fixed shuffled order (`drawOrder`) so a part already looks like the whole; the one canvas on screen (tests and tools still find `.pp canvas`) puts them together under the overlay (axes, histograms - now worked out once per filter -, filters, the brush, the open set, hover), which alone is redrawn on hover and while a brush is dragged (a brush changes the filters only when released, as before). The lines left out are drawn at any number now (they were skipped above 60,000); alpha 0.06 above 100,000 kept lines; above 20,000 lines the layers are drawn at 1 px per CSS pixel (DPR 2 cost 4x for no visible gain at that density). `canvas.dataset.drawing` = 1 while lines are being drawn (the measurement reads it). Found on the way: `groups.setIds` was worked out for every set on every filter change through a default parameter (~100 ms at 50,000 sets) - now kept per answer (WeakMap). Measured with `tools/measure_sweeps_plot.py` (new; numbers in the Log). Callers read: ParallelPlot is used by ResultsCenter and RawPlot (props unchanged); setIds' callers read the array only.
- [x] FT3 Data and the cap. /api/sweep/raw and the runs of All runs send every row up to the cap (Settings: *Most lines to draw*, default from FT2's numbers, raisable to no limit with a warning); above it the server filters the whole table and samples from the rows kept (plus a little background), the picked run / open set always in; counts ("n of N") always of the whole table, from the server; the sample said in the Data step too. Done when: backend tests (whole-table counts, the sample from kept rows, the same category codes between requests, the picked row always in); e2e: exact "n of N" after a brush, the sample hint above the cap and gone when the filter is narrow, raising the cap draws more lines; old settings files open. Done 2026-11-17: Settings → Working → *Sweeps: most lines to draw* (`sweepLines`, ui slice + settings.ts; 50,000 / **200,000** (default: FT2 measured the full picture in 2.4-4.5 s without a graphics card) / 500,000 / 1,000,000 / No limit (0) - above a million or no limit the hint warns about time and memory); an old settings file has no `sweepLines`: the default. Backend: `select.sample_rows` (every row up to the cap; above it the rows the brush keeps - all when they fit in 90 % of the cap, else a sample, one run of each set first - plus 10 % background (`BACKGROUND`), plus the picked run / the open set's runs), `select.frame_mask` (the Data step's filters on the table as read); `run_rows(..., keep, must_sets)`; `/api/sweep/evaluate` (runs) and `/api/sweep/raw` take `cap`, `select` / `pinned` / `picked` and answer `cap` and `kept` (the whole table's count); a text column's labels from the whole column, kept per table version (`_encode_part`, `t["cats"]`); `RUNS_MAX` (the default when a page sends none) 200,000. The page: `state.drawOf` (the cap, `runSelection`, the open set and their key) with `evaluate`, and `refreshRuns` - All runs above the cap asks again 250 ms after the brush, the open set or the cap change (only `answer.runs` is replaced); RawPlot asks `/raw` with the cap and, above it, again for its filters and picked run; the count is the server's above the cap (shown as … until the answer for the brush now arrives, `data-exact`), the page's own below; `swSampled` says *a sample of those the filters keep* and shows only while kept runs are left out of the drawing. PlotToolbar's `shown` may be null (waiting). Callers read: sweepApi.raw (RawPlot only), sweepApi.evaluate (state.evaluate, refreshRuns; split.ts asks sets only), Answer.runs (modeColumns, SweepsArea), Settings rows. Tests: backend test_sweep_select +2 (the sample from kept runs, the count, the open set, cap 0; raw: kept rows all drawn, picked row in, labels the same); e2e test_sweeps_big_table +1 (Data step: the hint at 50,000, exact count after a drag, No limit draws every kept run) and the All runs test now sets the cap in Settings and checks the exact count and the hint going away.
- [x] FT4 The HTML export of a table / the report's plot: every row up to the cap inside the file, drawn the same progressive way. Done 2026-11-17: `/api/sweep/export-table` (html) and `/api/sweep/report` (raw plot) take `cap` (`_drawn`: every row up to it, a sample in table order above it; was a fixed 50,000 sample); the Data step's export sends the Settings value. The page's script (`sweep_report._PAGE`, also the report's plot of the sets): the lines in two layers (left out, kept) drawn ~8 ms a frame in a fixed shuffled order with the same flush, put together under the axes, filters and the brush - `show()` alone while a brush is dragged, `refilter()` once on release, `layers()` on zoom / pan / colour / resize; each column's range worked out once (`range`; it was scanned for every point of every draw); `#cv[data-drawing]` as in the app. Tests: backend test_sweep_select +1 (rows in the page by cap); e2e test_sweeps_big_table +1 (No limit: the 200,000-row page draws to the end and counts every row); test_sweeps_flow / _charts (their HTML exports) green; a brush on an exported page checked by hand (12,000 -> 5,607, no script error).
- [x] FT8 The rule and its guard (owner, 2026-11-17: "in analysis it is critical to see every point - a skip can hide the problem"; the rule is in CLAUDE.md). `tests/e2e/test_needle.py`: one extreme point / one short spike in a big recording or table, checked to be drawn - in the pixels or the drawing's own record - in the time plot, the X-Y plot, the 3D plot, the Sweeps parallel plot (Data step, Parameter sets, All runs), the histogram and the scatter of Charts. Done when: every view passes (each fix below turns its test green). Done 2026-11-17: backend tests/test_needle.py (7) and e2e tests/e2e/test_needle.py (2); the Charts' part is FT6.
- [x] FT7 X-Y and 3D plots of a long recording keep every excursion: `analysis.xy_pair` and the 3D track thin by a plain stride (16,000 / 20,000 points) - replaced by extreme-keeping thinning along the path (per chunk of samples: the first, the last and the samples of min / max x and y, in time order), again at the new resolution when zoomed. Done when: the needle test of X-Y and 3D passes; a 1-hour 400 Hz log draws as fast as today (measured). Done 2026-11-17: one function, `svcore.decimate.path_thin` (and its twin on the page, `frontend/src/thin.ts` `pathThin`), used wherever a path or a trace was thinned by a stride - found by searching the backend and the UI for strides, `linspace` picks and `% step`: X-Y (`xy_pair`: Y aligned on every sample of X first, then thinned on both), the 3D plot (`xyz_track`), the map's object track (`track_of`: on latitude, longitude and height - every jump kept; the other signals then put on the samples kept), the objects' value / error traces (`objects._thin`), the Monte-Carlo envelope (its min / max band from every sample of every run, not only those at its 2,000 grid points), the 3D globe's drawn track and its fit-to-view (Globe3D), the 2D map's receiver fixes (GeoChart), What changed's sparklines; `relation.errorAlong` computes its median / 95th percentile on every sample of the track it has (it took every n-th), only the drawn rows thinned keeping the largest errors. `stride_decimate` removed (no caller left). Not changed (already keep extremes or are not pictures of data): time plots and spectra (min/max per pixel), the spectrogram (max per pixel), Compare (all samples, C1), the clusters' 20,000-set limit (said). Measured, 1 hour at 400 Hz (1.44M samples): X-Y 19 ms (was 1), 3D 42 ms (was 26), envelope of 6 runs 164 ms (was 69) - each well under a frame of the request it serves. Tests: backend tests/test_needle.py (7: time plot, X-Y, 3D, map track, objects' error, envelope, path_thin), Vitest thin.test.ts; e2e (maps, 3D, objects, relations, What changed, aligned plots, features, less clutter) 208 green.
- [x] FT6 Exact Charts in All runs: the histogram counts, box statistics and correlations of the runs computed by the server on every run the brush and Show leave (one endpoint over `run_mask`); the scatter drawn as density + every point of a sparse cell (as FT5). Parameter sets' charts are exact already. Done when: the needle test of the histogram and the scatter passes above the cap; a test compares the server's counts with numpy on the whole table; the *sample* hint above Charts (swChartsSampled) goes. Done 2026-11-17: `/api/sweep/run-charts` (the brush, the sets the pane shows - keep / exclude steps, hidden groups, its group -, the colour series as the density's) answers per pane, on every run: `hist` (counts per series over the scope's range; a text column per label), `box` (per series; the points beyond the whiskers - the furthest out on each side when there are more than 200), `corr` (coefficients, the diagonal histograms, each cell's 40 x 40 counts + its sparse points), `history` (the runs in table order, min/max per pixel as a time plot - every peak - and the best so far), `scatter` (120 x 120 cells over the whole table's domain + the sparse cells' runs with their size and colour values). The page: `sweeps/runCharts.ts` (`useRunCharts`: only in All runs when not every run is on the page - else the charts work it out as before; asked 150 ms after a change, the previous answer kept until the new one); Histogram, BoxPlot, Matrix, History and ScatterPanel use it; the Matrix's cells no longer draw every m-th run (also with every set on the page: above 3,000 a cell is 40 x 40 shades + the rare points, below every point); the lines pane gets the density (with a group of its own above the cap it says to use Show: that group - its runs are not all on the page). `swChartsSampled` removed. Tests: backend test_sweep_select +2 (every count against numpy, the needle in the box's outliers and the scatter's points; a group and a brush; history keeps the peak); e2e test_sweeps_big_table: the histogram's bars add up to the 200,000 runs with a sample and with density.
- [x] FT5 Density drawing of the parallel plot above the cap - **the default** (owner, 2026-11-17), the sample kept as a choice in Settings (*Above the cap: density (every run) · a sample*). The server counts, per pair of adjacent axes, the runs through each pixel cell (kept and left out apart, a colour group each), the page draws the cells as shaded bands, and the runs in sparse cells (outliers) one by one; filters stay exact (server); zoom / resize asks again at the new resolution. Done when: the needle test of the parallel plot passes above the cap (Data step, All runs); the counts match; brushing stays smooth (measured like FT2); old settings files open (the default: density). Done 2026-11-17: server - `svcore/sweep/density.py` `parallel` (per pair of neighbouring axes the runs per cell pair, kept by colour series and left out apart; every kept run in a cell pair of at most 3 runs - the outliers - returned to draw as a line, the threshold lowered when that is more than 20,000), `domain` / `axis_cells` (each axis cut as the page's scale cuts it: a text column by its labels, a category / ordinal number axis by its values, linear / log in 64 even cells over the whole table's domain - arithmetic, not a search: 1M runs x 12 axes in ~0.3 s); `/evaluate` (runs) and `/raw` take `over` (density | sample), `axes` [{column, scale}] and `colour` ({column} a text column, or {sets} a code per set for a flag / the groups) and answer `density` + the outliers' and the open set's / picked run's rows as lines; every number column comes with its `domain` of the whole table (`_domain_of`; labels and domains kept per table object - `_kept`, dropped with the table: an id used again starts empty). Page - Settings → *Sweeps: above it, draw* (`sweepOver`: Every run (density) - default - / A sample; an old settings file: density); `Col.domain` → `makeScale` builds an axis from the whole table (it was the runs received: an outlier missing from a sample shrank the axis); the scoped columns keep their own range when every run is on the page (Keep still rescales as in HiPlot); `drawOf` / RawPlot's `spec` send the axes and the colour (`selection.axesSpec`, `colourSpec`) and ask again when they change; ParallelPlot draws `density` as bands under the lines (grouped by colour and 6 shades of log(count), each group one stroke, in the progressive layers; the left out grey in the back layer) and its axis histograms from every run's cell; `data-density`, `data-shown` = the whole table's count; the hint *Every one of the N runs is in the picture…* (`swDensityHint`). A new picture keeps the previous one on screen until it arrives (the count shows … meanwhile). The density is one colour when the colour is a number column (the outliers keep their colours). Callers read: ParallelPlot props (ResultsCenter, RawPlot), makeScale (every Sweeps axis: sets mode has no domain - unchanged), scopedColumns, drawOf / refreshRuns, Settings. Tests: backend test_sweep_density (4), test_sweep_select +2 (density: every run counted, the needle a line, the open set's runs, domains; raw) and the tiny-cap guard also in density mode; e2e tests/e2e/test_needle.py (the needle in the pixels: Data step and All runs; A sample said), test_sweeps_big_table now asks for *A sample* where it tests the sample.
- [x] FT9 Filters remember the tab they were made in (owner, 2026-11-17: yes, in 1.29.0). A filter made in **Parameter sets** acts on sets: on a parameter it is the same in both tabs; on anything per set (an output's mean / worst case, the goal, a condition's margin, rank, score...) it keeps sets - in **All runs** it shows **every run of the sets it keeps** (today it is applied by name to the runs' own values, or ignored when All runs has no such column - unsaid). A filter made in **All runs** acts on runs; in Parameter sets it keeps the sets with at least one run that passes (the rule Keep in All runs already uses). A chip above the plot says what applies across tabs ("Sets: mean error <= 5 -> 3 sets, all their 300 runs" ×). A **holds axis by default** when the goal has conditions, reading ✓ holds / ✗ fails. Done when: backend test (a sets filter on an output -> every run of those sets, exact counts), Vitest (a filter made in one tab carried to the other), e2e (filter an output in Parameter sets -> All runs shows all runs of the kept sets, exact "n of N"; back again); old studies open (their filters: made in Parameter sets); Keep / Exclude / groups / Export / the density and Charts requests use the same resolution (selection.ts `runSelection`, svcore/sweep/select.py). Notes: TASKS.md "FT9 notes".

## Milestone 36 — 1.29.1: steadier under load, a smaller download, a cleanup (owner, 2026-11-18). Board: TASKS.md.
- [x] CL2.1 The examples' recordings written by code on first use (svcore/example_data); the packages carry none.
- [x] CL2.2 Heavy computations a few at a time (app.common.heavy, SV_HEAVY_JOBS); the store's lists and new signals' names safe under concurrent requests (test_concurrency).
- [x] CL2.3 The template library's races (the latest reload wins, the note after the binding, a failed binding).
- [x] CL2.4 routes/sweep.py split (sweeps_templates, sweeps_report); unused imports; ROADMAP reconciled; test_globe3d's readout test made exact.
- [x] CP1 Copy a plot or a tab for a Confluence page, every sample interactive (owner, 2026-11-18: his HTML macro is on; a 4 MB page in the macro stalled his editor; then: "all the resolution, interactive"). The page with every sample (app/report.py build_clip_page: the report's page, the raw samples as the finest zoom level after the min/max ones) is saved and dragged onto the Confluence page (an attachment); the macro gets build_clip_macro's few lines: fetch /download/attachments/<ajs-page-id>/<name> into an iframe srcdoc (isolated; found by place, so one copy pasted twice works; a message when not attached). build_clip_static: picture + statistics + notes, inline styles (text/html). /api/export/clip; frontend/src/clip.ts; the plot's ⋯ menu, the tab's right-click menu, Ctrl+K. Tests: backend tests/test_clip.py, e2e tests/e2e/test_confluence_copy.py (a stand-in Confluence page serving the attachment). Measured: 2,000,000 samples = 35 MB attachment, shown in ~3 s, zoom to single samples. Also: negative numbers in a Hebrew report's table read left to right.
- [x] CP2 Copy a line / a whole plot to another plot (owner, 2026-11-18): layout.copyPlotInto (an empty target becomes a clone with the target's id; else mergePlotInto keepSource); dropSignal across tabs; the plot's ⋯ *Copy to…* (other plots, New plot on this tab, New tab - movePlotToTab copy), Ctrl+drop of the ⠿ on a plot, the chip's *Move to plot* / *Copy to plot*. Tests: movePlots.test.ts, e2e test_move_plots.py::test_copy_plot_and_a_line_to_another_plot.

## RE1 - 1.31.0: the report as a document you write (owner, 2026-11-18). Design: docs/dev/REPORTS.md.
- [x] RE1.1 MVP (1.31.0; the syntax simplified to [[tab.plot]] and {{ max(Roll) }} by name): the report screen, Markdown, fields stat / table / plot / tab / notes / meta, broken references, `ws.report.doc`, the default document (the side panel absorbed), HTML / PDF / Word by one path.
- [x] RE1.2 The investigation in the text: conditions (when=, stretches, holds), formulas, variables, findings, process / verdict; the Insert list with drag, *Add to report* (plot, tab, Ctrl+K). Not done: chips over the text (plain textarea).
- [x] RE1.3 The document in a template, applied to a new recording: done in 1.32.0 (RE2: `report` in a template, signals by name). Left: the CLI batch makes it. **CLOSED 2026-11-30: the CLI batch (`signalviewer-cli report --template`) makes the template's report per file (HTML / PDF / Word); the written document's `{ }` / `[[tab.plot]]` resolver stays in the page - porting it to Python duplicates it for a batch the app already does per file. Not built.**
- [x] RE1.4 Math, callouts, page breaks: done in 1.31.0. Left: the outline, figure / table numbering. **CLOSED 2026-11-30: the outline is [[toc]]; figure / table numbering is LaTeX's (RE3: \caption numbers them) - in Markdown, not built (captions say what a figure is).**
- [x] RE1.5 Markdown + images export; Copy for Confluence of the document. **CLOSED 2026-11-30: the text is Markdown in the editor (copy it), the LaTeX zip carries the text and every picture; Confluence: a plot or a tab is sent / copied (CP1-CP4), the HTML export is one file a page attaches. A whole-document converter to Confluence's storage format not built - a second page writer for little gain.**
- [x] RE1.6 Sweeps results as fields (a snapshot, refreshed when the study is open). **CLOSED 2026-11-30: superseded - the Sweeps report (sweeps_report.py) is its own document with the results; a recording's report reads a study only through its tables opened in Recordings.**
- [x] RE1.F Hebrew in PDF / pictures printed backwards with matplotlib 3.11 (libraqm orders it; report._bidi now only without it).

## RE2 - 1.32.0: ready reports made of ready-made parts (owner, 2026-11-19). Design: docs/dev/REPORTS.md.
- [x] RE2.1 Paste tables (Word / web HTML, Excel TSV) as Markdown; pictures pasted / dropped / chosen kept in the session (`ws.report.assets`), in page, PDF and Word; a PDF table goes on over pages.
- [x] RE2.2 Commanded vs actual `[[tracking]]` (pairs: Python twin of desired.ts, shared cases; error, delay, steps' overshoot / settling, tolerance pass / fail); `[[plot A, B]]`.
- [x] RE2.3 `[[differences]]`: overall and in-region difference, the central region, first divergence, zoomed plots, states and parameters that differ; the baseline guessed by name.
- [x] RE2.4 `[[states]]`, `[[trajectory]]`, `[[moments]]`, `[[navigation]]` (objcompare; reference guessed, per file).
- [x] RE2.5 The library: ready reports (auto / control / navigation / compare), parts by category with the reference / baseline choice, `[[summary]]`, the user's report templates, a session template carries the report; demo recordings examples/report_demo. Left: the CLI makes the written report.
- [x] CLR1 Clear and the report (owner, 2026-11-19): Clear → *The report* (text + pictures, asks, one Undo), *All tabs* / *the work* say when the written report pointed at the cleared tabs (+ *Clear the report too*), the Report screen's ↺ menu: *Empty* / *Back to the report from the tabs*; Ctrl+K. e2e test_report_doc.
- [x] MSG1 Messages in a byte stream (owner, 2026-11-19): svcore/bytestream.py (header, length / type / fixed, type byte, checksum sum8 / xor8 / -sum8 / ~sum8 / CRC-16 CCITT / Modbus / Fletcher-16, resync, a direction column), the op `messages`, *Decode as messages…*, `[[messages]]` + the ready report *Link review*, the demo examples/serial_link (TX / RX two signals, mixed with dir, columns).
- [x] MSG2 Messages to signals (owner, 2026-11-20): svcore/protocol.py (binary / text structures, NMEA built in, parse, suggest - fields LSB / MSB, signed, i32, f32, counter, flags), /api/messages/{suggest,parse,structure,nmea}, the .nmea reader, the dialog's structure editor (form / JSON, .svmsg.json), recordings re-made with the session, examples linkStructure and gpsNmea.
- [x] LINK1 Listen to a link (owner, 2026-11-20): svcore/rawlink.py (serial / UDP / TCP / TCP-in -> .svraw, the structure beside it), the .svraw reader (by its structure, else bytes), live follow (read again whole), /api/link/*, Live ▾ → Listen to a link, tools/send_link_demo.py.
- [x] MSG3 One home for messages (owner, 2026-11-20): the Messages panel (rail, beside Investigate / Report) - the open files' byte streams (/api/messages/streams, grouped by their definition's key; each opens into the stream editor: definition, structure, Plot the messages / Make the recording / Add to the report), the logs' message types (tlog / bin / ulg / mcap / svraw / recordings from messages: fields, count, rate; a click plots), what is running (link, MAVLink - read-only, Live ▾ starts / stops), the structure library (app/routes/messages.py: NMEA built in, ~/.signalviewer/structures/*.svmsg.json, the readers folder's ICD layouts; get / save / reveal) also in Live ▾ → Listen to a link; the dialog removed (right-click opens the panel: msgFocus); a .svraw without its structure offers the panel; `[[messages a, b]]` filters by either name. e2e test_messages (7).
- [x] MSG4 From raw bytes to variables, guided (owner, 2026-11-21: "alone it was not clear how"): the stream editor as four numbered steps (what it carries · the messages in the bytes · the variables · the recording); svcore/msginspect.py + /api/messages/inspect (patterns 2-4 bytes with count / regularity / role, the first frames with each byte's role and each field's value, the whole stream counted); ByteView.tsx (a click on a byte: header / length / type / footer / a value of a type / not a value - messages.ts applyRole, Vitest); the template proposed on opening; Save as a file (CSV / Parquet / MAT / HDF5); protocol.frames_binary shared with parse_binary. Tests: backend test_msginspect (4), Vitest messagesRole (4), e2e test_messages::test_guided_steps_from_raw_bytes_to_a_csv; picture 56.
- [x] RE3 LaTeX in the report (owner, 2026-11-21: "full LaTeX like Overleaf, everything offline"): svcore/latex.py (the computer's TeX: engines, latexmk, converters; compile with errors at a line; formula / block snippets as SVG / PNG), app/reportlatex.py (Markdown -> a LaTeX project; a LaTeX document with [[ ]] / {{ }} written as LaTeX, line map; preview PDF by token; Markdown -> LaTeX conversion), reportdoc: ```latex blocks and formulas mathtext cannot read drawn by TeX in page / PDF / Word; formats tex (.zip) and texpdf; Report screen: Written in Markdown / LaTeX, PDF (LaTeX), LaTeX (.zip), the LaTeX toolbar, the PDF preview with the error's line. Tests: backend test_report_latex (5), e2e test_report_doc::test_latex_report_written_in_latex_typeset_offline. Design: docs/dev/REPORTS.md RE3.
- [x] Release 1.33.0 (2026-11-21): MSG4, RE3, the agent skills (sv-flow, sv-patch, sv-ui, sv-messages); fixed the Sweeps step undone after a loop round (test_study_loop).
- [x] RE4 The built-in LaTeX (owner, 2026-11-22): Tectonic + a small TeX Live bundle (tools/get_tectonic.py, tools/make_tex_bundle.py, build.yml job tex-bundle); MathML for formulas with no TeX (latex2mathml). Tests: test_report_latex.
- [x] HL1 One zoom for the HTML page's time plots (owner, 2026-11-22: "in the HTML export, can all the plots be linked when zooming"): viewer.js - a tab's time plots share the x zoom (box, wheel, double click) and the cursor; the 🔗 button (shown with two time plots or more) unlinks; linked again, all go to the first one's range; a replay page keeps its own (RP.link). Tests: e2e test_report_linked_zoom.
- [x] CP3 Copy for Confluence through a user macro (owner, 2026-11-22: Confluence 10.2, interactive as the HTML page): one macro script for both ways (data-name / data-page / data-ctx / data-lang, Velocity-safe), report.build_user_macro_template (## @param file, height; $content.id, $req.contextPath), build_clip_markup ({signalviewer:file=...|height=...}), GET /api/export/clip/user-macro, ClipRequest.macro; Settings: Copy for Confluence HTML macro / Signal Viewer macro + Save the macro for the administrator (settings.ts confluenceMacro). Tests: backend test_clip::test_user_macro_template_is_velocity_safe_and_the_copy_is_its_markup, e2e test_confluence_copy::test_copy_for_confluence_with_the_signal_viewer_user_macro.
- [x] MSG5 Any column is the direction (owner, 2026-11-22: "any column with several values, the user says which value is TX and which RX"): bytestream.direction_values (2..32 values with counts), POST /api/messages/direction-values, MessageStream.rxValue (absent: every other value is RX, as before), streamsOf / reportparts.defined_streams, StreamEditor: any column, TX and RX from its values, the bytes in neither said. Tests: backend test_bytestream (2 new), e2e test_messages::test_any_column_says_the_direction_the_user_picks_tx_and_rx.
- [x] MSG6 The time tells the header from the footer (owner, 2026-11-22: "the automatic detection took the footer for the header too - maybe by time"): bytestream.pauses / by_time (a pause: > 4 x the usual step, or any step when bytes are stamped per packet; none when no pauses), decode scores each header pair by its share right after a pause minus right before one (22 of 24 wrong -> 0 of 24 on a recording started inside a message), msginspect patterns: afterPause / beforePause / time, a pattern across a pause dropped, inspect.pauses; StreamEditor: the chips and a line. Tests: backend test_msginspect (2 new), e2e test_messages::test_the_time_tells_the_header_from_the_footer_on_screen.
- [x] MSG7 What passed, in order, how often, and one message's variables (owner, 2026-11-22: "plot which messages passed in order, a histogram; choose one message type and get its variables"): protocol._sequence -> the recording's `message` (labels: the structure's names, then "? 0x20" / "? GSV" for types it does not describe; bad frames not in it), parse params.skip (values left out, report.skipped); StreamEditor step 4: the list (count, share bar, in the recording, Plot), messages.plotMessage, plotTabs lanes (sharedStates). Tests: e2e test_messages::test_messages_in_order_counted_picked_and_one_plotted.
- [x] MSG8 Hex, numbers, ASCII; double, text and a formula (owner, 2026-11-22: "convert hex to double and ascii, sometimes both"; "a variable of two bytes LSB / MSB with a conversion formula; 8 bytes to a double; is it clear"): ByteView Hex / Dec / ASCII / Hex + ASCII (byteShow, a setting), readsAs on each byte, the menu's choices with their value, f64 LE / BE, Text (ASCII) to the end of the values or 4 / 8 / 16; protocol: ascii fields (size, a state of its texts), convert() - a field's formula on x by the row formulas' whitelist (sweep.derived.row_formula), checked in check(); StructureEditor: ascii's size, the Formula column, a title per type. Tests: backend test_protocol::test_double_ascii_and_a_conversion_formula, e2e test_messages::test_bytes_as_hex_numbers_ascii_a_text_field_and_a_formula.
- [x] CP4 Send to Confluence (owner, 2026-11-22: "the most important now: a good way to throw an interactive plot from the app straight to Confluence, the easiest way"): app/confluence.py - REST API (Data Center / Server: a personal access token, Bearer; Cloud: e-mail + API token, Basic), a page's id from any of its links (pageId, /spaces/KEY/pages/ID, /display/KEY/Title by lookup), the attachment (new, or a new version of the same name), the macro (HTML or the Signal Viewer user macro, storage format) added at the page's end unless shown already; errors that say what to do (401, 403, 404, 413, unreachable); ~/.signalviewer/confluence.json (0600; the token never back to the page); SV_OFFLINE blocks it. Routes /api/confluence (get / set / test / open), /api/export/confluence; clip.ts sendToConfluence (the last page offered); Settings -> Confluence; plot / tab / Ctrl+K. Tests: backend test_confluence (3, tests/fake_confluence.py), e2e test_confluence_copy::test_send_to_confluence_from_the_app.
- [x] MSG9 The proposal and the form (owner, 2026-11-22: "yes - then release"): bytestream - a type rule that gives every value one length is a fixed length; with one length for all, a type byte must change often (not a slow value's high byte); protocol._guess_fields - a 16-bit counter (carries), a double, text; no 00 / FF footer; ByteView *Not the type byte* (applyRole notype); the Messages panel its own width (520). Tests: backend test_protocol::test_the_proposal_reads_a_counter_a_double_and_text, e2e test_messages::test_not_the_type_byte_makes_one_kind_of_message.
- [x] Release 1.34.0 (2026-11-22): CP4 Send to Confluence, CP3, HL1, the XY zoom, RE4 the built-in LaTeX, MSG5 - MSG9.
- [x] CP5 Drag a plot or a tab out (owner, 2026-11-22: "hold the plot or the tab by its grip and drag - HTML by default, else ask how"): clip.ts dragOutStart / dragOutEnd - DownloadURL (the page as a file, fetched from /api/export/drag/<token>/<name> at the drop), text/html (its picture from the canvas), text/plain; after a drop outside the app a toast offers Send / Copy for Confluence; the plot's grip and the tab; internal moves unchanged. Tests: backend test_clip::test_a_plot_dragged_out_is_its_page, e2e test_confluence_copy::test_drag_a_plot_or_a_tab_out_of_the_window; test_move_plots, test_move_plots_tabs, test_features green.
- [x] CP6 Where on the Confluence page (owner, 2026-11-22: "how do I control where on the page it goes?"; "after it is in Confluence, can it be copied and moved?"): confluence.place - a marker [[signalviewer]] / [[signalviewer: title]] (its paragraph replaced), else end / start / under a heading (before the next of its level); /api/confluence/outline (headings, marker, shown already); the send asks (Overlays.choose); the HTML macro carries data-page (a copy on another page shows the file from the first). Drag out: text/uri-list ?view=1 - a browser opens the page. Tests: backend test_confluence (6), test_clip; e2e test_confluence_copy (4).
- [x] CP7 Copied pictures at high resolution (owner, 2026-11-22): Settings copyScale 1 / 2 / 3 (default 2); POST /api/export/image-bytes (build_image at scale); Copy image through it (the canvas at 1, and for a map / 3D view); ClipRequest.scale for the static copy. Tests: backend test_clip::test_copied_pictures_at_high_resolution; e2e test_features, test_settings, test_confluence_copy.
- [x] Z1 The values axis zooms everywhere (owner, 2026-11-22: "I still cannot zoom on y, only x - fix it everywhere"): chartUtil BoxZoom / zoomRange / boxZoomSelect / attachBoxZoom - XY, FFT (a log axis in decades), step response, envelope (its x the tab's window); viewer.js - one wheel for every plot, a time plot's values by an up / down drag or the wheel over its axis, FFT / step / envelope a box; the wheel's keys as on a time plot (Shift values, Alt x, Ctrl both). Tests: e2e test_zoom_values (new), test_report_xy_zoom (2), test_report_linked_zoom.
- [x] MSG10 Remove one field, not its message; streams forgotten or removed; Add a stream (owner, 2026-11-23): StructureEditor - a row per field with its own ✕ (Undo in the notice), a message removed only from its own button after a question; MessagesPanel - each stream's ⋯ (fold, Start over, Forget the definition / Remove from the list, one Undo), *Add a stream* for any signal. Tests: e2e test_messages::test_remove_one_field_a_message_and_a_stream.
- [x] WC5 What changed keeps earlier spans (owner, 2026-11-23): ui.wcEarlier (UI only, not saved) - *Asked before*: open again, ✕, Clear all; a new span between the cursors while one is shown. Tests: e2e test_what_changed.
- [x] RE4 (editor) The report editor's own undo, comments, line keys (owner, 2026-11-23; the commits say RE4 - the ID of the built-in LaTeX above): editText.ts (history of runs of typing / pieces with the selection, Ctrl+/ `<!-- -->` / `%`, Tab, Alt+Up / Down, Ctrl+Shift+D); reportDoc strips Markdown comments with their references (LaTeX: `%` lines are code). Tests: editText.test.ts, reportDoc.test.ts, e2e test_report_doc.
- [x] FB1 The file dialog lost a click made while another folder was listed (2026-11-23; the flaky test_messages direction-column test): the old list inert until the new one is in. Tests: e2e test_file_browser_edit::test_a_click_while_another_folder_loads_is_not_lost.
- [x] Release 1.35.0 (2026-11-23): MSG10, WC5, RE4 (editor), FB1.
- [x] RE2.6 The block editor (per-paragraph RTL, table grid, cards, drag, outline). **CLOSED 2026-11-30: superseded by the text editor (RE4: undo by runs, comments, line keys, Insert ▾ since UR21, the direction per editor, the preview beside it); a block editor would be a second way to write the same report.**
- [x] RE2.7 *Expand to text*; report checks before export; numbering / toc; Confluence copy of the document; Sweeps parts. **CLOSED 2026-11-30: the report's checks before export are the preview's warnings; numbering / toc - [[toc]] (RE1.4); Confluence copy - RE1.5; Sweeps parts - RE1.6; *Expand to text* not built - a part stays live (it follows the data), its words are written beside it.**

## UX - one coherent app: modules, workspaces as pages, guided examples (owner, 2026-11-23)
Owner (Hebrew, translated): *"clean up and reorganise the code - modular, easy to maintain; then review the design: the
report got a full window but Investigate did not, other things only a corner on the side; defining a signal as messages
is reached only by a right-click; some examples load the finished result instead of showing how it is built - load,
then lead the user"*, and: *"if you define whole areas for these, design them really differently - in the end it must
look like one whole, flowing, coherent app, not sections cut off from each other."*
- [x] UX1 App.tsx is the frame only: shell/effects.ts (restore + autosave, ping, playback, live follow / poll, pushed
  data, the drop, conditions, log data - a hook each), shell/Dialogs.tsx, shell/CursorValues.tsx, shell/panels.tsx (the
  panels' views as a Record over PanelId, the rail); components/rail.ts is the one table of panels (button, width,
  place). No behaviour change.
- [x] UX2 Workspaces as pages: shell/PanelFrame.tsx - one frame, two places (beside: the side panel; on the stage: the
  page head = the Report's head, the demo's line, an index column = the Report's library column, the main column).
  rail.ts isFull: Report always, Messages by default, Investigate while What changed is shown; the ⤢ / ⤡ remembered
  (sv3.full.<id>); showPlotsBeside when the active tab, its plots or the cursor change (usePlotsComeBack), forgotten by
  a new What changed. App keeps the panel at one place in the React tree (only its grid column moves: .panel-slot /
  .stage-panel), so a page that moves beside the plots keeps what it had open. Messages as a page: master-detail (the stream chosen in the main column). Tests: Vitest
  panelPlace.test.ts; e2e test_messages (the serial link's steps check the page and the plots coming back).
- [x] UX3 Messages - *Add a stream* as a form (components/AddStream.tsx): one signal / TX and RX / byte columns; open by
  itself with no stream; msgFocus.carries "pair" passed to StreamEditor. Tests: e2e test_messages::test_add_a_stream_form.
- [x] UX4 Examples step by step (demoGuide.ts DEMOS: steps, done, setup; DemoGuide: n/N, *Show the result*): serialLink,
  linkStructure, gpsNmea, reportDemo open raw; the line also on pages (PanelFrame, ReportScreen). Tests: e2e
  test_messages (3 examples), test_report_parts::test_the_report_demo_example_opens_the_automatic_report.
- [x] UX5 The review's next steps (TASKS.md "UX review 2026-11-23"), one item per commit:
  - [x] UX5.1 The Inspector beside a page: hidden (it is the plots' cursor values, statistics, notes - a page is in
    their place), its top-bar button off with a hint; back with the plots, inspectorOpen kept (rail.ts pageOnScreen).
    Test: e2e test_messages::test_the_inspector_is_not_beside_a_page.
  - [x] UX5.2 Checks in the one frame (LogPanel through PanelFrame, `indexFirst` beside the plots): rail.ts full: false
    - beside by default (a click goes to a time), the ⤢ a page: the file, firmware, Align time and the sections
    (vertical tabs) in the index column, the section in the main column. Test: e2e
    test_checks_view::test_checks_as_a_page_and_back_beside_the_plots.
  - [x] UX5.3 Sweeps in the pages' anatomy: FlowNav's row is a `.page-head` with the study's name and the area's icon
    as its `.page-title` (useStudyName; the Navigator's own name head removed - one place for it), hidden under
    1100 px; the left column was already the index (a side panel), the step the main column. Markup and CSS only.
    Tests: e2e test_sweeps_* (6 files), test_folder_of_recordings, test_fresh_user, test_settings.
  - [x] UX5.4 The one-step demos in two or three steps (demoGuide.ts): each still opens what its card shows (its
    picture promises it), then leads through the work - flight: Play, Checks, the report; twoFlights / car: Compare,
    the report; bench / ardupilot: Checks, the report; simVsFlight: Align, Compare; investigate: the cursors, What
    changed? (openWhatChanged). The report step is openAutoReport (the parts that fit). Tests: e2e
    test_welcome_cards::test_a_demo_leads_on_to_its_report, test_plot_room (the line moves on), test_welcome_cards,
    test_cursor_labels, test_file_colours, test_less_clutter, test_tab_band, test_report_parts.
  - [x] UX5.5 Files past ~1000 lines split by part, no behaviour change, one commit each: app/report.py 1373 -> 1015
    (+ report_office.py PDF / Word, report_clip.py Confluence; callers import them directly), app/reportparts.py 1420 ->
    790 (+ reportparts_base.py, reportparts_messages.py), routes/sweep.py 1100 -> 681 (+ routes/sweep_tables.py, its own
    router), index.css 2185 -> 1011 (its later parts in order into styles/tools, mapobjects, features, messages.css,
    imported right after it - the built CSS byte for byte the same), sweeps/state.ts 1138 -> 699 (+ studyState.ts,
    re-exported). Left, with the reason: Globe3D.tsx, TimeChart.tsx, GeoChart.tsx (each one component of 1000+ lines -
    splitting means pulling out hooks, its own task with the 3D / map e2e), bin_loader.py (one 700-line class),
    csv_loader.py (its follow part and load_csv call each other - a cycle). Tests: backend all, mypy, Vitest; e2e
    test_confluence_copy, test_report_doc (4 / 5: the LaTeX one needs a TeX, as before), test_live_report,
    test_findings_report, test_sweeps_*, test_messages, test_report_parts, test_needle.
  - [x] UX5.6 Media: pictures 09 10 23 25 26 30 38-43 48-56 made again (make_readme_media.py), the narrated training
    film made again (make_training_video.py; ffmpeg for Playwright under /opt/pw-browsers/ffmpeg-1013).

## RW - the three-agent review of 1.36.0 (critic, advocate, judge; 2026-11-25)
The critic's items C1-C19 and the advocate's "must protect" list in `/home/claude/review/` (outside the repo); the
judge's decision per item there (decision.md). Branch `review-1125`, one commit per fix.
- [x] RW1 (C1) No green verdict when nothing was judged: ChecksView's verdict grey ("none") with no limits / checks
  file / health check; the automatic flags (svcore/overview.py, the strip's) counted as their own phrase and listed as
  cards (flagText shared with OverviewStrip). Sweeps with no limit in the goal: "No limits yet - all N sets shown, none
  judged" (ResultsSide, GoalsStep, FlowNav, SweepsStatus; rcNoGoalYet for recordings). Tests: e2e
  test_checks_view::test_no_green_verdict_when_nothing_was_judged, test_sweeps_flow (the four-steps test).
- [x] RW2 (C11) The report: How to reproduce by file name, samples and save time (rFileLine; Settings `reportPaths`
  "Files in a report: Name only / Full path", default name); parameters and transforms as name=value
  (investigation.ts nameValues); the process line only non-zero counts with singulars (rpInv*); reportparts.py moments:
  a change of state is "info", flags weigh by kind (FLAG_WEIGHT) in [[summary]]. Tests: backend
  test_report_parts::test_what_to_look_at_puts_a_flag_before_changes_of_state; Vitest nameValues.test.ts; e2e
  test_findings_report::test_journal_and_report_sections.
- [x] RW3 (C5) What changed?: changed / same / no data exclude the left-out (skip) ones, so the four groups add up to
  the signals asked about; a tally line (wcTally, data-total / -changed / -same / -left / -nodata); the headline's n =
  the changed ones (the event's own too) = the filter's m; the first change's absolute time beside the relative one
  (wcSummary {abs}), wcSpan says what the times count from; "What changed?" for the title, the Investigate button,
  the journal (jChanged, jk_changed); singulars (wcClusterOne, wcSummaryOne); the event alone in its cluster named.
  The wording pass on the long hints: later. Tests: e2e test_what_changed::test_the_counts_add_up_and_the_first_change_has_its_time,
  test_what_changed, test_features -k investigat, test_welcome_cards, test_plot_room, test_findings_report, test_conditions.
- [x] RW4 (C3) TopBar: the bare folder (Open session) is a labelled *Open ▾* (.open-menu-btn): Open files… (browserOpen),
  Open session… (openSession), Recent files (recentToOpen, a submenu); the label hide-compact. The Files panel's + /
  recent split stays that list's own add (one app-level Open, the panel's add beside its list). Tests: e2e
  test_file_help_menus; also test_first_minute, test_templates_recent_badfiles, test_tour, test_unsaved_close,
  test_workflows, test_calm_screen, test_messages, test_aligned_plots, test_plot_menus.
- [x] RW5 (C4) Compare: a row click flips through Compare's own plot (ui slice `comparePlot`, UI-only), made by the
  first click in a tab of its own ("Similarity", simTabName) - a plot added to the user's tab turned its 4 x 1 into
  2 x 3; Shift+click still a new plot in the active tab; the hint on screen (simClickHint). Segments keep their own
  tab as before. The DiffChart still scrolls the detail into view (the click's answer). Tests: e2e
  test_compare_diff::test_a_row_click_never_takes_over_the_users_plot, test_features (P01 updated: the differences
  join the Similarity tab), test_compare_params, test_compare_tolerances, test_judge_a_run, test_workflows,
  test_welcome_cards.
- [x] RW6 (C6) The demo's done line: demoGuide.ts keeps the panel and the files open when the last line came
  (donePanel, doneRuns - the files a demo made itself count as its own); the watcher ends the line when the panel
  changes or another file opens; no timer (the advocate's A1). Tests: e2e
  test_plot_room::test_a_demo_line_with_a_next_step_changes_to_it; also test_messages, test_report_parts,
  test_welcome_cards, test_cursor_labels, test_file_colours, test_less_clutter, test_folder_of_recordings, test_tab_band.
- [x] RW7 (C8, small part) Compare: simPctHint on the % (the formula of svcore/compare.py matchPct), the detail's RMS Δ /
  Max |Δ| heads with the signal's unit (signalUnit; .th-unit keeps its case), its % of range in the RMS cell's tooltip,
  corr "Correlation". Ranking unchanged (A4). Left: the unit on the difference plot, a noise-ratio note. Tests: e2e
  test_compare_diff::test_where_and_why_a_signal_fails; test_compare_tolerances, test_judge_a_run,
  test_compare_params, test_features -k "P01 or compare or table".
- [x] RW8 (C10, the flag only) .ov-flag::before: a 24 px target around the 12 px ring (padding, not a bigger glyph -
  A10's density). The other small targets (×, close tab, drag handle): later. Tests: e2e
  test_overview_strip::test_phases_flags_and_going_there (a click 10 px beside the centre); test_flat_line_solo,
  test_less_clutter, test_plot_room.
- [x] RW9 (C1, round 2) Sweeps with no limit in the goal: GroupsPanel's Hold every condition / Fail "–", SetsTable's
  holds column "–" (no ✓, no holds stripe; its tooltip says why), Show defaults to All and its Holds / Fail options are
  "–" and disabled (sweeps/view.ts noGoal, showKeyOf - also for showMask, the plot bar and the report dialog). Test: e2e
  test_sweeps_flow::test_no_limit_in_the_goal_nothing_holds_or_fails; all test_sweeps_*, test_needle,
  test_folder_of_recordings, test_welcome_cards.
- [x] RW10 (advocate R1 / R2, round 2) ChecksView: with a health check or a checks file the Automatic flags section
  comes after the health check, 3 cards + "+N more" (8 without one - the payload case, where they are the findings);
  OverviewStrip's chip built from the panel's parts (ovChecksLine, ovNoneFailed; chkBad / chkWarn / chkFlags /
  chkNotJudged), shown also when there are only flags. Tests: e2e
  test_checks_view::test_a_logs_own_findings_come_before_the_automatic_flags (+ the chip's wording in
  test_the_checks_file_beside_a_recording_gives_the_verdict); test_plot_polish, test_overview_strip, test_plot_room,
  test_welcome_cards, test_flat_line_solo.
- [x] RW11 (critic NEW-1 / NEW-2, round 2) The Similarity tab: an optional `kind: "similarity"` on Tab (saved, backward
  compatible); a row click with no remembered plot reuses a tab so marked (or named Similarity / דמיון - made before the
  mark) instead of a second one; PlotTabs shows its default name in today's language (selectors.ts isSimilarityTab,
  shownTabName; a name the user gave stays). Tests: Vitest similarityTab.test.ts; e2e
  test_compare_diff::test_a_row_click_never_takes_over_the_users_plot (comparePlot cleared, Hebrew name);
  test_compare_tolerances (now waits for the detail's end state - it raced), test_compare_params, test_judge_a_run,
  test_tab_band, test_workflows, test_features -k "P01 or compare or tab".
- [x] RW12 (C5 residual, round 2) What changed?'s timeline: a line naming the event's own signal, counted in the
  headline but not drawn (wcOnsetsEvent, .wc-onsets-event). Test: e2e test_what_changed (13).

## CC - 1.38.0: calm, clear, any data (owner, 2026-11-26)
The plan and its phases: TASKS.md "Open specs -> 1.38.0". Started by the advocate / defender / judge round on
1.37.0 (the judge's branch `judge/release-1.37.1` is superseded by this round).
- [x] CC0 (judge JR1, advocate I1) A formula past Python's limits is a FormulaError, not a 500: svcore/formula.py
  check() refuses an int past float64's range; a RecursionError in evaluate() / parse() / parse_rows() and in
  svcore/sweep/derived.py row_formula() becomes a readable error (400). Test: backend test_formula_limits (5).
  (judge JR2, advocate I3) e2e test_file_browser_edit waits for the END state (8 / 8 alone, 12 / 12 four at a time).
- [x] CC18 (advocate I4) The frontend's lint gate: tools/lint_baseline.py runs oxlint and fails only on a NEW warning
  (counted per file and rule against tools/oxlint_baseline.json - 169 today) or any error; in tools/quick_check.py
  (after tsc) and ci.yml's frontend job. Fixed: no-loss-of-precision (chartUtil.test.ts), globals (mapLayers.ts -
  my maps load on subscribe, not while rendering), and two rules-of-hooks errors on plain functions named use*
  (demoGuide applyStructureFiles, StreamEditor patternMenu). Tests: quick_check; e2e test_messages (17).
- [x] CC1 (owner, 2026-11-26: calm and clear) The top row: one labelled *File ▾* (open files / session / recent, save
  session, export a recording, live links, *Clear ▸*); language and theme in Settings (its first group; the palette
  keeps both); the Inspector's switch at the stage bar's end (InspectorToggle); *Templates* and *Live* once files are
  open. Tests: e2e test_file_help_menus, test_export_recording, test_messages, test_features (helpers set_language,
  file_menu, open_clear_menu, live_settings), test_workflows, test_fresh_user, test_template_tabs, test_settings,
  test_unsaved_close, test_first_minute, test_report_doc, test_judge_a_run.
- [x] CC2 Sweeps' second toolbar row gone: its Open / Study / Clear are the top row's *File ▾* (sweeps/fileMenu.ts
  sweepsFileItems; reload and *Follow the file* there), its undo / redo the top row's (SweepsTools, lazy with the area).
  Tests: e2e test_sweeps_flow (_bar_menu), test_sweeps_workspace, test_study_common, test_calm_screen,
  test_folder_of_recordings, test_sweeps_data_columns.
- [x] CC7 Checks: *The file* holds the instruments and a log's hardware as folded sections (no tabs of their own -
  at most four tabs); a failed limit in plain words (chkLimitBadHi / Lo: "above 85 – 30 times"); a requirement's
  measured value under its card. Tests: e2e test_checks_view, test_welcome_cards (the servo's verdict).
- [x] CC9 One Open: the empty Files panel says one line ("No files yet"), its + opens the same dialog; the welcome's
  labelled *Open files* is the way in. Test: e2e test_first_minute.
- [x] CC11 Requirements in a checks file (svcore/requirements.py: settle, overshoot, rise, sserror, rate, track,
  order; app/checks.py _requirement - the worst window decides; load_checks validates each kind). Tests: backend
  test_requirements (formulas against the second-order step, a checks file of every kind on a CSV servo).
- [x] CC12 The automatic research by profile (/api/runs/{id}/health): flight log (svcore/health.py), *any data*
  (svcore/autocheck.py: nonFinite inside the run, oscillation, commanded / measured tracking and steps -
  stepResponse / stepNoSettle; not the pairs on a flight log, judged by its own profile), the user's profiles
  (~/.signalviewer/profiles/*.json: match + checks). Checks shows the section for any file with findings and names
  the profiles. Tests: backend test_requirements::test_the_any_data_profile_and_a_user_profile; e2e test_checks_view.
- [x] CC14 Simulink's Structure with time named var.<label> (mat_loader _simulink_names); MATLAB objects (Dataset,
  timeseries) named in the load report (matObjects) with tools/matlab/sv_export.m. Test: backend test_mat_simulink.
- [x] CC16 Simulation examples (svcore/example_data/make_simulation_examples.py, examples/simulation): servo_step.mat +
  its checks, process_plant.h5 + its checks, montecarlo/ (24 runs, measures.json, checks.json), cruise_sim / _test.csv;
  the welcome's six generic first (servoStep, cruiseSimVsTest, monteCarlo, investigate, smartSweepDemo, ardupilot),
  *Help → Examples* by task (exampleTasks.ts), the submenu scrolls. Tests: backend test_example_data; e2e
  test_welcome_cards (+ the simulation examples open where they promise), test_fresh_user (a package writes them),
  test_folder_of_recordings, test_workflows, test_file_colours, test_perf_budget (opened from Help → Examples).
- [x] CC18 see above. CC20 (part) the loaders' print() -> logging (the app's log file; the console keeps warnings).
- [x] CC21 (part) What every loader shares - progress / cancel, text codes, the content fingerprint - in
  svcore/load_common.py (csv_loader re-exports the names): the .bin, MCAP and flight-log readers no longer reach into
  the CSV reader. Tests: backend all, mypy.
- [x] CC3 Words on screen: the long empty states are one short line with the explanation as its tooltip (Inspector
  notes, Investigate's conditions, Create's derived signals, Checks' limits, the Report's My parts, Sweeps' groups).
  Kept: the plots' "Click: pick…" line (shown once, then a tooltip - OverviewStrip's ovHintSeen; the audit's screens
  were a first start). Tests: e2e test_features, test_conditions, test_report_parts, test_sweeps_groups.
- [x] CC5 The Inspector already starts closed (test_inspector_starts_closed_and_respects_the_user); its empty notes one
  line. Kept: the status bar's T1 / T2 / ΔT - with the Inspector closed it is the one place for ΔT.
- [x] CC6 Create: *What to make* - one list (one / two / several / formula / frames / Python, a line each) instead of
  six tabs; the result's always-on hint line gone (in its buttons' tooltips). Tests: e2e test_features,
  test_error_segments, test_object_frames, test_missing_choice, test_pyops (select.kind-select).
- [x] CC8 The Report's head: one primary export (HTML, or PDF via LaTeX), every format in *Export ▾* (.rd-export), the
  report's language / Markdown or LaTeX / theme / Empty / Start again in its ⚙ (.rd-options). Tests: e2e test_features
  (exports), test_report_doc (report_format, Export ▾, ⚙).
- [x] CC10 (part) 24 px targets for a chip's ×, a list row's ×, a tab's close, a plot's drag handle (::after hit areas,
  the glyphs unchanged). Left for Phase 3 with the counts: fewer boxes / outlines.
- [x] CC15 (part) *Command and response* (bi-pairs, generator "pairs" in templates.ts): each commanded / measured pair
  in a plot of its own, offered on the empty plot when a file has pairs. The verification report: the checks file's
  verdict is in the automatic report through Checks (no separate template yet - noted for the push session).
- [x] CC19 Sweeps "1 limit" (swStLimit1 / swStGoal1); the neighbours-hold column "–" with no limit; a finding's time
  range in a bdi (Hebrew). Tests: e2e test_sweeps_flow, test_checks_view.
- [x] CC20 Compare's difference plot names its unit (DiffChart unit); a derived signal named by a long formula is cut
  to 48 characters (app/store.py AUTO_NAME_MAX), its formula whole. Tests: backend test_derived_name; e2e
  test_compare_diff, test_compare_tolerances. Not done: the "noise-ratio note" (RW7's wording - no spec beyond that).
- [x] CC23 The bundle: react / uplot / zustand and the two i18n tables (core, areas) in chunks of their own
  (vite.config.ts manualChunks) - index 698 -> 440 kB, no chunk over 500 kB, Vite's warning gone.
- [x] CC3 (more) Checks: the flags' note and the checks file's "same verdict as the CLI" line in tooltips; Sweeps: the
  step intros clamped to two lines (whole in the tooltip), the optimize / next-runs hints as tooltips. Settings keeps
  its descriptions (a dialog read once). Tests: e2e test_sweeps_flow, test_checks_view.
- [x] CC4 The span's actions (Note / Find similar / What changed?) in one place: first in the plot's ⋯ menu and its
  right-click menu (spanActions.ts: spanMenuItems, findSimilar, the plot's own guess registered by TimeChart as
  spanFallback); the head's sel-bar gone. Docs: GUIDE + GUIDE.he, features, investigate-tutorial; the media scripts
  (47 film, the training film) right-click. Tests: e2e test_plot_polish::test_the_span_actions_are_in_the_plots_menus,
  test_what_changed, test_conditions (helper span_action).
- [x] CC15 (part: generic templates) + CC17 (words) Built-in generators effort (EFFORT names, the commands left out),
  spectrum (fft plots), envelope (env plots of the signals >= 3 files share; the slot bound to every file) in
  templates.ts onePerPlot / effortNames / sharedNames, builtin_templates.json after Command and response / Compare;
  svcore/templates.py fit None for effort / envelope (the UI decides), ALL for envelope. Groups: *Any data*, then
  *Flight logs · ArduPilot / MAVLink telemetry / PX4 / autopilot log vs telemetry* (ids unchanged). Generic words:
  mapsAnd3d (recording, track, instrument display, a mode), investigate stepNone. Kept: the examples' own flight words
  (welcome / templates descriptions of flight examples, the drones study demo) - example content. Tests: backend
  test_templates::test_the_any_data_generators_are_first_and_the_ui_judges_their_fit; e2e test_any_data_templates (3).
- [x] CC15 (rest) The verification report: app/reportparts.py requirements (_verdicts: each run's checks_file_for ->
  run_checks; one run: a row per requirement with its measured value / limit and first failure; several: a column per
  run; a plot of each failed signal around its first failure with its lo / hi; highlights for [[summary]]); scan
  checks; PARTS / KNOWN / S en + he; reportReady.ts the Requirements category and the *Verification* ready report
  (requirements, the recording's overview table, *How to reproduce* with the CLI line); signalviewer-cli check reads
  each file's own checks file when --checks / --template are left out. Tests: backend
  test_report_parts::test_the_requirements_part_judges_each_run_against_its_checks_file,
  test_cli_api::test_cli_check_reads_each_recordings_own_checks_file, test_checks (updated); Vitest reportReady
  (CC15).
- [x] CC13 The runs table's verdict: app/checks.py verdict_columns (each run's checks_file_for -> run_checks: `req:
  <name>` 1 / 0 / empty, `requirements met`), passed as summarize_files(more=) by the summarizeFolder job and the
  CLI's summarize (svcore stays free of app). Tests: backend
  test_summary::test_a_folder_with_a_checks_file_gets_a_verdict_column_per_requirement; e2e test_welcome_cards (the
  Monte-Carlo study has the column), test_folder_of_recordings, test_sweeps_data_columns.
- [x] CC20 (rest) The noise note: svcore/compare.py sample_noise (a robust std of the sample-to-sample differences /
  sqrt 2) and metrics noiseRatio = RMS Δ / that noise; Compare's RMS Δ cell: the ratio in its tooltip, *≈ noise* up to
  2× (NOISE_LEVEL). Tests: backend test_compare_noise; e2e test_compare_diff, test_compare_tolerances,
  test_judge_a_run.
- [x] CC3 (Next runs) NextRunsView: nxProposeHint on the heading's title, swExploreHint on the field's, each kind's
  hint on its label's (the robust kind's 'choose Robust to first' stays when it is off), the split's explanation on
  its row (the manual split's sum stays). Tests: e2e test_sweeps_flow, test_sweeps_workspace, test_study_common.
- [x] CC10 (rest) Fewer outlines: .chip, .mode-btn, .kbd, .chip .tag, .btn.outline (tinted: --panel-2 / --raised on
  hover) and Sweeps' .sw-step-btn (the step on screen keeps its frame) - no border colour, the 1 px kept transparent
  (sizes unchanged); tools/audit_screens.py counts *outlined* (a visible frame) and lists them by kind: 394 -> 250
  across the 19 screens (SPEC_1_38.md). CC2's leftover: Goal's second *See the results →* gone; CC3: swGoalTableHint
  as the limit columns' tooltip. e2e test_features::test_checks_panel_for_any_file_and_a_logs_events waits for the
  events list to settle (the any-data findings join it a moment later - it clicked a moving row, 2 of 3 runs). Tests:
  e2e test_sweeps_flow, test_sweeps_workspace, test_sweeps_groups, test_calm_screen, test_plot_polish, test_features,
  test_checks_view, test_welcome_cards, test_settings.
- [x] CC21 (rest) bin_loader.py split (behaviour unchanged): svcore/ardupilot_tables.py (MODES, EVENTS, EVENT_LEVEL,
  ERR_SUBSYS, vehicle_of - ArduPilot's domain tables apart from the reader), svcore/bin_lazy.py (_gather, _BinSource,
  LazyField), svcore/bin_index.py (the index cache: INDEX_VERSION, _index_dir / _save / _load); every name re-exported
  by bin_loader (callers, tests that set B.LAZY_MIN, the pickled DataFlash of an existing index - its class stays in
  bin_loader). 1274 -> 1055 lines; DataFlash stays one class (its framing, repair and decoding share its state).
  Tests: backend all (1541), mypy.
- [x] CC22 Behaviour unchanged: TimeChart's canvas drawing (the state lanes, the named conditions and What changed?'s
  marks, the events and notes) in components/timeChartDraw.ts as functions of what they draw (the component passes its
  refs' current values) - 1071 -> 864 lines, the plots pixel-identical (the audit's plots screen compared); GeoChart's
  projection, view fit, shared tile cache (onTile / tileState), attributions and offline names in components/geoMap.ts
  (1100 -> 1018); Globe3D's Cesium loading (cesiumLoaded), software-WebGL test, releaseWidget, heights / rates along a
  track and the camera constants in components/globe3dParts.ts (1379 -> 1287; Cesium still its own lazy chunk). What
  stays in each is the component's life cycle - its build-and-draw effect and its gestures. Tests: e2e
  test_state_lanes, test_tab_band, test_range_notes, test_event_navigation, test_needle, test_conditions,
  test_what_changed, test_plot_polish, test_flat_line_solo, test_damaged_note, test_globe3d (16), test_local_objects,
  test_map_export, test_map_memory, test_map_objects, test_map_places_story_export, test_map_smooth, test_map_vectors,
  test_object_frames, test_object_relations, test_offline_map; Vitest; oxlint.
- [x] Phase 3 A fresh agent's ten first-click tasks on the 19 screens (SPEC_1_38.md "Phase 3"): fixed - Checks'
  chkFileNone line (where a checks file comes from), the Report's rdSaveHtml / rdExportFormats, English singular after
  1 (i18n translate, PLURALS; Vitest plural.test.ts); seen and kept with reasons in the spec. Tests: Vitest; e2e
  test_checks_view, test_one_per_plot ("1 condition"), test_less_clutter, test_calm_screen, test_what_changed,
  test_report_doc, test_welcome_cards, test_judge_a_run, test_features (126).

## AU - automatic finds made visible (owner, 2026-11-26). Plan: TASKS.md Open specs "AU".
- [x] AU1 - one *Found in this file* line in the file panel (found.ts + FoundBar), the file menu's *Found in this file ▸*, the palette.
- [x] AU2 - truth vs navigation of the same platform paired by names; one click to Compare objects.
- [x] AU3 - more finds: sensors in several copies, mode signals as lanes, effort, envelope, byte columns.
- [x] AU4 - *Name your signals* (Help, every Why?) and the example recording that triggers every find.
- [x] AU5 - docs (naming.md + .he, GUIDE, features), e2e test_found.py, CHANGELOG.

## CH - a communication channel: patterns, anomalies, compare files (owner, 2026-11-26). Plan: TASKS.md Open specs "CH".
- [x] CH1 - separate TX + RX made one request / reply channel in one click (the Messages list offers it), kept in the session at once. Done 2026-11-26: `messages.ts linkCandidates` (one TX-like and one RX-like name per file, not held, not ambiguous), `keepChannel`; the line `.ch-offer` in MessagesPanel; AddStream's pair kept at once. Vitest messagesChannel, e2e test_channel.
- [x] CH2 - the anomaly finder (svcore/channel.py): checksum, broken frame, length, unknown type, counter, gap, unanswered, retry, late reply, reconnect, handshake order; route /api/messages/channel. Done 2026-11-26: `svcore/channel.py` (`anomalies`, `count_signal`), `bytestream._walk` keeps where each frame broke (`broken`), the op `messages` what `anomalies` (the count so far); a step next to a bad frame or across a gap is not also a counter anomaly. Tests: backend test_channel (each kind injected once into a clean link), test_messages_library (the route, separate TX + RX = the same link by a direction column).
- [x] CH3 - the Channel block on the Messages page: the patterns beyond the content, the anomaly chips and time strip (a click goes there), the Anomalies plot. Done 2026-11-26: `components/ChannelView.tsx` (above the four steps in StreamEditor; every anomaly drawn: several in one column = one taller mark with the count in its tooltip; the list shows the first 500, all counted), `messages.ts channelSides` (the structure's ids = the known types), `decodeAsMessages` adds the op `messages` what `anomalies`. e2e test_channel, test_messages (the tab has 7 plots now).
- [x] CH4 - compare with similar files: a row per file, the differences marked; the report's [[messages]] with the anomaly counts and the files' table. Done 2026-11-27: ChannelView *Compare with similar files* (the open files with the same signal names, the definition moved onto them), `reportparts_messages.channels` / `anomaly_table`; only a structure KEPT in the session says which types are known (a proposed one lists every type seen, the stray ones too - found by the e2e: 31 instead of 33). Tests: backend test_bytestream (the table on the demo's two files), e2e test_channel.
- [x] CH5 - the example (examples/channel: two recordings of one link, every anomaly kind injected, different counts). Done 2026-11-27: `svcore/example_data/make_channel.py` (its table: what is injected, the counts 15 / 33), tools/make_channel.py, GENERATORS, EXAMPLE_SETS `channel` (open: messages; the demo's two steps: one channel, the report of both). Tests: test_channel (written = git, the exact counts, every kind in one of the two), test_backend examples list, e2e test_channel, test_welcome_cards (21).
- [x] CH6 - docs (messages.md, GUIDE + GUIDE.he), tests (pytest per detector, e2e test_channel.py), CHANGELOG. Done 2026-11-27: messages.md *A communication channel* (each kind's rule) + the example's row, GUIDE (a Messages section in English, which had none) + GUIDE.he, features, skill sv-messages; mkdocs --strict.
- [x] CH7 - every stream's anomaly count in the Messages list, without opening it (one file by itself). Done 2026-11-27: /api/messages/streams `anomalies` per row (a key's two directions together); a rare message alone is unknown, rare messages of several types within 1 s are a handshake's steps (one direction alone had called HELLO / CONFIG unknown).
- [x] CH8 - TX in one file, RX in another; a channel offered when two streams answer each other (not only by names). Done 2026-11-27: the offer moved to the server (`routes/messages._links`: names in one file, else `exchange` on every two free streams whose times overlap, files too); the page's linkCandidates and its Vitest removed (pytest test_link_by_names_only_when_clear). Tests: test_messages_library (two loggers), e2e test_channel.
- [x] CH9 - two clocks: the offset between TX's and RX's files estimated from the echoed ids, one click to align. Done 2026-11-27: `channel.clock_offset` (every same-id pair's delay, 2 ms bins, the peak shared by >= 60 %; echoed sequence numbers first - a measured value following its command lines up too, at its own lag: SETPOINT / ATTITUDE won before), `clock` in the channel when under half the requests are answered; `_links` why `clock` across files; ChannelView's line + *Move <file> by …* (sync.applySyncOffset); the channel is read again on a data change. Tests: test_channel, test_messages_library, e2e test_channel.
- [x] CH10 - similar files compared by themselves: bars, a strip per file, the file that stands out, the patterns that changed; the report the same. Done 2026-11-27: `channel.compare_files` (stands out: over twice the others' median and 3 more; patterns: header / checksum / framing, a type only some files have or one lacks, a rate > 20 % or a reply time > 50 % off the others'), `/api/messages/channel-compare`, `components/ChannelCompare.tsx` (by itself up to 8 files), the report's *What differs between the files* (+ a highlight per file that stands out). Tests: test_channel, test_bytestream, e2e test_channel.
- [x] CH11 - docs, tests for CH7-CH10. Done 2026-11-27: messages.md (the list's counts, the offers by names / replies / clocks, the channel's order, the files compared by themselves), GUIDE + GUIDE.he, features, limitations; mkdocs --strict.
- [x] CH12 - the link's or the sniffer's: each anomaly's cause (link / capture / none) from how the link behaved around it (owner, 2026-11-27). Done 2026-11-27: `channel._causes` (positive proof only for *capture*: an answered request, the reply of a missing request, a reply to a broken frame, the device's counter through a silence; a reconnect explains only the silence / the unanswered requests that lead straight into it); `causes`, `byCause`; the example gained a misread, a dropped request and an RX capture dropout (23 / 42); ChannelView *Whose:*, marks solid / hollow / faint, a Cause column; the list badge, the report table's three columns. Tests: test_channel (the example's causes, the serial link's dropout = the link's), e2e test_channel. Fix (release check, picture 56): a counter proves a capture dropout only with both directions known and when it is not a reply's echoed id (RX alone had called the device's real dropout the capture's); a silence of the same direction overlapping a proven one follows it.
- [x] CH13 - a clarity pass on the Messages flow (owner, 2026-11-27: "everything shown accessibly and clearly, flowing without a clutter of added features"). Done 2026-11-27: walked as a first user (en + he, the example): one offer for the same pair in several files (`keepChannels`, one Undo), the channel's head = the anomalies + *Whose:*, the patterns folded into one line, the hint shortened, the demo's line; the data-quality check leaves byte streams alone (`bytestream.is_byte_stream`: byte-like and named like bytes or with messages; state "stream" in run_quality). Tests: test_quality, e2e test_channel.
- [x] Release 1.39.0 prepared (AU + CH): version, CHANGELOG, README, validation page, pictures 55 56 58; the whole e2e; the owner tags.

## PF - a quicker app (owner, 2026-11-29: "the latest version is slow - the background analyses? the start with everything loaded?")
Measured first (two 1.2 M-byte TX / RX recordings, decoded into recordings; Playwright + a CPU profile): the zoom's time
was the overview strip (OverviewStrip -> fmtNum, 28 of 35 s), not the server (a cold Messages scan of 18 s left a
data request at 7 ms). The byte-stream scan itself (svcore/bytestream.decode, pure Python, ~2.5 s per 600 kB stream,
cached after) is the next candidate (PF4, open).
- [x] PF1 - the overview strip with a busy text signal. Done 2026-11-29: `overview.MAX_PHASES` (300 changes) - the phase
  signal is the first candidate that reads as phases (`phase_candidates`, `changes`), `phases` vectorised; the strip's rows
  drawn by a memoised `SegTrack` (again only when their stretches, the selection or the stretch under the cursor change),
  tiny stretches packed (`stripSegs.ts packSegs`, 1500 buttons at most). test_overview (2 new), stripSegs.test.ts.
- [x] PF2 - start empty, the last work offered. Done 2026-11-29: `startWith` setting (empty default / last), `lastWork`
  (UI) from the autosave, kept unwritten until this start has files; restored by itself on a window reload (files still
  open) or a layout without files. Welcome *Continue where you left off*. e2e test_start_empty.py.
- [x] PF3 - the Messages page's editor keyed by its stream (same names in two files kept the first one's state); the
  title names the file. e2e test_channel `test_another_files_stream_is_worked_on_when_chosen` (fails without the fix).
- [x] PF4 - the byte-stream scan quicker, the same results. Done 2026-11-29 (part): `crc16_ccitt` = `binascii.crc_hqx`,
  Fletcher / XOR without a loop per byte, `_find_checksum` - the one-byte sums for every sampled frame at once
  (cumulative sum / xor), Modbus side by side (`_batch_two_byte`, frames <= 64 bytes), `_frame_rule`'s type lengths
  by a lookup table. 10.7 s -> ~6 s on the two files. Left: `_walk` (a Python loop per frame, ~1.8 s) - next if the
  owner's streams are still slow. test_bytestream (3 new: each fast checksum against its byte-by-byte definition).
- [x] PF5 - Clear / close follow everywhere (owner, 2026-11-29: "when the recordings are cleared, are Messages,
  Investigate... cleared too?"). Found: Clear everything reset the workspace but kept per-file UI state (quality, ...);
  closing one file left its message streams (listed still), lanes and per-file results. Done 2026-11-29: `runGone.ts`
  (forgetRuns / forgetAllRunState), `removeSignalRefs` drops streams and lanes of the signals gone, the Messages list
  shows open files' streams only. e2e test_clear_follows.py. *Clear work* (files stay) keeps stream definitions,
  conditions and the journal as before - the owner to say if they should go too.

- [x] PF4b - the walk on all headers at once (`_lens_at`, the next header and one-byte checksums for every frame at once),
  the decode cache 8 -> 32. Done 2026-11-29: test_bytestream `test_the_quicker_walk_gives_the_same_frames` (the old walk
  kept in the test as the reference, random streams with broken frames, three rules, with / without a checksum).
- [x] PF6 - the screen never waits behind an analysis (owner, 2026-11-29: "background computations must run apart; no
  requests piling up"). Done 2026-11-29: `svcore/offload.py` (`@offloaded`: bytestream `_decode`, `exchange`, channel
  `anomalies` / `clock_offset`, protocol `parse`, msginspect `inspect`) in a spawn process pool of HEAVY_JOBS, enabled by
  run.py (SV_INPROC=1: in place); `app.common.heavy` drops a queued job whose asker left (CURRENT_HTTP set by the
  middleware, HTTP 499); `api.ts latest(slot, ...)` - states, window stats, Inspector statistics, spectrogram, envelope,
  FFT, the Messages page's scans - a newer request in the slot aborts the older. Data request p95 105 -> 10 ms with six
  analyses running (docs/performance.md). tests: test_heavy_given_up.
- [x] PF2b - completely empty start (owner): the startWith setting removed; *Open the last work* in File ▾ and Ctrl+K
  (asks before replacing the tabs); Sweeps starts empty too (`lastStudies`, its start page's offer; a reload - this tab's
  sessionStorage - reopens by itself). e2e test_start_empty (3).
- [x] PF7 - decoding templates. Done 2026-11-29: routes/messages `/api/messages/decodings` (+ save, match), `.svdecode.json`
  beside the structures (not listed as structures), messages.ts `saveDecodingTemplate` / `applyDecoding` /
  `offerDecodings` (a toast after opening), the Messages page's offers and its library list. tests:
  test_decoding_templates (backend), e2e test_decoding_templates.
- [x] PF8 - a Python measure in a folder summary (owner's question: "many runs - read the files, compute, keep the
  result, without loading every run"). Decided: no free Python inside the report (a report is a document to share; code
  in it would run on every reader's machine and hide the computation) - the user's Python is a *measure* of the folder
  summary, beside readers and operations. Done 2026-11-29: summary `"python": "file.py:fn"` (+ signals, params, op),
  pyworker `measure` (its number, or op of the signal it returns), app pyops.measure in the operations worker, the CLI
  the same; a file it fails on is skipped and named. tests: test_python_measures.
- [x] PF9 - *Clear → All the work* takes all of it (decided): conditions, message streams, lanes, the journal too; Undo
  puts it back (the journal with it). e2e test_clear_follows (3).
- [x] PF10 - a splash (owner, 2026-11-29: "like a modern app"). Done 2026-11-29: `app/splash.py` (inline, no file or
  font); run.py opens the window with it at once and starts the server in pywebview's start function (`_serve`,
  `_window_boot`: then `load_url`, the drop paths bound on each load of the app's page, a server that cannot start said
  in the window); index.html carries the same splash, main.tsx removes it after the first frame. tests: test_splash
  (backend: the window's order with a fake pywebview; e2e: the page). NOT checked on a real window here (no display):
  the push session checks the Windows package once.
- [x] PF11 - pictures from PowerPoint / Word into the report (`editText.pastedFromPowerPoint`). Decided: tables and
  pictures are what belongs; a .pptx / .docx is not opened inside the report (copy-paste covers it, the files stay the
  source).
- [x] PF8b - a Python measure may return a dict (a column each, numbers or short texts). Decided (owner: "folders of
  runs, some only Python can read"): a folder becomes ONE table - your reader for the files only Python reads, the
  built-in or your Python measures for what to compute - then Sweeps' plots and the report. NOT a general script
  runner (no arbitrary scripts writing arbitrary files from the app: that is a notebook's or CI's job, and the
  command line `signalviewer-cli summarize` / `import signalviewer` already serve it).
- [x] PF6b - a worker never outlives the app (found by the whole e2e: test_setpoint_pairs failed late in the suite and
  right after it, never alone - a hundred stopped test servers had left their workers running). Done 2026-11-29: each
  worker watches its parent (offload `_watch_parent`: POSIX signal 0 / reparenting, Windows OpenProcess) and ends
  within a second. tests: test_offload (the same answer in a worker, errors as they are, a killed parent).
- [x] PF12 - Ctrl+K's Enter right after typing (the cause of test_setpoint_pairs' failures inside the whole suite, never
  alone: the pointer, left by the test over the full list, set `sel` past the short list's end; under load the effect
  that put it back to 0 came after the Enter). Done 2026-11-29: `sel` reset in onChange, Enter takes `items[sel] ??
  items[0]`. Reproduced 2 / 3 before the fix; 12 / 12 after it (6 under four busy CPUs).
- [x] Release 1.40.0 prepared: version in the five files + install.md, CITATION date, CHANGELOG 1.40.0 with highlights,
  README (en + he), features, messages, command-line, performance, limitations, GUIDE + he, validation page.
## UR - two independent reviewers of 1.40.0 (merged by the manager session, 2026-11-29); fixed in 1.40.0 (not tagged yet)
- [x] UR1 - the welcome's lines centred: `.welcome-card p { margin: 0 0 20px }` reset the `margin-inline: auto` of the
  line above it (same specificity, later) - margin-block now; the *More examples… Help → Examples* line centred under
  the cards; a gap under the *Or start from an example* eyebrow. Checked en / he, light / dark, 1411 and 1920 wide.
- [x] UR2 - an example with a map and plots on one screen (owner). `bi-ap-flight` is 2 x 2 like the README's hero
  (map, its track coloured by MODE.Mode; CTUN.Alt; ATT.DesRoll / Roll; VIBE; linkX; rowSizes [1.15, 1]) and first in
  the ArduPilot review (includes + defaultTabs). Templates take `trackColor` + `colorSig` on an object and `axis:
  "right"` on a signal (optional fields; old templates and sessions unchanged; templates saved from tabs keep them).
  The objects generator (*Position on the map*) for one file: the map beside a time plot of the object's altitude and
  speed (speed on the right axis), linkX - "a drone flight" now shows what its card says. Cards' texts and alts
  updated; the ArduPilot card's picture made again (owner, 2026-11-29: a clear map - the satellite picture, zoomed on
  the track, every tile loaded before the shot; SV_CARD_MAP=offline without the internet); the three pictures no card uses deleted
  (folderOfFlights, simVsFlight, twoFlights). Tests: backend test_template_matching (Flight tab + colour by mode),
  e2e test_welcome_cards (both demos), test_template_tabs / test_object_templates (Flight first; map + plot).
- [x] UR3 - desktop window: Back no longer returns to the splash - run.py `_go_to`: `window.evaluate_js("location.replace(url)")`
  (no history entry: the splash is a one-time opening), `load_url` only when the script cannot run; `load_html` kept for
  the failed page. test_splash (boot uses location.replace; the fallback). The real Windows window not tried here.
- [x] UR4 - one opening: the window's splash and the page's say the same (no version - it is in Help → About), in the
  user's language (Hebrew text, RTL) and theme, read from ui_settings.json (`splash.look()`; a theme never chosen: the
  Windows setting); the window's background colour from it (was fixed dark: dark → light → dark). The served page's
  copy of the splash is personalised by the server (`splash.personalise`), so the hand-over has no flash. test_splash
  (the two splashes' words agree in en / he, the served page carries the user's splash).
- [x] UR5 - empty start: no StageBar while no file is open and the one tab is as it came (App.tsx `pristine`); the side
  panel collapsed until a file opens or the user opens a panel (`panelChosen`, set by the rail and by any panel change;
  `shownPanel` in shell/panels.tsx; the rail stays). The welcome centred, its six cards above the fold at 1411 x 885
  (the trace's margin 18 -> 10 px). e2e test_start_empty (new), test_fresh_user (the library through Ctrl+K - no "+ ▾"
  on an empty start), test_first_minute (the rail opens the file list), test_welcome_cards, test_clear_follows.
- [x] UR6 - the top row's band (owner asked about main buttons there; both reviewers: no duplicates - CLAUDE.md, one
  place per control): the row is three groups (start / centre / end, the sides of equal flex so the centre is the
  window's middle when they fit); in the centre the work's name (`sessionPath` - set when a session is saved or opened,
  else "Untitled"; a dot while `wsRev !== savedRev`; a click = Save session, the tooltip names Ctrl+S) and the Ctrl+K
  search at min(520px, 40vw). Undo / redo, Settings, Help stay at the end. en + he (RTL checked). e2e test_calm_screen
  (new test), test_workflows (two tests adjusted: an exact click past a derivative another test left; the many-tabs
  test opens a file first - UR5), test_unsaved_close.
- [x] UR7 - Live settings in one place: there is no *Live ▾* (the Live button starts / stops; its right-click opened the
  settings - a hidden second entry, removed); the one place is *File ▾ → Live mode settings…* (Ctrl+K's *Connect MAVLink*
  opens the same; the MAVLink pill, shown only while a link runs, opens it to stop the link). msgpRunningHint,
  msgpLibHint (en + he), MessagesPanel's comment, docs/messages.md and features.md point to it. e2e test_file_help_menus,
  test_live_report, test_messages, test_features -k "live or link or mav".
- [x] UR8 - the right-axis / own-plot offers (store/actions/plots.ts): 12 s (`OFFER_MS`) and marked `plots` (a Toast
  field: about the plots on screen) - `usePlotNoticesGo` (shell/effects.ts) drops them when a page takes the plots'
  place (they followed to the Report); the notices' dock moved clear of the bottom plot's axes (inset-inline-start
  64 px, bottom 100 px). e2e test_flat_line_solo (new test), test_workflows, test_first_minute; test_plot_room now
  measures the ArduPilot demo's Attitude tab (UR2 opens it on Flight).
- [x] UR9 - the overview strip's flags row: shown only when the file has flags (OverviewStrip `nFlags > 0`); named
  *Flags* / *דגלים* (the tooltip says what they are) and never ellipsised (`.ov-flags-label`). e2e test_overview_strip
  (new test), test_checks_view, test_found.
- [x] UR10 - Messages: (a) Add a stream guesses only byte-like names (no fallback to any signal - ArduPilot offered
  ATT.DesRoll); otherwise *Choose a signal…* and the button waits. (b) The page with one file and up to three streams
  opens the first (no *Choose a stream on the left…* over most of it). (c) `plotTabs` (the serial-link demo's raw bytes,
  a messages plot...) takes the place of the empty starting tab, as a template does - no empty *Tab 1* before.
  (d) The demo's step 1 no longer says "nothing readable yet"; *Make one channel* is not offered for a TX + RX pair
  already listed as one stream. e2e test_messages (2 new tests, the example's tab asserted), test_channel,
  test_welcome_cards.
- [x] UR11 - Sweeps: the table's name was shown four times - the page head's title (FlowNav, `useStudyName` removed)
  and the copy right of the Table / Parallel plot tabs (RawStep `.sw-tabs-name`) are gone; the top row's chip and the
  Tables list stay. *Tick rows to open their recordings* is a muted line (`.sw-tick-hint`) until rows are ticked, then
  the button *Open N in Recordings*. A column of numbers has its header at the end (`th.sw-num-h`). e2e
  test_folder_of_recordings, test_sweeps_data_columns (adjusted), every test_sweeps_* and test_study_* file.
- [x] UR12 - Report: the editor's ↶ ↷ removed (the top row's undo the work; Ctrl+Z / Ctrl+Y in the text stay); the
  editor's tools are one row (`ToolRow` in ReportScreen.tsx: each tool's width measured once drawn, those past the
  row's width in a ⋯ menu *More tools*; the text direction and Help keep the end). e2e test_report_parts (new test at
  1411 and 1024 px), test_report_doc (its LaTeX test needs a TeX - none here), test_live_report, test_findings_report.
- [x] UR13 - the Files panel's head: "Files 73" (the word *signals* hidden under 330 px) - now the count keeps its word
  and a narrow panel drops *Files* instead (the rail's pressed Files names it): "73 signals". e2e test_name_tree.
- [x] UR14 - *Apply to all open plots* left Settings (an action, not a choice made once): the plots' ⋯ → *Restyle all
  lines* and Ctrl+K (same action, `applyLineDefaults`); Settings' New lines hint says where it is. e2e test_settings.
- [x] UR15 - the overview strip's how-to line (*Click: pick · Ctrl or Shift+click…*): already taught once (RV7) but it stood
  for the whole first session until the strip was clicked; it now also goes after 15 s, then lives in the strip's
  tooltip. e2e test_less_clutter, test_flat_line_solo.
- [x] UR16 - a11y: the Report's *A value* signal input, Create's number inputs (window, k, c, cutoff, the reference, a
  Python operation's parameters) carry their names (aria-label, beside the visible label); a plot chip's × says
  *Remove <signal>* (aria-label and tooltip). Checked headless: no unnamed input in Create over every operation.
- [x] UR17 - the *+N views* count on the views menu: a muted outline (it was a filled accent pill, the loudest thing on
  the bar). e2e test_template_tabs, test_less_clutter (now measured on the ArduPilot example's Attitude tab - the
  example opens on Flight since UR2: 56 controls, the limit).
- [x] UR18 - speed, measured headless here before / after (Playwright, the click to the view drawn): **Sweeps ->
  Recordings 152-166 -> 64-71 ms** - the Recordings area stays mounted under Sweeps (`display: none`; its notices and
  demo line only while it is shown, so a message is not shown twice); **the ArduPilot map 1.49-1.74 s -> 0.94-0.96 s**
  - `mapPreload.ts`: the map's code (Globe3D + CesiumJS, still lazy chunks outside the main bundle - checked in the
  build) fetched when the pointer reaches or the keyboard focuses a map example's card, when a map example opens, and
  when a template with a map is applied (while the server resolves its names); **Settings 62-70 ms (first) / 25-37
  ms** here (the reviewer measured 217 ms on a slower PC): the rows below the fold `content-visibility: auto` - a small
  gain (70 -> 62 ms); keeping the dialog mounted was not done - its Escape handler would stay live while hidden.
- [x] UR19 - Messages: *The channel* after the four steps, folded until step 2 has found the messages (then opened
  once by itself). StreamEditor `details.ch-fold`, ChannelView `bare`. e2e test_channel, test_messages.
- [x] UR20 - Ctrl+K: one *Confluence…* entry whose four ways open as a second list (Backspace / Escape back); the right
  column holds the shortcut only; "Clear: the report" in lower case after the colon; ] / [ as shortcuts. e2e
  test_calm_screen (new test), test_features.
- [x] UR21 - the report editor's toolbar: one *Insert ▾* menu in words (table, math, a LaTeX block, a callout, a page
  break, a picture, a comment), first on the row; RTL / LTR in words. docs reports (+he). e2e test_report_parts.
- [x] UR22 - Settings: a filter field (every word of a row's name or hint; a matching heading keeps its section; none
  found said; Escape empties it first) and the sections to jump to, sticky. e2e test_settings (new test).
- [x] UR23 - start-up loads one language: i18n/he/ (every area's Hebrew, the Sweeps' too) a chunk of its own -
  `loadLang` before the first frame in Hebrew, on a switch, else 4 s after the start (a Hebrew report from an English
  app); Vitest's setup loads it. An English start: 1472 KB at `.app` here (the review: 1770 KB); the he chunk 292 KB.
  The 800 KB budget stays a miss (React 206 + the app 442 + English 311 KB) - the rest would mean splitting the app's
  own code by area. e2e test_splash, test_tour, the files with Hebrew.

## R41 - the review round of 1.41.0 (a manager and five category reviewers, 2026-12-01; owner: a complete release)
UX
- [x] UX-1 (MUST) - a session or the autosave no longer sets the theme, language or text size (the fields stay in ui.*)
- [x] UX-2 - fields and Settings' section chips in the theme's colours (a `:where` base in the theme tokens)
- [x] UX-3 - English singular also after describing words ("1 derived signal")
- [x] UX-4 - one name for clearing this tab's plots (StageBar ⋯ stays where U7 put it, Ctrl+K, File ▸ Clear)
- [x] UX-5 - the Hebrew Settings hint names the commands as the Hebrew menus do
- [x] UX-6 - CLOSED, not changed: "Save as template" in three places stays (earlier owner decisions)
- [x] UX-7 - the RTL fold arrow, the Inspector's aria name, the narrow stage bar
PERF
- [x] PERF-1 (MUST) - map pictures, report maps and the offline 3D page thinned with `path_thin`, not a stride (needle tests)
- [x] PERF-2 - plot data from the block summaries from one block per pixel (`per_bin >= BLOCK`; brute-force test)
- [x] PERF-3 - the Sweeps brush selection 4× faster (`rows` kept for routes/sweep_tables.py)
- [x] PERF-4 - GeoChart / XYZChart out of the start-up bundle; the browser budget re-baselined (1300 KB)
- [x] PERF-5 - the TabBand out of the cursor's frames when the tab has no lanes
AUTO
- [x] AUTO-1 (MUST) - a state signal never sets a formula's / condition's / operation's time base nor ends it (operand
  order; held onto the other input's base, no union of times); AUTO-1b: the app Store passes the run's end (the last
  mode lasts to the end of the file), `svcore/analysis.py` BINARY / MULTI ops hold a state (test_state_hold.py)
- [x] AUTO-2 - limit checks fail on an infinite value
- [x] AUTO-3 - `cli sweep --question` ignores a column removed in the study's cleaning (`removed`)
- [x] AUTO-4 - `cli report` exits 1 when a file could not be read or its report failed
- [x] AUTO-5 - time-weighted mean / rms / std in the Runs matrix, the folder summary and `cli summarize` only (the
  legend's windowstats stay sample-based, owner); the Runs matrix says *time-weighted* (en + he)
- [x] AUTO-6 - formula messages for an empty / one-sample signal; at-a-glance max/min time skips inf
COH
- [x] COH-1 - one Hebrew name for Sweeps, מעטפות ריצה; English docs say sweep
- [x] COH-2 - the column role is Scenarios; conditions are the goal's rules (id `hold` unchanged)
- [x] COH-3 - one name for the Runs matrix
- [x] COH-4 - From a folder of recordings… in one place
- [x] COH-5 - one report mechanism: `[[sweep]]` in reportDoc PARTS (backend `app/reportparts_sweep.py` through
  `app/sweep_report.py`, conditions through `store.evaluate_condition`, maps through `mapimage.py`); Sweeps' Report…
  inserts it and opens the Report screen; the CSV answer is File ▾ → Export the answer (CSV)…; ReportDialog and
  studyReportDialog removed; `/api/sweep/report`, the study report, `cli sweep` / `cli report` kept
  (test_report_sweep_part.py, reportReady.test.ts, e2e test_sweeps_flow / test_sweeps_workspace through the Report screen)
- [x] COH-6 - Sweeps marks and shadows from the theme
- [x] COH-7 - the study file's name and unsaved dot in the top row; closing asks about an unsaved study
MKT
- [x] MKT-1 (MUST) - the docs home and the gallery name the welcome screen's six examples
- [x] MKT-2 - the PyPI page links to the Hebrew section instead of showing it left to right
- [x] MKT-3 / MKT-4 - the README rewritten (en + he)
- [x] MKT-5 - PyPI classifiers and keywords (Development Status 5 - Production/Stable; the owner may prefer 4 - Beta)
- [x] MKT-6 - Open Graph / Twitter tags on the docs site
- [x] MKT-7 - current test counts on the install page; the Live card names serial, UDP and TCP
- [x] MKT-8 - the README's Python lines say the example path is a clone's

INS (owner, 2026-12-01: "a solver that turns accelerometers and an IMU into position and velocity in a frame of my
choice, and adds it to the map as an object" + "it needs initial conditions")
- [x] INS1 - IMU navigation: op "ins" (`svcore/ins.py`): specific force (FRD / FLU, m/s² / g) + attitude (Euler,
  quaternion, or gyros integrated from a levelled start, heading typed or found from the GPS), dead reckoning or GPS
  aided (9-state Kalman filter - position, velocity, accelerometer bias in body axes - stepped once per GPS sample,
  the motion between samples in closed form from cumulative integrals of a_n and R_nb; RTS smoother; a GPS jump
  gated out and counted in the report). Initial conditions: `t_start`, `still` (bias + levelling), starting point
  (`ref` manual / the GPS's first sample), `v0`, `roll0` / `pitch0` / `yaw0`. One derived signal per axis
  (`out` pos / vel, `frame`, `axis`), the solution cached by the sources' values and the parameters without the axis
  (one solve for six outputs; 1 h at 400 Hz + 10 Hz GPS ~6 s, ~0.5 s per further axis). UI: Create signals ▸
  *IMU → track* (`InsSection.tsx`, names suggested by `frames.ts suggestIns`), outputs as groups `ins_pos_<frame>` /
  `ins_vel_<frame>` and an object (navigation, dashed) on an existing / new map or 3D plot. Tests: backend
  `test_ins.py` (8: initial velocity, start time + still bias, gyros + start heading / levelling, GPS-aided accuracy
  and bias, a GPS jump, heading from the GPS, messages, one solve per solver); e2e `test_ins.py`. Not modelled: the
  Earth's rotation, gravity with height, lever arm, misalignment (docs/limitations.md).
- [x] INS2 (owner, 2026-12-01: "some values come from a simulation, not a flight; keep it simple and fast") -
  `acc_kind` specific / kinematic / auto (median |a| near g = an accelerometer), `acc_frame` body / NED / ENU with
  `att` "none" (no attitude sources; R an identity view, no memory); stops (`zupt`: candidates from the gravity-free
  acceleration over 0.5 s (+ quiet gyros), accepted where the speed integrated since the last stop is small, the
  drift before a stop removed in a line - O(n) from one cumulative integral: 1.4 M samples 0.7 s); a GPS outage
  (`gps_off`) with the drift at its end in the report; the toast says what the solver found. UI: two selects, a
  checkbox, two numbers in the same form. Tests: backend test_ins.py 13, e2e test_ins.py 2.
- [x] INS3 (owner, 2026-12-01: "6DOF needs the gyros, the accelerometers and initial conditions") - att "gyro" was
  already the strapdown 6DOF solution with its initial conditions (roll0 / pitch0 / yaw0, v0, the starting point);
  now said so (*Gyros - 6DOF*, a hint) and the attitude is an output: `out` "att" (roll / pitch / yaw in degrees from
  R), the group `ins_att`, and it orients the map object. Tests: backend test_six_dof_attitude_from_the_gyros, e2e
  test_six_dof_from_gyros_and_accelerometers.
- [x] INS4 (owner, 2026-12-01/02: "a 15-state filter; the Kalman matrices need initial conditions; with or without a
  GPS, with which Kalman, and compare with the position, velocity and angles I have") - backend: 15 states (p, v,
  attitude error, b_a, b_g), closed loop every CHUNK_S = 5 s (the gyros integrated again from the corrected attitude
  without the bias; the feedback an input of the next step, so RTS runs over it), a second pass from the smoothed
  start when it moved (at most PASSES_MAX); `kf_states` 15 / 9; P0 / Q / R parameters with case defaults
  (`kalman_settings`); `ref` "signals" without aiding; the gyros integrated as a parallel prefix scan of quaternions;
  the steps' matrices built at once, the smoother's gains batched, memory bounded per stretch. The heading from the
  GPS uses the start only and 1 s velocity changes. UI: the Kalman choice, a folded *Kalman: initial conditions
  and noise*, *Solution name* (groups `<name>_pos_<frame>` / `_vel_` / `_att`), *Starting point: the GPS's first
  sample*, the file's own solution added as the reference (setObjectPair) and *Compare…* in the toast (Compare
  objects). Tests: backend test_ins.py 17 (15 states find the gyro bias and attitude, P0 matters, 9 states drift,
  dead reckoning from the GPS), e2e test_ins.py 3 (two solutions + the reference, Compare opens with the file's own as
  reference).
- [x] INS5 (owner, 2026-12-02: "control the solution, the dt; keep the app fast") - `dt` (the IMU averaged over
  windows of dt before integrating, `_resample`, reduceat - O(n)), `kf_every` (one GPS sample per interval); the form's
  two fields, the solution name carries them. 1 h at 400 Hz, 15 states: 15.9 s -> 9.0 s (dt 0.01) -> 4.3 s (dt 0.02,
  5 Hz updates). Tests: test_integration_step_and_kalman_rate, test_a_solution_comes_back_from_a_session.
- [x] R42 Release 1.42.0 - IMU → track (INS1 - INS5); validation V30-V32; README / docs reviewed; the whole e2e
  (591 passed; welcome_cards green alone, the LaTeX test needs TeX).

## R48-F - the app shell: legibility, access, welcome (design review round R48, session F, 2026-12-07)

- [x] R48-F1 no text under 11 px at the 100 % text size: `--fs-3xs`, `--fs-2xs`, `--fs-xs` are all 0.847rem (11 px at 13 px;
  the tokens were 9 / 10 / 10.5 px), `.cp-tick` and `.lk-f` use tokens; the rail keeps 64 px (button 62, no side padding) so
  "Investigate" fits - a 72 px rail cost `test_plot_room` 0.15 % of the window (the space rule). Sweeps' own CSS uses
  `0.846rem` literals (10.998 px - not edited here). `--fs-glyph` (a sign inside an 8 px dot) is a glyph, not text.

- [x] R48-F2 `.file-tag` letter by contrast: `tagInk.ts` (`tagInk` / `tagStyle`, WCAG, black or white - the better is always
  >= 4.58:1) sets `--tag-ink` beside `--tag` at the five places a tag is drawn; `.hicon.ok` uses `--bg` for its ✓ (dark 2.2 -> ~8:1).
  Tests: `tagInk.test.ts` (palette + a sweep of the colour cube), e2e `test_file_colours` (computed contrast, both themes).

- [x] R48-F4 the Checks rail item with no file: `aria-disabled` (not `disabled`), focusable; a press says `chkNone` in a notice.
  e2e `test_navigation` (the old `is_disabled` line now checks `aria-disabled`; Playwright counts it as disabled, so `force=True`).
- [x] R48-F5 `<SkipLink>` in App.tsx, the first Tab stop (position: fixed - no grid cell - parked above the window until focused);
  Enter focuses the first visible `main.stage / .stage-panel / .sw-center / .rd / .cp-main`. en + he `skipToContent`. e2e `test_navigation`.

- [x] R48-F6 welcome at <= 800 px high and >= 1000 wide: 3 cards across, `.ex-pic` 16:5, no trace over the title, tighter
  margins (welcome.css, one media block after the card rules) - 1280x720 shows six cards + the hint (was 2). The light thumbnails'
  pale strokes are not touched (they are the pictures themselves: `make_readme_media.py --only examples` - owner's call).
  e2e `test_welcome_cards` (a short window; the columns test now 2 at 1280x900, 3 at 1280x720).

- [x] R48-F3 top bar at 900 px: NOT REPRODUCED on main of 2026-12-07 - `documentElement.scrollWidth` = innerWidth at 900 (and down
  to ~845) in en and he, with a file, the Inspector, Live, Sweeps and Report; the top bar already collapses to icons at <= 1100 px.
  No collapse into "..." was added (it would be a second overflow for nothing). A guard e2e (`test_calm_screen`) and `limitations.md`
  (now "about 850 px") say what is measured.

## R48-C - the reports (design review round R48, a supervisor session, 2026-12-07)

- [x] R48-C4b (found checking the PDF) the PDF's tables: each column as wide as its content, a long header wrapped, a
  table too wide in a smaller type (down to 6 pt) - the best-sets cells printed over each other; a picture whose
  base64 held the letters "svg" was written "[Lines]" in PDF and Word (the type is checked now, not the whole URL).
- [x] R48-C8 the Report opened from Sweeps with a table / study open, on the untouched default report, offers the
  Sweeps report first (`ReportScreen` `.rd-start`: *Start with the Sweeps report* - `ready()`, one Undo; *Write my
  own* hides it; a written report is never replaced). Where the Recordings rail belongs (CLAUDE.md "where a control
  belongs"): the Report is an area of the top row and the rail's tools (Data, Create, Compare, Investigate, Messages,
  Checks) act on Recordings, not on a report - the rail is not beside the Report (`App.tsx` `reportShown`), the top
  row's *Recordings* brings it back. en + he; docs reports (en + he). e2e test_report_parts
  test_from_sweeps_the_sweeps_report_is_offered_first.
- [x] R48-C3 one visual language in the Sweeps report: the app's colours for the same meanings (holds = the app's
  green #2f9e68, the others its grey; they were orange); the Lines, Map, Points and iterations drawn in the Across
  charts' style (no box, light grid, grey ticks, the column's width) and live in the page through `live_figure`
  (hover, legend, zoom) - the picture stays for PDF and Word (`sweep_report._live`; Lines live up to 3000 sets);
  every parallel-plot axis name whole (`reportparts_base.axis_names`: broken at " · " / "_", every other one lifted)
  in the Sweeps Lines and the Across report's picture and its live page (the JS widget: two rows, names broken, the
  top margin grown, round numbers on the axes); a cell of numbers reads left to right in a Hebrew table (`td.num`).
  Tests: test_report_sweep_part (live, colour), the drone report en + he and payload_transfer looked at, 1400 / 420.
- [x] R48-C6 the Across report reads plainly (`sweep_transfer`): (a) the title states the question - "Which setting to
  choose when payload_kg is not known for sure" / "Which filter_hz to choose, and the best of the other parameters for
  each" (en + he; still the study's own words when edited); (b) *{goal} at every value* joins the values only when
  they are in the numbers' order - in the likelihood order (2, 1, 3) points and each value's best as a dash, no line -
  and the chosen sets sit a little apart so two with one goal both show; (c) the Summary is one line per set without
  code marks, a condition's values together ("fails at payload_kg = 2, 3 (limited by tracking_error_deg ≤ 4)"),
  nothing left out; (d) the parallel plots' axes show round numbers (`reportparts_base.nice_ticks`), not the raw
  ends. Tests: test_sweep_transfer test_the_across_report_reads_plainly (+ titles in test_sweep_decision, e2e
  test_sweeps_decision).
- [x] R48-C4 one content width on every report page: text 75ch (~630 px: paragraphs, lists, quotes, callouts),
  figures and tables the column (960 px: `main` 1008 px with its gutters; the live charts, pictures and the decision
  block's frame - it was min(1100 px, the window) - fill it, a picture never past its own size); a wider table scrolls
  in its own box; a long path or SHA-256 wraps instead of widening a phone's page (it was 560 px wide at 420). The
  best-sets table has one column per limit, "roll_error_deg ≤ 5 · worst (margin)" = "4.128 (0.872)", so its headers
  do not wrap to four lines (`sweep_report.table(merge=)`).
- [x] R48-C5 one number formatter for report tables (`reportparts_base.fmt_column`): a column written one way down -
  the decimals 4 significant digits of its typical (median) value need, fewer when every value is exact with fewer
  (0.01 / 0.02), whole numbers whole, very large / small in 4 significant digits; the Sweeps best-sets table, the study
  file's answer, the Across *sets* and *values* tables; the verdict's numbers are the table's (`sweep_report.cell`).
  The CSV exports keep every digit. Not done: the full value as a cell's tooltip - a report table is Markdown in the one
  document (no attribute per cell). Test: test_report_sweep_part test_one_number_format_down_a_column.
- [x] R48-C1 the Sweeps part opens with the answer in words, computed from the study (`reportparts_sweep.verdict`):
  "12 of 45 parameter sets hold every limit in all 18 combinations. The best, kp_roll 0.2 · ki_roll 0.02 · filter_hz 10,
  gives energy_wh 47.86 in its worst combination - the lowest of the sets that hold. Its margin to each limit: ..."; none
  holding: the limit no set meets (or the one met by fewest) and the closest set with its shortfall; no goal: said; a
  study file: the best set after the count. en + he (`sv_*` in reportparts_base). Test: test_report_sweep_part.
- [x] R48-C7 the "Drag to zoom ..." line is no longer printed at the top of every report: a written report shows it
  once, small, just above its first live plot, and a report with none has none (`reportdoc._with_hint`,
  `report.hint_html`). Test: test_report_doc (backend) test_the_zoom_hint_only_beside_the_first_live_plot.
- [x] R48-C2 a ready report's prompts ("Write the conclusion here.", "Write here what the runs were for...") left
  unreplaced are not in the saved / exported report (HTML, PDF, Word, LaTeX, Confluence); the preview shows them dim
  (`editText.dropPrompts`, `reportDoc.reportPrompts` - both languages). Tests: Vitest editText, e2e test_report_doc.

## TR - Sweeps across a column's values (owner, 2026-12-03)

- [x] TR1 (owner: "a column I would choose the parameters by one of its values, but I want to see how the parameters
  behave at its other values - choose for 3, see 2 and 1; the constraints (which one limits) and the optimization
  column, as graphs; a process, generic and automatic, ending in a configurable report") - `svcore/sweep/transfer.py`:
  per value the question answered on that value's runs (the column `ignore`, its conditions dropped - Split by's
  answer), sets matched by their parameters; each anchor's best k looked up at every value: holds, goal, loss against
  that value's best (`lossPct`), rank, each condition's worst / margin / margin as a share of the limit (`norm`), the
  limiting one (`binding`: the smallest norm); the robust anchor `*` = the sets holding at every value, the best worst
  case. One answer for all (`_condition` / `answer` of evaluate.py). `app/sweep_transfer.py`: the report as Markdown
  with three matplotlib figures (loss % across the values, the loss table, the margins per set - data-viz palette,
  fixed order by value), en + he, written through `reportdoc.build_doc` (html / pdf / docx) or md / csv / json;
  `include` picks the parts. `POST /api/sweep/across` (the answer, or the report with `format` + `path`); `[[sweep]]`
  carries it when the page sends `across` (reportPart.ts); CLI `sweep-across` (exit 0 / 1 / 2;
  `evaluate.question_of_study` now shared with `sweep`). UI: Results ▸ *Across a column* (`AcrossView.tsx`, a centre
  tab - `Center` "across"; `question.across` optional, one undo step via `setAcross`; SVG charts LTR in Hebrew too).
  Example `sweepAcross` (`make_payload_transfer.py`, generated: payload 1 / 2 / 3, 60 sets x 6 scenarios). Tests:
  backend test_sweep_transfer.py (11), the example list; e2e test_sweeps_across.py (3), test_welcome_cards (the Help
  count 23). Docs: GUIDE (+ he), features, command-line.
- [x] TR2 (owner, 2026-12-04: "for each value I choose, parameters for it alone; what if the drone's weight is
  actually different - the price in the goal and in the constraints: a violin plot, x the column's values, colour the
  value the parameters were chosen for, each violin the result over the scenarios; and a second graph of the
  constraints' values at the other values - do they exceed, which one limits") - `transfer.py`: each cell carries
  `runs` (the set's runs at that value: scenario label, the goal column, each condition's column - a per-set column
  repeated), `perValue[].bestRuns`, `conditions[].op`. Report: `fig_violins` (dodged violins + every run a dot, the
  dash = worst case of each value's best, ✗ / red outline where it fails) and `fig_constraints` (one panel per
  condition, the limit line, runs past it red with k/n, ▲ the binding one); parts `violins`, `constraints` (CLI
  `--only` too). UI: `Violins` in AcrossView.tsx (SVG, KDE outline like matplotlib's, dots spread by rank, a tooltip
  per run with its scenario). Tests: backend `test_each_run_of_a_chosen_set_at_each_value`, the page's 5 figures;
  e2e test_sweeps_across (4 charts, 72 runs per chart, 10 runs past the overshoot limit). Docs: GUIDE (+ he), features.
- [x] TR3 (owner, 2026-12-04: "add the parallel plot filtered for each parameter set, coloured by the optimization
  result (score or ranking), the user chooses the colour; 'עומדים' on the last page is unclear - 'meet every
  condition'; the words of this template must be editable; a report that runs and builds itself for other tables
  too") - `transfer.py`: `runs.values` (each scenario column and output, run by run, at most 40 outputs), `scenarios`,
  `outputs`. Report: `fig_parallel` (one plot per drawn set, shared scales, limit mark + shaded past it, viridis one
  scale; `#rank` reversed, failing cells grey dashed), part `parallel`; `texts_of(lang, opts)` - `opts.texts[lang]`
  over S (empty = default); `markdown` / `write` take `opts` (the spec) from the API, `[[sweep]]` and the CLI
  (`--colour`, `--config` with `texts`). `GET /api/sweep/across/texts`. UI: *Colour by* (`question.across.colour`),
  `Parallel` (SVG), *The report's words* (`Words`, `question.across.texts`, one undo step on blur); templates keep
  `question.across` as it is. "Hold" -> "Hold every condition" (he: עומדים בכל התנאים). Example reports en + he in
  examples/sweeps (`tools/make_payload_transfer.py --report`) with payload_transfer_README.md. Tests: backend
  parallel rows / colour, words (study's, empty = default, CLI), the texts API; e2e the 4 parallel plots, colour by
  rank, a word kept and in the saved report.
- [x] TR4 (owner, 2026-12-04: "in the exported report the parallel plots name the columns only on the first; the user
  should choose the colour by a column of his choosing; the aim is that he filters by himself") - the picture names
  the axes over every plot; the HTML report gets the page's own parallel plot before the picture (`_interactive`,
  `parallel_data`: every run with every column, the limits; vanilla JS + SVG, offline, no library): *Colour by*
  (the rank or any numeric column; the scale follows the runs kept), the sets shown, a drag along an axis keeps a
  range on every plot (a click clears it), the count kept; the picture is hidden on screen and printed. Test: the
  page's data (backend).
- [x] TR5 (owner, 2026-12-04: "why is the writing itself not in the report's usual place - there is a report in the
  app; maybe make it general instead of under Recordings?") - `sweep_transfer.piece` (one part, no heading / note),
  `skeleton` (headings + notes as text, each part `[[sweep across KEY]]`); `[[sweep across [KEY]]]` in
  reportparts_sweep `_across_part` (arg passed from reportparts); `POST /api/sweep/across` `skeleton`; AcrossView's
  *Put in the report* -> `putAcrossInReport` (once). The Report beside the areas in the top row (`AreaSwitcher`,
  `data-area=report`, toggles back); its rail button hidden (`PanelDef.hidden`) - one place; the document stays in the
  workspace (sessions unchanged). e2e: the tests that opened the report from the rail use the top button; new
  test_sweeps_across test (the text, the live parts in the preview, the tab).
- [x] TR6 (owner, 2026-12-04: "the filter per column is to show robustness against the chosen parameter set - now I
  see it without the parameters") - the parameters are the parallel plot's first axes (report picture, page, app);
  `transfer` carries `every` (every set's runs at every value with its rank and holds there, up to 6000 runs); the
  page's plot *Show: every set in one plot* (the chosen bold) and *n of N parameter sets have a run kept*.
- [x] TR7 (owner, 2026-12-06: the Report lives in one place - the top row; its leftover inside Sweeps removed) - the
  Results tab `report` (CenterTabs, SweepsArea, ReportStep.tsx -> `exportPlot.ts` + `JournalFold.tsx`) is gone; the
  journal + iterations are a folded `details.sw-journal-fold` in ResultsSide (same classes / labels); `"report"` left
  `MAIN_CENTERS` (still a `Center` - old studies parse; `normCenter("report")` = `"lines"`). One way to open / close
  the report: `actions.openReport()` / `closeReport()` (store/actions/view.ts) with the UI-only `reportFrom` (ui
  slice) - TopBar's Report and area buttons, putInReport / putAcrossInReport, CommandPalette (Report offered in every
  area), the `rdAdded` toasts (reportDoc.ts, messages.ts), ComparePanel, reportReady.ts. Removed i18n swToolReport,
  swReportIntro, swReport; CSS .sw-report-page / -preview / -tab. Tests: Vitest store/reportOpen.test.ts,
  sweeps/model.test.ts; e2e test_sweeps_flow (`_sweep_report` via File ▾ ▸ Report…, `_step("report")` = the journal
  fold, new test_the_report_has_one_place_and_returns_to_sweeps).
- [x] TR8 (owner, 2026-12-06: the one report must combine Recordings and Sweeps reliably) - `[[sweep NAME]]` /
  `[[sweep NAME across KEY]]` (reportDoc `sweepRef`, `matchSweepName`: any case, extension optional, of two of one
  name the active one); `SweepSource` gained `data(lang, name)`, `has`, `names` (ReportScreen's suggestions
  `sweep <name>`), `ready`; a name not open -> `rdSweepNotOpen` (en + he) in its place. `prepareDoc` awaits
  `sweepsForReport` when the text has `[[sweep`: loads sweeps/reportPart (the lazy chunk) and, with nothing open,
  `reopenLastStudies` (moved to sweeps/reopen.ts, the area's own) and waits for `sweepsIdle` (exported from
  state.ts). putInReport writes `[[sweep NAME]]` (plain when the name cannot be held or is shared; a document with
  it or an older plain `[[sweep]]` is only shown). Fix found by it: `reopenLast` ran when the area mounted again
  after a reload (sessionStorage flag) and doubled the studies - now not once studies were opened this start
  (`restored`). Tests: Vitest sweepRef.test.ts; e2e test_report_mixed (a recording's tab + two tables by name in
  one HTML, a name not open, no doubled studies; after a reload the report opens the last studies).
- [x] RT1 (owner, 2026-12-06: "a template for a full flight and test, one for Sweeps, one that joins them - all in the
  examples with a way to keep the template; think how it fits with recordings and Sweeps having to be loaded").
  Decision: a template is text of generic parts and names no file - the data comes from what is open when the report
  is made (a part with nothing to find says so; TR8 reopens the last studies for `[[sweep]]`), so a kept template
  serves the next flight. reportReady.ts: ReadyId `fullTest` / `sweeps` / `combined` (`templateText`; `sweepLines`:
  plain `[[sweep]]` for one open table, `### NAME` + `[[sweep NAME]]` for several), offered by what is open
  (`readyReports(scan, lang, sweeps)`); `openTemplateReport` (an existing report keeps its text, the template goes
  after it once); `onMyReports` refreshes the library's ★ list. Examples (fs.py EXAMPLE_SETS, `open: "template"`):
  reportFullTemplate (report_demo/mission_ref.csv + its new mission_ref.checks.json: 5 requirements, the bank angle
  fails), reportSweepsTemplate (sweeps/drone_tuning.svsweep), reportCombinedTemplate (both); templateExample.ts
  opens the recordings, the .svsweep (openStudyPath) and waits for its answer, writes the template, and the demo
  line's one step keeps it (demoGuide `noFiles`). Help -> Examples group *Report templates*. Tests: Vitest
  reportReady.test.ts; backend test_examples_listed; e2e test_report_templates (3), test_welcome_cards (26 examples).
- [x] Release 1.45.0 (TR7 + TR8 + RT1) prepared 2026-12-06 - the owner tags v1.45.0.
- [x] TR9 (owner, 2026-12-06: "a template like Across with more than one working-assumption variable"; answers: "1. a
  new role in the Columns step 2. compute everything 3. from all combinations, with a place to filter some or relate
  them (by index, permutations) - an example with 3 variables"). svcore/sweep/transfer.py: `combinations` (the
  product of the kept values the table has, or `index`, minus `drop`), a combination = one value labelled
  `a / b / c` (SEP), `_Value` matches every column, `sensitivity` per chosen set (each assumption alone wrong: cells,
  ran, fails, worst loss among cells that hold), `MAX_COMBOS` 64, `progress(n, m)`, `spec_columns` (spec.columns ->
  question.assume -> spec.column) / `transfer_spec`. app/sweep_transfer.py: part `sensitivity` (table + heat map),
  slanted labels, at most 8 drawn anchors. Job `sweepAcross` (routes/jobs.py). CLI `--column` repeated, `--pairing`,
  `--drop`. Frontend: Question.assume, AcrossSpec columns / pairing / drop, ACROSS_PARTS + sensitivity;
  studyState `assumptionsOf` / `acrossOf` (anchors and drop reset when the assumptions change); state `setAssume`,
  `setRole` keeps `assume` only while the role is hold; RolesStep choice `assume` (role hold + assume); AcrossView:
  the assumptions as chips, Combinations (all / index), the combination list (untick = drop, no runs greyed), the
  job with a progress bar and Stop (cancelled when the question changes), the Sensitivity table; reportPart uses
  `acrossOf`; applyTemplate keeps `assume` by name. Example `sweepAssumptions` (make_mission_assumptions.py: payload x
  wind x air temperature, gusts a scenario, 24 sets, 1,296 runs; the study drops 3 / 12 / 40). Tests:
  test_sweep_transfer (6 new), Vitest assume.test.ts, e2e test_sweeps_assumptions (3), examples lists / count 27.
- [x] TR10 (owner, 2026-12-06: "a chart that shows what the optimized output gets in every option") - transfer.py
  perValue `goalRange` (the goal over the sets that hold, [min, max]); app/sweep_transfer.py part `level`
  (`fig_level`: the band, each value's best, the chosen sets - one line per set, the legend under the chart when long;
  headings may name {goal} - `_title`); AcrossView `LevelChart` (slanted labels for combinations); ACROSS_PARTS +
  level; the payload example's reports made again. Tests: test_sweep_transfer (goal range, the part en + he, 7
  pictures), e2e test_sweeps_assumptions / test_sweeps_across (the bands).
- [x] LF1 (owner, 2026-12-06: "an 800 MB file took long - the app must not get stuck because of computations; think
  of a good plan") - measured on a 400 MB CSV (3 M rows x 15): a recording opens in 1.8 s (pyarrow, its own job with
  progress since P4; the next time from the cache in 5 ms); Sweeps took 6.5 s in ONE request (read 0.9, the Parquet
  copy 1.4, `describe` 3.8 - a hash pass per column) with no sign of life. Done: Sweeps opens through the job
  `sweepOpen` (routes/sweep.py `open_table(path, progress)`: phases read / columns, cancel between them;
  sweeps/api.ts `open` -> followJob with the bar after 400 ms, `quietMs`), `describe` on a thread pool from 5 M cells
  (pandas' unique releases the GIL: 3.4x on 4 cores, the same answer), the cache copy written in a daemon thread
  after the table is open (`io.wait_cache` for the tests) - 2.3 s. Tests: test_sweep (job, phases, cancel, threads).
- [x] Release 1.46.0 (TR9 + LF1) prepared 2026-12-06 - the owner tags v1.46.0.
- [x] LF1b (owner, 2026-12-06: "the delay was on an 800 MB CSV - not opening it, but Across a column and putting it in
  the report") - `transfer.py`: `_Value` reads whole columns (`_num`, `_raw` sliced, not cell by cell), scenario
  labels only up to `MAX_NAMED` runs; `transfer_spec` memoized (`_MEMO`, 4 answers by table identity + question) so
  the report's parts reuse the tab's answer; `for_page` - a value past `PAGE_RUNS` runs goes to the page as per-pixel
  levels with counts (`w`, `n`; min and max exact). `sweep_transfer.py`: violins one dot per pixel with its count
  (`scatter`), parallel lines in one `LineCollection`, deduped per pixel, a density image past `DENSE_LINES`
  (`np.bincount`), built from columns (`_parallel_cols`); `parallel_data` checks `MAX_LIVE` before building rows;
  `piece()` cached while its answer is in `_MEMO`. 2.7 M runs: transfer 53 → 1.3 s, report pictures ~5 min → 5 s.
- [x] TR11 (owner, 2026-12-06: "order the assumptions from the likely to the less likely") - `AcrossSpec.order`
  {column: values, most likely first}; `transfer(order=)` sorts the values / combinations by `likely_order` (the sum of
  the values' places, then place by place; unlisted after) - every chart and table follows `values`; `r["order"]`, the
  report's line `order`; AcrossView *From the most likely to the least* (‹ › per value, the table's order back);
  `combosInLikelyOrder` keeps the tab's combination list in the server's order; CLI `--order COLUMN=V1,V2`.
- [x] TR23 (owner, 2026-12-07: "yes, yes and ★" - "the decision maker likes one greedy offer with a good result and
  sometimes a risk, one really safe with low performance and a compromise in between; nothing unnecessary - a tool to
  decide") - rules (decision.py + decision_core.js, compared on every what-if, now also on payload_transfer): the
  trade-off computed before the recommendation; ★ = its knee when there is a front (`knee` option when no other has
  that set); `proposals` greedy / compromise (knee, else Balanced) / safe with x, y, fails, `same`; the decision for ★
  or safe: use, greedy (its breaks or loss), safest. Page: `#props` cards (merged when one setting), the decision
  needed, the recommendation one folded line, the main picture by situation (`renderTrade`: trade-off with a front,
  else `needsHTML` - each limit's needed value as a bar, Apply, the unsolvable cases), Tune for…: the goal and the
  critical limit (the others folded); Present 9 slides (question, offers, main picture, ...); the store key carries the
  study's order and limits. App: the tab *Decide* shows the page's view (`/api/sweep/across` `format: "page"` ->
  `DecisionFrame`, sized to its content, the app's theme, Present full window); React keeps the bar (column / order /
  combinations / *The report shows*: the decision or with the engineers' appendix - `include` / save / put in the
  report); the old charts only when the decision cannot answer (or / objectives / robust: `AcrossBody` with the
  reason); anchors / top / robust / colour hidden there. Report part: the three offers table first, the greedy item.
  Tests: test_sweep_decision (proposals, ★, without a front), e2e test_sweeps_across / _assumptions / _decision / _flow.
- [x] R48-B8 (session A's finding) - `#verdict`: judged on the cases in scope, or on every case when none can be
  solved (it read the empty scope as "holds"); the one-case view names the broken limit (`brokenText`). Example
  reports made again. e2e test_sweeps_across::test_no_set_holds_the_showing_line_says_what_breaks.
- [x] R48-B7 (design review) - `#check` inside `#engD`; `page(in_app=True)` (the route's `format: "page"`) -> `body.inapp`
  (no header, 6 px gutters, 12 px sections); `ticksOf` / `niceStep` (1, 2, 2.5, 5 x 10^k) for `axisY` and the
  trade-off's % axes (ending on a round value); the critical limit's `vchart` 920 x 300. e2e test_sweeps_across.
- [x] R48-B6 (design review) - the page's `setShort` and the part's `set_short` carry the names (compact); the All
  options table's *recommended* mark the accent badge (B3). Tests: test_sweep_decision (the part), e2e
  test_sweeps_across, test_sweeps_decision.
- [x] R48-B5 (design review) - the decision's `loosen` item: `dLoosenLink` (the setting, the cases, a link to
  `#trade`), no Apply; `needsHTML` keeps the bars and Apply. The PDF / Word part keeps `dLoosen` (no such section
  there). e2e test_sweeps_assumptions, test_sweeps_decision (after the examples' reports are made again).
- [x] R48-B4 (design review) - `propsHTML`: an offer with no setting is a `.pnone` line under the cards (flex row:
  the cards share the width). e2e test_sweeps_assumptions.
- [x] R48-B3 (design review) - the offers' tone by what they do (`t-ok` / `t-bad` / `t-warn` = recommended with a
  risk), the recommendation an accent badge `.recb` and a 2 px border; `#mVerdict .rec` amber when it breaks. e2e
  test_sweeps_across, test_sweeps_assumptions.
- [x] R48-B2 (design review) - AcrossView: the assumptions bar, *From the most likely* and the combinations inside one
  `details.sw-across-setup` (closed; its summary `setupLine`: assumptions · n of m combinations · most likely); the
  order chips `#rank` badge + value (the app and the page's dAssume). e2e test_sweeps_assumptions (`_setup`).
- [x] R48-B1 (design review, 2026-12-07) - Decide on a plain sweep opens on the study's own answer: `transfer(whole=True)`
  (spec `whole`, no column) = one case of every run (`_whole`, kind "whole"); the page's `WHOLE` view: the best set by
  name, its goal and margin to each limit, the runners-up and what each gives up (`wholeHTML`); no trade-off / all
  options / plan; the column chooser below as the next step. Tests: test_sweep_decision (whole, rules equal), e2e
  test_sweeps_across::test_a_plain_sweep_opens_on_its_own_answer.
- [x] TR22 (owner, 2026-12-07: "the 2nd or 3rd best in one assumption may fall less in the other and be better overall
  - a visual chart to decide") - `Decision._tradeoff` in decision.py and the same in decision_core.js (in `summary()`,
  so test_page_rules_equal_python compares it on every what-if): candidates = the best `tradeTop` (3) of every case in
  scope + Safest + Balanced; x = rel loss in the plan (None: breaks there), y = the largest rel loss in the other cases
  it holds in, fails, exp (weighted by likelihood place n - p); the front (hold everywhere, not beaten in both), the
  knee (min x + y) and its rank in the plan. View: `#trade` section (`renderTrade` / `tradeChart`: the plan-breakers in
  a right column, the elsewhere-breakers in a top band, the front line, ★, sized by exp, click = pick), nav *Trade-off*,
  a Present slide (10 now); words en + he; the decision part's sentence for PDF / Word. Fixed: slide 4 returned nothing;
  the embedded block in an RTL report overflowed to the right (`_EMBED_JS place()`). Examples' reports regenerated.
  Tests: test_sweep_decision (payload_transfer: knee kp 1.2 / kd 0.15 / 40 Hz, #4, 3.25 %, 1.5 %), e2e
  test_sweeps_decision.
- [x] TR21 (owner, 2026-12-07: "Split by results - how is it seen in the report? usually a parameter we hesitate to
  choose... like a working assumption, but without 'what if we are wrong'") - one mechanism, not a third: `transfer()`
  on a parameter column (role param, no working assumptions) answers `kind` "options" - `_options`: per option its
  `top` best sets of the other parameters (`at_value` at its own value: goal, conditions, binding), price / pricePct
  against the best option (per set too), `closest` (the set whose worst normalised margin is the least bad) where none
  holds, `differs` (the other parameters whose best value changes), `bestOption`; `chosen` empty, no robust, no grid,
  no `every`. `for_page` sends each option's best set's goal run by run or by height steps. Report: `options` part
  (`_options_part`, `fig_options`: violins of each option's best set, the dash its worst case, the price above;
  ✗ at the closest set), `parts_of(r)` = options / level / values for an options answer; en + he. AcrossView: the
  column list in two optgroups (Scenarios - what if it turns out otherwise / Parameters - compare the options),
  `OptionsBody` + `OptionsChart`, the anchors / robust / order / the other parts hidden. Split by stays for a
  scenario (one value at a time). Tests: test_sweep_transfer (drone_tuning filter_hz: 10 best, +1.1 %, +3.2 %, ki_roll
  changes; the closest set), e2e test_sweeps_across.
- [x] TR20 (owner, 2026-12-07: "let an organisation or a person add a logo that identifies them as the report's
  writer") - `app/report_brand.py`: the signature from ui_settings (`reportBrand` on, `reportOrg`, `reportAuthor` -
  empty = `getpass.getuser()`, `reportFooter`) and the logo file `~/.signalviewer/report_logo.png|jpg|svg` (512 KB,
  checked by its bytes, an SVG with scripts refused); `req.brand` (a report's / template's own, `ReportMeta.brand`,
  saved in session templates' `report.brand`) wins field by field, even with the user's off. Writers: `fill_page`
  (every report page and Confluence: `{brand}` above the title, ` · author` after the date, the footer line; not the
  one-plot clip), `build_doc_pdf` (logo + organisation at the top, mirrored in Hebrew; author · date and the footer
  line at the foot), `build_doc_docx` (page header: logo + organisation; footer: author · date · line). Endpoints
  GET `/api/report/brand`, PUT / DELETE `/api/report/brand/logo`. Settings ▸ Reports (`BrandSection`: on / off, the
  three fields, the logo chosen with a file input, *Keep mine in this report* / *Remove it* via commit); the report
  rows (How to reproduce, the differences' defaults) moved into that group. Not in the LaTeX project; SVG in PDF /
  Word only with cairosvg. Tests: pytest test_report_brand, e2e test_report_brand.
- [x] TR19 (owner, 2026-12-07: operations on several signals at once) - `frontend/src/pairs.ts`: `pairSignals` (by order;
  by names - the same bare name, then a last part that is one of a kind on both sides, A's order), `splitSelection`
  (two files, or two prefixes of one file, that pair fully), `pairNames` / `sideNames` (group "A − B" by the sides,
  file names without extension, members by A's last part), `createPairGroup` (all or nothing, `params.group`, one
  `addSignals` = one Undo), `selectionOps` (A − B of two, pairs, magnitude, RMS across) used by createSignalMenu and
  CommandPalette (from `listSel`). AnalysisPanel: Two signals ▸ One pair / Pairs (two MultiSignalPickers, Pair by,
  the pairs listed, the ones left named). Backend `rmsof` in MULTI / NAN_OPS / HOLD_OPS (peers.ts likewise). (a) was
  not one step before (a selection of 2 opened *Each of several*); (b) the magnitude existed, RMS across is new.
  Tests: Vitest pairs, pytest test_missing_policy, e2e test_signal_pairs.
- [x] TR18 (owner, 2026-12-07: the differences report's top N and change tolerance chosen by the user) -
  `reportReady.diffOptions` writes `base`, `top N`, `small X%` (only what is not the part's own: top 6, 2 %) into every
  `[[differences]]` the library and the ready reports insert; ReportParts' *Comparing files*: two number fields
  (`rd-diff-top`, `rd-diff-small`) beside the baseline, starting from Settings (`diffTop` 6, `diffSmall` 2 - ui slice,
  settings.ts); the *top 12* item removed. "The same" = `rp.level`: max(peak, overall) of RMS(d) / the signal's
  1st-99th percentile span under `small` - relative to the signal's range, as the field says; `large` raised to
  `small` when below it; the intro says the tolerance used (`{tol}`, en + he). Defaults kept at the part's own (6, not
  the spec's 12) so the ready reports and templates read as before. No Compare-panel insert exists for differences
  (its *Report* is the verdict). Tests: Vitest reportReady, pytest test_report_parts, e2e test_report_parts.
- [x] TR17 (owner, 2026-12-07: "with a file too large, Save the report said it does not work") - verified on a
  1.2 M-row table (6 000 sets x 50 payloads = 300 000 cells): html 30 s / 11.7 MB, pdf 11 s, docx 1 s - the save goes
  through since TR16b. `sweep_decision._live_block`: the decision picture's live twin, or past `GRID_CELLS` (or any
  `DecisionError`) the picture + a line `PART_WORDS.noLive` (en + he) saying why; the words and the options table stay
  shown. Cap kept at 250 000: measured ~285 bytes a cell (the grid carries only the goal and the editable conditions -
  the other outputs only with the runs, up to 100 000), 240 000 cells = a 78 MB page that opens in ~6 s in Chromium;
  more would be heavier, not lighter. The limits' messages name the control (Columns step: a column's Values /
  Working assumption; Across: leave combinations out). Tests: test_sweep_decision (`GRID_CELLS` patched to 10).
- [x] TR16b (owner, 2026-12-07: "Save the report makes one report, Put in the report another") - one writer:
  `sweep_transfer.write(html)` = `html_page` (the report document's page for the study's text, as the Report makes
  it); the fold (`report_page`, `sv-full`) removed. The `decision` part = a picture (`fig_decision`: the recommended
  setting's goal per case) + words + table; `live_figure.register_html` gives the picture a live twin,
  `sweep_decision.embedded` - the decision page (`embedded` spec: no title) in an iframe `srcdoc`, sized to its
  content, whose script hides the part's printed words after it; Present asks the page (postMessage) for the whole
  window; `#present=1` on the report starts it. e2e through the frame.
- [x] TR16 (owner, 2026-12-07: "the Across report and the decision page describe the same problem with two reports" -
  "as recommended, one report, which can be brought to the Reports area and edited") - `sweep_transfer.write(html)`
  -> `sweep_decision.report_page`: the decision page with the whole Across report (`html_page`, without its decision
  part) in a `<script type="text/plain" id="sv-full">` (its `</script` / `<!--` escaped) shown in an iframe `srcdoc`
  when *The full report* is opened (or printed), as tall as its page; a question the decision refuses gets the report
  alone with the reason as its first line. `PARTS` "decision" first and on by default (`OFF_BY_DEFAULT` empty), so
  PDF / Word / Markdown / *Put in the report* (the Report's editable text) start with it. AcrossView: one *Save the
  report…* (the *Decision page…* button and `ACROSS_OFF` gone). API / CLI: html = the one report, "decision" an alias.
  Example renamed `mission_assumptions_report.html` (`tools/make_mission_assumptions.py --report`); payload reports
  remade. Legends of the violins / level / loss figures above the axes (never on the data). Tests: test_sweep_decision,
  test_sweep_transfer, e2e test_sweeps_decision (save -> the full report opens; Put in the report -> decision first,
  live in the preview).
- [x] TR15 (owner, 2026-12-07: "a violin chart's legend has more entries than the chart has colours - only red and
  blue; nothing may overlap; every Sweeps chart readable") - report (`sweep_transfer.py`): `_colour` by the set's place
  among the first-place sets, `SERIES` without red, `COND_SERIES` for the conditions; `fig_constraints` marks only
  when crowded; `fig_matrix` a row per value past 8; `fig_parallel` names shortened / on two rows, at most ~8 names
  per text axis, values boxed over the lines, the limit mark left of the axis. App (`AcrossView.tsx`): the same colour
  rule (`--acr-*` without red, `--acc-cond-*`), `XLabels` slanted past 8 values or long ones (violins, conditions,
  loss, margins), violin words dropped when crowded, the parallel plot's thinned names drawn over the lines. Desk:
  Lines no longer squeezed (`fit` off: 110 px an axis, a slider), tick halo; bubbles 55 % with rings, largest first;
  the map's numbers by the cell's luminance; the scatter matrix's row names fit. The Sweeps report (`sweep_report.py`):
  `fig_parallel` 8.6 in wide (the page's column), names 9.5 pt on two rows, values boxed over the lines; `fig_map`
  numbers by the cell's luminance; `fig_scatter` points ringed. Every chart kind captured in both
  themes and looked at. Tests: test_sweep_transfer (colours, tall matrix), e2e test_sweeps_assumptions.
- [x] TR14 (owner, 2026-12-07: "help a manager decide"; review and decisions in TASKS.md) - the decision page across
  working assumptions. `transfer()` keeps a set x case `grid` (`_grid`/`_stats`: per carried column lo / hi / mean /
  P90 both ways / empty-output count, complete, the fixed conditions' verdicts, every run up to `GRID_RUNS` 100 000;
  `for_page` drops it). `svcore/sweep/decision.py` (`Decision`: holds, relative loss, good with T, plan, scope,
  greedy / balanced / safest, recommendation, decision needed, needed limits alone / together with `nice_up`, hardest
  case, critical limit; refuses "or", objectives / Pareto, robust tolerance). `report_assets/decision_core.js` the same
  rules (pytest runs both with node on 22 what-ifs), `decision_view.js` the drawing (violins with every run a dot,
  density per pixel past 1 500 in a cell, the chosen sets' height steps past `GRID_RUNS`), `decision.html` (one JSON
  slot, light / dark, print, Present: 9 slides). `app/sweep_decision.py`: WORDS en + he (the study's `texts` over
  them), `spec` / `page` / `write`, `part` = `[[sweep across decision]]` (`PARTS` "decision", off by default:
  `OFF_BY_DEFAULT`). Doors: `/api/sweep/across` `format: "decision"`, CLI `--format decision`, AcrossView *Decision
  page…*, the part checkbox. Example `examples/sweeps/mission_assumptions_decision.html`
  (`tools/make_mission_assumptions.py --decision`). Tests: test_sweep_decision.py, e2e test_sweeps_decision.py.
  Not carried (said in docs/limitations.md): the prototype's *Explore* extras (the price-of-a-limit curve, the
  parameter maps, the loss table with best N per case).
- [x] TR13 (owner, 2026-12-06: "the Y axis has no numeric values, the chart is barely seen, also exported") -
  `scales.niceTicks` exported (float32 tolerance); Desk.tsx `AxisTicks` (grid, tick marks, `fmtValue`) on the histogram,
  box and History charts; ScatterView a 4% margin inside the frame, points 6 px with a white ring (n <= 2000), tick marks,
  a 2x backing store; ContourCanvas the same tick tolerance; the matrix PAD 7; `exportPng(2)` / hires 4; every
  `sw-chart` svg `direction="ltr"` (RTL pages laid the Y labels over the axis). Tests: scales.test.ts, test_sweeps_charts.
- [x] TR12 (owner, 2026-12-06: "I want it interactive") - `app/live_figure.py`: a figure function run again while
  `capturing()` ends in `capture(fig)` - SVG (`svg.fonttype none`: text as text; Hebrew texts `direction: rtl` with the
  anchor swapped, the box `dir="ltr"`), every artist a gid and its points' words (generic: the x tick's word and y;
  `live_figure.words(artist, tips / tip / set_ / cells)` for a figure's own), legend entries toggle their set; one inline
  script (hover, Ctrl+wheel zoom, drag, double click). `_pic(alt, png, make)` registers the PNG; `reportdoc` asks
  `live_html(src)` for each picture of the page (the CLI's page, the Report's preview and HTML). Not yet: a hover per
  pixel on a density image.
- [x] LF2 - the plan for what is left (in order; each measured before and after on an 800 MB file on the owner's PC):
  (a) the owner's file: which kind (CSV / .bin / Parquet) and which phase is slow - `SV_PROFILE=1` timing per phase in
  the job's answer; (b) a recording CSV read in blocks with progress per block (pyarrow's streaming reader) instead of
  one read; (c) Sweeps' evaluate / runs / summary on millions of runs as jobs (the page keeps the last answer and a
  bar); (d) the page's copy of a big table: only the columns on screen (lazy columns) and float32; (e) a memory
  check before reading (the file's size against free memory - say so instead of swapping).
  Done 2026-12-11: (a) `SV_PROFILE=1` - `Job.phases` (seconds per phase) in `GET /api/jobs/{id}`; (b) was already there
  (T33: Arrow in 64 MB parts, progress and Stop per part); (c) job kind `sweepCall` (evaluate / summary / run-charts),
  the page's `sweeps/api.ts heavy()` over 500,000 runs (`noteRows` from every opened table; e2e `__svBigRows`); (d) the
  page's copy is float32 already (`encode`, `decode.f32`) and holds only the question's columns (params, holds,
  outputs - not the ignored ones); fewer (only the axes on screen) is left out on purpose: the page's filters and brush
  work on every column with a role (M35); (e) `svcore/memory.py` (Linux / Windows / macOS free memory; `noMemory`).
  Tests: test_memory_check (3), test_sweep_jobs_call, e2e test_sweeps_big_table (background jobs).

## TB - the top bar, Confluence, new plots (owner, 2026-12-02)

- [x] TB1 (owner: "useful buttons like clear everything and refresh in the top bar; explain how to choose a specific
  spot on the Confluence page; why is there File twice - on the side and at the top?") - `TopBar.tsx` RecordingsTools:
  *Refresh* (`refreshAll`, F5) and *Clear ▾* (`clearMenuItems`) after Templates ▾, while files are open; Clear left
  File ▾, the refresh icon left the Data panel's head (one place each; F5 / Ctrl+K stay the second ways). The rail's
  and panel's *Files* is *Data* / נתונים (`railData`). `prompt()` takes a note: the Confluence link question says the
  places and the `[[signalviewer]]` marker step by step (`cfPageNote`; the Hebrew markers isolated LTR). The Sweeps
  area's File ▾ keeps its own Clear (its study's scopes). Tests: e2e test_file_help_menus (File ▾ without Clear, the
  two buttons with files open), test_features' `open_clear_menu` helper (the button).
- [x] TB2 (owner: "an option to export the whole report to add to Confluence") - `POST /api/export/confluence/report`
  (the written report's body as for its .html, + page / where): `reportdoc.build_doc_html` without the play bar,
  attached and shown by the same HTML macro (`build_clip_macro(height=)`; the frame fits the page's height); Markdown
  only (a LaTeX report is a PDF - said). `clip.ts`: the two questions of every send in `askConfluencePlace`, the
  report's in `sendReportToConfluence`; Report → Export ▾ → *Send the whole report to Confluence…*. Test:
  backend test_confluence.py::test_send_the_whole_report (against the stand-in).
- [x] TB3 (owner: "a histogram - in Recordings too") - plot mode `hist` (`HistChart.tsx`, uPlot stepped bars with
  fill): `POST /api/hist` counts every sample in the cursors' stretch (else the whole signal) on shared edges
  (`svcore/plotgrid.py histograms`, Freedman-Diaconis bins kept 10-200, values outside a range counted apart);
  `histBins`, `histNorm` ("pct") on the plot (optional fields - old sessions open as before); the legend's value mean
  ± std · n. Reports: `report._hist_data` / `_draw_hist` (matplotlib `stairs`), a picture in every format. Tests:
  backend test_plotgrid.py (shared edges, every value counted, the needle's own bar, the endpoint, the report), e2e
  test_hist_contour.py::test_histogram_plot.
- [x] TB4 (owner: "plots like contourf with x-y-z - in Recordings and Sweeps") - `svcore/plotgrid.py xyz_grid`: every
  point averaged per cell (200 x 200), the cells' centres joined by `LinearNDInterpolator` over their Delaunay
  triangulation on a unit square, empty (NaN) farther than 4 % of the plot (or 1.5 x the cells' usual spacing) from any
  point - a track's loop is not painted; a line of points falls back to the cells' means. Recordings: plot mode
  `contour` (the first three signals X, Y, Z; `POST /api/contour`, Y and Z on X's samples via `xyz_track`),
  `ContourCanvas.tsx` (bands of viridis - `colormap.ts`, shared with the spectrogram - with lines between them, axes
  with ticks as precise as their step, a colour scale, the value under the mouse), `contourLevels`. Sweeps: pane
  `contour` (x, y, z, levels; the page's kept rows through `POST /api/grid`, above the cap `run-charts` `contour` on
  every kept run). Reports: `_contour_data` / `_draw_contour` (contourf + colour bar). Not in the Sweeps report part
  (as its histogram pane: the part takes the point plots and maps). Tests: test_plotgrid.py (a plane, a hull, a gap
  left empty, a coarse grid filled, a line), test_sweep_select.py::test_contours_of_all_runs_are_of_every_run, e2e
  test_hist_contour.py::test_contour_plot, test_sweeps_charts.py::test_contour_pane.
  Speed (owner, 2026-12-02: "every change keeps speed, the experience and the data's accuracy"): one O(n) pass per
  step - cells counted with `bincount` (no sort), the histogram on numpy's equal-bins path, its automatic bin count
  from a 4096-bin pre-count (it chooses how many bars; every count stays exact). 10 M points: contour 0.73 s (was
  1.89), two histograms 0.63 s (was 1.11), identical results. The legend's text is written again on a language switch
  without asking the server; the Sweeps pane's rows fingerprint only when the brush changes.
- [x] TB5 (owner: "export the states in Sweeps - the user can choose this, that or all of it") - `ExportDialog.tsx`
  (File ▾ *Export…* and Ctrl+K; `exportOpen` in the Sweeps store): the table (`sweeps/tableExport.ts writeTable`, moved
  out of RawStep.tsx with `exportTable`), the runs kept (`export-rows` with the study's brush resolved on the whole
  table; .xlsx as well as .csv), the answer (`reportPart.writeAnswer`, File ▾'s *Export the answer* uses it too), the
  charts on screen (`sweeps/paneImage.ts`, out of Desk.tsx; 2x PNG), Confluence (`reportPart.sweepReportBody`: the
  `[[sweep]]` part alone through TB2's `sendReportToConfluence`). One folder for every file (`pickPath` folder mode),
  named `<study>_table / _kept / _answer / _chartN_<kind>`; a kind not possible yet is shown dimmed with why. Tests:
  backend test_sweep.py (rows as Excel), e2e test_sweeps_charts.py::test_export_dialog_takes_what_is_ticked,
  test_confluence_copy.py::test_send_a_sweeps_study_to_confluence, ::test_send_the_whole_report_to_confluence (TB2).
- [x] TB6 (owner: "add examples, and make the histogram and contourf accessible") - example `engineMap`
  (`svcore/example_data/make_engine_dyno.py`, `tools/make_engine_dyno.py`, `examples/engine_dyno/dyno_sweep.csv`:
  10 Hz, RPM 1000-6000 x throttle 10-100 % serpentine, BSFC island near 3200 RPM / 80 %, a vibration resonance band at
  4000-4500 RPM - two humps); Help → Examples (*a look*); its demo (`demoGuide.ts` `engineTabs`, `ownView`: the files
  open without the suggested view) makes *Engine map* (two contour plots) and *Spread* (two histograms), the line goes
  map → spread → report. Ways in: the Data list's menus (*Histogram of this signal*, *Histogram of these*, three
  selected → *Contours: X · Y · colour* naming each), Ctrl+K *This plot as a histogram / as contours*
  (`addSignalsToOneNewPlot(ids, mode)`, `plotTabs` plots take `mode` / `extra`), Sweeps' first charts put contours third
  when there are two parameters. The contour grid's gap rule became a triangle's longest side (above 20 % of the plot
  or 3 x the cells' usual spacing): the engine's columns 10 % apart are filled, a track's loop stays empty (10 M
  points: 0.72 s, unchanged). Tests: test_plotgrid.py (+ lines of measurements filled), test_backend's example list,
  test_example_data, e2e test_hist_contour.py::test_engine_map_example, test_welcome_cards (22 in Help),
  test_sweeps_charts (the first charts).
- [x] TB7 (owner: "in IMU -> track the gyro option is gone - only accelerometers and GPS") - the attitude section was
  hidden whole with NED / ENU axes (svcore/ins.py: those accelerations take no attitude) and its gyro button cut off at
  a narrow panel's edge: `InsSection.tsx` keeps the heading with why (`insNoAttNav`) and *use the gyros* (FRD + gyros);
  with angles chosen and gyros in the file, `insHasGyros` + the same click; `.ins-att-kind` wraps.
- [x] TB8 (owner: "after such a solution, Add an object should offer it too") - `objectIns.ts insCandidates`: the derived
  signals of op "ins" grouped by solution (params.group without `_pos_<frame>` / `_vel_<frame>` / `_att`) as candidates
  (LLA, NED velocity, the gyros' attitude; class navigation; a solution not placed on Earth is left out);
  `ensureInsPosition` (called by `candidateObject`) makes the LLA position and NED velocity from the same sources and
  settings when the solution has none. The object dialog lists them after the files' objects, the source column says
  *IMU → track*. Tests: e2e test_ins.py::test_gyros_never_hidden_and_a_solution_is_offered_as_an_object.
- [x] R43 Release 1.43.0 - TB1 - TB8; validation 32 / 32; README / docs reviewed; pictures 01 09 42 59; the whole e2e
  (597 passed; globe3d green alone, the clutter budget +1 by the owner's request, the LaTeX test needs TeX).
- [x] MT1 (owner, 2026-12-02, before tagging 1.43.0: "once a message's structure is known - how long each whole message
  took, as a variable for a histogram and more") - `svcore/protocol.py _timing`: per message type in the recording
  `<msg>.timing.duration` (first to last byte), `.interval` (same type), `.gap_before` (the line's silence, any frame -
  a bad one too - as its edge), `.bytes`; binary and text (with byte times); to the nanosecond (no float noise);
  `messages.ts plotTiming` (*Message timing*, step 4): a tab of histograms (duration, interval per type; the field plots
  leave the timing out); `bytestream.characterise` per type `duration` / `maxDuration` -> the report's table column.
  `plotgrid.histograms`: a constant value keeps its own scale (±1 %). Tests: test_protocol (binary, text),
  test_bytestream (the framing found by itself), test_plotgrid, e2e test_messages::test_message_timing_as_histograms.
- [x] GL1 (owner, 2026-12-02: "the ArduPilot templates: the guidance loops too - L1 and the rest, ready plots, in the
  app's templates") - `builtin_templates.json`: `bi-ap-l1` (NTUN XT / XTi, NavBrg vs TBrg|TargBrg, Dist|WpDist, CTUN
  NavRoll vs Roll), `bi-ap-tecs` (TECS hdem/h, dhdem/dh, spdem/sp, th/ph), `bi-ap-psc` (PSCN/E/D target vs actual
  position and velocity, NTUN DPosX... of Copter < 4.1), the collection `bi-ap-guidance` (+ altitude). Not in *Full
  review*: its fit is the share of its signals a log has - Plane-only loops would lower it on every Copter log and change
  the suggested view (test_template_matching's recorded answers). Strings en + he (names, descriptions, glance: the
  largest cross-track error each side). Test: test_template_matching::test_guidance_loops_plane_and_copter.

### R48-A - the Sweeps screens, a design review (supervisor round R48, 2026-12-07)

- [x] R48-A1 Columns: the five count tiles one compact row (`.sw-shape.sw-shape-bar` a wrapping row, number beside its label; was a column of full-width tiles, ~290 px). e2e test_sweeps_data_columns::test_condition_cards_runs_and_range checks one row, < 60 px.
- [x] R48-A2 the side panel's foot: `StepFoot` rendered once by SweepsArea after `.sw-left-body` (was the last child of RolesSide / GoalsSide / ResultsSide, sticky over the body's end). e2e test_sweeps_flow::test_the_side_panel_scrolls_wholly_above_its_buttons.
- [x] R48-A3 Goal: `/api/sweep/evaluate` gives `dist` (24-bin histograms on the whole table: outputs over runs, parameters / per-set columns over sets; kept per table version) and, with the limits together ("and"), each condition's `dropHolds` (sets holding were it the only one dropped) and `firstAt` (the value where the first of them holds: the min of their worst runs for at most, the max for at least; sets with a missing combination or an empty result never count) - svcore/sweep/evaluate.py `_blockers`. Page: `DistSpark` (limit lines, bins beyond dimmed, every non-empty bin >= 1 px), `Blockers` (the most freeing first, 3 shown; the value rounded outward - `roundOutward`, Vitest). Tests: backend test_sweep_blockers (against the row-by-row definition), e2e test_sweeps_flow::test_goal_distributions_and_what_blocks.

## R48-G - Checks and Messages (design review round R48, session G, 2026-12-07)

- [x] R48-G1 `GET /api/runs/<id>/health` answers an empty report (not 404 "Nothing to check") for a file with nothing to judge;
  `api.runHealth` returns null for it. A run that is not open is still a 404. Test: backend + e2e test_checks_view (no console error).
- [x] R48-A4 Charts: `sweeps/limits.ts` `limitsOn` (the active goal's plain limits on a column, or on its condition's `#cN.worst`; Vitest) drawn by Desk `LimitMarks` (Histogram vertical, Box horizontal; beyond the axis at its end, dashed, with ← / →) and on the Points canvas; the card head `.sw-pane-top` (kind | In report, ⤢, ⋯) and `.sw-pane-fields` (Group, columns; the Points panel's axes row after it); `ScatterPanel` sized by a ResizeObserver (width of its card, height 260-460 px, text the same size; canvas `direction: ltr`); `Legend present=` (series with a count). e2e test_sweeps_charts::test_limits_on_the_charts_one_head_and_the_legend.


### R48-E - the map and geo views, a design review (supervisor round R48, session E, 2026-12-07)

- [x] R48-E1 a small map pane (< 560 x 320, measured on the pane by `useSmallPane`, MapDock.tsx): the colour key, the data box,
  the flight display and the relation box are one-line chips (`DockCard`) that open on click, one at a time; a dock never
  grows past the camera bar (`max-height` from `--mapbar-bottom`, scrolls). e2e test_globe3d::test_small_pane_cards_are_chips_clear_of_the_bar.
- [x] R48-E3 the data box through `fmtHud` (mapDefaults.ts, next to `fmtDistance`): one decimal per kind, feet with the imperial
  setting. Vitest mapDefaults.test.ts.
- [x] R48-E4 `.globe3d-light` on `--amber` / `--amber-ink`, 11.5 px; the data box's name in `--overlay-ink` with the object's colour as a dot (`.hud-dot`).
- [x] R48-G2 Messages page: nothing chosen -> the first stream opens (any number of files / streams); the empty sentence is gone, the logs' message types moved to the index. e2e test_messages (21 passed).
- [x] R48-G3 requirement messages through `svcore.docfields.format_value` (about 4 significant digits, tiny values in plain decimals, a noise-level step start as 0); values / verdicts untouched. backend test_requirements.
- [x] R48-E5 `/api/tiles/{src}/{z}/{x}/{y}`: a tile that could exist (`tiles.addressable`) but is not at hand answers 204, an unknown source /
  off-grid / beyond-zoom tile 404. Backend tests test_flightlogs_sync::test_map_tiles_cache_and_offline, test_my_maps; e2e test_offline_map.
- [x] R48-A5 Next runs map: `.sw-maps-grid` auto-fit (auto-fill kept empty tracks: one map in a 380 px column); `MapPanel` measures its width (ResizeObserver), `MapSvg` cells (width - margins) / n, 26-160 px wide, 0.62 as tall (22-90, the whole <= 480 px), drawn 1:1; map labels 12 px, cell numbers 12.5 px on big cells. e2e test_sweeps_flow::test_the_next_runs_map_fills_its_place.
- [x] R48-G4 Checks > Limits empty state: a link-style button opens the Inspector (selected = a plotted signal of the file); no control copied. en + he. e2e test_checks_view (9 passed).
- [x] R48-A6 the nothing-holds headline: `BestSet` with no ranked set - the top of `sweeps/limits.ts` `blockers` (moved there from GoalsStep; Vitest) and two links: the Goal step (not shown on it), Decide (`center: across`; AcrossView untouched). e2e test_sweeps_flow::test_nothing_holds_leads_somewhere.
- [x] R48-E2 object names that would touch move down a line: 2D `nameBoxes` in GeoChart's object loop, 3D in Globe3D's postRender pass (pixelOffset).
  e2e test_globe3d::test_names_of_two_objects_at_one_point_do_not_overlap.
- [x] R48-H1 saved reports at 420 px: live charts keep a minimum width (1 px per figure point) and scroll inside their box (live_figure.py); examples regenerated. Backend + e2e test_report_parts (420 px).
- [x] R48-H3 Messages page, no file: the main area says to open one (`msgp-nofile`, `msgpNoFile` en + he); with a file with no stream the add form is there. e2e test_messages.
- [x] R48-H2 small map pane: MapBar `small` (useSmallPane) -> `.map-bar-small`, one nowrap row, icons only (aria-labels keep the words), 2D + 3D. e2e test_map_bar_small (new), test_globe3d (new test).
- [x] R48-I1 one mean: the shown window's statistics (`/api/stats/window`) and the at-a-glance mean are time-weighted -
  windowstats keeps per-block sums of w*y and w with w = ops.time_weights over the whole signal's finite samples (= compute_signal_stats
  with the window as a mask); the glance mean is summary.take (the Runs matrix's). min / max / n unchanged. Tooltips en + he; limitations line
  removed. 2M samples: a pan 0.02 -> 0.04 ms, first call 15 -> 60 ms (even) / 9 -> 115 ms (jittered). Backend test_window_stats, test_glance.
- [x] R48-J1 top bar at 1280: the search's label is the short `commandsShort` (Search / חיפוש) + Ctrl K, full name in title / aria-label; <= 1100 px icon only (kbd hidden). e2e test_calm_screen (new test, 1280 / 1000 / 900, en + he).
- [x] R48-J2 nothing holds said once: BestSet's none box drops its own "No set holds yet, so none is ranked" (key swNoBestSet removed, en + he); the count above says it, the box keeps the blocking limit + two links. e2e test_sweeps_flow::test_nothing_holds_leads_somewhere.
- [x] R48-J3 test_report_doc::test_latex_report_written_in_latex_typeset_offline skips (reason given) when `svcore.latex.best_engine()` finds no TeX engine (computer's or the built-in Tectonic); assertions unchanged.

## MT - maps, names and operations on several signals (owner, 2026-12-08)

- [x] MT1 the map's trail length: Plot.tail (absent = the timeline's Playback, 0 = all up to now, N = the last N s) and
  tailGhost (the rest faint); selectors.ts mapSpan / mapGhost used by GeoChart (signal tracks and objects) and Globe3D
  (the coloured 3D track stays whole); MapBar ⋯ TailControl (2D and 3D alike). Vitest mapTail.test.ts.
- [x] MT2 several files: found.ts allFilesFresh / manyFiles; addFoundObjects(cands, plotId?) names with the file when the
  objects come from several files; PlotView AllFilesObjects beside + Object; FoundBar *Objects of all N files*;
  ObjectDialog's default names with the file when several files are listed.
- [x] MT3 posx / posy / posz: object_names.json `frameless_pos` (pos, position); objectDetect.ts and svcore/objects.py
  (the twin) take x / y / z glued to or joined with it (posx, posX, pos_x, position_y) as NED with `frameGuess` (a sub-group
  pos.x is still a noframe near miss - ROS's position.x is ENU); a written frame wins. The row says *NED (assumed)*, *Why?*
  says how to choose ENU. Over F4's "a glued x only with a frame word" (objectDetect.test.ts updated). Shared vectors: 3
  new cases (summary carries frameGuess when true).
- [x] MT4 a recording built from the finds: make_automations_example.py `build(path, parts, position, seed, variant)` /
  `columns()` (DEFAULT_PARTS = the example, byte for byte), POST /api/naming/recording (app folder recordings/, envelope =
  three runs); NamingDialog: a tick per find, position lla / xyz, the header follows, *Make this recording*; links from
  FoundBar *Why?*, the file menu's Found ▸ and the object dialog. namingHeader() = Python's columns() (found.test.ts +
  test_naming_recording pin the same two strings).
- [x] MT5 signal fields typed into: SignalPicker - a printable key on the closed field opens the search with it (caret
  after it), ↓ opens; `suggest` words (SignalField passes them) order the names that have one as a whole word first
  while nothing is typed (*Likely first*); ObjectDialog's roles (the aliases of object_names.json) and axes (north / n /
  pn / x / posx ...). Every SignalPicker gets the typing; .picker-btn kept for the tests.
- [x] MT6 pairs of a selection: pairs.ts nameDiff / diffRule (ONE difference that pairs every A, never per pair - also in
  pairSignals' names mode, before the last part), namePattern (v* / v*1), selectionPairs (files / prefixes as TR19, else
  the difference with the first chosen on the A side, else an even count by halves in the order chosen - two Shift runs),
  pairSides (pattern names, members = what varies: x, y, z; the group v − v1). selectionOps: − and + at once, *Another
  operation on the pairs…* = analysisPairSeed into Create signals ▸ Two signals ▸ Pairs. Vitest pairs.test.ts; e2e
  test_maps_names_pairs.py (MT1-MT6).

## N - owner's follow-ups to MT (2026-12-08)

- [x] N1 posx / posy / posz frame by the values: svcore/objects.py guess_frame (median |r| 6.0e6-7.0e6 m = ECEF, median
  z > 0 = ENU, else NED) / resolve_frames (frameBy "values"; ECEF drops the origin) in the REST detect / compare, the
  report's objects and signalviewer; POST /api/objects/frames; the app: objectAdd.resolveFrames in addFoundObjects and the
  found list (rows say *ECEF (by its values)*); addable() offers a guessed frame before its values are read (the app only;
  a local one without an origin is then left out with a note). The builder's position *posx / posy / posz (ECEF)*.
- [x] N3 angles from a quaternion: found.ts quaternionGroups (objectDetect parseName roles qw..qz; a prefix with roll /
  pitch / yaw of its own left out) -> find "angles"; anglesFromQuaternions makes q2roll / q2pitch / q2yaw formulas (one
  group "<prefix> euler", pinned refs with several files) in a new tab. Builder part "angles" (ahrs.qw..qz; Python _quat,
  test: the formulas give the flight's angles back to 1e-3°).
- [x] N4 poor tracking as events: svcore/reportparts.poor_tracking (|measured − command| > 10 % of the command's span,
  >= 0.5 s, gaps < 0.5 s joined, a clear lag <= 1 s taken out, angles wrapped), POST /api/tracking/poor; events.ts kind
  "tracking" (trackingOf, cached per file and its version) in collectEvents (] / [, the Log panel's new kind); the
  pairs find's toast. Tests: test_naming_recording (a lag alone not flagged; a 4 s stop flagged once; the endpoint).
- [x] N2 the naming guide: namingGuide.ts writes it (layout tips + every name, from object_names.json, desired.ts
  SETPOINT_WORDS, CLASS_WORDS, the nm*Rule strings) en + he; NamingDialog *Save the guide…* (api.saveText .md);
  docs/naming.md / naming.he.md carry it between markers (namingGuide.test.ts checks, SV_WRITE_NAMING=1 rewrites);
  the docs tables gained the quaternion row and posx.
- [x] N5 the trail slider (Tacview): MapBar TailSlider (0 = no trail, Plot.tail -1; 1000 = all, 0; between the last
  1 s .. the recording's length on a log scale - selectors tailToPos / posToTail); the ui slice's tailPreview while it is
  dragged (GeoChart and Globe3D draw withTailPreview; 3D hides the 10 s glow with no trail), committed when let go;
  mapSpan: tail < 0 = the object alone. ⋯ ▸ Trail gained *No trail*. Vitest mapTail.test.ts; e2e test_maps_names_pairs.
- [x] N6 a loop not in control: reportparts.poor_tracking(modes, inactive_share 70 %, frozen) - per mode the share off;
  a stretch in a mode mostly off = "inactive" (why "mode"); in one run of an unchanged command >= 3 s with the response
  moving, its error not closing (< 65 % of its changes) and not centred (|mean e| > threshold) = "inactive" (why
  "frozen"); a slow climb or an oscillation stays an error (tests). Settings ▸ Events found by themselves
  (autoSettings.ts, settings.ts key autoEvents); TimeChart shades a pair's plot (autoMarks).
- [x] N8 events by themselves: svcore/autoevents.collect (tracking, state changes, command steps > 25 % of the span in
  0.5 s, the distance to the truth > 10 m for 1 s, navcheck) via POST /api/events/auto; autoEvents.ts builds the request
  from the names (pairs, the log's modes or a mode state signal, truthNavPairs, navInputs) and caches per file, version
  and settings; events.ts kinds tracking / state / command / navigation; the Checks panel's Events tab for every file;
  the Story's marks (replayInfo + ensureAutoEvents).
- [x] N7 the navigation check: svcore/navcheck.py (posvel / velimu / gyroatt residuals on one even grid, 1 s
  smoothing, thresholds 2 m/s, 2 m/s², 5 deg/s; stretches >= 1 s / 0.5 s for the IMU) + derived op "navcheck" (check,
  part); autoEvents.navInputs (a navigation-class object with a velocity, its attitude, suggestIns' IMU); the find
  "navcheck" (found.navigationCheck: a tab, each residual with its limit). The automations generator's IMU from the
  truth's motion (example regenerated; truth and INS pass). Tests test_navcheck.
- [x] N9 end to end: found.gncLayers / guidanceSignals (GUIDANCE_WORDS as whole segments) / endToEnd (tabs Guidance,
  Control, Actuators with the mode lane; objects; navigation check; events); builder parts "guidance", "imu" and the
  preset END_TO_END; the guide's end-to-end section (docs regenerated); e2e test_maps_names_pairs, test_found (11 rows).
- [x] N10 points aimed at: object_names.json aim_words (target / impact / waypoint / command); objectDetect aimOf (a
  whole segment, or two joined by _) + lat_cmd-style names as "<prefix>.<word>" (the twin too; vectors: 1 new case,
  tgt.lat_cmd now a candidate, tgt.* carry aim); POST /api/objects/held (changes / samples < 5 % = points);
  MapObject.aim / aimFrom; GeoChart draws them after the tracks (held points, the one in force by its kind, a dashed
  line with the distance from aimFrom or the primary); Globe3D a mark, no model; defaultPair leaves them out; the
  form's *Drawn as*; builder part "aim" (in END_TO_END); the guide. e2e test_maps_names_pairs::points_aimed_at.
- [x] N11 the attitude view: PlotMode "att" (Plot.attAz / attEl / attRelative), components/AttitudeChart.tsx (canvas,
  orthographic, a small aircraft in body axes, faces back to front; the ground ring N / E / S / W or the reference's 0°;
  the angles box with differences), attitude.ts (rotate z-y-x, camera, attitudeAt - Vitest attitude.test.ts);
  actions.attitudeBeside (the map's menu); + Object and the chips on the attitude plot. e2e test_maps_names_pairs.
- [x] N12 the round's loose ends (owner: "is everything ready for a version - templates, the effect on other things"):
  templates (TplPlot tail / tailGhost / attAz / attEl / attRelative, TplObject aim - frontend save + apply, svcore
  templates.resolve passes them); pages: pagePlot "att" -> pageWhyAtt; geoSpec sends aim (track "points"); mapimage
  draws AIM_MARK; svcore/objects.held_point and reportparts.detect_objects leave held aim points out; docs features,
  maps-and-3d, limitations. Tests test_round_n_templates.
- [x] N13 the end-to-end example: make_automations_example.gnc_example (END_TO_END parts, build(faults=True): MANUAL
  112-132 s, the INS's vel.n +6 m/s 170-176 s, its position 25 m away 185-200 s; the guidance law asks a lead from the
  roll error), GENERATORS + EXAMPLE_SETS + ExampleId + exTaskLook + labels; tests test_backend lists, test_welcome_cards
  (28), e2e test_maps_names_pairs::the_end_to_end_example.
- [x] N14 the trail under the timeline (owner, 2026-12-08: "near where the time runs, as in Tacview a row under the time
  slider; at once, not only after Play; with the modes' colours too; a mode with the whole track"): TrailRow.tsx in the
  Timeline's body (every isMapPlot of the active tab, actions.updatePlots - one Undo): *Trail* off = tail undefined,
  on = tail 0, the slider (tailToPos / posToTail), the seconds typed, *The rest faint*; MapBar's TailSlider and ⋯
  TailControl removed (one place). mapSpan's `end` (the recording's end) when there is no time yet; tailPreview holds
  plotIds. Globe3D: a coloured track is a line per colour stretch in S.parts, cut in update, its faint copy in S.lines.
  Vitest mapTail.test.ts; e2e test_maps_names_pairs (the row).
- [x] N15 getting to know the app (owner, 2026-12-08: "many abilities, not clear how a user gets to know them all - design
  it well, propose and build"; and the naming guide more prominent): capabilities.ts - one list (26 abilities, 7 groups by
  task: id, example, open) feeding CapabilitiesDialog (by task, what / where / *Show me* = the example via openExample,
  *Open* = the place, a side panel only with a file), the welcome's *Get to know it* row (Prepare your recording ▸
  namingOpen, What can it do? ▸ capsOpen, Tour, User guide) and Ctrl+K (each ability: opens the map searching for it -
  capsOpen holds the words; no example opened from the palette into the user's work). Help's first item. Strings
  cap_<id> / _d / _w in i18n/welcome.ts (en + he; the where-lines in the app's own labels). The welcome stays within UR5
  (six examples in view at 1411 x 885): the row compact, the drawing hidden under 960 px of height. e2e
  test_capabilities.
- [x] N16 the guidance-navigation-control chain end to end (owner, 2026-12-08: what each stage checks, a template, built-in
  recognition, the report with a final table; + each stage sound on its own and the path against the waypoints / target;
  + the 6DOF on its own; + the model data - aero, inertia, thrust, CG - checked physically). Step 1 (text copy) 1863d37.
  svcore/chain.py: plan (chain_names.json - the app reads the same words: kinds, layers, rate groups, speed weight, mixer
  axes, sensors) and check (per stage: sixdof bounds / NaN / gaps / jumps / below start / energy at idle / mass / posvel;
  model_check from <name>.model.json|csv|m or aero.* signals; sensors vs truth - bias / noise / lag / gaps; navigation vs
  truth, solutions, navcheck, ins.solve aided by the GPS; loops: rp.tracking + rp.poor_tracking per mode, a stretch that
  closes steadily or is brief = limit, the speed weight's "speed" modes excuse altitude loops, steps in inactive modes
  left out of the overshoot; servos: saturation, rate limit; mixer: least squares without the stops' samples, the type
  from the coefficient pattern; the path: held waypoints' passage, cross-track per leg - an orbit is not judged - the
  target's miss). app/reportparts_chain.py: run_chain (the Store), the words en + he, [[chain STAGE]]. POST /api/chain.
  The example (make_automations_example.py): parts sixdof, sensors, loops, rates, servos, mixer (own random stream - the
  older parts' bytes unchanged), waypoints on the path flown, chain_model_template.json, a fault per stage. tests
  test_chain.py; the app's tabs (chainTabs.ts), the Report's category / ready End to end, Settings' bounds, e2e test_chain.
- [x] N16b (owner, 2026-12-09) the 6-DOF's mass properties over time (thrust, Ixx / Iyy / Izz, cg_x) checked; a log cut in
  the air continued to the ground (svcore/ballistic.py, op "ballistic", from the end or any moment) and the shadow - where it
  would land if it fell now, at every moment (a moving impact point); the map's ⋯ and End to end.
- [x] N16c (owner, 2026-12-09) events marked as findings (☆, Mark the warnings -> [[findings]]); the report's panels sized
  by dragging the lines between them.

## R50 - the automatic report before 1.50 (owner, 2026-12-08)

The owner: "go over the main things, mainly the automatic report, and see whether it can be upgraded; finish when the
version can be released" and "think also how it looks on a general recording, not necessarily ArduPilot".

- [x] R50-1 the automatic report is everything found: the requirements' verdict (a checks file), the automatic check
  `[[health]]` (the Checks panel's findings, any file), the chain's final table. Done when: one click on a bench
  recording with a checks file gives the verdict, the check and the phases' table (e2e test_report_parts).
- [x] R50-2 any recording: each signal's mean in each state (`[[states]]`), every signal plotted with one unit together
  (`[[overview]]`, `| plots N` accepted), a state written twice shown once.
- [x] R50-3 What to look at says a thing once (a flag's repeats, signals flagged together, a largest error the tracking
  part states), says how many more, one dot.
- [x] R50-4 a short burst is a spike (up to 0.25 s, sharp edges); a whole-number measurement is not a byte stream.
- [x] R50-5 CLOSED, not built (not asked; said to the owner as what a next round could take): a numeric signal held
  at a few levels (a dyno's RPM steps, a set point) read as the test's steps - a table per level as for a state.
  (The automatic report from the command line, first listed here, was asked the next day: R50-6.)
- [x] R50-6 (owner, 2026-12-09: "let the command line make a report") `signalviewer-cli report --auto | --runs |
  --doc FILE.md`: `app/autoreport.py` - `auto_text` (the twin of readyText "auto" / "runs"; one fixture read by Vitest
  and pytest), `prepare` (parts, `[[plot]]`, `{{ }}` without a session), `make`. `[[health]]` moved to the server
  (`app/reportparts_health.py`, also the health route) with the page's sentences copied by `tools/report_words.py`.
  Done when: the three example runs give one report from one command, in html / pdf / docx (tests/test_autoreport.py).
- [x] R50-7 (owner: "the automatic report with several runs, all kinds of comparisons between them, templates that can
  be added") `[[runs]]` - the runs side by side, a run far from the others; the ready report *Several runs* and the
  library's parts; the automatic report has them from three files. Templates: *Save as my report template…* as before.
- [x] R50-8 (owner: "why is a result value different in some of the runs - what characterises those runs, by the
  recording or in sweeps") `svcore/apart.py` (the split by a rule or the largest gap; apart before leaning; text
  columns; the odds of chance; rank correlation for a smooth result); `[[runs OP SIGNAL [rule]]]`, `[[runs why]]`
  (five runs), `[[sweep why COLUMN [rule]]]`, `signalviewer-cli why TABLE --result COLUMN`. A single `]` inside
  `[[ ]]` is part of the reference (a signal's name). Not built, said: state signals as numbers (the share of time in
  each state), several numbers together (a tree), a control in the Sweeps area itself (the report part and the command
  line ask a table).
- [x] R50-9 (owner, after reading the automatic report of the end-to-end example: "is a magnetometer's bias against the
  6-DOF? can the user control the thresholds? are there models where such values are sound?" - then "a limits file must
  be known to the user and controlled from the app; everything must be known in the app and controllable there; fix it
  all, then we tag") Every threshold of the automatic checks is an option with a default: `svcore/chain.py` (the
  sensors' bias per quantity, delay, gap, `magDecl`, `modelSigns` - were constants), `svcore/health.py`,
  `svcore/autocheck.py`; `svcore/thresholds.py` resolves defaults < the user's Settings (read by the server from
  ui_settings.json: the report's `[[chain]]` / `[[health]]` and the command line judge as the app does - they used
  the defaults) < the recording's thresholds file (`<name>.thresholds.json`, `thresholds.json`; `--thresholds FILE`).
  The app: Settings ▸ Events found by themselves from one table (`autoSettings.ts` AUTO_ROWS, eight parts, 51 numbers
  and four switches), Checks ▸ *Thresholds of the automatic checks* (`ChecksThresholds.tsx`: what judges, the file's
  differences, keep / take / write / remove). A report says its thresholds when they are not the defaults. Named
  "thresholds", not "limits": a signal's limits (Inspector, `svcore/limits.py`, `/api/limits`) are another thing.
  Not built, said: accepting ONE finding as sound for a vehicle (the thresholds file is the vehicle's statement);
  editing a file's numbers one by one in the panel (they are taken into Settings, changed there, written back - one
  place a threshold is set).

## AU51 - the existing features as a first-time user (owner, 2026-12-09)

- [x] AU51 - seven audits on the running app (shell, plots, analysis, maps, report, Sweeps, messages / Live), each
  finding reproduced; fixed per area (CHANGELOG *Next*; TASKS Log AU51). Touches: `svcore/reportparts.py`
  `poor_tracking` (a 3-sigma noise floor on the threshold - `check_loop`, the Checks panel and `[[tracking]]` read it),
  `svcore/bytestream.py` `_decode` (`PAUSE_TRUST`), `svcore/csv_loader.py` (a numeric first line is data; cp1252 when
  the first lines are not UTF-8), `svcore/sweep/io.py` + `columns.py`, `app/sweep_report.py`, `app/mymaps.py` +
  `tiles.py` (`down`, `probe`, `/api/tiles/reach`), `files.ts` (`view`, `sessionPath` / `unsaved` in the autosave -
  optional fields, old files open as before), `store/actions/plots.ts` `setPlotMode`, `formulaRefs.ts`.
- [x] AU51-R - the Report area's rest (owner, 2026-12-09: "fix what you can in the reports part"): the dragged widths
  reach `.rd-body` as `--rd-cols` so the narrow rule stacks the parts (ReportScreen.tsx, panels.css); `rdNoData`;
  `_req_msg` (reportparts.py) and `record_words` (reportparts_chain.py) for Hebrew; the logo's error scrolled into
  view (it was shown, below the fold); one no-TeX message; "1 more signal". A dotted name in `{{ }}` is written in
  braces - the message now suggests it that way (`{sim.alt [m]}`).
- [x] AU51-L - the round's leftovers closed (owner, 2026-12-09: "in general do not leave things open"): `announceMade`
  (derivedOps.ts: a *Made X* toast whose Undo is `deleteMadeSignals`), the Time axis toast (`key`, `undoesWs`, no
  timeout), the start card dropped once a tab has content, state names on a histogram's ticks and `setAsX` refusing a
  state signal, the auto legend beside a short narrow pane (PlotView.tsx), `resume` for Open last work, `#pointsFailed`
  in the Sweeps report, `_legacy_encoding` (cp1255 / cp1252) and the decimal-comma rule of `detect_delimiter`
  (csv_loader.py), `cmpNoOverlap`, pictures 54 / 64 / 65 embedded, features.md / limitations.md.

## AR51 - the automatic report read as its reader (owner, 2026-12-09)

- [x] AR51 (owner: "is there still something to improve in the automatic reports? If so, fix"). Two passes, each making
  the report on eight examples and two awkward files (20 rows; 200 signals with a text, a constant and an all-missing
  column), en + he, page + PDF, read as pictures. Touches: `Part.final` + `p.hint` (reportparts_base.py; `resolve`
  passes `final = not req["preview"]`, only /api/report/preview sets it), `| quiet` on `[[health]]` / `[[moments]]`
  and `drop_empty_headings` (autoreport.py, reportReady.ts), `_checks_files` (a checks file that judges none of the
  files), `para_rtl` / `_hebrew_dirs` / `_bidi(line, rtl)` (reportdoc.py, report.py), `_fit_y_to_window` and the
  axis label (report.py `draw_axes`), reportparts_runs.py (title, legends, the minimum effect: 5 % of the range and
  twice the usual spread), `free_text()` for the scenario, the cache's `skipped` columns, the `_one` strings of the
  Checks panel (i18n/flightlog.ts, report_words.py), the chain verdict's counts, `cli.py` `make` (a file that cannot
  be read among several is skipped). Tests: backend/tests/test_report_final.py, test_autoreport.py, test_report_doc.py.
  Left as it is, said: the Sweeps verdict's "set one in Sweeps…" (shared with the Sweeps screen); the merged two-file
  table is narrow in a Hebrew PDF (11 columns).

## IN - an inspection mission end to end (owner, 2026-12-09)

Owner (Hebrew, translated): "what is missing in the end-to-end report... say I plan a drone to find faults in bridges
as in my paper (Inspection planning under execution uncertainty); a simulation with recordings, at the end an
experiment with the drone... which recordings should I have... fix what the app needs to support such an example,
perhaps a model of the bridge in the plots"; then "my physical model in the simulation does not always match reality -
add checks and help exactly for that".

- [x] IN1 - the Mission stage: `svcore/site.py` (the site file, bodies as prisms, coverage with range / field of
  view / the surface's front / occlusion / the shutter, clearance, Wilson's interval), `svcore/chain.py`
  (`STAGES` + "mission", `check_mission`, `camera_signals`; the stage is in the table only where a site file is),
  `app/reportparts_chain.py` (`_mission`, `_mission_runs`, the words en + he; `run_chain(..., series=True)` for the
  report's plots; `site` in /api/chain's answer), `Part.map(places=)`. Touches: reportReady.ts and namingGuide.ts
  (`CHAIN_STAGES`), found.ts (`endToEnd` adds the site's places), places action `addPlaces(keepIds)`, i18n files /
  live. Tests: backend/tests/test_site.py, test_chain.py, test_bridge_example.py.
- [x] IN2 - a body on the maps: `Place.top` (optional; `alt` is the base) - svcore/places.py (clean, GeoJSON / KML /
  site file import), svcore/kml.py (export), Globe3D (an extruded primitive), GeoChart and mapimage (a stronger fill),
  PlaceDialog (two fields). Old sessions: no `top`, drawn as before.
- [x] IN3 - the example `examples/bridge_inspection/` (svcore/example_data/make_bridge_inspection.py): sim_run,
  field_test, montecarlo/mc_01..12, site.json; ExampleId `bridgeInspection`.
- [x] IN4 - the model against reality: `[[chain fidelity]]` (`_measures`, `_fidelity` in reportparts_chain.py) - the
  first recording against the next, per element both have; fixed 30 % tolerance with a floor per measure. No new
  dependency.
- [x] IN5 - docs/inspection.md (+ he): what to record, the site file, the stage, the fidelity part, what it does not do.
- [x] IN7 - the physical model from the flight (owner, 2026-12-09: "what about the 6-DOF's own physical model - can
  the experiment strengthen the models, something automatic?"): `svcore/identify.py` (`ols` with an interval widened
  for the residual's correlation and R² on interleaved unseen stretches; `fit` - thrust, drag, moments, time
  constants; `compare`, `corrections`), `app/reportparts_identify.py` (`[[chain identify]]`, en + he), routed from
  `chain()` (`PART_STAGES`); `run_chain(series=True)` also returns `_plan` / `_read`. reportReady.ts (library entry,
  the ready report with two chain files), i18n live. The example's generator now has the physics to find (thrust for
  the weight along the tilted axis, drag in the tilt, moments against damping; the field vehicle hovers at 0.58
  instead of 0.50, 60 % more drag, 20 % less authority). Tests: backend/tests/test_identify.py. No new dependency.
  Not done: a non-linear relation (thrust with the square of the command, the battery's voltage, a fixed wing's
  aerodynamics), writing the corrections into the model's parameters file.
- [x] IN8 - the report says what it checks and how (owner, 2026-12-09: "maybe the report should start from what is
  going to be checked and the methods, generic"; "does the crash model try to estimate drag?"): `[[chain method]]`
  (`app/reportparts_method.py`, en + he; first in reportReady's chainText and in the library); `end_of_recording(...,
  p)` fits the recording's own linear drag (identify) when the parameters file gives no ballistic coefficient,
  `ballistic.fly(lin=)`, the why says which drag. Tests: test_identify.py.
- [x] IN9 - a 3D model at a place (owner, 2026-12-09: "can one load a CAD or OBJ model and set its origin, like one
  more object with lat, lon, alt?"; "show me the bridge in the report"): `svcore/mesh.py` (OBJ / STL, `place`,
  `footprint`, `distance`, `blocked`), `GET /api/mesh` (routes/mesh.py), `Place.model` (optional; places.clean keeps
  it), the site file's `models` (checked, or `look`), mapimage (the footprint), Globe3D (one primitive per model,
  `__svModelsDrawn`), GeoChart (`__svMapModels`), PlaceDialog / PlacesPanel (*3D model from a file…*), placeModel.ts
  (the cache). The report: `Part.map(three_d=True)`, `scene3d._solid` (a body or a model as triangles in the picture
  and in the three.js page), a near box and camera for a small site (`minSpan`). run_chain hides the bodies in the
  app when a look-only model shows the structure. The example: `bridge.obj` (2,500 triangles, inside the prisms).
  Sub-agents (a smaller model) wrote the backend mesh part and the frontend; the report's 3D was done here. Not
  done: glTF / STEP, textures, the offline 2D map page's footprint, moving a model by dragging it on the map.
- [x] IN6 (2026-12-11, the five ideas the round left): (1) the navigation's own uncertainty judged - `chain._with_std`
  (`ins.pos_std`, `hAcc`, `eph`... beside the solution), `nav_consistency` (the error in its sigmas: within 1 / 3,
  the median; *over* when beyond 3 sigma more than a tenth of the time, *under* when never a third), why `navStdOver`
  / `navStdUnder` (the field test trusts itself too much); (2) the Mission's coverage and clearance as signals - op
  `mission` (`analysis._mission`, `chain.mission_from` / `mission_sources`; the mission elements carry `sources`),
  `found.ts missionSignals` (a Mission tab after the chain's, the coverage's limit); (3) glTF meshes and colours -
  `svcore/gltf.py` (.glb / .gltf, data URIs, the node tree, strips and fans; a base colour times a texture's mean
  colour with Pillow), OBJ `.mtl` `Kd` / `map_Kd`, `/api/mesh` `parts`, Globe3D an instance per colour, y up by default
  for glTF; the report's 3D scene still one colour, textures as their mean colour; (4) the fidelity tolerance - the
  threshold `fidelityTol` (Settings ▸ Events found by themselves, a thresholds file); (5) a sensor's noise fitted from
  the test - `identify.sensor_noise` (1 sigma against the truth, bias and delay out, the interval from the error's
  correlation), rows `noise.<sensor>` in `[[chain identify]]` with a factor and a hint. Tests: test_nav_consistency
  (3), test_mesh (+2), test_bridge_layout_example (+1), test_identify (+1); e2e test_chain, test_globe3d (gltf),
  test_thresholds.

## MV - the maps' trail, the attitude view, Continue to the ground; BL - a ballistics lecture example (owner, 2026-12-09)

- [x] MV1 the Trail slider always under the time slider (owner: "always, under the map's time slider, as in Tacview; and
  the whole track when wanted"): TrailRow.tsx - the slider, the seconds and *Whole track* (`.tl-trail-all`, pressed =
  Plot.tail undefined) always drawn; the old on / off button gone. No saved field changed.
- [x] MV2 the trail in the report (owner: "also when the map is exported to the report"): plotSpec geoSpec sends `tail` /
  `tailGhost`; mapimage.page_trail / trail_slice (the picture's track cut at the cursor, the rest faint), scene3d the
  same; the pages (map.html, scene3d.html) have `#trailrow` under `#time` (relation.js svTrail: a log slider + *Whole
  track*, starting on `D.tail`) instead of the toolbar's select. Tests: test_round_n_templates, e2e test_live_report.
- [x] MV3 the attitude view draws the object's kind (owner: "I changed the icon and it always stayed the same"): the
  view drew one aircraft whatever `MapObject.kind` was; attitude.ts BODIES (six kinds in body axes).
- [x] MV4 the attitude view takes the maps' objects: mapObjects.mapObjectsFor (its tab's maps, else every tab's; what it
  has not yet), actions.useMapObjects (one Undo, the map's primary), PlotView UseMapObjects (`.att-use-map`).
- [x] MV5 the fall on the map asks which objects, one command (owner: "tie it to the objects - sometimes all the models,
  sometimes some"; then "it is almost the same as *if it fell now* - keep only that one, with the choice; no extra plot,
  only on the map"): Overlays.chooseMany (the prompt dialog with a box per option, `promptDialog.many`),
  fallToGround.pickTracks (one track: not asked); continueToGround and its menu line removed (fallOf stays: End to end
  draws the fall of a recording that ends in the air), shadowImpact makes no tab and no `impact_fall` signal. e2e
  test_maps_names_pairs, test_chain; media scene 65.
- [x] BL a ballistics lecture example (owner: for the Technion course 86201, exterior ballistics - "a model of a ballistic
  flight that I check in the app and then explain to the students through the views and the report; a tidy model, with
  a report made automatically by the app"; built by a sub-agent, reviewed here): svcore/example_data/ballistic_model.py
  (point mass, ISA, Cd(Mach), wind, Coriolis, RK4, the drag work for the energy check; standalone) + make_ballistics.py
  (vacuum / model_nominal / radar_track / model_with_met CSVs, firing_table.csv + .svsweep, the lecture template and
  report text en + he, a copy of the model) in GENERATORS; EXAMPLE_SETS `ballistics` with the new open kind "layout"
  (fs.py /prepare returns the template files; templateExample.openLayoutExample applies the template in the UI's
  language and starts the demo line); autoreport draws `[[plot xy X, Y]]`; docs/ballistics.md + .he.md (the model, a
  45-minute lecture plan); mkdocs_hooks RTL for the Hebrew page. Tests: test_ballistics_example (the vacuum range to
  the closed form, the energy residual, halving the step, the files, the template and report en + he), test_backend
  lists, e2e test_welcome_cards (30 examples, the lecture opens), test_features.
- [x] MV6 the fall in the standard atmosphere with the drag estimated (owner: "the lecture's model has an atmosphere
  model - can the completed motion use it too, and an estimate of the drag, to be more exact?"): svcore/ballistic.py
  density (ISA, replaces the exponential one in fly and impacts) and estimate_bc (bc from the slope of −de/dt against
  ρ|v|³/2 through zero; found only with a positive slope, R² ≥ 0.5, ≥ 20 samples in the air); POST /api/objects/drag;
  shadowImpact: an empty coefficient = estimated per track (the number kept in the derived signal's params), 0 = none.
  The lecture's files give 8516 kg/m² for the model and 8155 for the radar's track (its Cd is 4 % higher). Tests:
  test_chain (density, a body of bc 300 found from its positions within 5 %, no drag and a level flight not found, the
  endpoint). End to end's own fall keeps its sources (the parameters file, else identify's drag).

## MS - Messages: the area's missing abilities (owner, 2026-12-09)

- [x] MS1 - a checksum by its parameters: `bytestream.Check` (a name or a structure's dict), `CRC_PRESETS` (CRC-8,
  -8/MAXIM, -16 CCITT-FALSE / XMODEM / KERMIT / X-25 / Modbus / ARC, -32, -32C; tested on the catalogue's check values),
  `crc_value` / `crc_table` (8, 16, 32 bits, reflected or not), `_batch_check` (every frame at once by the table),
  `ck_len`; `checksum_ok(..., to)`; the structure's `{"scheme": "crc", width, poly, init, refin, refout, xorout, order,
  from, to}` checked by `protocol.check`. The form: the presets, *CRC by its parameters…* (a row of its own), *to
  byte*. Found by itself like the sums (a 1 MB stream: 0.34 -> 0.56 s). e2e test_messages::test_a_crc_found_by_itself_and_one_given_by_its_parameters.

- [x] MS2 - byte stuffing undone before framing: `svcore/stuffing.py` (`unstuff` SLIP / HDLC / COBS vectorised or per
  code byte, each byte with the time of the raw byte it came from, broken packets marked; `found` - delimiter recurring,
  every escape valid with one seen / COBS chains landing, lengths repeating, never a quantity in small steps or a few
  states); `bytestream._decode_packets` (rule `packets`, the header only when all packets share one, the type byte
  from offset 0); `protocol.unstuffed` + `frames_binary(packets=)`, `check` (stuffing: no header / length needed),
  `suggest` (`stuffing`); msginspect, the report's structure table (`msg_w.stuffed`; `msg_last` up to 4 bytes - a
  CRC-32 would have raised) and `[[messages ... stuffing slip]]`. UI: *Framing ▸ Stuffing* and the structure's
  *Stuffing*. Tests: backend test_stuffing (9), e2e test_messages::test_a_slip_link_unstuffed_by_itself.

- [x] MS4 - a byte pattern searched in the whole stream and the messages as a table: `msginspect.search` (hex with
  `??`, every place by a sliding window, the interval and its share, the message each place is in by the structure's
  frames, the first n with their context; the bytes as sent for a stuffed link) and `frames_table` (binary and text);
  routes `/api/messages/search`, `/api/messages/export-frames` (CSV). Step 2: *Find bytes* and *Save the messages as a
  table…*. Tests: test_msginspect (+2), e2e test_messages::test_find_bytes_in_the_whole_stream_and_save_the_messages_as_a_table.

- [x] MS-T - the timing's shape in words where the user meets it: `bytestream.timing_shape` (the intervals' humps on a
  x1.5 log jump: one rate with a robust jitter (1.48 x MAD, a clock's rounding zeroed), two rates or bursts told apart by
  how often short and long alternate in time, one wide hump = no steady rate; gaps = small humps at whole multiples of
  the period, with the messages missing) in `characterise` and per message in msginspect's `summary.timing` (every
  message). UI: `msgTiming.ts` (`timingWords`, `fmtDt`; Vitest), a cell per message in step 4's list, the interval
  histograms' titles and captions (`plotTiming(..., shapes)`); the serial-link guide's step 2 opens the RX timing (the
  lines stay at four steps). Tests: test_msginspect::test_the_time_between_messages_in_words, e2e
  test_messages::test_message_timing_as_histograms, test_welcome_cards (serialLink).

- [x] MS6 - a field's `role`: `counter` / `time` (+ `tick`, s a count; `protocol.check` - whole-number types only).
  `protocol.unwrap` (any width), `clock_tick` (a power of ten whose reading follows the receive time within 20 %, never
  ahead of it - the serial example's yaw ramps at 1000 cdeg/s and wraps at 360 deg: not a clock), `field_roles`
  (`<msg>.timing.lost`, `<msg>.timing.delay`; report `counters` - lost, jumps, repeats - and `clocks` - delayMax,
  delaySpread, driftPpm by a line fit); `_guess_fields` marks counters (u8 / u16) and the first clock; msginspect
  `summary.counters` / `clocks`. UI: *It is* (+ *One count*) in the field's ƒ menu (the button shows № / ⏱), the words in
  step 4's list (`msgTiming.roleWords`), Message timing's delay histogram and lost plot. The serial link's HEARTBEAT
  counter marked (generator + files). The report part reads the framing only (no fields): not in [[messages]]. Tests:
  test_protocol::test_a_counter_and_the_devices_clock_marked_or_found, Vitest msgTiming, e2e test_message_timing_as_histograms.

- [x] MS3 - `bytestream`: `_lenval` (1-4 bytes, le / be), `_frame_rule` tries a 2-byte length either order (taken only
  when it fits clearly better than one byte), `_len_at` / `_lens_at` / `_type_off` / `_rule_text` with `size`;
  `protocol`: `head_value` (length / type `size`, `endian`), `messages_by_id` + `pick` (a message's `when`: the mode
  byte's offset and value; one without `when` the default), `msg_name`, `array_columns` (`count` a number or a field's
  name, `stride`; NaN past the count), `check` (sizes, `when`, `count`, two ids without `when` refused);
  `frames_binary` / `parse_binary` group by the message picked; msginspect (`_roles` length / type bytes and every
  array element, search, frames_table) through `pick`; `suggest` carries a 2-byte length; the report's structure row
  says it. The form: *bytes* (+ order) beside the length and the type, *if byte … = …* on a message, *ƒ ▸ Repeats /
  every*. Tests: test_protocol::test_wide_lengths_two_byte_ids_a_layout_by_mode_byte_and_arrays, e2e
  test_messages::test_a_two_byte_length_found_and_an_array_by_its_count.

- [x] MS5 - `svcore/structimport.py`: `from_c` (structs typedef or not, packed; bit fields; `char[N]` ascii; arrays
  `count`; nested structs `outer.inner`; ids from `#define` / enum / `// id:`; a header struct -> length / type and a
  `#define ..._SYNC` -> header), `from_csv` (columns by name, any order, `,` `;` tab; type names of C / ICD tables),
  `from_mavlink` (wire order by type size, extensions after, crc_extra (HEARTBEAT 50, ATTITUDE 39 checked), enums ->
  labels, v1 FE / v2 FD with a 3-byte id and `zeroTail`), `merge` (the current frame kept, fields moved after
  `payload_start`), `load`. `bytestream.Check` scheme `mavlink` (CRC-16/MCRF4XX over the frame + crc_extra[id]);
  `protocol`: a field past a short frame's end reads NaN (0 with `zeroTail`); type id up to 4 bytes. Route
  `/api/messages/import` (a structure that `check` refuses is returned with `error`). UI: *Import a definition…* in step
  3's library menu (`api.messagesImport`), a toast with the notes; a non-preset checksum shown in the form's menu. Tests:
  backend test_structimport (5), e2e test_messages::test_a_c_header_imported_into_the_frame_found.

- [x] MS7 - `svcore/capture.py`: pcap (both byte orders, µs / ns) and pcapng (SHB / IDB with `if_tsresol` / EPB / SPB)
  read without a dependency; link types Ethernet (+ VLAN), raw IP, Linux cooked v1 / v2, loopback; IPv4 / IPv6, UDP
  and TCP (a repeated TCP segment skipped); one byte signal per stream `udp|tcp <sport>><dport>` (addresses when ports
  collide), each byte at its packet's time from the first packet; other packets counted. A raw dump (`.raw`, `.dump`,
  a `.bin` without DataFlash's `A3 95`) -> one signal `byte` timed at 115200 baud (the report says so). Files: open
  dialog / filecheck / live watch know the extensions. CLI `messages` (`--signal`, `--structure` incl. imported C /
  CSV / XML, `--decode` template, `--out` one file per stream, `--max-bad`, `--max-unknown`, `--junit`, `--json`).
  Tests: backend/tests/test_capture.py.

- [x] FI 15 (with MS) - `protocol.text_stream` (a text stream described with `bytestream.decode`'s keys, each sentence
  id a type, `names`); `reportparts_messages`: `_text` before the binary decode, `tname`, a text line instead of the
  packet table, links / anomalies on binary streams only; `/api/messages/streams` rows `text` + `names` (chips by id);
  the GPS example's report has `[[messages rx_byte]]`. `/api/messages/decodings/match`: the recording's folder's
  `.svdecode.json` first, one copy of the same template. Layout templates: `decodings` (DecodingTemplate + slot, from
  `ws.messageStreams` on the template's files; `messages.decodingOf`, `applyTemplateDecodings` after the apply).
  Tests: test_gps_nmea_example::test_the_report_reads_the_port_s_sentences, test_decoding_templates (beside), e2e
  test_messages::test_a_template_beside_the_file_and_a_layout_template_carry_the_decoding.

## FI - the remaining items (2026-12-10)

- [x] FI 1 - the guide line: `<key>Line` (en + he) beside each step's / done words, at most 100 characters (Vitest
  `demoGuide.test.ts`: every line of every example in both languages); DemoGuide shows it on one line (ellipsis), the
  long words as its tooltip and `aria-description`; the count as dots (`data-count` "i/n" for tests, the label
  *Step i of n*). e2e: the files that read `.demo-guide` (test_welcome_cards, test_folder_of_recordings...).

- [x] FI 7 - `Signal.role` (models.py, optional): "mux" set by can_loader on the DBC's multiplexer switch; autocheck
  `_numeric` skips it (it was "Thermal.page oscillates at 2 Hz" on the CAN example). Not labels: as a lane it filled
  [[states]] / [[moments]] with 640 page changes. Test: test_can_bus_example (the switch, no finding).

- [x] FI 8 - `reportparts.differences`: a pair with no common time is counted apart (never compared, never "same");
  with no row left the part says `diff_apart` (en + he: each file's span, *Align time with another file…*). Compare
  already said "do not overlap". Test: test_sim_vs_flight_example (before the align).

- [x] FI 9 - `overview.scan` spikes: widths up to 32 samples (was 16: a 0.25 s burst at 100 Hz was out of reach);
  the before / after test at 4 noise (3 failed by noise once in ~300 samples) and holes of one or two samples inside a
  burst closed; the samples just outside must be the signal's own level (median of the window beside), so a longer
  event is not reported as its piece. Test: test_overview (bursts 1..12 at 50 Hz, 1..25 at 100 Hz, flat / noisy /
  bump, each one spike from its start to its end; 0.3 s not a spike).

- [x] FI 11 - `analysis.is_discrete(y, name=...)` / `named_as_measurement`: a physical unit in the name (not `-`,
  `enum`, `#`...) or a measured quantity's word (MEASURE_WORDS) makes a few whole levels a value; a state's word
  (STATE_WORDS) wins. `Store.detected_discrete` passes the name; the user's *Read as* still overrides. Tests:
  test_state_or_measurement; test_report_parts' bench (Pressure [bar] now has its mean per phase). Docs: features.md.

- [x] FI 10 - `setpoint_pairs` / `setpointPairs` (twins, the shared `setpoint_cases.json`): a setpoint in a command
  group (`CMD_GROUP`: cmd, ref, setpoint, desired...) with no partner in its group pairs with the ONE signal of the file
  whose leaf is its stem in a group that is not a command group (two candidates: none); `D_PREFIX` (`D` + a stem of 3+
  letters, same group only). Docs: naming.md / .he.md (the table; the guide's words in i18n files gdCmdText, written into
  the docs by namingGuide.test). Tests: the shared cases, desired.test (8 copter pairs), e2e test_setpoint_pairs.

- [x] FI 3 - templates.ts `templateFromTabs` / `applyTemplate` (`ownSettings`: histBins, histNorm, contourLevels,
  specFmax, xlim, legend, legendW - only those set) and `fftOrders` as `{name, slot, unit, blades}`; svcore/templates.py
  `resolve` passes them and resolves fftOrders' name (dropped when the file lacks it); batch reports draw the bins / bands.
  api.ts TplPlot / ResolvedTab. Tests: test_round_n_templates (keeps / old template unchanged), Vitest
  templatePlotSettings.test.ts.

- [x] FI 6 - `chain.is_chain` (guidance in the stages, or a truth and a navigation) gates `chain_files`; found.ts
  `isChain` the same for the *End to end* find, and `gncLayers` counts a loop as guidance by the server's
  layer_of / kind_of on chain_names.json (`loopLayer`) - ArduPilot's altitude loop. Tests: test_chain (pump,
  investigate: no; gnc example, copter: yes), found.test.ts.

- [x] FI 12 - units.ts `plotSignalUnit` / `scaledUnit`: the plot's scale / offset matched against CONVERSIONS (its
  `to`), else `u ×k ±b`; a label with its own unit wins. TimeChart's axis, PlotView's legend value, plots.ts's
  right-axis offer. Vitest units.test.ts. (The report's plots carry no axis unit.)

- FI 2 (2026-12-10) DONE - the map framed on its tracks: `globe3dParts.fitRange(radius, w, h)` - the distance from the narrower of the view's two angles (Cesium: 60° across the wider side), 15 % room, at least 800 m (a still object: the ground around it, not the camera on it); `Globe3D` fit uses it instead of 2.6 radii / 1.5 km. Vitest `fitRange.test.ts`.

- FI 17 (2026-12-10) DONE - pieces of trail left behind (owner, 2026-12-10): in `Globe3D`'s update, an object with no place at the time (`objectAt` null: before / after its track, a gap in it; or no height) hid its model and name but not the glow of its last 10 s (`d.recent`), the drop line and its disc - they stayed where the last place drew them. Now all go (`hideNow`). Only with the full effects (a graphics card): the light mode has no glow. e2e `test_no_trail_left_behind_when_the_time_leaves_the_track` (a faked graphics card's name; fails without the fix).

- FI 16 (2026-12-10) DONE in the tool - the README's map pictures on the satellite photos (owner, 2026-12-10): `tools/make_readme_media.py` `README_MAP` (`SV_README_MAP`, default `satellite`) for the scenes 05 28 31 54 (44 and 46 were already on the photos); 54 waits for the globe's tiles. The pictures need the internet: made on the owner's machine (`python tools/make_readme_media.py --only 05 28 31 44 46 54`, then `tools/make_social_preview.py`).

- FI 13 (2026-12-10) DONE - one Hebrew vocabulary: `docs/dev/GLOSSARY.he.md` (signal סיגנל, test bench עמדת ניסוי, bytes בתים, roll / pitch / yaw גלגול / עלרוד / סבסוב, "הגבהה" only for a gun's elevation...), a pass over the UI's, reports', examples' and docs' Hebrew ("אות" -> "סיגנל" ~90 places, kept for a radio's signal strength and a letter); `backend/tests/test_hebrew_glossary.py` fails on a replaced word. A checks file's `names` (`{"he": ...}`): `app.checks.in_language`, used by [[requirements]] (the report's language) and `/api/runs/{id}/checks-file?lang=` (ChecksView sends the app's language); JUnit / CI / measures keep `name`. The examples' checks files (bench, CAN, GPS, report demo, servo, process plant, Monte-Carlo) have Hebrew names. Tests: test_checks_names.py, test_report_parts (the Hebrew report shows them).

- FI 14 (2026-12-10) DONE - keyboard and contrast: `ContextMenu` (Overlays.tsx) - the first item focused on open, ↑ ↓ Home End among the enabled items of the menu in focus, ← (→ in RTL) from a submenu to its item, a submenu's first item focused when it opens from its item; `MenuItem.heading` - a title and its items as `role=group` named by it (Help ▸ Examples; was disabled items indented with an em space). `DemoGuide` - a step that arrives focuses its button (not from a field), Esc closes the line (Space stays the cursor's key: the shortcut cancels it on keyup). Contrast: the light theme's state lanes outlined in the axis colour (5.7:1; pale states were 1.6 - 2.5:1 on white - the palette kept, darkening them would merge pink with red and the blues); one teal lifted for its label (4.50 -> 4.68:1); `contrast.test.ts` keeps labels at 4.5:1 and limit / cursor / axis lines at 3:1 in both themes. The reportDemo card's alt text named a phase lane its picture does not have - fixed (en + he).

- FI 18 (2026-12-10) DONE - signals at different rates in one CSV (owner, 2026-12-10): `svcore/time_pairs.sparse_columns` after the name pairs in `csv_loader`: a column with empty cells becomes its own (t, y) when it is sparse (>= 40 % of its span empty in >= one run per two values: a slower rate, async messages) - a dropout over 3 x its median step gets a NaN, drawn as a gap - or when its holes are short in time (a step over a hole no longer than 1.5 x its step between adjacent rows: a fast signal skipped where only others came; 0, 1, _, 3 is a dropout). An infinite value is a value, not an empty cell. A dense column with a real dropout keeps the file's time, its NaN and the cache. Setting `sparse_columns` (Import options, default on), report `sparseColumns`. Example `examples/multirate/` (generator `make_multirate`, h5py): HDF5 / own-time CSV / empty cells, the same seven signals; README and docs/csv-time-series-viewer.md say how to record. The flag / rate *Updates of the signal* (derivative, integral) is unchanged.

- FI 4 (2026-12-10) DONE - opening speed measured: every layout example shows its tabs in 0.4 - 1.2 s and its first tab drawn in 0.5 - 1.3 s (4-CPU sandbox, software WebGL); the Sweeps examples 0.15 - 0.3 s. Only the 3D view takes longer on a cold first open (ardupilot 2.3 s, gncEndToEnd 2.9 s in all): Cesium is its own chunk and starts after the layout, which says *Loading the 3D view…* meanwhile - the screen is never unchanged. No code change; e2e `test_every_example_opens_within_budget` (13 examples, tabs < 3 s, drawn < 6 s for CI) in test_perf_budget.

- RP 1 (2026-12-10) DONE - plots read right in the report: `report.py` sends a state's codes and its end (`states: [t, label, code]`, `statesEnd`); `viewer.js` draws a state beside values as a band above the plot (`drawLanes`, the app's STATE palettes; the plot's top padding grows by a lane each), its legend chip hides the band; the PDF / Word picture the same (`axvspan` along the top); a plot's title `<p class="ptitle">`; `reportdoc._status_dots` turns ✔ ◐ ✖ in text (never attributes) into CSS dots, the word kept beside it.

- RP 9 (2026-12-10) DONE - the difference on its own axis: `reportparts_chain._difference` (execution minus the command interpolated on its samples; course / yaw / heading wrapped) as a right-axis series in the loops' plots; `plotActions.addSignal` puts a derived `sub` / `absdiff` of two signals already in the plot on the right axis when it is free.

- RP 2 (2026-12-10) DONE - folded sections: `reportdoc._folded` / `_fold` (## then ### nested `<details class="sec secN">`, summary = heading + `.sec-st` worst mark + `.sec-gist` first sentence), only when `preview` is not set; strings `openAll` / `closeAll` (report.STRINGS en + he); viewer.js: the buttons, `openTo` on link click / hashchange / load hash, `beforeprint` opens all, `toggle` sends a resize; `window.__svSections` for tests. Word / PDF / LaTeX unchanged (all open).

- RP 3 (2026-12-10) DONE - the problems list: `reportparts._section_of` gives each part's highlights `at` (the heading id above its marker); `summary` keeps the last `at` of a text said twice and writes ` · [details](#id)` (`sum_go`); the rest in `> [!MORE]` (`reportdoc.CALLOUTS` + MORE: its first line its title; HTML `<details class="more">`, printed formats open).

- RP 4 (2026-12-10) DONE - `[[chain strip]]`: `reportparts_chain._strip` (worst row status per stage of `run_chain`'s table, `ch.STAGES` order, a link to `p.anchors[stage]`); `expand_all` sets each chain item's `_anchors` from where its `[[chain STAGE]]` markers sit (`_section_of`); `Part.anchors`. In `make_gnc_layout` (en / he) and `reportReady.chainText` before `[[summary]]`; the library entry `rpChainStrip`.
- RP 5 (2026-12-10) DONE - a tab as its grid: `reportDoc.resolveRef` adds `grid` {rows, cols, colSizes, cells} to a whole tab of 2+ columns; `reportdoc._grid_html` (`.pgrid`, `minmax(0, Nfr)` per column, negative inline margins to 1480 px, one column under 900 px / print margin 0); `_with_hint` above the grid; `_paper_pairs`: PDF `plot_row`, Word `pair_rows` two a row.
- RP 10 (2026-12-10) DONE - a tab's states strip: actions `addTabLane` / `moveTabLane` / `copyTabLanes` (one commit each), `lanes.bandMenuItems` (the lane's menu + Move up / down + *Copy the strip to* ▸ tabs / Every tab), `bandAddItems` (`alwaysState` signals), TabBand's `.band-add`; `plotSpec.tabLanes` (stacked: the top time plot; grid: each time plot) adds them as `state` signals to every page / picture spec.
- RP 7 (2026-12-10) DONE - the examples' reports at the bar: the 13 generators (en + he) open with **The question** / **The answer** (the lecture: *What you will learn*) before the first `##`; `[[toc]]` dropped from the top of the ten that had it; the table of goal, reader and take-away in `docs/dev/REPORTS.md`; test `test_example_reports_answer.py`; the examples' part sets in their tests without `toc`; the ballistics `lecture_report*.html` made again.
- AR 4 (2026-12-10) DONE - `svcore/sweep/auto.py` (`analyse`, `direction`, `failure_of`, `eta2`, `effect`, `roles_of`), `app/reportparts_sweep_auto.py` (`auto`, the figures), `reportparts_sweep._auto` (`[[sweep auto]]`, a table with no question; `file` from the CLI), `Part.level` / `_level_of`, `[[answer]]`'s `lead`; CLI `report --sweep`, `autoreport.sweep_lines` / `prepare(sweeps=)`; frontend `autoSweepLines`, `sweepRef` auto, `rpSweepAuto`. Example drone_tuning_auto_report. Tests: test_sweep_auto, Vitest.
- AR 2-3 (2026-12-10) DONE - `overview` skips the map objects' lat / lon picks when `trajectory` is in the document (`Part.doc_parts`); map.html `autoFit` / `fitSize` (refit on the first real size), scene3d.html `fit` by the view angle and aspect, `autoFit` / `fitAsp`. Tests: e2e test_auto_report.
- AR 1 (2026-12-10) DONE - `[[answer]]`: `reportparts.answer` (`ranked_highlights`, `_gist`), `Part.fact` / `facts` through `expand_all` and `_one`; facts in overview, trajectory, states, requirements; strings `ans_*`, `facts` (en / he); `[[answer]]` replaces `[[toc]]` at the top of auto_text / readyText; library `rpAnswer`. Tests: test_report_parts ar1.
- RP 8 (2026-12-10) DONE - decks: `app/reportdeck.py` (`outline` short / lecture over the resolved blocks and plot items; `deck_html` a self-contained page, `window.__deck`; `deck_pptx` python-pptx, blank layout, RTL paragraphs for Hebrew, math via `math_png`, notes); `build_doc` `deck` / `pptx`; `ReportRequest.deck`; CLI `--format pptx|deck`, `--deck`; ReportScreen *Export ▸ Presentation* (4 items). Dependency python-pptx. Example: ballistics `lecture_slides(.he).html`. Tests: test_report_deck.
- RP 6 (2026-12-10) DONE - the map in the HTML as in the app: `scene3d._layers` (per object, each a bonus that never fails the page) - `trackColor` state / value (`cval` aligned on the track, held for a state; `ckey` the codes seen with their texts), `aim` / `aimFrom`, the run's log events (`store.log_info`, modes / warnings / errors, its time offset), `vecN` / `vecE` through `heightprofile.vectors_along`; `scene.profile` / `scene.events` from `plotSpec` (`showProfile`, `showEvents`); scene3d.html: per-vertex colours in the line shader (`vcol`, `useV`, the app's STATE palettes and viridis, recoloured with the theme) and `#ckey`; the aim's mark, held points numbered, its dashed line and distance; event dots and texts (*Events*); arrows (*Arrows*); `#prof` the primary's height and ground along the distance with the time; `S.notHere` in the footer. The flat map page (map.html) is used by no report since P4 (a Map goes out as the 3D page) - unchanged. Tests: test_scene3d rp6 (2), e2e test_the_maps_layers_in_the_3d_page.

## FI 5c - every map object offered to *Where it would land if it fell now* (owner, 2026-12-10)

- [x] FI 5c (owner: "it offers only two objects to continue, not all the objects"): `fallToGround`'s rule `flying` also
  dropped every object classed `"other"` (a name with no truth / navigation / receiver word) - on the ballistics example
  `met` and `vacuum`, so two of four tracks were offered; marked points were left out silently. Now `fallPick.ts`
  (`fallChoices`, Vitest `fallPick.test.ts`) lists every object of the map with the reason one cannot continue (`aim`,
  `noAlt`, `prediction`, `missing` - its file closed) and its file's name beside a shared name; `chooseMany` (Overlays)
  takes `off` per option (greyed, the reason beside it) and has an *All (n)* / *None* button; `shadowImpact` adds all
  the points in one commit and its message's Undo is `deleteMadeSignals` (the signals and their points). e2e
  `test_maps_names_pairs::test_where_it_would_land_offers_every_files_tracks_and_one_undo_takes_them_away`.


- [x] FI 5b (owner: "I see countries' borders in some of the map layers, but what about the Offline map itself? There
  are no borders there"): a Map plot is the globe since P4, and only the flat map drew borders - the *Borders* switch
  did nothing in 3D. Now: `components/geoMap.ts` holds the one stroke (`borderRings` - the rings projected once,
  `borderRuns` - clipped to the picture with the dash phase kept across a tile's edge, `strokeBorders`, `borderTile` -
  256 px tiles drawn in the page, an empty tile is one shared 1-pixel picture, the last 64 kept) and the one rule for
  names (`placeShown`, `countryShown`); GeoChart draws through it. `components/globeBorders.ts`: `mapWithBorders` (the offline map's tiles with the
  borders drawn INTO them - one layer as before, nothing per frame; a layer of their own cost the light mode 40 % of
  its frame rate, 6 against 10.5 fps measured; past the map's level 14 only the tiles a border crosses are made, the
  rest left to the globe through the discard policy), `borderProvider` (a layer of their own, over a photo only) and
  `globeNames` (labels for the
  names on screen only, at most 90 - 60 in the light mode, picked by each place's own scale, behind the horizon and edge-on ground left out,
  off the objects' / events' / places' labels; a pass at most 5 times a second after the camera moved). Globe3D: on over offline / photo layers and whenever an online layer
  is down (`useLayerDown`), line 0.85 x the flat map's width (0.7 in the light mode, where a tile is shown 2-4 times
  its size). Colours: `--map-border`, `--map-border-halo`, `--map-name`, `--map-name-halo`, `--map-country` and
  `--map-photo-*` (index.css, both themes; GeoChart's hard-coded ones moved there). No saved field changed
  (`geoBorders` as before). Measured (software GL): a tile 0.5-1 ms, the first ~10-35 ms (the projection), ~170
  tiles for a zoom-out from 40 km to the whole earth; a names pass <= 55 ms worst, usually a few; frames a second
  turning the camera 8 with borders and names against 9.5 without; the page's heap + ~10 MB. worldCountries stays its own chunk (464 kB).
  Tests: `components/geoMap.test.ts` (11), `tests/e2e/test_globe3d.py::test_borders_and_names_on_the_3d_map` (hook
  `window.__svGlobeBorders`: layer, names, zoom, tiles). Docs: maps-and-3d.md, GUIDE.md; the hint en + he.

## EX - the examples put in order (owner, 2026-12-09 / 10)

- [x] EX 17 examples in six groups, each a short finished story of one area (TASKS: *EX*, *EX - the list built*, Log).
  The bar: opens on a prepared layout in the UI's language (open kind "layout": the example's own template, en + he,
  written by its generator), a guide line of 2-3 steps (demoGuide.ts), a written report, a docs page en + he
  (docs/examples/), a generator in GENERATORS, a backend test of the story (test_<name>_example.py). Sweeps examples
  keep `sweep` / `study` / `summary` and gained guide lines (DemoGuide renders over any Sweeps study). Touches:
  fs.py EXAMPLE_SETS (the menu's order), api.ts ExampleId, exampleTasks.ts (groups + FEATURED), Welcome.tsx,
  templateExample.ts (keepCurrentReport, addSweepSection), capabilities.ts, i18n/welcome.ts, reportDoc.ts (a part
  beside a tab of its name; `{{ }}` by a name without its unit), conditions.py, autoreport.py, viewer.js,
  tools/view_example.py (an example as the user gets it, a picture per tab and per guide step).
- [x] EX-b `gncEndToEnd`, `bridgeInspection` to the bar (branch claude/ex-gnc-bridge-examples, 2026-12-10; TASKS Log: EX-b).
  Generators make_gnc_layout.py / make_bridge_layout.py (the templates en + he and `<name>_report.md` / `.he.md`; the
  recordings' bytes untouched), tests test_gnc_example.py / test_bridge_layout_example.py, guide lines in demoGuide.ts
  (continueToTheGround: fallToGround.fallOf on the example's map; showTheSite: /api/chain's site places, no tabs),
  pages docs/examples/gnc-end-to-end, bridge-inspection. A template cannot carry a site (a 3D model's place holds a
  full path) nor a derived track: both are guide steps.
- Later (TASKS *FI*): the guide line shorter; a map framed on its track; templates keep plot settings (fftOrders,
  histBins, contourLevels, specFmax, xlim, legend); a decoding template beside the recording; the map pictures.

## OR - an outside review of the automatic check, the UI and the first use (a reviewer, 2026-12-11)

Each item reproduced first on a recording made for it (TASKS Log: OR). Fixed in the round:
- [x] OR1 a clock time (1.7e9 s) + a step: `/api/runs/{id}/health` answered 500 and `report --auto` made no report -
  `requirements._f` asked for a negative number of decimals. test_autocheck_robust.
- [x] OR2 one check that breaks is its own finding (`notJudged`, a warning; `autocheck._judge`, `findings`): the rest
  runs. The page showed a failed check as the green verdict (`ChecksView` reads an error as "none").
- [x] OR3 a two-valued signal is a state, not an oscillation; numbers too big to square (scaled before the FFT / RMS).
- [x] OR4 one wrap rule for a pair: `compare.loop_angle_period` (the unit from the values when the name has none,
  rad too) in `autocheck`, `reportparts.tracking` / `poor_tracking`, `chain`; `angle_period` unchanged for compare.
- [x] OR5 singular wording (`trk_intro1`, `trk_cap_steps1`, `mo_intro1`, Hebrew "פעם אחת" in `why_text`); a pair with
  error 0 is no highlight and no moment.

Second round (the same day; the reviewer was asked to fix what he had listed):
- [x] OR-S1 a time column that names its unit opens in seconds: `store.open_file` reads the unit from the column's
  name when the settings say nothing about `time_scale` (`load_report["timeUnit"]`, the page's note `timeUnitRead`);
  `/api/session/restore` opens with `time_scale` 1 where none was saved, so a work saved before keeps its time; the
  Time axis dialog's 1 on such a column is kept as a choice. test_time_axis.
- [x] OR-S2 (the part that is words) `time_axis.clock_start`: `load_report["clockStart"]`, the page's note, the
  report's `ov_clock`. Open: the axis itself in clock time, *Start each file at 0* (OR-S2b).
- [x] OR-S2b `chartUtil.clockTicks`: a time axis whose ticks are all a clock's (2000 .. 2100, as `clock_start`)
  reads HH:MM:SS UTC, the date where it starts and changes, tenths below a second; files.ts offers *Start each file at 0*
  (`sync.startEachAtZero`: the time offset, Undo) when a clock file opens beside one from 0. Vitest chartUtil, e2e
  test_features D11e.
- [x] OR-S3 `ChecksView`: `healthFailed` - amber verdict, *Try again*. Open: the strip above the plots reads a failed
  request as no findings still (`OverviewStrip`), e2e for both.
- [x] OR-S4 `reportparts._siblings`: numbered names with the same sentence, level and values in one highlight.
  Open: an actuator at its stop while disarmed counted (OR-S4b).
- [x] OR-S4b `chain.saturation`: the stop the recording starts at, held from the first sample (and back to it at
  the end), is rest - left out of the count and of the time the share is of; `idle` = its length. Test: test_chain.
- [x] OR-S5 `reportparts.steps` leaves out a step under 3 x the measured noise; the table's *Mean error*.
- [x] OR-S6 `reportparts.wraps` / `circular_stats`, `state_means(period=)`. Open: the page's own statistics (the
  legend's, the Runs matrix) still average a wrapping angle plainly (OR-S6b).
- [x] OR-S6b `reportparts.with_circular` / `circular_spread`: `/api/stats` (legend, Inspector; in a window and
  in a state) and `/api/compare/all` (each file's mean / std, `meanSpread` the short way round) give a wrapping
  angle's mean direction and circular spread, `circular` = the period. Test: test_compare_angles (OR-S6b).
- [x] OR-S7 `csv_loader._to_numeric_array` reads a clock time written as text; `filecheck` `csvNoTime`. Open: the date
  joined to the time (a recording through midnight), a file whose rows go back said and split (OR-S7b).
- [x] OR-S8 `test_example_data._same_frames`: a CAN log one count of one signal away is the same recording.
- [x] OR-C `check --auto [--strict]` (cli.py `_auto_results`): the automatic check as pass / fail, JUnit, JSON.
- [x] OR-P the same output, less time: `reportparts._tracking` (once per document, `_SHARED`, 256 MB at most),
  `span` in one partition, `compute_signal_stats` shares a time vector's weights, `overview.scan` makes no spike
  pass where the whole signal spans less than a spike. 1M rows x 27 signals: the report 7.5 -> 6.9 s here.

Third round (the same day): the release prepared again, and
- [x] OR-S3b `OverviewStrip`: a failed health request is one point to look at.
- [x] OR-S7b `csv_loader._through_midnight`: a clock time as text goes on through midnight.
- [x] OR-S7c `csv_loader._join_date` (a `Date` / `Day` column beside a clock `Time`: iso, dmy / mdy by a day above 12,
  `dmy?` said; `load_report.dateJoined`), `_restarts` (the time falls back by more than half of the part before it:
  `load_report.restarts`) and `CSVImportSettings.segment` (one part, named "(k/n)", kept in its import settings);
  files.ts: the notes and *Open as N files*. Tests: test_bad_files (date, restarts, segment), e2e test_features D11f,
  test_checks_view (the check that did not run: `page.route` 500, Try again).
- [x] OR-N1 (+ OR-D6) the Checks rail button's count (`checksMark`, UI state, published by OverviewStrip's
  `useCheckCounts` - now counted with the strip folded too; red / amber), *Automatic report* chip in the empty plot
  (`openAutoReport`). e2e test_checks_view, test_first_minute.
- [x] OR-D3 OverviewStrip `clusters`: flags within ~22 px of the track's measured width (`useSize(rowsRef)`) are one
  marker; `.ov-flag.wide` for 10+. e2e test_overview_strip, test_less_clutter, test_plot_room, test_flat_line_solo,
  test_what_changed.
- [x] OR-D2 `drawLogMarksOn(…, names)`: the event's text only in the tab's active plot (`tab.active`, or a tab of one
  plot); the line, the marker and the hover title everywhere. e2e test_features (131).
- [x] OR-D4 `.tl-trail` nowrap, the range shrinks to 48 px, the ghost check's words ellipsized. e2e
  test_maps_names_pairs (one line at 1366).
- [x] OR-D1 `declutter.placeLabels` (four places per label, obstacles: the objects' models and names) in Globe3D's
  postRender pass; event labels CENTER with a background; the old one-place `declutter` removed (its tests moved).
  Vitest declutter; e2e test_globe3d (21), test_map_objects (11), test_map_smooth (6).
- [x] OR-N7 `issue.ts issueMarkdown` (pure, Vitest) + HealthRow *Copy as an issue* (`copyFindingAsIssue`: the
  run's thresholds, the version). e2e test_checks_view (the clipboard's Markdown).
- [x] OR-N8 `[[overview]]` `ov_samples` (en / he): the samples read per file; every statistic on all of them, plots min / max per pixel. pytest test_report_parts.
- [x] OR-N6 `svcore/units.py` (table by kind, `conversion` / `convert` / `match`); names file `units`; `rp.in_command_unit` in the report's tracking and `chain.check_loop` (+ the sentence under the table); `compare_table` row `units` + CompareTable's mark; checks file `unit`. pytest test_units.
- [x] OR-N2 names file `setAside` (`aside_matches`, `set_aside`); `POST /api/runs/{id}/names/aside`; `reportparts_health.findings` keeps them apart (`setAside`, not in the counts), `[[health]]` says them; HealthRow's two buttons + ChecksView *Set aside (n)* with *Bring back* (and the toast's Undo). pytest test_names_file, e2e test_checks_view.
- [x] OR-N4 / OR-N5 / OR-N3 `svcore/history.py` (rows by kind - the numeric signal names; `changes`, `began`, `baseline`; written only when a row changes) + `app/history.py` (`row_of` cached per loaded run, `keep` from `reportparts_health.findings` - the app's Checks and `check --auto`, `baseline_findings` code `baseline`, `since_last`); routes `/api/runs/{id}/history` (+ `/good`); files.ts `sinceLast` toast (*Compare*); ChecksHistory.tsx; CLI `history`. The names file's DELETE keeps `setAside` / `units`. Baseline on the whole recording (not per state: a state's stretches vary run to run; named in docs). pytest test_history, e2e test_checks_view.
- [x] REV-S1 `[[stretches CONDITION; SIGNAL, ...]]` (`app/reportparts.py stretches`: `store.evaluate_condition`, each stretch's raw samples from 0 as an inline series, the mean and ±std on a 400-point grid; `| top N, table`); PARTS / KNOWN / S en + he; reportReady's scenario category lists the session's conditions (`Choice.conditions`); rdHelpText. pytest test_report_parts (a needle kept in its stretch).
- [x] REV-S2 `/api/conditions/mine` (GET / PUT, `my_conditions.json` in the app's folder), `/api/conditions/export` / `import` (kind `signalviewer.conditions`; one per name; combined ones not kept); `myConditions.ts` (`saveToMine`, `addToSession` through saveCondition - Undo, `myConditionsMenu`); the panel's *My conditions ▾* and the row's ⋯ *Save to my conditions*. pytest test_my_conditions, e2e test_conditions (6).
- [x] REV-S3 rest - names file `roles` (an object's class) and `objects` (by signal names; `set_object`), `POST /api/runs/{id}/names/object`; `svcore/objects.apply_names` (the server's detect, the report's objects) and `objectDetect.ts applyNames` (the page's, from `RunInfo.names`); ObjectDialog *Keep with the recording* (an LLA object of one recording's own signals); ChecksNames lists objects (Remove), classes and units; units (OR-N6). pytest test_names_file (6), Vitest objectDetect (26). The session's objects still read (nothing moved out of old sessions).
- [x] OR-D1..D3 Checks' four tabs two by two in a narrow panel (`features.css`, a container query on `.side`), the
  start page's sentences balanced (`welcome.css`), the trail's field without its repeating placeholder (`TrailRow`).
- [x] REL 1.51.0 prepared again (TASKS: the REL row, Log).

Every item above is built (2026-12-11).

## REV - the review of 1.51.0: verify, fix, find what was missed (owner, 2026-12-10)

Every item reproduced first (TASKS Log: REV <item>); one not reproduced is recorded so, with the evidence.
- [x] A1 unstable e2e - the cause, not a retry: `goto_folder` compares the resolved path; Sweeps' formula completion
  places the caret in the same commit (an app race). Each file 10 runs alone, the whole suite once.
- [x] A2 decks - a lecture shows at most three plot slides a section (the first two on their own, the rest one slide of
  small multiples, past six named in its notes); in Hebrew a plot slide is titled by its section, the plot's title on
  the caption line; every line of the HTML deck its direction as the PowerPoint's (`para_rtl`), the counter LTR.
  Checked: every example's report (13 + 3 Sweeps tables) en / he, short / lecture, HTML in Chromium at 1280x720 and
  1000x800 (`__deck.overflow()` empty) and PowerPoint (shapes within, LibreOffice pictures).
- [x] A3 the map / 3D pages in the report's language - the time's unit, the footer's line, the sources' words
  (`PAGE_STRINGS` sec / embedded / embedded3d / kinds, `attribution_in`, viewer.js `T.sec`); test_report_map_pages.
- [x] A4 the report's map sharp for a small track - levels from the track's box (fit - 1 .. fit + 1, never shallower than
  before), the offline map drawn past zoom 14 for exported maps (`basemap.DEEP_ZOOM`, `tiles.tile(deep=True)`), a level
  not drawn when its estimated size cannot fit the budget.
- [x] A5 state names on report plots - over their own stretch only, cut with "…" or left out (viewer.js `cut`,
  report.py `_state_names` fitted when drawn), the legend names the state at the cursor; test_report_state_names.
- [x] B1 limitations.md's "not yet" lines - each fixed with a test (the line removed / rewritten) or one line in TASKS
  Open specs. Fixed: notes drawn on the HTML report's plots (viewer.js `drawNotes`, test_report_state_names);
  `report --template` makes the template's written report (cli.py, test_batch_reports); a formula's *Bridge the gap*
  (analysis `bridge_gaps`, nan "bridge"); a stream's *Reply within* (`bytestream.reply_within`, `MessageStream.reply`);
  a side file of parameters (`runinfo.side_params`: `<name>.params.json`, `params.csv`); report templates and parts to a
  file (`/api/report/library/export|import`, ReportParts); layout templates carry the groups (`Template.groups`).
  Specs (TASKS Open specs): REV-S1 "Stretches together" in reports, REV-S2 a library of conditions.
- [x] B2 CAN: Vector BLF and ASAM MF4 through the optional `[can]` extra (python-can, asammdf; LGPL and heavy - in no
  package: `extras.ALWAYS_OPTIONAL`, SignalViewer.spec excludes, requirements-dev for the tests), an MF4 measurement
  file's channels, a damaged / cut file keeps what was read (`cutOff`), `needsCan` said in en / he; CAN FD lines in ASC
  (`_asc_fd`, no extra). Example `can_bus/vehicle_start.blf|.mf4` (`tools/make_can_bus.py --vector`); test_can_vector.
- [~] REV-S3 the names file - parts 1-3 done (3: `ignore` / `states` - left out of every pair finder and the chain, a
  state read in steps unless the session's *Read as* says otherwise; Checks ▸ *Mark a signal…*): `svcore/names.py`, every pair finder (server `setpoint_pairs` /
  `NAMES_OF`, page `desired.setpointPairs`), `/api/runs/{id}/names`, Checks ▸ What the names told, `--names`;
  open: sensor / truth roles, units, objects' *Advanced…* into the file.
- [x] C1 the first-user pass: every screen in en-light 1280 / he-dark 900 and the CLI's help - 15 findings; fixed the
  small ones (the work's name, plurals and the Hebrew count of 1, paths and values LTR in Hebrew, the .dbc alone, CLI
  check / help / wording, template names); the large ones are REV-S4 (TASKS Open specs). Log: C1.
- [x] REV-S4 small windows: (a) a map pane under 480 px keeps only its ⋯ button, the whole bar inside it (`MapBar` measures its pane); (b) the Sweeps charts (Desk, Decide page) keep their words at their own size - `sweeps/fitText.ts` sets `--sw-k` from the drawn width, the CSS multiplies the font sizes (capped 1.8); (c) under 1000 px the side panel and the Inspector take turns (`narrowFold.ts`, a toast once, the folded panel comes back). e2e test_small_windows (3), test_sweeps_charts, test_map_bar_small, test_globe3d.
- [x] C2 Undo / Redo on exported pages: the Sweeps report's parallel plot (filters, mode, colour, sets shown; buttons
  and Ctrl+Z / Ctrl+Y, `window.__svxPar`), as the decision page (`decision_view.js`). Checked every page that lets the
  reader do something: the report viewer (zoom, cursor, link, theme, sections), the live figures (zoom / move with
  double-click back, a legend entry clicked again), the map and 3D pages (pan, zoom, the relation's pair) change only
  the view - no edit to undo. test_exported_undo (en, he).
- [x] B6 report weight - what was written twice, written once (every value kept): the time column several signals
  share (`report.shared_times`, `xs` / `xr`, viewer.js `xOf`), a map tile that is the same picture under many keys
  (`mapimage._shared_pictures`, `pics`, map.html `pic`), a Sweeps table's column names (`every` by `cols` / `rows`,
  the page makes the runs back). Lecture 2.21 -> 1.69 MB, payload_transfer 1.49 -> 1.31, mission_assumptions
  1.38 -> 1.15; the deck has no repeats (10 different pictures). test_report_weight.
- [x] B5 an 800 px window fits: the top row's parts no longer overlap (the work's name and the search were drawn over
  File) and nothing scrolls sideways (836 px en / 809 he with a file open before) - `@media (max-width: 920px)` narrows
  the areas' switch, the menu buttons and shows Live by its icon; the playback row wraps. test_calm_screen (900, 800).
- [x] B4 spec only: REV-S3 (TASKS Open specs) - one names file + Checks ▸ What was found; waits for the owner.
- [x] B3 kind of vehicle (generic / aeroplane / multirotor / missile / ground vehicle) in Settings ▸ Events found by
  themselves: sets the attitude, alpha / beta, load factor, rate, speed groups and *stable aeroplane* at once
  (`svcore/thresholds.VEHICLES` = `autoSettings.VEHICLES`, a test keeps them equal); kept in the thresholds file
  (`"vehicle"`, optional: old files and settings = generic = today's behaviour), said in Checks and the chain's words.

## EV - Sweeps put in order + an envelope run from the app, round after round (owner, 2026-12-12)

The spec, its decisions and what exists: TASKS.md, Open specs, EV. Built in this order, each pushed to main; the
sessions hand over to each other by themselves (TASKS, EV, "Handing over").
- [x] EV0a the welcome screen: Continue / I have results (a file or a folder, recognised by itself) / Run from the
  app; File ▾ New study… opens it; NewStudy.tsx removed. Done 2026-12-12: `sweep.folder_kind` + GET
  `/api/sweep/folder-kind` (a file / runs / recordings / ask / none; a table file of at most 50 rows = a run's file),
  the picker's `folderToo` (*Choose this folder* beside Open), `fileMenu.openResults`; the sample table folded under
  the results column; *From a template ▾* comes with EV7. From File ▾ New study a table fills the study's definition
  (as the old New study did); from the bare welcome it opens as before.
- [x] EV0b the five steps for every path: a study with no data opens Columns, Goal, Next runs; empty states in Data
  and Results; recordings: Measures / Limits, no Next runs. Done 2026-12-12: the "planned table" is the study file
  itself, not a table of no rows (the backend's tables need rows) - new parts `data`, `goal`, `results` (flow.ts
  `PLAN_PARTS`, with `setup` = Columns); Columns shows Send runs (EV0c turns it into the columns grid), Goal the
  study's goal card (EV0d: the Goal step with no rows; until then the card is also in Next runs), Data / Results an
  empty state (`NoRuns`); step lines `flEnvelope` / `flNoRunsShort` / `flAfterRound` / `flGoalSet`.
- [x] EV0c Columns holds the definition: columns of a table not run yet, Paste a header line, the envelope and its
  count, linked parameters, conditions on the inputs (Send runs' parts 1-2 moved here). Done 2026-12-12:
  `components/sweeps/PlanColumns.tsx` (the grid: role radios, *To run* text, Count, + Column, *Paste a header line* ->
  POST `/api/sweeps/setup/from-header` = `sweep.columns.guess_from_names`; tiles; side Linked / Conditions);
  setup.ts `planColumns`, `setEnvelope` (keeps `search.params[p].text`), `setPlanRole`, `addColumns`, `linkGroups`,
  `setLink` (`search.params[p].link`), `badLinks`; schema + studyTypes (`text`, `link`; in Python still in the
  dataclass's `extra` - EV1 types them when the pool reads them).
  The start grid's count per parameter is no longer typed (round 1 = 4 values per parameter, a list's own count if
  shorter) until EV1's pick. Owner's correction (TASKS, EV): how to run (RunSettings.tsx, *Run settings* folded in
  RunPanel) and *Send round 1* (the Next round card's `.su-send-btn`) moved to Next runs now - SetupView.tsx removed;
  the study's name is in the Columns toolbar; the table's own Columns (RolesCenter) shows *To run (the envelope)*
  while the study file is open; a study's first results are shown at once even when sent from Next runs.
- [x] EV0d Goal before data: limits and Optimize with no rows; one goal for the study and its table. Built: PlanGoal
  (`components/sweeps/PlanGoal.tsx`, the goal table on the first study table's `constraints` / `objective`; helpers
  `planGoal`, `setPlanLimit`, `setPlanOther`, `setPlanObjective` in `sweeps/setup.ts`); LoopGoal removed - Next runs
  shows `GoalNeeded` (a pointer to Goal) while there is no goal. Vitest setup (+2), e2e test_sweeps_workspace (+1).
- [x] EV0e Next runs holds the running: the next round card, Run settings (Send runs' part 3), tabs Rounds / This
  round's runs / Map; SetupView.tsx removed.
  Built: NextStep - a study's side = GoalNeeded + RunPanel (NextRound with LoopSection and the table's Suggested runs
  folded - open while the study has no round of its own - then Run settings); middle = RoundsView (`NextTabs`: Rounds
  with the convergence chart, This round's runs from the launcher status, Map = `ProposeMain` or round 1). NextRunsView
  split into `useNext` / `ProposeSide` / `ProposeMain` (a table opened alone keeps the old layout). e2e test_study_loop (+tabs).
- [x] EV0f one table per system with a `round` column; Round filter in Data / Results; colour by round. Built:
  `launcher._collect` writes `round` and the system's one table (`launcher.whole_table` / `whole_path`:
  `next/collected_<table>.csv`, a file without `round` gets it from its `round_<k>` folder); `round` is never a role
  (study: ignore; area guess: id); `POST /api/sweeps/whole-table`, `tables_by_round` gives `whole`; the navigator lists
  tables (rounds counted, `showStudyTable`), RoundFilter (`round == k`, the table's row filter) in Data and Results,
  Colour by round in Data's plot; Next runs ▸ Rounds ▸ Open its runs = the table filtered. pytest test_launcher_mode
  (+1), Vitest plural (+1), e2e test_sweeps_workspace (navigator, Rounds -> filter).
- [x] EV0g one engine for the next sets (Suggested runs and the loop); the demo still converges. Built:
  `svcore/next_sets.py` (`propose`: the six kinds edge / best / disagree / gaps / missing / robust, `allocate`;
  `suggest` = a table's entry, `next_runs` = a study's: its ranking's rows as the sets, `Space` snapping, `best` also
  stepping past the last value tried, the parabola's minimum and the midpoints of the best, `edge` to the nearest
  failing sets once the sets are scattered; the study's words kept: refine = best, boundary = edge, gap = missing);
  `Grid(None, values)` and `Grid.line_neighbours` (the nearest value on a line - a table that is not a full grid
  finds its neighbours too); `svcore/sweeps_next.py` and analysis.py's `suggest` removed; `study next`,
  `/api/sweeps/next-runs`, `/api/sweep/suggest` unchanged. The demo proposes the same sets as before, round by
  round (1,728 runs to the optimum). pytest test_sweeps_next (+1), the Sweeps / study / launcher / demo tests.
- [x] EV1 the envelope as a pool: count, remaining, linked, continuous, pick all / first / spread / where;
  /api/sweeps/pool; `study pool`. Built: `svcore/run_pool.py` (`Pool`: mixed-radix index <-> set, a digit per
  parameter or linked group; `count` exact up to 5 M sets with conditions, else estimated on a Halton sample;
  `remaining` minus every set in the history; `pick` all / first / spread (Halton, deterministic) / where, 5 M sets
  checked at most; continuous ranges only spread); `loop.start_round` takes `start.pick` (the round's `pick` and
  `strategy: pool` kept in its history entry); `study.start_plan` keeps the demo's scenarios when `start` holds only a
  grid or a pick (the page's edit of a demo copy ran one scenario per table); `POST /api/sweeps/pool`; CLI `study pool`
  (+ the sweeps skill, launcher.md); schema `start.pick`, `history[k].pick / strategy`; UI `sweeps/pool.ts usePool`,
  Columns' tiles and counts from it, Next runs' *Round 1 takes* (`setPick`). pytest test_run_pool (9), Vitest setup
  (+1), e2e test_study_loop (+1: 111,132 shown, first 20 sent = 240 runs).
- [x] EV2 how a run starts: one at a time / N in parallel, time limit, retries, work folder, Stop now,
  {{results_file}} {{results_dir}} {{envelope}}, envelope.json, sweep_wrapper --envelope. Built: launcher.py -
  `run_settings` (`status.run_timeout_s`, `on_fail`, `workdir` as the study file's own keys), an external command in
  the local pool = a `Popen` per run from a ThreadPoolExecutor with a registry (`_PROCS`, `_STOPS`; `_attempts`:
  retries, work folder, then stop), the study CLI's jobs keep their process pool (pending futures cancelled on Stop
  now), the wrapper as a process too; `stop_now` + loop action `stop_now` (no error for a round stopped by hand);
  exit codes TIMED_OUT 124 / STOPPED 143 and `timed_out` / `stopped` in submit.json; `results_dir` / `results_file`
  from the results glob, `write_envelope`; sweep_wrapper `--envelope` (`--expand`, links); autoTemplate `out` =
  `{{results_file}}`, `out_dir`. UI: RunOptions in Run settings, *Stop now* / *Stop after this round*; schema.
  pytest test_launcher_run (7), Vitest setup (+1), e2e test_study_loop (+1).
- [x] EV3 the results folder (any names, many rows, emptied on request - asked) and matching (results_file, name,
  run_id column, inputs with a tolerance, unmatched rows kept). Built: launcher.py - `results_settings` (the study
  file's `results.dir / pattern / clean / match_tol`; no `dir`: the glob as before), `results_dir` / `results_file`
  per round (`{{round_dir}}`), `clean_preview` / `empty_results` (only the pattern's files; refused outside the
  study's folder, for the study's folder, one holding the study file or the round's own files), `submit(clean=)`,
  `_dir_results` (file -> name -> run_id column -> `_Inputs`: exact look-up, then numpy within the tolerance, the
  closest), `read_small_csvs(source=)`, `_collect` many rows per run, unmatched rows with `matched` = 0, the program's
  own run_id as `program_run_id`; status `unmatched`. Loop / route / CLI `clean` (`--clean / --no-clean`),
  `POST /api/sweeps/launcher/clean-preview`. UI: Run settings' *Where the runs write* (folder, files, Empty it: ask /
  always / never), the ask before a round (`sweeps/askClean.ts`, the next round's folder for the loop), *This round's runs* says unmatched rows; new studies write to
  `{{round_dir}}/results` and ask. pytest test_launcher_results (12), contract (+1), Vitest setup (+1), e2e
  test_study_loop (+1).
- [x] EV4 merge (the app / the wrapper's file / my program), round_report.json, the live runs table, Re-run failed,
  Merge again, `study merge`. Built: launcher.py - `merge_settings` (`launcher.merge {by, file, command}`; absent: the
  app), `merged_file`, `run_merge` (after the round's runs end, and on Merge again; no shell), `_sources` feeding EV3's
  matcher (`matched_mode`), a run's own log `logs/<run>.log` (submit.log keeps the markers and a failed run's tail),
  `_TIMES` -> submit.json `times`, status runs `live / code / seconds / log` and `report` (`round_report`, written as
  `round_report.json` when the round is finished), `status(collect=False)` read-only for polling, `merge`,
  `rerun_failed` (`submit(rerun=True)` keeps the others' codes and times; never empties the folder). The loop's
  "nothing came back" error says the report and the first run's log. Routes `launcher/merge`, `rerun-failed`, `log`,
  status `collect`; CLI `study merge [--round k] [--json]`. UI: *This round's runs* live (polled while running),
  the report line, Re-run failed, Merge again, a run's log inline; Run settings' *One table from* (the app / the
  wrapper's file / my program). pytest test_launcher_merge (5), Vitest setup (+1), e2e test_study_loop (+1).
- [x] EV5 the next round chosen by: the envelope's next part / near the best / genetic / my optimizer (ask / tell)
  / a new envelope by hand; stop conditions and which one stopped the loop. Built: loop.py - `next_settings`
  (`next.strategy / pick / external / stop`), `propose(s, strategy, manual)` (pool: `run_pool.pick` on later rounds,
  default first `next.batch`, spread for a continuous range; near: `next_sets.next_runs`, record `near`; external:
  `external_sets` - `optimizer_state.json` (`_state`: names, envelope, params, conditions, goal, runs with holds /
  score, tried, want) -> the command (no shell; {{state}} {{out}} {{round_dir}} {{n}}) -> CSV / JSON sets, `snap` to
  the envelope unless `snap: false`, conditions held, tried dropped; manual: `run_pool.of_study(s, texts=)`, record
  `envelope` + `pick`; genetic refused until EV6), `round_from_sets` (start_round uses it), `stop_reason`
  (max_rounds, max_runs, target, converge_rounds / converge_pct, hours; no `next.stop`: today's rule), `run_until`
  marks `stop` on the last point, progress `state` = it (+ `strategy`). Route loop `strategy` / `manual`. Examples
  `examples/run_envelope/my_optimizer.py` (plain Python), `optuna_optimizer.py` (Optuna the user's). UI: NextChoice
  in the loop card (*Chosen by* with a hint each, Take n first / spread, the optimizer's command and snap, *Stop when*
  folded), the envelope-by-hand dialogs on Next round, *Run until a stop condition*, new states. Schema: next.*,
  history `envelope`, reasons pool / manual / external / genetic. pytest test_loop_strategies (10), Vitest setup (+2),
  e2e test_study_loop (+1). Genetic: EV6 adds it to `propose` and to NextChoice's CHOICES.
- [x] EV6 the genetic algorithm on the envelope's grid (numpy only, seeded). Done 2026-12-13: `svcore/genetic.py`
  beside `next_sets.py` - genes = the pool's digits (a parameter or a linked group: value indices), parents = the
  ranking's rows (holding by rank, failing by the sum of `failed.by`, not run = far), elite each mutated, tournament
  of two + uniform crossover + mutation 1-2 steps; a child tried / bred / refused by `search.constraints` is bred
  again with more genes moved and, once the near values are used, farther; seeded by (`seed`, round). `loop.propose`
  dispatches `genetic` (reason `genetic`, the round's record `genetic` + `parents`); no ranked set yet = a spread
  pick; a continuous range is refused (give it a step). `next.genetic` {population, mutation, elite, seed} in the
  schema, `setNext({genetic})`, NextChoice's fields (`.lp-gen-*`). Tests: test_genetic.py (+7: the optimum of a
  known function on a 41x41 grid in 8 rounds, deterministic, conditions, ranking, linked + several systems,
  farther when the near are tried, continuous refused); e2e test_study_loop (a genetic round after the stop).
- [x] EV7 examples/run_envelope (the PID-vs-wind stand-in for the owner's exe, merge and optimizer examples) and
  study templates (From a template ▾, Save the study as a template). Done 2026-12-13: `pid_run.py` (a closed loop
  with a saturating motor and gusts, ~1 ms a run; `out_dir` -> `statistics_<n>.csv` by O_EXCL, `out` -> that file;
  `run(params)` for the wrapper), `merge_example.py`, `sweep_wrapper.py` (the demo's copy - a test keeps them equal;
  new `--sim file.py` runs it in process), `pid.svstudy.json` (an exe per run via `{{study_cli}} wrap`, genetic,
  stop 5 rounds; 12,832 sets / 38,496 runs; ~20 % hold), `pid_wrapper.svstudy.json` (`--envelope`, merge by the
  wrapper's file, my_optimizer through `study wrap`). No generator in `svcore/example_data`: these are small text
  files shipped as they are (like smart_sweep_demo) - the generators are for recordings. `study wrap` runs a script
  as `__main__` when its `main` is not `main(argv)` (`_takes_argv`). Example `runEnvelope` (18th; Many runs) with a
  `work` flag: /prepare copies it to `~/.signalviewer/examples_work` (it writes rounds beside the study; a file there
  is kept); its guide (demoGuide.ts `envelopeLoop`). Study templates: `svcore/study_templates.py` (the study minus
  history / workspace / view / demo, plus its `{{study_dir}}/x` files inside `template.files`), routes
  `/api/sweeps/study/templates[/save|/start|/delete]`, `save` takes `template` (writes the files beside, never over
  one); store `startFromTemplate`, `saveStudyTemplate`, `fromTemplate`; the welcome's *From a template ▾*, File ▾
  *Save the study as a template…* (only a study with a launcher). Tests: test_run_envelope_example.py (+12),
  test_backend examples list; e2e test_study_loop (+2: from a template, the example's guide), test_welcome_cards (18).
- [x] EV8 test_study_envelope.py (the whole flow), docs en + he, schema, CLI help; the whole e2e suite once. Done
  2026-12-13: e2e test_study_envelope.py - welcome ▸ Start from nothing ▸ the header line pasted, the envelope typed
  (`Kp`, `Ki` 1:0.01:5 linked, `Kd` 1:1:11, 18, three winds = 14,436 runs), Goal, Run settings (3 in parallel, the
  command), first 20, saved, the results folder emptied when asked, 60 statistics files merged and checked, the live
  table, genetic + stop after 3 rounds, reopened (the Rounds list, one table of 180 runs with `round`, coloured by
  round), the table opened alone; a needle (one run's phase margin 5000) drawn at the top of its axis. Found and fixed
  on the way: the system's one table open in Data stayed at round 1 (studyStore `followWholeTables` after each round);
  `study loop` ignored `next.strategy` (now `loop.propose`, `--strategy`). Docs: launcher.md / .he.md (genetic, the
  example, study templates, the CLI), examples/sweeps (+he), schema (`next.genetic`, `template`), the study CLI's help.
  The whole e2e suite: see the Log (before EV9).
- [x] EV9 version 1.52.0 prepared (sv-release: five files, CHANGELOG, README / docs review, validation page,
  pictures, ci); the owner tags. Done 2026-12-13: CHANGELOG 1.52.0 with highlights; README (en + he: the envelope
  run round after round), features (the five steps, the welcome, Columns' envelope, one table per system, Next runs),
  limitations (an envelope run from the app), command-line (`study`), launcher (Next runs), install (counts);
  the Sweeps pictures made again (14 23 25 26 30 39 41 45) and two new: 67 the welcome, 68 the envelope in Columns.

## AG - Signal Viewer for AI agents (owner, 2026-12-12; spec `docs/dev/SPEC_AGENTS.md`)

- [x] AG0 the spec: what exists, the decisions (one engine, four doors: Python, CLI, MCP, skills), the parts.
- [x] AG1 Python: `Recording.info()`, `find`, `stats`, `when`, `overview`, `plot`.
- [x] AG2 CLI: `info` (+unit, rate, kind, min, max, --match), `stats`, `when`, `overview`, `plot`, `--version`, JSON errors, `describe`.
- [x] AG3 `open` (the running app, or started with the files); `SignalViewer.exe cli ...`.
- [x] AG4 `mcp`: the stdio MCP server generated from the CLI's parser; plot as an image.
- [x] AG5 the users' skills (`backend/signalviewer/skills`), `skills` list / install, the plugin and marketplace files; drift tests.
- [x] AG6 docs: agents.md, command-line.md, README, CHANGELOG, CLAUDE.md.
- [x] AG7 checks, tick, push.
- [x] AG8 a map from the command line as in the app: the names file's objects in Python / CLI (Recording._detect applies
  it, as routes/objects.py), `rec.add_object`, `map --object / --names / --places / --title / --cursor`, `.kml`,
  `objects --names`, `plot --out .html`; the skill `signalviewer-map` (nine skills).
- [x] AG9 an exported page seen as its reader will: `signalviewer/browser.py` (the computer's Chrome / Edge / Chromium,
  headless, offline - no new dependency), `snapshot`, `--check` on map / plot / report (<name>.check.png, blank and
  script errors, exit 1), the MCP answers the picture; skills say: look before handing over.
- [x] AG10 `render` - a saved session's written report (or a tab as a page) made without a window, by the app's own
  page run headless on a private server (`SV_RENDER_JOB`, app/routes/render.py, frontend/src/render.ts: docBody /
  replayBody, the buttons' code); exit 1 when not whole; `--check`. tests/test_agent_render.py.
- [x] AG11 the agent finds its way (owner, 2026-12-13: "the agent must understand easily how to use the skills"):
  `guide [TOPIC]` (the skills as text; MCP tool, read only), the MCP server's prompts and resources (one per guide)
  and instructions that start with `guide`; the entry skill's first look in three commands.
- [x] AG12 `view` - what the user sees in the app now (signalviewer/appview.py: autosave.json + push.json; files, tabs,
  plots with the time shown, cursors, notes, ready `stats` lines); the show skill; fixed on the way: a name with
  its unit in brackets was read as a glob (explore.resolve).
- [x] AG13 the report as Markdown (`report ... --out x.md`, `--format md`): app/reportmd.py on reportdoc.resolve and
  reportparts.expand_all, the plots as pictures in `<name>_files/`; report skill. tests/test_report_md.py.

## SX - Sweeps explained and working (owner, 2026-12-13)

The spec: TASKS.md, Open specs, SX; the session prompt: `docs/dev/SX_SESSION_PROMPT.md`.
- [x] SX0 Audit first (no code change) - findings in TASKS.md's SX spec (2026-12-13)
- [x] SX1 Goal never cut - the 720 px cap on `.sw-plan-goal` (study.css) removed; tests/e2e/test_sweeps_reach.py: every control of every step reachable on the three paths, 1280x800, en + he (2026-12-13)
- [x] SX2 The space and the round, each in its own place - next.manual (the hand envelope, edited in Next runs; svcore/loop.py reads it), the space summary in Next runs, Columns' pointer, beyondSpace / widenSpace, readiness from the typed text, Round1Count (2026-12-13)
- [x] SX3 Design choices, nested to any depth (the "hyper-parameter") - svcore/sweep/options.py (recognise, answer_tree, per-branch conditions), svcore/branches.py (every engine per branch, the union, stop by hand / rule), run_pool counted per branch, envelope.json `branch`, placeholders: None = empty / null; OptionsEditor (table + study), OptionsTree, Next runs' Branches, a condition's *Applies in* (2026-12-13)
- [x] SX4 Changing values: formulas first, a cell correction last - row functions deg2rad / rad2deg / wrap180 / wrappi / hypot / pow, n-ary mean / sum / min / max (svcore/formula.py ROW_FUNCTIONS + svcore/sweep/derived.py `_MANY`); Table tools' *New column from a formula* (transforms, of several, sweeps/formulaPreset.ts) and the axis menu's entry; *Correct one cell* folded last. Later: a unit change (scale + unit label in one step) (2026-12-13)
- [x] SX5 How a set is judged, honestly - goal `judge` (worst | mean | median | p90 | best; svcore/sweep/evaluate.py judge_op, objectives, transfer grid -> Decide's stat), condition mode `share` + `pct`, the study's `aggregate` = the judge (sweeps_common: median / p90 / best too; schema), *Judge each set by* in Goal, *Other outputs shown per set as* by the sets table, one op for the other outputs (wireQuestion; old object form migrated in upgradeQuestion) (2026-12-13)
- [x] SX6 The best set lives in Results - BestSet.tsx: the card at the top of Results' middle (count, goal, parameters, margins, Open it / Run near it / Export its runs; none holds: what blocks, the way to Goal and Decide), GoalLine in the Goal step (count · best goal · Results →); removed from Results' side (2026-12-13)
- [x] SX7 Groups that do something - the active group highlighted in the parallel plot (SweepsArea highlight: the pinned set, else the active group's sets) and marked in the sets table (`tr.in-group`), its numbers beside All's (groups.ts groupStats / statColumns), Compare with the active group, Keep only / Exclude (store.narrow, the whole table), Export its runs; Save as group's tooltip without a brush; the first-time how-to with a picture (pref sv3.sweepGroupsHowTo). No question to the owner (SX0: groups are used) (2026-12-13)
- [x] SX8 Run from the app: a guided example for every case, working with its defaults (2026-12-13) - the cases catalogue (`svcore/study_cases.py`: the PID example with one choice changed, written fresh into `examples_work/cases/<id>`, from the shipped files; `POST /api/examples/sweep-case/<id>`; CLI `study example`), *Try it with an example* in Run from the app (a panel under the three columns) and the case checklist above the steps (`sweeps/cases.ts`, `CaseChecklist.tsx`); 14 cases: one at a time, parallel, a wrapper (`{{params_files}}`), one `envelope.json`, merged by a program, emptied first (asks), a failing run, pool / near / genetic / my optimizer / by hand each with its stop, the 2-level option tree run from the app (`controller_run.py`) and as a table with empty cells (recognised by itself in Columns now, no click); my optimizer's default = the example one run by the app; the loop's error beside its buttons; CLI `study loop` stops by `next.stop`; fixed: the sets' grid crashed on a text parameter with empty cells. The owner approved the direction (2026-12-13). The gallery card under the welcome's examples: session C (SX11)
- [x] SX9 Each button explains itself (2026-12-13) - *Try it ▸* (`TryIt`, CaseChecklist.tsx) beside every next-round engine (NextChoice) and run setting (run mode, wrapper, merge, emptying, on fail - RunSettings), opening the SX8 case; tooltips on the choices that had no hint; an unsaved study is asked about first; e2e test_sweep_cases
- [x] SX10 AI agents: everything of this round, also for agents - the study's commands in signalviewer-cli as `study-<name>` (study.add_commands; so MCP tools; `study` passes through; study-wrap / study-demo-sim not offered), `study-set` / `study-show` (signalviewer/study_agents.py: the app's setRun / setNext / setEnvelope fields on the file), `sweep` --goal --judge --condition (@ pct) --derive --where --role --options --group --export; skill signalviewer-sweeps (steps, Try it runs the built-in example to its stop), docs/agents.md, docs/command-line.md; tests/test_agent_sweeps.py (2026-12-13)
- [x] SX11 The welcome page - Welcome.tsx: a head line (title, formats, Open files), the main column the three ways into Sweeps (`.sweeps-path[data-path=continue|have|run]`, each its first step: the last studies / the picker / a study from nothing, Sweeps code fetched on the click) and the gallery by area (`.ex-filter[data-area]`: featured | all | flight | signals | messages | sweeps | reports; exampleTasks.ts EXAMPLE_AREAS / galleryIds + its Vitest), an example with no picture shipped shows its icon in the picture's place (`.ex-card.tile`); the side column the last work, Recent (files + sessions, five, `.recent-more`) and the get-to-know cards; under the main column below 1100 px. Media scenes 38 (with a recent list) and 69_welcome_gallery (All) (2026-12-13)
- [x] SX12 Release - 1.53.0 prepared 2026-12-14: the whole e2e suite (135 files; fixed forward: a recordings table said "per set" (SX5 / SX7 texts), the HTML report kept "and N more" folded, the welcome's recents sorted by time; test_welcome_cards / test_features each had one test that failed only under load and passed on its own and in a second whole-file run), the version in the five files + install.md, CHANGELOG 1.53.0 with highlights, README (en, he) and docs (launcher, features, gallery), validation page, pictures 38 39 67 68 69 70; `[ci]` on the last commit. The owner tags

## RV - persona reviews (2026-12-13; findings in `docs/dev/review_lecturer.md`, `review_student.md`)

- [x] RV-L-B3 a placeholder used twice is filled each time - `translate` (i18n/index.ts) replaces every `{k}`;
  i18n/placeholders.test.ts fills every key of both languages and checks no `{k}` is left.
- [x] RV-S-B1 Simulink Structure with time with several root outports loads every signal (student review B1, N7) - mat_loader: struct arrays walked element-wise as `var(k).field`, cell arrays as `var{k}` (scipy and v7.3 references), `_simulink_names` reads `signals(k).label`, a comma label over N columns split. Tests: backend test_mat_simulink (+5).
- [x] RV-L-B4 settling time / overshoot from the step - `svcore/summary.py` `step_start` (the level before the step,
  the step's start where the signal leaves it); test_summary.py checks it against `requirements.judge`.
- [x] RV-L-B2 a session finds its files beside it - routes/session.py: save adds each run's `relPath` (optional),
  load (`find_beside`) tries a missing path by relPath, then by name in the session's folder. test_session_beside.py.
- [x] RV-L-B1 the requirements table at class size - reportparts.requirements: above `REQ_RUN_COLUMNS` (4) runs a row per
  run, a column per requirement (value + unit + ✔ / ✖), *Met* n / m; option `failures`. test_report_parts.py.
- [x] RV-L-M4 `check` on a folder - cli.cmd_check reads its files by `summary.folder_files`; test_cli_api.py.
- [x] RV-S-M1 Step-response numbers in the Inspector (student review M1) - svcore/stepinfo.py over requirements.py's overshoot / rise / settle (read only): step moment given / a step-like command of the same file (`command_jump`) / detected; initial = median before the step (N1's idea); final = target or the window's last 5 %; POST /api/stepinfo; components/StepInfo.tsx under Limits (band 1/2/5/10 %, final value, step at, copy). Tests: backend test_stepinfo (4: hand numbers 37.2 % / 2.81 s / 0.33 s / 2.54 s at 5 %), e2e test_step_info.
- [x] RV-L-M1 a grade sheet - `check --grades OUT.csv --pattern` (cli.write_grades: a row per recording, name fields,
  value + verdict per requirement, met / of / score %, BOM); checks.verdict_columns adds `value: <name>` and
  `requirements met (count)`; params_from_name keeps a leading-zero value as text. test_cli_api.py, test_summary.py.
- [x] RV-L-M2 a reference file as the baseline - ComparePanel's *A reference file…* (judge.openReference), the runs'
  distance without tolerances (judge.runDistances, `.run-distance`), verdicts worst first. judge.test.ts; e2e
  test_judge_a_run.py::test_a_reference_file_not_open_is_the_baseline_and_runs_ranked.
- [x] RV-S-M3 Units on derived signals (student review M3) - svcore/derived_units.py `infer_unit` (op / formula AST walked by hand, never eval; only what follows for sure), store.add_derived(unit=): given / "auto" / "" none; followed for a server-made name; a caller's name without unit= kept exactly (templates, sessions refer to it), restored recipes untouched; /api/derived `unit`; Create panel *Unit* field (`res-unit`). Not done: the CSV loader's `_deg`-suffix guess (it would rename signals). Tests: backend test_derived_units (13), e2e test_student_review::test_made_signal_has_its_unit.
- [x] RV-S-C8 run.py on a busy port (student review C8) - `port_taken` probe before the server starts, `PortBusy` with the message, exit 2 on the console paths; the window's splash.failed shows it. Test: backend test_run_port.
- [x] RV-S-M2 Compare pairs by hand (student review M2) - compare_table `_pair_by_tolerances` (an entry's `as` moves the other files' signal into the baseline's row; `gain` / `offset` put it on the baseline's scale; row `paired`), `_time_vector` leaves tout / time out; svcore/tolerances.py documents gain / offset; components/ComparePairs.tsx (shown with a file as baseline). cli compare (app/checks.run_compare) reads `as` but not yet gain / offset - told to session A. Tests: backend test_compare_pairs, e2e test_student_review::test_compare_pairs_names_that_differ.
- [x] RV-L-3.3/3.4/3.5 static exports list the rest of *What to look at* (reportparts.summary on `p.final`), the
  reproduce command's files by name (reportReady.checkArgs), the report's file name (reportReady.fileBase).
  test_gnc_example.py, reportReady.test.ts.
- [x] RV-S-M5 Report plots for a lab report (student review M5, the cheap part, outside the requirement parts) - report.py `y_label` (one unit: names + [unit]; many: [unit]; none honest: no label) on time plots without a right axis, spec `yLabel` wins; report_office PDF / Word "Figure n. caption"; PlotView menu *Caption for the report…* -> actions.setPlotCaption (commit). Not done: the HTML report's own axis label. Tests: backend test_report_figures (2), e2e test_student_review::test_caption_for_the_report; report tests (-k report) green.
- [x] RV-S-M4 Picking signal names in a formula (student review M4) - FormulaInput `.fx-insert` select (optgroups by file, refFor's insert at the caret through the buttons' own insert). Test: e2e test_student_review::test_formula_picks_a_signal_and_reads_in_hebrew.
- [x] RV-S-C7 Hebrew LTR snippets (student review C7) - the function buttons were already LTR on main (`.fx-quick { direction: ltr }`, checked in a screenshot); the help text: backtick-marked code rendered as `<bdi dir="ltr" class="fx-code">` (FormulaInput `withCode`), fxHelp en + he marked. Test: e2e test_student_review (the Hebrew part).
- [x] RV-S-C6 Toasts pile up (student review C6) - Toasts.tsx: the shown messages but the newest get `.older` (one line, ellipsis, its text as the tooltip; hover / focus opens it); the cap of three stays. Test: e2e test_student_review::test_older_messages_fold; test_calm_screen, test_flat_line_solo, test_less_clutter, test_clear_follows green.
- [x] RV-S-C5 Open dialog's rename / delete on every file (student review C5) - index.css: `.fs-acts` shown on the picked row and on keyboard focus only, not on hover. Tests: e2e test_student_review::test_open_dialog_shows_delete_only_on_the_picked_file, test_file_browser_edit green.
- [x] RV-S-C4 The *Found in …: Actuators* wording (student review C4) - found.ts `effortWorthSaying` (a named actuator, or two or more outputs) for the Found line only (the template's matching unchanged); fndEffort en + he reworded. Not done: `cmd` / `pitch_deg` as a command / response pair (names give no pair; Checks' *Add a pair…* does it). Tests: Vitest found.effort.test.ts; e2e test_found, test_chain, test_maps_names_pairs green.

### RL - the reviews' later tasks (owner, 2026-12-14)
- [x] RL-J Hebrew docs (D-2, session J) - README's Hebrew section: *Where it fits*, the formats table, *Documentation*; `docs/reports.he.md` with the 8 sections of reports.md (`[[ ]]`, `{{ }}`, the ready parts in full with the byte-stream / differences / several-runs / demo subsections, the signature, outside tables and pictures, writing, LaTeX, when something cannot be filled); `docs/launcher.he.md` *A sweep wrapper on this PC* plus the English page's tables, genetic / stop details, the second picture, the cases, the re-run steps and the CLI. Words from GLOSSARY.he.md and the Hebrew i18n strings. Checks: `mkdocs build --strict`, test_hebrew_glossary.
- [x] RL-G1 Step numbers one definition (lecturer 3.1, 3.2; student N1; cli compare gain / offset, session G) - `requirements.start_value` (the median before the response leaves for good - 5 samples in a row; a clean signal: its first sample), used by overshoot / rise / settle's band_pct (stepinfo and autocheck pass their own start); settle's message says `counted from <t0> s`; autocheck's step finding has `band` / `at` (strings en + he; an old finding without band reads 5); a held-step command (`_held`: <= 5 % of samples change) gets tracking `ok`; `app/checks.run_compare` applies `gain` / `offset`. Tests: test_requirements (median start, settle message), test_autocheck_robust (step command), test_checks (compare gain / offset), test_report_final.
- [x] RL-G2 Several files on screen (lecturer 3.9, 3.13, 3.14, session G) - PlotView: `.chip-file` (the file's stem, at most 14 characters) when another chip of the plot shows the same signal from another file, the tag's title = the file; FoundBar: every file with finds, newest first, a `select.found-file` when more than one; RunsMatrix: `.mx-scrim` (the page behind at 85 % of --bg) and `.mx-example` (the first signal every file has, op max) before the first measure (mxExample / mxExampleHint en + he). Tests: e2e test_found::test_several_files_are_each_a_choice_in_the_line, test_runs_matrix (the example), test_workflows::test_each_file_has_a_colour_and_a_tag (chip-file).
- [x] RL-G3 Hebrew PDF (lecturer 3.6, session G) - `reportparts._req_say`: S["he"]["req_say"] (the English sentence's pattern -> the Hebrew one, numbers in LRI / PDI) used by `_req_msg` (the highlights, the captions); an unknown sentence stays as written. `rpFilesMany` he = `{n} ריצות ({first} … {last})` (the "מ-<file>" turned around); report_words and the auto_text fixture regenerated. Tests: test_report_final (req_say, the title).
- [x] RL-G4 The report's value form and language hint (student N5, review D-8, session G) - ReportScreen `ValueForm`: the signal box starts from `selected` / the first plotted signal (`refFor`), placeholder `rdValuePick`, an unknown name -> toast `rdValueUnknown`; ReportParts: `.rd-lang-hint` (`rpLangHint`) when `ws.report.lang` differs from the app's language. Strings en + he. Tests: e2e test_report_doc::test_add_to_report_from_a_plot_and_back (prefill, unknown name), test_report_parts::test_a_report_in_the_other_language_says_its_parts_follow_it.
- [x] RL-G5 The HTML report's value-axis label (student M5's rest, session G) - `report.plot_data(for_html)`: a time plot without `yLabel` gets `y_label(signals)`; `report_assets/viewer.js` draws `spec.yLabel` on the left axis when there is no right axis. Test: test_report_figures::test_the_html_page_has_the_same_value_axis_label.
- [x] RL-A Sweeps leftovers of the reviews (2026-12-14) - the open study file in the Sweeps autosave (`studyFile`, optional) and *Continue*; SweepsStatus names the study (its file's name); FlowNav reads the demo's rounds; `atEdge` (setup.ts) -> LoopAnswer's "widen it"; *Next round* outline once converged (loop and demo); folder-of-recordings step lines (measures, no limits yet); PlanColumns "values not typed yet"; `noRunsYet` skips /api/sweeps/common before round 1. Tests: setup.test (atEdge), e2e test_sweep_cases (reload)
- [x] RL-H-3.7 Missing files and a moved folder (lecturer 3.7) - files.ts applyState: `missingFileOne` / `missingFiles` ("of the work's files", no "last workspace"), `workOpened` unless resuming the last workspace; FileBrowser: the initial folder gone -> its nearest parent that is there, at last home (a typed path that fails stays in the box); fs.py's message names the folder. Tests: e2e test_rl_loading::test_open_dialog_starts_in_a_folder_that_is_there, test_features::test_E01_E02 (the toast's words).
- [x] RL-H-CSVU A CSV unit ending (student review re-test, F's leftover) - csv_loader `suffix_unit` (a fixed table of endings: deg, rad, m, deg_s, m_s, kmh, kPa, degC...; no single letters but m, no `ms`/`s`) sets `Signal.unit`; `describe` sends `unit`; `signalUnit` / DataPanel / `store._unit_of_signal` (made signals) use it after the name's brackets. The name and id stay as in the file. Tests: backend test_csv_suffix_unit, Vitest unitsSuffix.
- [x] RL-H-3.8 A lone letter before a number is an id (lecturer 3.8) - runinfo.name_numbers: a one-letter name before a number ("s01", "t 3") is not a parameter unless written "k=3". Test: test_run_params::test_a_lone_letter_before_a_number_is_an_id.
- [x] RL-H-N3 Copy as MATLAB code (student N3) - matlabCode.ts (a CSV: readtable "preserve", its columns, the span by `timeAxis.column`; another file: `table(py.signalviewer.load(...).to_dataframe(...))`; made signals in a comment), PlotView's Save / export menu. Tests: Vitest matlabCode, e2e test_rl_loading::test_copy_as_matlab_code.
- [x] RL-H-N6 Which file the strip describes (student N6) - OverviewStrip: with several files `ovSummaryFile` ("this file: {d} s"), the file select's title `ovFileWhich`. Test: e2e test_rl_loading::test_strip_says_its_length_is_one_files.
- [x] RL-H-N7 Simulink label "u,y" split - already done by session F (mat_loader, test_mat_simulink); checked, nothing to do.
- [x] RL-H-D6 messages.ts imported one way - files.ts imports `offerDecodings` / `remakeRecordings` statically (the Vite "dynamic import will not move module" warning for messages.ts gone).
- [x] RL-H-D7 One shortcut spelling - CommandPalette / Help / TopBar's Ctrl+K: "Ctrl+Shift+O" as the menus and tooltips. Tests: e2e test_rl_loading::test_one_shortcut_spelling, test_calm_screen ("Ctrl+,").
- [x] RL-H-D9 The trail row's ellipsis - TrailRow: the words in `.tl-trail-ghost-text` (ellipsis), tools.css. Test: e2e test_maps_names_pairs.
- [x] RL-I lab-wide install (lecturer M3) and a presenter view (lecturer section 4) - `app/prefs.py` `lab_dir()`:
  `SV_LAB_DIR`, else `lab/` beside the app (beside *Signal Viewer.bat*: `<pkg>/app/run.py` -> `<pkg>/lab`; beside
  run.py; beside the exe when frozen); its `templates/*.json` listed with the built-in ones (`/api/templates`
  `builtin`, `lab: true`, read-only; a user's template of the same id wins; `list_templates()` includes them for the
  CLI), its `settings.json` under the user's `ui_settings.json` (`ui_settings()`, the user's file alone written);
  `GET /api/lab` -> Settings ▸ *Lab folder*. Presenter: ui slice `presenter` (kept in settings.ts), `presenter.ts`
  (`shownScale`: text x1.35 over the text size via `--ui-scale`; time plots' lines x2, the dense fast path off),
  Settings ▸ Look and Ctrl+K. `docs/install.md` *For a lab*. Tests: backend test_lab_folder (7), e2e test_lab_presenter.

- [x] RL-G6 A lab sheet and per-student feedback (lecturer review 4, session G) - reportReady `labText` (ready id `lab`, offered with a file open: the question, *Your answer*, `[[requirements]]`, `[[tracking]]` with pairs, `[[overview | table]]`, a conclusion; rpReadyLab… en + he); docs/reports.md *A lab sheet* (save as my report / a template with the layout; `report --doc lab_sheet.md`); docs/command-line.md *Written feedback for each student* (checks.json in the submissions folder, `report --auto submissions --out feedback/ --format pdf`, checked on two generated submissions). `req_intro` he: "{runs}" alone (was "ריצה אחת ריצות"). Tests: Vitest reportReady (lab), e2e test_report_parts::test_a_lab_sheet_is_a_ready_report, test_report_final (intro); mkdocs --strict.
- [x] RL-L A homework example (student N2, session L) - `svcore/example_data/make_homework.py` (+ `tools/make_homework.py`, GENERATORS, scipy): `examples/homework/` step_sim.mat (t, u, y at 500 Hz; zeta 0.6, wn 5), step_measured.csv (100 Hz; zeta 0.45, 20 ms delay, gain 0.995, noise 0.003, seed 2), checks.json (overshoot 10 %, rise 0.4 s, settle 2 % in 1.5 s, sserror 0.02: the model passes all, the measurement fails overshoot 20.2 % and settling 1.73 s), homework.template(.he).json (Step response / Simulation / Measurement) and homework_report(.he).md (two PDF pages, `[[requirements | table]]`, values by `{file:y}`); EXAMPLE_SETS `homework` (layout, after servoStep), ExampleId, Welcome label / desc / icon, EXAMPLE_TASKS (model group) + EXAMPLE_AREAS (signals, reports); demoGuide `homework`: Show the step's numbers (selects the measured y, opens the Inspector and unfolds *Step response*), Compare, the report; strings en + he; docs/examples/homework(.he).md + nav + index. Tests: test_example_data::test_homework_example_tells_the_story_its_report_tells, test_backend examples list, test_example_reports_answer (14), exampleTasks.test, e2e test_welcome_cards (LAYOUTS, the homework flow, counts 19), test_features EXAMPLE_MENU, test_perf_budget.
- [x] RL-K Cleanup (2026-12-14) - unused i18n keys (the 7 provably unused), the two generators on --help; D-5 (exports) left as cosmetic, D-3 (measurement tools) kept

### RC - every leftover completed (owner, 2026-12-14: "complete all that is left; delete everything not in use")

- [x] RC1 Unused code removed (2026-12-14) - D-3: the five one-off measurement scripts (`tools/audit_screens.py`,
  `count_controls.py`, `measure_sweeps_plot.py`, `browser_benchmark.py`, `measure_summary_memory.py`) (the render counter
  `frontend/src/perf.ts` stays: e2e test_map_smooth reads `window.__svRenders` - removed and restored the same day); D-5: 77 values and 64 types
  exported but used only in their own file lose `export` (knip; `VEHICLES` stays exported - test_thresholds reads it;
  four types read through `import("…")` stay) and the dead code it showed (`BODY`, `orderedLines`, `tieredFilter`,
  `PartName`, `STEPS`, `outputs`, `fmtValue`); D-1: 65 i18n keys (en + he) with no reader, also not through a built
  key (`` `prefix_${k}` ``, `"x" + k`, `@key` in templates); backend: unused imports / variables (ruff F401 / F841,
  `ROW_CONSTANTS`, `EDITABLE`). Nothing a user sees changes.
- [x] RC2 The lab folder's other parts (RL-I's leftover, 2026-12-14) - `prefs.lab_sub(name)` / `LAB_FOLDERS`; `lab/study_templates`
  in `study_templates.listing(..., lab)` (kind `lab`, after the examples; delete refused - not the user's folder),
  `lab/structures` in `/api/messages/library` (source `lab`) and `/api/messages/decodings` (+ `lab: true`; `match`
  offers them too), `lab/examples` as the `lab` place in `/api/fs/places` (*Lab files*); `/api/lab` lists `folders`
  (Settings: "also: …"). Tests: test_lab_folder (+2). docs/install.md *For a lab*.
- [x] RC3 Presenter lines in every plot kind (RL-I's leftover, 2026-12-14) - `presenter.lineFactor` (a selector: x2 when on)
  in FFTChart, XYChart, StepChart, EnvelopeChart, XYZChart (the trace) and GeoChart (tracks, the trace's halo), in each
  chart's rebuild dependencies; walls, grids and marks unchanged. Vitest presenter.test.ts; e2e test_lab_presenter.
- [x] RC4 A profile's limit in Hebrew (lecturer 3.6's leftover, 2026-12-14) - a `rule` finding keeps its result (`req`:
  status, message, violations, first, worst, worstT); `reportparts_health.sentence` says it with `_req_msg` in a non-English
  report, `HealthRow.findingText` with `hRuleOutside(_one)` / `hRuleAbove` / `hRuleBelow` in the page's language; a finding
  without `req` (saved before) stays as written; the CLI's lines stay English. Tests: test_health_rule_lang,
  Vitest healthRule; e2e test_checks_view.
- [x] RC5 Automatic reports in other tools (2026-12-14) - research and 15 ranked proposals in `docs/dev/REPORTS_RESEARCH.md`
  (MATLAB / Simulink Test, NI DIAdem / TestStand, Vector, dSPACE, Simcenter, HEAD, Altair, Quarto / papermill, Allure,
  Grafana, PX4 Flight Review); the build waits for the owner (TASKS.md *Open specs* RX).

## TM - one test method for every report (owner, 2026-12-14; spec `docs/dev/SPEC_TEST_METHOD.md`, section ★ agreed by five reviewers)

- [x] TM0 Cleanup: one builder for the ready reports (2026-12-14) - `app/autoreport.py ready_list` / `ready_text` build every
  ready report (auto, compare, runs, chain, lab, sweeps, combined); the page asks `/api/report/ready` (`reportReady.readyReports`,
  async - ReportParts, ReportScreen's Sweeps start, `openAutoReport`), the CLI's `report --auto` calls the same (`auto_text`).
  Deleted: the page's builders (`readyText`, `labText`, `chainText`, `templateText`, `checkArgs`), the ready reports
  Verification, Full flight / test, Control review, Navigation review, Link review and their 15 strings (en + he); the
  shared fixture `tests/data/auto_text.json`. The automatic report gains *How to reproduce* with a checks file (what
  Verification had). `tools/report_words.py` copies every ready report's words (+ the chain's stages). Old saved reports
  open (their text is theirs; the old prompts still drop). Tests: test_autoreport (+6, the page's ready-report tests
  moved here), Vitest reportReady (library parts only).
- [x] TM1 The verdict model (2026-12-14) - `svcore/verdicts.py`: `row` (criterion, measured, unit, limit, margin, at,
  window, rule, verdict, basis, source, normative, partial, reason, severity), `summary` (THE count: normative rows by
  verdict, partial, waived, observations apart; `findings_only` without a declared criterion), `from_requirements`
  (checks.json results; `waived` in a check), `from_health` (the automatic check = observations; a user profile's rule =
  normative), `fmt` / `fmt_row` (A9: noise under a row's resolution reads 0), `configuration` (inputs / checks by
  short SHA-256, app version, one config hash), `results_doc` / `dumps` (deterministic). `app/verdict_rows.py`:
  rows of open runs, `write_beside`. `<report>.results.json` beside every CLI report (`autoreport.make`, with the
  reproduce command) and every written report made in the app (jobs `report`). The statistics table and the tracking
  table use `fmt_row`. Tests: test_verdicts (7, incl. byte-identical results and the homework reference report).
- [x] TM2 Events, validity masks, self-pair / stuck plausibility - app/validity.py (active_window: airborne from the altitude, else armed from a state signal; clip), chain.check(window), self-copies give "none", an actuator without feedback "none", overview skips a stuck flag at rest at 0; Part.hl(t, run) and ranked_highlights folds findings within 2 s (at most 20 s) of one run into one event. tests/test_events_masks.py
- [x] TM3 The skeleton - app/reportparts_verdicts.py: [[bottomline]] (badge, counts, identity + configuration hash, Automatic - not reviewed, how checked + window, failed criteria with margins, top 3 events incl. the automatic check's observations, at a glance, Reviewed by / Disposition), [[verdicts]] (| all), [[coverage]], [[quality]] (gate on svcore/quality.run_quality; doubt turns Pass inconclusive, also in results.json), [[method]]; the automatic report on it (statistics in the appendix); highlights carry their part; page library + en/he. tests/test_report_skeleton.py
- [x] TM4 Profiles as data, one per object kind (owner, 2026-12-14) - svcore/profiles.py (KINDS = the map's OBJECT_KINDS + generic; roles matched by name, units converted by the check; guess; user files with base + limits), app/verdict_rows.py pick_profile / profile_rows (chosen: basis profile; guessed: observations; flying kinds in the airborne window), [[profile KIND]] part (a document-wide choice), --profile on report, the library's Profile category, a map object's non-default kind chooses it; a pass carries its closest approach (svcore/limits.py). tests/test_profiles.py. The control-step / sim profile goes with TM6.
- [x] TM5 Regression - svcore/verdicts.regression (requirement by name, profile check by signal, by run too when both sides have several; new_fail / fixed / still_fail / changed (margin > 10 % of the limit, or the limit) / new / gone), [[regression FILE]] + the opening's line, report --against, results.json `against`. tests/test_regression.py
- [x] TM6 Sim vs test - app/reportparts_fidelity.py [[fidelity]] (run_compare on the open runs, alignOn / | align, NRMSE, max |Δ|, lag (svcore/fidelity.py, parabolic), r, overlays of the worst two, Theil U folded), its rows in the verdict model only against a tolerances file beside the runs; the automatic report adds it for two files with one. tests/test_fidelity.py
- [x] TM7 Campaign and Comparison delta-first - svcore/verdicts.py campaign / comparison (per run `summary`; per check pass rate, worst run by margin, intermittent; Cpk one-sided from margins with >= 30 judged runs; fidelity rows are a pair's, left out), app/reportparts_campaign.py [[campaign]] / [[campaign cpk]] / [[comparison]] (base NAME), the opening's line across runs and criterion × run counts labelled (A1); ready_text compare / runs / auto (2 files: comparison, 3+: campaign, Cpk in the appendix); the sim_vs_flight template has [[fidelity]] before [[differences]]. tests/test_campaign.py
- [x] TM8 Checks panel / CLI on the same vocabulary; docs; the whole e2e suite - ChecksView's verdict (✔ PASS / ✖ FAIL of the declared criteria: limits, checks file, the user's profile rules; – not evaluated; observations apart, never red), the strip's chip and the rail's mark count the same; app/checks.py run_checks: `waived` (listed, not judged; JUnit skipped); cli check: PASS / FAIL / NOT EVALUATED / WAIVED / OBSERVATION, the verdict first on the last line, --json count.verdict; `--auto` findings are observations unless --strict. Docs: reports(.he), command-line, limitations, features, sim-vs-flight; skills check / report. tests/test_checks.py (TM8)

## SR - Run from the app: the owner's findings on the PID example (owner, 2026-12-14)

- [x] SR1 A save dialog's suggested name is a valid file name (2026-12-14) - `frontend/src/fileName.ts safeFileName` in the
  file dialog (FileBrowser): a study started from the PID template offered "PID in wind: an exe per run.svstudy.json" (":"
  refused by Windows); `<>:"/\|?*`, control characters and trailing dots / spaces go. Vitest fileName.
- [x] SR2 Start over (2026-12-14) - Reset asks: *Start over from round 1* (`loop.start_over`, action `start_over`: the history and
  the progress file forgotten, `next/round_*` and the whole tables moved into `next/old_<date-time>/`, kept, not read) or only
  forget the progress (as before). The run-envelope tour's steps are done by rounds already run (no "Send round 1" over a study
  four rounds in). test_loop start_over.
- [x] SR3 A click on a group is what Results show (2026-12-14) - GroupsPanel sets the table's Show ▾ (All / Holds / Fail / the
  user's groups); the active group is drawn thick only when it is not what is shown (Fail drawn over a plot of the holding sets
  looked like every line marked).
- [x] SR4 The suggested sets run as the next round (2026-12-14) - *Run these N as the next round* in the suggestions' list of a
  study run from the app: `manual: {sets}` (`loop._given_sets`, a table's own names mapped), Rounds says "the sets chosen
  (suggested)". test_loop exactly-the-sets.
- [x] SR5 The goal changed between rounds (2026-12-14) - limits alone are a goal (`answer_table`: every set that holds scores the
  same; `hasGoal`); each progress point keeps the goal it was judged by (`loop.goal_of`); converged / the stop rules compare only
  points of the last goal (`same_goal`), Rounds says "another goal" instead of a change. test_sweeps_common, test_loop.
- [x] SR6 Each way to run keeps its command (2026-12-14) - `launcher.commands` {pc, wrapper, farm} (optional, schema): to the
  wrapper and back restores this PC's command. Vitest setup.
- [x] SR7 What the program is told (2026-12-14) - Run settings say how the program learns the results folder ({{results_dir}} /
  {{results_file}} in its command or parameters file) and warn when nothing tells it; the time limit's tip says it is the app's
  watchdog (the process is ended), not a parameter of the program.
- [x] SR8 The start grid and *near the best* inside an envelope typed as text (2026-12-14) - `next_sets._typed`: Space read only
  min / max / values, so a typed envelope ("1, 2", "1:0.01:5") gave a start grid over 0..1. test_loop typed.
- [x] SR9 Suggested runs in a study use the study's envelope (owner, 2026-12-15): on a table of 20 sets spread over a
  large envelope edge / near the best found 0 and the gaps came off the envelope (Kp 1.53 of "1, 2"). `/api/sweep/suggest`
  takes `study_path`; a table that is one of the study's (its whole table or a file) gets the study's `Space` through
  its renames (next_sets.suggest(study=...)): snapped, inside, the scattered-set edge and near-the-best. test_loop.
- [x] SR10 The best run in one clear place (owner, 2026-12-14): a card (BestRun.tsx) at the top of Next and on Results
  before a table is open - the best set that holds every condition, score, round, how many hold, *See it in Results*
  (opens the merged table, pins the set; 32-bit answer values matched to six digits); none holds: the closest and why.
  e2e test_sweep_cases (one_at_a_time).
- [x] SR11 A round that comes back is shown in Results (owner, 2026-12-15: "shouldn't Results open by itself?"): round 1
  of a study with a goal opens on Results; a later round: a notice with *Show in Results* (studyStore.laterResultsIn) -
  shown by itself only on the study's own Next / Results page once the run stops and no step was clicked meanwhile (on
  the table's Next runs the next round is set up at once: test_study_loop narrows a range there). One table only. The
  case checklist's "Results seen" counts per run of the case (opened again: unseen). e2e test_sweep_cases.

## GN - every stage of the chain checked in full (owner, 2026-12-15; spec in TASKS.md Open specs)

- [x] GN0 (2026-12-15) Audit first (no code change): the automatic report on the four examples; a table per checklist row (where, what it reported, missing / partial); is SITL's `SIM` taken as the truth.
- [x] GN1 (2026-12-15) Path against waypoints - `svcore/chain_path.py` (mission list from bursts + seq / cmd siblings via `chain_names.json` mission_item, `fly_order`, `altitude_frame`, `orbit` / `fit_circle` (a loiter's centre vs a turn through its point), `sanity`), `chain.path_check` / `path_element`, the per-waypoint table in `[[chain guidance]]`, thresholds `wpAltErr`, `orbitErr`; tests `test_chain_path.py`.
- [x] GN2 (2026-12-15) Navigation in full - `svcore/chain_nav.py` (stats with drift, lla / axis errors, spread, active lane, resets, sensor_fit, specific_force, mag_heading, innovations); `chain.check_navigation` (any frame placed on Earth through objcompare.position, velocity / attitude judged, resets, the solutions' spread and the lane flown on, `innovations_check` by chain_names.json nav_health), `imu_against_truth` / `mag_against_truth` / scale factors / `unit_factor` in the sensors; tables in `[[chain navigation]]` / `[[chain sensors]]`; thresholds navVelErr, navAttErr, navJump, innovShare, biasGyro, biasAcc, scaleErr; tests `test_chain_nav.py`.
- [x] GN3 (2026-12-15) Guidance per mode and its command chain - `svcore/chain_guid.py` (segments, chain order, settle, chatter, at_limit - a clip, not a held setpoint or a crest, accel_achieved with its delay, target_geometry); `chain.guidance_modes` (mode × loops from rp.poor_tracking's per-mode judgement, changes, the acceleration loop per segment on the body or path axis found from the data), `command_limit`, `moving_target`; tables in `[[chain guidance]]`; threshold accErr; tests `test_chain_guid.py`.
- [x] GN4 (2026-12-15) Control per mode - `svcore/chain_ctrl.py` (control_mode from the loops in control and the moving actuators, pid_terms: shares, at a stop, wind-up stretches, integrator_resets at mode changes, coupling of two changes with its lag); `chain.pid_groups` (chain_names `pid_terms`), `chain.control_modes` (the control-modes element and table per guidance mode, one element per PID group, throttle ↔ pitch); words en/he, PID table in `[[chain control]]`, method words; no new threshold (wind-up is a doubt); tests `test_chain_ctrl.py`.
- [x] GN5 (2026-12-15) The mixer's round trip - `svcore/chain_mix.py` (model_mixer: the model file's `mixer.<output>.<axis>` matrix or `mixer.<motor>.x / y / spin` geometry → pseudo-inverse; round_trip: rank, condition, leakage, lost axes; match: output mapping by permutation, axis signs, swaps; given_up under saturation; effect_sign from the body rates' derivative); `chain.mixer_round_trip`, `body_rates`; elements round trip / against the model / signs / under saturation with words en/he and a mapping table in `[[chain mixer]]`; threshold mixLeak; tests `test_chain_mix.py`.
- [x] GN6 (2026-12-15) Units, frames and wrapping across the chain - `svcore/chain_units.py` (compare: time base, wrapping ±180 / 0-360, the delay, the fit b = k·a + c → a unit's factor (57.3, 100, 3.6, ft, kn, g, 1000), a reversed sense, a height's origin; swapped n / e; findings); `chain.units_across` (each quantity in chain_names `same_quantity` against the first stage that has it, each loop's command against its measured value; names that both declare units are only a conversion; one element per mismatch naming both signals in the later stage, one sound element per stage); words en/he; the method's principle; tests `test_chain_units.py`.
- [x] GN7 (2026-12-15) Frequency sweeps - `svcore/chain_freq.py` (find_chirps by zero crossings; frf: Welch H1, coherence; bandwidth -3 dB, delay from the phase's slope, resonances (peaking or a mode), margins from L = T / (1 - T) when unity, repeat, closed_by_coherence, plan_vs_done); `chain.sweeps` (ArduPilot SIDD / SIDS from chain_names `sweep`, a chirp in a loop's command, a chirp in a mixer input with the loop above it closed or open by coherence); judged before the loops - a loop's tracking is judged outside its sweep; `[[chain response]]` (a table of the response, margins), words en/he, library entry; thresholds cohMin, gmMin, pmMin, resDb, repDb; tests `test_chain_freq.py`.
- [x] GN8 (2026-12-15) The example has something for every check - `make_automations_example.build(gn8=True)` (its own random stream; the other examples' bytes unchanged): a second navigation solution `ekf.*` (a 9 m reset at 120 s, its roll in radians - the planted unit mix-up), a frequency sweep in `ctrl.p_cmd` 82-98 s (0.2-2 Hz, a second-order rate response), the command chain per mode (MANUAL: no acceleration / attitude / rate command; ATT_HOLD 132-140 s: attitude without acceleration), the model file's mixer (matrix); the written report (en, he) says each; `test_gnc_example`, `test_chain`, e2e `test_chain` updated (7 off). The turn already flies circles; no SITL-like recording was needed (the System ID path is tested on its own in `test_chain_freq`).
- [x] GN8b (2026-12-15) The end-to-end chain judged by the platform's profile (owner: the map's icons) - `profiles.chain_limits`, `profiles.mixer_fits`, `run_chain(profile=)` from the document's `[[profile X]]` / `/api/chain` `profile`; a chosen profile only (a guess suggests); words en/he; tests `test_chain_profile.py`, `test_profiles.py`.
- [x] GN9 (2026-12-15) A real log stays honest - copter_flight.bin against GN0: only sound rows added; "→ surfaces" now "→ actuators"; the 6-DOF's record words say a flight log has no truth (record a simulation, e.g. ArduPilot SITL's SIM / SIM2).
- [x] GN10 (2026-12-15) Release 1.55.0 prepared (sv-release; the owner tags): version, CHANGELOG, README / docs review, validation page, the whole e2e suite, quick_check.

## AF - after 1.55: the leftovers of GN and the open specs (owner, 2026-12-15: "handle everything for another version")

- [x] AF1 (2026-12-15) One document finds the chain once - `reportparts_chain.doc_chain` (memo for one expand_all): the ready End-to-end preview 15 s -> 3.7 s in-process (~40 s -> a few s in the app); test `test_one_document_runs_the_chain_once`.
- [x] AF2 (2026-12-15) The End-to-end panel judges by the map icon's kind - `frontend/src/mapProfile.ts` (mapProfile moved from reportReady, mapKinds), `api.chain(..., profile)`; tests test_chain_profile (route), Vitest reportReady, e2e test_chain (the request carries the kind).
- [x] AF3 (2026-12-15) BR1 - Word's header as the PDF's: logo + organisation, the title (centre tab), *Page N* (a PAGE field, right tab; a bidi paragraph in Hebrew), signed or not; the signature line stays in the footer. Tests test_report_brand; looked at in LibreOffice (en, he).
- [x] AF4 (2026-12-15) INS1 - the IMU integrated alone against each navigation solution: `chain.imu_alone` (svcore/ins.py aid none from the solution's position / velocity at the IMU's start, turned by its attitude), `chain_nav.drift` (at 10 / 30 / 60 / 120 s, time within navErr, the equivalent accelerometer bias ½·b·t²); an element per solution in the navigation stage (an observation; doubtful above biasAcc - the attitude or axes off); `[[chain imu]]`, its library entry; tests `test_chain_insalone.py` (known answer, needle, clean, wrong attitude, the example, the part).
- [x] AF5 (2026-12-15) The TM reviewers' notes, part 1 - a symmetric limit is one limit (verdicts._req_numbers), results.json to 6 significant digits (verdicts._sig), the tracking words with their unit (autocheck `u`, the chain's `follows`); test_tm_notes.
- [x] AF6 Release 1.56.0 prepared (sv-release; the owner tags). Done 2026-12-15: the whole e2e suite and quick_check green.

## SK - Sweeps: a new limit does not work out the whole table again (owner, 2026-12-15: "it computes on the whole table every time I set a limit in Goal")

- [x] SK1 (2026-12-15) What does not depend on the goal or its limits is kept with the prepared table (`Prepared.aggs`, `by_set`, `grid`): each output's value per set, the condition's worst case, the "flat" spread - grouped once, numpy instead of a pandas groupby per column (`evaluate._set_values`, the same numbers as `set_aggregate`); `grid.stability` on arrays (`Grid.steps`, neighbours found once, by bisection on the grid's numbered places) instead of a loop over the sets; the last 8 answers kept per table (`routes/sweep._answer`) and shared by evaluate, the map, the charts, clusters, exports, the goals side by side. 2 M runs × 34 outputs, 10 000 sets: a new limit 2.9 s -> 0.07 s (the first answer 2.9 -> 1.8 s); 100 000 sets: 10 s -> 0.15 s. Numbers still on every run (CLAUDE.md). Test `test_sweep_kept.py` (the old aggregates and stability as references; no aggregate again on a new limit; views share the answer).
- [x] SK2 (2026-12-15) A newer question stops the one before (owner: "stop the old computations when a limit changes"): `load_common.check_cancelled` between the parts of `prepare` / `answer` (after each output, each condition, before the grid) and before the runs to draw; on the page `heavy(..., lane)` - the answer and the runs to draw each a lane per table, a newer call cancels the lane's job (tickets keep the calls' order: a job that starts after a newer call is itself stopped). The summary has no lane (its answer has no order check). Tests `test_sweep_kept.py` (stopped between the parts, what was done kept; a job cancelled), Vitest `lanes.test.ts`.
- [x] SK3 (2026-12-15) Release 1.56.1 prepared (sv-release; the owner tags).

## RG - several files that are one recording; reports a reader can follow (owner, 2026-12-16; spec in TASKS.md Open specs)

- [x] RG1 (2026-12-16) The recording group in the backend - `svcore/recgroup.py` (LinkedSignal: values, clock, offsets, labels, unit read from the member's current Run - no copy, a reload followed; `link_run` with a name in two files given its part `nav.lat`; `part_labels`, `refresh`), `Store.set_groups` (idempotent: Undo / Redo / restore), `groups_of`, `collapse_groups` (reportparts_base._runs: a report reads the group, never its files too), group version = its files' versions, closing a file closes its group, `Run.beside` (model / checks / site / thresholds beside the first file); `PUT /api/groups`, RunInfo `format: group`, `group: {members, labels}`; test `test_recgroup.py`.
- [x] RG2 (2026-12-16) Detection - `recgroup.suggest` (same folder, overlapping spans >= 80 %, at most 30 % names shared, a common name stem or chain stages that complete each other; a component with two files alike split by scenario words; different flights = whole recordings with >= 70 % of their names alike), `Store.group_suggestions` (a joined file not offered again), `GET /api/groups/suggest`; tests in `test_recgroup.py`.
- [x] RG3 (2026-12-16) The UI - `frontend/src/recGroups.ts` (ws.recordingGroups through commit; `watchGroups` sends the whole list on every change - Undo / Redo; `offerGroups` after files open: a toast with Join / Choose…, never joined by itself), `JoinDialog.tsx` (the suggested files ticked, a name), the file menu's *Join into one recording…* / *Split into its files*, a group's rename in the workspace, badges (*N files*, *in X*), the session (runs of format group not saved; made again in applyState before the plots are kept); strings en + he (files area); Vitest `recGroups.test.ts`. e2e with RG4's example.
- [x] RG4 (2026-12-16) The example `examples/gnc_split/` (`make_gnc_split.py`: the end-to-end flight - nominal, gusty (variant 0.6), faults - cut into 6dof / sensors / nav / guidance / control, the sensors, navigation and guidance at half the rate, a model file per scenario), `gncSplit` in Help ▸ Examples (open "files": the offer joins each scenario); the command line's `report --group auto|none` (auto: `group_suggestions` joined, a folder as --out gets one report per joined recording - `_report_units`); the users' report skill and docs/command-line.md; tests in `test_recgroup.py`, test_backend's example list.
- [x] RG5 (2026-12-16) The ready report *Flight end to end* (`autoreport._chain_text`, the ready id `chain` kept): under the title what the recording is (`scan.files[].span / members`: its files, its span - `_flight_line`); the owner's order: the trajectory (### the track, ### the states), the 6-DOF (### model data), sensors, navigation, guidance, control, actuators, mixer, mission, the final table, how it was checked; `[[findings]]` only in the app. Folding was there (RP2); a folded section's gist is now its own sentence - the thresholds / profile line said once per document after the first stage (`_said_once`), a plot's title skipped (`reportdoc._fold`). Tests: test_autoreport, test_chain_profile, test_report_doc.
- [x] RG6 (2026-12-16) `[[trajectory | 3d]]` (`reportparts._scene3d`): every lla object of the recording (truth, each navigation solution, the receiver as points; at most 5; colours by class; roll / pitch / yaw where found; the kind from the names' profile) in one `p.map(three_d=True)` - the live scene3d page in HTML, `scene3d.render`'s picture in PDF / Word; the first state signal's changes as point places on the reference's track (`name · t s`, at most 40). In *Flight end to end* under ### The track; the library's Scenario category offers it. Test `test_report_flight.py`.
- [x] RG7 (2026-12-16) `app/reportparts_vectors.py`, drawn by `[[chain sensors]]` / `[[chain navigation]]` (not with `| table`): the sensors against the first navigation solution (else the truth) - acc against `chain_nav.specific_force` of its velocity + attitude, gyros against `body_rates` (Euler rates -> p, q, r) in the gyro's unit (`in_unit_of`: by its unit's name, else by size), the GPS north / east / height, the single sensors one row; a grid item (`grid.cols` 3, RP5's `_grid_html`; paper two a row). Each solution against the truth: position N / E / height, velocity N / E / D, attitude (the heading wrapped), each 3 x 2 - value with the truth | error with ±navErr / navVelErr / navAttErr dotted. Headings one level under the part (fold). Test `test_report_flight.py`.
- [x] RG8 (2026-12-16) `autoreport._chain_text` with several flights (`choice.flights`, else every recording with the chain; the baseline first): `## <flight>` with `[[chain strip | of F]]` and its stages as `### Stage · F` (anchors unique; the strip's links per flight - `stage_at` keyed by `_of`), then `## Comparison of the scenarios`: `[[chain scenarios | of A, of B]]` (`app/reportparts_scenarios.py`: the parameters files' differing values; each stage's status per flight; `_measures` farthest apart first, the top 3 as highlights), `[[trajectory | map, of ...]]` (the map only), `[[differences | base A, of ...]]`; two flights also `[[chain fidelity]]` / `[[chain identify]]`. `| of NAME` for any part (`_one`; in the order written; a name not open: a red line). The library's *Flights in Flight end to end* ticks (ReportParts.tsx, en + he). Tests `test_report_flight.py`, test_autoreport.
- [x] RG9 (2026-12-16) `[[messages]]` opens with `totals` (per stream and *all*: messages, types, bytes, bytes in no message = bytes - inFrames, checksum errors, gaps, the longest, messages / s); after its plots three histograms (`mode: hist`, % of the count, every value): the interval per type (one per type, two a row - a 20 ms type and a 20 s one share no axis; types with > 10 messages), the request -> answer time (`links`' pairs), a message's duration on the line (`messages.end` from `bytestream.decode`, now kept). The rate over time, gaps, checksum errors and anomalies were there (MSG1, CH4). Test `test_report_messages.py`.
- [x] RG10 (2026-12-16) `reportparts_sweep._table` by the question's shape: the verdict in words; `plain` - the best N (`| top N`, default 5; none holds: the nearest misses) with each condition's margin `+x (+y %)` of its limit; `pareto` (objectives >= 2: `#pareto` that hold, every objective's value, `#knee` ★); `options_best` (`options.answer_tree` per leaf: best set, goal, worst normalised margin, price; the best leaf ★); working assumptions -> the Across part under *If another assumption is chosen*; then *The details* (counts, the question / process sections, figures, the long best table, provenance) one level down - folded. `| table`: the counts and the long table, no figures. Test `test_report_sweep_part.py`.
- [x] RG11 (2026-12-16) `heavy(..., lane="report")` (`app/common.py LANES`: plots 2-4, report 1) for the preview, the scan, the LaTeX build / preview, the Confluence page; the old panel's preview too. `tools/report_speed.py` (each part timed, the document; `--responsive`: /api/data while the three-flight report is made). Numbers in `docs/dev/REPORTS.md` *Speed*. Test `test_concurrency.py::test_a_report_never_holds_a_plots_slot`.
- [x] RG12 (2026-12-16) Release 1.57.0 prepared (the owner tags): quick_check; e2e `tests/e2e/test_join_recordings.py` (the offer, Join as one Undo, Undo / Redo, the autosave restores them; Flight end to end with two of three flights ticked) - it found two bugs fixed forward (`recGroups.joinAll`; `readyReports` sent neither the flights nor the map's profile); the whole e2e suite (Log); the gncSplit demo line, card picture and page; a perfect clock's histogram (`plotgrid.histograms`).

## UP - the app finds a newer version and updates itself (owner, 2026-12-16; spec `docs/dev/RUN_UP_MR.md` part B)
- [x] UP1 (2026-12-16, W1) `backend/app/updates.py` - install kind, version from a file name, version compare, the folder scan with the "complete" test, `latest.json`, both sources with order, timeouts and gating.
- [x] UP2 (2026-12-16, W1) `app/routes/updates.py` (tests: `test_updates.py`, `test_updates_routes.py`, `fake_updates.py`; 67) - state, check, fetch with progress (copy or download), apply.
- [x] UP3 (2026-12-16, W3; `updates.ts`, `UpdatesAskDialog`, `UpdatesSection`; the other e2e never see the question: a source checkout is kind `source` = noUpdates) The first-start question and Settings ▸ Updates (+ Help / Ctrl+K *Check for updates*).
- [x] UP3b (2026-12-16, W3; a `v1.58.0` chip beside the app's name in the top row, from the updates state) The version number clearly shown in the app itself (owner, 2026-12-16).
- [x] UP2b (2026-12-16, W1b; `updates._bounded` - one daemon thread, 3 s + settle; ui_settings `updatesLastCheck` / `updatesLastOffer` / `updatesFolderFails` / `updatesFolderProblem`; state `lastCheck`, `folderProblem`; `SV_UPDATES_DELAY`; `--no-open` watches `updates.QUIT`) (owner, 2026-12-16: "the scan must be rare, even once; it must never slow the app; decide what to do when there is no share / folder") The check at most once in 24 h per user, only in a background thread with a hard time limit; no request touches the folder; an unreachable folder backs off (24 h, then weekly after three failures) and is said only in Settings ▸ Updates.
- [x] UP4 (2026-12-16, W3; `UpdateNotice` - a card that does not time out; start measured: 0.431 / 0.489 s on main, 0.436 / 0.504 s with it - noise; main bundle + 4.7 KB) The notice at start (Update now / Later / Skip / required).
- [x] UP5 (2026-12-16, W2; `app/update_helper.py`, `run.py update-helper`, `tools/update_smoke.py`; new dependency py7zr - the Linux / macOS packages are `.7z` and the standard library cannot read them; the real updates in build.yml are proved only by the workflow, stage 4) The helper for the portable kinds, with rollback; `build.yml` runs a real update on Windows, Linux and macOS.
- [x] UP6 (2026-12-16, W2; `install.ini [Install] Source`, `CloseApplications=yes`; proved only by build.yml, stage 4) The Windows installer: the `{src}` record, a silent upgrade over the running app.
- [x] UP7 (2026-12-16, W2; `tools/make_latest_json.py`, `test_release_files.py`) The release side: `build.yml` writes and attaches `latest.json`; skill `sv-release` gets the owner's routine.
- [x] UP8 (2026-12-16, W9a; `docs/install.md` *Updates* and *For a lab*, `docs/limitations.md`, README en + he, `docs/GUIDE.he.md`, the portable README-HE; mkdocs --strict green) Docs: install (Updates), the lab section, limitations, README (en + he), the Hebrew guide.
- [x] UP9 (2026-12-17; release 1.58.0 prepared - REL158; the whole e2e suite, `[ci]` and build.yml: the manager, TASKS Log) The whole e2e suite, `[ci]`, the build workflow, the Hebrew summary.

## MR - several recordings open: colours, which recording, quick operations (owner, 2026-12-16; spec `docs/dev/RUN_UP_MR.md` part C)
- [x] MR1 (2026-12-16, W4; `colorLines`, `ws.nameColors`, `LEGACY_TRACE_COLORS` / `LEGACY_FILE_COLORS`, `mark()` in a fixed order; palette `#1F6FC5 #D55E00 #00936B #8E5CD9 #3C9BD4 #C98600 #A03582 #1C7142 #BA2604 #791AF9` - dataviz validator on #ffffff and #0b1016, worst neighbours 8.1 colour-blind / 17.7 normal; pictures `docs/dev/palette_light.png`, `palette_dark.png`) Colours by the signal's name (the map in the workspace, old sessions unchanged) and the fixed recording order.
- [x] MR2 (2026-12-16, W4; `autoStyle`, `lineLook`: by hand > setpoint > autoStyle; `longdash`; the plot menu's *Colour by file* and the shades removed) Two or more recordings: colour by recording + style by signal, setpoints dashed, the switch with its notice and Undo, every caller on the one function.
- [x] MR3 (2026-12-16, W4; `highlightRec` UI only; 10 colours before they repeat) Many recordings: the repeat rule and *Highlight one recording*.
- [x] MR4 (2026-12-16, W4; `tools/benchmark.py --synthetic` measures only the backend (1M samples: zoom 25 ms, pan 18 ms). Drawing, headless Chromium without a GPU, 4 dense lines of 3200 points on 1600 px: 1 device pixel 5 - 10 ms a redraw, width 2 240 - 880 ms, dotted at width 2 about 1 s - so the fast path stays; MRi: the fast path now draws at the line's width - `components/denseLine.ts`, each pixel column's min-max as a rect w device px wide in one Path2D; `tools/measure_dense_lines.py`, 4 lines x 3200 points on 1600 px: old 1 px 5 ms, a stroke at 2 px 47 ms (dotted 196 ms), the fast path at 2 px 18 ms, dotted 9 ms, dash-dot 19 ms, at 4 px 21 ms; a styled line still draws a column in a gap when it sticks out by more than 2w) Line width 2 and the dense-line fast path (measured).
- [x] MR5 (2026-12-16, W5; why one row: the + menu closed after one pick, the tab strip offered text signals only, a dragged selection carried one signal. `stripRows.ts`, `StripPicker.tsx`, `actions.addTabLanes`) Several state rows at once in both strips, numeric phases, a reason when refused.
- [x] MR6 (2026-12-16, W5; `fileSel`, `joinHints`, the folded *Its files (n)*; the guide section is W9's) Joining made visible (multi-select right-click, the chip, parts under it, the guide section).
- [x] MR7 (2026-12-16, W6; `FirstChangeRequest` recording / compare / align / state, `svcore/firstchange.py` compare_shift / state_starts / compared_column; `test_whatchanged_compare.py`; no CLI / MCP equivalent exists) *What changed?*: choose the recording, no other rows by default, *Compare with ▾*, the header, the *Join* hint.
- [x] MR8 (2026-12-16, W7; `whichRecordings.ts` askRecordings, `WhichRecordingsDialog.tsx`, `applyTemplate(..., { on })`; the template library keeps its own per-slot choice) *Which recordings?* for every automation.
- [x] MR9 (2026-12-16, W8; one module `fxActions.ts` feeds the chip menu, the file list and `FxSection.tsx` in the Inspector - allowed under "Before changing anything" 3 because it is ONE set of actions with entry points where the line is selected (the chip is the line, the row is the same signal, the Inspector is the selection's properties), not copies; the owner's spec section 7 asks for it. In-place changes now save an optional `steps` list - old sessions count as one step) ƒ in the legend: badge, the change's submenu, back to the original, derived edit / delete; the same items in the file list and the Inspector.
- [x] MR10 (2026-12-16, W8; reuses `api.createDerived` / `createPairGroup`; `quickOps.test.ts`, `fxSteps.test.ts`, `test_transform_steps.py`, e2e `test_fx_quick_ops.py`) Quick operations for two / three+ signals and across recordings.
- [x] MR11 (2026-12-17; W9b the guide en + he and features, PIC / PIC2 every picture (scenes 71 - 79 new), REL158 README / features reviewed; the whole e2e suite and `[ci]`: the manager, TASKS Log) Docs (features, the guide en + he), the README's pictures; the whole e2e suite, `[ci]`, the Hebrew summary.

## LY - everyday actions on plots are where the user looks (owner, 2026-12-16, during UP / MR)
- [x] LY1 (2026-12-16; `removePlot`, `gridWithout` in `store/actions/layout.ts`; no Delete key - it removes the selected line and a plot is always active; a plot spanning a row is not built: the grid has no spans) *Remove this plot* in the plot's menu (and Ctrl+K): the plot goes, the layout becomes the natural one for what is left, one Undo. (The owner: "4 plots 2 by 2, to remove one I must move it aside and pick a layout of 3 that by luck leaves it out".)
- [x] LY2 (2026-12-16; `remapGrid`; saved sessions and templates are not reinterpreted; `plotLayoutKeep.test.ts` 22, e2e `test_plot_layout_keep.py` 4) A layout change keeps every plot in its row and column (3 by 1 to 3 by 2 keeps the three in the first column); plots with lines are never dropped silently.
- [x] LY3 (2026-12-16; fixed: an empty plot beside / below, a recording's lines out of a plot; the rest built by LY4) The audit of everyday actions on plots, lines and recordings: small ones fixed, the rest listed for the owner.
- [x] LY4 (2026-12-16) The audit's list built: *Move to ▸ + New plot*; *Show all* of one plot; double-click a plot's header to maximise; a recording's lines out of this tab only; closing a file says how many lines went, with Undo; *Show B instead of A* in a tab; an eye on a file's row (show / hide the recording everywhere); reorder the recordings (who is A).
- [x] LY5 (2026-12-16) (owner, 2026-12-16: "build also the two things left; nothing is left for the next round") A plot that spans a whole row or column (optional saved fields; *Remove this plot* lets the neighbour take the row; templates, reports and pictures draw it), and actions on several selected plots at once (Ctrl / Shift + click on headers; one Undo).
- [x] UPl (2026-12-16; `Start-Process -Verb RunAs`, `/ALLUSERS` from the uninstall key; `updates/pending.json`; `<app>.old` before Setup; `--extracted`; a one-file kind; `/api/updates/retry`; `common.reveal_folder`; `tools/update_smoke.py` checks exec bits / symlinks / no quarantine on macOS. The PowerShell script has never run - only build.yml proves it. What remains in limitations.md are the spec's own choices: no code signing, no delta updates, pip shows the command, a source checkout does not check) (owner, 2026-12-16: "do not leave limitations - solve them") Updates: an all-users install updates through UAC; a portable folder in use installs at the next free start; Setup's failure restores a backup; the Windows portable `.7z`; unrecognised builds; a failed update's package; *Open folder*; macOS checked in every build.

## AN - working by hand with recordings: measure, find, compare, vectors (owner, 2026-12-16: "everything an analyst who sees a phenomenon needs - do not wait for another version"; an audit verified each gap in the code)
- [x] ANA (2026-12-16) Measure and find: the Inspector's RMS with an offset (bug), a typed T1 / T2 comes into view (bug), jumps enter the zoom history (bug), a span note's link restores both cursors (bug), the statistics follow the scope (bug), std and p2p as columns; the time of the min / max as links; 1/ΔT and a copy of the cursor table; *Find ▸* on a line (above / below the value at the cursor, rises / falls, missing values, largest / smallest in view); notes stepped with ] / [; *Go to time* in Ctrl+K.
- [x] ANB (2026-12-16) The span and comparing runs: Spectrum / Histogram / X-Y / Step-response numbers / Zoom from the span's menu; Compare *Between the cursors*; *Link X ▾ …and every tab* (the same window and cursors on B's tab); *Add the same signal from ▸ recording* on a chip.
- [x] ANC (2026-12-16) Vectors and operations: `svcore/vectors.py` - dot, cross, angle between, error vector, along / across, unit vector, for triples detected from names (no new vector type; results are axis groups); new formula functions (shift, unwrap, demean, detrend, bandpass, movmin / movmax / movstd, deadband, ratelimit, hyst, zcr, envelope, hypot, norm3, dot, angle3); attitude: every Euler order, DCM, quaternion multiply / conjugate, the error between two attitudes, rotate a vector by an attitude; *Delay and correlation* of two signals in one click; *Frequency response A → B*.
- [x] DS1 (2026-12-16) Every ability can be found, the foundations (owner: "no hidden abilities"): `frontend/src/commands.ts` (the registry: id, group, needs, run; words in the i18n area `commands`, en + he, each language finds the other's words), Ctrl+K ranks commands first and greys one with what it needs, `MenuItem.why` / `cmd`, headings at every menu level, `hints.ts` (once, prefs `hintsSeen`, never under webdriver), the StageBar segment for 2+ selected lines, Help: *How do I…?* (`howTo.ts`), *What's new* (`whatsNew.ts`), the shortcut sheet's filter, the guide's search. `commands.test.ts`, e2e `test_discoverability.py`.
- [x] DS2 (2026-12-17; `lineMenu.ts`, `plotHandles.ts`, `commandsMenus.ts`, `fn-<name>` commands) The menus restructured (groups, at most 12 top rows, greyed teaching rows, multi-aware Remove, Operations ▾) and every ability of the round registered (Ctrl+K, How do I, What's new); `PENDING` / `NOT_YET_FILES` empty.
- [x] REL158 (2026-12-17) Release 1.58.0 prepared (the owner tags): the version in build.bat, version.py, CITATION.cff, the installer's two files, server.json, install.md; CHANGELOG `## 1.58.0` rewritten as one section with highlights (updates, several recordings, plots, by hand, vectors, findable, fixed); What's new 1.58.0 complete (31 lines, most useful first); README (en + he), features (an Updates section; pictures 71 / 72 / 73 / 75 / 76), limitations (only the updates' choices left), install, command-line reviewed; validation page (32 of 32), the live reports; quick_check, mkdocs --strict.

## IV - investigation across files (owner, 2026-12-17; spec in TASKS.md Open specs)
- [x] IV1 (2026-12-17, `iv-1`; the backend applies the transform after the recipe - `Store.signal` / `_base_version`, saved in the session's existing `transforms` under the derived id; `homeRecording` in `recordings.ts` used by `colorLines`, `recordingLook`, `quickLabels`, `acrossRecordings`, What changed's lists; `test_transform_steps.py`, `homeRecording.test.ts`, e2e `test_derived_edits.py`; left: `nameColorMap` / `shownPlot` / `isHiddenRec` still on `recordingOf` - hiding a recording does not hide lines made from it) Operations on derived signals (a step on top of the recipe, *Change…* shown, sources of further operations), and a derived signal's recording (`homeRecording`: colour and style by recording).
- [x] IV2 (2026-12-17, `iv-2`; `analysisTargets` + `TargetSelect.tsx` - the local recording / file selector, reused by IV5; *Back to the plots* (`showPlotsBeside`), no strip; `wcKeep` (UI slice) replaces `remembered`; e2e `test_what_changed.py::test_iv2_*`, Vitest `analysisTargets.test.ts`) *What changed?* always reachable (one button with its reason when greyed), on one file of a joined recording, *Compare with* reset per span.
- [x] IV3 (2026-12-17, `iv-34`; `linkMade` in quick / vector ops; *Make also for ▸* in `fxActions` (`fx-also`, `peers.makeFor`), `PickFilesDialog.tsx`; the recording's tag in `derivedLabel` / `copyBase`; one style key for copies (`sameSignalKey`); hidden recordings hide made lines; Vitest `madeAcross.test.ts`, e2e `test_made_across.py`) Repeat work on other files: quick and vector operations linked, *Make also for ▸*, labels that carry the recording's tag.
- [x] IV4 (2026-12-17, `iv-34`; `ws.linkSet?: string[]` (`linkSet.ts`) in `peersOf` / `linkMade` / `withEditPeers` / the time axis; the new-file offer through `copyWork` overlay + the setting `addNewFiles`; the Join question `askJoin`, `ws.notJoined?: string[]`, `compareRuns.ts` for IV5; add / remove one file of a joined recording; Vitest `linkSet.test.ts`, e2e `test_link_set.py` 5) Link set (chosen files), join chosen files, add / remove a file of a joined recording, a new file's signals into the plots.
- [x] IV5 (2026-12-17; the screen `iv-5s`: `WhereParted.tsx`, `parted.ts` (`DivergenceSettings`, `DivergenceSummary`, `PartedCase`), `WcModes.tsx`, `compareRuns.ts`, the example `paramChange` in Help ▸ Examples, e2e `test_where_parted.py` 9, Vitest `parted.test.ts`; left: three or more runs - Later) (backend DONE 2026-12-17, `iv-5b`: `svcore/divergence.py`, `/api/divergence` - contract in the docstring of `app/routes/divergence.py`, example `param_change`, `test_divergence.py` 12; left: the screen, the Help ▸ Examples entry, three or more runs) *Where did the runs part* (`svcore/divergence.py`, `/api/divergence`, a mode of What changed: ranking by parting time, chains, the heat map).
- [x] IV6 (2026-12-18, `iv-6`; `ws.cases?: Case[]`, one registry `investigationKinds.ts` (settings, key, view, place, `reportRef`, template), `cases.ts`, `CaseList.tsx`; a case is made once per question, shaped in place while fresh, never written by a re-ask; templates in `~/.signalviewer/my_investigations.json` (`/api/investigations/mine`); Vitest `investigationKinds.test.ts` / `cases.test.ts`, e2e `test_cases.py` 6) Investigation cases: kept in the session, reopened and run again, one registry of kinds, templates.
- [x] IV7 (IV7b 2026-12-18, `iv-6`: `POST /api/report/freeze`, a case's *Add to the report* frozen / live (by tag or name) with its name, status, conclusion; `CaseKind.roles / reportRef(by) / run`; `changedText` removed; e2e `test_cases_report.py`; the comprehensive checks, docs and the summary are the end of the round) (IV7a DONE 2026-12-17, `iv-7a`: the live parts `[[parted]]` / `[[changed]]` over `where_parted` / `what_changed` in `app/reportparts_investigate.py`, the heat map as a PNG, en + he, HTML / Word / PDF, the CLI, the library entries, `freeze(store, ref, runs, lang)` for frozen cases, `test_report_investigate.py` 10; IV7b: cases into the report - after IV6) Cases in the report (frozen / live), en + he, HTML and Word; the comprehensive checks, docs, the Hebrew summary.
- [x] IV1b (2026-12-17, `iv-1`; `Store._refuse_cycle` / `check_recipe` at set_transforms, add, restore, rename; `_ref_versions` follows a named made signal; `applyState` clears the server's old steps before restoring; left: deleting a made signal a step names - being done) A step on a made signal that names another made signal: one cycle check (sources + step references), a clear refusal, versions, session restore.
- [x] IV8 (2026-12-17, `iv-8`; one implementation with the routes: `svcore/investigate_runs.py` `where_parted` / `what_changed` over `investigate.Source`; `signalviewer/investigation.py`; `results.schema.json` gains `investigation`; `test_agent_investigate.py` 10; follow-ups: the inputs always shown, `--plot`, the example's id) Investigation for the users' agents: `signalviewer-cli parted` / `changed`, the JSON contract, MCP tools, the users' skills and docs (spec: TASKS, *Added during the round*).
- [x] IV9 (2026-12-18; backend `svcore/divergence_story.py` + the CLI (`iv-9`), the report part (`iv-7a`), the screen (`iv-5s`: `partedStory.ts`, `WhereParted.tsx`, the reference beside A / B, the example `navFault`, e2e `test_parted_story.py` 8); the guard against fitting the example: `nav_fault` renamed s1 … s31 and four other-field pairs in `test_divergence_story.py`) The story of a divergence: events on the way (leaves the reference's range, rests on a limit, an angle triple's singular attitude, no data / a run ends, a state, runs away, the cascade) and one time-ordered account - route, CLI, screen, report; the example pair with the pitch at 90 degrees (spec: TASKS, *Added during the round*).
- [x] IV10 (2026-12-18, `iv-shift`; `svcore/time_shift.py` over `compare.shift_curve` / `refine`; `timeShift` in the answer, `align: "shift"` + `shiftBy`, the story's `shift` line; the screen's *Line up by …* / *Back*; Compare's note with *Align*; `[[differences]]`, the CLI; `test_time_shift.py` 27, e2e `test_shift_screen.py` 2; left: What changed's *Compare with*, a drift is said not corrected) A shift in time between two runs found by itself (wholly: "B is A, later by …"; partly; one signal or a group later) and said first, with *Line up by …* - route, screen, CLI, report (spec: TASKS, *Added during the round*).
- [x] IV11 (2026-12-18 - 19) a tester trying to make Where they parted answer wrongly, three passes (`docs/dev/notes/IV_unknowns_findings*.md`, strict xfails in `test_divergence_invariants.py`), each followed by a fix round; the third: T3-W1 bias from the first sample (`mean_scales` wander, `fromStart`), W2 one run noisier (`spread` over neighbouring windows, `_quiet_white`), W3 noise on / off alike (`local_noise` dilated), W4 a periodic signal compared (`time_itself`), W5 an offset on two rates (`_close`, `_lag_fit`), W6 a resampled copy (`_calm_ratio`, `_spread_beyond`), M1 copies until t, U1 / U2 names and numbers on the screen

## NR - the round after 1.59: the update field case, Where parted's view, a Sweeps round always ends (owner, 2026-12-20; three parallel workstreams A / B / C, a manager merging)
- [x] U1 (A) `updates.cleanup_old()` keeps `<app>.old` while an update journal is there, like `cleanup_new()` (`test_update_during_install.py`).
- [x] U2 (A) update.ps1: after Setup 0 and the probe 0 the `.sv-installed` marker's failure is only logged - no restore, no failure; `NowInstalled()` names the version installed in every message; the notice's `upgMsgFailedNewRuns` (`test_update_installer_ps.py` under pwsh reproduces the field error on the old script). Finding: the field case needs two update.ps1 at once (the user's start mid-update could start a second) - closed by U3.
- [x] U3 (A) a start during a live journal (not the updater's own: `SV_UPDATE_RESTART` or the journal's pid as parent) says "being installed" and ends; its files queued (`open-after-update.json`, 1 h) and opened by the relaunch; `launch()` refuses over a running update; `JournalTouch` keeps a long install alive.
- [x] U4 (A) the notice says the app closes and reopens by itself (`upgRestartNote`, `upgClosingWindow`); a WinForms progress window (`progress.ps1`, its own process) for the installer kind.
- [ ] U5 (A, optional, not done) check again at start when the updates folder is newer than the last check: needs a pending-style answer from `check()` (it must not stat a share on the request thread); *Check now* covers it.
- [x] P1 - P5 (B) Where parted's view: search (AND, `*`, full name, debounce, Esc), six orders (flat rows but "when"; nulls last), the "× threshold" column, quick filters (end apart, note rows, rule, regime), saved in `parted.view` and the case's `detail.view` (and kept by *Keep this answer*); no request on a view change (`parted.ts` `PartedView`, `partedShown`, `withView`; `parted.view.test.ts`).
- [x] P6 (B) the user's tolerances do not apply to this screen (`/api/divergence` takes k, floor, persist only; the threshold is noise / resolution / sensitivity) - no "deviation from my tolerance" order.
- [x] C1 - C3 (C) a wrapper's round ends on the table's exit code; `launcher.submit_returns: "queued"`; `run_round` waits with `round_timeout`; Run settings warns with no time limit (a warning, not a default: a farm round may take days); `timeout_s` now ends a farm's round (`test_launcher_ends.py`).
- [x] C4 - C7 (C) `launcher.poll` (queue check), `launcher.cancel` (Stop now), the wrapper and `{{study_cli}} wrap` as a registered process (own session; `taskkill /T` on Windows), `merge_error` ends the round (`round_report.json`, RoundsView).
- [x] C8 (C) `tools/hpc/run_one.ps1` reads `envelope.json` / `params_files_<table>.txt`; new `submit_round.ps1`; docs/launcher(.he).md; `study.schema.json` gains `submit_returns`, `poll`, `cancel`.
- [x] REL160 (2026-12-20) 1.60.0 prepared: the version in every file, CHANGELOG with highlights, What's new, docs (two-runs, features), validation page, picture 80.

## SM - Sweeps: own-format launcher, Monte Carlo, round-end merge, tolerant loading, contour (owner, 2026-12-21; four work packages, a manager merging)
- [x] SM-A1 (A) every input value of a run (parameters, scenarios, option, the Monte Carlo seed) is a placeholder in `submit` (`{{azimuth}}`) in `submit_mode: "run"` and the local pool; still no shell, each value one argument; a column named like a built-in placeholder is said in the confirm dialog (`svcore/placeholders.py`, `launcher.py`; `test_launcher_cmdline.py`).
- [x] SM-A2 (A) `{{run_index}}`: the run's number in the whole study, stored with the run (`Proposal.extra`, never in values), stable across rounds and reruns - the owner's `-per`; a study without it numbered in history order.
- [x] SM-A3 (A) `{{param_pairs}}` (a list placeholder: `name value …` in the study's column order) and `{{param_count}}`; `launcher.pairs_exclude`; numbers at full precision, a whole number `30`; the command quoted with spaces in the logs.
- [x] SM-A4 (A) a study run per run on this PC without `local_workers` runs cores - 1 (at least 1) at once; a farm (`submit_returns` / `poll` / `cancel`) unaffected; a farm now explicit in the file (`submit_returns: "done"`, written by the app and `study-set --run-on farm`); `study-show` says the default pool.
- [x] SM-A5 (A) the empty `merge.command` message and the docs name `{{study_dir}}/merge.py` (the command runs in the round's folder).
- [x] SM-A6 (A, E) schema, docs/launcher(.he).md, the example *Your own program: -o -mc -seed -per -perdata* (`examples/run_envelope/own_program.py`, `own_format.svstudy.json`; Monte Carlo per run, 5 seeds, more samples for the 2 leaders).
- [x] SM-B1 (B) round-end detection: the merge runs once, when every run has an exit code, every expected result is in and fully written (process ended, else the size unchanged for `status.settle_s`, optional `status.done_glob`), `failed_glob`, the time limit, the queue gone or Stop now; a queued farm waits for it, not for the submit; a merge program's queued round also ends on `statistics_<run_index>` files or their count; `round_report.json` says why (`test_round_end.py`).
- [x] SM-B2 (B) *Merge now* on what is there (a stopped round or one still running: a snapshot, marked partial, runs without a result listed; the final merge still runs) - one button / one command with *Merge again* (`study merge`).
- [x] SM-B3 (B) the efficient merge (the owner's design): files listed, read in parallel into their own slots, parsed once, matched to runs vectorized (on `run_id`, else the inputs), several rows per run kept (the `by_id` bug - needed for `-mc N`), one atomic write; `whole_table()` appends the new round (rebuilt only when a file it holds changed: size + mtime). 10 000 files / 100 000 rows (`tools/bench_round_merge.py`): local disk 3.90 -> 1.39 s (named by run id), 3.35 -> 0.87 s (by a `run_id` column - before only 10 000 rows kept); 2 ms latency per open 23.1 -> 2.0 s; the per-row step gone from the profile.
- [x] SM-B4 (B) tolerant loading in `read_small_csvs` and Sweeps' open path: blank lines and lines of spaces skipped, empty cells missing values, rows of empty cells skipped, a header only = no rows; the screen and the round report say how many lines were skipped and where.
- [x] SM-C1 (C) the study's optional `monte_carlo` block (`count`, `seeds`, `mode`, `statistic`, `adaptive {top, up_to}`) in `s.extra["monte_carlo"]`, the schema (`svcore/montecarlo.py`).
- [x] SM-C2 (C, E) `per_run`: every set x scenario expanded into `count` runs at one expansion point (`scenarios.runs_of`), the same seeds for every set (common random numbers), `{{seed}} {{mc_index}} {{mc_count}}`; `inside`: one run per set x scenario with `{{mc_count}}` and a base `{{seed}}`, its rows numbered as samples when collected; the seed left out of `{{param_pairs}}` by itself.
- [x] SM-C3 (C) two-level judging: the statistic over a set's samples in one scenario (an inner reduction), then the existing `aggregate` across scenarios; limits held in a share of the samples (all / 90 % / half; `chance` overrides).
- [x] SM-C4 (C) a 95 % interval per leading set; best vs runner-up by a paired bootstrap on the same seeds (numpy, B = 2000, rng 0): better with 95 % confidence / cannot tell apart / too few samples - in Results, `study rank`, the report (`test_montecarlo.py`, `test_sweep_mc_results.py`).
- [x] SM-C5 (C) adaptive: a small round builder like `missing_round` gives the next seeds to the top sets only until told apart or `up_to`; those rounds do not count towards converged, the stop rules count their runs; *More samples for the leaders*, `study-next --samples`, `study loop` (per_run only).
- [x] SM-C6 (C) the column role `mc_seed` (*Monte Carlo seed*) on both Columns screens; `seed` / `mc` / `mc_index` / `iteration` guessed as it (before: `seed` a scenario).
- [x] SM-C7 (F) the UI: one Monte Carlo section in both Columns screens (samples, seeds, who runs them, more samples for the leaders; the seed column a fixed row of the app's), Goal's *Over the samples*, Results' interval and verdict; en + he; e2e `test_sweeps_montecarlo.py`.
- [x] SM-D1 (D) `PlanColumns.tsx` offers *Design choice* and *Working assumption* - one role list for both Columns screens; `tables[].assume` in the study file; identifiers stay out.
- [x] SM-D2 (D) Contours (X-Y-Z) a first-class Sweeps chart (beside Points, *Add chart*), Recordings' `ContourCanvas` and *Bands*; any three columns (default the first two parameters, the goal), the others held at the best set (*Others ▾*) and said, the best set starred, the conditions' boundary dashed, in the report; grid from every point (`plotgrid.xyz_grid`); e2e `test_sweeps_contour_chart.py`.
- [x] SM-D3 (D) a folder of whole sweep tables opens as runs (Columns, Next runs), not recordings: a long table is a recording only if it reads as a time series; the folder-of-flights Monte-Carlo folder stays Measures by design (e2e).
- [x] SM-D4 (F) Run settings shows the `local_workers` default (this PC's cores less one); choosing *This PC* takes the farm keys out and says so (Undo brings them back).
- [x] SM-R1 (hand run; old since EV2) *Stop now* ends a round of `{{study_cli}} wrap` runs in the local process pool: the pool's workers terminated (killed after 3 s), the rest never start, each counted as stopped, the round partial (`launcher.stop_now`; `test_round_end.py`).
- [x] SM-R2 (hand run) after a stopped round the loop first sends its stopped / missing runs again in the same round (`loop.resend_stopped`), `samples_due` judged on the rounds as they are, `propose_next` falls back to the strategy when no set can get more samples - no more "Nothing left to propose" (`test_stop_continue.py`).
- [x] SM-R3 (final review) *Merge now* / *Merge again* take the round's (re-entrant) merge lock that `end_round` holds - the merge program never runs twice at once, the final merge is the last written.
- [x] SM-R4 (final review) a merge program's count rule counts only files written since the round started (a results folder shared by every round).
- [x] SM-R5 (final review) app merge: the run's number as the one whole number of a file's name places the rows nothing else placed (no run_id, no input match) - the last rule, counted as `rows_by_number`; a row that carries every input is matched by them or stays a row of no run.
- [x] SM-R6 (final review) backward compatibility: a study with no `monte_carlo` block and no `mc_seed` role guesses a seed column as before (a scenario: the worst seed); the new guess for a table opened in Sweeps and studies with a block; one seed column per table (seed > mc_index > mc > iteration, the others the sample's number, not used).
- [x] SM-R7 (final review) a set x scenario with fewer samples than `count` is incomplete (as a scenario not run; *Run the missing* proposes the missing seeds; its goal so far with n).
- [x] SM-R8 (final review) adaptive gives a late leader the seeds the other leaders ran first; `montecarlo.warnings` (an `up_to` below 10 / 20 for p90 and worst; adaptive with inside) in the pool's `scenarios.monte_carlo`, `study-set`, `study-show`; the rank header "5 samples per set (the leaders up to 10)" (`monteCarlo.most`).
- [x] SM-R9 (final review) `study-set --run-on pc` as the panel: `--workers` only when given (`0`: back to the default), every farm key removed.
- [x] SM-R10 (final review) UI: the study's `monte_carlo.chance` reaches Results with its statistic (Results and the study's ranking judge conditions alike); round 1 in Next runs says "sets × scenarios × samples = runs" (`rcRound1Mc`).
- [ ] SF - Sweeps laid out anew (owner, 2026-12-23): the run file `docs/dev/RUN_SWEEPS_FLOW.md` (needs, decisions, proposals, findings, sketches). Next: its plan.
- [x] RN-2 (owner, 2026-12-23: "hard to find in all the clutter of the run settings where to put each thing"; "show a table of the parameters about to run, and maybe let the user edit it"): the Run screen. `svcore/round_edit.py` (edits, checks, CSV), `loop.upcoming / round_table / write_next` (a round proposed without writing; what is shown is what is sent, by a fingerprint), `POST /api/sweeps/round`, `/round/export`, `/round/import`, `next.edited_runs`, `LoopReq.shown`, `manual.runs`. Screen: `RunSettings` (cards + Advanced), `RunTable`, `CommandPreview`, `sweeps/program.ts`, `runEdits.ts`, `roundTable.ts`; `RunSummary.tsx` removed. Tests: test_round_edit (24), e2e test_sweeps_run_table. Open: where the suggested sets belong for ready results (now a tab, *Map and suggested sets*); What's new and pictures at the release.
- [x] CO-1 (owner, 2026-12-23: "each time I added a column it went somewhere else and I had to search for it"): `column_order` (optional, top level) is the row order in Columns, columns files and `launcher.pair_columns`; `setup.ts` `inColumnOrder` / `columnNames` / `moveColumn`; `pasteColumns.ts`; `readiness().noValues`. Also `scenarios.plan` with an empty scenario, `next_sets.Space` with lists that have no bounds (the "list index out of range" of 1.62.0, verified on the tag). Tests: test_column_order, columnOrder.test.ts, pasteColumns.test.ts, e2e test_sweeps_columns_table.
- [x] SC-1 (owner, 2026-12-23, his evening with 1.61 / 1.62: the last study came back with its failed round, new columns were not sent, no way found to be rid of the round, the command built from memory): `loop.outdated` / `forget_last` (a round nothing came back from, of other columns, made again), `_numbers_to_run`, `progress().outdated`; `CommandField` (completion), `ReadyCommands`, `runOfStudy`, `RoundsSoFar` (*Start over…* out of its fold), `sayRounds`; the page reads the study again when a round ends with nothing. Tests: test_round_outdated, test_preview_no_runs, commandComplete.test.ts, e2e test_sweeps_start_clean. Proposed to the owner, not started: the order of the steps (run before results), the columns' order (up / down; also the order of {{param_pairs}}).
- [x] REL162 (2026-12-23) 1.62.0 prepared: the version in every file, CHANGELOG with highlights, What's new (wn_162_1 - 9), the validation page, features / limitations / install lines. Open for the next round: the pictures, `auto_report*` of the ArduPilot example, a line-by-line README review, trimming the e2e suite's slowest files.
- [x] REL161 (2026-12-21) 1.61.0 prepared: the version in every file, CHANGELOG with highlights, What's new (wn_161_1 - 6), docs reviewed (limitations, command-line, features, launcher), validation page; pictures not refreshed.
- [x] SM-E1 (owner, 2026-12-22: his exe lives in a `bin` folder) `launcher.workdir.in_program`: each run on this PC starts in its program's folder (`launcher.program_folder`); not with `per_run`.
- [x] SM-E2 (owner: "should the app make the folder?") it did (`write_params`); now said when it cannot, and named in the question before a round.
- [x] SM-E3 (owner: "show a full command of one run, to debug") *What is really sent* in Run settings: `loop.command_preview` / `launcher.commands_of`, `POST /api/sweeps/launcher/commands` (read only), with what the command does not send.
- [x] SM-E4 (owner: "it is not clear what the brackets say ... even try a single run") a table of each placeholder's value and meaning (`parts`), and *Try this one run* (`launcher.try_run`, `POST /api/sweeps/launcher/try`, the saved study only, in `next/try_run`).
- [x] SM-E6 (owner, 2026-12-22: "a folder per round only, not per run; call the run with per") rows that carry neither a run_id nor the inputs are placed by the column named like the option that gives `{{run_index}}` (`launcher.index_columns`), after the inputs and before the number in the file's name; not used when it disagrees with known rows (a program's own counter). Touches `_dir_results` only; `match_rows` unchanged.
- [x] SM-E7 (owner: "keep the round's json in the round's folder too") `round_<k>_runs.json` in the results folder (`launcher.keep_round_file`): envelope.json + each run's command; left out of `_pattern_files` (reading, emptying, counting); kept whole on a rerun.
- [x] SM-E8 (owner, 2026-12-22: "distance, or Path_to_file.xml:distance ... for each variable its file") `launcher.sources` (column -> file): `param_pairs` sends `<file>:<name>`, `_plain_names` reads it back as the column, `source_checks` (file there, XML field, its value; read only) in the preview; Run settings ▸ *A file for each variable*. `param_pairs`' other caller (`commands_of`' unsent) uses `pair_columns`.
- [x] SM-E9 (owner: "relative or full - allow both"; "the bin's path in one central place") `launcher.workdir.folder` and `results.relative`; one place makes a run's command and start folder (`launcher.run_command`: preview, try, submit). `Field` moved to its own file (an import cycle).
- [x] SM-E5 (owner: "every round a new sub-folder, -o stat\\round1 ... the app makes it") a plain name typed in *Where the runs write* becomes `<name>/round_{{round}}` (`setup.ts perRound`); the own-format example writes to `stat/round_<k>`.
- [x] SM-E10 (owner, 2026-12-22: "a button, the same file for all variables"; "an example that runs such an exe with bin, some variables from the xml and some not") `setup.setSources`; the case `bin_xml` (`bin/program.py`, `model/config.xml`; `study_cases` `files` in sub-folders); `tools/own_exe/program.c`, the same program in C (compared with the Python one in `test_launcher_by_number.py`; the .exe is not in git). Run on Linux and, cross-compiled, under Wine through the launcher.
- [x] SM-E11 (owner: "a json mapping 1 to its command, the exe gets only -sweep 1 ... with an option to set it") `launcher.by_number` (`flag`, `file`, `format` map / rows): `launcher.numbered` / `write_numbers`, in preview, try, submit and rerun (merged into the file); off by default, this PC only, not with `per_run`; the case `by_number`.
- [x] SM-E12 (owner: "do the suggestions for more runs work well there?") they did not for *near the best*: the `per` column was guessed a scenario. `load_tables` and `applyStudyTable` read `index_columns` / `numberColumns` as identifiers. Tested: envelope, near, genetic, by hand, given sets, my optimizer, more samples, failed runs again.
- [x] SM-E13 (owner: "is it too cumbersome?") Run settings: command, program folder, what is sent, results; the rest under *More options* (its title says what is set), the placeholder table and the matching rules folded; *Start in the program's own folder* shown only where a study has it (the program folder does the same).
- [x] SM-E14 (owner, 2026-12-22: "why not set the file in advance, where the columns are defined? the run settings look very crowded") the file of a variable is a column of the Columns step (`SourceCell`, shown by *Variables from a file* or when one is set), no longer in Run settings, which only says a missing file / field; how the results are emptied, sent and merged is folded under the results folder.
- [x] SM-E15 (owner, 2026-12-22: "load a custom file only for these settings of the columns, and save it as a template"; "the file only as an option") `sweeps/columnsFile.ts` (CSV text <-> the study's columns), `/api/sweeps/columns/*` (a file, or `~/.signalviewer/column_templates/<name>.csv`), `ColumnsFile.tsx`. Not the table templates (they hold a table's question) nor the study templates (they hold the whole run). The File column is off until *Variables from a file* is pressed or a file is set.
- [x] SM-E16 (owner, 2026-12-22: "a path relative to bin ... will the app know to clean that folder when a new run starts?") it did not: `launcher._clean_refused` allows a folder per round outside the study's that holds this study's `round_<k>_runs.json` (`_made_here`), `askClean` asks only when there are files, `loop.clean_preview` is of the round really sent, `run_until` stops before a later round with old files, `start_over` moves the results folders (`launcher.set_aside`, all back when one fails), a locked file is said; `{{program_dir}}` in `results.dir`. Two independent plans (agents) found the same gaps.
- [x] SM-E17 (owner, 2026-12-22: "the goal area should be in the same place as the columns, weights included - in the end the proposal of the next run is based on it") one step *Columns and goal*, four steps in all (`flow.ts`; `Step` keeps `goals`, `normStep` opens it on the columns - old sessions open). Touched: `RolesStep` (the table's row: `ColumnCells.RoleSelect` in place of the radios, `GoalCells.useGoalCells` for limits / optimize / weight, `GoalsStep` now `GoalTop` / `GoalMore` / `GoalUnder`), `PlanColumns` (the same cells on the study file: `setup.setPlanTerm`, `setAggregate`, `dropScales`, `renameColumn`, `dropColumn`; `PlanGoal.tsx` removed), `FlowNav`, `StepNav`, every `step: "goals"` link (BestSet, ResultsSide, MonteCarloSection, fileMenu, RunPanel). Weights: `svcore/objective.py` (new) - `objective.terms` + `made`, `expr` made from them (frontend `sweeps/objective.ts` writes the same text); `loop.keep_scales` measures the scales once at a round's start; `sweep.evaluate.answer(scoreRuns)` scores a study's table by the loop's formula (`studyState.wireQuestion`), `studyStore.followScales` copies the kept scales into the open table; `studyRoles.goalToStudy` writes the terms (it used to write the first objective and say the rest was the table's own). `columnsFile.ts`: the goal's four columns and three line kinds. Schema: `terms`, `made`. Tests: test_objective_weights, objective.test.ts, columnsFile / setup / flow / studyRoles tests; e2e files of Sweeps updated to the select and the four steps. No new dependency.
- [x] SM-E18 (owner: "the reports too ... fix all the Sweeps reports"; part 1, backend) `reportparts_sweep.verdict`: the weighted best (`sv_best_score`), the judge's words (`sv_judge_in`); `_study`: the answer first, one table's own words, a column's meaning in its header, only the sets that hold listed and the failures counted with their limit, the space as typed with scenarios, the score's shares and scales (`objective.describe`), the command, failed runs per round.
- [x] SM-E18 part 2: `BestSet` / `BestRun` *Report* (`putInReport`); `reportPart.ofStudy` sends the study's open table with the study; a weighted goal's number is `1 - loop score` wherever it is shown (`BestRun`, `RoundsView`, `_study`'s column) so it is Results' `#score`. Left: the table part's *Best 5* with a column per objective; `study report` in the CLI.
- [x] RP-0 (owner, 2026-12-22: "go over the recordings' reports"): a review by a fresh agent (9 of its 12 items fixed by another): `verdicts.of_profile` (not the translated source text), tracking's count, `_req_msg` times and units, `QUIET_UNDER` (an empty comparison / campaign / verdicts / coverage under the bottom line writes nothing), `diff_rest`, singular chain counts, the file per judged window, `_merged_spikes`. New test_report_review_2026_12. Left: `[[tracking]]` error units, `[[overview]]` totals, Hebrew profile limit names (`svcore/profiles.py`), `[[health]]` rule sentences' unit.
- [x] FD-1 (owner, 2026-12-22: "run agents on different areas of the app"): the front door, from a fresh agent's review (12 items), fixed by another: the number of examples no longer in prose, the guide's renderer skips an indented picture, Ctrl+K (`area-recordings`, `area-sweeps`, `needs: "file"`, no near-miss rows beside a whole match), one name for *Name your signals*, generic first (bench card, Signals chip, README and nav order), Settings ▸ Sweeps group, Help in ten rows, Sweeps as one line under the examples, Hebrew "מעטפות ריצה". Open: events thresholds and Differences options still in Settings; "Kind of vehicle"; two example taxonomies; Help ▸ Examples order.
- [x] MSG-1 (owner, 2026-12-22: "what about the messages part?"): a fresh agent's review (12 items), fixed by another; saved formats unchanged (the old `header/checksum/stuffing` fields of a structure still read). The frame row in step 2 only, Make for every direction, one count wording (list row, step 2, step 4, report), an error text for a structure that finds nothing, step 1 in one line when certain, *Add a stream* without decoded fields, Hebrew isolates, `[[messages]]` with the given type names. Open: the files-grouping notice over the Messages page; byte-menu and pattern-chip order; "prefer values 0..255" (the page has no value range of a signal).
- [x] SM-E19 (owner, 2026-12-22: "Run settings first, at the top, prominent"; "ready-made options for the command"; "where do I change the study dir and the result dir"): Next runs redesigned from a fresh agent's plan, built by another. Touched: `RunPanel`, `RunSettings`, `LoopSection`, `NextChoice` (`StopWhen`), `ScenarioChoice`, `Field`, `CommandPreview`, `NextStep`; new `Folders`, `RunSummary`, `CommandTools`, `Fold`, `sweeps/commandPresets.ts`, `folds.ts`, `loopAct.ts`; `commands.ts`, `setup.ts`; `launcher.folders_of`, `loop.command_preview(k)`, `/api/sweeps/launcher/commands` (round, `folders`, 200 without a command), `/api/sweeps/commands/*`; e2e helper `_folds`, new test_sweeps_run_settings. No study-file key added or renamed. Found by its e2e (test_sweep_cases clean_ask): `loop.run_until` dropped the "empty it" answer after the first round of a shared folder (SM-E16) - now kept, as `study loop --clean`. Not done: the preset "From a command that works", the W17 confirm dialog's wording, the Hebrew guide's button names.
- [x] LM-1 (owner, 2026-12-22: "run agents on different areas of the app"): Live + Maps / 3D, a fresh agent's review (12 items), fixed by another. Heights fetched only while the page reports an online background (`PUT /api/terrain/online`; a server never told, e.g. the CLI, does not fetch); a string key lives in one area file (`insFrameNone`, `recentMenu`, Vitest `i18n/oneKeyOnce.test.ts`); no idle stop while a link runs, a pill for the byte link, one form for every link, `POST /api/link/reveal`, quality judged on Stop, default `udp:127.0.0.1:5600`; the background picker a portal sized by the window, the height profile a strip under the map, `FlightDisplay onPanel`. New e2e test_live_links. Open: the map bar's Tools not merged into the plot's ⋯; "Record to…" for links; template tab names in Hebrew.
- [x] RP-1 (owner, 2026-12-22: "the automatic reports should be more relevant and keep only what is needed; does the report area need an update"): the automatic report findings-first with conditions (`autoreport.ready_text`, `two_in_one`, `CAMPAIGN_FROM`, `CPK_FROM`; part options `quality | quiet`, `verdicts | observations`, `moments | flags`, `health | table`), the catalogue 7 → 4 (`runs` and `combined` still build), the library one entry per part, the Report screen's first-use card / one Save control with Markdown / ⚙; new strings area `i18n/report.ts`; tests `test_report_rp1.py`, `test_autoreport.py`, `reportReady.test.ts`. With `[[method]]` in a document `[[bottomline]]` leaves the paperwork to it. Open: dead `rd*` / `rpCat*` keys in `live.ts`, regenerate `examples/ardupilot/auto_report*` (`tools/make_live_reports.py`).
- [x] RW-1 (owner, 2026-12-22: "run agents on different areas of the app"): the Recordings workspace, a fresh agent's review (14 items), fixed by another; no backend change. `cursorTimeText` in `values.ts` (one decimal finer than the sample step), the start's suggested view as the empty plot's first chip, TopBar Templates removed, *Replace the input files…* in File ▾, clear in Clear ▾ only, *Previous zoom* in StageBar ⋯ only, chips over two fold to "n ▸", the cursors option of Export always listed. Open: item 8 (the hint is first-use only; "Drive…" is the y-gutter width), item 13 (⋯ can wrap alone at 1280, "The rest faint" clips), the offline map says nothing about a blocked tile host.
- [x] SM-E20 (owner, 2026-12-22: "all the steps ordered and convenient ... easy, clear and accessible"): Sweeps polish from the first-user walk and from the look / ease-of-use reviews, by an agent. Touched: `sweeps.css` (the `--fs-*` scale, nothing under 11 px), `styles/study.css`, `CaseChecklist.tsx` (folds when done, its own table when another is open, folded on a short window in Results), `FlowNav.tsx`, `AcrossView.tsx`, `GoalsStep.tsx`, `PlotToolbar.tsx` (one *Export ▾*, the "?" of a line, no Undo pair), `RolesStep.tsx`, `RunSummary.tsx`, `RunPanel.tsx`, `SweepsStatus.tsx`, `sweeps/ltrRuns.ts`, `showPareto.ts`, `askClean.ts`; words: set / envelope / Run in strings and eight guide files; backend `app/reportdoc.py` (`th{overflow-wrap:break-word}`), one message in `svcore/loop.py`. No study-file key added. Open: *Columns and goal* as one screen before and after runs (`PlanColumns` vs `RolesStep`); Decide with a weighted score; Decide as the first view (needs a saved "tab chosen" key); `firstResultsIn` in `studyStore.ts` for a study's first results beside another table; the report's "mean (lowest)" header and ISO dates.
- [x] MS-1 (owner, 2026-12-22: "what happens if in the middle of the rounds one changes the optimization or the constraints ... columns changed or added ... a table with a few empty columns"): a read-only agent tried every case, another fixed 11 of 12. Engine: `sweeps_common.check` (NaN fails; `NO_GOAL` / `NO_INPUT`), `mid_study()` (names after a rename coalesced, `tables[].fill`, `tables[].only`), `late_inputs`. Loop: `goal_of` + `GOAL_MORE`, `goal_same` (a goal string recorded before is compared on objective and limits only), `keep_target` / `target_of`, `changes()`, `progress()` (`goal_changed`, `goal_since`, `goal_was`, per point `current` / `new_goal`), `POST /api/sweeps/loop/progress`. `run_pool.taken_inside`; `launcher.unsent_inputs`; `sweep/io.read_csv_rows` (`index_col=False`). New optional study-file fields: `tables[].fill`, `tables[].only`, `next.stop.target_goal` (in the schema). Frontend: `MidStudyNotes.tsx`, `setup.ts` (`hasRuns`, `renameWords`, `goalUnder`, `setFill`, `setOnly`, `retarget`), `progressOfEdit`. A role change of a study's input is refused in the table's *Columns and goal* (change it in *What varies*). Tests: `test_mid_study.py` (25), e2e `test_sweeps_mid_study.py` (5). Open: a "nothing left to try because…" sentence after an input is removed; "goal changed before round N" in the study's report; the scales re-measured when the weighted set changes; several tables, Monte Carlo rounds and a farm launcher were not tried.
- [x] US-1 (owner, 2026-12-22: "run agents on the app's look and ease of use ... plan an update and do it"): a fresh agent did 12 first-time tasks with its own CSVs; another fixed the Recordings items. `setLayout` (the first new empty plot is active), findings / checks as the two words with one count and one door (Checks panel), a card per cause that jumps there, the stuck detector not counting across a hole, the spike rule following the signal's trend (`copter_flight.bin`: "21 spikes until 142.3 s", was 141.9), *Save as template…* in File ▾, templates keep made signals as recipes (optional `made` fields), Create's *Made from*, a made signal on its source's axis, × on an inactive plot's chip, *Reference run*, *Start them together*. Open: gaps drawn as a break in every view; the event id on the report's first page (owner's decision; `test_report_skeleton` binds it to `results.json`); the time-shift offer missed a 0.4 s lag; legend chips cut with cursors on; a tab's right-click *Save as template* is a second visible entry.
- [x] LK-1 (owner, 2026-12-22: "run agents on the app's look"): a fresh agent walked every screen (35 items), another made the shared fixes for Recordings and the app chrome. Shared rules: `--ctl-h` 28 / `--ctl-h-sm` 24, the base `select` with `--select-chevron`, `.caret` / `.fold` / `.caret-mark`, `[data-clip]` edge fade (`useEdgeFade`), `.notices` / `.notices-in` (messages at the stage's inline end above the timeline), `.side-head` 40 px, `.dialog-foot` order, `--head-h` (`useAlignedHeads` in `PlotGrid.tsx`), `b, strong { font-weight: 600 }`, `isolateUnits` (`bidi.ts`). A guard: an unknown `panel` id is no panel (`knownPanel` in `components/rail.ts`). Only an offer about the plots replaces the earlier offer (file offers and Undo stay). Left: the Sweeps parts of items 4, 5, 7, 14, 16, 21, 24, 28, 34; item 22 (one empty-state frame); 13's tabs; 25's middle ellipsis; 26, 29, 30, 31, 35; "▸" paths inside sentences; a hidden type button's blank row in a narrow plot head.
- [x] PF-1 (owner, 2026-12-23: "feel free ... examine, plan and do"): speed and memory with large files, measured by one agent, fixed by another. Parquet read in column groups with Arrow's pool released; `autocheck._numeric`, `spark` (`fmin/fmax.reduceat`, identical output) and `is_byte_like` copy nothing; spark and byte-like kept per array in the memory cache; `reportScan()` and `sparksOf()` in the page; `dataBatch.ts` for `/api/data` (9 linked plots: 9 requests per zoom → 2-3); the restore veil plus `restoreStillFits`; hashed `/assets` immutable, `index.html` no-cache; two-wave preload. Measured on 5 M rows × 20 signals: held after opening 2.4-2.7× the data → 1.12×; peak during the automatic report through the page 5.5 GB → 1.5 GB. Tests: `test_big_file_memory.py`, `test_static_cache.py`; Vitest `reportScan`, `dataBatch`, `lazyPreload`, `files`. Left: English strings per area; a stable port across launches; a memo for `findings` (`/health` and `/history` both compute it); `overview.py` detectors' cost on big files (~74 s on that file); the timeline's repeated 500-point request.
- [x] WD-1 (owner, 2026-12-23: "feel free ... examine, plan and do"): the words against the app - a reviewer compared all 8,684 strings and every doc with the screens; another fixed five groups. Docs and in-app help (18 strings, 16 doc files), Hebrew terms (ריצה, הריצות הבאות, חלונית הפרטים, סשן, למטב, מטרה, הכרעה, סקריפט עוטף, מעטפות ריצה; `backend/app/report_words.py` regenerated), 111 Hebrew labels to the verbal-noun form, 53 unused keys deleted, "…" and ▸ in strings, ten load errors that say what to do, thousands separators in `[[messages]]`. Left: section 1 rows 16-19 (doc sentences for *Variables from a file*, *score (1 = best)*), the 83 pictures in `docs/images` (none remade after this round: `img_23_sweeps_goal`, `img_01_overview`, `img_00_hero`, `img_78_how_do_i` first), `wn_162_*` at the release, singular הרצה as a thing, verdict in the example generators and Hebrew doc prose, `unsavedDiscard` / `capShowMe` / `demoSmart1Act`, section 3 rows 2, 4, 6, 8, 10, 13-28, the backend's own load-error fallbacks, an unused-keys test (needs an allow-list of ~120 indirectly used keys).
- [x] KB-2 (owner, 2026-12-26): the keyboard shortcuts can be changed - one table (`keymap.ts`), ready sets, a swap for a key that is taken, the default one press away; every tip and sentence says the key there is now.
- [x] ARCH-1, first round (owner, 2026-12-26; 1.64): the shape of the code measured and held, what a change touches, the 3D map in parts.
- [x] PAIR-1, FD-2 (owner, 2026-12-27; 1.64): one object until a second is chosen, then side by side; a recorded number beside what the track gives.
- [x] PT-1 (owner, 2026-12-26; for 1.63.1): on the map, a waypoint says whether it was reached, the last one and the target stand out with the miss, an impact is marked only where there is evidence of one (spec in TASKS.md).
- [x] FD-1 (owner, 2026-12-26; for 1.63.1): angle of attack, sideslip, Mach, load factor, turn rate on the map - the recorded signal, else worked out and said to be (spec in TASKS.md).
- [x] KB-1 (owner, 2026-12-23: "maybe change the keys of the shortcuts - in MATLAB's SDI Space resets the zoom"): the keyboard, from a reviewer's map and measurements. One reader of keys (`frontend/src/keys.ts`: `keyOf` - a Latin letter as typed, `e.code` only when the layout types something else, so Hebrew works and AZERTY / Dvorak are not broken; `isTyping`, `isPressable`, `overlayOpen`, the focus trail); `shortcuts.ts` exports `handleKey` (tested without a DOM); Space = fit (R stays), C = cursor, a one-time toast (`spaceFitTold`), *Settings ▸ Space does* (`spaceDoes`, default fit); Sweeps keys in `sweeps/keys.ts` (it clicks the control on screen); `uiScale` up to 2; focus returns to the opener, `aria-modal`, 24 px hit areas, `.run-head` a button; Ctrl+K `auto-report`. New e2e test_space_and_settings (9). Left: the What's-new entry at the release (texts in the task's hand-back: "Space now fits the view, as in MATLAB's Simulation Data Inspector; the cursor is C ..."); the top row's overlap at 200 %; `inert` behind dialogs; a roving tabindex for the signal list; plain-arrow pan without a cursor.
- [x] RB-1 (owner, 2026-12-23: "feel free ... examine, plan and do"): what happens when things go wrong - a reviewer fed the app bad inputs (nothing crashed; blank plots, rows dropped silently, raw errors), another fixed nine items. `components/lonePoints.ts` (a lone sample as a marker, infinite values counted), `signalviewer/study.py` wrap (a plain script once, read with `ast`), `launcher.py` (a junk / cut-off / empty result file fails its own run with a `reason`; `run_timeout_s` kills study-cli wrap runs), `sweep/io` tidy (a column stays numeric at ≥ 90 % numbers, a toast names the cells), `csv_loader` (`badRows`), one `OSError` handler (409 with the target file, the reason, what to do), autosave failure said once, newer-version sessions / templates / `.svsweep` open with a notice, damaged JSON names file and line, `/api/ping` start id + a *Reload* offer. Tests `test_rb1_*.py` (7 files), e2e `test_lone_sample.py`. Left: a newer `.svstudy.json` is still refused (the loop and the CLI write it back as version 1); the session shape check in `applyState`; the Reload offer was not tried against a real restart; the not-numbers note is lost from the big-CSV Parquet cache; a cut-off row in a table merged by the user's program is accepted; FINDINGS F3, F4, F9-F12, F14, F16, F19, S9, S12, W7-W9, W11, W12, U2.
- [x] SF-1 (owner, 2026-12-23; spec and signed rules: `RUN_SWEEPS_FLOW.md`): the calculation and keeping the rounds, four agents in worktrees. A `svcore/counted.py` (which rows count: loop, Next runs, report, Results, CLI), near / limits in `next_sets.py`; B `launcher.py` (matching, `state` rows, a study's own folder by `.signalviewer_study.json`, one-place commands, `/launcher/unmatched`); C `study_merge.py`, `study_lock.py`, `study_check.py`, `sweeps/studyMerge.ts`, `tableRoles.ts`, the round choices; D `sweep/missed.py`, `from_study.py`, one role guess, names of the table worked on. Left for SF-3 / SF-6: the screens of an unmatched round, returned values, `computed_on` and `warnings`; unsaved round choices in `wireQuestion`'s `study` block; `fractions: true`; the autosave does not remember a table's study; uncounted rounds are not in the answer's table; Suggested runs in Results stay on typed values.
- [x] WA-1 - WA-14 (owner, 2026-12-24, branch `claude/wow-recordings`): the whole app, wow - each part, what was measured and what is known to be weak in `WOW_APP.md` "Building".
- [ ] INS-L (owner, 2026-12-24, branch `claude/wow-recordings`): an inspection in local metres. INS-L1 the false "0 collisions", INS-L2 the mission stage in metres, INS-L3 `location_error_*.csv` by its whole header + the site file's origin, INS-L4 `examples/inspection_local` - built, with tests; left: `HANDOFF_APP.md`.
- [x] SF-2: the shared readers in svcore (a pasted command, values as people say them, a set-up file, the checks before a round), one for the page, the CLI and MCP.
- [x] SF-3: Run in one line on top and one table; one columns editor for every round; field help with an example that stays (rules H, I, S, U, V).
- [x] SF-4: the steps' order, one plot with its table in Data; the rounds and tables strip (rules L, M, P, Q).
- [x] SF-5: the start from a pasted line, one set-up, templates; an example never replaces my work.
- [x] SF-6: the rounds' table follows the columns, an outside table joined or compared, a run again with a recording (rules K, N, O, T1), the page for the boss (one maker on the server).
- [ ] SF-7: people test (four passes), signatures on the built app (seven of eight), guides; left: `HANDOFF_SWEEPS.md`.
- [x] SF-8: Results follow how the owner concludes (rules T, W): lowest and solid, assumptions, a preferred value, a choice with its reason; one headline decided by the server; at most five rows above the picture.
- [x] AGT-1 (2026-12-28): four agents, the guard hook (force push, tag, version), skill `sv-agents`.
- [x] FIN-1 (2026-12-29), what was put off and ideas of similar tools, for 1.65: compare studies, the tried run counted, what a limit costs, the whole front of several goals, how sure the best is, two parameters together, what moves the result; told when a study ends, start later or after another, what ran, a note to a round and a star on a run.
  Not built: a hopeless run stopped early, one template dialog, a wrapper's pause, the best run again three times at a press (their price: TASKS.md).
- [x] RMT-1 (2026-12-29), a study's rounds on another computer by SSH. Not tried on two real computers.
- [x] SWP-1 (2026-12-28), his findings on Sweeps: the search by the limits (`steer.py`; 19 cases, `tools/steer_bench.py`), words, runs per round, folders, columns, the app while a round runs.
