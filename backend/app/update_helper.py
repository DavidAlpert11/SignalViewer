"""UP5 / UP6 (docs/dev/contracts_up_mr.md §1): replaces the installed app with a newer package once the app has closed,
and starts it again. Any failure puts the old folder back, starts it, and leaves a message the app shows at its next
start (`--result`, an UpdateMessage).

`launch(...)` runs inside the app (updates' apply): it starts the helper detached, from outside the app's folder where
that folder would be locked, and returns; the app then closes the way it closes today.
- Windows portable: this file, copied as `sv_update_helper.py`, runs with copies of `runtime\\`'s top-level files
  (a DLL or .pyd loaded from the app's folder would lock it, and the folder must be renamed).
- Linux / macOS portable: `<app>/SignalViewer update-helper ...` (run.py). POSIX renames a folder with a running program
  in it; everything is imported (and the package extracted) before the first rename.
- Windows installer: a generated PowerShell script (update.ps1) runs the new Setup silently over the folder; Setup
  itself replaces SignalViewer.exe. Setup does not put back files it replaced when it fails: the script then starts
  whatever is in the folder again and reports the failure (the user runs the new Setup by hand).

The helper itself (`main`, the command line of the contract):
  python update_helper.py --pid N --kind K --package P --app-dir D --restart-cmd '<JSON list>' --version V
                          --from-version V0 --result <...>/last-update.json --log <...>/update.log
Standard library only at import time (py7zr is imported only to read a .7z): the Windows copy runs with no site-packages.
"""
import argparse
import ctypes  # noqa: F401 - Windows: waiting for the app's process (imported here: nothing is imported after a rename)
import json
import os
import shutil
import subprocess
import sys
import time
import traceback
import zipfile
from typing import Callable, Dict, List, Optional

PORTABLE_KINDS = ("windows-x64-portable", "linux-x64-portable", "macos-arm64-portable")
INSTALLER_KIND = "windows-x64-installer"
WAIT_PID = 120.0            # how long the app may take to close
LOCK_NAME = "starting.lock"  # app/instance.py: a start that is still starting
LOCK_STALE = 30.0           # instance.WAIT: a lock older than this was left by a start that crashed
RENAME_WAIT = 30.0          # Windows: a file still open in the folder (antivirus, an Explorer window) - try again
PROBE = 8.0                 # the restarted app must not stop with an error within this time (SV_UPDATE_PROBE)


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
    return env


def _start_detached(cmd: List[str], cwd: str) -> "subprocess.Popen[bytes]":
    """Start a program that outlives this process (and has no console). Never with the working folder inside the
    app's folder: on Windows that would lock it."""
    kw: dict = {"cwd": cwd, "env": _clean_env(), "stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL,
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


def cannot_write_message(kind: str, target: str, package: str) -> str:
    """Why the app cannot update itself in `target`, with what to do. The installer kind there is an install for all
    users (Program Files): only an administrator can replace it, and the app never asks for those rights itself."""
    if kind == INSTALLER_KIND:
        return (f"Signal Viewer is installed for all users ({target}), so updating it needs administrator rights. "
                f"Run the new Setup yourself as administrator (right-click it, Run as administrator): {package}")
    return (f"Signal Viewer cannot write to {target}, so it cannot update itself there. Extract the new version by "
            f"hand into a folder you can write to ({package}), or ask the computer's administrator.")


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
                from_version: str, result: str, log: str) -> List[str]:
    """The helper's command line (the contract's, in its order)."""
    return ["--pid", str(pid), "--kind", kind, "--package", package, "--app-dir", app_dir,
            "--restart-cmd", json.dumps(restart_cmd), "--version", version, "--from-version", from_version,
            "--result", result, "--log", log]


