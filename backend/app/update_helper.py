"""UP5 / UP6 (docs/dev/contracts_up_mr.md §1): replaces the installed app with a newer package once the app has closed,
and starts it again. Any failure puts the old folder back, starts it, and leaves a message the app shows at its next
start (`--result`, an UpdateMessage).

`launch(...)` runs inside the app (updates' apply): it starts the helper detached, from outside the app's folder where
that folder would be locked, and returns; the app then closes the way it closes today.
- The portable kinds: the app has already extracted the package to `<app>.new` (updates' fetch, `--extracted`; the
  helper still extracts `--package` itself when it is given no folder). A folder in use (another user runs the same
  portable folder, a file is held open) is tried again for a short time; then everything is put back, the old version
  starts, and the update waits in `pending.json` to be installed at the next start (`apply_pending_at_start` in
  app/updates.py; at most MAX_TRIES tries, one per start).
- Windows portable: this file, copied as `sv_update_helper.py`, runs with copies of `runtime\\`'s top-level files
  (a DLL or .pyd loaded from the app's folder would lock it, and the folder must be renamed) - the new package's
  runtime when it is extracted (a folder built by `build.bat portable` has none of its own).
- Linux / macOS portable: `<app>/SignalViewer update-helper ...` (run.py). POSIX renames a folder with a running program
  in it; everything is imported before the first rename.
- Windows installer: a generated PowerShell script (update.ps1) copies the app's folder to `<app>.old`, runs the new
  Setup silently over the folder (elevated through Windows' own approval prompt when the folder is not writable for
  this user, `/ALLUSERS` for an install for all users), checks that the new version runs, and puts the copy back when
  Setup fails or the new version does not run. The app removes `<app>.old` at its next good start.

The helper itself (`main`, the command line of the contract):
  python update_helper.py --pid N --kind K --package P --app-dir D --restart-cmd '<JSON list>' --version V
                          --from-version V0 --result <...>/last-update.json --log <...>/update.log [--extracted DIR]
Standard library only at import time (py7zr is imported only to read a .7z): the Windows copy runs with no site-packages.
"""
import argparse
import ctypes  # noqa: F401 - Windows: waiting for the app's process (imported here: nothing is imported after a rename)
import errno
import json
import os
import shutil
import subprocess
import sys
import time
import traceback
import uuid
import zipfile
from typing import Callable, Dict, List, Optional

PORTABLE_KINDS = ("windows-x64-portable", "linux-x64-portable", "macos-arm64-portable")
INSTALLER_KIND = "windows-x64-installer"
WAIT_PID = 120.0            # how long the app may take to close
LOCK_NAME = "starting.lock"  # app/instance.py: a start that is still starting
LOCK_STALE = 30.0           # instance.WAIT: a lock older than this was left by a start that crashed
RENAME_WAIT = 15.0          # Windows: a file still open in the folder (antivirus, an Explorer window) - try again
                            # for this long, then the update waits for the next start (SV_UPDATE_RENAME_WAIT)
PROBE = 8.0                 # the restarted app must not stop with an error within this time (SV_UPDATE_PROBE)
PENDING_NAME = "pending.json"   # beside last-update.json: an update that waits for its folder to be free
MAX_TRIES = 3               # automatic tries of a pending update (one per start); then Settings ▸ Updates says so
TRIED_ENV = "SV_UPDATE_PENDING_TRIED"   # the start after a pending try: no second automatic try in it
# U3: the updater's own start of the app (it starts the new version while its journal is still there): any other start
# while a live journal exists only says that an update is being installed and ends (run.py)
STARTED_ENV = "SV_UPDATE_RESTART"
# U3 / U4: the words shown outside the app's page (run.py's note, update.ps1's small window), in the user's language
TEXT = {
    "en": {"busy": "An update of Signal Viewer is being installed. Signal Viewer will open by itself when it is done "
                   "(about 1-2 minutes) - please do not start it meanwhile.",
           "busyFiles": "The files you opened will open then.",
           "progressTitle": "Signal Viewer - updating",
           "progress": "Signal Viewer is being updated to version {v}.\nIt opens again by itself in about 1-2 minutes - "
                       "please do not start it meanwhile."},
    "he": {"busy": "עדכון של Signal Viewer מותקן עכשיו. Signal Viewer ייפתח מעצמו כשהעדכון יסתיים (בעוד דקה-שתיים) - "
                   "בבקשה לא להפעיל אותו בינתיים.",
           "busyFiles": "הקבצים שפתחתם ייפתחו אז.",
           "progressTitle": "Signal Viewer - מתעדכן",
           "progress": "Signal Viewer מתעדכן לגרסה {v}.\nהוא ייפתח שוב מעצמו בעוד דקה-שתיים - בבקשה לא להפעיל אותו "
                       "בינתיים."},
}
# Inno Setup's uninstall key (installer/SignalViewer.iss AppId): under HKLM for an install for all users, HKCU for one user
UNINSTALL_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\{7B6E4C3A-5F2D-4C8B-9A61-3E0D2F5B8C71}_is1"


class UpdateError(Exception):
    """Its text is for the user: what happened and what to do."""


# ---------------------------------------------------------------------------------------------- inside the app
def _home() -> str:
    from app.prefs import APP_DIR       # the app's folder (~/.signalviewer); only launch() needs it
    return APP_DIR


def _lp(path: str) -> str:
    """Windows long-path form: the portable package is deeper than 260 characters (tools/make_windows_portable.py)."""
    path = os.path.abspath(path)
    if os.name == "nt" and not path.startswith("\\\\?\\"):
        return "\\\\?\\UNC\\" + path[2:] if path.startswith("\\\\") else "\\\\?\\" + path
    return path


def _clean_env() -> Dict[str, str]:
    """The environment for a program started from the frozen app: PyInstaller's own variables point the new process
    at THIS process's bundle - it must start as an app of its own (PyInstaller 6: PYINSTALLER_RESET_ENVIRONMENT)."""
    env = dict(os.environ)
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    for var in ("LD_LIBRARY_PATH", "DYLD_LIBRARY_PATH"):
        orig = env.pop(var + "_ORIG", None)
        if orig is not None:
            env[var] = orig
        elif getattr(sys, "frozen", False):
            env.pop(var, None)
    for k in [k for k in env if k.startswith("_PYI_") or k == "_MEIPASS2"]:
        env.pop(k)
    # run.py points SV_DIST / SV_EXAMPLES at THIS bundle: another copy (the new version, a one-file exe's own
    # temporary folder - gone once this one ends) must find its own (EX 1.58.1)
    bundle = getattr(sys, "_MEIPASS", None)
    if isinstance(bundle, str) and bundle:
        root = os.path.normcase(os.path.abspath(bundle)).rstrip(os.sep) + os.sep
        for var in ("SV_DIST", "SV_EXAMPLES"):
            if os.path.normcase(os.path.abspath(env.get(var) or os.sep)).startswith(root):
                env.pop(var)
    env.pop(TRIED_ENV, None)            # set only for the one start right after a pending try (below)
    env.pop(STARTED_ENV, None)          # set only for the updater's own start of the app (U3)
    return env


def _start_detached(cmd: List[str], cwd: str, extra_env: Optional[Dict[str, str]] = None) -> "subprocess.Popen[bytes]":
    """Start a program that outlives this process (and has no console). Never with the working folder inside the
    app's folder: on Windows that would lock it."""
    env = _clean_env()
    env.update(extra_env or {})
    kw: dict = {"cwd": cwd, "env": env, "stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL,
                "stderr": subprocess.DEVNULL, "close_fds": True}
    if os.name == "nt":
        # a console program (PowerShell, python.exe) gets a console of its own without a window - not the app's,
        # which goes away with it; a windowed one (pythonw, SignalViewer.exe) ignores the flag
        flags = 0x00000200 | 0x08000000                  # CREATE_NEW_PROCESS_GROUP, CREATE_NO_WINDOW
        try:      # out of the app's job object, when it allows that (a job that kills its processes when it closes)
            return subprocess.Popen(cmd, creationflags=flags | 0x01000000, **kw)   # CREATE_BREAKAWAY_FROM_JOB
        except OSError:
            return subprocess.Popen(cmd, creationflags=flags, **kw)
    return subprocess.Popen(cmd, start_new_session=True, **kw)


def ui_lang() -> str:
    """The language the user chose in the app ("en" / "he"; inside the app only - the helper has no prefs)."""
    try:
        from app import prefs
        return "he" if prefs.ui_settings().get("lang") == "he" else "en"
    except Exception:
        return "en"


def show_note(text: str, lang: str = "en") -> None:
    """U3: a short note outside the app's page, from a process of its own that holds nothing in the app's folder (this
    process ends at once): Windows a message box that closes itself, Linux / macOS a desktop notification where there
    is one. Never fatal."""
    try:
        if os.name == "nt":
            flags = 64 + 4096 + ((524288 + 1048576) if lang == "he" else 0)   # information, on top; RTL for Hebrew
            cmd = [_powershell(), "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-Command",
                   "[void](New-Object -ComObject WScript.Shell).Popup($env:SV_UPDATE_NOTE, 20, 'Signal Viewer', %d)" % flags]
        elif sys.platform == "darwin":
            cmd = ["osascript", "-e", "on run argv", "-e", 'display notification (item 1 of argv) with title "Signal Viewer"',
                   "-e", "end run", text]
        elif shutil.which("notify-send"):
            cmd = ["notify-send", "Signal Viewer", text]
        else:
            return
        _start_detached(cmd, os.path.expanduser("~"), {"SV_UPDATE_NOTE": text})     # Windows: never quoted into PowerShell
    except Exception:
        pass


