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
    "overshoot": "%", "satShare": "%", "navErr": "m", "wpRadius": "m", "xtrack": "m", "miss": "m", "wpAltErr": "m", "orbitErr": "m",
    "navVelErr": "m/s", "navAttErr": "°", "navJump": "m", "innovShare": "%", "biasGyro": "", "biasAcc": "m/s²", "scaleErr": "%", "accErr": "%", "mixLeak": "%", "cohMin": "", "gmMin": "dB", "pmMin": "°", "resDb": "dB", "repDb": "dB", "r2": "", "endHeight": "m", "fidelityTol": "%",
    "biasAlt": "m", "biasHeading": "°", "biasSpeed": "m/s", "biasRange": "m", "biasPos": "m", "sensorLag": "s", "sensorGap": "s",
    "magDecl": "°", "modelSigns": "",
    "vibWarn": "m/s²", "vibErr": "m/s²", "clipErr": "", "satsWarn": "", "satsErr": "", "hdopMax": "", "ekfWarn": "",
    "vccLo": "V", "vccHi": "V", "vccErr": "V", "motorSpread": "%", "motorSat": "%",
    "anyOsc": "%", "anyTrkRms": "%", "anyTrkBias": "%", "anyOvershoot": "%",
}
# a threshold that is a switch (1 / 0; true / false in a file)
SWITCHES = ("modelSigns",)
# REV B3: the kind of vehicle sets the groups of thresholds its motion is judged by (the 6-DOF's attitude, angles of attack,
# load factor, rates, speed; whether the model is judged as a stable aeroplane's). "generic" is the defaults - what every
# version before judged by. Choosing one in Settings writes these values (the user changes any of them after); a
# thresholds file that says {"vehicle": ...} fills what it does not give itself from them. Mirrored in
# frontend/src/autoSettings.ts VEHICLES (a test keeps the two equal).
NOT_JUDGED = {"alphaMin": -90.0, "alphaMax": 90.0, "betaMax": 90.0}
VEHICLES: Dict[str, Dict[str, float]] = {
    "generic": {},
    "aeroplane": {"rollMax": 60.0, "pitchMax": 30.0, "alphaMin": -5.0, "alphaMax": 15.0, "betaMax": 10.0, "nzMin": -1.0,
                  "nzMax": 3.8, "rateMax": 120.0, "modelSigns": 1.0},
    "multirotor": {"rollMax": 45.0, "pitchMax": 45.0, **NOT_JUDGED, "nzMin": -1.0, "nzMax": 3.0, "rateMax": 360.0,
                   "speedMax": 30.0, "modelSigns": 0.0},
    "missile": {"rollMax": 180.0, "pitchMax": 90.0, "alphaMin": -25.0, "alphaMax": 25.0, "betaMax": 25.0, "nzMin": -30.0,
                "nzMax": 30.0, "rateMax": 720.0, "speedMax": 1500.0, "modelSigns": 0.0},
    "ground": {"rollMax": 30.0, "pitchMax": 30.0, **NOT_JUDGED, "nzMin": -1.0, "nzMax": 2.0, "rateMax": 120.0, "speedMax": 70.0,
               "belowStart": 100.0, "modelSigns": 0.0},
}
PRESET_KEYS = sorted({k for v in VEHICLES.values() for k in v})


def preset(vehicle: Optional[str]) -> Dict[str, float]:
    """the values a vehicle kind sets - every key any kind sets (the others' at the default), so switching kinds never
    leaves one kind's number behind"""
    own = VEHICLES.get(vehicle or "generic", {})
    return {k: own.get(k, DEFAULTS[k]) for k in PRESET_KEYS}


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
    vehicle = d.get("vehicle")
    if vehicle is not None and vehicle not in VEHICLES:
        raise ThresholdsError(f'The thresholds file {path}: "vehicle" is {vehicle!r} - one of {", ".join(VEHICLES)}.')
    return {"values": clean(lim), "note": str(d.get("note") or "")[:500], "unknown": sorted(k for k in lim if k not in DEFAULTS),
            "vehicle": vehicle}


def save(path: str, thresholds: Mapping[str, Any], note: str = "", vehicle: Optional[str] = None) -> None:
    """every threshold written (a file that says all of them judges the same on any computer, whatever its Settings),
    and the kind of vehicle when it is not the generic one"""
    full = {**DEFAULTS, **clean(thresholds)}
    out: Dict[str, Any] = {}
    if vehicle and vehicle != "generic":
        if vehicle not in VEHICLES:
            raise ValueError(f"Unknown vehicle kind {vehicle!r} - one of {', '.join(VEHICLES)}.")
        out["vehicle"] = vehicle
    out["thresholds"] = {k: (bool(full[k]) if k in SWITCHES else full[k]) for k in DEFAULTS}
    if note:
        out["note"] = note
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
        f.write("\n")
    os.replace(tmp, path)


def resolve(recording: Optional[str], user: Optional[Mapping[str, Any]] = None, explicit: Optional[str] = None,
            vehicle: Optional[str] = None) -> Dict[str, Any]:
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
    vehicle = vehicle if vehicle in VEHICLES else "generic"
    if path:
        try:
            got = load(path)
            note, unknown = got["note"], got["unknown"]
            if got["vehicle"]:                        # this vehicle's kind: its values under what the file gives itself
                vehicle = got["vehicle"]
                for k, v in preset(vehicle).items():
                    lim[k] = v
                    src[k] = "file"
            for k, v in got["values"].items():
                lim[k] = v
                src[k] = "file"
        except ThresholdsError as e:
            error = str(e)
    changed = {k: {"value": lim[k], "default": DEFAULTS[k], "from": src[k]} for k in DEFAULTS
               if k in src and abs(lim[k] - DEFAULTS[k]) > 1e-12}
    return {"values": lim, "file": path, "error": error, "note": note, "unknown": unknown, "changed": changed, "vehicle": vehicle}
