"""U2 / U3: the installer's update.ps1 (app/update_helper.py _PS1) run for real by PowerShell 7 (`pwsh`, on the CI's
Linux and macOS runners; skipped where it is missing). Setup and the new version are small shell scripts; Windows-only
parts (the registry guard, Windows' approval, the window styles) are out of play: Start-Process is wrapped to drop
-WindowStyle / -Verb, which pwsh refuses off Windows. The field case of 1.58.1 -> 1.59.0: Setup ends well, the new
version answers its check, but <app>.old has gone meanwhile - the update is kept and reported as done."""
import json
import os
import shutil
import stat
import subprocess
import sys

import pytest

from app import update_helper as uh

PWSH = shutil.which("pwsh")
pytestmark = pytest.mark.skipif(PWSH is None or os.name == "nt", reason="needs PowerShell 7 (pwsh) off Windows")

WRAP = r"""
function global:Start-Process {
  param([string]$FilePath, $ArgumentList, [string]$WorkingDirectory, $WindowStyle, $Verb, [switch]$PassThru, [switch]$Wait)
  $p = @{ FilePath = $FilePath }
  if ($ArgumentList) { $p.ArgumentList = $ArgumentList }
  if ($WorkingDirectory) { $p.WorkingDirectory = $WorkingDirectory }
  Microsoft.PowerShell.Management\Start-Process @p -PassThru:$PassThru -Wait:$Wait
}
& $args[0] -Phase $args[1]
"""


def _exe(path, body):
    path.write_text("#!/bin/sh\n" + body + "\n", encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return str(path)


def _setup(tmp_path, setup_code=0, probe_removes_old=False):
    app = tmp_path / "Signal Viewer"
    app.mkdir()
    (app / "VERSION").write_text("1.1.0", encoding="utf-8")
    old = str(app) + ".old"
    marks = tmp_path / "marks"
    marks.mkdir()
    # Setup writes the new version over the folder (and may then fail); the new version's `cli --version` (the probe)
    # may remove <app>.old - whoever did that in the field, the copy is gone by the time the marker is written
    setup = _exe(tmp_path / "setup.sh", f'echo 1.2.0 > "{app}/VERSION"\nexit {setup_code}')
    probe = ('if [ "$1" = cli ]; then ' + (f'rm -rf "{old}"; ' if probe_removes_old else '') + 'exit 0; fi\n'
             f'echo "$SV_UPDATE_RESTART" > "{marks}/started-$(cat "{app}/VERSION")"\nexit 0')
    exe = _exe(app / "SignalViewer", probe)
    helper = tmp_path / "home" / "updates" / "helper"
    helper.mkdir(parents=True)
    cfg = {"pid": 2 ** 22 + 7, "kind": uh.INSTALLER_KIND, "package": setup, "appDir": str(app), "restart": [exe],
           "version": "1.2.0", "from": "1.1.0", "result": str(tmp_path / "home" / "updates" / "last-update.json"),
           "log": str(tmp_path / "home" / "logs" / "update.log"), "lock": str(tmp_path / "home" / "starting.lock"),
           "setupLog": str(tmp_path / "home" / "logs" / "update-setup.log"), "backup": old, "allUsers": False,
           "elevate": False, "script": str(helper / "update.ps1"), "ps": PWSH, "phaseFile": str(helper / "phase.json"),
           "journal": str(tmp_path / "home" / "updates" / "swap.json"), "progress": "",
           "progressDone": str(helper / "progress.done")}
    (tmp_path / "home" / "logs").mkdir()
    with open(cfg["script"], "w", encoding="utf-8-sig") as f:
        f.write(uh.installer_script(cfg))
    (tmp_path / "wrap.ps1").write_text(WRAP, encoding="utf-8")
    return app, cfg, marks


def _run(tmp_path, cfg, phase):
    r = subprocess.run([PWSH, "-NoProfile", "-NonInteractive", "-File", str(tmp_path / "wrap.ps1"), cfg["script"], phase],
                       capture_output=True, text=True, timeout=120, env=dict(os.environ, SV_UPDATE_RESTART=""))
    return r


def _log(cfg):
    return open(cfg["log"], encoding="utf-8-sig").read() if os.path.exists(cfg["log"]) else ""


def test_installed_and_checked_with_the_copy_gone_is_kept(tmp_path):
    app, cfg, _ = _setup(tmp_path, probe_removes_old=True)
    _run(tmp_path, cfg, "install")
    out = json.loads(open(cfg["phaseFile"], encoding="utf-8-sig").read())
    assert out["code"] == 0 and out["probe"] == 0, _log(cfg)
    assert not out["error"] and out["restored"] is False, _log(cfg)
    assert (app / "VERSION").read_text().strip() == "1.2.0"
    assert "the installed marker could not be written" in _log(cfg)


def test_a_setup_that_fails_puts_the_copy_back(tmp_path):
    app, cfg, _ = _setup(tmp_path, setup_code=5)
    _run(tmp_path, cfg, "install")
    out = json.loads(open(cfg["phaseFile"], encoding="utf-8-sig").read())
    assert out["code"] == 5 and out["restored"] is True, _log(cfg)
    assert (app / "VERSION").read_text().strip() == "1.1.0"
    assert not os.path.exists(str(app) + ".old")


def test_the_whole_update_reports_the_version_installed_and_marks_its_own_start(tmp_path):
    """The main phase: the field case ends as a success (journal gone, one message), and the app it starts again
    carries SV_UPDATE_RESTART, so run.py lets it start while the journal may still be there (U3)."""
    app, cfg, marks = _setup(tmp_path, probe_removes_old=True)
    r = _run(tmp_path, cfg, "main")
    res = json.loads(open(cfg["result"], encoding="utf-8-sig").read())
    assert res["ok"] is True and res["message"] == "Signal Viewer was updated to version 1.2.0.", (r.stdout, r.stderr, _log(cfg))
    assert not os.path.exists(cfg["journal"])
    assert (marks / "started-1.2.0").read_text().strip() == "1"
    assert os.path.exists(cfg["progressDone"])           # U4: the small window closes once the app starts again