def cannot_write_message(kind: str, target: str, package: str) -> str:
    """Why a portable copy cannot update itself in `target`, with what to do (the installer kind asks Windows for an
    administrator's approval instead, see update.ps1)."""
    return (f"Signal Viewer cannot write to {target}, so it cannot update itself there. Extract the new version by "
            f"hand into a folder you can write to ({package}), or ask the computer's administrator.")


def _uninstall_locations() -> Dict[str, str]:
    """Where Inno Setup's uninstall key says the app is installed: {"all": path, "user": path} (Windows only)."""
    out: Dict[str, str] = {}
    if sys.platform != "win32":
        return out
    import winreg
    for scope, hive, views in (("user", winreg.HKEY_CURRENT_USER, (0,)),
                               ("all", winreg.HKEY_LOCAL_MACHINE, (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY))):
        for view in views:
            try:
                with winreg.OpenKey(hive, UNINSTALL_KEY, 0, winreg.KEY_READ | view) as k:
                    out[scope] = str(winreg.QueryValueEx(k, "Inno Setup: App Path")[0])
                    break
            except OSError:
                continue
    return out


def installer_scope(app_dir: str) -> str:
    """"all" for an install for all users (Setup then runs with /ALLUSERS), "user" for one user (/CURRENTUSER): from
    the uninstall key that names this folder (HKLM or HKCU); without one, a folder in Program Files is for all users."""
    norm = lambda p: os.path.normcase(os.path.abspath(p)).rstrip("\\/")      # noqa: E731
    here = norm(app_dir)
    locs = _uninstall_locations()
    for scope in ("user", "all"):
        if scope in locs and norm(locs[scope]) == here:
            return scope
    pf = [os.environ.get(v) for v in ("ProgramW6432", "ProgramFiles", "ProgramFiles(x86)")]
    return "all" if any(p and here.startswith(norm(p) + os.sep) for p in pf) else "user"


def needs_elevation(app_dir: str) -> bool:
    """The installer kind: Setup writes the folder and the backup beside it (<app>.old) - not writable for this user
    means Windows must approve an administrator's rights (SV_UPDATES_NEEDS_ADMIN=1 pretends it, for tests)."""
    if os.environ.get("SV_UPDATES_NEEDS_ADMIN", "").strip() == "1":
        return True
    return not (writable(app_dir) and writable(os.path.dirname(os.path.abspath(app_dir).rstrip("\\/"))))


def writable(folder: str) -> bool:
    """Can this user create a file in `folder` (where the update must write)?"""
    return _writable(folder)


def _writable(folder: str) -> bool:
    probe = os.path.join(folder, f".sv-update-probe-{os.getpid()}")
    try:
        with open(probe, "wb"):
            pass
        os.remove(probe)
        return True
    except OSError:
        return False


def helper_args(kind: str, package: str, app_dir: str, pid: int, restart_cmd: List[str], version: str,
                from_version: str, result: str, log: str, extracted: Optional[str] = None) -> List[str]:
    """The helper's command line (the contract's, in its order; `--extracted` only when the app extracted it)."""
    return ["--pid", str(pid), "--kind", kind, "--package", package, "--app-dir", app_dir,
            "--restart-cmd", json.dumps(restart_cmd), "--version", version, "--from-version", from_version,
            "--result", result, "--log", log] + (["--extracted", extracted] if extracted else [])


# ---------------------------------------------------------------------------------------------- a pending update
def pending_path(updates: str) -> str:
    return os.path.join(updates, PENDING_NAME)


def read_pending(updates: str) -> Optional[dict]:
    """The update that waits for its folder to be free (written by the helper), or None."""
    try:
        with open(pending_path(updates), encoding="utf-8") as f:
            p = json.load(f)
    except (OSError, ValueError):
        return None
    if not isinstance(p, dict) or not all(isinstance(p.get(k), str) and p.get(k) for k in ("version", "kind", "appDir")):
        return None
    try:
        p["tries"] = max(0, int(p.get("tries") or 0))
    except (TypeError, ValueError):
        p["tries"] = 0
    return p


def clear_pending(updates: str) -> None:
    try:
        os.remove(pending_path(updates))
    except OSError:
        pass


def launch(kind: str, package: str, app_dir: str, pid: int, restart_cmd: List[str], version: str,
           from_version: str, *, extracted: Optional[str] = None) -> None:
    """Start the helper that updates `app_dir` from `package` (or the folder the app already extracted it to) once
    process `pid` has ended, and return at once. Raises UpdateError (its text for the user) when the update cannot
    start; nothing was changed then."""
    if kind not in PORTABLE_KINDS + (INSTALLER_KIND,):
        raise UpdateError(f"This kind of install ({kind}) cannot update itself. Install the new version by hand.")
    package, app_dir = os.path.abspath(package), os.path.abspath(app_dir).rstrip("\\/")
    extracted = os.path.abspath(extracted) if extracted and os.path.isdir(extracted) else None
    if not os.path.isfile(package) and not extracted:
        raise UpdateError(f"The update file is missing ({package}). Check for updates again.")
    if not os.path.isdir(app_dir):
        raise UpdateError(f"The app's folder was not found ({app_dir}). Install the new version by hand.")
    if kind != INSTALLER_KIND and not _writable(os.path.dirname(app_dir)):
        raise UpdateError(cannot_write_message(kind, os.path.dirname(app_dir), package))
    if not restart_cmd:
        raise UpdateError("Internal error: no command to start the app again. Install the new version by hand.")
    home = _home()
    updates = os.path.join(home, "updates")
    helper = os.path.join(updates, "helper")
    j = read_journal(updates)
    if j and journal_alive(j):          # U3: never a second updater over one that still works (its scripts, its copy)
        raise UpdateError("An update is being installed already. Signal Viewer opens by itself when it is done; "
                          "choose Update now again only if it does not.")
    result = os.path.join(updates, "last-update.json")
    log = os.path.join(os.environ.get("SV_LOG_DIR") or os.path.join(home, "logs"), "update.log")
    try:
        shutil.rmtree(helper, ignore_errors=True)
        os.makedirs(helper, exist_ok=True)
        os.makedirs(os.path.dirname(log), exist_ok=True)
        if os.path.exists(result):
            os.remove(result)         # an old message must not stand for this update
        args = helper_args(kind, package, app_dir, pid, restart_cmd, version, from_version, result, log, extracted)
        if kind == "windows-x64-portable":
            cmd = _windows_portable_helper(app_dir, helper, extracted) + args
        elif kind == INSTALLER_KIND:
            cmd = _installer_script(helper, kind, package, app_dir, pid, restart_cmd, version, from_version, result, log)
        elif getattr(sys, "frozen", False):
            cmd = [sys.executable, "update-helper"] + args
        else:                          # from the source folder (tests, development)
            cmd = [sys.executable, os.path.abspath(__file__)] + args
        _start_detached(cmd, helper)
    except OSError as e:
        raise UpdateError(f"The update could not start ({e}). Signal Viewer was not changed; try again, or install "
                          "the new version by hand.") from e


def _windows_portable_helper(app_dir: str, helper: str, extracted: Optional[str] = None) -> List[str]:
    """Copies of runtime\\'s top-level files (python, its DLLs, .pyd, the standard library zip, ._pth) and of this file:
    the new package's when it is extracted (a folder built by `build.bat portable` is a PyInstaller folder without a
    runtime of its own, and its update_helper is inside the bundle, not a file)."""
    runtime = next((r for r in ([os.path.join(extracted, "runtime")] if extracted else []) + [os.path.join(app_dir, "runtime")]
                    if os.path.isfile(os.path.join(r, "pythonw.exe"))), None)
    if runtime is None:
        raise UpdateError(f"The app's Python was not found in {os.path.join(app_dir, 'runtime')}. Install the new version by hand.")
    for n in os.listdir(runtime):
        if os.path.isfile(os.path.join(runtime, n)):
            shutil.copy2(os.path.join(runtime, n), os.path.join(helper, n))
    script = os.path.join(helper, "sv_update_helper.py")
    src = os.path.abspath(__file__)
    if not os.path.isfile(src) and extracted:
        src = os.path.join(extracted, "app", "backend", "app", "update_helper.py")
    shutil.copy2(src, script)
    return [os.path.join(helper, "pythonw.exe"), script]


