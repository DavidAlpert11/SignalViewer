"""
L12: the map objects of a recording, found from its signal names - the SAME rules as the app's
frontend/src/objectDetect.ts (N5, L1-L3), from the SAME tables (svcore/object_names.json). The shared
test vectors (tests/data/object_detect_cases.json) are run by both Vitest and pytest, so the two cannot
drift: a change to the rules is made in both files and the vectors say where they differ.

    from svcore.objects import detect
    d = detect([("r/POS.Lat [deg]", "POS.Lat [deg]"), ...], run_id="r", run_name="flight.bin")
    d["candidates"]   # [{prefix, name, cls, pos, attitude, picks: {role: {...}}, origin?, ...}], best first

An object is a PREFIX that has a latitude and a longitude under it - or a north / east / down, east /
north / up or ECEF x / y / z position (with the origin that places a local one on Earth). Every choice
carries its reason, as data (rule, word, via, origin.rule), for *Why?*.
"""
import json
import os
import re
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

from svcore.plain_names import as_written, one_source, plain

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "object_names.json"), encoding="utf-8") as _f:
    NAMES = json.load(_f)

POS_ROLES = ["lat", "lon", "alt"]
VEC_ROLES = ["px", "py", "pz"]
ATT_ROLES = ["roll", "pitch", "yaw"]
QUAT = ["qw", "qx", "qy", "qz"]
VEL_ROLES = ["vn", "ve", "vd"]

ALIASES: Dict[str, List[str]] = NAMES["aliases"]
OWN_WORD: Dict[str, str] = NAMES["own_words"]
WORD_ROLE: Dict[str, str] = {}
for _r, _ws in ALIASES.items():
    for _w in _ws:
        WORD_ROLE[_w] = _r
XYZ = {"x": "px", "y": "py", "z": "pz"}
FRAME_WORDS = set(NAMES["frame_words"])
AXIS_WORDS = {"north": "n", "east": "e", "down": "d", "up": "u"}
AXIS_LETTERS = {"n": "n", "e": "e", "d": "d", "u": "u"}
LOCAL_ROLE = {"ned": {"n": "px", "e": "py", "d": "pz"}, "enu": {"e": "px", "n": "py", "u": "pz"}}
GLUED = re.compile(r"^(?:(ecef|ned|enu)([xyz])|([xyz])(ecef|ned|enu))$", re.I)
# N10: the words of a point aimed at - a whole segment of the prefix, or after lat / lon / alt (lat_cmd)
AIM_WORDS: Dict[str, List[str]] = NAMES["aim_words"]
AIM_OF: Dict[str, str] = {w: k for k, ws in AIM_WORDS.items() for w in ws}


def aim_of(prefix: str) -> Optional[str]:
    return _aim_of(prefix) or _aim_of(plain(prefix))


def _aim_of(prefix: str) -> Optional[str]:
    """the aim kind of a prefix: the deepest whole segment (or two joined by _: cmd_pos) that is an aim word"""
    segs = [re.sub(r"\[[^\]]*\]$", "", x).lower() for x in re.split(r"[./]", prefix) if x]
    for seg in reversed(segs):
        whole = re.sub(r"\d+$", "", seg)
        if whole in AIM_OF:
            return AIM_OF[whole]
        toks = seg.split("_")
        for k in range(len(toks) - 1, -1, -1):
            if k > 0 and f"{toks[k - 1]}_{toks[k]}" in AIM_OF:
                return AIM_OF[f"{toks[k - 1]}_{toks[k]}"]
            one = re.sub(r"\d+$", "", toks[k])
            if one in AIM_OF:
                return AIM_OF[one]
    return None


# MT3: x / y / z with a position word and no frame (posx, posX, pos_x, position_y) - taken as NED, said so
FRAMELESS = set(NAMES["frameless_pos"])
POS_GLUED = re.compile(r"^(" + "|".join(NAMES["frameless_pos"]) + r")([xyz])$", re.I)
METRES = set(NAMES["metres"])
POS_SUB = set(NAMES["pos_sub"])
VEL_SUB = set(NAMES["vel_sub"])
VEL_WORDS = {"north": "vn", "east": "ve", "down": "vd", "n": "vn", "e": "ve", "d": "vd"}
NED_VEL: List[List[str]] = NAMES["ned_vel"]
FLAT_VEL: Dict[str, str] = {}
for _t in NED_VEL:
    for _i, _w in enumerate(_t):
        FLAT_VEL[_w] = VEL_ROLES[_i]
FLAT_VEL_LAST = {w.split("_")[-1] for w in FLAT_VEL}
ATT_SUB = set(NAMES["att_sub"])
UNIT_WORDS = set(NAMES["unit_words"])
CLASS_WORDS: Dict[str, List[str]] = NAMES["class_words"]
CLASS_OF: Dict[str, str] = {w: c for c, ws in CLASS_WORDS.items() for w in ws}
ANGLE_WORDS = set(ALIASES["roll"] + ALIASES["pitch"] + ALIASES["yaw"])
KNOWN_GROUPS: Dict[str, Dict] = NAMES["known_groups"]
NED_XYZ_GROUPS = [k for k, v in KNOWN_GROUPS.items() if (v.get("ned") or [None])[0] == "x"]
ATT_GROUPS = set(NAMES["att_groups"])
ORIGIN_WORDS: List[str] = NAMES["origin_words"]
ORIGIN_GROUPS = set(NAMES["origin_groups"])
RANK = {"truth": 0, "navigation": 1, "receiver": 2, "other": 3}

