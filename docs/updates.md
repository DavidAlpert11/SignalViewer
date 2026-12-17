---
description: "Managing Signal Viewer's versions and updates on a lab's computers: which file goes where, the updates folder, the steps at every release, online or offline, turning updates off, and what to do when something goes wrong."
---

# Managing versions and updates

This page is for the person who looks after the lab's computers. It is meant for a training session and for sharing
by link: everything you need is here. (Hebrew: [ניהול גרסאות ועדכונים](updates.he.md). Inside the app: Help ▸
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
| Windows, portable (no installation) | `SignalViewer-X.Y.Z-Windows-x64-portable.zip` | any **local** folder the user can write to, e.g. `C:\Tools\SignalViewer`; started with *Signal Viewer.bat* | `%USERPROFILE%\.signalviewer` |
| Linux | `SignalViewer-X.Y.Z-Linux-x64-portable.7z` | any local folder the user can write to; started with `SignalViewer/SignalViewer` | `~/.signalviewer` |
| macOS (Apple silicon, M1 and later) | `SignalViewer-X.Y.Z-macOS-arm64-portable.7z` | any local folder the user can write to | `~/.signalviewer` |
| Windows, one file (`build.bat onefile`, built by you) | updated by hand: the app copies the new Setup and says where it is | where you put the `.exe` | `%USERPROFILE%\.signalviewer` |
| Python package | `pip install signalviewer` | the Python environment | `~/.signalviewer` - the app shows the command `pip install -U signalviewer`; it never runs pip itself |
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

1. **Publish the GitHub release** (the build prepared it as a draft, with every file and `latest.json` attached). Until
   it is published, nobody is offered the version online.
2. **Copy the new file(s) into the updates folder**, exactly as they are on the release page:
    - `SignalViewer-Setup-X.Y.Z.exe` for installed Windows computers;
    - `SignalViewer-X.Y.Z-Windows-x64-portable.zip` for portable Windows computers;
    - `SignalViewer-X.Y.Z-Linux-x64-portable.7z` / `SignalViewer-X.Y.Z-macOS-arm64-portable.7z` for Linux / macOS.
3. **Copy `latest.json`** from the release page into the folder too (replace the old one). If the release has
   `latest.json.sig`, copy it as well (see [Signed releases](#signed-releases)).

That is all. **Old files may stay** - the app takes the highest version from the file names. Never rename a file and
never edit `latest.json`.

### What each user sees and does

1. At the next start (a few seconds after it) - or at the daily check - a small notice appears: *Version X.Y.Z is
   available (you have …)*.
2. The user chooses:
    - **Update now** - installs it (below);
    - **Later** - asked again at the next start;
    - **Skip this version** - not offered again at start (*Check now* still shows it).
3. During the update: the file is copied to the computer with its progress (*Cancel* stops it) and checked; unsaved
   work is asked about first, as when closing the app; then the app closes, the new version is installed and starts by
   itself. It usually takes a minute or two - most of it is copying a few hundred MB from the share.
4. A few seconds after the new version opens, a message says *Signal Viewer was updated to version X.Y.Z*.

On a computer installed **for all users**, the notice says beforehand that **Windows will ask for an administrator's
approval**.

![A newer version offered in the notice (Update now, Later, Skip this version) beside Settings ▸ Updates](images/73_updates.png)

### How to confirm a computer updated

- **The version** beside the app's name in the top row (e.g. `v1.58.0`) and in the window's title.
- **Help ▸ About Signal Viewer**: the version, the kind of installation, where it is installed, how it looks for
  updates and when it last checked.
- **Settings ▸ Updates**: the same, the folder's problem if there is one, and *Check now*.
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
  looks only once a week, until the folder answers again.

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

<!-- SEC2: verify against the merged code -->

A release can also be **signed**: beside `latest.json` it has `latest.json.sig`, an Ed25519 signature made with the
project's private key.

- When the app has the project's **public key built in**, it accepts an update **only with a valid signature** - online
  and in a folder. A file in the folder without a matching `latest.json` and `latest.json.sig` is then not offered,
  even if someone could write to the folder.
- So at every release copy **both** `latest.json` and `latest.json.sig` into the folder.
- The key is created once by the project's owner (`tools/make_signing_key.py`); the private key is kept as a GitHub
  secret and the release build signs with it. You never handle the key.

## When something goes wrong

Look first at **Settings ▸ Updates** on that computer: it shows the choice, the folder, when it last checked and what was
wrong with the folder.

| Symptom | Likely cause | What to do |
|---|---|---|
| Nothing is offered | The choice is *Do not check*, or `SV_NO_UPDATES` is set; no folder; the file is for another kind of computer (e.g. only the portable `.zip` for installed computers); the version is not newer; the user skipped it; the check already ran today | Fix the choice / folder; copy the right file; click *Check now* (it also shows a skipped version) |
| *The folder was not reachable* | The share is offline, the VPN is off, or the user has no read permission | Open the folder in the file manager as that user; fix access; *Check now* |
| *No Signal Viewer package in this folder* | A file was renamed, or only another kind's file is there | Copy the file exactly as on the release page |
| *The newer file in this folder is not the published release* | The file does not match `latest.json` beside it: a damaged copy, a swapped file, or the `latest.json` of another release | Copy the file and `latest.json` again from the same release page |
| *The newer package in this folder cannot be installed by this version* | A `.7z` you packed yourself with 7-Zip's filters | Use the release's own file |
| *The newer file in this folder is not complete* | It is still being copied, or the copy is damaged (it does not open as a whole package) | Wait a few minutes and *Check now*; if it stays, copy the file again from the release page |
| The administrator prompt was declined | On an all-users installation Windows asks for approval | The old version starts again; the message names the new Setup: run it as administrator, or approve next time |
| *The update will be installed the next time Signal Viewer starts and nobody else is using this folder* | Another user runs the same portable folder, or a program holds one of its files open | Close Signal Viewer everywhere it runs from that folder; it installs at the next start (up to three tries, then *Try again* in Settings ▸ Updates; *Cancel the update* is there too) |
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