# The installer kind: Setup replaces SignalViewer.exe and the folder it runs from, so nothing of the app can run here.
# Values come as one JSON (no quoting of paths in PowerShell). The script runs as the user; only the install itself
# (backup, Setup, the check, a restore) runs elevated when the folder needs it (-Phase install / restore, started with
# -Verb RunAs: Windows' own approval prompt) - the app is always started again as the user, never elevated.
_PS1 = r"""# Signal Viewer update (UP6) - generated by app/update_helper.py; safe to delete
param([string]$Phase = 'main')
$ErrorActionPreference = 'Stop'
$cfg = @'
__CFG__
'@ | ConvertFrom-Json
$utf8 = New-Object Text.UTF8Encoding $false
function Log($m) {
  try { Add-Content -LiteralPath $cfg.log -Value ((Get-Date -Format 'yyyy-MM-dd HH:mm:ss') + ' ' + $m) -Encoding UTF8 } catch {}
}
function Result($ok, $msg, $path) {
  $o = [ordered]@{ ok = $ok; version = $cfg.version; from = $cfg.from; kind = $cfg.kind; message = $msg; log = $cfg.log;
                   at = [double]([DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()) / 1000; path = $path }
  [IO.File]::WriteAllText($cfg.result, ($o | ConvertTo-Json -Compress), $utf8)
}
function PhaseOut($o) { [IO.File]::WriteAllText($cfg.phaseFile, ($o | ConvertTo-Json -Compress), $utf8) }
# SEC2: written through to the disk before the step it announces (a journal, the backup's markers)
function Durable($path, $text) {
  $fs = [IO.File]::Open($path + '.tmp', [IO.FileMode]::Create)
  try { $b = $utf8.GetBytes($text); $fs.Write($b, 0, $b.Length); $fs.Flush($true) } finally { $fs.Close() }
  Move-Item -LiteralPath ($path + '.tmp') -Destination $path -Force
}
# the journal (~/.signalviewer/updates/swap.json) and a one-shot logon entry: an update interrupted while Setup runs
# (the computer switched off) is settled at the next logon - or at the app's next start - by -Phase recover
function Guard($on) {
  $k = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\RunOnce'
  try {
    if ($on) {
      $cmd = '"' + $cfg.ps + '" -NoProfile -NonInteractive -ExecutionPolicy Bypass -WindowStyle Hidden -File "' + $cfg.script + '" -Phase recover'
      if ($cmd.Length -gt 259) { Log ('the logon guard is too long for RunOnce: the next start settles it'); return }
      if (-not (Test-Path $k)) { New-Item -Path $k -Force | Out-Null }
      New-ItemProperty -Path $k -Name 'SignalViewerUpdateRecover' -Value $cmd -PropertyType String -Force | Out-Null
    } else { Remove-ItemProperty -Path $k -Name 'SignalViewerUpdateRecover' -ErrorAction SilentlyContinue }
  } catch { Log ('the logon guard could not be changed: ' + $_) }
}
function JournalStart() {
  $j = [ordered]@{ id = [guid]::NewGuid().ToString('N'); kind = $cfg.kind; appDir = $cfg.appDir; new = $cfg.package;
                   old = $cfg.backup; version = $cfg.version; from = $cfg.from; pid = $PID; phase = 'install';
                   at = [double]([DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()) / 1000; script = $cfg.script;
                   result = $cfg.result; log = $cfg.log }
  Durable $cfg.journal ($j | ConvertTo-Json -Compress)
  Guard $true
}
# U3: a long backup or Setup keeps the journal fresh, so no start takes it for an abandoned one (JOURNAL_STALE)
function JournalTouch($phase) {
  try {
    $j = Get-Content -LiteralPath $cfg.journal -Raw -Encoding UTF8 | ConvertFrom-Json
    $j.phase = $phase
    $j.at = [double]([DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()) / 1000
    Durable $cfg.journal ($j | ConvertTo-Json -Compress)
  } catch { Log ('the journal could not be refreshed: ' + $_) }
}
# U2: the messages name the version that is in the folder now (the program's own version), not a guess
function NowInstalled() {
  $v = ''
  try { $v = ('' + (Get-Item -LiteralPath $cfg.restart[0]).VersionInfo.ProductVersion).Trim() } catch {}
  if ($v) { return (' Version ' + $v + ' is the one installed now.') }
  return ''
}
function JournalEnd() {
  Guard $false
  Remove-Item -LiteralPath $cfg.journal -Force -ErrorAction SilentlyContinue
}
# U4: the small window (progress.ps1, a process of its own: it only shows) closes once the app starts again
function ProgressDone() { try { if ($cfg.progressDone) { [IO.File]::WriteAllText($cfg.progressDone, 'done') } } catch {} }
function ShowProgress() {
  try {
    if (-not $cfg.progress -or -not (Test-Path -LiteralPath $cfg.progress)) { return }
    $a = '-NoProfile -NonInteractive -ExecutionPolicy Bypass -Sta -WindowStyle Hidden -File "' + $cfg.progress + '" -Watch ' + $PID
    Start-Process -FilePath $cfg.ps -ArgumentList $a -WindowStyle Hidden | Out-Null
  } catch { Log ('the progress window could not be shown: ' + $_) }
}
function Restart() {
  ProgressDone
  $env:SV_UPDATE_RESTART = '1'     # U3: the updater's own start - it runs while the journal may still be there
  $exe = $cfg.restart[0]
  $rest = @($cfg.restart | Select-Object -Skip 1 | ForEach-Object { if ($_ -match '\s') { '"' + $_ + '"' } else { $_ } })
  Log ('starting ' + ($cfg.restart -join ' '))
  if ($rest.Count) { $p = Start-Process -FilePath $exe -ArgumentList $rest -WorkingDirectory $cfg.appDir -PassThru }
  else { $p = Start-Process -FilePath $exe -WorkingDirectory $cfg.appDir -PassThru }
  $null = $p.Handle          # keeps the exit code readable
  return $p
}
# item 3: a copy of the folder before Setup touches it - Inno Setup does not put back files it replaced when it fails
function Backup() {
  if (Test-Path -LiteralPath $cfg.backup) { Remove-Item -LiteralPath $cfg.backup -Recurse -Force }
  Log ('copying ' + $cfg.appDir + ' to ' + $cfg.backup)
  Copy-Item -LiteralPath $cfg.appDir -Destination $cfg.backup -Recurse -Force
  Durable (Join-Path $cfg.backup '.sv-backup-complete') 'complete'      # SEC2: only a complete copy is ever put back
}
function RestoreBackup() {
  if (-not (Test-Path -LiteralPath $cfg.backup)) { Log 'no copy to put back'; return $false }
  if (-not (Test-Path -LiteralPath (Join-Path $cfg.backup '.sv-backup-complete'))) { Log 'the copy is incomplete: not put back'; return $false }
  # the decision is "the old version" from here on: an interruption below must not keep the new one
  Remove-Item -LiteralPath (Join-Path $cfg.backup '.sv-installed') -Force -ErrorAction SilentlyContinue
  Log ('putting ' + $cfg.backup + ' back as ' + $cfg.appDir)
  try {
    if (Test-Path -LiteralPath $cfg.appDir) { Remove-Item -LiteralPath $cfg.appDir -Recurse -Force }
    Rename-Item -LiteralPath $cfg.backup -NewName (Split-Path -Leaf $cfg.appDir)
  } catch {
    Log ('the folder could not be replaced whole (' + $_ + '): copying the old files over it')
    Copy-Item -Path (Join-Path $cfg.backup '*') -Destination $cfg.appDir -Recurse -Force
  }
  Remove-Item -LiteralPath (Join-Path $cfg.appDir '.sv-backup-complete') -Force -ErrorAction SilentlyContinue
  return $true
}
# the new version runs: its command line reports its version and stops (no window, nothing started)
function Probe() {
  $p = Start-Process -FilePath $cfg.restart[0] -ArgumentList @('cli', '--version') -WorkingDirectory $cfg.appDir -WindowStyle Hidden -PassThru
  $null = $p.Handle
  if (-not $p.WaitForExit(__CHECK_MS__)) { try { $p.Kill() } catch {}; return -1 }
  return $p.ExitCode
}
function Install() {
  $out = [ordered]@{ code = $null; probe = $null; restored = $false; error = '' }
  $ran = $false
  try {
    Backup
    JournalTouch 'setup'
    $scope = if ($cfg.allUsers) { '/ALLUSERS' } else { '/CURRENTUSER' }
    $argsLine = '/VERYSILENT /SUPPRESSMSGBOXES ' + $scope + ' /NORESTART /DIR="' + $cfg.appDir + '" /LOG="' + $cfg.setupLog + '"'
    Log ('running ' + $cfg.package + ' ' + $argsLine)
    $ran = $true
    $s = Start-Process -FilePath $cfg.package -ArgumentList $argsLine -Wait -PassThru
    $out.code = $s.ExitCode
    Log ('Setup ended with code ' + $out.code)
    JournalTouch 'check'
    if ($out.code -eq 0) { $out.probe = Probe; Log ('the new version answered its check with code ' + $out.probe) }
    if ($out.code -eq 0 -and $out.probe -eq 0) {
      # U2: installed and checked - a marker that cannot be written (the copy beside it is gone) is only logged
      try { Durable (Join-Path $cfg.backup '.sv-installed') 'installed' }
      catch { Log ('the installed marker could not be written (' + $_ + '); version ' + $cfg.version + ' stays installed') }
    }
    if ($out.code -ne 0 -or $out.probe -ne 0) { $out.restored = RestoreBackup }
    elseif ($cfg.elevate) {
      # only an administrator can remove the copy in a folder like Program Files: the app at its next start cannot
      Remove-Item -LiteralPath $cfg.backup -Recurse -Force -ErrorAction SilentlyContinue
    }
  } catch {
    Log ('the install failed: ' + $_)
    # U2: once Setup ended well and the new version answered, it stays - nothing is put back, no failure is reported
    if ($out.code -eq 0 -and $out.probe -eq 0) { Log ('version ' + $cfg.version + ' is installed and checked: kept'); return $out }
    $out.error = '' + $_
    if ($ran) { try { $out.restored = RestoreBackup } catch { Log ('putting the old version back failed: ' + $_) } }
    else { Remove-Item -LiteralPath $cfg.backup -Recurse -Force -ErrorAction SilentlyContinue; $out.restored = $true }
  }
  return $out
}
$script:declined = $false
function Elevated($what) {
  if (Test-Path -LiteralPath $cfg.phaseFile) { Remove-Item -LiteralPath $cfg.phaseFile -Force }
  $a = '-NoProfile -NonInteractive -ExecutionPolicy Bypass -WindowStyle Hidden -File "' + $cfg.script + '" -Phase ' + $what
  Log ('asking Windows for an administrator''s approval (' + $what + ')')
  try { $p = Start-Process -FilePath $cfg.ps -ArgumentList $a -Verb RunAs -WindowStyle Hidden -Wait -PassThru }
  catch { $script:declined = $true; throw }
  if (-not (Test-Path -LiteralPath $cfg.phaseFile)) { throw ('the administrator step ended without a result (code ' + $p.ExitCode + ')') }
  return (Get-Content -LiteralPath $cfg.phaseFile -Raw -Encoding UTF8 | ConvertFrom-Json)
}
# SEC2: after an interruption - the new version was installed and checked (keep it), Setup never ran (the app is
# untouched), or Setup was cut off half-way (the complete copy goes back)
function Settle() {
  if (Test-Path -LiteralPath (Join-Path $cfg.backup '.sv-installed')) {
    Remove-Item -LiteralPath $cfg.backup -Recurse -Force -ErrorAction SilentlyContinue
    return [ordered]@{ result = 'new' }
  }
  if (-not (Test-Path -LiteralPath (Join-Path $cfg.backup '.sv-backup-complete'))) {
    if (Test-Path -LiteralPath $cfg.backup) { Remove-Item -LiteralPath $cfg.backup -Recurse -Force -ErrorAction SilentlyContinue }
    return [ordered]@{ result = 'old' }
  }
  if (RestoreBackup) { return [ordered]@{ result = 'old' } }
  return [ordered]@{ result = 'broken' }
}
function WaitClosed() {
  # the app's worker processes (the same exe) end a moment after it; and a start that is still starting
  $deadline = (Get-Date).AddSeconds(60)
  while ((Get-Date) -lt $deadline) {
    $left = @(Get-Process -Name 'SignalViewer' -ErrorAction SilentlyContinue | Where-Object { $_.Path -and $_.Path.StartsWith($cfg.appDir, [StringComparison]::OrdinalIgnoreCase) })
    $lock = Get-Item -LiteralPath $cfg.lock -ErrorAction SilentlyContinue
    $busy = $lock -and ((Get-Date) - $lock.LastWriteTime).TotalSeconds -lt __LOCK_STALE__
    if (-not $left.Count -and -not $busy) { break }
    Start-Sleep -Milliseconds 500
  }
}
if ($Phase -eq 'install') { PhaseOut (Install); exit 0 }
if ($Phase -eq 'settle') { PhaseOut (Settle); exit 0 }
if ($Phase -eq 'recover') {
  try {
    if (-not (Test-Path -LiteralPath $cfg.journal)) { Guard $false; exit 0 }
    Log ('settling the update to ' + $cfg.version + ' that was interrupted')
    WaitClosed
    if ($cfg.elevate) { $r = Elevated 'settle' } else { $r = Settle }
    JournalEnd
    Log ('settled: ' + $r.result)
    if ($r.result -eq 'new') { Result $true ('Signal Viewer was updated to version ' + $cfg.version + '. The update was interrupted (was the computer switched off?) and was finished at this start.') $null }
    elseif ($r.result -eq 'old') { Result $false ('The update to version ' + $cfg.version + ' was interrupted (was the computer switched off?) and did not finish, so version ' + $cfg.from + ' was put back. Choose Update now again, or run the new Setup yourself.') $cfg.package }
    else { Result $false ('The update to version ' + $cfg.version + ' was interrupted and version ' + $cfg.from + ' could not be put back.' + (NowInstalled) + ' Run the new Setup by hand to repair it.') $cfg.package }
  } catch {
    Log ('the interrupted update could not be settled: ' + $_)
    Result $false ('The update to version ' + $cfg.version + ' was interrupted and could not be settled (' + $_ + '). Run the new Setup by hand (as administrator for an install for all users).') $cfg.package
  }
  try { Restart | Out-Null } catch { Log ('could not start the app: ' + $_) }
  exit 0
}
if ($Phase -eq 'restore') {
  $ok = $false
  try { $ok = RestoreBackup } catch { Log ('putting the old version back failed: ' + $_) }
  PhaseOut ([ordered]@{ restored = $ok }); exit 0
}
try {
  Log ('update ' + $cfg.from + ' -> ' + $cfg.version + ' (' + $cfg.kind + ', ' + $(if ($cfg.allUsers) { 'all users' } else { 'this user' }) + ') of ' + $cfg.appDir + ' from ' + $cfg.package)
  $p = Get-Process -Id $cfg.pid -ErrorAction SilentlyContinue
  if ($p -and -not $p.WaitForExit(__WAIT_MS__)) {
    Log 'the app did not close'
    Result $false ('Signal Viewer did not close, so version ' + $cfg.version + ' was not installed. Close every Signal Viewer window and choose Update now again.') $null
    exit 1
  }
  WaitClosed
  JournalStart
  ShowProgress
  if ($cfg.elevate) {
    try { $r = Elevated 'install' }
    catch {
      Log ('no administrator approval: ' + $_)
      if (-not $script:declined) { throw }
      JournalEnd
      Restart | Out-Null
      Result $false ('Windows did not get an administrator''s approval, so version ' + $cfg.version + ' was not installed. Version ' + $cfg.from + ' was started again. Choose Update now and approve it, or run the new Setup yourself as administrator (right-click it, Run as administrator).') $cfg.package
      exit 1
    }
  } else { $r = Install }
  $why = ''
  if ($r.error) { $why = $r.error }
  elseif ($r.code -ne 0) { $why = 'Setup ended with code ' + $r.code }
  elseif ($r.probe -ne 0) { $why = 'the new version did not run (code ' + $r.probe + ')' }
  else {
    $n = Restart
    if ($n.WaitForExit(__PROBE_MS__) -and $n.ExitCode -ne 0) {
      $why = 'the new version stopped at once with code ' + $n.ExitCode
      Log $why
      if ($cfg.elevate) { $r = Elevated 'restore' } else { $r = [ordered]@{ restored = (RestoreBackup) } }
    }
  }
  JournalEnd
  if (-not $why) {
    Result $true ('Signal Viewer was updated to version ' + $cfg.version + '.') $null
    exit 0
  }
  Restart | Out-Null
  if ($r.restored) {
    Result $false ('The update to version ' + $cfg.version + ' could not be installed (' + $why + '). Version ' + $cfg.from + ' was put back and started again. Try again later, or run the new Setup by hand; the Setup log: ' + $cfg.setupLog) $cfg.package
  } else {
    Result $false ('The update to version ' + $cfg.version + ' could not be installed (' + $why + '), and version ' + $cfg.from + ' could not be put back.' + (NowInstalled) + ' Run the new Setup by hand to repair it; the Setup log: ' + $cfg.setupLog) $cfg.package
  }
  exit 1
} catch {
  $err = '' + $_
  Log ('failed: ' + $err)
  # SEC2: the journal stays only when Setup may have been cut off with no copy put back - recover settles it
  try { if (-not (Test-Path -LiteralPath $cfg.backup)) { JournalEnd } } catch {}
  try { Restart | Out-Null } catch { Log ('could not start the app: ' + $_) }
  $now = NowInstalled
  if (-not $now) { $now = ' Version ' + $cfg.from + ' should still be installed.' }
  Result $false ('The update to version ' + $cfg.version + ' failed (' + $err + ').' + $now + ' Signal Viewer was started again. See the log: ' + $cfg.log) $cfg.package
}
"""

