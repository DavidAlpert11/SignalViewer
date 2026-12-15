"""TM4 (spec docs/dev/SPEC_TEST_METHOD.md ★ and section 7; owner, 2026-12-14: "a profile for each icon of the objects one
can add, each with its own fit"): what a recording of each kind of vehicle is judged against.

One profile per object kind of the map (frontend/src/components/mapIcons.ts OBJECT_KINDS) plus *generic*. A profile is
data: its checks name a *role* (roll, climb rate, vibration...), not a signal - each recording's names are matched to the
roles here (`resolve`), so one profile serves an ArduPilot log, a PX4 log and a CSV. Its limits are engineering defaults
for the kind; a user's profile file (`~/.signalviewer/profiles/*.json`, `"base": "drone", "limits": {"roll": 30}`)
changes them. `notAsked` lists what is not asked of the kind (a ship is not asked for altitude) - Coverage says it.

A2: a profile the user chose (`[[profile drone]]`, `--profile drone`, an object of that kind on the map) is declared -
its checks can fail. A profile only *guessed* from the names is a suggestion: its checks are observations.
"""
import math
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

KINDS = ("aircraft", "uav", "drone", "missile", "ship", "vehicle")

# A role's words: a signal plays it when the last part of its name (after the last . or /, its unit and an index taken
# off) is one of them, case ignored. The first group listed for a role wins when several signals play it.
ROLES: Dict[str, Dict[str, Any]] = {
    "roll": {"words": ["roll", "phi", "bank"], "unit": "deg", "prefer": ["att", "attitude", "ahr2", "vehicle_attitude"]},
    "pitch": {"words": ["pitch", "theta"], "unit": "deg", "prefer": ["att", "attitude", "ahr2", "vehicle_attitude"]},
    "climb": {"words": ["crt", "climb", "climb_rate", "climbrate", "vz", "vspd", "vs", "vd"], "unit": "m/s", "prefer": ["ctun", "tecs"]},
    "airspeed": {"words": ["airspeed", "aspd", "tas", "ias", "arspd"], "unit": "m/s", "prefer": ["arsp", "aspd"]},
    "speed": {"words": ["spd", "gspd", "groundspeed", "ground_speed", "speed", "sog"], "unit": "m/s", "prefer": ["gps", "gps[0]"]},
    "vibration": {"words": ["vibex", "vibey", "vibez"], "unit": "m/s/s", "prefer": ["vibe", "vibe[0]"], "all": True},
    "load": {"words": ["nz", "load_factor", "loadfactor", "gload", "g_load", "nload"], "unit": "g", "prefer": []},
    "alpha": {"words": ["alpha", "aoa", "angle_of_attack"], "unit": "deg", "prefer": []},
    "lateral": {"words": ["lat_acc", "latacc", "ay_body", "lateral_acc", "ay"], "unit": "m/s/s", "prefer": []},
    "xtrack": {"words": ["xt", "xtrack", "xte", "cross_track", "crosstrack", "xtrack_error"], "unit": "m", "prefer": ["ntun", "nav"]},
    "mach": {"words": ["mach"], "unit": "", "prefer": []},
}

