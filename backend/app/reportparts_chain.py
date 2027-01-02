"""N16: the guidance-navigation-control chain in the app and the report - one recording's chain (svcore/chain.py) run on
the Store, its reasons in words (en / he: the app shows the server's words, so the two cannot differ), and the report's
part `[[chain STAGE]]` (sixdof, model, sensors, navigation, guidance, control, actuators, mixer, table; none: every
stage and the final table)."""
import logging
import math
import os
import re
import threading
from collections import OrderedDict
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from svcore import autocheck
from svcore import chain as ch
from svcore import chain_answer
from svcore import reference
from svcore import reportparts as rp
from svcore import site as st_
from app import run_nav, thresholds
from app.departures import as_it_is, once
from app.sites import has_site, site_of
from app.reportparts_base import over_text, Part, PartError, _name, secs, sig_line, table
from svcore.closed import FileClosed

log = logging.getLogger("signalviewer")

# TM (spec ★ A2): the chain's statuses are judged by the app's own bounds - observations, never ✔ / ✖ verdicts
STATUS = {"en": {"ok": "○ sound", "limit": "◐ limited", "doubt": "? doubtful", "error": "⚠ off", "inactive": "– not active", "none": "– not checked",
                 "partial": "◐ partly checked"},
          "he": {"ok": "○ תקין", "limit": "◐ מגבלה", "doubt": "? מפוקפק", "error": "⚠ חורג", "inactive": "– לא פעיל", "none": "– לא נבדק",
                 "partial": "◐ נבדק בחלקו"}}
STAGE = {"en": {"sixdof": "Physics model", "model": "Model data", "sensors": "Sensors", "navigation": "Navigation", "guidance": "Guidance",
                "control": "Control", "actuators": "Actuators (servos)", "mixer": "Mixer", "mission": "Mission"},
         "he": {"sixdof": "המודל הפיזיקלי", "model": "נתוני המודל", "sensors": "חיישנים", "navigation": "ניווט", "guidance": "הנחיה",
                "control": "בקרה", "actuators": "מפעילים (סרווים)", "mixer": "מיקסר", "mission": "משימה"}}
KIND = {"en": {"accel": "acceleration", "altitude": "altitude", "climb": "climb", "speed": "speed", "course": "course", "path": "path",
               "attitude": "attitude", "rate": "rate", "alt": "alt", "velocity": "velocity", "mass": "mass", "thrust": "thrust", "throttle": "throttle", "actuator": "servo", "other": "loop", "target": "target",
               "speedweight": "speed weight", "coverage": "coverage", "clearance": "clearance", "belief": "believed",
               "modes": "modes", "spread": "solutions", "innovations": "innovations", "ctrlmodes": "control modes", "pid": "PID", "coupling": "coupling",
               "roundtrip": "round trip", "mixmodel": "model", "mixsigns": "signs", "giveup": "saturation", "units": "units", "sweep": "sweep", "insalone": "IMU alone"},
        "he": {"accel": "תאוצה", "altitude": "גובה", "climb": "טיפוס", "speed": "מהירות", "course": "כיוון", "path": "מסלול",
               "attitude": "זווית", "rate": "קצב", "alt": "גובה", "velocity": "מהירות", "mass": "מסה", "thrust": "דחף", "throttle": "מצערת", "actuator": "סרוו", "other": "חוג", "target": "מטרה",
               "speedweight": "משקל מהירות", "coverage": "כיסוי", "clearance": "מרחק בטיחות", "belief": "מה שהכלי מאמין",
               "modes": "מודים", "spread": "פתרונות", "innovations": "חידושים", "ctrlmodes": "מודי בקרה", "pid": "PID", "coupling": "צימוד",
               "roundtrip": "הלוך-חזור", "mixmodel": "מודל", "mixsigns": "סימנים", "giveup": "רוויה", "units": "יחידות", "sweep": "סריקה", "insalone": "IMU לבדו"}}
ELEMENT_HE = {"static margin": "שולי יציבות סטטית", "thrust vs throttle": "דחף מול מצערת", "thrust vs speed": "דחף מול מהירות",
              "thrust ≥ 0": "דחף ≥ 0", "inertia (Ixx + Iyy ≥ Izz …)": "אינרציה (Ixx + Iyy ≥ Izz …)", "cg.x ahead of the neutral point": "cg.x לפני הנקודה הנייטרלית",
              "waypoints": "נקודות ציון", "end of the recording": "סוף ההקלטה", "target": "מטרה", "type": "סוג", "model": "מודל",
              "coverage": "כיסוי", "clearance": "מרחק מהמבנה", "solutions": "הפתרונות", "modes": "מודים", "control modes": "מודי בקרה", "throttle ↔ pitch": "מצערת ↔ עלרוד",
              "round trip": "הלוך-חזור", "against the model": "מול המודל", "signs": "סימנים", "under saturation": "ברוויה", "units": "יחידות"}
# where a loop was not in control and no mode's name says it: what was seen there
NO_MODE = {"en": {"frozen": "a stretch in which its command froze", "spdweight": "a stretch its speed weight hands over"},
           "he": {"frozen": "קטע שבו הפקודה שלו קפאה", "spdweight": "קטע שמשקל המהירות מעביר לחוג אחר"}}
AXIS_HE = {"roll": "גלגול", "pitch": "עלרוד", "yaw": "סבסוב", "thrust": "דחף", "heading": "כיוון"}

# GN4: the control modes in words (svcore/chain_ctrl.control_mode builds them from these parts)
CTRL = {"en": {}, "he": {"direct": "ישיר", "none": "אין", "attitude → rate → actuators": "זווית → קצב → מפעילים", "attitude → actuators": "זווית → מפעילים",
                         "rate → actuators": "קצב → מפעילים", "energy → throttle": "אנרגיה → מצערת", "altitude → throttle": "גובה → מצערת",
                         "speed → throttle": "מהירות → מצערת", "throttle": "מצערת"}}


def ctrl_words(m: str, lang: str) -> str:
    return " + ".join(CTRL.get(lang, {}).get(x, x) for x in m.split(" + "))


HOLDS = {"en": {"height": "pitch holds the height, throttle the speed", "speed": "pitch holds the speed", "both": "both shared"},
         "he": {"height": "העלרוד מחזיק גובה, המצערת מהירות", "speed": "העלרוד מחזיק מהירות", "both": "משותף"}}
EVENT = {"en": {"nan": "missing values", "gap": "time gaps", "jump": "jumps", "roll": "roll", "pitch": "pitch", "alpha": "alpha", "beta": "beta",
                "nz": "load factor", "rate": "body rate", "speed": "speed", "below": "below the start", "mass": "mass growing",
                "energy": "energy gained at idle", "posvel": "position vs velocity",
                "thrust": "negative thrust", "inertia": "inertia not physical", "cg": "CG out of its limits"},
         "he": {"nan": "ערכים חסרים", "gap": "פערי זמן", "jump": "קפיצות", "roll": "גלגול", "pitch": "עלרוד", "alpha": "זווית התקפה", "beta": "זווית החלקה",
                "nz": "מקדם עומס", "rate": "קצב זוויתי", "speed": "מהירות", "below": "מתחת לנקודת ההתחלה", "mass": "מסה גדלה",
                "energy": "אנרגיה שנצברה בסרק", "posvel": "מיקום מול מהירות",
                "thrust": "דחף שלילי", "inertia": "אינרציה לא פיזיקלית", "cg": "מרכז כובד מחוץ לגבולות"}}