NOT_POSITION = set(NAMES["not_position"]) | VEL_SUB | ATT_SUB

_INST = re.compile(r"\[[^\]]*\]$")


def base_of(prefix: str) -> str:
    return _INST.sub("", prefix)


def _last_word(prefix: str) -> str:
    return _INST.sub("", re.split(r"[./_]", prefix)[-1]).lower()


def is_origin_group(prefix: str) -> bool:
    return bool(prefix) and (_last_word(prefix) in ORIGIN_WORDS or base_of(prefix) in ORIGIN_GROUPS)


def class_of_segment(seg: str) -> Optional[str]:
    """The class of one whole path segment (nav2, ekf_3, gps[1] - a number may follow), or None."""
    return CLASS_OF.get(re.sub(r"[_-]?\d+$", "", _INST.sub("", seg.lower())))


# ---- the path of a name: the same cuts as the app's list (signalGroups.ts pathCuts) -----------------

_UNIT_TAIL = re.compile(r"\s*[\[(][^\[\]()]*[\])]\s*$")
_SEGMENT = re.compile(r"^[^\W\d](?:[\w\- ]*[\w\-])?(?:\[[^\]]*\])*$")
# AU2: the first group may start with digits when a letter follows ("6dof.lat"); "bus_1.5V" stays no path
_FIRST = re.compile(r"^(?:\d+(?=[^\W\d]))?" + _SEGMENT.pattern[1:])


def path_cuts(name: str) -> Optional[Tuple[int, List[int]]]:
    m = _UNIT_TAIL.search(name)
    end = m.start() if m and not re.fullmatch(r"\[\d*\]", m.group(0).strip()) else len(name)
    start = 0
    while start < end and name[start] in "./":
        start += 1
    cuts: List[int] = []
    frm = start
    for i in range(start, end):
        if name[i] not in "./":
            continue
        if not (_FIRST if frm == start else _SEGMENT).match(name[frm:i]):
            return None
        cuts.append(i + 1)
        frm = i + 1
    if not cuts or not _SEGMENT.match(name[frm:end]):
        return None
    return start, cuts


# ---- one name ------------------------------------------------------------------------------------

_BRACKET_UNIT = re.compile(r"\s*[\[(]([^\[\]()]*)[\])]\s*$")


def _join(ps: Sequence[str], extra: Sequence[str]) -> str:
    a, b = ".".join(ps), "_".join(extra)
    return (a + "." + b) if (ps and extra) else (a or b)


def parse_name(name: str) -> Dict:
    """What a name says (`_parse`) - and where it says nothing as it is written, what its plain words say (svcore/plain_names.py:
    truthLat, a German or a Hebrew name); the object's name stays as it is written."""
    got = _parse(name)
    if "hit" in got or "bare" in got:
        return got
    p = plain(name)
    if p == name:
        return got
    more = _parse(p)
    for k in ("hit", "bare"):
        if k in more:
            return {**more, k: {**more[k], "prefix": as_written(name, more[k]["prefix"])}}
    return got