CHECK_WAIT = 120.0          # the installer kind: the new version's `cli --version` must end within this time

# U4: a small window while the installer's update runs (the app is closed then; Setup /VERYSILENT shows nothing). A
# process of its own that only shows: it never touches the update, any error in it ends it quietly, and it closes when
# update.ps1 starts the app again (progressDone), when update.ps1 ends, or after PROGRESS_MAX at the latest.
_PS_PROGRESS = r"""# Signal Viewer update: a small window while the update runs (generated by app/update_helper.py; safe to delete)
param([int]$Watch = 0)
try {
  $cfg = @'
__CFG__
'@ | ConvertFrom-Json
  Add-Type -AssemblyName System.Windows.Forms
  Add-Type -AssemblyName System.Drawing
  [System.Windows.Forms.Application]::EnableVisualStyles()
  $form = New-Object System.Windows.Forms.Form
  $form.Text = $cfg.title
  $form.FormBorderStyle = [System.Windows.Forms.FormBorderStyle]::FixedDialog
  $form.MaximizeBox = $false
  $form.StartPosition = [System.Windows.Forms.FormStartPosition]::CenterScreen
  $form.TopMost = $true
  $form.ClientSize = New-Object System.Drawing.Size(460, 120)
  if ($cfg.rtl) { $form.RightToLeft = [System.Windows.Forms.RightToLeft]::Yes; $form.RightToLeftLayout = $true }
  $label = New-Object System.Windows.Forms.Label
  $label.Text = $cfg.text
  $label.SetBounds(16, 12, 428, 64)
  $form.Controls.Add($label)
  $bar = New-Object System.Windows.Forms.ProgressBar
  $bar.Style = [System.Windows.Forms.ProgressBarStyle]::Marquee
  $bar.MarqueeAnimationSpeed = 30
  $bar.SetBounds(16, 84, 428, 16)
  $form.Controls.Add($bar)
  $script:until = (Get-Date).AddSeconds(__PROGRESS_MAX__)
  $timer = New-Object System.Windows.Forms.Timer
  $timer.Interval = 1000
  $timer.Add_Tick({
    try {
      $gone = ($Watch -gt 0) -and -not (Get-Process -Id $Watch -ErrorAction SilentlyContinue)
      if ($gone -or (Test-Path -LiteralPath $cfg.done) -or ((Get-Date) -gt $script:until)) { $timer.Stop(); $form.Close() }
    } catch { $timer.Stop(); $form.Close() }
  })
  $timer.Start()
  [void]$form.ShowDialog()
} catch {}
"""
PROGRESS_MAX = 1800.0       # seconds: the window never stays longer, whatever happens to the update