WHY: Dict[str, Dict[str, str]] = {
    "en": {
        "unreadable": "could not be checked: {e}",
        "poor": "off its command by up to {peak} {u}, at {tPeak} s; {n}× for {time} s in all, the first at {t0}–{t1} s",
        "closing": "closes on its command steadily ({rate}/s on average; {n}×, first {t0}–{t1} s): a slow response or its own rate limit, not a failure",
        "brief": "behind its command's steps for a moment ({n}×, at most {longest} s): slower than its steps",
        "rate": "held back by its rate limit",
        "overshoot": "overshoots its steps by up to {v} % (at {t} s)",
        "saturated": "at its {edge} ({v}) {share} of the time",
        "ratelimit": "moves at most {rate}/s - held back by it {share} of the time",
        "inactive": "not in control in {modes} (not counted)",
        "follows": "follows its command: RMS {rms} {u}, delay {delay} s",
        "spdweight": "{modes}",
        "wpMissed": "waypoint {k} passed {d} m away at {t} s (more than {lim} m)",
        "wpAhead": "waypoint {k} was not reached before the recording ended ({d} m to go)",
        "posLate": "{v} s late: it stands {d} m behind along the way for it; {rest} m are left once the delay is taken out",
        "xtrack": "the leg to waypoint {k} is {d} m off its line at {t} s (more than {lim} m)",
        "wpOk": "{n} waypoints, each passed within {max} m",
        "wpSkipped": "waypoint {k} skipped: the nearest after the one before it was {d} m at {t} s (more than {lim} m)",
        "wpOrder": "waypoint {k} reached out of order - at {t} s, before the one before it",
        "wpAlt": "at waypoint {k} the altitude was {d} m off the planned one at {t} s (more than {lim} m)",
        "orbitOff": "the circle on the leg to waypoint {k} keeps {rms} m RMS from its own circle (radius {r} m{dr}; more than {lim} m)",
        "orbitCentre": "the circle on the leg to waypoint {k} is centred {d} m from its waypoint (more than {lim} m)",
        "orbitOk": "it flew round in a circle on {n} leg(s), within {rms} m RMS of that circle",
        "wpOther": "{n} non-navigation command(s) in the mission - listed, not judged",
        "wpEdits": "the mission was changed in flight: {n} item(s), first at {t} s",
        "wpSame": "the mission puts waypoints {j} and {k} at one place ({d} m apart)",
        "wpTurn": "the turn of {turn}° at waypoint {k} needs {need} m of each leg at {v} m/s with at most {roll}° of roll; the shorter leg is {leg} m",
        "wpBelow": "waypoint {k} is planned {alt} m below where the vehicle started",
        "miss": "miss distance {d} m at {t} s (limit {lim} m)",
        "events": "{n} abnormal event(s): {kinds} - first at {t} s",
        "sound": "sound: {n} checks, no abnormal event",
        "noThrust": "energy not checked - record the throttle (act.throttle) or the thrust",
        "mass": "the mass must be > 0",
        "positive": "a moment of inertia must be > 0",
        "triangle": "each moment of inertia at most the sum of the other two",
        "ixz": "|Ixz| small against Ixx and Izz ({r} of the smaller)",
        "cla": "CLα: 2…7 per radian",
        "perdeg": "CLα looks per degree - the model wants per radian",
        "cd0": "CD0 > 0, usually {lo}…{hi}",
        "k": "induced drag k > 0, usually {lo}…{hi}",
        "cma": "Cmα < 0 - static stability in pitch",
        "cmq": "Cmq < 0 - pitch damping",
        "clp": "Clp < 0 - roll damping",
        "cnr": "Cnr < 0 - yaw damping",
        "cnb": "Cnβ > 0 - weathercock (directional) stability",
        "clb": "Clβ < 0 - dihedral effect",
        "cyb": "CYβ < 0 - side force against the sideslip",
        "margin": "2…35 % of the chord; at or below 0 the aircraft is unstable",
        "cg": "between {lo} and {hi}",
        "np": "ahead of the neutral point ({np})",
        "thrust_thr": "the thrust rises with the throttle",
        "thrust_speed": "the thrust falls with speed (a propeller)",
        "thrust_neg": "negative thrust in the table",
        "bias": "bias {v} {u} (more than {lim} {u})",
        "gap": "no samples for {v} s at {t} s",
        "lag": "{v} s late",
        "sensor_ok": "bias {bias}, noise {noise}, {rate} Hz",
        "pos_ok": "{rms} m RMS from the truth, {rate} Hz",
        "posErr": "{v} m RMS from the truth (more than {lim} m), up to {max} m",
        "noTruth": "no truth to compare with - record the 6-DOF (6dof.*)",
        "imu_ok": "{n} channels at {rate} Hz, no gaps - what they measure is checked by the navigation's consistency",
        "navNoLla": "no latitude / longitude - not compared",
        "ctrlModes": "{n} control modes: {modes}", "ctrlModes1": "1 control mode: {modes}",
        "sweepOk": "a frequency sweep {x} → {y} ({path}): judged {f0}–{f1} Hz, bandwidth {bw} Hz, delay {d} s",
        "sweepCoh": "not judged: {x} → {y} is not coherent with the sweep (below {c}) at {t0}–{t1} s - record the response beside the sweep, at least 5 samples per cycle of its highest frequency",
        "sweepMargin": "margins: gain {gm} dB (at least {gmin}), phase {pm}° (at least {pmin})",
        "sweepRes": "a resonance at {f} Hz, {rise} dB over its surroundings",
        "sweepPlan": "planned {pf0}–{pf1} Hz over {pd} s, swept {df0}–{df1} Hz over {dd} s ({items} off)",
        "sweepRepeat": "two sweeps of the same path differ by {g} dB and {ph}° (at most {lim} dB)",
        "mixKind": "a {type} mixer is not one a platform of the kind {kind} has",
        "unitsOk": "{n} pairs of the same quantity agree in unit, sense, origin, wrapping and clock",
        "unitsOk1": "1 pair of the same quantity agrees in unit, sense, origin, wrapping and clock",
        "unitPair": "{b} is {k} × {a}: {w} - one of them is in another unit",
        "frameSign": "{b} is the negative of {a} ({k} ×): up against down, or one frame against another (NED / ENU)",
        "heightRef": "{b} and {a} are heights from different origins, {v} m apart (above home against above sea level?)",
        "wrapMix": "{a} is written {ra}, {b} {rb} - an angle wrapped two ways",
        "timeBase": "{b} runs on another clock than {a} ({r} × the time span): seconds against milliseconds",
        "stageLag": "{b} is {v} s behind {a}",
        "mixRoundOk": "each of the {n} axes can be commanded alone (the fitted mixer through its pseudo-inverse; condition {cond})",
        "mixLost": "the outputs cannot tell {axes} apart: rank {rank} of {n} - two outputs move alike, or an axis reaches none",
        "mixLeak": "{axis} leaks {share} into {into} on the way back (condition {cond})",
        "mixNoGeometry": "not checked: the model has no geometry - add its mixer to the model file: mixer.<output>.roll / pitch / yaw / thrust, or the motors' places mixer.<motor>.x / y / spin",
        "mixNoModel": "not checked: no model file - put <name>.model.json beside the recording with mixer.<output>.roll / pitch / yaw / thrust (or mixer.<motor>.x / y / spin)",
        "mixModelOk": "the recorded mixer is the model's ({form}): {n} outputs where it puts them, each axis the same way",
        "mixSign": "reversed against the model: {axes}",
        "mixSwap": "{out} behaves as the model's {behaves}, not as {named} - the channels are swapped",
        "mixEffectOk": "each command turns the vehicle its own way: {axes}",
        "mixEffectRev": "the vehicle turns against the command: {axes} - a sign reversed between the mixer and the vehicle",
        "mixEffectWeak": "not judged: {axes} - the body rate does not follow its command (R² {r2})",
        "mixGiveUp": "at the stops ({s} s) {axis} gives way first: {share} of it achieved",
        "pidWindup": "the integrator winds up {n}× - it holds the output at its stop, first {t0}–{t1} s",
        "pidReset": "the integrator reset at {n} of {of} mode changes",
        "pidShare": "the share of each term in the output: {terms}",
        "coupling": "the throttle moves with the pitch: correlation {r} of their changes, {lag} s behind",
        "cmdLimit": "the command sits at its {edge} ({v}) {share} of the time, first at {t} s",
        "modeChains": "{n} mode segments, {k} changes, {c} different command chains",
        "modeChains1": "{n} mode segments, {k} changes, 1 command chain",
        "modeChatter": "the mode changes back and forth: {k} changes in {t0}–{t1} s ({n}×)",
        "modeNoSettle": "{n} loop(s) never settle after a mode change - {loop} after {t} s (into {mode})",
        "accOk": "against the acceleration achieved ({src}) in {n} segment(s): RMS at most {rms} m/s²",
        "accBad": "off the acceleration achieved ({src}) in {n} segment(s) - first in {mode}: RMS {rms} m/s² (more than {lim} % of its command's span)",
        "accNoAchieved": "the acceleration achieved is not known on axis {axis} - record the truth's velocity and attitude, or the IMU's accelerometers",
        "targetGeo": "a moving target: from {r0} m, closing at {v} m/s, line of sight turning up to {los}°/s; nearest {miss} m at {t} s",
        "imuTruthOk": "{n} axes against the truth's motion (gyros: its body rates; accelerometers: the specific force), each within its bounds; {rate} Hz",
        "unitMix": "{a} differs from its truth by a factor {f} - {ua} against {ub}: compared after the factor was taken out",
        "axisBias": "{a}: bias {v} {u} (more than {lim} {u})",
        "axisScale": "{a}: scale factor {v} (more than {lim} % off 1)",
        "axisLag": "{a}: {v} s behind the truth",
        "navNoOrigin": "a position in metres ({frame}) with no origin to place it on Earth - not compared; record the origin (latitude, longitude, altitude of its zero)",
        "navVelErr": "its velocity is off the truth's by {v} m/s RMS on {axis} (more than {lim} m/s)",
        "navAttErr": "its attitude is off the truth's by {v}° RMS in {axis} (more than {lim}°)",
        "navReset": "jumps in position its motion does not explain: {n}×, first at {t} s, up to {v} m (more than {lim} m) - a reset or a glitch taken in",
        "navSpread": "the {n} solutions spread up to {max} m apart at {t} s (RMS {rms} m; more than {lim} m)",
        "navSpreadOk": "the {n} solutions stay within {max} m of each other, over the ground",
        "navActive": "flown on (nearest to {main}): {segs}",
        "innovOver": "{n} test ratio(s) over the gate - {name} over 1 for {share} of the time (more than {lim} %), up to {max} at {t} s",
        "innovOk": "{n} innovations / test ratios recorded, none over the gate (largest ratio {max})",
        # the rule is svcore/nav_judge.py's: against the vehicle's GNSS, or the uncertainty the filter logged of itself
        "navOffGnss": "up to {max} m from the truth horizontally, from {t0} s: {k} × what {name} itself is usually off by ({n} m){s}",
        "navOffSigma": "up to {max} m from the truth horizontally, from {t0} s: {k} × the uncertainty it logged of itself",
        "navOffOthers": "up to {max} m from the truth horizontally, from {t0} s: {k} × the farthest any other solution went ({n} m)",
        "navHeightOffGnss": "its height up to {max} m from the truth's, from {t0} s: {k} × what {name} itself is usually off by ({n} m)",
        "navHeightOffSigma": "its height up to {max} m from the truth's, from {t0} s: {k} × the uncertainty it logged of itself",
        "navNotBack": "it did not come back after the GNSS did, at {t} s",
        "navNumber": "up to {max} m from the truth horizontally, at {t} s (no GNSS and no logged uncertainty to judge it by)",
        "navLost": "{lost}",
        "navLate": "{v} s late, taken out before it was judged",
        "navVelOffGnss": "its velocity up to {max} m/s from the truth's on {axis}, from {t0} s: {k} × what the GNSS's own velocity is usually off by",
        "navVelOffSigma": "its velocity up to {max} m/s from the truth's on {axis}, from {t0} s: {k} × the uncertainty it logged of itself",
        "navAttOffSigma": "its attitude up to {max}° from the truth's in {axis}, from {t0} s: {k} × the uncertainty it logged of itself",
        "navVelSteady": "a velocity offset of {v} m/s on {axis} throughout",
        "navAttSteady": "an offset of {v}° in {axis} throughout",
        "navVelSteadyFar": "a velocity offset of {v} m/s on {axis} throughout, more than the accuracy the reference states",
        "navAttSteadyFar": "an offset of {v}° in {axis} throughout, more than the accuracy the reference states",
        "navJumps": "jumps in position its motion does not explain: {n}×, first at {t} s, up to {v} m - a reset or a glitch taken in",
        "navApart": "the {n} solutions went up to {max} m apart, at {t} s - usual between them: {usual} m",
        "navErr": "off the truth by more than {lim} m: up to {max} m, from {t0} s",
        "navcheck": "{check}: {n}×, from {t0} s, by up to {max} {unit} (averaged over 1 s)",
        "insFar": "the IMU + GPS track goes up to {max} m from it (at {t} s)",
        "noImu": "no IMU - its consistency with the IMU not checked",
        "insAlone": "the IMU integrated alone (no GPS) from this solution's start is {h} m off after {ht} s and beyond {lim} m after {within} s - as an accelerometer bias of {bias} m/s² would drift (an observation: dead reckoning always drifts)",
        "insAloneFar": "more than any accelerometer's bias ({lim} m/s²): the attitude it is turned by (this solution's) or its axes are off - their units, their order or their signs",
        "insAloneHeld": "the IMU integrated alone (no GPS) stays within {lim} m of this solution for the whole {span} s ({final} m at the end; as an accelerometer bias of {bias} m/s²)",
        "navNoTruth": "nothing to compare it with: its error was not checked",
        "navEach": "there is no true path: the solutions were compared only with each other",
        "navFrom": "up to {max} m from {ref}, at {t} s - usual between them: {n} m (not the truth itself)",
        "navTruth": "{rms} m RMS from the truth, up to {max} m",
        "navNear": "stayed with {ref}, within what is usual between them ({n} m)",
        "navLeft": "left the other solutions, up to {max} m from the middle of them at {t} s (they stayed within {r} m of each other throughout)",
        "navLeftThen": "left the other solutions, up to {max} m from the middle of them at {t} s (meanwhile they stayed within {r} m of each other)",
        "navOdd": "{name} left the others, up to {max} m from the middle of them at {t} s; the others stayed within {r} m of each other throughout",
        "navOddThen": "{name} left the others, up to {max} m from the middle of them at {t} s; meanwhile the others stayed within {r} m of each other",
        "nav_ok": "{rms} m RMS from the truth; consistent with itself and its IMU",
        "navStdOver": "its own uncertainty is too small: the error is beyond 3 sigma {out}% of the time (median {ratio} sigma)",
        "navStdUnder": "its own uncertainty is much larger than its error (median {ratio} sigma) - it gives up accuracy it has",
        "mixFit": "R² {r2}: not a fixed mix of the inputs",
        "mix_ok": "a fixed mix of the inputs (R² {r2})",
        "mixType": "a {type} mixer of {axes}",
        "noFeedback": "no feedback recorded - only its saturation checked",
        "copy": "identical to its command - the same channel recorded twice; not judged",
        "notRecorded": "not in the recording",
        "noTrack": "no position (latitude / longitude) in the recording - the mission cannot be judged",
        "noOrigin": "the position of {track} is in local metres and nothing says where they start - add \"origin\": [lat, lon, alt] to the site file",
        "covOk": "{n} of {of} points inspected ({pct} %; required {lim} %)",
        "covLow": "only {n} of {of} points inspected ({pct} %; required {lim} %)",
        "covMissed": "not seen: {names}",
        "covAssumed": "at most {n} of {of} points inspected ({pct} %): no attitude was recorded, so the camera was assumed to look at each point - an upper bound, not a measurement; {lim} % is not proved",
        "covAssumedLow": "at most {n} of {of} points inspected ({pct} %, {lim} % required): even with the camera assumed to look at each point (no attitude was recorded)",
        "covOmni": "no heading recorded - the sensor is taken to see all around",
        "byNav": "judged on {track}, the vehicle's own position - no truth in the recording",
        "clrOk": "nearest {d} m from {body} at {t} s (to keep: {lim} m)",
        "clrNear": "{d} m from {body} at {t} s - nearer than the {lim} m to keep, for {dur} s in all ({n}×)",
        "clrHit": "a collision: {d} m from {body} at {t} s (the vehicle's own size: {lim} m)",
        "clrBelief": "by {nav} it kept {d} m",
        "belOk": "what it believes it covered ({pct} %) is what it covered ({real} %)",
        "belWrong": "believes it inspected {n} point(s) it never saw: {names} - it reports {pct} %, the truth is {real} %",
        "belExtra": "{n} point(s) seen without it knowing",
        "modelEmpty": "no model data recognised",
        "cut": "the recording ends in the air at {t} s, {h} m above its start: flown on ballistically ({drag}) it reaches the ground {fall} s later, {d} m further, at {v} m/s - a prediction: no lift, no thrust",
    },
    "he": {
        "unreadable": "לא ניתן לבדוק: {e}",
        "poor": "סוטה מהפקודה עד {peak} {u}, ב-{tPeak} ש'; {n} פעמים, {time} ש' בסך הכול, לראשונה ב-{t0}–{t1} ש'",
        "closing": "נסגר על הפקודה בהתמדה ({rate}/ש' בממוצע; {n} פעמים, לראשונה {t0}–{t1} ש'): תגובה איטית או גבול הקצב שלו, לא כשל",
        "brief": "מפגר רגע אחרי מדרגות הפקודה ({n} פעמים, לכל היותר {longest} ש'): איטי מהמדרגות",
        "rate": "מוגבל בגבול הקצב שלו",
        "overshoot": "חורג מעבר למדרגות עד {v} % (ב-{t} ש')",
        "saturated": "ב{edge} שלו ({v}) {share} מהזמן",
        "ratelimit": "נע לכל היותר {rate}/ש' - מעוכב בגללו {share} מהזמן",
        "inactive": "לא בשליטה (לא נספר): {modes}",
        "follows": "עוקב אחרי הפקודה: RMS {rms} {u}, השהיה {delay} ש'",
        "spdweight": "{modes}",
        "wpMissed": "נקודת ציון {k} נחלפה במרחק {d} מ' ב-{t} ש' (יותר מ-{lim} מ')",
        "wpAhead": "ההקלטה נגמרה לפני נקודת ציון {k} (נשארו {d} מ')",
        "posLate": "מאחר {v} ש': בגלל זה הוא עומד {d} מ' מאחור לאורך הדרך; {rest} מ' נשארים אחרי שמוציאים את ההשהיה",
        "xtrack": "הרגל לנקודה {k} סוטה {d} מ' מהקו ב-{t} ש' (יותר מ-{lim} מ')",
        "wpOk": "{n} נקודות ציון, כל אחת נחלפה בתוך {max} מ'",
        "wpSkipped": "נקודת ציון {k} דולגה: הקרבה הגדולה ביותר אחרי הקודמת לה הייתה {d} מ' ב-{t} ש' (יותר מ-{lim} מ')",
        "wpOrder": "נקודת ציון {k} הושגה שלא לפי הסדר - ב-{t} ש', לפני הקודמת לה",
        "wpAlt": "בנקודת ציון {k} הגובה סטה {d} מ' מהמתוכנן ב-{t} ש' (יותר מ-{lim} מ')",
        "orbitOff": "ההקפה ברגל לנקודה {k} רחוקה {rms} מ' RMS מהמעגל שלה עצמה (רדיוס {r} מ'{dr}; יותר מ-{lim} מ')",
        "orbitCentre": "מרכז ההקפה ברגל לנקודה {k} רחוק {d} מ' מנקודת הציון (יותר מ-{lim} מ')",
        "orbitOk": "{n} הקפות, כל אחת בתוך {rms} מ' RMS מהמעגל שלה",
        "wpOther": "{n} פקודות שאינן ניווט במשימה - מפורטות, לא נשפטות",
        "wpEdits": "המשימה שונתה בטיסה: {n} פריטים, הראשון ב-{t} ש'",
        "wpSame": "המשימה שמה את נקודות {j} ו-{k} באותו מקום ({d} מ' ביניהן)",
        "wpTurn": "הפנייה של {turn}° בנקודה {k} דורשת {need} מ' מכל רגל ב-{v} מ'/ש' עם גלגול של {roll}° לכל היותר; הרגל הקצרה {leg} מ'",
        "wpBelow": "נקודת ציון {k} מתוכננת {alt} מ' מתחת למקום שממנו הכלי יצא",
        "miss": "מרחק החטאה {d} מ' ב-{t} ש' (גבול {lim} מ')",
        "events": "{n} אירועים חריגים: {kinds} - לראשונה ב-{t} ש'",
        "sound": "תקין: {n} בדיקות, אין אירוע חריג",
        "noThrust": "האנרגיה לא נבדקה - הקליטו את המצערת (act.throttle) או את הדחף",
        "mass": "המסה חייבת להיות > 0",
        "positive": "מומנט התמד חייב להיות > 0",
        "triangle": "כל מומנט התמד לכל היותר סכום שני האחרים",
        "ixz": "|Ixz| קטן ביחס ל-Ixx ול-Izz ({r} מהקטן)",
        "cla": "CLα: 2…7 לרדיאן",
        "perdeg": "CLα נראה למעלה - המודל צריך לרדיאן",
        "cd0": "CD0 > 0, בדרך כלל {lo}…{hi}",
        "k": "מקדם גרר מושרה k > 0, בדרך כלל {lo}…{hi}",
        "cma": "Cmα < 0 - יציבות סטטית בעלרוד",
        "cmq": "Cmq < 0 - ריסון עלרוד",
        "clp": "Clp < 0 - ריסון גלגול",
        "cnr": "Cnr < 0 - ריסון סבסוב",
        "cnb": "Cnβ > 0 - יציבות כיוונית (שבשבת)",
        "clb": "Clβ < 0 - אפקט דיהדרלי",
        "cyb": "CYβ < 0 - כוח צד נגד ההחלקה",
        "margin": "2…35 % מהמיתר; ב-0 ומטה המטוס אינו יציב",
        "cg": "בין {lo} ל-{hi}",
        "np": "לפני הנקודה הנייטרלית ({np})",
        "thrust_thr": "הדחף עולה עם המצערת",
        "thrust_speed": "הדחף יורד עם המהירות (מדחף)",
        "thrust_neg": "דחף שלילי בטבלה",
        "bias": "הטיה {v} {u} (יותר מ-{lim} {u})",
        "gap": "אין דגימות {v} ש' ב-{t} ש'",
        "lag": "מאחר {v} ש'",
        "sensor_ok": "הטיה {bias}, רעש {noise}, {rate} Hz",
        "pos_ok": "{rms} מ' RMS מהאמת, {rate} Hz",
        "posErr": "{v} מ' RMS מהאמת (יותר מ-{lim} מ'), עד {max} מ'",
        "noTruth": "אין אמת להשוות אליה - הקליטו את ה-6DOF (6dof.*)",
        "imu_ok": "{n} ערוצים ב-{rate} Hz, ללא פערים - מה שהם מודדים נבדק בעקביות הניווט",
        "navNoLla": "אין קו רוחב / אורך - לא הושווה",
        "ctrlModes": "{n} מודי בקרה: {modes}", "ctrlModes1": "מוד בקרה אחד: {modes}",
        "sweepOk": "סריקת תדר {x} → {y} ({path}): נשפט {f0}–{f1} Hz, רוחב סרט {bw} Hz, השהיה {d} ש'",
        "sweepCoh": "לא נשפט: {x} → {y} לא קוהרנטי עם הסריקה (מתחת ל-{c}) ב-{t0}–{t1} ש' - הקלט את התגובה לצד הסריקה, לפחות 5 דגימות למחזור של התדר הגבוה שלה",
        "sweepMargin": "שוליים: הגבר {gm} dB (לפחות {gmin}), מופע {pm}° (לפחות {pmin})",
        "sweepRes": "תהודה ב-{f} Hz, {rise} dB מעל סביבתה",
        "sweepPlan": "תוכנן {pf0}–{pf1} Hz במשך {pd} ש', נסרק {df0}–{df1} Hz במשך {dd} ש' ({items} שונים)",
        "sweepRepeat": "שתי סריקות של אותו מסלול שונות ב-{g} dB וב-{ph}° (לכל היותר {lim} dB)",
        "mixKind": "מיקסר {type} אינו של כלי מסוג {kind}",
        "unitsOk": "{n} זוגות של אותו גודל מסכימים ביחידה, בכיוון, בראשית, בעטיפה ובשעון",
        "unitsOk1": "זוג אחד של אותו גודל מסכים ביחידה, בכיוון, בראשית, בעטיפה ובשעון",
        "unitPair": "{b} הוא {k} × {a}: {w} - אחד מהם ביחידה אחרת",
        "frameSign": "{b} הוא הנגדי של {a} ({k} ×): מעלה מול מטה, או מערכת אחת מול אחרת (NED / ENU)",
        "heightRef": "{b} ו-{a} הם גבהים מראשיות שונות, במרחק {v} מ' (מעל הבית מול מעל פני הים?)",
        "wrapMix": "{a} כתוב {ra}, {b} {rb} - זווית שעטופה בשתי דרכים",
        "timeBase": "{b} רץ על שעון אחר מ-{a} ({r} × משך הזמן): שניות מול אלפיות",
        "stageLag": "{b} מאחר אחרי {a} ב-{v} ש'",
        "mixRoundOk": "כל אחד מ-{n} הצירים ניתן לפקודה לבדו (המיקסר המותאם דרך ההופכי המדומה שלו; מספר מצב {cond})",
        "mixLost": "היציאות לא מבחינות בין {axes}: דרגה {rank} מתוך {n} - שתי יציאות זזות יחד, או שציר לא מגיע לאף אחת",
        "mixLeak": "{axis} דולף {share} אל {into} בדרך חזרה (מספר מצב {cond})",
        "mixNoGeometry": "לא נבדק: למודל אין גאומטריה - הוסף את המיקסר לקובץ המודל: mixer.<output>.roll / pitch / yaw / thrust, או את מקומות המנועים mixer.<motor>.x / y / spin",
        "mixNoModel": "לא נבדק: אין קובץ מודל - שים <name>.model.json ליד ההקלטה עם mixer.<output>.roll / pitch / yaw / thrust (או mixer.<motor>.x / y / spin)",
        "mixModelOk": "המיקסר המוקלט הוא של המודל ({form}): {n} יציאות במקומן, כל ציר באותו כיוון",
        "mixSign": "הפוך ביחס למודל: {axes}",
        "mixSwap": "{out} מתנהג כמו {behaves} של המודל, לא כמו {named} - הערוצים מוחלפים",
        "mixEffectOk": "כל פקודה מסובבת את הכלי לכיוונה: {axes}",
        "mixEffectRev": "הכלי מסתובב נגד הפקודה: {axes} - סימן הפוך בין המיקסר לכלי",
        "mixEffectWeak": "לא נשפט: {axes} - קצב הגוף לא עוקב אחרי הפקודה (R² {r2})",
        "mixGiveUp": "בקצוות ({s} ש') {axis} מוותר ראשון: הושג {share} ממנו",
        "pidWindup": "האינטגרטור נצבר {n} פעמים - מחזיק את היציאה בקצה שלה, לראשונה {t0}–{t1} ש'",
        "pidReset": "האינטגרטור אופס ב-{n} מתוך {of} מעברי מוד",
        "pidShare": "החלק של כל איבר ביציאה: {terms}",
        "coupling": "המצערת זזה עם העלרוד: מתאם {r} בין השינויים שלהם, באיחור {lag} ש'",
        "cmdLimit": "הפקודה נמצאת ב{edge} שלה ({v}) {share} מהזמן, לראשונה ב-{t} ש'",
        "modeChains": "{n} קטעי מוד, {k} מעברים, {c} שרשראות פקודה שונות",
        "modeChains1": "{n} קטעי מוד, {k} מעברים, שרשרת פקודה אחת",
        "modeChatter": "המוד מתחלף הלוך ושוב: {k} מעברים ב-{t0}–{t1} ש' ({n} פעמים)",
        "modeNoSettle": "{n} חוגים לא מתייצבים אחרי מעבר מוד - {loop} אחרי {t} ש' (אל {mode})",
        "accOk": "מול התאוצה שהושגה ({src}) ב-{n} קטעים: RMS לכל היותר {rms} מ'/ש'²",
        "accBad": "רחוק מהתאוצה שהושגה ({src}) ב-{n} קטעים - הראשון ב-{mode}: RMS {rms} מ'/ש'² (יותר מ-{lim} % מטווח הפקודה)",
        "accNoAchieved": "התאוצה שהושגה אינה ידועה בציר {axis} - להקליט את המהירות והזוויות של האמת, או את מדי התאוצה של ה-IMU",
        "targetGeo": "מטרה נעה: מ-{r0} מ', מתקרבים ב-{v} מ'/ש', קו הראייה מסתובב עד {los}°/ש'; הקרוב ביותר {miss} מ' ב-{t} ש'",
        "imuTruthOk": "{n} צירים מול התנועה של האמת (ג'ירו: קצבי הגוף שלה; מדי תאוצה: הכוח הסגולי), כל אחד בתוך הגבולות; {rate} Hz",
        "unitMix": "{a} שונה מהאמת שלו בפקטור {f} - {ua} מול {ub}: הושווה אחרי שהפקטור הוצא",
        "axisBias": "{a}: הטיה {v} {u} (יותר מ-{lim} {u})",
        "axisScale": "{a}: מקדם קנה מידה {v} (סוטה מ-1 ביותר מ-{lim} %)",
        "axisLag": "{a}: {v} ש' אחרי האמת",
        "navNoOrigin": "מיקום במטרים ({frame}) בלי נקודת ייחוס שתציב אותו על כדור הארץ - לא הושווה; להקליט את נקודת הייחוס (קו רוחב, אורך וגובה של האפס שלו)",
        "navVelErr": "המהירות שלו רחוקה ממהירות האמת {v} מ'/ש' RMS בציר {axis} (יותר מ-{lim} מ'/ש')",
        "navAttErr": "הזוויות שלו רחוקות מזוויות האמת {v}° RMS ב{axis} (יותר מ-{lim}°)",
        "navReset": "קפיצות במיקום שהתנועה לא מסבירה: {n} פעמים, הראשונה ב-{t} ש', עד {v} מ' (יותר מ-{lim} מ') - איפוס או תקלה שנקלטה",
        "navSpread": "{n} הפתרונות מתפזרים עד {max} מ' זה מזה ב-{t} ש' (RMS {rms} מ'; יותר מ-{lim} מ')",
        "navSpreadOk": "{n} הפתרונות נשארים בתוך {max} מ' זה מזה, במרחק אופקי",
        "navActive": "הכלי טס לפי (הקרוב ל-{main}): {segs}",
        "innovOver": "{n} יחסי בדיקה מעל השער - {name} מעל 1 ב-{share} מהזמן (יותר מ-{lim} %), עד {max} ב-{t} ש'",
        "innovOk": "{n} חידושים / יחסי בדיקה הוקלטו, אף אחד לא מעל השער (היחס הגדול {max})",
        "navOffGnss": "עד {max} מ' אופקית מהאמת, מ-{t0} ש': פי {k} ממה ש-{name} עצמו סוטה בדרך כלל ({n} מ'){s}",
        "navOffSigma": "עד {max} מ' אופקית מהאמת, מ-{t0} ש': פי {k} מאי הוודאות שהוא עצמו רשם",
        "navOffOthers": "עד {max} מ' אופקית מהאמת, מ-{t0} ש': פי {k} מהרחוק ביותר שפתרון אחר הגיע אליו ({n} מ')",
        "navHeightOffGnss": "הגובה שלו עד {max} מ' מגובה האמת, מ-{t0} ש': פי {k} מהשגיאה הרגילה של {name} ({n} מ')",
        "navHeightOffSigma": "הגובה שלו עד {max} מ' מגובה האמת, מ-{t0} ש': פי {k} מאי הוודאות שהוא עצמו רשם",
        "navNotBack": "הוא לא חזר אחרי שה-GNSS חזר, ב-{t} ש'",
        "navNumber": "עד {max} מ' אופקית מהאמת, ב-{t} ש' (אין GNSS ואין אי ודאות רשומה לשפוט לפיהם)",
        "navLost": "{lost}",
        "navLate": "מאחר ב-{v} ש', שהוצאו לפני שנשפט",
        "navVelOffGnss": "המהירות שלו עד {max} מ'/ש' ממהירות האמת בציר {axis}, מ-{t0} ש': פי {k} מהשגיאה הרגילה של המהירות של ה-GNSS",
        "navVelOffSigma": "המהירות שלו עד {max} מ'/ש' ממהירות האמת בציר {axis}, מ-{t0} ש': פי {k} מאי הוודאות שהוא עצמו רשם",
        "navAttOffSigma": "הזוויות שלו עד {max}° מזוויות האמת ב{axis}, מ-{t0} ש': פי {k} מאי הוודאות שהוא עצמו רשם",
        "navVelSteady": "היסט מהירות של {v} מ'/ש' בציר {axis} לכל האורך",
        "navAttSteady": "היסט של {v}° ב{axis} לכל האורך",
        "navVelSteadyFar": "היסט מהירות של {v} מ'/ש' בציר {axis} לכל האורך, יותר מהדיוק שהייחוס מצהיר עליו",
        "navAttSteadyFar": "היסט של {v}° ב{axis} לכל האורך, יותר מהדיוק שהייחוס מצהיר עליו",
        "navJumps": "קפיצות במיקום שהתנועה לא מסבירה: {n} פעמים, הראשונה ב-{t} ש', עד {v} מ' - איפוס או תקלה שנקלטה",
        "navApart": "{n} הפתרונות התרחקו עד {max} מ' זה מזה, ב-{t} ש' - רגיל ביניהם: {usual} מ'",
        "navErr": "רחוק מהאמת יותר מ-{lim} מ': עד {max} מ', מ-{t0} ש'",
        "navcheck": "{check}: {n} פעמים, מ-{t0} ש', עד {max} {unit} (בממוצע על שנייה)",
        "insFar": "מסלול ה-IMU + GPS מתרחק ממנו עד {max} מ' (ב-{t} ש')",
        "noImu": "אין IMU - העקביות מול ה-IMU לא נבדקה",
        "insAlone": "ה-IMU מוכלל לבדו (בלי GPS) מנקודת ההתחלה של הפתרון הזה רחוק {h} מ' אחרי {ht} ש', ויוצא מעבר ל-{lim} מ' אחרי {within} ש' - כמו שהטיה של {bias} מ'/ש'² במד התאוצה הייתה סוחפת (תצפית: ניווט עיוור תמיד נסחף)",
        "insAloneFar": "יותר מהטיה של כל מד תאוצה ({lim} מ'/ש'²): הזווית שלפיה הוא מסובב (של הפתרון הזה) או הצירים שלו שגויים - היחידות, הסדר או הסימנים",
        "insAloneHeld": "ה-IMU מוכלל לבדו (בלי GPS) נשאר בתוך {lim} מ' מהפתרון הזה לאורך כל {span} ש' ({final} מ' בסוף; כמו הטיה של {bias} מ'/ש'² במד התאוצה)",
        "navNoTruth": "אין למה להשוות אותו: השגיאה שלו לא נבדקה",
        "navEach": "אין מסלול אמת; הושוו רק הפתרונות זה לזה",
        "navFrom": "התרחק עד {max} מ' מ-{ref}, ב-{t} ש' - רגיל ביניהם: {n} מ' (לא האמת עצמה)",
        "navTruth": "{rms} מ' RMS מהאמת, עד {max} מ'",
        "navNear": "נשאר עם {ref}, בתוך מה שרגיל ביניהם ({n} מ')",
        "navLeft": "התרחק משאר הפתרונות, עד {max} מ' מהאמצע שלהם ב-{t} ש' (הם נשארו בטווח של {r} מ' זה מזה לאורך כל ההקלטה)",
        "navLeftThen": "התרחק משאר הפתרונות, עד {max} מ' מהאמצע שלהם ב-{t} ש' (באותו זמן הם נשארו בטווח של {r} מ' זה מזה)",
        "navOdd": "{name} התרחק מהאחרים, עד {max} מ' מהאמצע שלהם ב-{t} ש'; האחרים נשארו בטווח של {r} מ' זה מזה לאורך כל ההקלטה",
        "navOddThen": "{name} התרחק מהאחרים, עד {max} מ' מהאמצע שלהם ב-{t} ש'; באותו זמן האחרים נשארו בטווח של {r} מ' זה מזה",
        "nav_ok": "{rms} מ' RMS מהאמת; עקבי עם עצמו ועם ה-IMU שלו",
        "navStdOver": "אי-הוודאות שהוא מדווח קטנה מדי: השגיאה מעבר ל-3 סיגמא {out}% מהזמן (חציון {ratio} סיגמא)",
        "navStdUnder": "אי-הוודאות שהוא מדווח גדולה בהרבה מהשגיאה (חציון {ratio} סיגמא) - הוא מוותר על דיוק שיש לו",
        "mixFit": "R² {r2}: אינו ערבוב קבוע של הכניסות",
        "mix_ok": "ערבוב קבוע של הכניסות (R² {r2})",
        "mixType": "מיקסר {type} של {axes}",
        "noFeedback": "לא הוקלט משוב - נבדקה רק הרוויה",
        "copy": "זהה לפקודה שלו - אותו ערוץ הוקלט פעמיים; לא נשפט",
        "notRecorded": "לא בהקלטה",
        "noTrack": "אין מיקום (קו רוחב / אורך) בהקלטה - אי אפשר לשפוט את המשימה",
        "noOrigin": "המיקום של {track} הוא במטרים מקומיים ואין מה שאומר איפה הם מתחילים - להוסיף לקובץ האתר \"origin\": [lat, lon, alt]",
        "covOk": "{n} מתוך {of} נקודות נבדקו ({pct} %; נדרש {lim} %)",
        "covLow": "רק {n} מתוך {of} נקודות נבדקו ({pct} %; נדרש {lim} %)",
        "covMissed": "לא נראו: {names}",
        "covAssumed": "לכל היותר {n} מתוך {of} נקודות נבדקו ({pct} %): לא הוקלט כיוון, ולכן הונח שהמצלמה מביטה בכל נקודה - זה חסם עליון ולא מדידה; {lim} % לא הוכחו",
        "covAssumedLow": "לכל היותר {n} מתוך {of} נקודות נבדקו ({pct} %, נדרשים {lim} %): גם בהנחה שהמצלמה מביטה בכל נקודה (לא הוקלט כיוון)",
        "covOmni": "לא הוקלט כיוון - החיישן נחשב כרואה לכל הכיוונים",
        "byNav": "נשפט לפי {track}, המיקום של הכלי עצמו - אין אמת בהקלטה",
        "clrOk": "הקרוב ביותר {d} מ' מ-{body} ב-{t} ש' (לשמור: {lim} מ')",
        "clrNear": "{d} מ' מ-{body} ב-{t} ש' - קרוב מ-{lim} מ' שיש לשמור, {dur} ש' בסך הכול ({n} פעמים)",
        "clrHit": "התנגשות: {d} מ' מ-{body} ב-{t} ש' (גודל הכלי עצמו: {lim} מ')",
        "clrBelief": "לפי {nav} הוא שמר {d} מ'",
        "belOk": "מה שהוא מאמין שכיסה ({pct} %) הוא מה שכיסה ({real} %)",
        "belWrong": "מאמין שבדק {n} נקודות שמעולם לא ראה: {names} - הוא מדווח {pct} %, האמת {real} %",
        "belExtra": "{n} נקודות נראו בלי שידע",
        "modelEmpty": "לא זוהו נתוני מודל",
        "cut": "ההקלטה נגמרת באוויר ב-{t} ש', {h} מ' מעל נקודת ההתחלה: בהמשך בליסטי ({drag}) היא מגיעה לקרקע {fall} ש' אחר כך, {d} מ' הלאה, ב-{v} מ'/ש' - חיזוי: בלי עילוי, בלי דחף",
    },
}
EDGE = {"en": {"max": "maximum", "min": "minimum"}, "he": {"max": "מקסימום", "min": "מינימום"}}
SHARES = ("share",)