# kind -> its checks (role, lo, hi; ± for a magnitude), what is not asked of it, the words that suggest it
PROFILES: Dict[str, Dict[str, Any]] = {
    "generic": {"checks": [], "notAsked": []},
    "aircraft": {"checks": [("roll", -60, 60), ("pitch", -30, 30), ("load", -1.0, 3.8), ("climb", -30, 30), ("xtrack", -100, 100)],
                 "notAsked": ["vibration", "lateral"], "flies": True},
    "uav": {"checks": [("roll", -50, 50), ("pitch", -30, 30), ("climb", -10, 10), ("airspeed", 0, 40), ("xtrack", -50, 50)],
            "notAsked": ["load", "lateral"], "flies": True},
    "drone": {"checks": [("roll", -45, 45), ("pitch", -45, 45), ("climb", -10, 10), ("vibration", -30, 30)],
              "notAsked": ["airspeed", "load", "alpha", "xtrack", "lateral"], "flies": True},
    "missile": {"checks": [("load", -40, 40), ("alpha", -25, 25), ("roll", -180, 180)],
                "notAsked": ["vibration", "xtrack", "lateral", "climb"], "flies": True},
    "ship": {"checks": [("roll", -30, 30), ("pitch", -10, 10), ("speed", 0, 25), ("xtrack", -50, 50)],
             "notAsked": ["climb", "airspeed", "load", "alpha", "vibration"]},
    "vehicle": {"checks": [("roll", -20, 20), ("pitch", -25, 25), ("lateral", -8, 8), ("speed", 0, 50), ("xtrack", -5, 5)],
                "notAsked": ["climb", "airspeed", "load", "alpha", "vibration"]},
}

WORDS: Dict[str, Dict[str, Any]] = {
    "en": {"profile": "profile", "chosen": "chosen", "suggested": "suggested - observations",
           "kind": {"generic": "Generic", "aircraft": "Aircraft", "uav": "Fixed-wing UAV", "drone": "Multirotor drone",
                    "missile": "Missile", "ship": "Ship", "vehicle": "Ground vehicle"},
           "role": {"roll": "roll", "pitch": "pitch", "climb": "climb rate", "airspeed": "airspeed", "speed": "speed",
                    "vibration": "vibration", "load": "load factor", "alpha": "angle of attack", "lateral": "lateral acceleration",
                    "xtrack": "cross-track error", "mach": "Mach"},
           "within": "{role} within {lo} … {hi} {unit}", "below": "{role} at most {hi} {unit}",
           "abs": "|{role}| at most {hi} {unit}", "missing": "no {role} in the recording (a signal named like {words})"},
    "he": {"profile": "פרופיל", "chosen": "נבחר", "suggested": "מוצע - תצפיות",
           "kind": {"generic": "כללי", "aircraft": "כלי טיס", "uav": "כטב\"ם כנף קבועה", "drone": "רחפן רב-להבי",
                    "missile": "טיל", "ship": "כלי שיט", "vehicle": "רכב קרקעי"},
           "role": {"roll": "גלגול", "pitch": "עלרוד", "climb": "קצב טיפוס", "airspeed": "מהירות אוויר", "speed": "מהירות",
                    "vibration": "רעידות", "load": "מקדם עומס", "alpha": "זווית התקפה", "lateral": "תאוצה רוחבית",
                    "xtrack": "סטייה מהמסלול", "mach": "מאך"},
           "within": "{role} בין {lo} ל-{hi} {unit}", "below": "{role} לכל היותר {hi} {unit}",
           "abs": "|{role}| לכל היותר {hi} {unit}", "missing": "אין {role} בהקלטה (סיגנל בשם כמו {words})"},
}


def _leaf(name: str) -> Tuple[str, str]:
    """(the group, the leaf) of a name, lower case, without its unit and index: "ATT.Roll [deg]" -> ("att", "roll")."""
    n = re.sub(r"\s*\[[^\]]*\]\s*$", "", name).strip().lower()
    parts = re.split(r"[./]", n)
    leaf = re.sub(r"\[\d+\]$", "", parts[-1])
    return (".".join(parts[:-1]), leaf)


def unit_of(name: str) -> str:
    m = re.search(r"\[([^\]]*)\]\s*$", name)
    return m.group(1).strip() if m else ""