def _parse(name: str) -> Dict:
    """{"hit": {...}} (the role, its word, the object prefix, the sub-group, the unit, the frame / axis),
    {"miss": {...}} (a near miss: why it almost was a role), or {} (no role). `bare` beside them (INS-L3): what it is
    when the recording is known to be in local metres (truth_x, nav.x, truth.pos.x)."""
    br = _BRACKET_UNIT.search(name)
    if br and re.fullmatch(r"\d*", br.group(1).strip()):
        br = None                                           # "q[0]" is an index, not a unit
    base = name[:br.start()] if br else name
    p = path_cuts(base)
    if p:
        start, cuts = p
        segs = [base[start:cuts[0] - 1]] + [base[c:(cuts[i + 1] - 1 if i + 1 < len(cuts) else len(base))] for i, c in enumerate(cuts)]
    else:
        segs = [base]
    leaf = segs[-1]
    parents = segs[:-1]
    toks = leaf.split("_")
    unit = {"unit": br.group(1).strip(), "from": "brackets"} if br and br.group(1).strip() else None
    if len(toks) > 1 and toks[-1].lower() in UNIT_WORDS:
        unit = {"unit": toks.pop(), "from": "suffix"}
    low = [x.lower() for x in toks]
    # L2: a known flight-log group's own fields (XKF1[0].PN, vehicle_local_position.x / vx, not its "heading")
    kn = KNOWN_GROUPS.get(base_of(parents[0])) if len(parents) == 1 and len(toks) == 1 else None
    if kn:
        if low[0] in (kn.get("skip") or []):
            return {}
        if low[0] in (kn.get("ned") or []):
            return {"hit": {"role": VEC_ROLES[kn["ned"].index(low[0])], "word": toks[0], "prefix": parents[0], "unit": unit, "frame": "ned"}}
        if low[0] in (kn.get("vel") or []):
            return {"hit": {"role": VEL_ROLES[kn["vel"].index(low[0])], "word": toks[0], "prefix": parents[0], "unit": unit}}
    role, word, n = None, "", 0
    for k in (2, 1):
        if len(low) < k:
            continue
        r = WORD_ROLE.get("_".join(low[-k:]))
        if r:
            role, word, n = r, "_".join(toks[-k:]), k
            break
    before = toks[:len(toks) - n]
    if role:
        last = parents[-1].lower() if parents else None
        sub = None
        is_pos = role in POS_ROLES
        top = len(parents) == 1 and (base_of(parents[0]) in KNOWN_GROUPS or base_of(parents[0]) in ATT_GROUPS)
        if not before and last and not top and (last in POS_SUB if is_pos else last in ATT_SUB):
            sub = parents[-1]
            parents = parents[:-1]
        elif parents and len(before) == 1 and not top and before[0].lower() in (POS_SUB if is_pos else ATT_SUB):      # nav.att_yaw as nav.att.yaw
            sub, before = before[0], []
        return {"hit": {"role": role, "word": word, "prefix": _join(parents, before), "sub": sub, "unit": unit}}
    # N10: lat / lon / alt followed by an aim word (lat_cmd, lon_wp, alt_target): a point of its own, "<prefix>.<word>"
    if len(low) >= 2:
        r0 = WORD_ROLE.get(low[-2])
        if r0 in POS_ROLES and re.sub(r"\d+$", "", low[-1]) in AIM_OF:
            extra = ["_".join(toks[:-2])] if len(toks) > 2 else []
            return {"hit": {"role": r0, "word": toks[-2], "prefix": _join(list(parents) + extra + [toks[-1]], []), "unit": unit}}
    lw = low[-1]
    last_seg = parents[-1].lower() if parents else ""
    if lw in VEL_WORDS and last_seg in VEL_SUB and len(toks) == 1:
        return {"hit": {"role": VEL_WORDS[lw], "word": toks[0], "prefix": _join(parents[:-1], []), "sub": parents[-1], "unit": unit}}
    lj = "_".join(low) if lw in FLAT_VEL_LAST else ""
    if lj:
        for w, r in FLAT_VEL.items():
            if lj == w or lj.endswith("_" + w):
                k = len(w.split("_"))
                return {"hit": {"role": r, "word": "_".join(toks[-k:]), "prefix": _join(parents, toks[:-k]), "unit": unit}}
    if lw in XYZ or lw in AXIS_WORDS or lw in AXIS_LETTERS or lw in FRAME_WORDS or GLUED.match(lw) or POS_GLUED.match(lw):
        pos = _metric_position(toks, parents, unit)
        bare = _bare_position(toks, parents, unit) if lw in XYZ and (pos is None or "miss" in pos) else None
        if pos is not None:
            return {**pos, "bare": bare} if bare else pos
        if bare:
            return {"bare": bare}
    miss = _near_miss(toks, low, parents)
    return {"miss": miss} if miss else {}


def _bare_position(toks: List[str], parents: List[str], unit) -> Optional[Dict]:
    """INS-L3: x / y / z right after a word that says whose place it is - a class word (truth_x, nav.x), a point aimed at
    (target_x) - or after a position word (truth.pos.x), and nothing in the name that says another quantity."""
    ps, pre, sub = list(parents), toks[:-1], None
    if not pre and ps and ps[-1].lower() in POS_SUB:
        sub, ps = ps[-1], ps[:-1]
    words = [_INST.sub("", w) for w in "_".join(ps + pre).lower().replace("six_dof", "sixdof").split("_")]
    if any(w in NOT_POSITION for w in words):
        return None
    last = re.sub(r"\d+$", "", words[-1]) if words else ""
    if not sub and not (last in CLASS_OF or words and words[-1] in CLASS_OF or AIM_OF.get(last, "command") != "command"):
        return None
    return {"role": XYZ[toks[-1].lower()], "word": toks[-1], "prefix": _join(ps, pre), "sub": sub, "unit": unit}


