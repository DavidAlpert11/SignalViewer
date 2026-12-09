"""The thresholds the automatic checks judge by, in one place (1.50): the chain end to end (svcore/chain.py), a flight
log's health (svcore/health.py) and any file's own check (svcore/autocheck.py). Three layers, the later over the
earlier:

  1. the defaults (each module's DEFAULTS),
  2. the user's own - the app's Settings ▸ Events found by themselves,
  3. the thresholds file kept with a recording: `<name>.thresholds.json` beside it, else a `thresholds.json` in its folder -
     {"thresholds": {"rollMax": 85, "biasHeading": 8, ...}, "note": "..."} - the bounds of THIS vehicle, read by the app and
     by the command line alike. The app shows it, writes it and removes it (the Checks panel).

Whoever reports a finding says which thresholds judged it (`resolve` answers the values and where each came from)."""
import json
import os
from typing import Any, Dict, Mapping, Optional

from svcore import autocheck, chain, health

DEFAULTS: Dict[str, float] = {**chain.DEFAULTS, **health.DEFAULTS, **autocheck.DEFAULTS}
NEXT_TO = "thresholds.json"
# each threshold's unit, as the app's Settings shows it (frontend/src/autoSettings.ts; a test keeps the two equal)
UNITS: Dict[str, str] = {
    "rollMax": "°", "pitchMax": "°", "alphaMin": "°", "alphaMax": "°", "betaMax": "°", "nzMin": "g", "nzMax": "g", "rateMax": "°/s",
    "speedMax": "m/s", "belowStart": "m", "boundMin": "s", "trkFrac": "%", "trkMin": "s", "trkDelay": "s", "trkErr": "s",
    "overshoot": "%", "satShare": "%", "navErr": "m", "wpRadius": "m", "xtrack": "m", "miss": "m", "r2": "", "endHeight": "m",
    "biasAlt": "m", "biasHeading": "°", "biasSpeed": "m/s", "biasRange": "m", "biasPos": "m", "sensorLag": "s", "sensorGap": "s",
    "magDecl": "°", "modelSigns": "",
    "vibWarn": "m/s²", "vibErr": "m/s²", "clipErr": "", "satsWarn": "", "satsErr": "", "hdopMax": "", "ekfWarn": "",
    "vccLo": "V", "vccHi": "V", "vccErr": "V", "motorSpread": "%", "motorSat": "%",
    "anyOsc": "%", "anyTrkRms": "%", "anyTrkBias": "%", "anyOvershoot": "%",
}
# a threshold that is a switch (1 / 0; true / false in a file)
SWITCHES = ("modelSigns",)


class ThresholdsError(ValueError):
    """The thresholds file itself is wrong - said to the user, the file's thresholds are not used."""


def clean(d: Any) -> Dict[str, float]:
    """the known thresholds of a mapping, as numbers (anything else is left out)"""
    if not isinstance(d, Mapping):
        return {}
    out: Dict[str, float] = {}
    for k, v in d.items():
        if k in DEFAULTS and isinstance(v, (int, float)) and v == v and abs(v) != float("inf"):
            out[k] = float(v)
    return out


def file_for(path: Optional[str]) -> Optional[str]:
    """the thresholds file of a recording: `<name>.thresholds.json` beside it, else `thresholds.json` in its folder"""
    if not path:
        return None
    own = own_file(path)
    if os.path.isfile(own):
        return own
    near = os.path.join(os.path.dirname(os.path.abspath(path)), NEXT_TO)
    return near if os.path.isfile(near) else None


def own_file(path: str) -> str:
    return os.path.splitext(path)[0] + ".thresholds.json"


def load(path: str) -> Dict[str, Any]:
    """{"values": {...}, "note": str, "unknown": [names the app does not know]}; ThresholdsError when it cannot be read"""
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
    except OSError as e:
        raise ThresholdsError(f"Cannot read the thresholds file {path}: {e.strerror or e}.") from None
    except ValueError as e:
        raise ThresholdsError(f"The thresholds file {path} is not valid JSON: {e}.") from None
    lim = d.get("thresholds") if isinstance(d, dict) else None
    if not isinstance(lim, dict):
        raise ThresholdsError(f'The thresholds file {path} has no "thresholds": expected {{"thresholds": {{"rollMax": 85, ...}}}}.')
    bad = [k for k, v in lim.items() if k in DEFAULTS and not isinstance(v, (int, float))]
    if bad:
        raise ThresholdsError(f"The thresholds file {path}: {', '.join(sorted(bad))} must be a number.")
    return {"values": clean(lim), "note": str(d.get("note") or "")[:500], "unknown": sorted(k for k in lim if k not in DEFAULTS)}


def save(path: str, thresholds: Mapping[str, Any], note: str = "") -> None:
    """every threshold written (a file that says all of them judges the same on any computer, whatever its Settings)"""
    full = {**DEFAULTS, **clean(thresholds)}
    out: Dict[str, Any] = {"thresholds": {k: (bool(full[k]) if k in SWITCHES else full[k]) for k in DEFAULTS}}
    if note:
        out["note"] = note
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
        f.write("\n")
    os.replace(tmp, path)


def resolve(recording: Optional[str], user: Optional[Mapping[str, Any]] = None, explicit: Optional[str] = None) -> Dict[str, Any]:
    """the thresholds in force for a recording: {thresholds, file, error, note, changed: {name: {value, default, from}}} -
    `from` "settings" (the user's own) or "file" (the recording's thresholds file; `explicit`: a file named by the caller,
    the command line's --thresholds)"""
    lim = dict(DEFAULTS)
    src: Dict[str, str] = {}
    for k, v in clean(user).items():
        lim[k] = v
        src[k] = "settings"
    path = explicit or file_for(recording)
    error, note, unknown = None, "", []
    if path:
        try:
            got = load(path)
            note, unknown = got["note"], got["unknown"]
            for k, v in got["values"].items():
                lim[k] = v
                src[k] = "file"
        except ThresholdsError as e:
            error = str(e)
    changed = {k: {"value": lim[k], "default": DEFAULTS[k], "from": src[k]} for k in DEFAULTS
               if k in src and abs(lim[k] - DEFAULTS[k]) > 1e-12}
    return {"values": lim, "file": path, "error": error, "note": note, "unknown": unknown, "changed": changed}
