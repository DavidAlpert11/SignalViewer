"""U3: the PC does not go to sleep while a round runs (the screen may). Asked of the system in its own way and let go at the
end - also when the app is killed, as each request lives with this process. Not possible here: nothing is said, the round
runs as before. `slept` notices a sleep that came anyway (a closed lid, a battery)."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from typing import Any, List, Optional

GAP_S = 60.0                               # a thread that looks twice a second and was away this long: the PC slept


class Awake:
    """Held by one thread from `hold` to `let_go` (Windows ties the request to the thread that made it)."""

    def __init__(self) -> None:
        self.on = False
        self.proc: Optional[subprocess.Popen] = None

    def hold(self) -> None:
        if self.on:
            return
        self.on = True
        if sys.platform == "win32":
            _windows(0x80000000 | 0x00000001)        # ES_CONTINUOUS | ES_SYSTEM_REQUIRED
            return
        cmd = _command()
        if cmd:
            try:
                self.proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            except OSError:
                self.proc = None

    def let_go(self) -> None:
        if not self.on:
            return
        self.on = False
        if sys.platform == "win32":
            _windows(0x80000000)                     # ES_CONTINUOUS alone: as before
        elif self.proc is not None:
            try:
                os.killpg(self.proc.pid, 15)         # systemd-inhibit and the `tail` it holds for
                self.proc.wait(5)
            except (OSError, subprocess.TimeoutExpired):
                pass
            self.proc = None


def _command() -> List[str]:
    """A program that keeps the PC awake for as long as this process lives; [] when the system has none."""
    pid = str(os.getpid())
    if sys.platform == "darwin" and shutil.which("caffeinate"):
        return ["caffeinate", "-i", "-w", pid]
    if sys.platform.startswith("linux") and shutil.which("systemd-inhibit") and shutil.which("tail"):
        return ["systemd-inhibit", "--what=idle:sleep", "--who=Signal Viewer", "--why=A round of runs is running", "--mode=block",
                "tail", f"--pid={pid}", "-f", "/dev/null"]
    return []


def _windows(flags: int) -> Any:
    try:
        import ctypes
        return ctypes.windll.kernel32.SetThreadExecutionState(ctypes.c_uint(flags))      # type: ignore[attr-defined]
    except (AttributeError, OSError):
        return 0


def slept(before: float, now: float) -> bool:
    """Two looks by the clock on the wall, one right after the other: was the PC away between them?"""
    return now - before > GAP_S