def _metric_position(toks: List[str], parents: List[str], unit) -> Optional[Dict]:
    tk: List[str] = []
    for x in toks:
        m = GLUED.match(x) or POS_GLUED.match(x)
        tk += ([m.group(1), m.group(2)] if m.group(1) and m.group(2) else [m.group(3), m.group(4)]) if m else [x]
    lo = [x.lower() for x in tk]

    def is_axis(w):
        return w in XYZ or w in AXIS_WORDS
    fw = aw = word = ""
    pre: List[str] = []
    ps = list(parents)
    subs: List[str] = []
    last, prev = lo[-1], (lo[-2] if len(lo) >= 2 else "")
    if len(lo) >= 2 and is_axis(last) and prev in FRAME_WORDS:
        fw, aw, word, pre = prev, last, tk[-1], tk[:-2]
    elif len(lo) >= 2 and last in FRAME_WORDS and is_axis(prev):
        fw, aw, word, pre = last, prev, tk[-2], tk[:-2]
    elif len(lo) >= 2 and last in XYZ and prev in FRAMELESS:                 # MT3: posx / pos_x - no frame word
        return {"hit": {"role": XYZ[last], "word": tk[-1], "prefix": _join(ps, tk[:-2]), "unit": unit, "frame": "ned", "guess": True}}
    elif len(lo) >= 2 and (last in AXIS_WORDS or last in AXIS_LETTERS) and prev in POS_SUB:                # GEN: true_pos_n, est_pos_up - a flat pos.n
        return {"hit": {"role": "px", "word": tk[-1], "prefix": _join(ps, tk[:-2]), "sub": tk[-2], "unit": unit, "axis": AXIS_WORDS.get(last) or AXIS_LETTERS[last]}}
    elif len(lo) == 1 and (is_axis(last) or last in AXIS_LETTERS):
        aw, word = last, tk[0]
        seg1 = ps[-1].lower() if ps else ""
        if seg1 in FRAME_WORDS:
            fw = seg1
            subs.insert(0, ps[-1])
            ps = ps[:-1]
        elif seg1 not in POS_SUB:
            return None
    else:
        return None
    if pre and pre[-1].lower() in POS_SUB:
        pre = pre[:-1]
    if not pre and ps and ps[-1].lower() in POS_SUB:
        subs.insert(0, ps[-1])
        ps = ps[:-1]
    prefix = _join(ps, pre)
    sub = ".".join(subs) if subs else None
    if fw == "ecef":
        return {"hit": {"role": XYZ[aw], "word": word, "prefix": prefix, "sub": sub, "unit": unit, "frame": "ecef"}} if aw in XYZ else {}
    if fw in ("ned", "enu"):
        r = XYZ[aw] if aw in XYZ else LOCAL_ROLE[fw].get(AXIS_WORDS.get(aw) or AXIS_LETTERS.get(aw, ""))
        return {"hit": {"role": r, "word": word, "prefix": prefix, "sub": sub, "unit": unit, "frame": fw}} if r else {}
    if aw in XYZ:
        return {"miss": {"role": "px", "why": "noframe", "detail": "_".join(tk), "prefix": prefix}}
    return {"hit": {"role": "px", "word": word, "prefix": prefix, "sub": sub, "unit": unit, "axis": AXIS_WORDS.get(aw) or AXIS_LETTERS[aw]}}


_GLUE_A = re.compile(r"^(.*[a-z0-9])(Lat|Lon|Lng|Alt|Roll|Pitch|Yaw|Heading|Latitude|Longitude|Altitude)$")
_GLUE_B = re.compile(r"^([Ll]at|[Ll]on|[Ll]ng|[Aa]lt|[Rr]oll|[Pp]itch|[Yy]aw|[Hh]eading|[Ll]atitude|[Ll]ongitude|[Aa]ltitude)([A-Z0-9].*)$")


def _edit1(a: str, b: str) -> bool:
    if a == b:
        return False
    if len(a) > len(b):
        a, b = b, a
    i = 0
    while i < len(a) and a[i] == b[i]:
        i += 1
    return a[i + 1:] == b[i + 1:] if len(a) == len(b) else a[i:] == b[i + 1:]


def _near_miss(toks: List[str], low: List[str], parents: List[str]) -> Optional[Dict]:
    for i in range(len(low) - 1):
        r = WORD_ROLE.get(low[i])
        if r and r in OWN_WORD:
            return {"role": r, "why": "suffix", "detail": "_" + "_".join(toks[i + 1:]), "prefix": _join(parents, toks[:i])}
    leaf = "_".join(toks)
    g = _GLUE_A.match(leaf) or _GLUE_B.match(leaf)
    if g:
        w = (g.group(2) if g.group(2).lower() in WORD_ROLE else g.group(1)).lower()
        r = WORD_ROLE.get(w)
        if r:
            return {"role": r, "why": "glued", "detail": leaf, "prefix": _join(parents, [])}
    lw = leaf.lower()
    if 5 <= len(lw) <= 11 and re.fullmatch(r"[a-z]+", lw):
        for w, r in WORD_ROLE.items():
            if len(w) >= 5 and abs(len(w) - len(lw)) <= 1 and _edit1(lw, w):
                return {"role": r, "why": "spelling", "detail": f"{leaf} ≈ {w}", "prefix": _join(parents, [])}
    return None


def classify(prefix: str) -> Dict:
    """The class of a prefix: the known group, else the deepest whole segment that is a class word - as written, else in plain
    words."""
    got = _classify(prefix)
    return _classify(plain(prefix)) if got["cls"] == "other" else got


