"""WA-14: the parts of a vehicle that move, found by their names in any recording - control surfaces, rotors, a propeller, the
wheels of a car - and how far each is turned at any time, in degrees about its own axis. The app's map and the report's scene
turn the same named nodes of the same models (tools/make_models.py) by it.

Signs: a surface's positive angle is its trailing edge DOWN (a rudder's: to the left) - the usual convention; a recording
that means the opposite is drawn the other way round. A rotor turns by its output, slower than it really does (SHOWN turns a
second at full), a wheel by the speed of that wheel - so one that locks is seen to stop."""
import re
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np

SHOWN = 2.5                 # turns a second of a rotor at its full output: real ones are a blur
FULL = 25.0                 # degrees of a surface given as -1 .. 1 or as a PWM
WHEEL = 0.34                # m: the model's wheel
STEER = 16.0                # the steering wheel's degrees to the road wheel's
_L, _R = r"(?:[_. ]?(?:l|left|lh|port))", r"(?:[_. ]?(?:r|right|rh|stbd|starboard))"
_WANTED = re.compile(r"(?:^|[_. ])(?:cmd|command|des|desired|sp|setpoint|ref|req|target|err|error|rate|current|temp|volt\w*)$|_cmd|_sp$")
_ANGLE = [("aileron_l", r"ail(?:eron)?s?" + _L), ("aileron_r", r"ail(?:eron)?s?" + _R), ("aileron", r"(?:servo_)?ail(?:eron)?s?"),
          ("elevator_l", r"(?:elev(?:ator)?|v_?tail|ruddervator|stab(?:ilator)?)" + _L), ("elevator_r", r"(?:elev(?:ator)?|v_?tail|ruddervator|stab(?:ilator)?)" + _R),
          ("elevator", r"(?:servo_)?(?:elev(?:ator)?|stabilator)"), ("rudder", r"(?:servo_)?rud(?:der)?")]
_MOTOR = re.compile(r"(?:motor|mot|rotor|esc|rcou[_. ]?c|m)[_. \[]?([1-4])\]?(?:[_. ](?:rpm|out|pwm|thr))?")
_PROP = re.compile(r"(?:motor|prop(?:eller)?|throttle|thr|engine)(?:[_. ](?:rpm|out|speed))?")
_WHEEL = re.compile(r"(?:.*[_. ])?(?:wheel\w*|wss)[_. ]?(fl|fr|rl|rr)(?:[_. ].*)?")
KMH = re.compile(r"km ?/ ?h|kph|kmh", re.I)


_CAR = re.compile(r"wheel_?speed|\bgear\b|steer|brake|\babs_|accel_pedal|throttle_pedal|odometer")


def vehicle_of(names: Sequence[str]) -> str:
    """The model a recording's own names ask for: a multirotor, a missile, a car - never an aeroplane for a car. A way to draw it, never
    a declared profile: no limit is judged by it."""
    from svcore.profiles import guess
    kind = guess(names)
    if kind and kind != "aircraft":
        return kind
    return "vehicle" if _CAR.search(" ".join(names).lower()) else "aircraft"


def _name(full: str) -> Tuple[str, str]:
    """('act.aileron_l', 'deg') - the name without its unit, in small letters."""
    m = re.match(r"(.*?)\s*(?:\[([^\[\]]*[^\d\[\]][^\[\]]*)\])?\s*$", full)
    return (m.group(1) if m else full).strip().lower(), ((m.group(2) if m else "") or "").strip().lower()


def find(names: Sequence[str], kind: str) -> Dict[str, str]:
    """{the model's part: the signal that moves it}: what was measured before what was asked for."""
    out: Dict[str, Tuple[int, str]] = {}

    def put(part: str, sig: str, wanted: bool) -> None:
        if part not in out or (out[part][0] and not wanted):
            out[part] = (int(wanted), sig)
    for full in names:
        low, _u = _name(full)
        wanted = bool(_WANTED.search(low))
        base = re.sub(r"[_. ]?(?:cmd|command|des|sp|setpoint)$", "", low)
        leaf = re.split(r"[./]", base)[-1]
        if re.search(r"rate|err|current|temp|volt", base):
            continue
        if kind in ("aircraft", "uav", "missile"):
            for part, rx in _ANGLE:
                if re.fullmatch(rx, leaf):
                    put(part, full, wanted)
                    break
            else:
                if _PROP.fullmatch(leaf) and kind != "missile":
                    put("prop", full, wanted)
        elif kind == "drone":
            m = _MOTOR.fullmatch(leaf) or _MOTOR.fullmatch(base)
            if m:
                put("rotor_" + m.group(1), full, wanted)
        elif kind == "vehicle":
            m = _WHEEL.fullmatch(base)
            if m:
                put("wheel_" + m.group(1), full, wanted)
            elif re.fullmatch(r"(?:.*[_. ])?steer\w*[_. ]?(?:angle|ang|deg)?", base):
                put("steer", full, wanted)
            elif re.search(r"(?:vehicle|car|ground)?_?speed$", leaf) and "wheel" not in base:
                put("speed", full, wanted)
    if kind == "drone" and len(out) < 4:                  # not the four of a quadrotor: nothing is guessed
        return {}
    return {k: v[1] for k, v in out.items()}


