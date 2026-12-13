"""AG12: what the user sees in Signal Viewer now - the open files, the tabs and their plots, the time shown, the
cursors, the notes - so an agent answers about "this" (the plot on screen, the moment under the cursor).

The page keeps its work in ~/.signalviewer/autosave.json, written a second after each change (the same file that
brings the work back after a restart); push.json names the app that runs now. Read only: nothing is sent to the app.
"""
import json
import os
import time
import urllib.request
from typing import Any, Dict, List, Optional


def _app_dir(home: Optional[str] = None) -> str:
    return os.path.join(home or os.path.expanduser("~"), ".signalviewer")


def running(home: Optional[str] = None) -> Optional[str]:
    """The address of the Signal Viewer that runs now, or None."""
    try:
        with open(os.path.join(_app_dir(home), "push.json"), encoding="utf-8") as f:
            url = json.load(f)["url"]
        urllib.request.urlopen(url + "/api/runs", timeout=2).read()
        return url
    except (OSError, ValueError, KeyError):
        return None


def _rng(r: Any) -> Optional[List[float]]:
    return [float(r[0]), float(r[1])] if isinstance(r, list) and len(r) == 2 and all(isinstance(x, (int, float)) for x in r) else None


def look(home: Optional[str] = None) -> Dict[str, Any]:
    """{running, url, age (s since the app wrote it), session, unsaved, files, tabs (active first-class), cursor, notes}.
    OSError when there is no work to read."""
    path = os.path.join(_app_dir(home), "autosave.json")
    url = running(home)
    if not os.path.isfile(path):
        raise OSError("Signal Viewer has no work to show: open a file in the app first (signalviewer-cli open FILE).")
    with open(path, encoding="utf-8") as f:
        st = json.load(f)
    ws = st.get("ws") or {}
    files = {r.get("id"): r for r in st.get("runs") or []}

    def name(sig: str) -> Dict[str, Any]:
        rid, _, sn = sig.partition("/")
        r = files.get(rid)
        return {"signal": sn, "file": r.get("path") if r else None, **({"derived": True} if rid == "derived" else {})}

    view = st.get("view") or {}
    ranges = view.get("ranges") or {}
    tabs = []
    for i, t in enumerate(ws.get("tabs") or []):
        plots = []
        for p in t.get("plots") or []:
            d: Dict[str, Any] = {"title": p.get("title") or "", "mode": p.get("mode") or "time",
                                 "signals": [name(s["sig"]) for s in p.get("signals") or [] if isinstance(s, dict) and s.get("sig")]}
            if p.get("xSignal"):
                d["x"] = name(p["xSignal"])
            shown = _rng(ranges.get(p.get("id"))) or (_rng(ranges.get(t.get("id"))) if t.get("linkX", True) else None)
            if shown:
                d["shown"] = shown
            if d["signals"]:
                plots.append(d)
        tabs.append({"n": i + 1, "name": t.get("name") or "", "active": t.get("id") == ws.get("activeTab"), "plots": plots})
    cur = view.get("cursor") or {}
    cursor = {"t1": cur.get("t1"), **({"t2": cur.get("t2")} if cur.get("dual") else {})} if cur.get("on") and cur.get("t1") is not None else None
    notes = [{"t": n.get("t"), **({"t2": n["t2"]} if n.get("t2") is not None else {}), "text": n.get("text", ""),
              **({"status": n["status"]} if n.get("status") else {})} for n in ws.get("notes") or []]
    return {"running": url is not None, **({"url": url} if url else {}), "age": round(time.time() - os.path.getmtime(path), 1),
            **({"session": st["sessionPath"]} if st.get("sessionPath") else {}), "unsaved": bool(st.get("unsaved")),
            "files": [{"name": r.get("name"), "path": r.get("path")} for r in files.values()],
            "derived": [d.get("name") for d in st.get("derived") or []],
            "tabs": tabs, "cursor": cursor, "notes": notes}