def progress_script(cfg: dict) -> str:
    return _PS_PROGRESS.replace("__CFG__", json.dumps(cfg)).replace("__PROGRESS_MAX__", str(int(PROGRESS_MAX)))


def installer_script(cfg: dict) -> str:
    return (_PS1.replace("__CFG__", json.dumps(cfg)).replace("__WAIT_MS__", str(int(WAIT_PID * 1000)))
            .replace("__LOCK_STALE__", str(int(LOCK_STALE))).replace("__CHECK_MS__", str(int(CHECK_WAIT * 1000)))
            .replace("__PROBE_MS__", str(int(PROBE * 1000))))


def _powershell() -> str:
    ps = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
    return ps if os.path.isfile(ps) else "powershell.exe"


def _installer_script(helper: str, kind: str, package: str, app_dir: str, pid: int, restart_cmd: List[str],
                      version: str, from_version: str, result: str, log: str) -> List[str]:
    script = os.path.join(helper, "update.ps1")
    ps = _powershell()
    progress, done = os.path.join(helper, "progress.ps1"), os.path.join(helper, "progress.done")
    try:                                # U4: only a bonus - without it the update runs the same
        lang = ui_lang()
        words = TEXT[lang]
        with open(progress, "w", encoding="utf-8-sig") as f:
            f.write(progress_script({"title": words["progressTitle"], "text": words["progress"].replace("{v}", version),
                                     "rtl": lang == "he", "done": done}))
    except OSError:
        progress = ""
    cfg = {"pid": pid, "kind": kind, "package": package, "appDir": app_dir, "restart": restart_cmd,
           "version": version, "from": from_version, "result": result, "log": log,
           "lock": os.path.join(os.path.dirname(os.path.dirname(result)), LOCK_NAME),
           "setupLog": os.path.join(os.path.dirname(log), "update-setup.log"),
           "backup": app_dir + ".old", "allUsers": installer_scope(app_dir) == "all",
           "elevate": needs_elevation(app_dir), "script": script, "ps": ps,
           "phaseFile": os.path.join(helper, "phase.json"), "journal": os.path.join(os.path.dirname(result), SWAP_NAME),
           "progress": progress, "progressDone": done}
    with open(script, "w", encoding="utf-8-sig") as f:     # a BOM: Windows PowerShell 5 reads a file without one as ANSI
        f.write(installer_script(cfg))
    return [ps, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden", "-File", script]


# ---------------------------------------------------------------------------------------------- the helper
class _Fail(Exception):
    """A failure whose text is already for the user."""


class _InUse(_Fail):
    """The app's folder could not be renamed for RENAME_WAIT seconds: someone uses it (another Windows user runs the
    same portable folder, a program holds a file open). Not a failure for the user: the update waits (pending.json)."""


PackageError = _Fail        # the app's fetch: a package that does not extract


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        k32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
        h = k32.OpenProcess(0x00100000, False, pid)        # SYNCHRONIZE
        if not h:
            return False
        try:
            return k32.WaitForSingleObject(h, 0) != 0      # 0 = WAIT_OBJECT_0: it has ended
        finally:
            k32.CloseHandle(h)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    # an ended process its parent has not collected yet (a zombie) counts as ended
    try:
        with open(f"/proc/{pid}/stat", encoding="ascii", errors="replace") as f:
            return f.read().rsplit(")", 1)[-1].split()[0] != "Z"
    except (OSError, IndexError):
        pass
    try:
        out = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True, timeout=5).stdout
        return bool(out.strip()) and not out.strip().startswith("Z")
    except (OSError, subprocess.SubprocessError):
        return True


def _retry(what: Callable[[], None], wait: Optional[float] = None) -> None:
    if wait is None:
        wait = float(os.environ.get("SV_UPDATE_RENAME_WAIT", RENAME_WAIT))
    deadline = time.time() + wait
    while True:
        try:
            what()
            return
        except OSError:
            if time.time() > deadline:
                raise
            time.sleep(0.5)


def _rmtree(path: str) -> None:
    if os.path.lexists(_lp(path)):
        shutil.rmtree(_lp(path), ignore_errors=True)


def extract(package: str, dest: str, progress: Optional[Callable[[float], None]] = None) -> None:
    """The package into `dest`: its single top folder (SignalViewer/) becomes `dest` (extracted to `dest.part` first,
    so a `dest` that exists is complete). `progress(fraction)` after each file; the app's fetch passes its job's report
    (it raises when the user stops: a .7z is then stopped after its stream ends - py7zr reports from its own thread)."""
    stage = dest + ".part"
    _rmtree(stage)
    _rmtree(dest)
    os.makedirs(_lp(stage))
    low = package.lower()
    try:
        _extract_into(package, low, stage, progress)
    except BaseException:
        _rmtree(stage)
        raise
    top = os.listdir(_lp(stage))
    root = os.path.join(stage, top[0]) if len(top) == 1 and os.path.isdir(_lp(os.path.join(stage, top[0]))) else stage
    os.rename(_lp(root), _lp(dest))
    _rmtree(stage)


MAX_UNPACKED = 8 << 30      # bytes: a package unpacks to 1-2 GB; more is not a Signal Viewer package (a zip bomb)
MAX_ENTRIES = 200_000


def _bad_name(name: str) -> bool:
    """An archive member that would land outside the folder it is extracted to: absolute, a drive, or `..`."""
    n = name.replace("\\", "/")
    return n.startswith("/") or n[1:2] == ":" or any(part == ".." for part in n.split("/"))


def check_members(names: List[str], sizes: List[int], links: List[str], stage: str) -> None:
    """SEC, before anything is written: every member stays inside the folder (no absolute path, drive or `..`, nothing
    written through a symbolic link of the archive), the whole is of a sane size, and the disk has room for it."""
    if len(names) > MAX_ENTRIES:
        raise _Fail(f"the update file holds {len(names)} files - not a Signal Viewer package")
    bad = next((n for n in names if _bad_name(n)), None)
    if bad is not None:
        raise _Fail(f"the update file holds a path outside its folder ({bad}) - not a Signal Viewer package")
    dirs = tuple(lk.replace("\\", "/").rstrip("/") + "/" for lk in links)
    under = next((n for n in names if dirs and n.replace("\\", "/").startswith(dirs)), None)
    if under is not None:
        raise _Fail(f"the update file writes through a link ({under}) - not a Signal Viewer package")
    total = sum(max(0, int(x or 0)) for x in sizes)
    if total > MAX_UNPACKED:
        raise _Fail(f"the update file unpacks to {total >> 20} MB - not a Signal Viewer package")
    try:
        free = shutil.disk_usage(_lp(stage)).free
    except OSError:
        return
    if free < total + (64 << 20):
        raise OSError(errno.ENOSPC, f"not enough free disk space: {total >> 20} MB needed, {free >> 20} MB free")


def check_links(stage: str) -> None:
    """SEC, after: every symbolic link in the extracted folder points inside it (the macOS / Linux packages hold
    relative links; one to elsewhere would make the new version read or run files outside it)."""
    root = os.path.realpath(_lp(stage))
    for dp, dns, fns in os.walk(_lp(stage)):
        for n in dns + fns:
            p = os.path.join(dp, n)
            if os.path.islink(p):
                real = os.path.realpath(p)
                if real != root and not real.startswith(root + os.sep):
                    raise _Fail(f"the update file holds a link out of its folder ({n} -> {os.readlink(p)})")


def _extract_into(package: str, low: str, stage: str, progress: Optional[Callable[[float], None]]) -> None:
    _extract_members(package, low, stage, progress)
    check_links(stage)


