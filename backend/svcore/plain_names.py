"""A name written another way, read as the plain one (GEN; owner, 2026-12-25: "generic recordings, not only in ArduPilot's
shape"): `truthLat` as truth_lat, `Rollwinkel_Soll_deg` as roll_setpoint_deg, a Hebrew name by its words. ONE step before the
one recogniser (objects.py, reportparts.setpoint_pairs, chain.py), asked only where the name as it is written says nothing -
so no name that was known is read otherwise. The words: object_names.json; the same rules in frontend/src/plainNames.ts
(shared vectors: tests/data/plain_name_cases.json)."""
import json
import os
import re
from functools import lru_cache
from typing import Dict, List, Sequence, Tuple

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "object_names.json"), encoding="utf-8") as _f:
    _N = json.load(_f)
WORDS: Dict[str, str] = _N["plain_words"]
RESPONSE = set(_N["response_words"])
COMMAND = set(_N["command_words"])
FLAT_GROUPS = set(_N["flat_groups"])
_CAMEL = re.compile(r"(?<=[a-z])(?=[A-Z])|(?<=[0-9])(?=[A-Z][a-z])|(?<=[A-Z])(?=[A-Z][a-z]{2})")
_UNIT = re.compile(r"\s*[\[(][^\[\]()]*[\])]\s*$")

Token = Tuple[str, int, str]                             # the plain word, where it ends in the name as written, what stood before it


@lru_cache(maxsize=20000)
def tokens(name: str) -> Tuple[Token, ...]:
    """The words of a name: cut at . / _ - and blanks and in camel case, each by the table; a unit in brackets is left out."""
    m = _UNIT.search(name)
    end = m.start() if m and not re.fullmatch(r"\s*\[\d*\]\s*", m.group(0)) else len(name)
    cut: List[Tuple[str, int, str]] = []
    i = 0
    for part in re.split(r"([./_\- ])", name[:end]):
        if re.fullmatch(r"[./_\- ]", part):
            i += 1
            continue
        at = i
        for k, w in enumerate(x for x in _CAMEL.split(part) if x):
            at += len(w)
            before = "" if at - len(w) == 0 else ("_" if k or name[at - len(w) - 1] not in "./" else ".")
            cut.append((w, at, before))
        i += len(part)
    out: List[Token] = []
    k = 0
    while k < len(cut):
        two = f"{cut[k][0]}_{cut[k + 1][0]}".lower() if k + 1 < len(cut) and cut[k + 1][2] == "_" else ""
        if two in WORDS:
            out.append((WORDS[two], cut[k + 1][1], cut[k][2]))
            k += 2
            continue
        w = cut[k][0]
        out.append((WORDS.get(w.lower(), w), cut[k][1], cut[k][2]))
        k += 1
    return tuple(out)


def plain(name: str) -> str:
    """The name in plain words: "truthVelN" -> "truth_Vel_N"; as it is written when there is nothing to change."""
    m = _UNIT.search(name)
    unit = m.group(0) if m and not re.fullmatch(r"\s*\[\d*\]\s*", m.group(0)) else ""
    return "".join(b + w for w, _e, b in tokens(name)) + unit


def as_written(name: str, prefix: str) -> str:
    """A prefix of the plain name, as it is written in the name itself: ("truthVelN", "truth") -> "truth"."""
    got = ""
    for w, e, b in tokens(name):
        got += b + w
        if got == prefix:
            return name[:e]
        if len(got) > len(prefix):
            break
    return prefix


def pair_key(name: str) -> Tuple[str, bool]:
    """(what is commanded or answers, without the word that says which; whether that word was a command's). "motor1_cmd" and
    "motor1_out" are both "motor1"."""
    tk = [(w.lower(), b) for w, _e, b in tokens(name)]
    leaf = next((i for i in range(len(tk) - 1, -1, -1) if tk[i][1] == "." or i == 0), 0)
    if len(tk) - leaf < 2:
        return "".join(b + w for w, b in tk), False
    for words, cmd in ((COMMAND | {"c"}, True), (RESPONSE, False)):
        k = next((i for i in range(len(tk) - 1, leaf - 1, -1) if tk[i][0] in words and (tk[i][0] != "c" or i == len(tk) - 1)), None)
        if k is not None:
            rest = tk[:k] + ([(tk[k + 1][0], tk[k][1])] + tk[k + 2:] if k + 1 < len(tk) else [])
            return "".join(b + w for w, b in rest), cmd
    return "".join(b + w for w, b in tk), False


def more_pairs(names: Sequence[str], used: Sequence[str]) -> List[Tuple[str, str]]:
    """(command, answer) of one file's names that the plain rules (reportparts.actual_names) did not pair: the same words but
    for the one that says which it is. One answer only - of several, the one that calls itself an answer; a bare `_c` is a
    command only where two of a group have it (temp_c is a temperature)."""
    whole = one_source(names)
    taken = set(used)
    answers: Dict[str, List[str]] = {}
    asks: List[Tuple[str, str]] = []
    for n in names:
        if n in taken:
            continue
        key, cmd = pair_key(whole.get(n, n))
        if cmd:
            asks.append((n, key))
        else:
            answers.setdefault(key, []).append(n)
    out = []
    for n, key in asks:
        got = answers.get(key) or []
        if len(got) > 1:
            got = [x for x in got if re.search("|".join(sorted(RESPONSE)), plain(x).lower())]
        if len(got) == 1:
            out.append((n, got[0]))
    short = [q for q in out if tokens(q[0])[-1][0].lower() == "c"]
    return [q for q in out if q not in short or sum(x[0].rpartition(".")[0] == q[0].rpartition(".")[0] for x in short) > 1]


def one_source(names: Sequence[str]) -> Dict[str, str]:
    """The parts of one source sent in several frames (a CAN message of eight bytes, a log's message of a few fields):
    phys, phys_1, phys_2 - the first is there and no field is twice in them - read as phys. Two instances of one thing (GPS and
    GPS2: the same fields again) are left as they are. {name: the name in its source}, only those that change."""
    by: Dict[str, Dict[str, str]] = {}
    for n in names:
        i = max(n.find("."), -1)
        if i > 0:
            by.setdefault(n[:i], {})[n[i + 1:]] = n
    out: Dict[str, str] = {}
    more: Dict[str, List[str]] = {}
    for g in by:
        m = re.fullmatch(r"(.*[^\W\d_])_?(\d+)", g)
        if m and m.group(1) in by:
            more.setdefault(m.group(1), []).append(g)
    for base, gs in more.items():
        fields = [f.lower() for g in [base, *gs] for f in by[g]]
        if len(fields) == len(set(fields)):
            out.update({n: f"{base}.{f}" for g in gs for f, n in by[g].items()})
    return out