def _v(x: Any) -> str:
    if x is None:
        return "—"
    if isinstance(x, bool):
        return str(x)
    if isinstance(x, (int, np.integer)):
        return str(int(x))
    if isinstance(x, (float, np.floating)):
        f = float(x)
        if not math.isfinite(f):
            return "—"
        a = abs(f)
        return "%.0f" % f if a >= 100 else "%.1f" % f if a >= 10 else "%.2f" % f if a >= 0.1 else "%.2g" % f
    return str(x)


def axis_word(a: Any, lang: str) -> str:
    """An axis in words: roll, heading, "path y" (across the path); a letter stays."""
    a = str(a)
    return AXIS_HE.get(a, a.replace("path ", "מסלול ")) if lang == "he" else a


def why_text(code: str, v: Dict[str, Any], lang: str) -> str:
    """one reason in words"""
    W = WHY.get(lang, WHY["en"])
    t = W.get(code)
    if t is None:
        return code
    if code in _ONE and v.get(_ONE[code]) == 1:          # one is said in the singular ("1 command chain", not "chain(s)")
        t = W.get(code + "1", t)
    vals: Dict[str, str] = {}
    for k, x in v.items():
        if k in SHARES or k == "share":
            vals[k] = "%.1f %%" % (100 * float(x)) if x is not None else "—"
        elif k == "edge":
            vals[k] = EDGE.get(lang, EDGE["en"]).get(str(x), str(x))
        elif k == "kinds":
            vals[k] = ", ".join(EVENT.get(lang, EVENT["en"]).get(z, z) for z in x)
        elif k == "modes" and code == "spdweight":
            vals[k] = "; ".join(f"{m['mode'] or '—'} {_v(m['weight'])} ({HOLDS.get(lang, HOLDS['en'])[m['holds']]})" for m in x)
        elif k in ("axes", "axis", "into") and lang == "he" and x is not None:    # GN5: the axes in words
            z = x if isinstance(x, list) else [x]
            vals[k] = ", ".join(axis_word(a, lang) for a in z)
        elif k == "path" and code == "sweepOk":           # GN7: where the sweep went in
            vals[k] = {"en": {"command": "closed loop, through its command", "mixer": "into the mixer", "open": "into the mixer, the loop above it open",
                              "closedAround": "into the mixer, the loop above it closed around it"},
                       "he": {"command": "חוג סגור, דרך הפקודה שלו", "mixer": "לתוך המיקסר", "open": "לתוך המיקסר, החוג מעליו פתוח",
                              "closedAround": "לתוך המיקסר, החוג מעליו סגור סביבו"}}.get(lang, {}).get(str(x), str(x))
        elif k == "kind" and code == "mixKind":
            from svcore import profiles as pf
            vals[k] = pf.WORDS.get(lang, pf.WORDS["en"])["kind"].get(str(x), str(x))
        elif k == "items":
            vals[k] = ", ".join(str(z) for z in x)
        elif k == "form":
            vals[k] = {"en": {"matrix": "its matrix", "geometry": "from its geometry"}, "he": {"matrix": "המטריצה שלו", "geometry": "מהגאומטריה שלו"}}.get(lang, {}).get(str(x), str(x))
        elif (k == "modes" and code != "ctrlModes") or k == "axes":
            vals[k] = ", ".join(NO_MODE.get(lang, NO_MODE["en"]).get(str(z), str(z)) for z in x)
        elif k == "names":
            more = int(v.get("more") or 0)
            vals[k] = ", ".join(str(z) for z in x) + ((" (+%d)" % more) if more else "")
        elif k == "terms":                               # GN4: P 0.62, I 0.30 ...
            vals[k] = ", ".join("%s %s" % (tk.upper(), _v(tv)) for tk, tv in x.items())
        elif k == "modes" and code == "ctrlModes":
            vals[k] = "; ".join(ctrl_words(m, lang) for m in x)
        elif k == "s" and code.startswith("navOff"):    # (it was "1.1 s of flight": read as how long it lasted)
            vals[k] = "" if x is None else ""
        elif k == "lost":                                # what it did while the vehicle had no GNSS: the words of the line over the map
            from app.run_nav import lost_said
            vals[k] = lost_said(x, lang).rstrip(".").replace("The GNSS", "the GNSS", 1)      # inside a list of reasons
        elif k == "k" and code.startswith("nav") and isinstance(x, (int, float)):
            vals[k] = "%.0f" % x if x >= 10 else "%.2g" % x
        elif k == "src":
            vals[k] = {"truth": "the truth" if lang == "en" else "האמת", "imu": "the IMU" if lang == "en" else "ה-IMU"}.get(str(x), str(x))
        elif k == "segs":                                # GN2: the solution flown on, stretch by stretch
            vals[k] = ", ".join("%s %s–%s s" % (sg["name"], secs(sg["t0"]), secs(sg["t1"])) for sg in x[:12])
        elif k == "check" and code == "navcheck":           # which two of its own quantities do not agree - not the check's code
            vals[k] = {"en": {"posvel": "its velocity does not agree with how its position moves", "velimu": "its velocity does not agree with the IMU's accelerations", "gyroatt": "its attitude does not agree with the gyros"},
                       "he": {"posvel": "המהירות שלו לא מתיישבת עם תנועת המיקום שלו", "velimu": "המהירות שלו לא מתיישבת עם התאוצות של ה־IMU", "gyroatt": "הזווית שלו לא מתיישבת עם הג'ירו"}}.get(lang, {}).get(str(x), str(x))
        elif k == "dr":                                  # GN1: a circle's radius against the planned one, when there is one
            vals[k] = "" if x is None else (", %s m from the planned" if lang == "en" else ", %s מ' מהמתוכנן") % _v(x)
        elif k in ("pct", "real") and isinstance(x, (int, float)):
            vals[k] = "%.0f" % x
        elif k == "drag":
            vals[k] = (("drag of the model: {bc} kg/m²" if lang == "en" else "גרר המודל: {bc} ק\"ג/מ'²").format(bc=_v(v.get("bc")))
                       if x == "bc" else
                       ("drag fitted from this recording: {k} per second, linear in the speed" if lang == "en"
                        else "גרר שהותאם מההקלטה הזו: {k} לשנייה, ליניארי במהירות").format(k=_v(v.get("lin"))) if x == "lin"
                       else ("no drag: none in a parameters file, none that fits the recording" if lang == "en"
                             else "בלי גרר: אין בקובץ פרמטרים, ואין כזה שמתאים להקלטה"))
        elif k in ("t", "t0", "t1", "tPeak", "time", "longest", "delay", "fall", "dur") or (k == "v" and code in ("gap", "lag", "stageLag")):
            vals[k] = secs(x) if isinstance(x, (int, float)) else "—"
        else:
            vals[k] = _v(x)
    if not v.get("u"):                                   # no unit known: none written (not "—")
        t = t.replace(" {u}", "")
    try:
        # once in words, in both languages ("פעם אחת", not "1 פעמים"); "1×" beside a command was read as a factor
        return _ONCE_HE.sub("פעם אחת", t.format(**vals)) if lang == "he" else _TIMES.sub(lambda m: "once" if m[1] == "1" else m[1] + " times", t.format(**vals))
    except (KeyError, IndexError):
        return t


_ONE = {"modeChains": "c", "ctrlModes": "n", "unitsOk": "n"}      # the count that decides a reason's singular form (`<code>1`)
_TIMES = re.compile(r"(?<![\d.,])(\d+)×")
_ONCE_HE = re.compile(r"(?<![\d.,])1 פעמים")


def whys(ws: Sequence, lang: str) -> str:
    return "; ".join(why_text(c, v, lang) for c, v in ws)