def _extract_members(package: str, low: str, stage: str, progress: Optional[Callable[[float], None]]) -> None:
    if low.endswith(".zip"):
        try:
            with zipfile.ZipFile(package) as z:
                infos = z.infolist()
                check_members([i.filename for i in infos], [i.file_size for i in infos], [], stage)
                for i, info in enumerate(infos):
                    out = z.extract(info, _lp(stage))
                    mode = (info.external_attr >> 16) & 0o777
                    if os.name != "nt" and mode and not info.is_dir():
                        os.chmod(out, mode)
                    if progress:
                        progress((i + 1) / len(infos))
        except (zipfile.BadZipFile, EOFError, ValueError) as e:
            raise _Fail(f"the update file is damaged ({e})") from e
    elif low.endswith(".7z"):
        try:
            import py7zr
        except ImportError as e:
            raise _Fail("this app cannot read a .7z update (use the .zip package)") from e
        cb = None
        try:
            with py7zr.SevenZipFile(package, mode="r") as z:
                files = list(getattr(z, "files", None) or [])
                check_members([f.filename for f in files], [getattr(f, "uncompressed", 0) or 0 for f in files],
                              [f.filename for f in files if getattr(f, "is_symlink", False)], stage)
                if progress is None:
                    z.extractall(path=_lp(stage))
                else:
                    cb = _progress_7z(len(z.getnames()), progress)
                    z.extractall(path=_lp(stage), callback=cb)
        except (OSError, _Fail):
            raise
        except Exception as e:      # Bad7zFile, CrcError, a broken stream (lzma / zstd errors) ...
            raise _Fail(f"the update file is damaged ({e.__class__.__name__}: {e})") from e
        if cb is not None and cb.stopped is not None:
            raise cb.stopped
    else:
        raise _Fail(f"not a package this app can install ({os.path.basename(package)})")


def _progress_7z(total: int, progress: Callable[[float], None]):
    """py7zr's callback (its class is imported only with py7zr). It never raises in py7zr's reporter thread (its queue
    would then wait for ever): a stop is kept in `stopped` and raised once the extraction has ended."""
    from py7zr.callbacks import ExtractCallback

    class Progress(ExtractCallback):
        def __init__(self) -> None:
            self.done = 0
            self.stopped: Optional[BaseException] = None

        def report_start_preparation(self) -> None:
            pass

        def report_start(self, processing_file_path, processing_bytes) -> None:
            pass

        def report_update(self, decompressed_bytes) -> None:
            pass

        def report_warning(self, message) -> None:
            pass

        def report_postprocess(self) -> None:
            pass

        def report_end(self, processing_file_path, wrote_bytes) -> None:
            self.done += 1
            if self.stopped is None:
                try:
                    progress(min(1.0, self.done / max(1, total)))
                except BaseException as e:
                    self.stopped = e
    return Progress()


_extract = extract          # the helper's own name for it


# ---------------------------------------------------------------------------------------------- the swap, crash-safe
# SEC2: the two folders are swapped so that an interruption at ANY point (the computer switched off, the helper
# killed) is put right by itself. Before the first move each tree gets a marker (`.sv-swap`: "old <id>" / "new <id>")
# and a journal (~/.signalviewer/updates/swap.json) is written and fsync'ed; every step is fsync'ed too. Whatever is
# found afterwards, the markers say which version is where - never a guess from names - and `settle` finishes the
# update (the new version is in place) or puts the old one back:
#   - Linux / macOS: the two folders are exchanged in ONE atomic call (renameat2 RENAME_EXCHANGE / renamex_np
#     RENAME_SWAP): the app's folder name always holds a complete version, and the app itself settles at its start.
#   - Windows (no atomic exchange of folders), and a file system that refuses the exchange: two renames, and for the
#     moment between them (the app's folder absent - nothing of the app can start) a one-shot entry that runs at the
#     next logon (Windows: HKCU RunOnce -> recover.ps1; Linux: XDG autostart; macOS: a LaunchAgent -> recover.sh)
#     and makes the folder whole with one rename. It is removed as soon as the folder is back.
SWAP_NAME = "swap.json"
MARK = ".sv-swap"
GUARD = "SignalViewerUpdateRecover"     # the RunOnce value / autostart entry's name
JOURNAL_STALE = 600.0                   # a journal this old belongs to no running helper (pids are reused)


class _Crash(BaseException):
    """Tests only: the process stops here (nothing of the helper's own clean-up runs)."""


def _step(name: str) -> None:
    """A point where the computer may be switched off (tests replace this to stop there)."""


def swap_path(updates: str) -> str:
    return os.path.join(updates, SWAP_NAME)


def _fsync_dir(d: str) -> None:
    if os.name == "nt":                 # NTFS orders a rename with its metadata journal; no directory handle needed
        return
    try:
        fd = os.open(d, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    except OSError:
        pass


def _write_durable(path: str, text: str) -> None:
    """The file is on the disk (data and name) before this returns."""
    tmp = path + ".tmp"
    with open(_lp(tmp), "w", encoding="utf-8") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(_lp(tmp), _lp(path))
    _fsync_dir(os.path.dirname(os.path.abspath(path)))


def read_journal(updates: str) -> Optional[dict]:
    try:
        with open(swap_path(updates), encoding="utf-8") as f:
            j = json.load(f)
    except (OSError, ValueError):
        return None
    need = ("id", "appDir", "new", "old", "version", "from", "kind")
    return j if isinstance(j, dict) and all(isinstance(j.get(k), str) and j.get(k) for k in need) else None


def write_journal(updates: str, j: dict) -> None:
    os.makedirs(updates, exist_ok=True)
    _write_durable(swap_path(updates), json.dumps(j))


def clear_journal(updates: str) -> None:
    try:
        os.remove(swap_path(updates))
        _fsync_dir(updates)
    except OSError:
        pass


def _mark(tree: str, role: str, sid: str) -> None:
    _write_durable(os.path.join(tree, MARK), f"{role} {sid}")


def _role(tree: str, sid: str) -> str:
    """"new" / "old" (this swap's marker), "none" (a folder without it), "absent"."""
    if not os.path.isdir(_lp(tree)):
        return "absent"
    try:
        with open(_lp(os.path.join(tree, MARK)), encoding="utf-8") as f:
            role, _, mid = f.read().strip().partition(" ")
    except OSError:
        return "none"
    return role if mid == sid and role in ("new", "old") else "none"


def _unmark(tree: str) -> None:
    try:
        os.remove(_lp(os.path.join(tree, MARK)))
    except OSError:
        pass


def _exchange(a: str, b: str) -> bool:
    """Swap two folders in one atomic call; False when this system or file system cannot (the caller falls back to
    two renames). POSIX only."""
    if os.name == "nt":
        return False
    try:
        libc = ctypes.CDLL(None, use_errno=True)
    except OSError:
        return False
    fa, fb = os.fsencode(a), os.fsencode(b)
    if sys.platform == "darwin":
        fn = getattr(libc, "renamex_np", None)
        args: tuple = (fa, fb, ctypes.c_uint(0x2))                       # RENAME_SWAP
    else:
        fn = getattr(libc, "renameat2", None)                            # glibc 2.28+
        args = (ctypes.c_int(-100), fa, ctypes.c_int(-100), fb, ctypes.c_uint(0x2))   # AT_FDCWD, RENAME_EXCHANGE
    if fn is None:
        return False
    if fn(*args) == 0:
        _fsync_dir(os.path.dirname(os.path.abspath(a)))
        return True
    e = ctypes.get_errno()
    if e in (errno.EINVAL, errno.ENOSYS, errno.ENOTSUP, errno.EOPNOTSUPP, errno.EXDEV):
        return False
    raise OSError(e, os.strerror(e), a)


def _move(a: str, b: str, retry: bool = False) -> None:
    if retry:
        _retry(lambda: os.rename(_lp(a), _lp(b)))
    else:
        os.rename(_lp(a), _lp(b))
    _fsync_dir(os.path.dirname(os.path.abspath(b)))


# --- the guard for the moment the app's folder is absent (the fallback's two renames)
_PS_RECOVER = r"""# Signal Viewer: makes the app's folder whole after an update was interrupted between two renames
# (generated by app/update_helper.py; it runs once, at the next logon, and only if the folder is missing)
$cfg = @'
__CFG__
'@ | ConvertFrom-Json
if (-not (Test-Path -LiteralPath $cfg.app)) {
  $first = if ($cfg.prefer -eq 'old') { @($cfg.old, $cfg.new) } else { @($cfg.new, $cfg.old) }
  foreach ($d in $first) {
    $m = Join-Path $d '.sv-swap'
    if ((Test-Path -LiteralPath $m) -and ((Get-Content -LiteralPath $m -Raw) -match (' ' + $cfg.id + '$'))) {
      Rename-Item -LiteralPath $d -NewName (Split-Path -Leaf $cfg.app); break
    }
  }
}
"""

_SH_RECOVER = """#!/bin/sh
# Signal Viewer: makes the app's folder whole after an update was interrupted between two renames
# (generated by app/update_helper.py; it runs once, at the next login, and only if the folder is missing)
APP=__APP__
FIRST=__FIRST__
SECOND=__SECOND__
ID=__ID__
if [ ! -e "$APP" ]; then
  for d in "$FIRST" "$SECOND"; do
    if [ -f "$d/.sv-swap" ] && grep -q " $ID\\$" "$d/.sv-swap"; then mv "$d" "$APP"; break; fi
  done
fi
rm -f __ENTRIES__
"""


def _autostart_entries() -> List[str]:
    home = os.path.expanduser("~")
    if sys.platform == "darwin":
        return [os.path.join(home, "Library", "LaunchAgents", "com.signalviewer.update-recover.plist")]
    cfg = os.environ.get("XDG_CONFIG_HOME") or os.path.join(home, ".config")
    return [os.path.join(cfg, "autostart", "signalviewer-update-recover.desktop")]


def _desktop_quote(s: str) -> str:
    """A desktop entry's Exec argument (freedesktop spec: quoted, \\ " ` $ escaped, % doubled)."""
    return '"' + "".join("\\" + c if c in '\\"`$' else c for c in s).replace("%", "%%") + '"'


def guard(updates: str, j: dict, on: bool, prefer: str = "new") -> None:
    """Register (on) or remove the one-shot logon entry that fixes an absent app folder. Never fatal: without it the
    state is still settled by the app's next start whenever its folder is there."""
    try:
        if os.name == "nt":
            _guard_windows(updates, j, on, prefer)
        else:
            _guard_posix(updates, j, on, prefer)
    except Exception as e:               # a policy that forbids it, a read-only profile ...
        _say_to(j, f"the logon guard could not be {'set' if on else 'removed'}: {e}")


def _say_to(j: dict, msg: str) -> None:
    log = j.get("log")
    if isinstance(log, str) and log:
        try:
            with open(log, "a", encoding="utf-8") as f:
                f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
        except OSError:
            pass


def _guard_windows(updates: str, j: dict, on: bool, prefer: str) -> None:
    if sys.platform != "win32":         # Windows only (and mypy then checks the rest as Windows code)
        return
    import winreg
    key = r"Software\Microsoft\Windows\CurrentVersion\RunOnce"
    script = os.path.join(updates, "recover.ps1")
    if not on:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key, 0, winreg.KEY_SET_VALUE) as k:
            try:
                winreg.DeleteValue(k, GUARD)
            except OSError:
                pass
        return
    with open(script, "w", encoding="utf-8-sig") as f:      # a BOM: Windows PowerShell 5 reads it as UTF-8
        f.write(recover_ps1(j, prefer))
    cmd = f'"{_powershell()}" -NoProfile -NonInteractive -ExecutionPolicy Bypass -WindowStyle Hidden -File "{script}"'
    if len(cmd) > 259:                  # RunOnce's limit: then only the app's next start settles it
        raise OSError(f"the command is too long for RunOnce ({len(cmd)} characters)")
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key) as k:
        winreg.SetValueEx(k, GUARD, 0, winreg.REG_SZ, cmd)


