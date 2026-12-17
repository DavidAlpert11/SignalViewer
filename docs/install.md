---
description: "Install Signal Viewer on Windows, Linux or macOS: the installer, the portable package or pip install signalviewer - free, offline, no administrator rights."
---

# Install

Signal Viewer runs on Windows, Linux and macOS. **Nothing needs the internet at run time** – no account, no
telemetry; the map and the 3D terrain work offline too. Once installed, it finds its new versions by itself in a
folder you choose (looking online too is your choice, off by default) - see [Updates](#updates).

=== "Windows"

    From the [latest release](https://github.com/DavidAlpert11/SignalViewer/releases/latest):

    - **`SignalViewer-Setup-X.Y.Z.exe`** – installs for you only, no administrator rights; Start menu,
      *Open with* for data files, an uninstaller.
    - **`…-Windows-x64-portable.zip`** – to run without installing: extract, double-click *Signal Viewer.bat*.

=== "Linux / macOS"

    The **`-portable.7z`** for your system from the
    [latest release](https://github.com/DavidAlpert11/SignalViewer/releases/latest) (macOS: Apple silicon,
    M1 and later). Extract it and run `SignalViewer/SignalViewer`. Or install it with Python.

=== "Python (3.9 or newer)"

    ```bash
    pip install signalviewer                 # every reader and report
    signalviewer                             # the app, in its own window (Windows, macOS)
    signalviewer --browser                   # ... or in the browser
    pip install "signalviewer[desktop]"      # Linux: its own window too (needs GTK or Qt)
    ```

    The package name is one word (`signalviewer`). It installs with no C compiler on Python 3.9 to 3.15
    (Windows, macOS, Linux), and on Windows on ARM with Python 3.11 or newer. A few parts are left out where
    their libraries have no ready-made builds yet, and such a file says so:

    - Python 3.15: HDF5 / MATLAB v7.3 and `.mcap` (h5py, lz4, zstandard) - use Python 3.14 or earlier for them.
    - Windows on ARM: Parquet (pyarrow) - the 64-bit x64 Python from python.org runs there too and has it.

    Not supported: Python 3.8 and older, **32-bit Python on Windows** (numpy, pandas and scipy publish no 32-bit
    builds: install the 64-bit Python), Linux older than glibc 2.28. On those, use a
    [release package](https://github.com/DavidAlpert11/SignalViewer/releases/latest), which needs no Python.

=== "From source"

    ```bash
    git clone https://github.com/DavidAlpert11/SignalViewer.git
    cd SignalViewer && pip install -r requirements.txt && python run.py
    ```

    The first start builds the UI (Node.js LTS needed, about half a minute) – [more below](#run-from-source).

## First start: Windows and macOS warnings

!!! warning "The packages are not code-signed yet, so the first start may be stopped once"

    - **Windows** (*Windows protected your PC*, SmartScreen): *More info* → *Run anyway*. Shown for the
      installer and for `SignalViewer.exe` from the portable package, once per version.
    - **macOS** (*"SignalViewer" cannot be opened* or *is damaged*): macOS marks files that came from
      the internet. Remove the mark from the extracted folder once, in Terminal:
      `xattr -dr com.apple.quarantine /path/to/SignalViewer`, then start `SignalViewer` in it (or
      right-click it → *Open* → *Open*).

## The light install

`pip install signalviewer-lite` (about 350 MB instead of 760) is the core – CSV, MATLAB v5, ArduPilot .bin,
CAN, binary layouts, every plot and analysis, HTML reports. The rest are extras; a file that needs one says which.

| Extra | Adds |
|---|---|
| `[parquet]` | Parquet (also a faster CSV reader) |
| `[hdf5]` | `.h5`, MATLAB v7.3 |
| `[mavlink]` | `.tlog`, live MAVLink |
| `[px4]` | `.ulg` |
| `[ros]` | `.mcap` |
| `[reports]` | PDF, Word, images |
| `[desktop]` | its own window instead of the browser |
| `[all]` | everything |

Both install the same `signalviewer` Python package: install one of them, not both.

**Vector `.blf` and ASAM `.mf4` CAN logs** need the `[can]` extra in either package (python-can and asammdf, LGPL,
about 20 MB more): `pip install "signalviewer[can]"` (or `signalviewer-lite[can]`). The installer and the portable
packages do not carry it; candump, `.asc` (CAN FD too) and CAN CSV open everywhere.

The packages carry the examples without their recordings (1.30.0): the first time you open an example its files
are written to `~/.signalviewer/examples/<version>` - a second or two, once per version, the same recordings as before.

## From scripts

`signalviewer-cli` and `import signalviewer` read and export recordings from scripts. `rec.signal("ATT.Roll")`
finds *ATT.Roll [deg]* (the unit may be left out), and `signalviewer.show(t, {"alt": alt})` sends
arrays from a notebook into the open app. [Command line and Python](command-line.md).

## If the window does not open

**Windows window engine.** The app window uses Microsoft Edge WebView2 (built into Windows 11 and
updated Windows 10). If it is missing (e.g. an old offline Windows 10 LTSC), the app opens in the local
browser instead — still with no internet — says why in the page (and in the log), and stops by itself
5 minutes after its last tab was closed (or a minute after the tab says it is closing; never while a
file is still being read). The portable package unblocks its own DLLs that Windows marked as
downloaded, which used to send it to the browser every time.

The UI is built for Chromium 87 / Firefox 78 and newer (`frontend/vite.config.ts`, `MIN_CHROMIUM` in
`run.py`). An offline computer often keeps an older WebView2: the app then opens in a newer Edge or
Chrome as a window of its own (`--app`, with a profile of its own in `~/.signalviewer/browser-profile`),
else in Firefox, else it shows a message box with what to install (the *Evergreen Standalone
Installer* of the WebView2 runtime). If the page still does not start, the page itself says why
instead of staying blank. **Safe graphics** (`--safe-graphics`, the *Signal Viewer (safe graphics)*
shortcut) draws without the graphics card - for a white or black window on virtual machines, remote
desktop or old drivers; the 3D view still works, drawn by the processor.

## Updates

The app looks for a newer version by itself, offers it, and installs it when you say so. It looks **in a folder**
(e.g. your lab's network share, where the new release's file is simply copied) and, only if you choose it,
**online** on GitHub. Nothing is copied, downloaded or installed until you choose *Update now*.

![A newer version offered in the notice (Update now, Later, Skip this version) beside Settings ▸ Updates](images/73_updates.png)

### The first-start question

The first start of a version that has updates asks once: **How should Signal Viewer look for new versions?**

- **In a folder** (the default) - the folder is filled in when the app can find one (below); you can type another
  or *Browse…*. Empty is allowed.
- **In a folder and online (GitHub)** - also reads the latest published release on GitHub. Shown greyed out, with the
  reason, when `SV_OFFLINE` is set or Settings ▸ Network ▸ *Never use the network* is on.
- **Do not check.**

Closing the question without answering keeps the default (*In a folder*), and it is not asked again. You can change
the answer at any time in **Settings ▸ Updates**.

The folder is filled in with the first of these that exists:

1. the folder the Windows installer was run from (it writes it down when it installs), if that folder still holds a
   Signal Viewer installer;
2. the folder named by the environment variable `SV_UPDATES_DIR`;
3. an `updates` folder inside the [lab folder](#for-a-lab).

### What the folder holds

Only the release's own files, copied as they are from the
[release page](https://github.com/DavidAlpert11/SignalViewer/releases/latest). The app reads the version from the
file's name and takes the highest. Old files may stay. Each kind of installation looks only for its own file:

| This installation | Looks for |
|---|---|
| Windows, installed (Setup) | `SignalViewer-Setup-X.Y.Z.exe` |
| Windows, portable folder (also a folder made by `build.bat portable`) | `SignalViewer-X.Y.Z-Windows-x64-portable.zip` or `.7z` (the `.zip` first when both are there) |
| Linux, portable folder | `SignalViewer-X.Y.Z-Linux-x64-portable.7z` |
| macOS, portable folder | `SignalViewer-X.Y.Z-macOS-arm64-portable.7z` |
| Windows, one file (`build.bat onefile`) | `SignalViewer-Setup-X.Y.Z.exe` (or the Windows portable package) - installed by hand, see below |
| Python package (pip) | any of them - only to learn the version |

A file that is still being copied into the folder is not offered yet: a file counts only once its size has stayed
the same for two seconds and it opens as a complete package.

### Whom the folder trusts

Settings ▸ Updates says which of two ways this copy trusts an update:

- **Verified by signature** - a copy that carries Signal Viewer's release key (built into the packages once the key
  is made). Every release's `latest.json` is signed (`latest.json.sig`, on the release page beside it), and this copy
  offers, copies and installs a version - online or from the folder - only when that signature is valid and the file
  matches the size and checksum (sha256) the signed `latest.json` lists. **A folder without both files offers nothing**
  (Settings ▸ Updates says *installs only signed releases* - copy them from the release page); a changed file or
  `latest.json` is refused. Whoever can write to the folder can then only withhold an update or offer an older signed
  one, not make the computers run something else.
- **Not signed** - a copy without the key (built from source, or before the key existed). Then **a file in the updates
  folder is trusted because of where it is: whoever can write to the folder decides what every computer that uses it
  installs** - and on a computer where Signal Viewer is installed for all users, Windows' administrator prompt will
  then run that file.

The release signature is not Windows or macOS code signing: it proves to Signal Viewer that a release is ours, not
to the operating system (the first start still shows the system's warning). Either way:

- Give **write** access to the folder only to the people who publish new versions; everyone else needs only to read
  it. Do not point the app at a folder anyone can write to (a common "drop" or "temp" share).
- **Copy the release's `latest.json` into the folder too** (it is on the release page beside the files). When it is
  there, a file it describes must match its size and checksum (sha256): a file that does not is not offered
  (Settings ▸ Updates says *not the published release*) and nothing runs. It protects against a damaged or swapped
  file as long as `latest.json` itself is protected the same way, so keep the folder's write access narrow anyway.
- **Looking online too** (*In a folder and online*): when GitHub has the same version, the folder's file must be
  GitHub's own (same size and checksum), else the update is taken from GitHub instead.
- Whatever the source, the file is first copied to `~/.signalviewer/updates/<version>/` on your computer (a folder only
  you can write to), checked there, and only that copy is unpacked or run. Unpacking refuses a package that would
  write outside its folder (`..`, absolute paths, links out of it) or is absurdly large.

Updates start with 1.58.0: it is the first version that updates itself, so every file it is offered is 1.58.0 or later
- an older release is never a target. (The Linux and macOS `.7z` of 1.57.0 and earlier could not be unpacked by the
app anyway.) A `.7z` you pack yourself must be made without 7-Zip's filter for programs (`7z a -t7z -mf=off ...`,
as the release's are): a package the app cannot unpack is not offered, and Settings ▸ Updates says so.

### What you see

- **The version** is always shown beside the app's name in the top row (e.g. `v1.58.0`) and in the window's title.
  A click opens Settings ▸ Updates.
- **A newer version found**: a small notice - *Version 1.58.0 is available (you have 1.57.0).* - with
  **Update now**, **Later** (it is offered again at the next start) and **Skip this version** (not offered again at
  start; *Check now* still shows it). Found online, it also has *What's new* (the release page). A version the release
  marks as required has no *Later* and no *Skip*.
- **Update now** copies the file (or downloads it) to `~/.signalviewer/updates/<version>/` with its progress
  (*Cancel* stops it), and checks it: it must open as a complete package, and a download must match its size and
  checksum (sha256) - otherwise it is deleted and nothing runs. A portable package is then unpacked beside the app's
  folder (still with its progress), so the switch itself takes a moment. If there is unsaved work, the app asks about it first,
  as when you close it (*Cancel* there cancels the update). Then the app closes, the new version is installed, and it
  starts again by itself. In the browser the new version opens in a new tab; you can close the old one. A file
  fetched before (e.g. *Update now*, then *Cancel* at the unsaved-work question) is used again when it is still
  complete. After the new version has started well, the files of older versions in `~/.signalviewer/updates/` are
  removed.
- **If the update fails**, the version you had is put back and started, and a message says what happened and what to
  do, with **Try again** (the file is kept for that - until you close the message, or for a week); the details are in
  `~/.signalviewer/logs/update.log`. Every path the notice shows has **Copy** and **Open folder** beside it. A good
  update is said too, a few seconds after the new version opened.
- **If the update is interrupted** (the computer switched off half-way), nothing is left half-done: the next login or start finishes it, or puts the version you had back, by itself, and says which.
- **If someone else uses the folder** (another Windows user runs the same portable folder, or a program holds one of
  its files open), the app tries for a few seconds, then starts the version you had and says calmly: *the update will be
  installed the next time Signal Viewer starts and nobody else is using this folder*. It is: at the next start, before
  the window opens. It is tried at most once per start and three times in all; then Settings ▸ Updates says so with
  *Try again*. Until then Settings ▸ Updates shows the waiting update with *Cancel the update*.
- **Settings ▸ Updates** shows your version and the kind of installation, the same three choices and the folder,
  when the app last checked, what was wrong with the folder (it does not exist, it was not reachable, it holds no
  Signal Viewer package, its newer package cannot be installed by this version), and **Check now** - which looks at once and says the result even when there is nothing new.
  *Help ▸ Check for updates…* and `Ctrl+K` ▸ *Check for updates* do the same.

### The check is rare and never slows the app

The automatic check runs in the background, a few seconds after the start, **at most once a day**; the window never
waits for it. Between checks the app remembers what the last one found, so a version offered yesterday is offered
again at today's start without looking. A folder (or network share) that does not answer is given at most 3 seconds
(plus the two seconds that tell a complete file from one still being copied) and nothing is shown - no message, no
popup; Settings ▸ Updates says *The folder was not reachable* with the time. After three such failures in a row the
app looks only once a week, until it finds the folder again or you change the folder or the choice (that makes a
check due at once). *Check now* always looks at once. Online the app reads one small file from GitHub
(`latest.json` of the latest *published* release - a draft is never offered), also with a 3-second limit.

### How each kind of installation updates

| Installation | How it updates |
|---|---|
| Windows, installed (Setup) | The app copies its folder to `<folder>.old`, runs the local copy of the new Setup silently over the installed folder - for the current user, or for all users when it was installed for all users - checks that the new version runs, and starts it. If Setup fails halfway or the new version does not run, the copy is put back and the version you had starts. The copy is removed once the new version has started well. The desktop and Start-menu shortcuts stay. |
| Windows, installed for all users (*Program Files*) | The same; the notice says beforehand that **Windows will ask for an administrator's approval** - Windows' own prompt when the update runs. Declined, the version you had starts again and the message names the new Setup (to run as administrator yourself, with *Copy* and *Open folder*). |
| Windows portable, Linux, macOS | The app unpacks the new package beside its folder; a small helper, started from outside the app's folder, waits for the app to close, swaps the two folders and starts the new version. A `lab` folder you put inside the app's folder is moved into the new one, and a desktop shortcut keeps working. The old folder stays as `<folder>.old` until the new version has started well, then it is removed. A folder made by `build.bat portable` updates the same way and becomes the portable package (it then starts with *Signal Viewer.bat*; run *Create desktop shortcut.bat* once for a new shortcut). On macOS the app copies (or downloads) the update itself, so macOS does not mark it as coming from the internet and the new version starts without the Gatekeeper warning - every build checks this on a macOS machine. |
| Windows one file (`build.bat onefile`), a build the app does not recognise, or a portable folder you cannot write to | *Update now* copies the new file to this computer and the notice says where it is and what to do (run the Setup, or extract the package into a folder you can write to), with *Copy* and *Open folder*. |
| Python package (pip) | Nothing is downloaded: the notice shows the command to run - `pip install -U signalviewer` (or `pip install -U signalviewer-lite`) - with a *Copy* button. Then start the app again. |
| From source (`run.py`) | Never checks: update it with git. |

### Environment variables

- `SV_UPDATES_DIR=<folder>` - fills in the updates folder (for a computer or a login script).
- `SV_NO_UPDATES=1` - no question and no checking at all, for computers whose administrator installs new versions.
- `SV_OFFLINE=1` - nothing is read from the network; the online choice is shown greyed out. An offer found online
  before is then neither shown nor downloaded.

Online, the app sends nothing but the request for `latest.json` (and, at *Update now*, for the file), to GitHub over
https only; the request names the app and its version (`SignalViewer/1.58.0`), as any download does.

### At a release - the routine for whoever looks after the folder

1. **Publish the GitHub release.** The build already attached every file and `latest.json` (what the online check
   reads - never written by hand). Until it is published, nobody is offered the version online.
2. **Copy the new file(s) for your computers into the network folder**, as they are on the release page - e.g.
   `SignalViewer-Setup-1.58.0.exe` for installed Windows computers, the `-Windows-x64-portable.zip` for portable ones,
   the `-portable.7z` for Linux or macOS.

3. **Copy `latest.json` and `latest.json.sig` from the release page into the folder as well** (they replace the
   previous ones) - the computers then check each file against them, and a copy with the release key installs nothing
   without them (see [Whom the folder trusts](#whom-the-folder-trusts)).

Old files may stay; the app takes the highest version. Nothing else: no script, nothing to install on the server. The
app only reads the folder - it never writes to it. Only the people doing this routine should be able to write to it.

### A lab's setup

1. **One folder on a share**, e.g. `\\server\tools\SignalViewer`, that every computer can read. Copy the release's
   files into it (as above).
2. **Installed**: each user double-clicks `SignalViewer-Setup-X.Y.Z.exe` straight from that folder. It installs on
   the local computer, for that user only (`%LOCALAPPDATA%\Programs\Signal Viewer`), with no administrator rights.
   Many users may run it at the same time - the folder is only read. The installer writes down the folder it was run
   from, so the first-start question already offers it; *OK* is all a user does.
3. **Portable**: extract the `.zip` to a local folder (not on the share - the app always runs from the local
   computer), and run *Create desktop shortcut.bat* once. Point the app at the share with `SV_UPDATES_DIR`, or put an
   `updates` folder in the [lab folder](#for-a-lab), or type the folder in the first-start question.

From then on, copying the next release's file into the folder is all it takes: every computer offers the update at
its next check.

## For a lab

One install per computer, every student under their own login - and the lecturer's templates and settings on all of
them, without importing anything on each account.

1. **Install as usual**: the portable package (no administrator rights; also from a network share) or the installer.
   Each student's own work, settings and templates stay in their own `~/.signalviewer`, as on any computer.
2. **Make a lab folder** with what every student should get:
    ```
    lab/
      templates/        the lab's templates (.json, as Templates ▸ Export… writes them)
      study_templates/  the lab's Sweeps studies (.svstudy.json, as File ▾ ▸ Save the study as a template writes them)
      structures/       message structures (.svmsg.json) and decoding templates (.svdecode.json)
      examples/         the lab's own data files - the course's examples, homework files
      updates/          the release's files for new versions (offered as the updates folder, see Updates)
      settings.json     default settings, e.g. {"lang": "he", "uiScale": 1.25, "offlineOnly": true}
    ```
   Every part is optional: a lab folder may hold only what you need.
   `settings.json` takes the same keys as `~/.signalviewer/ui_settings.json` - the easiest way is to set the app up
   on one account and copy the keys you want from that file. For [updates](#updates) the keys are `updatesMode`
   (`"folder"`, `"folder+online"` or `"off"`) and `updatesFolder`; `"updatesAsked": true` also skips the
   first-start question.
3. **Put it where the app finds it** - either beside the app (beside *Signal Viewer.bat* in the portable package and
   the installed folder, or beside `run.py`), or anywhere at all, named by the environment variable
   **`SV_LAB_DIR`** (a network share works: `setx /M SV_LAB_DIR \\server\course\lab` by an administrator once per machine,
   or `set` in the lab's login script).

What the students see:

- The lab's templates are in the template library with the built-in ones, read-only: a student opens them and can
  make a copy of their own, but cannot change or delete the lab's (the app never writes into the lab folder). A
  student's own template of the same name (file) is used instead of the lab's.
- The lab's study templates are in Sweeps ▸ *From a template ▾*, marked *(lab)*; the lab's structures and decoding
  templates are in the Messages panel's library, marked *lab* (a decoding template is offered for every file that has
  its signals); the lab's `examples/` folder is **Lab files** in the Open dialog's places. All read-only.
- The lab's settings are the defaults: whatever a student changes is theirs and wins. Settings ▸ *Lab folder* (at
  the end) shows the folder in use and what it gives.
- New versions: with an `updates` folder in the lab folder, the first-start question offers it (unless the installer
  was run from a folder that holds the Setup - that one comes first). The lecturer copies each release's file there;
  every computer offers the update at its next check. See [A lab's setup](#a-labs-setup).
- No lab folder: nothing changes.

**For the projector:** Settings ▸ Look ▸ **Presenter view** (or `Ctrl+K` ▸ *Presenter view*) makes the text and
the time plots' lines larger in one switch - at 1024×768 the back row can read the axes. It changes only how things
are drawn: the work, its line widths and the report stay as they are.

## For developers

### Building the packages

**Nothing needs the internet at run time.** The installer, the portable folder and the single
file contain Python, every library, the UI with its fonts, the report assets and the icon.
Verified by running the built app with no network interface at all.

Build commands (Windows unless said):

- `build.bat installer` → `dist\SignalViewer-Setup-1.58.0.exe`  
  **Recommended.** One file; installs for the current user (no admin), Start-menu and desktop icons, *Open with* for data files, uninstaller
- `build.bat portable` → `dist\SignalViewer-portable.zip`  
  Unzip anywhere and run `SignalViewer.exe` (fast start)
- `build.bat onefile` → `dist\SignalViewer.exe`  
  A single file to copy; starts a few seconds slower (it unpacks itself each time)
- `build_windows_portable.bat` (**Windows**) / `python tools/make_windows_portable.py` → `dist\SignalViewer-Windows-portable.7z`  
  **Windows portable build on a Windows PC**: double-click the `.bat` (needs Python 3.8+ with pip and internet, once, only to build). Downloads the official embeddable Python + the Windows builds of the libraries; the result needs no Python and no internet. **7z** (about 80 MB instead of 126 MB as zip): made with 7-Zip when installed, else with the py7zr library fetched once; Windows 11 opens .7z in Explorer, Windows 10 needs 7-Zip. `--format zip` for a zip, `--keep-folder` keeps the assembled folder, `--clean` forces a fresh download, `--build-ui` rebuilds the web UI first (Node.js; done automatically when the UI sources are newer than the built UI)
- `tools/make_windows_portable.sh` (Linux/macOS) → `dist/SignalViewer-Windows-portable.7z`  
  Builds the same Windows package **without a Windows PC** (runs the same Python builder; options are passed on)
- `build.bat wheels` → `wheels\`, `frontend\dist`  
  On a connected PC: downloads the libraries and builds the UI once (Node.js needed), so the build itself can run on an offline PC

The installer needs Inno Setup 6 on the BUILD PC only (free).

**Ready-made packages** (no Python and no installation needed, except the Windows installer itself) are built by the GitHub
Actions workflow in `.github/workflows/build.yml` for Windows (x64: the installer, a portable `.zip` and `.7z`), Linux (x64) and macOS (Apple silicon):
run it manually (*Actions → build → Run workflow*) and download them from the run's artifacts, or push a
tag such as `v1.0.0` to also get a draft Release with every file and a "which file?" note. Windows: the embeddable-Python
package described above; Linux / macOS: the PyInstaller folder (`SignalViewer.spec`) - extract it and run
`SignalViewer/SignalViewer`.

Build it yourself: `build.bat` (Windows) or `./build.sh` (Linux / macOS) → `dist/SignalViewer[.exe]` - with Node.js
installed: the UI is not kept in git, so the script builds it first.

### Run from source

```bash
pip install -r requirements.txt
python run.py              # native window (pywebview), or the browser if pywebview is missing
python run.py --browser    # always use the browser
python run.py flight.bin   # open files (or a .svsession) - in the app that is already running, if there is one
```

The built UI (`frontend/dist`) is not kept in git - the installer, the portable package and
`pip install signalviewer` carry it. From the source folder, `run.py` builds it once by itself on the first
start - Node.js (LTS) needed - and again whenever the UI code is newer than that build (after a pull, a patch
or an edit); the next start sees it is current and starts at once. `python run.py --build` forces a build,
`--no-build` (or `SV_NO_BUILD=1`) never builds. Without Node.js it says so (and shows the last build, if
there is one). For working on the UI:

```bash
python run.py --port 8765 --no-open   # backend
cd frontend
npm install
npm run dev      # dev server with hot reload, proxies /api to port 8765
npm run build    # builds frontend/dist (not in git)
```

Tests:

```bash
python -m pytest backend/tests          # ~2,850 server tests (incl. damaged copies of every format)
pip install -r requirements-dev.txt && python -m playwright install chromium
python -m pytest tests/e2e              # ~910 browser tests, the whole suite in one run (~30 min)
python -m pytest tests/e2e/test_features.py    # or one file: one test per catalog feature
cd backend && mypy --config-file ../pyproject.toml app svcore signalviewer   # type check
python tools/benchmark.py big.csv       # performance against the targets (results in docs/)
python tools/benchmark.py --synthetic   # the plot / offset / memory / live benchmarks, on generated data
```