def element_name(name: str, lang: str) -> str:
    if lang == "he" and name.startswith("sweep "):           # GN7: "sweep X → Y"
        return "סריקה " + name[6:]
    if lang == "he" and name.endswith(" · IMU alone"):       # INS1: "<solution> · IMU alone"
        return name[:-len(" · IMU alone")] + " · IMU לבדו"
    if lang == "he" and name.endswith(" (achieved)"):
        return name[:-len(" (achieved)")] + " (בפועל)"
    return ELEMENT_HE.get(name, name) if lang == "he" else name


# ------------------------------------------------------------------------------------------------ on the Store

PF_WORDS = {"en": {"chosen": "Judged as a platform of the kind **{k}** (the profile chosen): its limits for {roles}",
                    "guessed": "The names suggest a platform of the kind **{k}** - write [[profile {id}]] (or choose its icon on the map) to judge the chain by its limits for {roles}",
                    # a delivered file holds no editing hint (Part.final): what was not done, not how to do it here
                    "guessedFinal": "The names suggest a platform of the kind **{k}**; it was not chosen, so its limits for {roles} did not judge the chain",
                    "not": "; not asked of it: {list}"},
            "he": {"chosen": "נשפט ככלי מסוג **{k}** (הפרופיל שנבחר): הגבולות שלו ל{roles}",
                   "guessed": "השמות מציעים כלי מסוג **{k}** - כתוב [[profile {id}]] (או בחר את האייקון שלו במפה) כדי לשפוט את השרשרת לפי הגבולות שלו ל{roles}",
                   "guessedFinal": "השמות מציעים כלי מסוג **{k}**; הוא לא נבחר, ולכן הגבולות שלו ל{roles} לא שפטו את השרשרת",
                   "not": "; לא נדרש ממנו: {list}"}}


def doc_profile(p: Part) -> Optional[str]:
    """GN8b: the document's [[profile X]], when it has one (app/reportparts.py keeps it for every part)"""
    from app.reportparts import _SHARED
    memo = _SHARED.get(id(p.extra)) or {}
    return str((memo.get("profile") or {}).get("want") or "") or None


def doc_chain(p: Part, rid: str, lang: str, series: bool = False) -> Dict:
    """One document's chain of a file, found once: every [[chain STAGE]], the strip, the table and the method read the
    same answer (a ready End-to-end report has a dozen such parts - each ran the whole chain again). Kept only for the
    length of one expand_all (app/reportparts._SHARED); the result is read, never changed, by the parts."""
    from app.reportparts import _SHARED
    memo = _SHARED.get(id(p.extra))
    prof = doc_profile(p)
    if memo is None:
        return run_chain(p.store, rid, None, lang, series=series, profile=prof)
    key = ("chain", rid, lang, prof)
    if key not in memo:                                  # with the series: they serve a reader without them too
        from app.reportparts_verdicts import doc_departures
        from app.stage_cards import agree
        memo[key] = run_chain(p.store, rid, None, lang, series=True, profile=prof)            # (as checked: the list is made of it)
        memo[key] = agree(memo[key], doc_departures(p, rid), lang)
    return memo[key]


def _said_once(p: Part, key) -> bool:
    """True when this document already said it (the memo of one expand_all); marks it said"""
    from app.reportparts import _SHARED
    memo = _SHARED.get(id(p.extra))
    if memo is None:
        return False
    k = ("said",) + tuple(key)
    seen = k in memo
    memo[k] = {}
    return seen


def profile_words(pick: Dict, lang: str, final: bool = False) -> str:
    """GN8b: the line that says which platform's profile set the chain's bounds"""
    from svcore import profiles as pf
    W = PF_WORDS.get(lang, PF_WORDS["en"])
    pw = pf.WORDS.get(lang, pf.WORDS["en"])
    pr = pick["profile"]
    roles = ", ".join(pw["role"].get(r, r) for r, _, _ in pr["checks"]) or "—"
    out = W["chosen" if pick["chosen"] else "guessedFinal" if final else "guessed"].format(k=pw["kind"].get(pr["kind"], pr["kind"]), roles=roles, id=pr["kind"])
    if pr["notAsked"] and pick["chosen"]:
        out += W["not"].format(list=", ".join(pw["role"].get(r, r) for r in pr["notAsked"]))
    return out + "."


def _mixer_kind(r: Dict, kind: str):
    """GN8b: a mixer recognised as one the platform does not have (a quad X on an aircraft) is a doubt"""
    from svcore import profiles as pf
    for el in (r["stages"].get("mixer") or {}).get("elements", []):
        if el.get("element") == "type" and pf.mixer_fits(kind, (el.get("numbers") or {}).get("type", "custom")) is False:
            el["status"] = "doubt"
            el["why"] = list(el["why"]) + [("mixKind", {"type": el["numbers"]["type"], "kind": kind})]
            r["stages"]["mixer"]["status"] = ch.worst([e["status"] for e in r["stages"]["mixer"]["elements"]])
            for row in r["table"]:
                if row["stage"] == "mixer" and row["element"] == "type":
                    row["status"], row["why"] = el["status"], el["why"]


_CHAINS: "OrderedDict[Any, Dict]" = OrderedDict()
_CHAIN_WAIT: Dict[Any, threading.Lock] = {}


def chain_kept(store, rid: str, opts: Optional[Dict] = None, lang: str = "en", model_path: Optional[str] = None, profile: Optional[str] = None) -> Dict:
    """`run_chain`, worked out once for a recording as it is now: a file that opens is asked for it by its map, the line over it, its list of
    departures and its history, side by side - whoever comes second waits for the first one's answer. Read, never changed, by who gets it."""
    def key_of():
        run = store.get(rid).run
        lim = thresholds.for_run(store, rid, opts)
        model = model_path or ch.find_model_file(run.beside or (run.file_path if not run.file_path.startswith("python:") else None))
        return (*as_it_is(store, rid), lang, repr(lim), profile or "", repr(autocheck.user_profiles()) if profile else "", model, os.path.getmtime(model) if model and os.path.isfile(model) else 0)
    got = once(_CHAINS, _CHAIN_WAIT, 16, key_of, lambda: run_chain(store, rid, opts, lang, model_path, False, profile))
    return {**got, "answer": dict(got["answer"])} if got.get("answer") else dict(got)          # (the route adds what stands out to the answer)


def run_chain(store, rid: str, opts: Optional[Dict] = None, lang: str = "en", model_path: Optional[str] = None,
              series: bool = False, profile: Optional[str] = None) -> Dict:
    """One open file's chain: the plan from its names, every stage checked, the reasons in words. The bounds: the
    user's Settings, `opts` over them (the page's own copy), the recording's thresholds file over both (app/thresholds.py).
    GN8b: under them all, the platform's profile (`profile`: the document's [[profile X]], else guessed from the names)
    when neither the Settings nor the file chose a kind of vehicle."""
    from app.reportparts import state_signals
    from svcore.objects import apply_names, find_objects
    from app.names import names_of
    lr = store.get(rid)
    ids = [f"{rid}/{n}" for n in lr.run.signals]

    def read(sid):
        t, y = store.signal(sid)
        return np.asarray(t, dtype=np.float64), np.asarray(y, dtype=np.float64)
    d = find_objects([(i, i.split("/", 1)[1]) for i in ids], rid, lr.name, read, lr.run.beside or lr.run.file_path)
    d = apply_names(d, names_of(store, rid), rid, list(lr.run.signals))      # REV-S3: a class corrected, an object named
    objs = d["candidates"]
    sts = state_signals(store, [rid])
    states = list(dict.fromkeys([i for i in ids if store.labels(i)] + list(sts)))
    p = ch.plan(ids, objs, states)
    p["unplaced"] = [c["name"] for c in d["bare"]]        # INS-L3: x / y / z with nothing that says where they start
    from app.loops import run_modes
    modes = run_modes(store, rid)
    mf = model_path or ch.find_model_file(lr.run.beside or (lr.run.file_path if not lr.run.file_path.startswith("python:") else None))
    model = None
    model_err = None
    if mf:
        try:
            model = ch.model_from_file(mf)
            p["modelFile"] = mf
        except (OSError, ValueError) as e:
            model_err = f"{os.path.basename(mf)}: {e}"
    # IN1: the site file beside the recording - the mission is judged against it, its bodies and points are places
    # and the 3D models placed on the map as structures to keep away from
    site, sf, site_err = site_of(store, rid)
    if sf and not site_err:
        p["siteFile"] = sf
    p["site"] = bool(site)
    lim = thresholds.for_run(store, rid, opts)
    pick = None
    try:
        from app.verdict_rows import pick_profile
        pick = pick_profile(store, [rid], profile or "")
    except KeyError:
        pick = None                                      # an unknown profile: [[profile]] says so; the chain keeps its own
    if pick and pick["chosen"] and lim.get("vehicle", "generic") == "generic":     # a guess only suggests (A2)
        from svcore import profiles as pf
        for k, v in pf.chain_limits(pick["profile"]).items():
            if k not in (lim.get("changed") or {}):     # the user's own and the file's stay
                lim["values"][k] = v
    from app.validity import active_window
    w = active_window(store, rid)
    q_, read_ = p, read
    unplaced = [o["name"] for o in [p.get("truth"), *p["navigation"], *p["receivers"]] if o and o.get("pos") in ("ned", "enu") and not o.get("origin")]
    # GEN 7: local metres that start nowhere known - the distances are worked out all the same (not beside a site: its bodies
    # stand somewhere, and against them only a track with a place of its own is judged)
    if unplaced and not site:
        from svcore.objects import as_lla, for_distances
        away: Dict[str, Any] = {}

        def lla(o):
            got = as_lla(for_distances(o), read) if o else None
            if got and got[0].get("local"):
                away.update({got[0]["picks"][k]["id"]: got[1] for k in ("lat", "lon", "alt")})
                return {**got[0], "origin": None}
            return o
        truths_ = [lla(o) for o in p.get("truths") or []]
        p = {**p, "truth": truths_[0] if truths_ else lla(p.get("truth")), "truths": truths_, **{k: [lla(o) for o in p[k]] for k in ("navigation", "receivers", "waypoints", "targets")}}
        as_read = read
        read = lambda i: away[i](i) if i in away else as_read(i)         # noqa: E731
        q_, read_ = p, read
    if site and site.get("origin"):                      # INS-L: tracks in local metres, placed where the site says
        from svcore.objects import as_lla
        made: Dict[str, Any] = {}

        def put(o):
            got = as_lla(o, read, site["origin"]) if o else None
            if got and got[0].get("local"):
                made.update({got[0]["picks"][k]["id"]: got[1] for k in ("lat", "lon", "alt")})
            return got[0] if got else o
        truths_ = [put(o) for o in p.get("truths") or []]
        q_ = {**p, "truth": truths_[0] if truths_ else put(p.get("truth")), "truths": truths_, "navigation": [put(o) for o in p["navigation"]], "receivers": [put(o) for o in p["receivers"]]}
        read_ = lambda i: made[i](i) if i in made else read(i)          # noqa: E731
    try:                                                 # what the navigation is compared with: the same for the check, the map and the report
        q_["reference"] = reference.choose([o for o in [q_.get("truth"), *q_["receivers"], *q_["navigation"]] if o], read_, ids, run_nav.reference_of(store, rid))
        q_.update(labels=store.labels, own=ch.own_limit(ch.options(lim["values"]), "navErr"))
        q_["navAnswer"] = p["navAnswer"] = chain_answer.navigation(q_, read_, ids)
    except FileClosed:
        raise
    except Exception:                                    # the stages stand without it
        log.warning("the navigation's reference could not be found", exc_info=True)
    r = ch.check(p, read, store.is_state, modes, lim["values"], model, ids, site, (w["t0"], w["t1"]) if w else None)
    r["window"] = w
    try:                                                 # WA-6: what the run came to, over the map
        r["answer"] = chain_answer.answer(q_, read_, ids, r["stages"], float(lim["values"].get("wpRadius") or 50.0), modes)
        if r["answer"] and r["answer"].get("nav"):       # WA-12: what came and went with the navigation's gap
            from app.run_gaps import reason
            r["answer"]["why"] = (reason(store, rid, lang, "nav") or {}).get("said")
        r["answer"]["said"] = run_nav.words(r["answer"], lang)
        from app.sites import heights_drawn, heights_each, heights_of_local
        flown = next((o for o in [p.get("truth"), *p["navigation"], *p["receivers"]] if o), None) if not unplaced else None
        r["answer"]["heights"] = heights_drawn(store, rid, flown["picks"]) if flown and flown.get("pos") == "lla" and not flown.get("local") else heights_of_local(store, rid, flown) if flown else None
        if r["answer"]["heights"] and "corner" not in r["answer"]["heights"]:
            from app.reportparts import detect_objects
            r["answer"]["heights"]["of"] = heights_each(store, rid, detect_objects(store, [rid]), r["answer"]["heights"]["ref"])
    except FileClosed:
        raise
    except Exception:                                    # the stages stand without it
        log.warning("the run's answer could not be made", exc_info=True)
        r["answer"] = None
    r["thresholds"] = thresholds.public(lim)
    r["thresholdsWords"] = thresholds.words(lim, lang)
    if pick:                                             # GN8b: which platform judged, and what it does not ask
        # a chosen profile judged: its line first; a guess only suggests - after the lines that say what judged
        r["thresholdsWords"].insert(0 if pick["chosen"] else len(r["thresholdsWords"]), profile_words(pick, lang))
        if pick["chosen"]:
            _mixer_kind(r, pick["profile"]["kind"])
    # a delivered file (Part.final) reads the guessed profile's line without its editing hint
    hint = profile_words(pick, lang) if pick and not pick["chosen"] else None
    r["thresholdsWordsFinal"] = [profile_words(pick, lang, final=True) if pick and line == hint else line for line in r["thresholdsWords"]]
    p["stages"] = ch.found_stages(p) if not model else sorted(set(ch.found_stages(p)) | {"model"}, key=ch.STAGES.index)
    for stg in r["stages"].values():
        for el in stg["elements"]:
            el["text"] = whys(el["why"], lang)
            el["label"] = element_name(el["element"], lang)
    for row in r["table"]:
        row["text"] = whys(row["why"], lang)
        row["label"] = element_name(row["element"], lang)
        if row.get("record"):
            row["text"] += " - " + ("record: " if lang == "en" else "להקליט: ") + record_words(row["record"], lang)
    site_out = None
    if sf or site:
        placed = site["models"][len(site["models"]) - site.get("placed", 0):] if site else []     # on the map already
        own = {**site, "models": site["models"][:len(site["models"]) - len(placed)]} if site else None
        pl = st_.file_places(own, sf or "") if own else []
        site_out = {"placed": placed, "file": sf, "error": site_err, "name": site["name"] if site else "", "places": pl,
                    "sensor": site["sensor"] if site else None, "limits": site["limits"] if site else None}
    extra = {"_mission": r.get("missionSeries") or {}, "_navSeries": r.get("navSeries") or {}, "_plan": p, "_read": read} if series else {}
    return {**extra, "site": site_out,
            "runId": rid, "file": lr.name, "stages": r["stages"], "table": r["table"], "options": r["options"],
            "thresholds": r["thresholds"], "thresholdsWords": r["thresholdsWords"],
            "thresholdsWordsFinal": r["thresholdsWordsFinal"], "window": r["window"], "answer": r["answer"],
            "plan": {"stages": p["stages"], "unplacedLocal": unplaced, "loops": p["loops"], "outputs": p["outputs"], "mixer": p["mixer"], "speedWeight": p["speedWeight"],
                     "sensors": [{k: v for k, v in s.items()} for s in p["sensors"]],
                     "objects": {k: [o["name"] for o in p[k]] for k in ("navigation", "receivers", "waypoints", "targets")},
                     "reference": (p.get("navAnswer") or {}).get("ref"),
                     "truth": p["truth"]["name"] if p.get("truth") else None, "modelFile": p.get("modelFile"), "modelError": model_err},
            "profile": {"kind": pick["profile"]["kind"], "chosen": pick["chosen"]} if pick else None,
            "mode": sts[0] if sts else None, "statusWords": STATUS.get(lang, STATUS["en"]), "stageWords": STAGE.get(lang, STAGE["en"]),
            "kindWords": KIND.get(lang, KIND["en"])}


# ------------------------------------------------------------------------------------------------ the report part

_RECORD_HE = (("a site file beside the recording: <name>.site.json or site.json (structures, points to inspect, sensor, limits); the camera:",
               "קובץ אתר ליד ההקלטה: <name>.site.json או site.json (מבנים, נקודות לבדיקה, חיישן, גבולות); המצלמה:"),
              ("a parameters file beside the recording:", "קובץ פרמטרים ליד ההקלטה:"), ("and the truth:", "והאמת:"),
              ("and the outputs", "והיציאות"),
              ("- the truth: a flight log has none; record a simulation (e.g. ArduPilot SITL logs it as SIM / SIM2)",
               "- האמת: בלוג טיסה אין אותה; הקליטו סימולציה (למשל ArduPilot SITL רושם אותה כ-SIM / SIM2)"))


def record_words(text: str, lang: str) -> str:
    """What to record for a missing stage (`chain.RECORD`: the guide's names) with its few words in the report's language."""
    if lang == "he":
        for en, he in _RECORD_HE:
            text = text.replace(en, he)
    return text