def recover_ps1(j: dict, prefer: str) -> str:
    """Values as one JSON line in a single-quoted here-string: no quoting of paths in PowerShell."""
    cfg = {"app": j["appDir"], "new": j["new"], "old": j["old"], "id": j["id"], "prefer": prefer}
    return _PS_RECOVER.replace("__CFG__", json.dumps(cfg))


def recover_sh(j: dict, prefer: str, entries: List[str]) -> str:
    import shlex
    first, second = (j["old"], j["new"]) if prefer == "old" else (j["new"], j["old"])
    return (_SH_RECOVER.replace("__APP__", shlex.quote(j["appDir"])).replace("__FIRST__", shlex.quote(first))
            .replace("__SECOND__", shlex.quote(second)).replace("__ID__", shlex.quote(j["id"]))
            .replace("__ENTRIES__", " ".join(shlex.quote(e) for e in entries)))


def _guard_posix(updates: str, j: dict, on: bool, prefer: str) -> None:
    entries = _autostart_entries()
    script = os.path.join(updates, "recover.sh")
    if not on:
        for e in entries:
            try:
                os.remove(e)
            except OSError:
                pass
        return
    _write_durable(script, recover_sh(j, prefer, entries))
    for e in entries:
        os.makedirs(os.path.dirname(e), exist_ok=True)
        if e.endswith(".plist"):
            import plistlib
            text = plistlib.dumps({"Label": "com.signalviewer.update-recover", "ProgramArguments": ["/bin/sh", script],
                                   "RunAtLoad": True}).decode("utf-8")
        else:
            text = ("[Desktop Entry]\nType=Application\nName=Signal Viewer update recovery\n"
                    f"Exec=/bin/sh {_desktop_quote(script)}\nNoDisplay=true\nX-GNOME-Autostart-enabled=true\n")
        _write_durable(e, text)


def _two_renames(updates: str, j: dict, a: str, b: str, c: str, prefer: str) -> None:
    """a -> b, then c -> a: the app's folder `a` is absent in between - guarded by the logon entry."""
    guard(updates, j, True, prefer)
    try:
        _move(a, b, retry=True)
        _step("gap")
        _move(c, a, retry=True)
    finally:
        if os.path.isdir(_lp(a)):
            guard(updates, j, False)


def settle(updates: str, j: dict, forward: bool = False) -> str:
    """Make the swap of journal `j` whole, whatever point it stopped at: "new" (the new version is the app's folder,
    the old one at <app>.old, the lab in the new one) or "old" (the old version back, the new folder removed, the
    lab back). `forward`: the helper's own swap (the new version goes in). Else the journal's phase decides where
    both are possible: "rollback" puts the old version back, anything else keeps the version that is in place."""
    sid, app, new, old = j["id"], j["appDir"], j["new"], j["old"]
    role = lambda p: _role(p, sid)          # noqa: E731
    rollback = j.get("phase") == "rollback"
    trees = (new, old)
    if role(app) == "absent":               # stopped between two renames: one rename makes it whole
        order = ("old", "new") if rollback else ("new", "old")
        src = next((p for r in order for p in trees if role(p) == r), None)
        if src is None:
            raise _Fail(f"no copy of Signal Viewer was found beside {app}")
        _move(src, app)
        guard(updates, j, False)
    here = "new" if role(app) == "new" else "old"
    want = "new" if forward else "old" if rollback else here
    if here != want:
        other = next((p for p in trees if role(p) == want), None)
        if other is None:
            raise _Fail(f"the {want} version was not found beside {app}")
        spare = next((p for p in trees if role(p) == "absent"), None)
        if _exchange(app, other):
            _step("exchanged")
        else:
            if spare is None:
                raise _Fail(f"no free name beside {app} to swap the folders")
            _two_renames(updates, j, app, spare, other, "old" if rollback else "new")
    _step("swapped")
    if want == "new":
        aside = next((p for p in trees if role(p) == "old"), None)
        if aside == new and role(old) == "absent":
            _move(new, old)
            aside = old
        lab = os.path.join(aside, "lab") if aside else ""
        if lab and os.path.isdir(_lp(lab)):         # the user's lab folder moves into the new version
            _rmtree(os.path.join(app, "lab"))
            _move(lab, os.path.join(app, "lab"))
    else:
        for p in trees:
            if role(p) == "new":
                lab = os.path.join(p, "lab")
                if os.path.isdir(_lp(lab)) and not os.path.lexists(_lp(os.path.join(app, "lab"))):
                    _move(lab, os.path.join(app, "lab"))
                _rmtree(p)
    if not forward:                         # the helper's swap keeps the marker until it commits (or rolls back)
        _unmark(app)
    return want


def journal_alive(j: dict) -> bool:
    """The helper that wrote the journal still works on it."""
    try:
        age = time.time() - float(j.get("at") or 0)
    except (TypeError, ValueError):
        age = JOURNAL_STALE + 1
    return age < JOURNAL_STALE and _pid_alive(int(j.get("pid") or 0))


def _write_result(path: str, msg: dict) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(msg, f)
    os.replace(tmp, path)


def recover(updates: str) -> Optional[dict]:
    """The app's start: an update of a portable copy that was interrupted (no helper works on its journal any more)
    is finished or put back now, and the message says which. None when there is nothing to do."""
    j = read_journal(updates)
    if not j or j["kind"] not in PORTABLE_KINDS or journal_alive(j):
        return None
    result = j.get("result") or os.path.join(updates, "last-update.json")
    try:
        got = settle(updates, j)
    except (OSError, _Fail) as e:
        _say_to(j, f"the interrupted update could not be settled yet: {e}")
        return None
    guard(updates, j, False)
    clear_journal(updates)
    clear_pending(updates)
    if got == "new":
        msg = (f"Signal Viewer was updated to version {j['version']}. The update was interrupted (was the computer "
               "switched off?) and was finished at this start.")
    else:
        msg = (f"The update to version {j['version']} was interrupted (was the computer switched off?) and did not "
               f"finish, so version {j['from']} was kept as it was. Choose Try again to install it.")
    out = {"ok": got == "new", "version": j["version"], "from": j["from"], "kind": j["kind"], "message": msg,
           "log": j.get("log") or None, "at": time.time()}
    _say_to(j, "settled after an interruption: " + got)
    _write_result(result, out)
    return out