def resolve(names: Sequence[str], role: str) -> List[str]:
    """The signals that play a role, the preferred group first (every one for a role marked "all": VibeX, VibeY, VibeZ)."""
    r = ROLES[role]
    hits = [n for n in names if _leaf(n)[1] in r["words"] and not re.search(r"(^|[._])(des|cmd|ref|sp|setpoint|target|tgt)$", _leaf(n)[0])]
    if not hits:
        return []

    def rank(n: str) -> Tuple[int, int, str]:
        g = _leaf(n)[0]
        pref = next((i for i, p in enumerate(r["prefer"]) if g == p or g.endswith("." + p) or g.startswith(p)), len(r["prefer"]))
        return (pref, r["words"].index(_leaf(n)[1]), n)
    hits.sort(key=rank)
    if r.get("all"):
        best = _leaf(hits[0])[0]
        return [n for n in hits if _leaf(n)[0] == best]
    return hits[:1]


def scale(role: str, name: str) -> float:
    """How a limit in the role's unit becomes one in the signal's: rad for deg, cm/s for m/s, m/s² for g."""
    u, want = unit_of(name).lower(), ROLES[role]["unit"]
    if want == "deg" and u in ("rad", "radian", "radians"):
        return math.pi / 180.0
    if want == "m/s" and u in ("cm/s",):
        return 100.0
    if want == "g" and u in ("m/s/s", "m/s2", "m/s^2", "m/s²"):
        return 9.80665
    return 1.0


def guess(names: Sequence[str]) -> Optional[str]:
    """The kind a recording looks like, from its names alone (None: nothing says) - a suggestion, never a choice."""
    low = {_leaf(n)[0].split(".")[0] for n in names}
    leaves = {_leaf(n)[1] for n in names}
    # GN8b: an aircraft's 6-DOF records alpha and nz too - with an airspeed sensor and no Mach it is a fixed wing
    if resolve(names, "mach") or (resolve(names, "alpha") and resolve(names, "load") and not resolve(names, "airspeed")):
        return "missile"
    if resolve(names, "airspeed") or "tecs" in low:
        return "uav"
    motors = sum(1 for n in names if re.fullmatch(r"(rcou\.c|mot\.?|motor_?|esc\[?)\d+\]?", _leaf(n)[0] + "." + _leaf(n)[1]) or
                 re.fullmatch(r"c\d+", _leaf(n)[1]) and _leaf(n)[0].startswith("rcou"))
    if resolve(names, "vibration") or motors >= 4 or {"thr_out", "throut"} & leaves:
        return "drone"
    return None


VERSION = "1"                   # the built-in profiles' limits; raised whenever one of them changes