PART_STAGES = ch.STAGES + ("table", "fidelity", "identify", "method", "strip", "response", "imu", "scenarios")
H: Dict[str, Dict[str, Any]] = {"en": {"title": "The chain end to end - {f}", "intro": "**{f}**: {n} of {of} stages recorded ({list}); each checked on its own, on every sample. "
                                                             "A loop not in control in a mode is not counted there.",
            "table": "Every stage, every element", "head": ["Stage", "Element", "Status", "Why"],
            "stage_none": "*Not in the recording - record: {r}*", "none": "No stage of the guidance-navigation-control chain found in the open files (names: Help ▸ Name your signals ▸ What to record at each stage).",
            "verdict_ok": "**Observed: every stage recorded looks sound** (the app's own bounds - observations, not verdicts).",
            "verdict": "**Observed: {list}** - in {where} (the app's own bounds - observations, not verdicts).",
            "sound": "*Sound ({n}): {list}.*",
            "unasked": "*Not judged here - nothing in this recording to judge them by: {list}.*",
            "imu_partial": "{text}; the navigation is not checked here, so neither is what they measure",
            "v_err": ["1 off", "{n} off"], "v_lim": ["1 limitation", "{n} limitations"], "v_dbt": ["1 doubtful", "{n} doubtful"],
            "plot": "{m} vs its command", "strip": "The chain:", "diff": "difference (right axis)", "hl": "{s} · {e}: {w}", "event_plot": "{s} - {w}", "model_file": "From {file}.",
            "events_head": ["From (s)", "To (s)", "What", "Signal", "Value"], "sens_head": ["Sensor", "Status", "Bias", "Scale", "Noise", "Delay (s)", "Rate (Hz)", "Longest gap (s)"],
            "axes_head": ["IMU axis", "Status", "Bias", "Scale", "Noise", "Delay (s)"],
            "nav_head": ["Solution", "Status", "Horizontal RMS / max (m)", "Height RMS (m)", "Drift (m/min)", "Velocity RMS N / E / D (m/s)", "Attitude RMS roll / pitch / heading (°)", "Resets", "Nearest other (RMS m)"],
            "loop_head": ["Loop", "Kind", "Status", "RMS", "Delay (s)", "Overshoot", "Why"], "model_head": ["Datum", "Value", "Status", "Rule"],
            "mix_head": ["Output", "Status", "R²", "Saturated", "Coefficients"],
            "mode_lead": "**The command chain per mode** (in control: ● · recorded but not in control: ○ · not recorded: —).",
            "mode_head0": ["Mode", "From (s)", "To (s)", "Chain (outermost first)"],
            "chg_lead": "**At each mode change** - what entered and left the chain; each command's jump, how long its loop took to settle, whether it started inside its band.",
            "chg_head": ["At (s)", "From → to", "Entered", "Left", "Commands (jump; settled after s; inside)"],
            "acc_lead": "**The acceleration loop, segment by segment** - `{name}` against the acceleration achieved ({src}, {axis}).",
            "acc_head": ["Mode", "From (s)", "To (s)", "RMS (m/s²)", "Mean (m/s²)", "Delay (s)", "Largest (m/s²)", "Command span (m/s²)"],
            "never": "never", "yes_": "yes", "no_": "no",
            "ctrl_head": ["Mode", "From (s)", "To (s)", "Control mode"],
            "map_head": ["Output", "Behaves as the model's"], "map_signs": "Each axis' sign against the model",
            "pid_head": ["Controller", "Status", "P", "I", "D", "FF", "At a stop", "Wind-up", "Reset at a mode change"],
            "wp_head": ["#", "Planned (lat, lon, alt)", "Reached", "Nearest (m)", "At (s)", "Altitude at it (m)", "Cross-track max / RMS (m)", "Circle (radius; off its circle, RMS)"],
            "wp_lead": "**The path against its {n} waypoints** ({shape}; judged on {src} `{track}`{frame}).",
            "wp_list": "the mission's list", "wp_held": "the waypoint in force", "wp_yes": "yes", "wp_no": "skipped", "wp_miss": "missed", "wp_ahead": "the recording ended before it",
            "wp_src": {"truth": "the truth", "navigation": "the navigation", "receiver": "the GPS"},
            "wp_frame": {"start": "; planned altitudes above the start", "msl": "; planned altitudes above sea level"},
            "wp_other": "Non-navigation commands (listed, not judged): {items}.", "wp_cmd": "command {c} at {t} s",
            "wp_edits": "Changed in flight: {items}.", "wp_edit": "item {k} at {t} s"},
     "he": {"title": "השרשרת מקצה לקצה - {f}", "intro": "**{f}**: {n} מתוך {of} שלבים הוקלטו ({list}); כל אחד נבדק לבדו, על כל דגימה. "
                                                          "חוג שאינו בשליטה במוד אינו נספר בו.",
            "table": "כל שלב, כל רכיב", "head": ["שלב", "רכיב", "מצב", "למה"],
            "stage_none": "*לא בהקלטה - להקליט: {r}*", "none": "לא נמצא אף שלב של שרשרת ההנחיה-ניווט-בקרה בקבצים הפתוחים (שמות: עזרה ▸ תנו שמות לסיגנלים ▸ מה להקליט בכל שלב).",
            "verdict_ok": "**נצפה: כל שלב שהוקלט נראה תקין** (הגבולות של האפליקציה עצמה - תצפיות, לא הכרעות).",
            "verdict": "**נצפה: {list}** - ב{where} (הגבולות של האפליקציה עצמה - תצפיות, לא הכרעות).",
            "sound": "*תקינים ({n}): {list}.*",
            "unasked": "*לא נשפט כאן - אין בהקלטה הזו במה לשפוט אותם: {list}.*",
            "imu_partial": "{text}; הניווט אינו נבדק כאן, ולכן גם לא מה שהם מודדים",
            "v_err": ["חריגה אחת", "{n} חריגות"], "v_lim": ["מגבלה אחת", "{n} מגבלות"], "v_dbt": ["מפוקפק אחד", "{n} מפוקפקים"],
            "plot": "{m} מול הפקודה", "strip": "השרשרת:", "diff": "ההפרש (ציר ימני)", "hl": "{s} · {e}: {w}", "event_plot": "{s} - {w}", "model_file": "מתוך {file}.",
            "events_head": ["מ- (ש')", "עד (ש')", "מה", "סיגנל", "ערך"], "sens_head": ["חיישן", "מצב", "הטיה", "קנה מידה", "רעש", "השהיה (ש')", "קצב (Hz)", "הפער הארוך (ש')"],
            "axes_head": ["ציר IMU", "מצב", "הטיה", "קנה מידה", "רעש", "השהיה (ש')"],
            "nav_head": ["פתרון", "מצב", "אופקי RMS / מקס' (מ')", "גובה RMS (מ')", "סחיפה (מ'/דקה)", "מהירות RMS צפון / מזרח / מטה (מ'/ש')", "זוויות RMS גלגול / עלרוד / כיוון (°)", "איפוסים", "הקרוב מהאחרים (RMS מ')"],
            "loop_head": ["חוג", "סוג", "מצב", "RMS", "השהיה (ש')", "חריגה", "למה"], "model_head": ["נתון", "ערך", "מצב", "כלל"],
            "mix_head": ["יציאה", "מצב", "R²", "ברוויה", "מקדמים"],
            "mode_lead": "**שרשרת הפקודות בכל מוד** (בשליטה: ● · הוקלט ולא בשליטה: ○ · לא הוקלט: —).",
            "mode_head0": ["מוד", "מ- (ש')", "עד (ש')", "שרשרת (החיצוני קודם)"],
            "chg_lead": "**בכל מעבר מוד** - מה נכנס ומה יצא מהשרשרת; הקפיצה של כל פקודה, כמה זמן לקח לחוג שלה להתייצב, האם התחיל בתוך הפס שלו.",
            "chg_head": ["ב- (ש')", "מ- → אל", "נכנס", "יצא", "פקודות (קפיצה; התייצב אחרי ש'; בפנים)"],
            "acc_lead": "**חוג התאוצה, קטע אחר קטע** - `{name}` מול התאוצה שהושגה ({src}, {axis}).",
            "acc_head": ["מוד", "מ- (ש')", "עד (ש')", "RMS (מ'/ש'²)", "ממוצע (מ'/ש'²)", "השהיה (ש')", "הגדול (מ'/ש'²)", "טווח הפקודה (מ'/ש'²)"],
            "never": "אף פעם", "yes_": "כן", "no_": "לא",
            "ctrl_head": ["מוד", "מ- (ש')", "עד (ש')", "מוד בקרה"],
            "map_head": ["יציאה", "מתנהגת כמו (במודל)"], "map_signs": "הסימן של כל ציר מול המודל",
            "pid_head": ["בקר", "מצב", "P", "I", "D", "FF", "בקצה", "צבירה", "איפוס במעבר מוד"],
            "wp_head": ["#", "מתוכנן (קו רוחב, אורך, גובה)", "הושגה", "הקרוב ביותר (מ')", "ב- (ש')", "הגובה בה (מ')", "סטייה מהקו מקס' / RMS (מ')", "הקפה (רדיוס; מחוץ למעגל, RMS)"],
            "wp_lead": "**המסלול מול {n} נקודות הציון** ({shape}; נשפט לפי {src} `{track}`{frame}).",
            "wp_list": "רשימת המשימה", "wp_held": "נקודת הציון בתוקף", "wp_yes": "כן", "wp_no": "דולגה", "wp_miss": "הוחמצה", "wp_ahead": "ההקלטה נגמרה לפניה",
            "wp_src": {"truth": "האמת", "navigation": "הניווט", "receiver": "ה-GPS"},
            "wp_frame": {"start": "; גבהים מתוכננים מעל נקודת ההתחלה", "msl": "; גבהים מתוכננים מעל פני הים"},
            "wp_other": "פקודות שאינן ניווט (מפורטות, לא נשפטות): {items}.", "wp_cmd": "פקודה {c} ב-{t} ש'",
            "wp_edits": "שונו בטיסה: {items}.", "wp_edit": "פריט {k} ב-{t} ש'"}}


def chain_files(store, rids: Sequence[str]) -> List[str]:
    """the open files with the evidence of a run (ch.is_chain): the library offers
    the part, the ready report, for them"""
    from svcore.objects import detect, with_site
    from svcore.site import origin_beside
    out = []
    for rid in rids:
        lr = store.get(rid)
        ids = [f"{rid}/{n}" for n in lr.run.signals]
        objs = with_site(detect([(i, i.split("/", 1)[1]) for i in ids], rid, lr.name), origin_beside(lr.run.beside or lr.run.file_path))["candidates"]
        p = ch.plan(ids, objs, [i for i in ids if store.labels(i)])
        if ch.is_chain(p):
            out.append(rid)
    return out


def chain(p: Part, rids: List[str], arg: str, o: Dict):
    """[[chain]] / [[chain STAGE]]: per file with the chain - the stage's section (or every stage and the final table)"""
    L = p.lang if p.lang in H else "en"
    W = H[L]
    want = arg.strip().lower()
    if want and want not in PART_STAGES:
        raise PartError("[[chain %s]]: no such stage - %s." % (want, ", ".join(PART_STAGES)))
    # a site to be judged against needs a way flown, not a chain
    files = [r for r in rids if has_site(p.store, r)] if want == "mission" else []
    files = files or chain_files(p.store, rids)
    if not files:
        p.say("*%s*" % W["none"])
        return
    if want == "fidelity":
        _fidelity(p, files, L)
        return
    if want == "scenarios":                              # RG8: several flights of one kind compared
        from app.reportparts_scenarios import scenarios
        scenarios(p, files, L, o)
        return
    if want == "method":
        from app.reportparts_method import method
        n = len(p.md)
        method(p, files, L)
        if len(p.md) > n and p.md[n][:1] not in "|-#[!<":
            p.md[n] = SOUND * 2 + p.md[n]                # what the marks mean is no mark of this section
        return
    if want == "identify":
        from app.reportparts_identify import identify
        identify(p, files, L)
        return
    if want == "strip":
        _strip(p, files, L)
        return
    if want == "response":
        _response(p, files, L)
        return
    if want == "imu":
        _imu_part(p, files, L)
        return
    results = []
    # several runs of one mission: what they share is said once, and only a run unlike the others is one to look at
    siblings = run_nav.group(p.store, files, L) if want in ("", "navigation", "table") and len(files) > 2 else None
    for rid in files:
        r = doc_chain(p, rid, L, series=True)
        results.append(r)
        f = _name(p.store, rid)
        if want == "mission" and len(files) > 3:
            continue                                     # many runs (a Monte-Carlo): a row each in the table below, not a section each
        stages = [want] if want and want != "table" else ([] if want == "table" else list(ch.STAGES))
        if not want:
            found = [s for s in ch.STAGES if s in r["stages"]]
            of = len(ch.STAGES) - (0 if r.get("site") else 1)        # the mission counts where a site file says what it was
            p.say(W["intro"].format(f=f, n=len(found), of=of, list=", ".join(STAGE[L][s] for s in found)))
        # which thresholds judged, when they are not the defaults. RG5: a stage alone says them once per document,
        # after its own text - before it they were the first sentence (the folded gist) of every stage's section
        single = bool(want) and want != "table"
        said = _said_once(p, ("thresholdsWords", rid)) if single else False
        words = r.get("thresholdsWordsFinal", r["thresholdsWords"]) if p.final else r["thresholdsWords"]
        if not single:
            for line in words:
                p.say("*%s*" % line)
        for s in stages:
            _stage(p, r, s, o, L, many=not want)
            if s in ("sensors", "navigation") and not o.get("table") and r["stages"].get(s):
                from app import reportparts_vectors as vec   # RG7: the vectors drawn - three in a row, 3 x 2
                (vec.sensors if s == "sensors" else vec.navigation)(p, rid, r, L, many=not want)
        if single and not said:
            for line in words:
                p.say("*%s*" % line)
        if not want or want == "table":
            _table(p, r, L, f, heading=not want, recorded=bool(o.get("recorded")), rid=rid)
        for row in r["table"]:                           # what to look at: the stages this part writes
            if want and want != "table" and row["stage"] != want:
                continue
            if siblings and row["stage"] == "navigation" and row["status"] == "doubt" and rid not in siblings["marked"]:
                continue
            first = bool({"answer", "bottomline"} & set(p.doc_parts))      # its first page says the list of what stands out; a report written before is as it was
            if row["status"] in ("error", "limit", "doubt") and not (row.get("listed") and first):      # (the list on its first page says it, once)
                # an observation (spec ★ A2): ⚠, never ✖ - an element off its bound still ranks first
                wv = next((v for _, v in row.get("why") or [] if isinstance(v, dict) and v.get("t0") is not None), None)
                calm = first and row["status"] == "limit"          # the list of what stands out leaves it out: worth knowing, no warning beside "nothing stands out"
                p.hl("info" if calm else "warn", 20 if row["status"] == "error" else 0.4 if calm else 5, ("%s · " % f if len(files) > 1 else "") + W["hl"].format(s=STAGE[L][row["stage"]], e=row["label"], w=row["text"]),
                     t=(float(wv["t0"]), float(wv.get("t1") or wv["t0"])) if wv else None, run=rid)
                p.highlights[-1]["stage"] = row["stage"]         # RP-1: the opening ranks what flew before what describes the model
    if want in ("", "navigation", "table") and siblings:
        p.say("**%s** - %s" % (STAGE[L]["navigation"], siblings["line"]))
    if want in ("", "mission") and sum(1 for r in results if r["stages"].get("mission")) > 1:
        _mission_runs(p, results, L)


SOUND = "\u2063"             # before a stage's answer that says nothing is off: seen by nobody, read by the page's folding


def _answer(p: Part, r: Dict, s: str, many: bool) -> None:
    """GEN 8: a stage opens with its one answer and the small table that proves it (app/stage_cards.py) - the page's own words;
    everything else of the stage follows, closed in a page that folds."""
    from app.departures import beside, stage_head
    from app.reportparts_verdicts import doc_departures
    from app.stage_cards import cards
    d = doc_departures(p, r["runId"])
    key = ("stageCards", r["runId"], p.lang)
    from app.reportparts import _SHARED
    memo = _SHARED.get(id(p.extra))
    memo = {} if memo is None else memo
    if key not in memo:
        memo[key] = cards(p.store, r["runId"], r, d, p.lang)
    card = memo[key].get(s)
    if not card:
        return
    own = stage_head(d, s, p.lang)
    head = own[1] + "." if own else card["ok"]
    if head:
        p.say(("" if own else SOUND) + "**%s**" % head)      # (its section's mark follows this sentence, not its table: reportdoc._fold)
    if own and beside(d, s, p.lang):
        p.say(beside(d, s, p.lang))
    if card["rows"]:
        p.say(table(card["cols"], [["**%s**" % c if x["off"] and not i else c for i, c in enumerate(x["cells"])] for x in card["rows"]]))
    if card["foot"]:
        p.say("*%s*" % card["foot"])
    if (head or card["rows"]) and not many and s in STAGE["en"]:
        p.say("#### %s" % {"en": "Every check of this stage", "he": "כל הבדיקות של השלב הזה"}[p.lang if p.lang == "he" else "en"])