def launch(kind: str, package: str, app_dir: str, pid: int, restart_cmd: List[str], version: str,
           from_version: str) -> None:
    """Start the helper that updates `app_dir` from `package` once process `pid` has ended, and return at once.
    Raises UpdateError (its text for the user) when the update cannot start; nothing was changed then."""
    if kind not in PORTABLE_KINDS + (INSTALLER_KIND,):
        raise UpdateError(f"This kind of install ({kind}) cannot update itself. Install the new version by hand.")
    package, app_dir = os.path.abspath(package), os.path.abspath(app_dir).rstrip("\\/")
    if not os.path.isfile(package):
        raise UpdateError(f"The update file is missing ({package}). Check for updates again.")
    if not os.path.isdir(app_dir):
        raise UpdateError(f"The app's folder was not found ({app_dir}). Install the new version by hand.")
    target = app_dir if kind == INSTALLER_KIND else os.path.dirname(app_dir)
    if not _writable(target):
        raise UpdateError(cannot_write_message(kind, target, package))
    if not restart_cmd:
        raise UpdateError("Internal error: no command to start the app again. Install the new version by hand.")
    home = _home()
    updates = os.path.join(home, "updates")
    helper = os.path.join(updates, "helper")
    result = os.path.join(updates, "last-update.json")
    log = os.path.join(os.environ.get("SV_LOG_DIR") or os.path.join(home, "logs"), "update.log")
    try:
        shutil.rmtree(helper, ignore_errors=True)
        os.makedirs(helper, exist_ok=True)
        os.makedirs(os.path.dirname(log), exist_ok=True)
        if os.path.exists(result):
            os.remove(result)         # an old message must not stand for this update
        args = helper_args(kind, package, app_dir, pid, restart_cmd, version, from_version, result, log)
        if kind == "windows-x64-portable":
            cmd = _windows_portable_helper(app_dir, helper) + args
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


def _windows_portable_helper(app_dir: str, helper: str) -> List[str]:
    """Copies of runtime\\'s top-level files (python, its DLLs, .pyd, the standard library zip, ._pth) and of this file."""
    runtime = os.path.join(app_dir, "runtime")
    names = [n for n in os.listdir(runtime) if os.path.isfile(os.path.join(runtime, n))]
    if "pythonw.exe" not in names:
        raise UpdateError(f"The app's Python was not found in {runtime}. Install the new version by hand.")
    for n in names:
        shutil.copy2(os.path.join(runtime, n), os.path.join(helper, n))
    script = os.path.join(helper, "sv_update_helper.py")
    shutil.copy2(os.path.abspath(__file__), script)
    return [os.path.join(helper, "pythonw.exe"), script]


# The installer kind: Setup replaces SignalViewer.exe and the folder it runs from, so nothing of the app can run here.
# Values come as one JSON (no quoting of paths in PowerShell). A failed Setup does not put back the files it replaced:
# the script starts the app again and reports the failure with the Setup log.
_PS1 = r"""# Signal Viewer update (UP6) - generated by app/update_helper.py; safe to delete
$ErrorActionPreference = 'Stop'
$cfg = @'
__CFG__
'@ | ConvertFrom-Json
function Log($m) {
  try { Add-Content -LiteralPath $cfg.log -Value ((Get-Date -Format 'yyyy-MM-dd HH:mm:ss') + ' ' + $m) -Encoding UTF8 } catch {}
}
function Result($ok, $msg) {
  $o = [ordered]@{ ok = $ok; version = $cfg.version; from = $cfg.from; kind = $cfg.kind; message = $msg; log = $cfg.log;
                   at = [double]([DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()) / 1000 }
  [IO.File]::WriteAllText($cfg.result, ($o | ConvertTo-Json -Compress), (New-Object Text.UTF8Encoding $false))
}
function Restart() {
  $exe = $cfg.restart[0]
  $rest = @($cfg.restart | Select-Object -Skip 1 | ForEach-Object { if ($_ -match '\s') { '"' + $_ + '"' } else { $_ } })
  Log ('starting ' + ($cfg.restart -join ' '))
  if ($rest.Count) { Start-Process -FilePath $exe -ArgumentList $rest -WorkingDirectory $cfg.appDir }
  else { Start-Process -FilePath $exe -WorkingDirectory $cfg.appDir }
}
try {
  Log ('update ' + $cfg.from + ' -> ' + $cfg.version + ' (' + $cfg.kind + ') of ' + $cfg.appDir + ' from ' + $cfg.package)
  $p = Get-Process -Id $cfg.pid -ErrorAction SilentlyContinue
  if ($p -and -not $p.WaitForExit(__WAIT_MS__)) {
    Log 'the app did not close'
    Result $false ('Signal Viewer did not close, so version ' + $cfg.version + ' was not installed. Close every Signal Viewer window and choose Update now again.')
    exit 1
  }
  # the app's worker processes (the same exe) end a moment after it; and a start that is still starting
  $deadline = (Get-Date).AddSeconds(60)
  while ((Get-Date) -lt $deadline) {
    $left = @(Get-Process -Name 'SignalViewer' -ErrorAction SilentlyContinue | Where-Object { $_.Path -and $_.Path.StartsWith($cfg.appDir, [StringComparison]::OrdinalIgnoreCase) })
    $lock = Get-Item -LiteralPath $cfg.lock -ErrorAction SilentlyContinue
    $busy = $lock -and ((Get-Date) - $lock.LastWriteTime).TotalSeconds -lt __LOCK_STALE__
    if (-not $left.Count -and -not $busy) { break }
    Start-Sleep -Milliseconds 500
  }
  $argsLine = '/VERYSILENT /SUPPRESSMSGBOXES /CURRENTUSER /NORESTART /DIR="' + $cfg.appDir + '" /LOG="' + $cfg.setupLog + '"'
  Log ('running ' + $cfg.package + ' ' + $argsLine)
  $s = Start-Process -FilePath $cfg.package -ArgumentList $argsLine -Wait -PassThru
  $code = $s.ExitCode
  Log ('Setup ended with code ' + $code)
  Restart
  if ($code -eq 0) {
    Result $true ('Signal Viewer was updated to version ' + $cfg.version + '.')
  } else {
    Result $false ('The update to version ' + $cfg.version + ' could not be installed (Setup code ' + $code + '). Version ' + $cfg.from + ' was started again. Run ' + $cfg.package + ' by hand, or see the log: ' + $cfg.setupLog)
  }
} catch {
  Log ('failed: ' + $_)
  try { Restart } catch { Log ('could not start the app: ' + $_) }
  Result $false ('The update to version ' + $cfg.version + ' failed (' + $_ + '). Version ' + $cfg.from + ' was started again. See the log: ' + $cfg.log)
}
"""