def _classify(prefix: str) -> Dict:
    if base_of(prefix) in KNOWN_GROUPS:
        return {"cls": KNOWN_GROUPS[base_of(prefix)]["cls"], "known": base_of(prefix)}
    segs = [_INST.sub("", s).lower() for s in re.split(r"[./_]", prefix.lower().replace("six_dof", "sixdof")) if s]
    for s in reversed(segs):
        m = re.fullmatch(r"([a-z]+?)(\d+)?", s)
        c = CLASS_OF.get(s) or (m and CLASS_OF.get(m.group(1)))     # AU2: "6dof" is a word as it is
        if c:
            return {"cls": c, "word": s}
    return {"cls": "other"}


# ---- the objects of a file -----------------------------------------------------------------------

def detect(signals: Sequence[Tuple[str, str]], run_id: str = "", run_name: str = "") -> Dict:
    """The candidates of one file from its (id, name) signals: {"candidates", "incomplete", "nearMisses", "bare"} - `bare`:
    the plain x / y / z that are a position only in a recording known to be in local metres (with_site)."""
    groups: Dict[str, Dict] = {}
    order: List[str] = []

    def get(prefix):
        g = groups.get(prefix)
        if g is None:
            g = groups[prefix] = {"prefix": prefix, "picks": {}, "frames": {}, "loose": {}}
            order.append(prefix)
        return g

    def score(x):
        return (0 if x["exact"] else 2) + (0 if x["rule"] == "prefix" else 1)

    def better(a, b):
        return a is None or score(b) < score(a) or (score(b) == score(a) and len(b["name"]) < len(a["name"]))
    misses: List[Dict] = []
    whole = one_source([n for _i, n in signals])         # phys, phys_1, phys_2: one source in several frames
    for sid, name in signals:
        res = parse_name(whole.get(name, name))
        if "bare" in res:
            b = res["bare"]
            get(b["prefix"]).setdefault("bare", {}).setdefault(b["role"], {
                "role": b["role"], "id": sid, "name": name, "rule": "subgroup" if b["sub"] else "prefix", "word": b["word"], "exact": False,
                **({"via": b["sub"]} if b["sub"] else {}), **({"unit": b["unit"]} if b["unit"] else {})})
        if "miss" in res:
            m = res["miss"]
            misses.append({"id": sid, "name": name, "role": m["role"], "why": m["why"], "detail": m["detail"], "prefix": m["prefix"]})
            continue
        hit = res.get("hit")
        if not hit:
            continue
        g = get(hit["prefix"])
        pick = {"role": hit["role"], "id": sid, "name": name, "rule": "subgroup" if hit.get("sub") else "prefix", "word": hit["word"],
                "exact": OWN_WORD.get(hit["role"]) == hit["word"].lower()}
        if hit.get("sub"):
            pick["via"] = hit["sub"]
        if hit.get("unit"):
            pick["unit"] = hit["unit"]
        if hit.get("axis") and not hit.get("frame"):
            if better(g["loose"].get(hit["axis"]), pick):
                g["loose"][hit["axis"]] = pick
            continue
        into = g.setdefault("guess", {}) if hit.get("guess") else g["frames"].setdefault(hit["frame"], {}) if hit.get("frame") else g["picks"]
        if better(into.get(hit["role"]), pick):
            into[hit["role"]] = pick
    for g in groups.values():
        lo = g["loose"]
        if not (lo.get("n") and lo.get("e") and (lo.get("d") or lo.get("u"))):
            continue
        fr = "ned" if lo.get("d") else "enu"
        into = g["frames"].setdefault(fr, {})
        for a, r in LOCAL_ROLE[fr].items():
            p = lo.get(a)
            if p and better(into.get(r), {**p, "role": r}):
                into[r] = {**p, "role": r}

    def full(f):
        return bool(f) and all(f.get(r) for r in VEC_ROLES)

    def has_pos(g):
        return bool(g["picks"].get("lat") and g["picks"].get("lon")) or any(full(f) for f in g["frames"].values()) or full(g.get("guess"))
    prefixes = {p for p in order if has_pos(groups[p]) and not is_origin_group(p)}

    def lla(p):
        g = groups.get(p)
        return g if g and g["picks"].get("lat") and g["picks"].get("lon") and g["picks"].get("alt") else None

    def parent_of(p):
        i = max(p.rfind("."), p.rfind("_"))
        return "" if i < 0 else p[:i]
    origins = [(p, parent_of(p)) for p in order if is_origin_group(p) and base_of(p) not in ORIGIN_GROUPS and lla(p)]

    def origin_of(prefix, kn):
        def make(p, rule):
            g = lla(p)
            o = {"ids": [g["picks"]["lat"]["id"], g["picks"]["lon"]["id"], g["picks"]["alt"]["id"]], "via": p, "rule": rule}
            if kn and kn.get("originMoves"):
                o["moves"] = True
            return o
        for w in ORIGIN_WORDS:
            for sep in (".", "_"):
                p = prefix + sep + w if prefix else w
                if lla(p):
                    return make(p, "own")
        for p in (kn or {}).get("origin") or []:
            if lla(p):
                return make(p, "known")

        def above(a):
            return a == "" or prefix.startswith(a + ".") or prefix.startswith(a + "_")
        best = None
        for p, owner in origins:
            if owner == prefix:
                continue
            ok = above(owner) or (owner != "" and parent_of(owner) == parent_of(prefix) and re.sub(r"\d+$", "", _last_word(owner)) in CLASS_OF)
            if ok and (best is None or len(owner) > best[1]):
                best = (p, len(owner))
        return make(best[0], "sibling") if best else None

    candidates: List[Dict] = []
    bare_: List[Dict] = []
    incomplete: List[Dict] = []
    for prefix in order:
        g = groups[prefix]
        if is_origin_group(prefix):
            continue
        bare = not has_pos(g) and full(g.get("bare"))
        if bare:                                        # INS-L3: east, north, up until its values or the site file say otherwise
            g = {**g, "frames": {}, "guess": g["bare"], "picks": {r: v for r, v in g["picks"].items() if r not in POS_ROLES}}
        elif not has_pos(g):
            has = [r for r in g["picks"] if r in ("lat", "lon")]
            if has:
                incomplete.append({"runId": run_id, "prefix": prefix, "has": has, "missing": [r for r in ("lat", "lon") if r not in g["picks"]]})
            continue
        picks: Dict[str, Dict] = {}
        pos = "lla"
        frame_guess = False
        if g["picks"].get("lat") and g["picks"].get("lon"):
            for r in POS_ROLES:
                if g["picks"].get(r):
                    picks[r] = g["picks"][r]
        else:
            named = next((f for f in ("ned", "enu", "ecef") if full(g["frames"].get(f))), None)
            if named:
                pos = named
                picks.update(g["frames"][pos])
            else:                                       # MT3: posx / posy / posz, taken as NED
                pos, frame_guess = "enu" if bare else "ned", True
                picks.update(g["guess"])
        for r in ATT_ROLES + QUAT:
            if g["picks"].get(r):
                picks[r] = g["picks"][r]
        if g["picks"].get("vn") and g["picks"].get("ve"):
            for r in VEL_ROLES:
                if g["picks"].get(r):
                    picks[r] = g["picks"][r]
        kn = KNOWN_GROUPS.get(base_of(prefix))
        if kn and kn.get("attFrom") and not any(picks.get(r) for r in ATT_ROLES) and not all(picks.get(r) for r in QUAT) \
                and not (kn.get("unlessAlso") and any(base_of(p) == kn["unlessAlso"] and p in prefixes for p in order)):
            for a in kn["attFrom"]:
                src = next((groups[p] for p in order if base_of(p) == a and (any(groups[p]["picks"].get(r) for r in ATT_ROLES)
                                                                            or all(groups[p]["picks"].get(r) for r in QUAT))), None)
                if not src:
                    continue
                for r in ATT_ROLES + QUAT:
                    if src["picks"].get(r):
                        picks[r] = {**src["picks"][r], "rule": "known", "via": src["prefix"]}
                break
        angles = any(picks.get(r) for r in ATT_ROLES)
        if not angles:
            for r in ATT_ROLES:
                picks.pop(r, None)
        if angles or not all(picks.get(r) for r in QUAT):
            for r in QUAT:
                picks.pop(r, None)
        attitude = "angles" if angles else "quaternion" if picks.get("qw") else "none"
        missing = (["alt"] if pos == "lla" and not picks.get("alt") else []) + \
            (ATT_ROLES if attitude == "none" else [r for r in ATT_ROLES if not picks.get(r)] if attitude == "angles" else [])
        c = classify(prefix)
        cand = {"key": f"{run_id}|{prefix}", "runId": run_id, "prefix": prefix,
                "name": prefix or re.sub(r"\.[^.]+$", "", run_name), "cls": c["cls"],
                "clsWhy": {k: v for k, v in (("word", c.get("word")), ("known", c.get("known"))) if v},
                "pos": pos, "picks": picks, "attitude": attitude, "full": attitude != "none" and (pos != "lla" or bool(picks.get("alt"))),
                "missing": missing, "nearMisses": []}
        if frame_guess:
            cand["frameGuess"] = True
        aim = aim_of(prefix)
        if aim:
            cand["aim"] = aim
        if pos in ("ned", "enu"):
            o = origin_of(prefix, kn)
            if o:
                cand["origin"] = o
        if pos != "lla":
            u = next((picks[r]["unit"]["unit"] for r in VEC_ROLES if picks.get(r, {}).get("unit") and picks[r]["unit"]["unit"].lower() not in METRES), None)
            if u:
                cand["badUnit"] = u
        if kn and kn.get("lane"):
            m = re.search(r"\[(\d+)\]$", prefix)
            cand["lane"] = {"ekf": kn["lane"], "n": int(m.group(1)) if m else 0}
        (bare_ if bare else candidates).append(cand)
    by_prefix = {c["prefix"]: c for c in candidates}
    loose: List[Dict] = []
    for m in misses:
        up = m["prefix"][:m["prefix"].rfind(".")] if "." in m["prefix"] else ""
        hit = by_prefix.get(m["prefix"]) or by_prefix.get(up)
        nm = {k: v for k, v in m.items() if k != "prefix"}
        if hit:
            if len(hit["nearMisses"]) < 8:
                hit["nearMisses"].append(nm)
        elif len(loose) < 20:
            loose.append(nm)
    return {"candidates": _best_first(candidates), "incomplete": incomplete, "nearMisses": loose, "bare": _best_first(bare_)}


