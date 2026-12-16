"""The thresholds of the automatic checks on the open files (1.50; svcore/thresholds.py: the layers) - the user's own are the
app's Settings ▸ Events found by themselves (kept in ui_settings.json, so the report, the Checks panel and the command
line read the same), a recording's thresholds file comes over them. `words` says, for a report, which thresholds judged."""
import os
from typing import Any, Dict, List, Mapping, Optional

from app import prefs
from app.report_words import WORDS
from svcore import thresholds as lm

# the command line's --thresholds FILE: one file for every recording of the call
EXPLICIT: Optional[str] = None

S = {
    "en": {"file": "Thresholds of the checks: the file **{file}**", "settings": "Thresholds of the checks: the app's Settings",
           "changed": " - {n} not the default: {list}", "default": "default {v}", "broken": "The thresholds file was not used - {why}",
           "on": "on", "off": "off", "unknown": "Unknown thresholds in the file, left out: {list}",
           "vehicle": "Judged as {kind}"},
    "he": {"file": "ספי הבדיקות: הקובץ **{file}**", "settings": "ספי הבדיקות: ההגדרות של האפליקציה",
           "changed": " - {n} אינם ברירת המחדל: {list}", "default": "ברירת המחדל {v}", "broken": "קובץ הספים לא שימש - {why}",
           "on": "פעיל", "off": "כבוי", "unknown": "ספים לא מוכרים בקובץ, לא נלקחו: {list}",
           "vehicle": "נשפט כ{kind}"},
}
# REV B3: the kinds of vehicle as the words say them
KINDS = {"en": {"aeroplane": "an aeroplane", "multirotor": "a multirotor", "missile": "a missile", "ground": "a ground vehicle"},
         "he": {"aeroplane": "מטוס", "multirotor": "רב־רוטור", "missile": "טיל", "ground": "כלי רכב קרקעי"}}


def user() -> Dict[str, float]:
    """the user's own thresholds (Settings ▸ Events found by themselves)"""
    return lm.clean(prefs.ui_settings().get("autoEvents"))


def user_vehicle() -> str:
    """REV B3: the kind of vehicle chosen in Settings ▸ Events found by themselves ("generic" when none)"""
    v = (prefs.ui_settings().get("autoEvents") or {}).get("vehicle")
    return v if v in lm.VEHICLES else "generic"


def for_path(path: Optional[str], opts: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
    return lm.resolve(path, {**user(), **lm.clean(opts)}, EXPLICIT, user_vehicle())


def recording_of(store, rid: str) -> Optional[str]:
    """the file a run was read from (none for a derived run, a script's output, a live link)"""
    lr = store.runs.get(rid)
    if lr is not None and lr.run.beside:             # RG1: a recording joined from several files - beside its first
        return lr.run.beside
    path = getattr(lr.run, "file_path", None) if lr is not None else None
    return path if path and not path.startswith("python:") and os.path.isfile(path) else None


def for_run(store, rid: str, opts: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
    return for_path(recording_of(store, rid), opts)


def _num(k: str, v: float, lang: str) -> str:
    if k in lm.SWITCHES:
        return S[lang]["on" if v else "off"]
    u = lm.UNITS.get(k) or ""
    return ("%g" % v) + (("" if u.startswith("°") else " ") + u if u else "")


def label(k: str, lang: str) -> str:
    return (WORDS.get(lang, WORDS["en"]).get("setAuto_" + k) or WORDS["en"].get("setAuto_" + k) or k).rstrip(" :־-")


def words(res: Mapping[str, Any], lang: str) -> List[str]:
    """what a report says of the thresholds that judged: nothing when they are the defaults, else where they came from and
    each one that is not the default; a thresholds file that could not be read is said too"""
    W = S[lang if lang in S else "en"]
    out: List[str] = []
    K = KINDS[lang if lang in KINDS else "en"]
    if res.get("vehicle") in K:                           # REV B3: the kind of vehicle the thresholds are of
        out.append(W["vehicle"].format(kind=K[res["vehicle"]]) + ".")
    if res.get("error"):
        out.append("⚠ " + W["broken"].format(why=res["error"]))
    ch = res.get("changed") or {}
    if res.get("file") and not res.get("error"):
        head = W["file"].format(file=os.path.basename(res["file"]))
    elif ch:
        head = W["settings"]
    else:
        return out
    if ch:
        items = ["%s: %s (%s)" % (label(k, lang), _num(k, c["value"], lang), W["default"].format(v=_num(k, c["default"], lang)))
                 for k, c in ch.items()]
        head += W["changed"].format(n=len(ch), list="; ".join(items))
    out.append(head + ".")
    if res.get("unknown"):
        out.append(W["unknown"].format(list=", ".join(res["unknown"])))
    return out


def public(res: Mapping[str, Any]) -> Dict[str, Any]:
    """what the page is told of the thresholds in force"""
    return {"file": res.get("file"), "error": res.get("error"), "note": res.get("note") or "", "unknown": res.get("unknown") or [],
            "changed": res.get("changed") or {}, "vehicle": res.get("vehicle") or "generic"}