def _stage(p: Part, r: Dict, s: str, o: Dict, L: str, many: bool):
    W = H[L]
    st = r["stages"].get(s)
    if many:
        p.say("### %s%s" % (STAGE[L][s], "" if not st else " - " + STATUS[L][st["status"]]))
    if not st:
        p.say(W["stage_none"].format(r=record_words(ch.RECORD[s], p.lang)))
        return
    els = st["elements"]
    sw = r["statusWords"]
    if not o.get("table"):
        _answer(p, r, s, many)
    if s == "sixdof":
        e = els[0]
        p.say("**%s** - %s: %s" % (e["label"], sw[e["status"]], e["text"]))
        for x in els[1:]:                                # the end of the recording, continued to the ground
            p.say("**%s** - %s: %s" % (x["label"], sw[x["status"]], x["text"]))
        if e.get("events"):
            p.say(table(W["events_head"], [[secs(x["t0"]), secs(x["t1"]), EVENT[L].get(x["what"], x["what"]), x["sig"], _v(x.get("v"))] for x in e["events"][:30]]))
            if not o.get("table"):                       # each signal with an event, around its first one
                by_name = {i.split("/", 1)[1]: i for i in e.get("ids") or []}
                for name in list(dict.fromkeys(x["sig"] for x in e["events"]))[:int(o.get("top", 3))]:
                    sid = by_name.get(name)
                    ev = next(x for x in e["events"] if x["sig"] == name)
                    if sid and ev.get("t0") is not None:
                        lines = [sig_line(sid, name, 0)]
                        if r.get("mode"):
                            lines.append(sig_line(r["mode"], rp.bare(r["mode"].split("/", 1)[1]), 4, state=True))
                        p.plot(W["event_plot"].format(s=name, w=EVENT[L].get(ev["what"], ev["what"])), lines,
                               rng=[ev["t0"] - 15.0, (ev["t1"] or ev["t0"]) + 15.0])
        return
    if s == "model":
        if r["plan"].get("modelFile"):
            p.say(W["model_file"].format(file="`%s`" % os.path.basename(r["plan"]["modelFile"])))
        p.say(table(W["model_head"], [[e["label"], _v(e.get("value")), sw[e["status"]], e["text"]] for e in els]))
        return
    if s == "sensors":
        rows = []
        for e in els:
            if e.get("kind") == "units":                 # GN6: said below, not a sensor
                continue
            n = e.get("numbers") or {}
            rows.append([e["label"], sw[e["status"]], _v(n.get("bias")), _v(n.get("scale")), _v(n.get("noise")), _v(n.get("lag")), _v(n.get("rate")), _v(n.get("longest"))])
        p.say(table(W["sens_head"], rows))
        for e in els:                                    # GN2: each IMU axis against the truth's motion
            ax = (e.get("numbers") or {}).get("axes")
            if ax:
                p.say(table(W["axes_head"], [[a["axis"], sw[a["status"]], _v(a.get("bias")), _v(a.get("scale")), _v(a.get("noise")), _v(a.get("lag"))] for a in ax]))
        p.say("\n".join("- **%s**: %s" % (e["label"], e["text"]) for e in els))
        return
    if s == "mixer":
        head = els[0]
        p.say("**%s**" % head["text"])
        rows = []
        for e in els[1:]:
            if e.get("kind"):
                continue
            n = e.get("numbers") or {}
            big = max((abs(c) for c in (n.get("coef") or {}).values()), default=0.0) or 1.0
            co = ", ".join("%s %s" % (a, _v(c if abs(c) >= 1e-3 * big else 0.0)) for a, c in (n.get("coef") or {}).items())
            rows.append([e["label"], sw[e["status"]], _v(n.get("r2")), "%.1f %%" % (100 * (n.get("saturated") or 0)), co])
        p.say(table(W["mix_head"], rows))
        gn5 = [e for e in els[1:] if e.get("kind")]      # GN5: the round trip, the model, the signs, the saturation
        if gn5:
            p.say("\n".join("- **%s**: %s" % (e["label"], e["text"]) for e in gn5))
            for e in gn5:
                n = e.get("numbers") or {}
                if e["kind"] == "mixmodel" and n.get("pairs"):
                    sg = ", ".join("%s %s" % (AXIS_HE.get(x["axis"], x["axis"]) if p.lang == "he" else x["axis"], "+" if x["sign"] > 0 else "−" if x["sign"] < 0 else "?")
                                   for x in n["signs"])
                    p.say(table(W["map_head"], [[rp.bare(k.split("/", 1)[1]), v] for k, v in n["pairs"].items()]))
                    p.say("%s: %s" % (W["map_signs"], sg))
        return
    if s == "mission":
        _mission(p, r, els, o, L)
        return
    if s == "navigation":
        sols = [e for e in els if not e.get("kind")]
        if any((e.get("numbers") or {}).get("horiz") or (e.get("numbers") or {}).get("vs") for e in sols):
            rows = []
            for e in sols:                               # GN2: every solution against the truth and the others
                n = e.get("numbers") or {}
                h, ht = n.get("horiz") or {}, n.get("height") or {}
                vs = min(n.get("vs") or [], key=lambda x: x["rms"] if x["rms"] is not None else 1e18, default=None)
                rows.append([e["label"], sw[e["status"]], "%s / %s" % (_v(h.get("rms")), _v(h.get("max"))) if h else "—", _v(ht.get("rms")),
                             _v(h.get("drift")), " / ".join(_v(x) for x in n.get("velRms") or []) or "—",
                             " / ".join(_v(x) for x in n.get("attRms") or []) or "—", str(len(n.get("resets") or [])),
                             "%s (%s)" % (vs["other"], _v(vs["rms"])) if vs else "—"])
            p.say(table(W["nav_head"], rows))
        p.say("\n".join("- **%s** - %s: %s" % (e["label"], sw[e["status"]], e["text"]) for e in els))
        for e in els:
            if e.get("kind") == "insalone" and (e.get("numbers") or {}).get("at"):
                ins_alone(p, r, e, o, L)
        return
    # loops: guidance, control, actuators
    rows = []
    for e in els:
        n = e.get("numbers") or {}
        kind = r["kindWords"].get(e.get("kind") or "", e.get("kind") or "")
        rows.append([e["label"], kind, sw[e["status"]], _v(n.get("rms")), _v(n.get("delay")),
                     over_text(n, p.lang), e["text"]])
    if rows:
        p.say(table(W["loop_head"], rows))
    pids = [e for e in els if e.get("kind") == "pid"]
    if pids:                                             # GN4: each controller's own terms
        p.say(table(W["pid_head"], [[e["label"], sw[e["status"]]] + [_v((e["numbers"].get("share") or {}).get(k)) for k in ("p", "i", "d", "ff")]
                                    + ["%.1f %%" % (100 * (e["numbers"].get("atStop") or 0)), str(len(e["numbers"].get("windup") or [])),
                                       "%d / %d" % (sum(1 for x in e["numbers"].get("resets") or [] if x["reset"]), len(e["numbers"].get("resets") or []))]
                                    for e in pids]))
    for e in els:
        if e.get("kind") == "path" and (e.get("numbers") or {}).get("legs"):
            _waypoints(p, e["numbers"], W, sw)
        elif e.get("kind") == "modes" and (e.get("numbers") or {}).get("segments"):
            _modes(p, e["numbers"], W, r["kindWords"])
        elif e.get("kind") == "ctrlmodes" and (e.get("numbers") or {}).get("segments"):
            p.say(table(W["ctrl_head"], [[x["mode"] or "—", secs(x["t0"]), secs(x["t1"]), ctrl_words(x["control"], p.lang)] for x in e["numbers"]["segments"]]))
        elif e.get("kind") == "accel" and (e.get("numbers") or {}).get("segments"):
            n = e["numbers"]
            p.say(W["acc_lead"].format(name=e["element"].replace(" (achieved)", ""), src=W["wp_src"].get(n.get("source") or "", n.get("source") or ""), axis=axis_word(n.get("axis"), p.lang)))
            p.say(table(W["acc_head"], [[x["mode"] or "—", secs(x["t0"]), secs(x["t1"]), _v(x["rms"]), _v(x["mean"]), _v(x["delay"]), _v(x["max"]), _v(x["span"])]
                                        for x in n["segments"]]))
    if o.get("table"):
        return
    bad = sorted([e for e in els if e["status"] in ("error", "limit") and len(e.get("ids") or []) == 2 and e.get("kind") != "sweep"],
                 key=lambda e: -ch.RANK.get(e["status"], 0))[:int(o.get("top", 3))]
    for e in bad:
        sp_, ms = e["ids"]
        lines = [sig_line(ms, rp.bare(ms.split("/", 1)[1]), 0), sig_line(sp_, rp.bare(sp_.split("/", 1)[1]), 1, style="dash")]
        err = _difference(p, ms, sp_)
        if err is not None:                           # RP9: the difference on an axis of its own - it has other values
            lines.append(sig_line(p.series(W["diff"], *err), W["diff"], 3, axis="right", width=1))
        if r.get("mode"):
            lines.append(sig_line(r["mode"], rp.bare(r["mode"].split("/", 1)[1]), 4, state=True))
        p.plot(W["plot"].format(m=e["label"]), lines, caption="%s: %s" % (r["statusWords"][e["status"]], e["text"]))


INS_ALONE = {"en": {"plot": "{name}: the IMU alone against the solution", "h": "horizontal", "d": "vertical (down)", "lim": "the bound",
                     "y": "off the solution (m)"},
             "he": {"plot": "{name}: ה-IMU לבדו מול הפתרון", "h": "אופקי", "d": "אנכי (מטה)", "lim": "הגבול", "y": "מרחק מהפתרון (מ')"}}
INS_ALONE_HEAD = {"en": ["After (s)", "Horizontal (m)", "Vertical (m)"], "he": ["אחרי (ש')", "אופקי (מ')", "אנכי (מ')"]}


def ins_alone(p: Part, r: Dict, e: Dict, o: Dict, L: str):
    """INS1: how far the IMU integrated alone is from the solution after 10 / 30 / 60 / 120 s; its horizontal distance
    against the navigation bound and its vertical drift over time"""
    V = INS_ALONE[L]
    n = e["numbers"]
    p.say(table(INS_ALONE_HEAD[L], [[secs(x["t"]), _v(x["h"]), _v(x["v"])] for x in n["at"]]))
    sr = (r.get("_navSeries") or {}).get(e["element"])
    if o.get("table") or not sr:
        return
    t = np.asarray(sr["t"], dtype=np.float64)
    h = np.hypot(np.asarray(sr["n"], dtype=np.float64), np.asarray(sr["e"], dtype=np.float64))
    d = np.asarray(sr["d"], dtype=np.float64)
    lines = [sig_line(p.series(V["h"], t, h), V["h"], 0)]
    if np.isfinite(d).any():
        lines.append(sig_line(p.series(V["d"], t, d), V["d"], 2))
    lines.append(sig_line(p.series(V["lim"], t[[0, -1]], np.full(2, n["lim"])), V["lim"], 3, style="dot"))
    p.plot(V["plot"].format(name=e["element"].replace(" · IMU alone", "")), lines, caption=e["text"], ylabel=V["y"])


def _modes(p: Part, n: Dict, W: Dict, kinds: Dict):
    """GN3: a table mode segment × loops (in control / not / not recorded) with the chain, then one row per change"""
    segs = n["segments"]
    loops = list(dict.fromkeys(k for sg in segs for k in sg["loops"]))
    mark = {"active": "●", "inactive": "○", "absent": "—"}
    p.say(W["mode_lead"])
    p.say(table(W["mode_head0"] + loops, [[sg["mode"] or "—", secs(sg["t0"]), secs(sg["t1"]), " → ".join(kinds.get(k, k) for k in sg["chain"])]
                                          + [mark[sg["loops"].get(lp, "absent")] for lp in loops] for sg in segs]))
    if n.get("changes"):
        def cell(x: Dict) -> str:
            st = W["never"] if x.get("settle") is None and "settle" in x else _v(x.get("settle"))
            return "%s (%s; %s; %s)" % (x["loop"], _v(x.get("jump")), st, W["yes_"] if x.get("inside") else W["no_"])
        p.say(W["chg_lead"])
        p.say(table(W["chg_head"], [[secs(c["t"]), "%s → %s" % (c["from"] or "—", c["to"] or "—"), ", ".join(kinds.get(k, k) for k in c["entered"]) or "—",
                                     ", ".join(kinds.get(k, k) for k in c["left"]) or "—", "; ".join(cell(x) for x in c["loops"] if x.get("jump")) or "—"]
                                    for c in n["changes"]]))


def _waypoints(p: Part, n: Dict, W: Dict, sw: Dict):
    """GN1: one row per waypoint - planned, reached or skipped, how near, when, the altitude at it against the planned,
    the leg's cross-track, a circle flown on it; then the non-navigation commands and the edits made in flight"""
    legs = n["legs"]
    p.say(W["wp_lead"].format(n=len(legs), shape=W["wp_list"] if n.get("shape") == "list" else W["wp_held"],
                              src=W["wp_src"].get(n.get("source") or "", ""), track=n.get("track") or "",
                              frame=W["wp_frame"].get(n.get("frame") or "", "")))
    rows = []
    for lg in legs:
        plan = "%.6f, %.6f%s" % (lg["lat"], lg["lon"], "" if lg.get("altPlan") is None else ", %s" % _v(lg["altPlan"]))
        got = W["wp_yes"] if lg["reached"] else W["wp_ahead"] if lg.get("unfinished") else (W["wp_no"] if n.get("shape") == "list" else W["wp_miss"])
        alt = "—" if lg.get("alt") is None else _v(lg["alt"]) + ("" if lg.get("altErr") is None else " (%+.1f)" % lg["altErr"])
        xt = "—" if lg.get("xtrack") is None else "%s / %s" % (_v(lg["xtrack"]), _v(lg.get("xtrackRms")))
        orb = lg.get("orbit")
        circ = "—" if not orb else "%s; %s" % (_v(orb["radius"]), _v(orb["rms"]))
        rows.append([str(lg["k"]), plan, "%s %s" % (sw[lg["status"]].split(" ")[0], got), _v(lg.get("pass")), secs(lg["tPass"]) if lg.get("tPass") is not None else "—", alt, xt, circ])
    p.say(table(W["wp_head"], rows))
    if n.get("other"):
        p.say(W["wp_other"].format(items=", ".join(W["wp_cmd"].format(c=_v(x.get("cmd")), t=secs(x["t"])) for x in n["other"][:30])))
    if n.get("edits"):
        p.say(W["wp_edits"].format(items=", ".join(W["wp_edit"].format(k=x["seq"], t=secs(x["t"])) for x in n["edits"][:30])))


def _by_the_list(p: Part, rid: str, items: List[Dict], L: str) -> Tuple[List[Dict], int]:
    """(the table's elements as the ONE list of departures has them, how many departures it has): an element it names is off, with the list's
    own size and times - its own check measures the same event by another rule, and one event had three sizes. What another element
    says of the same moment (three solutions apart, one of them named) is left out."""
    from app.departures import text_of
    from app.reportparts_verdicts import doc_departures
    dep = [x for q in doc_departures(p, rid)["items"] for x in [q, *q["with"]]]
    bare = lambda s: re.sub(r"[\u2066-\u2069]", "", str(s or ""))                                  # noqa: E731
    out = []
    for x in items:
        ids = {i.split("/", 1)[-1] for i in x.get("ids") or []}
        q = next((q for q in dep if set(q["signals"][-1:]) & ids or bare(x["label"]) and bare(x["label"]) in (bare(q.get("object")), *map(bare, q["signals"]))), None)
        if q is None and x["status"] in ("error", "limit", "doubt") and any(d["stage"] == x["stage"] and d["stage"] == "navigation" and not d["signals"] for d in dep):
            continue                                     # the solutions apart: the one that left is a row already
        out.append({**x, "status": "error", "text": text_of({**q, "with": []}, L, bold=False).rstrip(".")} if q and x["status"] != "none" else x)
    return out, len(dep)


def _table(p: Part, r: Dict, L: str, f: str, heading: bool, recorded: bool = False, rid: str = ""):
    """`recorded` (the automatic report): only what this recording lets the app judge - a copter is not asked for a
    6-DOF, a model or a mixer (spec ★ A4); what is left out is named in one line. An IMU said sound only by a
    navigation check that did not run is partly checked, never sound."""
    W = H[L]
    if heading:
        p.say("### %s" % W["table"])
    nav = any(x["stage"] == "navigation" and x["status"] != "none" for x in r["table"])
    items = []
    for x in r["table"]:
        if recorded and any(k == "cut" for k, _ in x.get("why") or []):
            continue                                     # a prediction, nothing the recording did: the stage's own part has it
        if x["status"] == "ok" and not nav and any(k == "imu_ok" for k, _ in x.get("why") or []):
            x = {**x, "status": "partial", "text": W["imu_partial"].format(text=x["text"])}
        items.append(x)
    items, listed = _by_the_list(p, rid, items, L) if recorded and rid else (items, 0)
    # RP-1: at a glance (`recorded`) the table is what is off, limited or only partly checked; the sound elements are
    # named in one line under it (their reasons are the stages' own sections, in the End to end report)
    shown = [x for x in items if not (recorded and x["status"] in ("none", "ok"))]
    rows = [[STAGE[L][x["stage"]], x["label"] or "—", STATUS[L].get(x["status"], r["statusWords"].get(x["status"], x["status"])), x["text"]]
            for x in shown]
    if rows:
        p.say(table(W["head"], rows))
    sound = [STAGE[L][x["stage"]] + (" · " + x["label"] if x["label"] else "") for x in items if recorded and x["status"] == "ok"]
    if sound:
        p.say(W["sound"].format(n=len(sound), list=", ".join(sound)))
    # A4: a stage this recording has nothing of (a copter's 6-DOF, model, mixer) is not named at all; an element of a
    # stage that is there but could not be judged (a servo with no feedback) is
    there = {x["stage"] for x in items if x["status"] != "none"}
    left = list(dict.fromkeys(STAGE[L][x["stage"]] + (" · " + x["label"] if x["label"] else "")
                              for x in items if recorded and x["status"] == "none" and x["stage"] in there))
    if left:
        p.say(W["unasked"].format(list=", ".join(left)))
    if listed:                                           # what is off is counted once, by the list the report opens with
        return
    bad = [x for x in r["table"] if x["status"] == "error"]
    lim = [x for x in r["table"] if x["status"] == "limit"]
    dbt = [x for x in r["table"] if x["status"] == "doubt"]
    if not (bad or lim or dbt):
        p.say(W["verdict_ok"])
    else:
        where = ", ".join(dict.fromkeys(STAGE[L][x["stage"]] for x in bad + dbt + lim))
        said = ", ".join((W[k][0] if len(x) == 1 else W[k][1].format(n=len(x))) for k, x in (("v_err", bad), ("v_lim", lim), ("v_dbt", dbt)))
        p.say(W["verdict"].format(list=said, where=where))


# ------------------------------------------------------------------------------------------------ the mission (IN1)