def installer_script(cfg: dict) -> str:
    return (_PS1.replace("__CFG__", json.dumps(cfg)).replace("__WAIT_MS__", str(int(WAIT_PID * 1000)))
            .replace("__LOCK_STALE__", str(int(LOCK_STALE))))


def _installer_script(helper: str, kind: str, package: str, app_dir: str, pid: int, restart_cmd: List[str],
                      version: str, from_version: str, result: str, log: str) -> List[str]:
    cfg = {"pid": pid, "kind": kind, "package": package, "appDir": app_dir, "restart": restart_cmd,
           "version": version, "from": from_version, "result": result, "log": log,
           "lock": os.path.join(os.path.dirname(os.path.dirname(result)), LOCK_NAME),
           "setupLog": os.path.join(os.path.dirname(log), "update-setup.log")}
    script = os.path.join(helper, "update.ps1")
    with open(script, "w", encoding="utf-8-sig") as f:     # a BOM: Windows PowerShell 5 reads a file without one as ANSI
        f.write(installer_script(cfg))
    ps = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
    return [ps if os.path.isfile(ps) else "powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
            "-WindowStyle", "Hidden", "-File", script]


# ---------------------------------------------------------------------------------------------- the helper
class _Fail(Exception):
    """A failure whose text is already for the user."""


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


def _retry(what: Callable[[], None], wait: float = RENAME_WAIT) -> None:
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


def _extract(package: str, dest: str) -> None:
    """The package into `dest`: its single top folder (SignalViewer/) becomes `dest`."""
    stage = dest + ".part"
    _rmtree(stage)
    _rmtree(dest)
    os.makedirs(_lp(stage))
    low = package.lower()
    if low.endswith(".zip"):
        try:
            with zipfile.ZipFile(package) as z:
                for info in z.infolist():
                    out = z.extract(info, _lp(stage))
                    mode = (info.external_attr >> 16) & 0o777
                    if os.name != "nt" and mode and not info.is_dir():
                        os.chmod(out, mode)
        except (zipfile.BadZipFile, EOFError, ValueError) as e:
            raise _Fail(f"the update file is damaged ({e})") from e
    elif low.endswith(".7z"):
        try:
            import py7zr
        except ImportError as e:
            raise _Fail("this app cannot read a .7z update (use the .zip package)") from e
        try:
            with py7zr.SevenZipFile(package, mode="r") as z:
                z.extractall(path=_lp(stage))
        except OSError:
            raise
        except Exception as e:      # Bad7zFile, CrcError, a broken stream (lzma / zstd errors) ...
            raise _Fail(f"the update file is damaged ({e.__class__.__name__}: {e})") from e
    else:
        raise _Fail(f"not a package this app can install ({os.path.basename(package)})")
    top = os.listdir(_lp(stage))
    root = os.path.join(stage, top[0]) if len(top) == 1 and os.path.isdir(_lp(os.path.join(stage, top[0]))) else stage
    os.rename(_lp(root), _lp(dest))
    _rmtree(stage)


