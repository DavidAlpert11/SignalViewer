---
description: "Managing Signal Viewer's versions and updates on a lab's computers: which file goes where, the updates folder, the steps at every release, online or offline, turning updates off, and what to do when something goes wrong."
---

# Managing versions and updates

This page is for the person who looks after the lab's computers. It is meant for a training session and for sharing
by link: everything you need is here. (Hebrew: [ניהול גרסאות ועדכונים](updates.he.md). Inside the app: Help ▸ Updates ▸
*Updates and versions - how it works…*)

## In one minute

1. Signal Viewer (1.58.0 and later) **looks for a newer version by itself**, at most once a day, in **one folder** you
   choose - usually a network share.
2. **You** copy each new release's file into that folder. That is the only regular job.
3. Each computer **offers** the new version in a small notice. **Nothing is installed until the user clicks Update
   now.**
4. The update installs itself and the app starts again. If anything fails, the old version comes back.
5. Looking **online** (GitHub) is a choice, off by default. The app never sends anything else.

| The release page on GitHub | → | The updates folder (a network share) | → | Each computer |
|---|---|---|---|---|
| the files and `latest.json` | **you copy** | e.g. `\\server\tools\SignalViewer` - you write, everyone reads | **reads** | offers the update; the user clicks *Update now* |

## Which file for which computer