M: Dict[str, Dict[str, Any]] = {
    "en": {"placed": "Judged against the 3D models placed on the map as structures to keep away from, with the distance to keep: {list}.",
           "site": "Judged against `{file}`: {b} bodies, {n} points to inspect; the sensor sees {range} m within {fov}°{inc}; to keep {clr} m from every body; {cov} % of the points required.",
           "inc": ", a surface from at most {v}° off its front", "photos": " A point counts when a photograph was taken while it was in view (the shutter is recorded).",
           "site_err": "*The site file could not be read - {e}. The mission is not judged.*",
           "head": ["Point", "Inspected", "First at (s)", "Nearest while seen (m)", "For (s)", "The vehicle believes", "Why not"],
           "yes": "✔", "no": "✖", "bel_yes": "seen", "bel_no": "not seen",
           "why": {"far": "never inside the sensor's range (nearest {d} m at {t} s)", "aim": "in range, never inside the field of view", "side": "seen only from the side or from behind its surface",
                   "hidden": "a body stood in between", "noPhoto": "in view, no photograph taken then"},
           "seen_all": "Every point was inspected; the table lists the {n} seen from the farthest.", "bodies": ["Body", "Nearest (m)", "At (s)", "Status"],
           "cov_plot": "Points inspected over time", "cov_y": "inspected [%]", "cov_nav": "believed [%]", "cov_need": "required [%]",
           "clr_plot": "Distance to the nearest body", "clr_y": "truth [m]", "clr_track": "{o} [m]", "clr_nav": "by the navigation [m]", "clr_keep": "to keep [m]",
           "map": "The path around the structure", "map3d": "The structure and the path in 3D", "runs": "The mission over {n} recordings",
           "runs_head": ["Recording", "Inspected", "Believed", "Nearest (m)", "Body", "Status"],
           "runs_cov": "**The coverage required ({lim} %) was reached in {k} of {n} recordings** - {p} %, 95 % interval {lo}–{hi} %.",
           "runs_hit": "**A collision in {k} of {n} recordings** - {p} %, 95 % interval {lo}–{hi} %; nearer than the distance to keep in {m}.",
           "runs_assumed": "The coverage of {k} of {n} recordings is an upper bound (≤): no attitude was recorded and the camera was assumed to look at each point. No share is given of it.",
           "runs_hit_none": "**The distance from the structures was not checked in any of the {n} recordings** ({why}) - nothing is known here about collisions.",
           "runs_hit_some": "{k} of {n} recordings were not checked for the distance from the structures and are not counted ({why}).", "runs_noclr": "no structure with a body in the site file",
           "runs_note": "The interval is Wilson's, for a share seen in few runs: with {n} recordings the probability is known no better than that. To narrow it, run more.",
           "runs_points": "Points most often missed: {list}.", "times": "{name} ({k}×)"},
    "he": {"placed": "נשפט מול מודלים תלת־ממדיים שהוצבו על המפה כמבנים שצריך לשמור מהם מרחק, עם המרחק לשמור: {list}.",
           "site": "נשפט מול `{file}`: {b} גופים, {n} נקודות לבדיקה; החיישן רואה {range} מ' בתוך {fov}°{inc}; לשמור {clr} מ' מכל גוף; נדרשים {cov} % מהנקודות.",
           "inc": ", משטח מזווית של עד {v}° מחזיתו", "photos": " נקודה נספרת כשצולמה תמונה בזמן שהייתה בשדה הראייה (הצמצם מוקלט).",
           "site_err": "*קובץ האתר לא נקרא - {e}. המשימה לא נשפטה.*",
           "head": ["נקודה", "נבדקה", "לראשונה ב- (ש')", "הקרוב ביותר בזמן שנראתה (מ')", "למשך (ש')", "הכלי מאמין", "למה לא"],
           "yes": "✔", "no": "✖", "bel_yes": "נראתה", "bel_no": "לא נראתה",
           "why": {"far": "מעולם לא בטווח החיישן (הקרוב ביותר {d} מ' ב-{t} ש')", "aim": "בטווח, מעולם לא בשדה הראייה", "side": "נראתה רק מהצד או מאחורי המשטח",
                   "hidden": "גוף עמד באמצע", "noPhoto": "בשדה הראייה, לא צולמה אז תמונה"},
           "seen_all": "כל הנקודות נבדקו; בטבלה {n} הנקודות שנראו מהמרחק הגדול ביותר.", "bodies": ["גוף", "הקרוב ביותר (מ')", "ב- (ש')", "מצב"],
           "cov_plot": "נקודות שנבדקו לאורך הזמן", "cov_y": "נבדקו [%]", "cov_nav": "לפי אמונת הכלי [%]", "cov_need": "נדרש [%]",
           "clr_plot": "המרחק לגוף הקרוב ביותר", "clr_y": "אמת [מ']", "clr_track": "{o} [מ']", "clr_nav": "לפי הניווט [מ']", "clr_keep": "לשמור [מ']",
           "map": "המסלול סביב המבנה", "map3d": "המבנה והמסלול בתלת-ממד", "runs": "המשימה על פני {n} הקלטות",
           "runs_head": ["הקלטה", "נבדקו", "לפי אמונת הכלי", "הקרוב ביותר (מ')", "גוף", "מצב"],
           "runs_cov": "**הכיסוי הנדרש ({lim} %) הושג ב-{k} מתוך {n} הקלטות** - {p} %, רווח סמך 95 %: {lo}–{hi} %.",
           "runs_hit": "**התנגשות ב-{k} מתוך {n} הקלטות** - {p} %, רווח סמך 95 %: {lo}–{hi} %; קרוב מהמרחק שיש לשמור ב-{m}.",
           "runs_assumed": "הכיסוי של {k} מתוך {n} הקלטות הוא חסם עליון (≤): לא הוקלט כיוון, והונח שהמצלמה מביטה בכל נקודה. לא ניתן לו שיעור.",
           "runs_hit_none": "**המרחק מהמבנים לא נבדק באף אחת מ-{n} ההקלטות** ({why}) - לא ידוע כאן דבר על התנגשויות.",
           "runs_hit_some": "ב-{k} מתוך {n} הקלטות המרחק מהמבנים לא נבדק, והן לא נספרות ({why}).", "runs_noclr": "אין בקובץ האתר מבנה עם גוף",
           "runs_note": "הרווח הוא של וילסון, לשיעור שנצפה במעט ריצות: עם {n} הקלטות ההסתברות אינה ידועה טוב מזה. כדי לצמצם אותו - להריץ עוד.",
           "runs_points": "הנקודות שהוחמצו הכי הרבה: {list}.", "times": "{name} ({k} פעמים)"}}


def _mission(p: Part, r: Dict, els: List[Dict], o: Dict, L: str):
    W = M[L]
    sw = r["statusWords"]
    site = r.get("site") or {}
    if site.get("error"):
        p.say(W["site_err"].format(e=site["error"]))
        return
    S, lim = site.get("sensor") or {}, site.get("limits") or {}
    cov = next((e for e in els if e.get("kind") == "coverage"), None)
    clr = next((e for e in els if e.get("kind") == "clearance"), None)
    n_pts = sum(1 for q in site.get("places") or [] if q["kind"] == "point" and not q.get("model"))
    def g(x: Any) -> str:
        return "%g" % x if isinstance(x, (int, float)) else "—"
    if site.get("placed"):
        p.say(W["placed"].format(list=", ".join("%s (%s %s)" % (m["name"], g(m.get("clearance") or lim.get("clearance")), "m" if L == "en" else "מ'") for m in site["placed"])))
    text = "" if not site.get("file") else W["site"].format(file=os.path.basename(site.get("file") or ""), b=sum(1 for q in site.get("places") or [] if q["kind"] == "area" or q.get("model")), n=n_pts,
                            range=g(S.get("range")), fov=g(S.get("fov")), clr=g(lim.get("clearance")), cov=g(lim.get("coverage")),
                            inc=W["inc"].format(v=g(S.get("incidence"))) if S.get("incidence", 90) < 90 else "")
    if cov and (cov.get("numbers") or {}).get("photos"):
        text += W["photos"]
    if text:
        p.say(text)
    p.say("\n".join("- **%s** - %s: %s" % (e["label"], sw[e["status"]], e["text"]) for e in els))
    series = r.get("_mission") or {}
    pts = (cov.get("numbers") or {}).get("points") or [] if cov else []
    if pts:
        believed = any(q.get("believed") is not None for q in pts)
        missed = [q for q in pts if not q["seen"]]
        show = missed + sorted([q for q in pts if q["seen"]], key=lambda q: -(q.get("range") or 0))[:max(0, int(o.get("top", 12)) - len(missed))]
        if not missed:
            p.say(W["seen_all"].format(n=len(show)))
        rows = []
        for q in show:
            why = "" if q["seen"] else W["why"].get(q.get("why") or "", "").format(d=_v(q.get("nearest")), t=secs(q.get("tNearest")))
            row = [q["name"], W["yes"] if q["seen"] else W["no"], secs(q.get("t")) if q["seen"] else "—", _v(q.get("range")) if q["seen"] else "—",
                   secs(q.get("dur")) if q["seen"] else "—"]
            if believed:
                row.append(W["bel_yes"] if q.get("believed") else W["bel_no"])
            rows.append(row + [why])
        head = [h for k, h in enumerate(W["head"]) if believed or k != 5]
        p.say(table(head, rows))
    if clr and len((clr.get("numbers") or {}).get("bodies") or []) > 1:
        n = clr["numbers"]

        def status(b: Dict[str, Any]) -> str:
            return sw["error" if b["d"] < n["collision"] else "limit" if b["d"] < b.get("lim", n["limit"]) else "ok"]
        p.say(table(W["bodies"], [[b["name"], _v(b["d"]), secs(b["t"]), status(b)] for b in sorted(n["bodies"], key=lambda b: b["d"])]))
    if o.get("table"):
        return
    by_truth = bool((cov or clr or {}).get("numbers", {}).get("byTruth", bool(r["plan"].get("truth"))))
    track = (cov.get("numbers") or {}).get("track") if cov else (r["plan"].get("truth") or "")
    if "tCoverage" in series:
        t = series["tCoverage"]
        lines = [sig_line(p.series(W["cov_y"], t, series["yCoverage"]), W["cov_y"], 0)]
        if "tCoverageNav" in series:
            lines.append(sig_line(p.series(W["cov_nav"], series["tCoverageNav"], series["yCoverageNav"]), W["cov_nav"], 1, style="dash"))
        lines.append(sig_line(p.series(W["cov_need"], t[[0, -1]], np.full(2, float(lim.get("coverage") or 0))), W["cov_need"], 3, style="dot"))
        p.plot(W["cov_plot"], lines, caption=cov["text"] if cov else "")
    if "tClear" in series:
        t = series["tClear"]
        keep_ = float(((clr or {}).get("numbers") or {}).get("limit") or lim.get("clearance") or 3.0)      # the body's own distance to keep
        name = W["clr_y"] if by_truth else W["clr_track"].format(o=track)
        near = np.minimum(series["yClear"], 5.0 * keep_)       # far away is not the story: the plot is of the approach
        lines = [sig_line(p.series(name, t, near), name, 0)]
        if "tClearNav" in series:
            lines.append(sig_line(p.series(W["clr_nav"], series["tClearNav"], np.minimum(series["yClearNav"], 5.0 * keep_)), W["clr_nav"], 1, style="dash"))
        lines.append(sig_line(p.series(W["clr_keep"], t[[0, -1]], np.full(2, keep_)), W["clr_keep"], 3, style="dot"))
        p.plot(W["clr_plot"], lines, caption=clr["text"] if clr else "")
    # the path on a map with the bodies and the points (the points not seen in red)
    ids = (cov or clr or {}).get("ids") or []
    place = lambda key, name: [p.series("%s %s" % (name, k), *v) for k, v in zip(("lat", "lon", "alt"), series[key])]      # noqa: E731 - INS-L2: a local track's
    if "track" in series:
        ids = place("track", str(track or "track"))
    if len(ids) >= 2:
        seen = {q["name"]: q["seen"] for q in pts}
        # the points not seen in red with their names; the seen ones unnamed (32 names on one bridge hide it)
        all_ = (site.get("places") or []) + (st_.places(st_.with_models(None, site["placed"]), "placed") if site.get("placed") else [])
        places = [({**q, "color": "#d55e00"} if seen.get(q["name"]) is False else {**q, "name": " "}) if q["kind"] == "point" and not q.get("model") else q
                  for q in ({**x, "hidden": False} for x in all_)]
        from app.sites import vehicle_drawn
        drawn = vehicle_drawn(p.store, r["runId"], ids[0])                                  # the 3D scene's model
        if drawn["kind"] == "aircraft" and not any(o["run"] == r["runId"] for o in getattr(p.store, "drawn", None) or []) and (r["plan"].get("mixer") or {}).get("inputs", {}).get("thrust"):
            drawn["kind"] = "drone"
        objs = [{"name": track or "track", "color": "#0072b2", **drawn, "lat": ids[0], "lon": ids[1], "alt": ids[2] if len(ids) > 2 else None, "track": None}]
        bel = next((e for e in els if e.get("kind") == "belief"), None)
        if bel and len(bel.get("ids") or []) >= 2:
            b = place("trackNav", str(bel["label"])) if "trackNav" in series else bel["ids"]
            objs.append({"name": bel["label"], "color": "#e69f00", **drawn, "lat": b[0], "lon": b[1], "alt": b[2] if len(b) > 2 else None, "track": None})
        bodies = [q for q in places if q["kind"] == "area"]
        # IN9: in 3D (a picture in a PDF; in the page a scene to turn, with a time slider) - the structure as its 3D model
        # when the site has one, else as its bodies
        solid = [q for q in places if q.get("model")] or bodies
        p.map(W["map3d"], objs, places=solid + [q for q in places if q["kind"] == "point" and not q.get("model")], min_span=40.0)


def _mission_runs(p: Part, results: List[Dict], L: str):
    """Several recordings judged by a site: one row each, then how often the mission succeeded - the share and its 95 %
    interval (a Monte-Carlo's answer is a probability known only as well as the number of runs allows)."""
    W = M[L]
    rows: List[List[str]] = []
    covs: List[bool] = []
    missed: Dict[str, int] = {}
    hits, nears, checked, assumed, lim = 0, 0, 0, 0, None
    unchecked: Dict[str, int] = {}
    for r in results:
        els = (r["stages"].get("mission") or {}).get("elements") or []
        cov = next((e for e in els if e.get("kind") == "coverage"), None)
        clr = next((e for e in els if e.get("kind") == "clearance"), None)
        bel = next((e for e in els if e.get("kind") == "belief"), None)
        if not (cov or clr):
            continue
        cn, kn = (cov or {}).get("numbers") or {}, (clr or {}).get("numbers") or {}
        if cov and cn.get("assumed"):                     # an upper bound: no share is made of it
            assumed += 1
        elif cov and cov["status"] != "none":
            covs.append(cov["status"] == "ok")
        if cov and cov["status"] != "none":
            lim = cn.get("limit")
            for q in cn.get("points") or []:
                if not q["seen"]:
                    missed[q["name"]] = missed.get(q["name"], 0) + 1
        # INS-L1: a recording counts only when its distance was measured - "0 of 24" of what nobody checked is a false calm
        if clr and clr["status"] != "none" and kn.get("d") is not None:
            checked += 1
        else:
            said = next((e.get("text") for e in (clr, cov) if e and e["status"] == "none" and e.get("text")), None) or W["runs_noclr"]
            unchecked[str(said)] = unchecked.get(str(said), 0) + 1
        hits += 1 if clr and clr["status"] == "error" else 0
        nears += 1 if clr and clr["status"] == "limit" else 0
        st = ch.worst([e["status"] for e in els])
        rows.append([r["file"], ("≤ " if cn.get("assumed") else "") + "%d / %d (%.0f %%)" % (cn["seen"], cn["of"], cn["coverage"]) if cn else "—",
                     "%.0f %%" % bel["numbers"]["believed"] if bel else "—", _v(kn.get("d")), kn.get("body") or "—", r["statusWords"][st]])
    if len(rows) < 2:
        return
    p.say("### %s" % W["runs"].format(n=len(rows)))
    p.say(table(W["runs_head"], rows))

    def share(k: int, n: int) -> Dict[str, str]:
        lo, hi = st_.wilson(k, n)
        return {"k": str(k), "n": str(n), "p": "%.0f" % (100.0 * k / n), "lo": "%.0f" % (100 * lo), "hi": "%.0f" % (100 * hi)}
    if covs:
        p.say(W["runs_cov"].format(lim="%g" % (lim or 0), **share(sum(covs), len(covs))))
        if sum(covs) < len(covs):
            p.hl("warn", 8, W["runs_cov"].format(lim="%g" % (lim or 0), **share(sum(covs), len(covs))).replace("**", ""))
    if assumed:
        p.say(W["runs_assumed"].format(k=assumed, n=len(rows)))
    why = "; ".join(sorted(unchecked, key=lambda k: -unchecked[k])[:3])
    if checked:
        p.say(W["runs_hit"].format(m=nears, **share(hits, checked)) + (" " + W["runs_hit_some"].format(k=len(rows) - checked, n=len(rows), why=why) if unchecked else ""))
        if hits:
            p.hl("fail", 25, W["runs_hit"].format(m=nears, **share(hits, checked)).replace("**", ""))
    else:
        p.say(W["runs_hit_none"].format(n=len(rows), why=why))
        p.hl("warn", 12, W["runs_hit_none"].format(n=len(rows), why=why).replace("**", ""))
    if missed:
        top = sorted(missed.items(), key=lambda kv: (-kv[1], kv[0]))[:8]
        p.say(W["runs_points"].format(list=", ".join(W["times"].format(name=k, k=v) for k, v in top)))
    if covs or checked:                                  # the note is of an interval: none was written when nothing was judged
        p.say("*%s*" % W["runs_note"].format(n=max(len(covs), checked)))


# ------------------------------------------------------------------------------------------------ the model against reality (IN4)