def _best_first(cands: List[Dict]) -> List[Dict]:
    return sorted(cands, key=lambda c: (-int(c["full"]), RANK[c["cls"]], KNOWN_GROUPS.get(base_of(c["prefix"]), {}).get("order", 50)))


# N1 (owner, 2026-12-08: "posx may also be ECEF"): a position whose names give no frame is decided by its values -
# about the Earth's radius from the centre is ECEF; else a local position, z mostly above 0 ENU (up), else NED (down)
ECEF_R = (6.0e6, 7.0e6)


def guess_frame(x: np.ndarray, y: np.ndarray, z: np.ndarray) -> Optional[str]:
    """ecef / enu / ned from the values of an x / y / z position with no frame in its names; None: no values."""
    x, y, z = (np.asarray(v, dtype=np.float64) for v in (x, y, z))
    n = min(len(x), len(y), len(z))
    if n == 0:
        return None
    r = np.sqrt(x[:n] ** 2 + y[:n] ** 2 + z[:n] ** 2)
    ok = np.isfinite(r)
    if not ok.any():
        return None
    if ECEF_R[0] <= float(np.median(r[ok])) <= ECEF_R[1]:
        return "ecef"
    zz = z[:n][ok]
    return "enu" if float(np.median(zz)) > 0 else "ned"