class _Update:
    def __init__(self, a: argparse.Namespace):
        self.a = a
        self.app = os.path.abspath(a.app_dir).rstrip("\\/")
        self.new, self.old = self.app + ".new", self.app + ".old"
        self.restart: List[str] = json.loads(a.restart_cmd)

    def say(self, msg: str) -> None:
        try:
            os.makedirs(os.path.dirname(os.path.abspath(self.a.log)), exist_ok=True)
            with open(self.a.log, "a", encoding="utf-8") as f:
                f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
        except OSError:
            pass

    def result(self, ok: bool, message: str) -> None:
        msg = {"ok": ok, "version": self.a.version, "from": self.a.from_version, "kind": self.a.kind,
               "message": message, "log": os.path.abspath(self.a.log), "at": time.time()}
        os.makedirs(os.path.dirname(os.path.abspath(self.a.result)), exist_ok=True)
        tmp = self.a.result + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(msg, f)
        os.replace(tmp, self.a.result)
        self.say(f"result: ok={ok} - {message}")

    def start(self) -> "subprocess.Popen[bytes]":
        self.say("starting " + " ".join(self.restart))
        cwd = self.app if os.path.isdir(self.app) else os.path.dirname(self.app)
        return _start_detached(self.restart, cwd)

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
        swapped = lab_moved = False
        try:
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
            self.say(f"renaming {self.app} -> {self.old}")
            try:
                _retry(lambda: os.rename(_lp(self.app), _lp(self.old)))
            except OSError as e:
                raise _Fail(f"the app's folder is in use ({e.strerror or e}) - close any window or program that "
                            "uses it and try again") from e
            swapped = True
            lab = os.path.join(self.old, "lab")
            if os.path.isdir(_lp(lab)):             # the lab folder the user put beside the app (prefs._beside_app)
                _rmtree(os.path.join(self.new, "lab"))
                os.rename(_lp(lab), _lp(os.path.join(self.new, "lab")))
                lab_moved = True
            self.say(f"renaming {self.new} -> {self.app}")
            _retry(lambda: os.rename(_lp(self.new), _lp(self.app)))
            proc = self.start()
            probe = float(os.environ.get("SV_UPDATE_PROBE", PROBE))
            deadline = time.time() + probe
            while time.time() < deadline and proc.poll() is None:
                time.sleep(0.2)
            if proc.poll() not in (None, 0):
                raise _Fail(f"version {a.version} stopped at once with code {proc.returncode}")
        except Exception as e:
            why = str(e) if isinstance(e, _Fail) else f"{e.__class__.__name__}: {e}"
            self.say("failed: " + why + ("" if isinstance(e, _Fail) else "\n" + traceback.format_exc()))
            restored = self.rollback(swapped, lab_moved)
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
        self.result(True, f"Signal Viewer was updated to version {a.version}.")
        return 0

    def rollback(self, swapped: bool, lab_moved: bool) -> bool:
        """Put the old folder back. True when the app's folder is the old version again."""
        try:
            if swapped:
                if os.path.lexists(_lp(self.old)):
                    if os.path.lexists(_lp(self.app)):
                        _retry(lambda: os.rename(_lp(self.app), _lp(self.new)))
                    if lab_moved:
                        lab = os.path.join(self.new, "lab")
                        if os.path.isdir(_lp(lab)):
                            os.rename(_lp(lab), _lp(os.path.join(self.old, "lab")))
                    _retry(lambda: os.rename(_lp(self.old), _lp(self.app)))
            _rmtree(self.new)
            _rmtree(self.new + ".part")
            self.say("the old folder is back")
            return os.path.isdir(_lp(self.app))
        except OSError as e:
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
    a = ap.parse_args(argv)
    try:
        if not isinstance(json.loads(a.restart_cmd), list):
            raise ValueError
    except ValueError:
        ap.error("--restart-cmd must be a JSON list")
    return _Update(a).run()


if __name__ == "__main__":
    sys.exit(main())