F: Dict[str, Dict[str, Any]] = {
    "en": {"one": "*The model against reality needs two recordings open: the simulation first, then the test of the same mission.*",
           "intro": "**{a}** is taken as the model (the first recording) and **{b}** as reality. Each element both have is measured on its own in each, on every sample; "
                    "a measure counts as different beyond {tol} % (the level a thrust works at beyond 10 %, the mission's own outcome at any difference that is more than rounding; a bias only beyond the sensor's noise). {n} of {of} measures agree.",
           "head": ["Stage", "Element", "Measure", "Model", "Reality", "Difference", "What to check in the model"],
           "agree": "**The model agrees with reality in every measure both recordings have.**", "only": "Only in one of the two (not compared): {list}.",
           "top": "The largest differences first; {n} more agree and are not listed.",
           "measure": {"delay": "delay (s)", "rms": "error RMS", "overshoot": "overshoot (%)", "rate": "fastest rate (/s)", "noise": "noise", "bias": "bias",
                       "navRms": "error vs the truth, RMS (m)", "navMax": "error vs the truth, largest (m)", "saturated": "time saturated (%)",
                       "level": "typical level", "coverage": "points inspected (%)", "clearance": "nearest to a body (m)", "gap": "longest gap (s)"},
           "hint": {"delay+": "the vehicle answers later than the model: a time constant or a transport delay (actuator, motor, the estimator's filter, the link) is too small in the model",
                    "delay-": "the vehicle answers sooner than the model: a time constant in the model is too large",
                    "rms+": "follows its command less closely in reality: a slower response than modelled (a lag, a rate limit), or a disturbance the model lacks (wind, vibration)",
                    "rms-": "follows its command more closely in reality than in the model: the model's lag, disturbance or noise is too strong",
                    "overshoot+": "less damping in reality: inertia, the damping terms, or a delay missing in the model's loop",
                    "overshoot-": "more damping in reality than in the model",
                    "rate+": "the actuator moves faster than its model's rate limit", "rate-": "the actuator is slower than its model: lower the model's rate limit",
                    "noise+": "the sensor is noisier than its model: raise the model's noise to this level", "noise-": "the sensor's model is noisier than the sensor",
                    "bias+": "a bias the model does not have: calibration, installation, or a local disturbance (steel near a magnetometer, pressure under a structure)",
                    "bias-": "the model carries a bias the sensor does not show",
                    "navRms+": "the navigation is worse in reality: the model's IMU errors or its GPS outages (where, how long) are too mild",
                    "navRms-": "the navigation is better in reality than modelled", "navMax+": "the largest navigation error is larger in reality: the model of what happens with no GPS",
                    "navMax-": "the largest navigation error is smaller in reality than modelled",
                    "saturated+": "at its stop more of the time in reality: less margin than modelled (thrust, a heavier vehicle, a stronger disturbance)",
                    "saturated-": "at its stop less of the time than the model says",
                    "level+": "works at a higher level in reality: for a thrust - the mass, the thrust curve or the battery's sag in the model",
                    "level-": "works at a lower level in reality: for a thrust - the mass or the thrust curve in the model",
                    "coverage-": "the mission did worse than the simulation said: start from the navigation and sensor rows above", "coverage+": "the mission did better than the simulation said",
                    "clearance-": "nearer to the structure than the simulation said: the uncertainty in the model is too small for planning", "clearance+": "farther from the structure than the simulation said",
                    "gap+": "longer gaps in reality: the model of the sensor's outages", "gap-": "shorter gaps in reality than modelled"}},
    "he": {"one": "*המודל מול המציאות דורש שתי הקלטות פתוחות: קודם הסימולציה, אחריה הניסוי של אותה משימה.*",
           "intro": "**{a}** נלקחת כמודל (ההקלטה הראשונה) ו-**{b}** כמציאות. כל רכיב שיש בשתיהן נמדד לבדו בכל אחת, על כל דגימה; "
                    "מדד נחשב שונה מעבר ל-{tol} % (הרמה שבה הדחף עובד מעבר ל-10 %, תוצאת המשימה עצמה בכל הפרש שאינו עיגול; הטיה רק מעבר לרעש החיישן). {n} מתוך {of} מדדים תואמים.",
           "head": ["שלב", "רכיב", "מדד", "מודל", "מציאות", "הפרש", "מה לבדוק במודל"],
           "agree": "**המודל תואם את המציאות בכל מדד שיש בשתי ההקלטות.**", "only": "רק באחת מהשתיים (לא הושוו): {list}.",
           "top": "ההבדלים הגדולים תחילה; עוד {n} מדדים תואמים ואינם ברשימה.",
           "measure": {"delay": "השהיה (ש')", "rms": "RMS השגיאה", "overshoot": "חריגה (%)", "rate": "הקצב המהיר ביותר (/ש')", "noise": "רעש", "bias": "הטיה",
                       "navRms": "שגיאה מול האמת, RMS (מ')", "navMax": "שגיאה מול האמת, הגדולה (מ')", "saturated": "זמן ברוויה (%)",
                       "level": "רמה אופיינית", "coverage": "נקודות שנבדקו (%)", "clearance": "הקרוב ביותר לגוף (מ')", "gap": "הפער הארוך (ש')"},
           "hint": {"delay+": "הכלי מגיב מאוחר מהמודל: קבוע זמן או השהיית תמסורת (מפעיל, מנוע, מסנן המשערך, הקישור) קטן מדי במודל",
                    "delay-": "הכלי מגיב מהר מהמודל: קבוע זמן במודל גדול מדי",
                    "rms+": "עוקב אחרי הפקודה פחות טוב במציאות: תגובה איטית מהמודל (השהיה, גבול קצב), או הפרעה שחסרה במודל (רוח, רעידות)",
                    "rms-": "עוקב אחרי הפקודה טוב יותר במציאות מבמודל: ההשהיה, ההפרעה או הרעש במודל חזקים מדי",
                    "overshoot+": "פחות ריסון במציאות: האינרציה, איברי הריסון, או השהיה שחסרה בחוג במודל",
                    "overshoot-": "יותר ריסון במציאות מבמודל",
                    "rate+": "המפעיל נע מהר מגבול הקצב שבמודל", "rate-": "המפעיל איטי מהמודל שלו: להוריד את גבול הקצב במודל",
                    "noise+": "החיישן רועש מהמודל שלו: להעלות את הרעש במודל לרמה הזו", "noise-": "מודל החיישן רועש מהחיישן",
                    "bias+": "הטיה שאין במודל: כיול, התקנה, או הפרעה מקומית (פלדה ליד מגנטומטר, לחץ מתחת למבנה)",
                    "bias-": "במודל יש הטיה שהחיישן אינו מראה",
                    "navRms+": "הניווט גרוע יותר במציאות: שגיאות ה-IMU במודל או הפסקות ה-GPS שלו (איפה, כמה זמן) מתונות מדי",
                    "navRms-": "הניווט טוב יותר במציאות מבמודל", "navMax+": "שגיאת הניווט הגדולה ביותר גדולה יותר במציאות: המודל של מה שקורה בלי GPS",
                    "navMax-": "שגיאת הניווט הגדולה ביותר קטנה יותר במציאות מבמודל",
                    "saturated+": "בקצה יותר זמן במציאות: פחות שוליים מהמודל (דחף, כלי כבד יותר, הפרעה חזקה יותר)",
                    "saturated-": "בקצה פחות זמן מכפי שהמודל אומר",
                    "level+": "עובד ברמה גבוהה יותר במציאות: בדחף - המסה, עקומת הדחף או צניחת המתח של הסוללה במודל",
                    "level-": "עובד ברמה נמוכה יותר במציאות: בדחף - המסה או עקומת הדחף במודל",
                    "coverage-": "המשימה הצליחה פחות מכפי שהסימולציה אמרה: להתחיל משורות הניווט והחיישנים שלמעלה", "coverage+": "המשימה הצליחה יותר מכפי שהסימולציה אמרה",
                    "clearance-": "קרוב יותר למבנה מכפי שהסימולציה אמרה: אי-הוודאות במודל קטנה מדי לתכנון", "clearance+": "רחוק יותר מהמבנה מכפי שהסימולציה אמרה",
                    "gap+": "פערים ארוכים יותר במציאות: המודל של הפסקות החיישן", "gap-": "פערים קצרים יותר במציאות מבמודל"}}}
FIDELITY_TOL = 30.0
# measures judged more closely: the level a thrust works at (mass, the thrust curve), and the mission's own outcome
_TOL = {"level": 10.0, "coverage": 0.0, "clearance": 15.0}
# the smallest difference that is a difference, per measure (below it two values are the same thing)
_FLOOR = {"delay": 0.15, "rms": 0.0, "overshoot": 10.0, "rate": 0.0, "noise": 0.0, "bias": 0.0, "navRms": 0.5, "navMax": 1.0, "saturated": 2.0,
          "level": 0.0, "coverage": 3.0, "clearance": 0.5, "gap": 0.5}


def _measures(store, r: Dict) -> Dict[Tuple[str, str], Dict[str, float]]:
    """what one recording's chain measured, by (stage, element without its object's prefix): the numbers that say how the
    thing behaves, not whether it passed"""
    out: Dict[Tuple[str, str], Dict[str, float]] = {}

    def put(stage: str, el: str, **kv):
        vals = {k: float(v) for k, v in kv.items() if isinstance(v, (int, float)) and math.isfinite(float(v))}
        if vals:
            out.setdefault((stage, el), {}).update(vals)
    for stage, stg in r["stages"].items():
        for e in stg["elements"]:
            n = e.get("numbers") or {}
            name = e["element"]
            if stage in ("guidance", "control", "actuators") and e.get("kind") not in ("path", "target", "speedweight"):
                put(stage, name, delay=n.get("delay"), rms=n.get("rms"), overshoot=n.get("overshoot"),
                    rate=(n.get("ratelimit") or {}).get("rate") if isinstance(n.get("ratelimit"), dict) else None,
                    saturated=100 * n["saturated"] if isinstance(n.get("saturated"), (int, float)) else None)
            elif stage == "sensors":
                if e.get("sensor") == "gps":
                    put(stage, name, navRms=n.get("rms"), gap=n.get("longest"))
                else:
                    put(stage, name, noise=n.get("noise"), bias=n.get("bias"), delay=n.get("lag"), gap=n.get("longest"))
            elif stage == "navigation" and e.get("kind") != "end":
                put(stage, "navigation", navRms=n.get("rms"), navMax=n.get("max"))
            elif stage == "mixer" and name != "type" and not e.get("kind"):
                put(stage, name, saturated=100 * n["saturated"] if isinstance(n.get("saturated"), (int, float)) else None)
            elif stage == "mission":
                if e.get("kind") == "coverage":
                    put(stage, "coverage", coverage=n.get("coverage"))
                elif e.get("kind") == "clearance":
                    put(stage, "clearance", clearance=n.get("d"))
    for ax, sid in ((r["plan"].get("mixer") or {}).get("inputs") or {}).items():           # the level each mixer input works at
        if ax == "thrust":
            y = np.asarray(store.signal(sid)[1], dtype=np.float64)
            if np.isfinite(y).any():
                put("mixer", rp.bare(sid.split("/", 1)[1]), level=float(np.nanmedian(y)))
    return out


def _change(a: float, b: float) -> str:
    """how far reality is from the model: a percentage, or "×N" when it is several times larger or smaller"""
    lo, hi = sorted((abs(a), abs(b)))
    if a * b > 0 and hi / lo >= 3:
        return "×%.0f" % (hi / lo) if abs(b) > abs(a) else "÷%.0f" % (hi / lo)
    if abs(a) < 1e-9 or a * b < 0:
        return "%+.2g" % (b - a)
    return "%+.0f %%" % (100.0 * (b - a) / abs(a))


def _fidelity(p: Part, files: List[str], L: str):
    """[[chain fidelity]]: the first recording (the model's simulation) against each other one (reality) - every measure
    the chain takes of an element both have, side by side, the different ones first with what in the model to look at."""
    W = F[L]
    if len(files) < 2:
        p.say(W["one"])
        return
    a = doc_chain(p, files[0], L)
    ma = _measures(p.store, a)
    # IN6: the tolerance is a threshold (Settings ▸ Events found by themselves, or the test's thresholds file)
    from app import thresholds
    tol = float(thresholds.for_run(p.store, files[1])["values"].get("fidelityTol", FIDELITY_TOL))
    for rid in files[1:3]:
        b = doc_chain(p, rid, L)
        mb = _measures(p.store, b)
        rows = []
        total = 0
        for key in ma:
            if key not in mb:
                continue
            for m, va in ma[key].items():
                vb = mb[key].get(m)
                if vb is None:
                    continue
                total += 1
                big = max(abs(va), abs(vb))
                diff = vb - va
                floor = _FLOOR.get(m, 0.0)
                if m == "bias":                          # a bias inside the sensor's own noise is not a bias
                    floor = max([floor] + [x[key]["noise"] for x in (ma, mb) if "noise" in x[key]])
                if abs(diff) <= floor or big <= 0 or abs(diff) / big * 100.0 <= _TOL.get(m, tol):
                    continue
                size = abs(diff) / big
                sign = "+" if (abs(vb) > abs(va) if m in ("bias", "rms", "noise") else diff > 0) else "-"
                rows.append((size, [STAGE[L][key[0]], element_name(key[1], L), W["measure"][m], _v(va), _v(vb),
                                    _change(va, vb), W["hint"].get(m + sign, "")], key, m))
        only = sorted({element_name(k[1], L) for k in set(ma) ^ set(mb)})
        p.say(W["intro"].format(a=a["file"], b=b["file"], tol="%g" % tol, n=total - len(rows), of=total))
        if not rows:
            p.say(W["agree"])
        else:
            rows.sort(key=lambda x: -x[0])
            p.say(table(W["head"], [x[1] for x in rows]))
            for x in rows[:6]:
                p.hl("warn", 6 + 4 * min(1.0, x[0]), "%s · %s - %s: %s → %s. %s" % (x[1][0], x[1][1], x[1][2], x[1][3], x[1][4], x[1][6]))
        if only:
            p.say(W["only"].format(list=", ".join(only[:20])))


_ANGLE = re.compile(r"(course|yaw|heading|hdg|psi)", re.I)


def _difference(p, measured: str, command: str):
    """The execution minus its command on the execution's samples (the command held / interpolated there); a
    heading-like pair wrapped to ±180°. None when either cannot be read."""
    try:
        tm, ym = p.store.signal(measured)
        tc, yc = p.store.signal(command)
    except FileClosed:
        raise
    except Exception:
        return None
    tm, ym, tc, yc = (np.asarray(a, dtype=np.float64) for a in (tm, ym, tc, yc))
    ok = np.isfinite(tc) & np.isfinite(yc)
    if len(tm) < 2 or ok.sum() < 2:
        return None
    d = ym - np.interp(tm, tc[ok], yc[ok], left=np.nan, right=np.nan)
    if _ANGLE.search(measured):
        d = (d + 180.0) % 360.0 - 180.0
    return tm, d


_MARK = {"error": "✖", "doubt": "⚠", "limit": "◐", "ok": "✔"}


RESP: Dict[str, Dict[str, str]] = {"en": {"none": "No frequency sweep in {f} - record one: ArduPilot's System ID (SID_AXIS, SID_MAGNITUDE, SID_F_START_HZ, "
                       "SID_F_STOP_HZ, SID_T_REC; it logs SIDD and SIDS), or a chirp added to a loop's command or a mixer input, with the response beside it.",
               "margins": "Margins (L = T / (1 - T), unity feedback): gain {gm} dB at {fp} Hz, phase {pm}° at {fc} Hz.",
               "nomargins": "Margins: not had - {why}.", "notunity": "the low frequencies are not at 0 dB, so the feedback is not unity", "open": "the loop is open around this sweep",
               "lead": "**{e}** - {s}", "unjudged": "(not judged)"},
        "he": {"none": "אין סריקת תדר ב-{f} - הקלט אחת: System ID של ArduPilot (SID_AXIS, SID_MAGNITUDE, SID_F_START_HZ, "
                       "SID_F_STOP_HZ, SID_T_REC; הוא רושם SIDD ו-SIDS), או chirp שנוסף לפקודה של חוג או לכניסת מיקסר, והתגובה לצידו.",
               "margins": "שוליים (L = T / (1 - T), משוב יחידה): הגבר {gm} dB ב-{fp} Hz, מופע {pm}° ב-{fc} Hz.",
               "nomargins": "שוליים: אין - {why}.", "notunity": "התדרים הנמוכים אינם ב-0 dB, כך שהמשוב אינו יחידה", "open": "החוג פתוח סביב הסריקה הזו",
               "lead": "**{e}** - {s}", "unjudged": "(לא נשפט)"}}


RESP_HEAD = {"en": ["f (Hz)", "Gain (dB)", "Phase (°)", "Coherence"], "he": ["f (Hz)", "הגבר (dB)", "מופע (°)", "קוהרנטיות"]}


def _response(p: Part, files: List[str], L: str):
    """[[chain response]] (GN7): every frequency sweep - where it went in, its response point by point (gain, phase,
    coherence; a point below the coherence bound is not judged), the bandwidth, the delay, the margins, the resonances,
    the plan against what was swept, two sweeps alike"""
    R = RESP[L]
    for rid in files:
        r = doc_chain(p, rid, L)
        sw_ = r["statusWords"]
        els = [e for s in ch.STAGES for e in r["stages"].get(s, {}).get("elements", []) if e.get("kind") == "sweep"]
        if not els:
            p.say(R["none"].format(f=_name(p.store, rid)))
            continue
        for e in els:
            p.say(R["lead"].format(e=e["label"], s=sw_[e["status"]]) + ": " + e["text"])
            n = e.get("numbers") or {}
            if n.get("rows"):
                p.say(table(RESP_HEAD[L], [["%.2f" % x["f"], "%.1f" % x["gain"], "%.0f" % x["phase"], "%.2f%s" % (x["coh"], "" if x["judged"] else " " + R["unjudged"])]
                                        for x in n["rows"]]))
            if n.get("path") == "command":
                m = n.get("margins")
                if m:
                    p.say(R["margins"].format(gm=_v(m.get("gm")), fp=_v(m.get("fp")), pm=_v(m.get("pm")), fc=_v(m.get("fc"))))
                elif "frf" in n:
                    p.say(R["nomargins"].format(why=R["notunity"]))
            elif n.get("loop") and not n.get("closedAround"):
                p.say(R["nomargins"].format(why=R["open"]))


IMU_PART = {"en": {"none": "*{f}: no navigation solution with an IMU and an attitude - the IMU alone cannot be integrated (record imu.acc_x..z and the solution's roll / pitch / yaw).*",
                    "lead": "**{e}** - {s}: {t}"},
            "he": {"none": "*{f}: אין פתרון ניווט עם IMU וזוויות - אי אפשר להכליל את ה-IMU לבדו (להקליט imu.acc_x..z ואת roll / pitch / yaw של הפתרון).*",
                   "lead": "**{e}** - {s}: {t}"}}


def _imu_part(p: Part, files: List[str], L: str):
    """[[chain imu]] (INS1, owner 2026-12-14): for each navigation solution, the IMU integrated alone (no GPS) from its
    start against it - the drift after 10 / 30 / 60 / 120 s, how long it stays within the navigation bound, the
    accelerometer bias it is worth, and its drift per axis over time"""
    V = IMU_PART[L]
    for rid in files:
        r = doc_chain(p, rid, L, series=True)
        els = [e for e in r["stages"].get("navigation", {}).get("elements", []) if e.get("kind") == "insalone"]
        if not els:
            p.say(V["none"].format(f=_name(p.store, rid)))
            continue
        for e in els:
            p.say(V["lead"].format(e=e["label"], s=r["statusWords"][e["status"]], t=e["text"]))
            if (e.get("numbers") or {}).get("at"):
                ins_alone(p, r, e, {}, L)


def _strip(p: Part, files: List[str], L: str):
    """[[chain strip]] (RP4, owner 2026-12-10: "the 6DOF sound or not, then ... navigation ... guidance ... control"):
    one line per file - the chain's stages in order, each with its worst status, linked to the section where its own
    [[chain STAGE]] is (the page opens it there)."""
    W = H[L]
    at = getattr(p, "anchors", {}) or {}
    for rid in files:
        r = doc_chain(p, rid, L)
        worst: Dict[str, str] = {}
        for row in r["table"]:
            if ch.RANK.get(row["status"], 0) > ch.RANK.get(worst.get(row["stage"], "none"), 0):
                worst[row["stage"]] = row["status"]
        cells = []
        from app.reportparts_verdicts import doc_departures
        off = {x["stage"] for q in doc_departures(p, rid)["items"] for x in [q, *q["with"]]}
        for s in ch.STAGES:
            if s not in r["stages"] or s not in worst:
                continue
            if s not in off and s not in ("model", "mission"):          # a mark follows the one list, as the tabs' do
                worst[s] = "ok"
            name = STAGE[L][s]
            cells.append("%s %s" % (_MARK.get(worst[s], "–"), "[%s](#%s)" % (name, at[s]) if at.get(s) else name))
        if cells:
            lead = "**%s**" % W["strip"] + (" (%s)" % _name(p.store, rid) if len(files) > 1 else "")
            p.say("%s %s" % (lead, " → ".join(cells)))