def local_frame(xyz: Sequence[np.ndarray], site: Optional[Dict] = None) -> Tuple[Optional[str], str]:
    """INS-L3: (the frame of an x / y / z whose names give none, what said so - "values" or "site"). With no site file: its
    values (guess_frame). With one that gives the origin (site.origin_beside): its "frame"; not written, east / north / up as
    its own metres are - unless the site stands above its origin and the path is under it nearly all the time: z is down."""
    f = guess_frame(*xyz)
    if f in (None, "ecef") or not site:
        return f, "values"
    if site.get("frame"):
        return site["frame"], "site"
    z = np.asarray(xyz[2], dtype=np.float64)
    z = z[np.isfinite(z)]
    return ("ned", "values") if site.get("above") and len(z) and float(np.mean(z < 0)) >= 0.9 else ("enu", "site")


def resolve_frames(candidates: List[Dict], sig) -> List[Dict]:
    """N1: each candidate whose frame was guessed from its names (frameGuess) gets the frame its values say -
    `sig(id) -> (t, y)`; an ECEF one needs no origin; one placed by a site file (with_site): local_frame. Others
    unchanged. Returns new dicts."""
    out = []
    for c in candidates:
        if c.get("frameGuess"):
            o = c.get("origin") or {}
            try:
                f, by = local_frame([sig(c["picks"][r]["id"])[1] for r in VEC_ROLES], o if o.get("rule") == "site" else None)
            except Exception:                                   # a signal that cannot be read: the names' guess stays
                f, by = None, ""
            if f:
                c = {**c, "pos": f, "frameBy": by}
                if f == "ecef":
                    c.pop("origin", None)
        out.append(c)
    return out


def with_site(d: Dict, site: Optional[Dict]) -> Dict:
    """INS-L3: a detection in a recording whose site file says where its local metres start (site.origin_beside): a local
    position with no origin of its own starts there, and the plain x / y / z of a named object (`bare`) are positions."""
    if not site:
        return d
    put = {"at": site["at"], "via": site["via"], "rule": "site", "above": site["above"], **({"frame": site["frame"]} if site.get("frame") else {})}
    known = [{**c, "origin": put} if c.get("pos") in ("ned", "enu") and not c.get("origin") else c for c in d["candidates"]]
    bare = [c if c.get("origin") else {**c, "origin": put} for c in d.get("bare") or []]
    used = {p["id"] for c in bare for p in c["picks"].values()}
    return {**d, "candidates": _best_first(known + bare), "bare": [], "nearMisses": [m for m in d["nearMisses"] if m["id"] not in used]}


def find_objects(signals: Sequence[Tuple[str, str]], run_id: str, run_name: str, sig, recording: Optional[str] = None) -> Dict:
    """What every caller with the recording at hand asks: `detect`, placed by the site file beside `recording` (its path),
    each unwritten frame decided by the values."""
    from svcore.site import origin_beside
    d = with_site(detect(signals, run_id, run_name), origin_beside(recording))
    return {**d, "candidates": resolve_frames(d["candidates"], sig)}


ASSUMED = {"at": [0.0, 0.0, 0.0], "via": "", "rule": "assumed", "above": False}


def for_distances(c: Dict) -> Dict:
    """A position in local metres that nothing places on the Earth, put at latitude 0, longitude 0: every distance between two
    such positions is right wherever they start (GEN 7) - for working out, never for a map."""
    return {**c, "origin": ASSUMED} if c.get("pos") in ("ned", "enu") and not c.get("origin") and not c.get("badUnit") else c