All files are on the [release page](https://github.com/DavidAlpert11/SignalViewer/releases/latest). `X.Y.Z` is the
version, e.g. `1.58.0`.

| Computer | The file | Where the app is installed | Where each user's settings and work are |
|---|---|---|---|
| Windows, installed for one user (the usual) | `SignalViewer-Setup-X.Y.Z.exe` | `%LOCALAPPDATA%\Programs\Signal Viewer` - no administrator rights | `%USERPROFILE%\.signalviewer` |
| Windows, installed for all users | the same `SignalViewer-Setup-X.Y.Z.exe`, choosing *Install for all users* (needs an administrator) | `C:\Program Files\Signal Viewer` | each user's own `%USERPROFILE%\.signalviewer` |
| Windows, portable (no installation) | `SignalViewer-X.Y.Z-Windows-x64-portable.7z` | any **local** folder the user can write to, e.g. `C:\Tools\SignalViewer`; started with *Signal Viewer.bat* | `%USERPROFILE%\.signalviewer` |
| Linux | `SignalViewer-X.Y.Z-Linux-x64-portable.7z` | any local folder the user can write to; started with `SignalViewer/SignalViewer` | `~/.signalviewer` |
| macOS (Apple silicon, M1 and later) | `SignalViewer-X.Y.Z-macOS-arm64-portable.7z` | any local folder the user can write to | `~/.signalviewer` |
| Windows, one file (`build.bat onefile`, built by you) | updated by hand: the app copies the new Setup and says where it is | where you put the `.exe` | `%USERPROFILE%\.signalviewer` |
| Python package | `pip install signalviewer` | the Python environment | `~/.signalviewer` - no updates folder applies: it looks online (if chosen) and shows the command `pip install -U signalviewer`; it never runs pip itself |
| From source (`run.py`) | `git clone` | the clone | `~/.signalviewer` - never checks for updates; update it with `git pull` |

- A computer looks only for **its own kind** of file: an installed Windows computer takes only the Setup, a portable
  one only the portable package. Copy into the folder the file(s) for the kinds your lab uses.
- Settings and work stay in the user's `.signalviewer` folder. An update never touches them; uninstalling keeps
  them too.

## Setting up once

### 1. Make the updates folder

- **A folder on a network share** that every computer can **read**, e.g. `\\server\tools\SignalViewer`.
- **Only the people who publish new versions may write to it.** Everyone else: read only. (Why: see
  [Security in plain words](#security-in-plain-words).) Never use a common "drop" or "temp" share.
- Nothing is installed on the server and there is no script: the folder holds only files copied from the release page.
- The app only reads the folder. It never writes to it.

### 2. Tell each computer where the folder is

Use **one** of these (the app takes the first one it finds):

| Way | How | Best for |
|---|---|---|
| Run the installer from the folder | Each user double-clicks `SignalViewer-Setup-X.Y.Z.exe` **in the share**. The installer writes down the folder it ran from. | Installed Windows computers - the simplest |
| The variable `SV_UPDATES_DIR` | `setx /M SV_UPDATES_DIR \\server\tools\SignalViewer` (an administrator, once per computer), or in the login script. Linux / macOS: `export SV_UPDATES_DIR=...` in the profile. | Portable packages, Linux, macOS, many computers |
| The lab folder's `updates` | An `updates` folder inside the [lab folder](install.md#for-a-lab) (`SV_LAB_DIR`) | Labs that already use a lab folder |
| Type it | In the first-start question, or later in Settings ▸ Updates (*Browse…* works too) | One computer |

A lab folder's `settings.json` can also set the choice for everyone: `"updatesMode": "folder"`,
`"updatesFolder": "\\\\server\\tools\\SignalViewer"`, and `"updatesAsked": true` to skip the question.

### 3. Install Signal Viewer on each computer

- **Installed (Windows):** each user double-clicks the Setup straight from the share. It installs on the local computer,
  for that user only, without administrator rights. Many users may run it at the same time.
- **Portable:** extract the package to a **local** folder (not on the share - the app always runs from the local
  computer). On Windows run *Create desktop shortcut.bat* once.

### 4. What a new user sees at the first start

One question: **How should Signal Viewer look for new versions?**

| Answer | What it means |
|---|---|
| **In a folder** (the default) | Looks only in the updates folder. The folder is already filled in when the computer knows it (step 2). |
| **In a folder and online (GitHub)** | Also reads the latest published release on GitHub. Greyed out when the computer is set to stay offline. |
| **Do not check** | Never looks. |

Closing the question without answering keeps the default (*In a folder*). It is asked once; the answer can be changed
any time in **Settings ▸ Updates**.

### Checklist

| Check | Done |
|---|---|
| The share exists; every user can read it; only the publishers can write to it | |
| The release's file(s) for your kinds of computers and `latest.json` are in it | |
| Each computer knows the folder (installer from the share, `SV_UPDATES_DIR`, the lab folder, or typed) | |
| On one computer: Settings ▸ Updates shows the folder, and *Check now* says *You have the latest version* | |

## At every release

### What you do

Wait until the release's build on GitHub is green. Then:

1. **See that the release is out.** The build first shows the packages as a *preview* (nobody is offered it), and when every test passed it publishes the
   same files as the release by itself. A test failed: it stays a preview, and the fix gets a new number.
2. **Copy the new file(s) into the updates folder**, exactly as they are on the release page:
    - `SignalViewer-Setup-X.Y.Z.exe` for installed Windows computers;
    - `SignalViewer-X.Y.Z-Windows-x64-portable.7z` for portable Windows computers (the release has no `.zip` any more;
      the portable copies you have take the `.7z` by themselves, 7-Zip or not);
    - `SignalViewer-X.Y.Z-Linux-x64-portable.7z` / `SignalViewer-X.Y.Z-macOS-arm64-portable.7z` for Linux / macOS.
3. **Copy `latest.json` and `latest.json.sig`** from the release page into the folder too (they replace the old
   ones). The computers check each file against `latest.json`; a copy that carries the release key installs nothing
   from the folder without a valid `latest.json.sig` (see [Signed releases](#signed-releases)). A release made before
   the key existed has no `.sig` - then `latest.json` alone.

That is all. **Old files may stay** - the app takes the highest version from the file names. Never rename a file and
never edit `latest.json` (a signed one would no longer match its signature, and the folder would offer nothing).

### A required update

A release can be **required**: the notice then offers *Update now* without *Later* or *Skip this version*. To make one,
the owner writes a line that starts with **Required update** in the version's section of `CHANGELOG.md` before he
tags (e.g. `**Required update** - fixes a fault every lab must have`); the release build then writes
`"required": true` into `latest.json` (`tools/make_latest_json.py --changelog`). Nothing else marks a release required.
The app honours it online and from the folder's copy of `latest.json` - from the folder only when that `latest.json`
is of the same version, lists the file, and is trusted the way the folder is: signed, on a copy with the release key;
otherwise when the file matches its size (and, before installing, its checksum).

### What each user sees and does

1. At the next start (a few seconds after it) - or at the daily check - a small notice appears: *Version X.Y.Z is
   available (you have …)*.
2. The user chooses:
    - **Update now** - installs it (below);
    - **Later** - asked again at the next start;
    - **Skip this version** - not offered again at start (*Check now* still shows it).
3. During the update: the file is copied to the computer with its progress (*Cancel* stops it) and checked; unsaved
   work is asked about first, as when closing the app; then the app closes, the new version is installed and starts by
   itself. It usually takes a minute or two - most of it is copying a few hundred MB from the share. The notice says
   so before *Update now*: **do not start Signal Viewer meanwhile**. On an installed computer a small window,
   *Signal Viewer - updating*, stays on screen until the new version opens.
4. A few seconds after the new version opens, a message says *Signal Viewer was updated to version X.Y.Z*.

On a computer installed **for all users**, the notice says beforehand that **Windows will ask for an administrator's
approval**.

![A newer version offered in the notice (Update now, Later, Skip this version) beside Settings ▸ Updates](images/73_updates.png)

### How to confirm a computer updated

- **The version** beside the app's name in the top row (e.g. `v1.58.0`) and in the window's title.
- **Help ▸ About Signal Viewer**: the version, the kind of installation, where it is installed, how it looks for
  updates and when it last checked.
- **Settings ▸ Updates**: the same, the folder's problem if there is one, when the next check is, and *Check now*.
- The log: `~/.signalviewer/logs/update.log` (Windows: `%USERPROFILE%\.signalviewer\logs\update.log`).

## Online, folder only, offline

| Choice | What the app reads | What it sends | Good for |
|---|---|---|---|
| **In a folder** (default) | the updates folder: file names and sizes, `latest.json`, and the new file at *Update now* | nothing - it only reads the share | most labs |
| **In a folder and online** | the folder, and one small file from GitHub (`latest.json` of the latest **published** release); the file itself from GitHub at *Update now* | only those requests, to GitHub over https, naming the app and its version (`SignalViewer/1.58.0`) | computers with internet and no share |
| **Do not check** | nothing | nothing | computers where the administrator installs versions |

- **Air-gapped labs:** use *In a folder*. Bring the release's files on approved media and copy them into the folder.
  To make sure nothing is ever read from the network, set `SV_OFFLINE=1` on the computers (or Settings ▸ Network ▸
  *Never use the network*): the online choice is then greyed out.
- The check runs in the background and never slows the app: a share that does not answer is given 3 seconds and
  nothing is shown; Settings ▸ Updates says *The folder was not reachable*. After three such failures in a row the app
  looks only once a week, until the folder answers again (Settings ▸ Updates shows *Next check* and says so).

## Turning it off - and on again

| Level | Turn off | Turn on again |
|---|---|---|
| One user | Settings ▸ Updates ▸ **Do not check** | Settings ▸ Updates ▸ **In a folder** (and the folder) |
| One computer, every user | set `SV_NO_UPDATES=1` (e.g. `setx /M SV_NO_UPDATES 1`): no question and no checking at all | remove the variable (`reg delete "HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Environment" /v SV_NO_UPDATES /f`, or System Properties ▸ Environment Variables) and start the app again |
| No network at all | `SV_OFFLINE=1`, or Settings ▸ Network ▸ *Never use the network* - the folder still works | remove the variable / clear the setting |

Changes to variables take effect at the app's next start.

**A required version.** A release whose `latest.json` marks it as required is offered without *Later* and *Skip*. This
works for computers that look online; in the folder, every offer can be postponed. The release build does not mark
releases as required. Even a required version is installed only when the user clicks *Update now* - nothing is
installed without the user.

## Security in plain words

- **The folder is trusted because of who can write to it.** Whoever can put a file there decides what every computer
  that uses it installs - and on a computer installed for all users, Windows' administrator prompt will then run that
  file. So write access must be narrow: only the people who publish versions.
- **`latest.json` beside the files** lists each file's size and checksum (sha256). When it is there, a file that does
  not match it is not offered (Settings ▸ Updates says *not the published release*) and nothing runs. It protects
  against a damaged or swapped file - as long as `latest.json` itself is protected the same way.
- **Every update is checked on the computer first.** The file is copied to `~/.signalviewer/updates/<version>/`
  (a folder only that user can write to), checked there, and only that copy runs. A download from GitHub must match
  its checksum. A package that would write outside its own folder is refused.
- **Looking online too:** when GitHub has the same version, the folder's file must be GitHub's own, else the update is
  taken from GitHub.
- The packages are not code-signed, so Windows and macOS may warn at the first start of a version installed by hand
  ([what to do](install.md#first-start-windows-and-macos-warnings)). An update installed by the app does not show the
  macOS warning.

### Signed releases

A release can be **signed**: beside `latest.json` it has `latest.json.sig` - one line, the Ed25519 signature (base64)
of `latest.json`'s exact bytes, made with the project's private key. The public keys a copy trusts are built into
every package (`backend/svcore/update_keys.json`; a list, so a key can be replaced). Settings ▸ Updates says which
way this copy works:

- ***Updates are verified by signature*** - the copy carries a key. It offers, copies and installs a version only
  when the release's `latest.json` carries a valid signature by one of its keys and the file matches the size and
  checksum (sha256) that `latest.json` lists - online (it reads `latest.json.sig` beside `latest.json`) and in the
  folder (both files must be in the folder, and of that version). A folder without them offers nothing and Settings
  ▸ Updates says so; a changed file or `latest.json` is refused. *Try again* and an update waiting for the next start
  check the kept file against the signed `latest.json` kept with it.
- ***Updates are not signed in this copy*** - no key (built from source, or before the key was made). Then a file is
  trusted by the release's checksum (when `latest.json` is in the folder) and by the folder it is in.

**1.58.0 carries no key yet**: its copies work the second way, and its release has no `latest.json.sig`. Signing starts
with the first release after the owner makes the key.

**The owner, once** (on his own computer, never in CI - the tool refuses there):

1. `python tools/make_signing_key.py` - adds the public key to `backend/svcore/update_keys.json` and prints the
   private key (64 hexadecimal characters) once.
2. Paste the private key into the repository secret **`SV_UPDATE_SIGNING_KEY`** (GitHub ▸ Settings ▸ Secrets and
   variables ▸ Actions ▸ New repository secret) and keep a copy offline (a password manager). It is never written to a
   file of the repository.
3. Commit `update_keys.json`. Every package built from then on carries the key and accepts only signed releases.

**At every release** nothing changes for him: the tag's build writes `latest.json`, signs it
(`tools/sign_latest.py --release`, checked with the app's own verifier and an independent one) and attaches
`latest.json.sig` to the release. The build **fails** - nothing is published - when the packages carry a key and
the secret is missing, or the secret's key is not in `update_keys.json`. Whoever looks after the folder copies
`latest.json.sig` with `latest.json` (step 3 above).

**Replacing the key** (or a leaked one): run the tool again (it adds a new key; the old one stays, so copies already
installed still accept the next release), set the secret to the new private key, release. Remove the old public key
from `update_keys.json` a few releases later - at once for a leaked key.

The signature is not Windows or macOS code signing: it proves to Signal Viewer that a release is the project's, not to
the operating system.

## When something goes wrong

Look first at **Settings ▸ Updates** on that computer: it shows the choice, the folder, when it last checked and what was
wrong with the folder.

| Symptom | Likely cause | What to do |
|---|---|---|
| Nothing is offered | The choice is *Do not check*, or `SV_NO_UPDATES` is set; no folder; the file is for another kind of computer (e.g. only the portable `.7z` for installed computers); the version is not newer; the user skipped it; the check already ran today | Fix the choice / folder; copy the right file; click *Check now* (it also shows a skipped version) |
| *The folder was not reachable* | The share is offline, the VPN is off, or the user has no read permission | Open the folder in the file manager as that user; fix access; *Check now* |
| *No Signal Viewer package in this folder* | A file was renamed, or only another kind's file is there | Copy the file exactly as on the release page |
| *The newer file in this folder is not the published release* | The file does not match `latest.json` beside it: a damaged copy, a swapped file, or the `latest.json` of another release | Copy the file and `latest.json` again from the same release page |
| *The newer package in this folder cannot be installed by this version* | A `.7z` you packed yourself with 7-Zip's filters | Use the release's own file |
| *The newer file in this folder is not complete* | It is still being copied, or the copy is damaged (it does not open as a whole package) | Wait a few minutes and *Check now*; if it stays, copy the file again from the release page |
| The administrator prompt was declined | On an all-users installation Windows asks for approval | The old version starts again; the message names the new Setup: run it as administrator, or approve next time |
| *The update will be installed the next time Signal Viewer starts and nobody else is using this folder* | Another user runs the same portable folder, or a program holds one of its files open | Close Signal Viewer everywhere it runs from that folder; it installs at the next start (up to three tries, then *Try again* in Settings ▸ Updates; *Cancel the update* is there too) |
| The computer was switched off (or the power failed) during an update | The update was interrupted halfway | Nothing to do: at the next start the app finishes or undoes it and says which version runs (`update.log` has the steps) |
| Signal Viewer was started during an update and says *An update of Signal Viewer is being installed* | The update is still running (Setup is replacing the app's folder) | Nothing to do: it opens by itself when the update ends, with any files you tried to open; this start ended without touching the folder |
| The update failed and the old version came back | Something went wrong while installing; the old version was put back | Read the message; *Try again* (the file is kept for a week); send `update.log` with Help ▸ *Copy error details* if it fails again |
| A computer stays on an old version | It runs 1.57.0 or older (they cannot update themselves); updates are off; the user always clicks *Later*; the app is never restarted (the check runs after a start, at most once a day) | 1.57.0 and older: install 1.58.0 once by hand. Otherwise check Settings ▸ Updates there |
| You need an older version back | The app never offers an older version | Installed: run the older Setup from the release page. Portable: extract the older package into a new folder. Remove the newer file from the updates folder (or *Skip this version*) so it is not offered again |

**The logs** (Windows: under `%USERPROFILE%`):

- `~/.signalviewer/logs/update.log` - every update step;
- `~/.signalviewer/logs/signalviewer.log` - the app;
- Help ▸ *Copy error details* copies what a report needs.

## Questions trainees ask

**Does it update by itself, without asking?**
No. It only looks and offers. Nothing is copied or installed until the user clicks *Update now*.

**Can I force users to update?**
Not from the folder: every offer has *Later*. A release marked as required (online) has no *Later* and no *Skip*. To
control versions centrally, set `SV_NO_UPDATES=1` and install the versions yourself.

**What about computers with 1.57.0 or older?**
They cannot update themselves. Install 1.58.0 once by hand (run the Setup from the share, or extract the portable
package); from then on they update themselves.

**Can the folder hold several versions?**
Yes. Old files may stay; the app takes the highest version of its own kind. Delete old ones only to save space.

**How much disk space does an update need?**
A package is a few hundred MB. During an update the computer holds the copied package and a copy of the old version,
so allow about three times the app's size for a few minutes. Both are removed once the new version has started well.

**What is deleted?**
On the computer: the old version's copy (`<folder>.old`) and the copied packages of older versions in
`~/.signalviewer/updates/`, once the new version starts well; a copied package that was never installed is removed after
a week. Never deleted: anything in the updates folder, the user's settings and work in `.signalviewer`, and the lab
folder.

**What if a file is copied into the folder while users check?**
A file still being copied is not offered: it counts only once its size has stayed the same for two seconds and it opens
as a complete package.

**Do users need administrator rights?**
No, for the usual installation (one user) and for portable packages. Only an installation for all users asks Windows
for an administrator's approval at each update.

**How do I see what a computer has?**
Help ▸ About Signal Viewer, or the version in the top row.

More technical detail: [Install ▸ Updates](install.md#updates) and [Known limitations](limitations.md).