def load(kind: str, user: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """A profile ready to judge: {"id", "kind", "checks": [(role, lo, hi)], "notAsked", "flies"} - a user's profile file
    with "base" takes its base's checks and changes the limits it names ("roll": 30 for ±30, or [lo, hi])."""
    base = (user or {}).get("base") or kind
    if base not in PROFILES:
        raise KeyError("unknown profile %r - one of: %s" % (base, ", ".join(("generic",) + KINDS)))
    p = PROFILES[base]
    lim = (user or {}).get("limits") or {}
    checks = []
    for role, lo, hi in p["checks"]:
        v = lim.get(role)
        if isinstance(v, (int, float)):
            lo, hi = (-abs(v), abs(v)) if lo < 0 else (lo, abs(v))
        elif isinstance(v, (list, tuple)) and len(v) == 2:
            lo, hi = v
        checks.append((role, lo, hi))
    # A2 / A11: a profile is named with its version - the built-in ones' VERSION, a user's file its own "version"
    return {"id": (user or {}).get("name") or base, "kind": base, "checks": checks, "notAsked": list(p["notAsked"]),
            "flies": bool(p.get("flies")), "version": str((user or {}).get("version") or VERSION)}


def criteria(profile: Dict[str, Any], names: Sequence[str], lang: str = "en") -> Tuple[List[Dict[str, Any]], List[str]]:
    """(the checks file entries the profile gives this recording, the roles it asks that the recording lacks)."""
    W = WORDS.get(lang, WORDS["en"])
    out, missing = [], []
    for role, lo, hi in profile["checks"]:
        sigs = resolve(names, role)
        if not sigs:
            missing.append(role)
            continue
        unit = ROLES[role]["unit"]
        name = (W["abs"] if lo == -hi else W["within"] if lo else W["below"]).format(
            role=W["role"][role], lo=_n(lo), hi=_n(hi), unit=unit).strip()
        for s in sigs:
            k = 1.0 if unit and unit_of(s) else scale(role, s)        # a unit named: the check converts the signal (OR-N6)
            leaf = re.split(r"[./]", re.sub(r"\s*\[[^\]]*\]\s*$", "", s))[-1]
            out.append({"name": name + (" · " + leaf if len(sigs) > 1 else ""), "signal": s, "_key": "profile:%s:%s" % (role, s),
                        "lo": lo * k, "hi": hi * k, "role": role, **({"unit": unit} if unit and unit_of(s) else {})})
    return out, missing


def missing_text(role: str, lang: str = "en") -> str:
    W = WORDS.get(lang, WORDS["en"])
    return W["missing"].format(role=W["role"][role], words=", ".join(ROLES[role]["words"][:3]))


def _n(v: float) -> str:
    return str(int(v)) if float(v) == int(v) else "%g" % v


# GN8b (owner, 2026-12-15: "can the report fit itself to each platform of the map's icons?"): the end-to-end chain judged
# by the profile - its kind's vehicle preset (svcore/thresholds.VEHICLES, REV B3: one set of numbers per kind of motion),
# then the profile's own limits for the roles the chain shares; what is not asked of the kind is not judged; a kind that
# does not fly has no ground check and no fall at the end.
CHAIN_VEHICLE = {"aircraft": "aeroplane", "uav": "aeroplane", "drone": "multirotor", "missile": "missile",
                 "vehicle": "ground", "ship": "ground"}
# the chain's mixers each kind has (svcore/chain.mixer_type)
CHAIN_MIXERS = {"drone": ("quad X", "quad +", "hexa", "octo"), "aircraft": ("conventional", "elevon", "V-tail"),
                "uav": ("conventional", "elevon", "V-tail"), "missile": ("conventional", "elevon", "V-tail")}


def chain_limits(profile: Dict[str, Any]) -> Dict[str, float]:
    """the chain's thresholds (svcore/chain.DEFAULTS names) a profile sets"""
    from svcore import thresholds as lm
    kind = profile.get("kind", "generic")
    out: Dict[str, float] = dict(lm.preset(CHAIN_VEHICLE[kind])) if kind in CHAIN_VEHICLE else {}
    for role, lo, hi in profile.get("checks") or []:
        if role == "roll":
            out["rollMax"] = float(max(abs(lo), abs(hi)))
        elif role == "pitch":
            out["pitchMax"] = float(max(abs(lo), abs(hi)))
        elif role == "load":
            out["nzMin"], out["nzMax"] = float(lo), float(hi)
        elif role == "alpha":
            out["alphaMin"], out["alphaMax"] = float(lo), float(hi)
        elif role in ("airspeed", "speed"):
            out["speedMax"] = max(float(hi), out.get("speedMax", 0.0) if role == "speed" else 0.0)
    for role in profile.get("notAsked") or []:
        if role == "alpha":
            out.update({k: v for k, v in lm.NOT_JUDGED.items() if k.startswith("alpha")})
        elif role == "load":
            out["nzMin"], out["nzMax"] = -1000.0, 1000.0
    if kind in CHAIN_VEHICLE and not profile.get("flies"):
        out["belowStart"] = 1e6                      # a ship or a car is not judged against the ground it started from
        out["endHeight"] = 1e6                       # nor continued as a fall when its recording ends
    return out


def mixer_fits(kind: str, mixer: str) -> Optional[bool]:
    """does a mixer the chain recognised belong to the kind (None: the kind says nothing of mixers, or it is custom)"""
    if kind not in CHAIN_MIXERS or mixer == "custom":
        return None
    return mixer in CHAIN_MIXERS[kind]