def as_lla(c: Dict, sig, origin: Optional[Sequence[float]] = None):
    """INS-L2: a position in local metres on the Earth - (the candidate with a latitude / longitude / altitude, a reader that
    knows them), by the app's own frame conversion (svcore/analysis.py "frame"). Its origin: its own signals', else
    `origin` ([lat, lon, alt] - a site file's); none: None. One already in latitude / longitude comes back as it is.
    `local`: the ids of the signals it was made from."""
    from svcore.analysis import OpError, _frame_position
    if c.get("pos") == "lla":
        return c, sig
    own = (c.get("origin") or {}).get("ids") if c.get("pos") != "ecef" else None
    origin = (c.get("origin") or {}).get("at") or origin
    if c.get("badUnit") or c.get("pos") not in ("ned", "enu", "ecef") or (c["pos"] != "ecef" and not own and not origin):
        return None
    ids = [c["picks"][r]["id"] for r in VEC_ROLES]
    params = {"qty": "position", "src": c["pos"], "dst": "lla"}
    try:
        rows = [sig(i) for i in ids]
        if own:
            rows += [sig(i) for i in own]
            params["ref"] = "signals"
        elif c["pos"] != "ecef" and origin:
            params.update({"ref": "manual", "ref_lat": float(origin[0]), "ref_lon": float(origin[1]), "ref_alt": float(origin[2]) if len(origin) > 2 else 0.0})
        t = np.asarray(rows[0][0], dtype=np.float64)
        v = _frame_position(rows, params, t, "linear")
    except (KeyError, ValueError, OpError):
        return None
    made = {f"{ids[0]}|{role}": (t, v[k]) for k, role in enumerate(("lat", "lon", "alt"))}
    picks = {**{k: p for k, p in c["picks"].items() if k not in VEC_ROLES}, **{role: {"id": f"{ids[0]}|{role}"} for role in ("lat", "lon", "alt")}}
    return {**c, "pos": "lla", "picks": picks, "local": ids}, lambda i: made[i] if i in made else sig(i)


def held_point(c: Dict, sig) -> bool:
    """N10: a point aimed at (its name) whose position holds between steps (moves at under 5 % of its samples) - a
    waypoint or a target, not a track; the app draws it as points, the report's track parts leave it out"""
    if not c.get("aim") or not c["picks"].get("lat") or not c["picks"].get("lon"):
        return False
    try:
        la, lo = np.asarray(sig(c["picks"]["lat"]["id"])[1], dtype=np.float64), np.asarray(sig(c["picks"]["lon"]["id"])[1], dtype=np.float64)
    except Exception:
        return True
    n = min(len(la), len(lo))
    ok = np.isfinite(la[:n]) & np.isfinite(lo[:n])
    la, lo = la[:n][ok], lo[:n][ok]
    if len(la) < 2:
        return True
    return float(np.mean((np.diff(la) != 0) | (np.diff(lo) != 0))) < 0.05


def apply_names(det: Dict, names: Optional[Dict], run_id: str, signals: Sequence[str]) -> Dict:
    """REV-S3: a recording's names file over what the names told - `roles` sets a found object's class, `objects` adds
    the objects defined by their signals' names (an object of the same name found by its names gives way). Each says
    it came from the names file (`by`: "names")."""
    if not names or not (names.get("roles") or names.get("objects")):
        return det
    have = set(signals)
    cands = []
    for c in det["candidates"]:
        cls = (names.get("roles") or {}).get(c["name"])
        cands.append({**c, "cls": cls, "clsWhy": {"names": True}} if cls else c)
    added = []
    for o in names.get("objects") or []:
        if o["lat"] not in have or o["lon"] not in have:
            continue                                         # a names file for other recordings: its objects are not here
        picks = {r: {"role": r, "id": f"{run_id}/{o[r]}", "name": o[r], "rule": "names", "word": "", "exact": True}
                 for r in POS_ROLES + ATT_ROLES if o.get(r) and o[r] in have}
        angles = all(r in picks for r in ATT_ROLES)
        if not angles:
            for r in ATT_ROLES:
                picks.pop(r, None)
        cls = o.get("cls") or (names.get("roles") or {}).get(o["name"]) or classify(o["name"])["cls"]
        added.append({"key": f"{run_id}|names:{o['name']}", "runId": run_id, "prefix": o["name"], "name": o["name"], "cls": cls,
                      "clsWhy": {"names": True}, "pos": "lla", "picks": picks, "attitude": "angles" if angles else "none",
                      "full": angles and "alt" in picks, "missing": [r for r in ["alt"] + ATT_ROLES if r not in picks],
                      "nearMisses": [], "by": "names"})
    gone = {a["name"] for a in added}
    cands = added + [c for c in cands if c["name"] not in gone]
    return {**det, "candidates": cands}


def addable(c: Dict) -> bool:
    """As the app's *Add all*: LLA or ECEF, or NED / ENU with its origin; never a position in another unit."""
    return not c.get("badUnit") and (c["pos"] in ("lla", "ecef") or bool(c.get("origin")))