def _angle(y: np.ndarray, unit: str) -> np.ndarray:
    top = float(np.nanmax(np.abs(y))) if np.isfinite(y).any() else 0.0
    if unit.startswith("rad"):
        d = np.degrees(y)
    elif unit.startswith("deg") or unit == "°":
        d = y
    elif top > 500 and float(np.nanmin(y)) >= 0:          # PWM
        d = (y - 1500.0) / 500.0 * FULL
    elif top <= 1.05:
        d = y * FULL
    else:
        d = y
    return np.clip(np.nan_to_num(d), -45.0, 45.0)


def _share(y: np.ndarray) -> np.ndarray:
    top = float(np.nanmax(y)) if np.isfinite(y).any() else 0.0
    if top > 900 and float(np.nanmin(y)) >= 800 and top <= 2200:      # PWM
        s = (y - 1000.0) / 1000.0
    elif top <= 1.05:
        s = y
    elif top <= 100.5:
        s = y / 100.0
    else:                                                 # rpm, rad/s: against its own largest
        s = y / top
    return np.clip(np.nan_to_num(s), 0.0, 1.0)


def turned(names: Sequence[str], read: Callable[[str], Tuple[np.ndarray, np.ndarray]], kind: str, t: np.ndarray, unit: Optional[Callable[[str], str]] = None) -> List[Dict[str, Any]]:
    """[{node, axis, deg (at the times `t`, not wrapped), signal}] - several for one node are applied in this order."""
    got = find(names, kind)
    t = np.asarray(t, dtype=np.float64)
    out: List[Dict[str, Any]] = []
    if len(t) < 2:
        return out

    def at(sig: str, how: Callable[[np.ndarray], np.ndarray]) -> np.ndarray:
        ts, ys = (np.asarray(v, dtype=np.float64) for v in read(sig))
        y = how(ys)
        ok = np.isfinite(ts)
        return np.interp(t, ts[ok], y[ok]) if ok.sum() > 1 else np.zeros(len(t))

    def total(sig: str, how: Callable[[np.ndarray], np.ndarray]) -> np.ndarray:
        """the turns so far: summed on the signal's own samples, never on the thinned ones"""
        ts, ys = (np.asarray(v, dtype=np.float64) for v in read(sig))
        ok = np.isfinite(ts)
        ts, y = ts[ok], how(ys)[ok]
        if len(ts) < 2:
            return np.zeros(len(t))
        c = np.r_[0.0, np.cumsum(0.5 * (y[1:] + y[:-1]) * np.diff(ts))]
        return 360.0 * np.interp(t, ts, c)

    def u(sig: str) -> str:
        return _name(sig)[1] or ((unit(sig) if unit else "") or "").lower()

    def add(node: str, axis: str, deg: np.ndarray, sig: str) -> None:
        out.append({"node": node, "axis": axis, "deg": deg, "signal": sig})
    for part, sig in got.items():
        if part in ("aileron_l", "aileron_r", "elevator_l", "elevator_r"):
            add(part, "z", at(sig, lambda y, s=sig: _angle(y, u(s))), sig)        # type: ignore[misc]
        elif part == "aileron" and "aileron_l" not in got:            # one signal for both: the left down is the right up
            a = at(sig, lambda y, s=sig: _angle(y, u(s)))                          # type: ignore[misc]
            add("aileron_l", "z", a, sig)
            add("aileron_r", "z", -a, sig)
        elif part == "elevator" and "elevator_l" not in got:
            a = at(sig, lambda y, s=sig: _angle(y, u(s)))                          # type: ignore[misc]
            add("elevator_l", "z", a, sig)
            add("elevator_r", "z", a, sig)
        elif part == "rudder":
            add("rudder", "y", -at(sig, lambda y, s=sig: _angle(y, u(s))), sig)   # type: ignore[misc]
        elif part == "prop":
            add("prop", "x", total(sig, lambda y: SHOWN * _share(y)), sig)
        elif part.startswith("rotor_"):                              # neighbours turn opposite ways
            add(part, "y", (1 if part[-1] in "12" else -1) * total(sig, lambda y: SHOWN * _share(y)), sig)
    if kind == "vehicle":
        wheels = {w: got.get("wheel_" + w) or got.get("speed") for w in ("fl", "fr", "rl", "rr")}
        for w, drive in wheels.items():
            if w[0] == "f" and "steer" in got:
                add("wheel_" + w, "y", -at(got["steer"], lambda y: _steer(y, u(got["steer"]))), got["steer"])
            if drive:
                k = 1 / 3.6 if KMH.search(u(drive)) else 1.0
                add("wheel_" + w, "z", -total(drive, lambda y, k=k: np.nan_to_num(y) * k / (2 * np.pi * WHEEL)), drive)   # type: ignore[misc]
    return out


def _steer(y: np.ndarray, unit: str) -> np.ndarray:
    d = np.degrees(y) if unit.startswith("rad") else y
    top = float(np.nanmax(np.abs(d))) if np.isfinite(d).any() else 0.0
    return np.clip(np.nan_to_num(d) / (STEER if top > 45 else 1.0), -35.0, 35.0)       # a steering wheel's, or the road wheel's own