class _Update:
    def __init__(self, a: argparse.Namespace):
        self.a = a
        self.app = os.path.abspath(a.app_dir).rstrip("\\/")
        self.new, self.old = self.app + ".new", self.app + ".old"
        self.extracted = bool(a.extracted) and os.path.isdir(_lp(a.extracted))
        if self.extracted:                  # the app extracted the package already (normally to <app>.new)
            self.new = os.path.abspath(a.extracted).rstrip("\\/")
        self.restart: List[str] = json.loads(a.restart_cmd)
        self.updates = os.path.dirname(os.path.abspath(a.result))
        self.j: Optional[dict] = None           # the swap's journal once the markers are written

    def say(self, msg: str) -> None:
        try:
            os.makedirs(os.path.dirname(os.path.abspath(self.a.log)), exist_ok=True)
            with open(self.a.log, "a", encoding="utf-8") as f:
                f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
        except OSError:
            pass

    def result(self, ok: bool, message: str, pending: bool = False) -> None:
        msg = {"ok": ok, "version": self.a.version, "from": self.a.from_version, "kind": self.a.kind,
               "message": message, "log": os.path.abspath(self.a.log), "at": time.time()}
        if pending:
            msg["pending"] = True
        os.makedirs(os.path.dirname(os.path.abspath(self.a.result)), exist_ok=True)
        tmp = self.a.result + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(msg, f)
        os.replace(tmp, self.a.result)
        self.say(f"result: ok={ok} - {message}")

    def start(self, extra_env: Optional[Dict[str, str]] = None) -> "subprocess.Popen[bytes]":
        self.say("starting " + " ".join(self.restart))
        cwd = self.app if os.path.isdir(self.app) else os.path.dirname(self.app)
        # U3: this start may come while the journal is still there (the probe) - it is the updater's, not the user's
        return _start_detached(self.restart, cwd, dict(extra_env or {}, **{STARTED_ENV: "1"}))

    def keep_pending(self, why: str) -> int:
        """The folder is in use: the update waits for the next start (counted; MAX_TRIES automatic tries in all)."""
        a = self.a
        prev = read_pending(self.updates)
        tries = (prev["tries"] if prev and prev["version"] == a.version else 0) + 1
        rec = {"version": a.version, "from": a.from_version, "kind": a.kind, "package": os.path.abspath(a.package),
               "appDir": self.app, "extracted": self.new if os.path.isdir(_lp(self.new)) else None,
               "tries": tries, "error": why, "at": time.time()}
        tmp = pending_path(self.updates) + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(rec, f)
            os.replace(tmp, pending_path(self.updates))
        except OSError as e:
            self.say(f"the pending update could not be written: {e}")
        self.say(f"waiting: try {tries} of {MAX_TRIES} - {why}")
        try:
            self.start({TRIED_ENV: "1"})        # this start makes no second try of its own
        except OSError as e:
            self.say(f"could not start the old version: {e}")
        msg = ("The update will be installed the next time Signal Viewer starts and nobody else is using this folder."
               if tries < MAX_TRIES else
               f"The update to version {a.version} was tried {tries} times while the folder was in use ({why}). Close "
               "Signal Viewer everywhere it runs from this folder, then choose Try again in Settings ▸ Updates.")
        self.result(False, msg, pending=True)
        return 1

    def wait_closed(self) -> bool:
        deadline = time.time() + WAIT_PID
        while _pid_alive(self.a.pid):
            if time.time() > deadline:
                return False
            time.sleep(0.2)
        lock = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(self.a.result))), LOCK_NAME)
        deadline = time.time() + 2 * LOCK_STALE
        while time.time() < deadline:
            try:
                if time.time() - os.path.getmtime(lock) > LOCK_STALE:
                    break
            except OSError:
                break
            time.sleep(0.3)
        return True

    def targets(self, root: str) -> List[str]:
        """What the restart command runs from the app's folder (the program, and run.py for the Windows portable),
        relative to it: the new folder must have them before anything is swapped."""
        out = []
        for p in self.restart[:2]:
            ap = os.path.abspath(p)
            if os.path.normcase(ap).startswith(os.path.normcase(self.app + os.sep)):
                out.append(os.path.join(root, os.path.relpath(ap, self.app)))
        return out

    def run(self) -> int:
        a = self.a
        self.say(f"update {a.from_version} -> {a.version} ({a.kind}) of {self.app} from {a.package}")
        if not self.wait_closed():
            self.result(False, f"Signal Viewer did not close, so version {a.version} was not installed. Close every "
                               "Signal Viewer window and choose Update now again.")
            return 1
        try:
            if self.extracted:
                self.say(f"using {self.new}, extracted by the app")
            else:
                self.say(f"extracting to {self.new}")
                _extract(a.package, self.new)
            missing = [t for t in self.targets(self.new) if not os.path.isfile(_lp(t))]
            if missing:
                raise _Fail("the update file does not hold a complete Signal Viewer (" +
                            ", ".join(os.path.relpath(m, self.new) for m in missing) + " missing)")
            exe = self.targets(self.new)[:1]
            if exe and os.name != "nt":             # an archive that lost the executable bit
                os.chmod(exe[0], os.stat(exe[0]).st_mode | 0o111)
            if os.path.lexists(_lp(self.old)):      # left by an update the app has not cleaned yet
                _rmtree(self.old)
                if os.path.lexists(_lp(self.old)):
                    raise _Fail(f"{self.old} is left from an earlier update and could not be removed")
            # SEC2: markers and the journal first (on the disk), then the swap - an interruption from here on is
            # settled by the app's next start (or the logon guard while its folder is absent)
            self.j = {"id": uuid.uuid4().hex, "appDir": self.app, "new": self.new, "old": self.old, "version": a.version,
                      "from": a.from_version, "kind": a.kind, "pid": os.getpid(), "at": time.time(), "phase": "swap",
                      "result": os.path.abspath(a.result), "log": os.path.abspath(a.log)}
            _mark(self.new, "new", self.j["id"])
            _mark(self.app, "old", self.j["id"])
            write_journal(self.updates, self.j)
            _step("marked")
            self.say(f"swapping {self.app} and {self.new} (the old version goes to {self.old})")
            try:
                settle(self.updates, self.j, forward=True)
            except OSError as e:
                if _role(self.app, self.j["id"]) == "old":      # nothing moved: someone uses the folder
                    raise _InUse(f"the app's folder is in use ({e.strerror or e})") from e
                raise
            _step("lab")
            proc = self.start()
            probe = float(os.environ.get("SV_UPDATE_PROBE", PROBE))
            deadline = time.time() + probe
            while time.time() < deadline and proc.poll() is None:
                time.sleep(0.2)
            if proc.poll() not in (None, 0):
                raise _Fail(f"version {a.version} stopped at once with code {proc.returncode}")
            self.j.update(phase="committed", at=time.time())
            write_journal(self.updates, self.j)
            _step("committed")
            settle(self.updates, self.j)
            clear_journal(self.updates)
        except _InUse as e:
            self.forget_swap()
            self.rollback(keep_new=True)
            return self.keep_pending(str(e))
        except Exception as e:
            why = str(e) if isinstance(e, _Fail) else f"{e.__class__.__name__}: {e}"
            self.say("failed: " + why + ("" if isinstance(e, _Fail) else "\n" + traceback.format_exc()))
            clear_pending(self.updates)         # not the folder in use: no automatic try at the next start
            restored = self.rollback()
            if restored:
                try:
                    self.start()
                except OSError as e2:
                    self.say(f"could not start the old version: {e2}")
            self.result(False, f"The update to version {a.version} could not be installed: {why}. " +
                        (f"Version {a.from_version} was started again. " if restored else
                         f"Signal Viewer could not be put back in {self.app}: reinstall it. ") +
                        f"Details: {os.path.abspath(a.log)}")
            return 1
        clear_pending(self.updates)
        self.result(True, f"Signal Viewer was updated to version {a.version}.")
        return 0

    def forget_swap(self) -> None:
        """Nothing was moved (the folder is in use): the markers and the journal go; the extracted folder stays."""
        if self.j:
            _unmark(self.app)
            _unmark(self.new)
            clear_journal(self.updates)
            self.j = None

    def rollback(self, keep_new: bool = False) -> bool:
        """Put the old version back (settle with the journal's phase "rollback" once anything may have moved). True
        when the app's folder is the old version again."""
        try:
            if self.j:
                self.j.update(phase="rollback", at=time.time())
                write_journal(self.updates, self.j)
                _step("rollback")
                settle(self.updates, self.j)
                clear_journal(self.updates)
                self.j = None
            if not keep_new:                    # a pending update keeps its extracted folder for the next try
                _rmtree(self.new)
            _rmtree(self.new + ".part")
            self.say("the old folder is back")
            return os.path.isdir(_lp(self.app))
        except (OSError, _Fail) as e:
            self.say(f"rollback failed: {e}\n{traceback.format_exc()}")
            return False


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog="update-helper", description="Signal Viewer's updater (started by the app).")
    ap.add_argument("--pid", type=int, required=True, help="the app's process: wait until it has ended")
    ap.add_argument("--kind", required=True, choices=PORTABLE_KINDS)
    ap.add_argument("--package", required=True)
    ap.add_argument("--app-dir", required=True)
    ap.add_argument("--restart-cmd", required=True, help="JSON list: the command that starts the app")
    ap.add_argument("--version", required=True)
    ap.add_argument("--from-version", required=True)
    ap.add_argument("--result", required=True)
    ap.add_argument("--log", required=True)
    ap.add_argument("--extracted", default=None, help="the package as the app extracted it (used instead of --package)")
    a = ap.parse_args(argv)
    try:
        if not isinstance(json.loads(a.restart_cmd), list):
            raise ValueError
    except ValueError:
        ap.error("--restart-cmd must be a JSON list")
    return _Update(a).run()


if __name__ == "__main__":
    sys.exit(main())
