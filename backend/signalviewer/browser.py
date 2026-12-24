"""AG9: a browser already on this computer (Chrome, Edge, Chromium), run headless - to see an exported page the way
its reader will (`snapshot`: is the map there, did the page's script fail?) and to run the app's own page without a
window (`render`). No new dependency: the browser's own command line (--headless, --screenshot); nothing is fetched
from the network (the pages are offline, and the browser's background traffic is turned off).

SV_CHROMIUM (or SV_BROWSER) names the browser when it is not found by itself."""
import glob
import os
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Any, Dict, List, Optional

# the browser's own traffic (updates, sync, first-run pages) off: the app works offline and so does this
QUIET = ["--no-first-run", "--no-default-browser-check", "--disable-background-networking", "--disable-component-update",
         "--disable-sync", "--disable-default-apps", "--disable-extensions", "--metrics-recording-only",
         "--disable-features=Translate,MediaRouter,OptimizationHints", "--mute-audio"]


def candidates() -> List[str]:
    """Where Chrome / Edge / Chromium usually are, in the order tried."""
    env = [os.environ.get(k) for k in ("SV_CHROMIUM", "SV_BROWSER")]
    names = ["google-chrome", "google-chrome-stable", "chrome", "chromium", "chromium-browser", "msedge", "microsoft-edge",
             "microsoft-edge-stable"]
    found = [shutil.which(n) for n in names]
    pf = [os.environ.get(k) for k in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")]
    win = [os.path.join(p, *rel) for p in pf if p for rel in (("Google", "Chrome", "Application", "chrome.exe"),
                                                                ("Microsoft", "Edge", "Application", "msedge.exe"),
                                                                ("Chromium", "Application", "chrome.exe"))]
    mac = ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
           "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
           "/Applications/Chromium.app/Contents/MacOS/Chromium"]
    pw = sorted(glob.glob("/opt/pw-browsers/chromium-*/chrome-linux*/chrome")) + \
        sorted(glob.glob(os.path.expanduser("~/.cache/ms-playwright/chromium-*/chrome-*/chrome*")))
    return [p for p in env + found + win + mac + pw if p]


def find() -> Optional[str]:
    for p in candidates():
        if os.path.isfile(p) and os.access(p, os.X_OK):
            return p
    return None


def need() -> str:
    exe = find()
    if not exe:
        raise OSError("No Chrome, Edge or Chromium found to look at the page with. Install one, or name it: "
                      "SV_CHROMIUM=/path/to/chrome.")
    return exe


def args(exe: str, profile: str, width: int, height: int) -> List[str]:
    a = [exe, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={profile}",
         f"--window-size={width},{height}", *QUIET]
    if sys.platform.startswith("linux") and os.geteuid() == 0:     # a container / CI as root: Chrome refuses its sandbox
        a.append("--no-sandbox")
    if sys.platform == "darwin":     # a fresh profile asks the Keychain for its password store: headless, nobody answers
        a.append("--use-mock-keychain")
    return a


def url_of(path_or_url: str) -> str:
    if re.match(r"^[a-z]+://", path_or_url):
        return path_or_url
    from pathlib import Path
    return Path(os.path.abspath(path_or_url)).as_uri()


_ERR = re.compile(r'CONSOLE\(\d+\)\] "(Uncaught [^"]*|[^"]*Error[^"]*)"|"Uncaught ([^"]*)"')


def look(png: str) -> Dict[str, Any]:
    """Is a picture blank? The share of pixels unlike the most common colour, and how many colours (a map with
    tiles has hundreds; an empty page or a grey box a handful)."""
    from PIL import Image
    im = Image.open(png).convert("RGB")
    small = im.resize((min(400, im.width), max(1, int(im.height * min(400, im.width) / im.width))))
    colors = small.getcolors(maxcolors=1 << 20) or []
    total = small.width * small.height
    top = max((c for c, _ in colors), default=total)
    return {"colours": len(colors), "ink": round(1 - top / total, 4), "width": im.width, "height": im.height,
            "blank": len(colors) < 12 or (1 - top / total) < 0.002}


def snapshot(page: str, out: str, width: int = 1280, height: int = 800, wait: float = 15.0) -> Dict[str, Any]:
    """A picture of a page as a reader opens it (its scripts run for up to `wait` seconds of the page's time), the
    script errors it printed, and whether it looks blank."""
    exe = need()
    if not re.match(r"^[a-z]+://", page) and not os.path.isfile(page):
        raise OSError(f"No such page: {page}.")
    out = os.path.abspath(out)
    with tempfile.TemporaryDirectory(prefix="sv-browser-") as prof:
        cmd = args(exe, prof, width, height) + [f"--virtual-time-budget={int(wait * 1000)}", "--enable-logging=stderr",
                                                "--v=0", f"--screenshot={out}", url_of(page)]
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=max(60.0, wait * 4), errors="replace")
        except subprocess.TimeoutExpired:
            raise OSError(f"The browser did not finish drawing {page} in time.") from None
    if not os.path.isfile(out):
        tail = "\n".join((p.stderr or "").strip().splitlines()[-3:])
        raise OSError(f"The browser made no picture of {page} ({tail or 'exit code %s' % p.returncode}).")
    errors = []
    for m in _ERR.finditer(p.stderr or ""):
        e = (m.group(1) or m.group(2) or "").strip()
        if e and e not in errors:
            errors.append(e)
    return {"page": page, "out": out, "browser": exe, "errors": errors[:20], **look(out)}


def print_pdf(page: str, out: str, wait: float = 10.0) -> None:
    """A page printed to a PDF, as *Print* does (its own @page size, no header line). OSError: no browser, or no file came."""
    exe = need()
    out = os.path.abspath(out)
    with tempfile.TemporaryDirectory(prefix="sv-browser-") as prof:
        cmd = args(exe, prof, 1000, 1400) + [f"--virtual-time-budget={int(wait * 1000)}", "--no-pdf-header-footer", "--print-to-pdf-no-header", f"--print-to-pdf={out}", url_of(page)]
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=max(60.0, wait * 4), errors="replace")
        except subprocess.TimeoutExpired:
            raise OSError(f"The browser did not finish printing {page} in time.") from None
    if not os.path.isfile(out) or not os.path.getsize(out):
        raise OSError(f"The browser printed nothing ({'exit code %s' % p.returncode}).")
