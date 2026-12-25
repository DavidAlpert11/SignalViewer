"""IV8: What changed and Where they parted as requests - the lining up of two recordings, the pairing of their signals
by name, the range - over a `Source` (svcore/investigate.py). The app's routes (/api/firstchange, /api/divergence) and
the command line (`signalviewer-cli changed` / `parted`) call these: one implementation, read through whatever holds the
files (the app's store, or the files the command line opened). Moved from app/routes/analysis.py and
app/routes/divergence.py with their behaviour unchanged; the fields of each request and answer are described there.

Earlier is a candidate, not a cause: where two runs parted shows how a change spread, not what caused it."""
import pickle
import re
from collections import Counter
from dataclasses import asdict, dataclass, field
from typing import Dict, List, Optional, Tuple

import numpy as np

from svcore.investigate import Source, change_clusters, first_changes
from svcore.memcache import CACHE

ALIGNS = ("start", "aligned", "state", "auto", "shift")
RANGES = ("whole", "span", "event")


class RequestError(ValueError):
    """Something the asker has to change; `status` is the HTTP status the app answers with (404: a file not open)."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


# ------------------------------------------------------------------ the recordings, by run ids
def find(src: Source, rids: List[str], name: str) -> Optional[str]:
    """The first of these runs that has a signal of this name."""
    for rid in rids:
        have = src.signals(rid)
        if have is not None and name in have:
            return rid
    return None


def rec_start(src: Source, rids: List[str]) -> Optional[float]:
    """Where a recording starts as shown (its time offset applied), as /api/runs says."""
    got = [s[0] for s in (src.span(r) for r in rids) if s is not None]
    return min(got) if got else None


def state_enters(src: Source, rids: List[str], name: str, at: Optional[float] = None,
                 value: Optional[float] = None, label: Optional[str] = None) -> Tuple[List[float], Optional[float], Optional[str]]:
    """When the state `name` enters a value in this recording: the value it holds at `at` (A), or the value with the
    same text / number (B - the codes of two files may differ, their texts not). Returns (enters, value, its text)."""
    from svcore.firstchange import state_starts, value_at
    rid = find(src, rids, name)
    if rid is None:
        return [], None, None
    try:
        t, y = src.signal(f"{rid}/{name}")
    except (KeyError, ValueError):
        return [], None, None
    labels = (src.signals(rid) or {}).get(name) or {}
    if at is not None:
        value = value_at(t, y, at)
    elif label is not None:
        value = next((float(c) for c, x in labels.items() if x == label), value)
    if value is None:
        return [], None, None
    return state_starts(t, y, value), value, labels.get(int(value)) if float(value).is_integer() else None


# ------------------------------------------------------------------ What changed (/api/firstchange)
@dataclass
class ChangedRequest:
    a: float
    b: float
    sigs: List[str] = field(default_factory=list)
    runs: List[str] = field(default_factory=list)
    baseA: Optional[float] = None
    baseB: Optional[float] = None
    k: float = 4.0
    persist: int = 3
    refs: List[str] = field(default_factory=list)
    event: Optional[str] = None
    recording: List[str] = field(default_factory=list)
    compare: List[str] = field(default_factory=list)
    align: str = "start"
    state: Optional[str] = None


def _compared(src: Source, req: ChangedRequest, items: List[dict], given: Optional[Tuple[float, float]]) -> dict:
    """MR7: the same analysis on the compared recording, in a window lined up with the event's."""
    from svcore.firstchange import ALIGNS as CMP_ALIGNS, compare_shift, compared_column
    align = req.align if req.align in CMP_ALIGNS else "start"
    out: dict = {"runs": req.compare, "align": align, "shift": None, "items": {}}
    mine = req.recording or list(dict.fromkeys(req.runs + [s.partition("/")[0] for s in req.sigs]))
    ea = eb = None
    if align == "state":
        if not req.state:
            out["why"] = "nostate"
            return out
        ea, va, la = state_enters(src, mine, req.state, at=req.a)
        eb, _, _ = state_enters(src, req.compare, req.state, value=va, label=la)
        out["state"] = {"name": req.state, "value": va, "text": la}
    shift = compare_shift(align, req.a, rec_start(src, mine), rec_start(src, req.compare), ea, eb)
    if shift is None:
        out["why"] = "nostate" if align == "state" else "nostart"
        return out
    names = [str(x["name"]) for x in items if not x.get("skip")]
    sigs = [f"{rid}/{n}" for n in names for rid in [find(src, req.compare, n)] if rid]
    base = (given[0] + shift, given[1] + shift) if given else None
    theirs = first_changes(src, sigs, [], req.a + shift, req.b + shift, base, max(1.0, req.k), max(1, req.persist))
    out.update(shift=shift, items=compared_column(theirs, names))
    return out


def what_changed(src: Source, req: ChangedRequest) -> dict:
    """Which signals changed first around [a, b] (candidates, not causes) - the answer of /api/firstchange."""
    from svcore.firstchange import WEIGHTS
    if req.b <= req.a:
        raise RequestError("Put both cursors around the moment (the second after the first).")
    tables(src, req.recording or list(dict.fromkeys(req.runs + [s.partition("/")[0] for s in req.sigs])), "The file")
    tables(src, req.compare, "The compared file")
    given: Optional[Tuple[float, float]] = None
    if req.baseA is not None and req.baseB is not None and req.baseB > req.baseA:
        given = (req.baseA, req.baseB)
    items = first_changes(src, req.sigs, req.runs, req.a, req.b, given, max(1.0, req.k), max(1, req.persist))
    # the baseline shown: the one most signals used (the default is fitted to where each one's data starts)
    used = Counter(tuple(x["base"]) for x in items if x.get("base"))
    base = list(used.most_common(1)[0][0]) if used else [req.a, req.a]
    # nothing before the span to learn the usual level from: say so (it is not "nothing changed")
    no_room = bool(items) and all(x["status"] == "nodata" for x in items) and base[1] - base[0] <= 0
    more = change_clusters(src, items, req.a, req.b, [r for r in req.refs if r not in req.runs], max(1.0, req.k),
                           max(1, req.persist), req.event)
    skipped: Dict[str, int] = {}
    for x in items:
        if x.get("skip"):
            skipped[x["skip"]] = skipped.get(x["skip"], 0) + 1
    compared = _compared(src, req, items, given) if req.compare else None
    return {"items": items, "base": base, "noRoom": no_room, **more, "weights": WEIGHTS, "skipped": skipped, "compared": compared}


# ------------------------------------------------------------------ Where they parted (/api/divergence)
@dataclass
class PartedRequest:
    runsA: List[str]
    runsB: List[str]
    align: str = "start"
    state: Optional[str] = None
    stateAt: Optional[float] = None
    alignSignal: Optional[str] = None
    shiftBy: Optional[float] = None
    range: str = "whole"
    t0: Optional[float] = None
    t1: Optional[float] = None
    event: Optional[float] = None
    signals: List[str] = field(default_factory=list)
    k: float = 4.0
    floor: float = 0.0
    persist: int = 3
    cols: int = 400
    spark: int = 120
    reference: str = "A"


_CLOCK = re.compile(r"time|date|clock|stamp|^t$|^ts$|^secs?$|^seconds?$|\[(?:s|ms|us|µs|ns|sec)\]", re.I)


def tables(src: Source, rids: List[str], who: str) -> None:
    """M8: refuse a file that is a table of results, not a recording - its column read as the time is not named as a
    time and either names the runs (a run id, as Sweeps tells an id column: svcore/sweep/columns.py) or repeats its
    value in most rows (a parameter of the runs: Kp 0.5 in 100 rows). A recording's clock does neither, nor does one
    named as a time (whole seconds written at 10 Hz); a row number (index, row) is a recording's sample count.
    Duplicates as the data-quality check counts them (svcore/quality.py)."""
    from svcore.quality import time_quality
    from svcore.sweep.columns import _ID_NAME
    for rid in rids:
        col = src.clock(rid)
        if not col or _CLOCK.search(col):
            continue
        why = ""
        if _ID_NAME.search(col) and not _ROW.fullmatch(col.strip()):
            why = "numbers the runs (a run id)"
        else:
            first = next(iter(src.signals(rid) or {}), None)
            if first is None:
                continue
            q = time_quality(np.asarray(src.signal(f"{rid}/{first}")[0], dtype=np.float64))
            if q["n"] >= 10 and q["duplicates"] > 0.5 * q["n"]:
                why = f"repeats its value in {100 * q['duplicates'] / q['n']:.0f} % of the rows"
        if why:
            raise RequestError(f"{who} looks like a table of results, not a recording: its column '{col}', read as the "
                               f"time, {why} (one row per run?). This compares recordings over time. Open the table in "
                               "Sweeps, or on the command line: signalviewer-cli why TABLE --result COLUMN, "
                               "signalviewer-cli sweep TABLE.")


_ROW = re.compile(r"(?i)#|index|idx|row|rows|sample|samples|n")


Side = Dict[str, Tuple[str, ...]]      # name -> the signal ids it is read from (one; several: parts of one recording in time)


def _side(src: Source, rids: List[str], who: str) -> Tuple[Side, Dict[str, dict]]:
    """One side of the comparison: each name with the signal id(s) it is read from, and its state texts - every file's
    names read once (W1, S1). A joined recording (`src.parts`) is read through its files, whatever of them the list
    also names; a name in one file only is read where it is (through the joined recording when there is one: the ids
    the screen shows). A name in several files: parts of one recording in time (their spans do not overlap) are ONE
    series, the parts one after another; files over the same time hold different signals of that name - read as
    the joined recording names them ("nav.lat", "gps.lat"), refused when no joined recording names them."""
    listed = set(rids)
    holders: Dict[str, List[Tuple[str, str]]] = {}
    texts: Dict[str, dict] = {}
    files: Dict[str, Dict[str, Optional[dict]]] = {}
    for rid in rids:
        parts = src.parts(rid)
        covered = any(rid in src.parts(g) for g in listed if g != rid)   # a file its listed joined recording reads
        for f in ([] if covered else parts or [rid]):
            if f in files:
                continue
            have = src.signals(f)
            if have is None:
                raise RequestError("One of the chosen files is no longer open. Choose the runs again.", 404)
            files[f] = have
            for n, lab in have.items():
                holders.setdefault(n, []).append((rid, f))
                if lab:
                    texts.setdefault(n, {})
                    for c, x in lab.items():
                        texts[n].setdefault(c, x)
    out: Side = {}
    for n, hs in holders.items():
        if len(hs) == 1:
            owner, f = hs[0]
            out[n] = (f"{owner}/{n}",)
            continue
        spans = sorted((src.span(f) or (0.0, 0.0), owner, f) for owner, f in hs)
        if all(spans[i][0][0] >= spans[i - 1][0][1] for i in range(1, len(spans))):
            out[n] = tuple(f"{f}/{n}" for _, _, f in spans)
            continue
        owner = hs[0][0]
        named = [g for g in (src.signals(owner) or {}) if g.endswith("." + n) and g not in holders] if owner != hs[0][1] else []
        if len(named) != len(hs) or any(o != owner for o, _ in hs):
            raise RequestError(f"{len(hs)} of {who}'s files have a signal '{n}' over the same time - which one is "
                               f"{who}'s? Choose one of the files, or join them as one recording (These are one "
                               "recording) so each is named by its part.")
        for g in named:
            out[g] = (f"{owner}/{g}",)
            if n in texts:
                texts[g] = texts[n]
    return out, texts


def _read(src: Source, sids: Tuple[str, ...]) -> Tuple[np.ndarray, np.ndarray]:
    """A name's series: its one signal, or its parts in time one after another (each as shown: its offset applied)."""
    if len(sids) == 1:
        return src.signal(sids[0])
    got = [src.signal(s) for s in sids]
    return (np.concatenate([np.asarray(t, dtype=np.float64) for t, _ in got]),
            np.concatenate([np.asarray(y, dtype=np.float64) for _, y in got]))


def _version(src: Source, sids: Tuple[str, ...]):
    vs = tuple(src.version(s) for s in sids)
    return None if any(v is None for v in vs) else vs if len(vs) > 1 else vs[0]


def _unit(name: str) -> Optional[str]:
    from svcore.naming import without_unit
    bare = without_unit(name)
    return name[len(bare):].strip()[1:-1].strip() or None if bare != name else None


def _key(name: str) -> str:
    """U3: what makes two names the same signal across files - the app's notion (svcore/naming.py `without_unit`,
    the page's sameSignalKey: "Roll" for "Roll [deg]"), and a level of a name written with either separator a
    container uses ("BARO/alt" in an HDF5 group, "BARO.alt" in a CSV)."""
    from svcore.naming import without_unit
    return without_unit(name).replace("/", ".")


def _angle_units(src: Source, paired: List[Tuple[str, str, str]], apart: List[Tuple[str, str]], a_side: Side,
                 b_side: Side) -> Tuple[List[Tuple[str, str, str]], List[Tuple[str, str]]]:
    """N-M8: a pair named apart from a unit whose unit is an angle's on one side only ("pitch [deg]" against "pitch"),
    and whose values are spread 180 / pi times wider on one side: the other side holds the other angle unit (radians
    against degrees) - left apart with the pairs whose units differ, never compared as numbers of one unit."""
    from svcore.compare import _ANGLE_UNITS
    keep, out = [], list(apart)
    for p, x, y in paired:
        ux, uy = (_unit(x) or "").lower(), (_unit(y) or "").lower()
        if x == y or bool(ux) == bool(uy) or (ux or uy) not in _ANGLE_UNITS:
            keep.append((p, x, y))
            continue
        try:
            sx, sy = (float(np.subtract(*np.nanpercentile(np.asarray(_read(src, side[n])[1], dtype=np.float64), [95, 5])))
                      for side, n in ((a_side, x), (b_side, y)))
        except (KeyError, ValueError, TypeError):
            keep.append((p, x, y))
            continue
        per = _ANGLE_UNITS[ux or uy]
        ratio = (sx / sy if ux else sy / sx) if min(sx, sy) > 0 else 0.0     # the unit's side over the bare one
        other = 360.0 / per if per == 2 * np.pi else 2 * np.pi / per          # what the bare side would be in
        if ratio and 0.75 < ratio * other < 1.33 and abs(ratio - 1) > 0.5:
            out.append((x, y))
        else:
            keep.append((p, x, y))
    return keep, out


def pair_names(a: List[str], b: List[str]) -> Tuple[List[Tuple[str, str, str]], List[Tuple[str, str]]]:
    """U3: the names of A and B that are the same signal - [(the pair's name, A's name, B's name)] in A's order - and the
    pairs left apart because their units differ [(A's, B's)] (numbers of different units are not compared). The same
    name first; then the same name apart from its unit or separator, when that is one name on each side. The pair is
    named by the one that carries its unit."""
    inb = set(b)
    rest_a, rest_b = [n for n in a if n not in inb], [n for n in b if n not in set(a)]
    ka, kb = Counter(_key(n) for n in rest_a), Counter(_key(n) for n in rest_b)
    by_b = {_key(n): n for n in rest_b if kb[_key(n)] == 1}
    loose: Dict[str, str] = {}
    apart: List[Tuple[str, str]] = []
    for n in rest_a:
        m = by_b.get(_key(n)) if ka[_key(n)] == 1 else None
        if m is None:
            continue
        ua, ub = _unit(n), _unit(m)
        if ua and ub and ua.replace(" ", "") != ub.replace(" ", ""):
            apart.append((n, m))
        else:
            loose[n] = m
    out = []
    for n in a:
        if n in inb:
            out.append((n, n, n))
        elif n in loose:
            m = loose[n]
            out.append((m if _unit(m) and not _unit(n) else n, n, m))
    return out, apart


def few_shared(na: int, nb: int, both: int) -> bool:
    """Two recordings that share few signal names are probably not runs of one system (the owner's decision, finding
    22): under half of the smaller side's names in common - the Join question's own test of "runs of one system"
    (frontend recGroups.ts looksLikeRuns: shared >= 0.5 of the smaller set). The analysis still runs; the answer says it."""
    return both < 0.5 * min(na, nb)


def _span(src: Source, rids: List[str]) -> Tuple[float, float]:
    """Where a recording starts and ends as shown (its time offset applied)."""
    got = [s for s in (src.span(r) for r in rids) if s is not None]
    if not got:
        raise RequestError("A chosen file has no samples.")
    return min(s[0] for s in got), max(s[1] for s in got)


def _shift(src: Source, req: PartedRequest, a_names: Side, b_names: Side, common: List[str],
           paired: List[Tuple[str, str, str]]) -> dict:
    """How A is lined up with B: {shift (A's time = B's time + shift), and what it came from}."""
    from svcore.compare import auto_shift
    from svcore.firstchange import compare_shift, uninformative
    (sa, _), (sb, _) = _span(src, req.runsA), _span(src, req.runsB)
    if req.align == "state":
        if not req.state:
            raise RequestError("Choose the state signal both runs are counted from.")
        at = req.stateAt if req.stateAt is not None else (req.t0 if req.range == "span" else req.event if req.range == "event" else None)
        eb, vb, lb = state_enters(src, req.runsB, req.state, at=at if at is not None else sb)
        ea, _, _ = state_enters(src, req.runsA, req.state, value=vb, label=lb)
        # B holds the moment; A is the one moved: compare_shift's "event" recording is B
        s = compare_shift("state", at if at is not None else sb, sb, sa, eb, ea)
        if s is None:
            raise RequestError(f"The runs cannot be lined up on {req.state}: one of them never enters the state B is in there.")
        return {"shift": s, "state": {"name": req.state, "value": vb, "text": lb}}
    if req.align == "shift":                     # IV10: a given shift (the one found by itself, Line up by ...)
        if req.shiftBy is None or not np.isfinite(req.shiftBy):
            raise RequestError("Line up by a shift: give the shift (A's time = B's time + shift, in seconds).")
        return {"shift": float(req.shiftBy)}
    s0 = float(compare_shift("aligned" if req.align == "aligned" else "start", sb, sb, sa) or 0.0)
    if s0 and req.align != "aligned" and abs(s0) <= _step(src, a_names, common) + _step(src, b_names, common):
        # W6: where a recording starts is known to within its sampling - the first sample falls anywhere in the first
        # interval (a slow message, an event-driven log never start at the same phase). Starts closer than that are
        # the same start: moving a run by the phase of its first sample would make every signal part there.
        s0 = 0.0
    if req.align != "auto":
        return {"shift": s0}
    pick = req.alignSignal
    if pick is None:
        for n in common:
            tb, yb = _read(src, b_names[n])
            if len(tb) > 2 and uninformative(np.asarray(tb, float), np.asarray(yb, float), float(tb[0]), float(tb[-1])) is None:
                pick = n
                break
    pick = next((p for p, x, y in paired if pick in (p, x, y)), None) if pick is not None else None
    if pick is None:
        raise RequestError("Choose a signal both runs have, to line them up by.")
    ta, ya = _read(src, a_names[pick])
    tb, yb = _read(src, b_names[pick])
    # auto_shift: what to ADD to A (on the start-lined clock) to match B
    s = auto_shift((np.asarray(tb), np.asarray(yb)), (np.asarray(ta) - s0, np.asarray(ya)))
    return {"shift": s0 - s, "alignSignal": pick}


def _step(src: Source, side: Side, names: List[str]) -> float:
    """A recording's sample interval - its fastest signal's mean (the one its start is read from)."""
    best = np.inf
    for n in names:
        t = np.asarray(_read(src, side[n])[0], dtype=np.float64)
        if len(t) > 1 and t[-1] > t[0]:
            best = min(best, float(t[-1] - t[0]) / (len(t) - 1))
    return best if np.isfinite(best) else 0.0


def where_parted(src: Source, req: PartedRequest) -> dict:
    """Where two runs parted - the signals ranked by when A - B left its threshold (candidates, not causes): the answer
    of /api/divergence."""
    from svcore.divergence import heat_again
    from svcore.divergence_story import story
    from svcore.parted_answer import answer
    if req.align not in ALIGNS:
        raise RequestError(f"Line up: one of {', '.join(ALIGNS)}.")
    if req.range not in RANGES:
        raise RequestError(f"Range: one of {', '.join(RANGES)}.")
    if not req.runsA or not req.runsB:
        raise RequestError("Choose two runs to compare.")
    tables(src, req.runsA, "A")
    tables(src, req.runsB, "B")
    a_side, a_texts = _side(src, req.runsA, "A")
    b_side, b_texts = _side(src, req.runsB, "B")
    paired, apart = pair_names(list(a_side), list(b_side))
    paired, apart = _angle_units(src, paired, apart, a_side, b_side)
    # keyed by the pair's name from here on: each side's signal ids of it (its own name in its file)
    a_names: Side = {p: a_side[x] for p, x, _ in paired}
    b_names: Side = {p: b_side[y] for p, _, y in paired}
    both = [p for p, _, _ in paired]
    asked = set(req.signals)
    common = [p for p, x, y in paired if not asked or {p, x, y} & asked]
    if not both:
        raise RequestError(no_common(list(a_side), list(b_side), apart))
    if not common:
        raise RequestError(f"None of the signals asked is in both runs ({', '.join(req.signals[:5])}). "
                           f"Both have {_few(both)}: ask for some of those.")
    lined = _shift(src, req, a_names, b_names, common, paired)
    shift = float(lined["shift"])
    (sa, ea), (sb, eb) = _span(src, req.runsA), _span(src, req.runsB)
    lo, hi = max(sb, sa - shift), min(eb, ea - shift)
    if hi <= lo:
        raise RequestError("Lined up this way the runs do not overlap in time. Try another way of lining them up.")
    span0 = None
    if req.range == "span":
        if req.t0 is None or req.t1 is None or req.t1 <= req.t0:
            raise RequestError("Put both cursors around the span (the second after the first).")
        r0, r1, span0 = max(lo, req.t0), min(hi, req.t1), max(lo, req.t0)
    elif req.range == "event":
        if req.event is None:
            raise RequestError("Mark the moment in run B first.")
        if not lo < req.event <= hi:          # never silently the whole run (an event at 500 s of a 40 s run)
            raise RequestError(f"The moment {req.event:g} s is outside the time both runs cover ({lo:.6g} .. {hi:.6g} s on B's clock). "
                               "Mark a moment inside it.")
        r0, r1 = lo, req.event
    else:
        r0, r1 = lo, hi
    if r1 <= r0:
        raise RequestError(f"The range is outside the time both runs cover ({lo:.6g} .. {hi:.6g} s on B's clock). "
                           "Choose a span inside it.")

    own = {p: (x, y) for p, x, y in paired}
    labels = {n: (a_texts.get(own[n][0]) or {}, b_texts.get(own[n][1]) or {}) for n in common}

    told_labels = dict(labels)                                # as the files give them (`pairs` replaces a state's)

    def pairs(at: float, names: List[str], labs: Dict[str, Tuple[dict, dict]]):
        """(name, A on B's clock - lined up by `at`, B) of these names; `labs` gets a state's texts in common."""
        from svcore.divergence import by_text
        on_b: Dict[int, Tuple[np.ndarray, np.ndarray]] = {}   # A's time on B's clock, once per time vector (IV perf)
        for n in names:
            try:
                ta, ya = _read(src, a_names[n])
                tb, yb = _read(src, b_names[n])
            except (KeyError, ValueError):
                continue
            la, lb = told_labels[n]
            if la or lb:                                # a state with texts: compared by its texts, not its codes
                # W2: either side's text map labels both - a code one file leaves without a text (a sim's numeric
                # mode, a file written back as codes) reads as the other's text of that code; two texts of one
                # code are a real difference (each side's own map first)
                ya, yb, both_texts = by_text(np.asarray(ya, dtype=np.float64), {**lb, **la},
                                             np.asarray(yb, dtype=np.float64), {**la, **lb})
                labs[n] = (both_texts, both_texts)
            # the signals of one file share their time vector: one copy of it moved, not one per signal (300
            # signals of a million samples: 2.4 GB)
            if id(ta) not in on_b:
                on_b[id(ta)] = (ta, np.asarray(ta, dtype=np.float64) - at)
            yield n, (on_b[id(ta)][1], ya), (tb, yb)
    if req.reference not in ("A", "B"):
        raise RequestError("Reference: A or B - the run that is fine.")
    k, floor, persist = max(0.5, req.k), min(max(0.0, req.floor), 1.0), max(1, req.persist)
    cols = min(max(req.cols, 1), 4000)
    got = list(pairs(shift, common, labels))
    kinds: Dict[str, Tuple[Optional[str], Optional[str]]] = {}
    prepared = _kept(src, a_names, b_names, shift, labels, kinds)
    # IV perf: the same question but the heat map's width (a resize): the answer kept, its heat rows made again
    ask = _asked(src, req, a_names, b_names, both)
    kept = CACHE.get(ask) if ask else None
    if kept is not None:
        out = pickle.loads(kept[0])
        if kept[1] != cols:
            by = {n: (a, b) for n, a, b in got}
            for key in ("ranked", "already", "same"):
                for x in out[key]:
                    if "heat" in x and x["name"] in by:
                        x["heat"] = heat_again(prepared(x["name"], *by[x["name"]]), *by[x["name"]], x["name"], k, floor, (r0, r1, cols))
            out["cols"] = cols
            blob = pickle.dumps(out)
            CACHE.put(ask, (blob, cols), "parted", nbytes=len(blob))
        return out
    # IV perf: the judged pairs do not depend on which run is the reference - only the story does: kept apart, so
    # switching it tells the story again and judges nothing again
    judged = _asked(src, req, a_names, b_names, both, drop="reference")
    hit = CACHE.get(judged) if judged else None
    if hit is not None:
        res, ts, told_kinds = pickle.loads(hit)
        kinds.update(told_kinds)                      # what `inputs` would otherwise read again
    else:
        res, ts = _judged(src, req, got, prepared, a_names, b_names, told_labels, pairs, shift, r0, r1, span0, k, floor,
                          persist, cols)
        if judged:
            blob = pickle.dumps((res, ts, kinds))         # before the story marks the ranked items
            CACHE.put(judged, blob, "parted", nbytes=len(blob))
    states = {n for n in common if labels[n][0] or labels[n][1]
              or any(src.discrete(s) for s in a_names[n] + b_names[n])}
    told = story(got, res, r0, r1, reference=req.reference, persist=persist, labels=labels, states=states,
                 ends={"A": ea - shift, "B": eb}, k=k, floor=floor)
    if ts:
        line = {"t": float(r0), "kind": "shift", "signals": ts["signals"], "brief": True,
                **{key: ts[key] for key in ("later", "uncertainty", "explains", "partedWith", "partedWithout", "first",
                                            "groups", "drift") if key in ts}}
        # said once: where to look first when it explains every parting (the account below it is then the shift's,
        # not a finding - the screen, the report and the CLI say so in one line); else the account's first line, which
        # the partings after it need
        if ts["explains"] == "all":
            told["lookFirst"] = {**(told.get("lookFirst") or {}), "shift": line}
        else:
            told["story"] = [line] + list(told.get("story") or [])
    given, stamps = inputs(src, both, a_names, b_names, shift, kinds)
    out = {"runsA": req.runsA, "runsB": req.runsB, "align": req.align, **lined, "reference": req.reference,
           **({"timeShift": ts} if ts else {}),
           **told, "inputs": given, **({"stampsDiffer": stamps} if stamps else {}),
           "range": {"kind": req.range, "t0": r0, "t1": r1, "event": req.event,
                     "eventA": req.event + shift if req.event is not None else None},
           "cols": cols, "settings": {"k": k, "floor": floor, "persist": persist}, **res,
           "onlyA": [n for n in a_side if n not in {x for _, x, _ in paired}],
           "onlyB": [n for n in b_side if n not in {y for _, _, y in paired}],
           **({"pairedAs": [{"name": p, "a": x, "b": y} for p, x, y in paired if not x == y]}
              if any(x != y for _, x, y in paired) else {}),
           **({"unitsDiffer": [{"a": x, "b": y} for x, y in apart]} if apart else {}),
           **({"fewShared": {"common": len(both), "a": len(a_side), "b": len(b_side)}}
              if few_shared(len(a_side), len(b_side), len(both)) else {})}
    out["answer"] = answer(out)
    if ask:
        blob = pickle.dumps(out)
        CACHE.put(ask, (blob, cols), "parted", nbytes=len(blob))
    return out


def _judged(src: Source, req: PartedRequest, got: list, prepared, a_names: Side, b_names: Side,
            labels: Dict[str, Tuple[dict, dict]], pairs, shift: float, r0: float, r1: float, span0: Optional[float],
            k: float, floor: float, persist: int, cols: int) -> Tuple[dict, Optional[dict]]:
    """Every pair judged (`divergence`), the attitudes' angle, each item's signal ids, and whether one shift in time
    explains the partings - what does not depend on the reference."""
    from svcore.divergence import divergence
    from svcore.divergence_story import attitude_angles
    res = divergence(got, r0, r1, span0=span0, event=req.event, k=k, floor=floor, persist=persist, cols=cols,
                     spark_n=min(max(req.spark, 8), 2000), prepared=prepared)
    res["range"] = {"t0": r0, "t1": r1}
    attitude_angles(got, res)                     # IV9: the angle between the two runs' attitudes, ranked as a signal
    del res["range"]
    for key in ("ranked", "already", "same"):
        for x in res[key]:
            if x.get("pseudo"):
                x["idA"] = x["idB"] = None
            else:
                x["idA"], x["idB"] = a_names[x["name"]][0], b_names[x["name"]][0]
            if "t" in x:
                x["tA"] = x["t"] + shift
    ts = None
    if res["ranked"] or res["already"]:          # IV10: does one shift in time explain the partings? said, never applied
        ts = time_shift(src, got, res, shift, a_names, b_names, labels, pairs, r0, r1, span0,
                        dict(k=k, floor=floor, persist=persist))
    return res, ts


RECHECK = 16        # IV10: the signals judged again lined up by the shift found - the parted first, then those that stayed
                    # the same and say they are not shifted (they would part: a group); judging one again costs what
                    # reading it did, so bounded whatever the number of signals (`checked` says so)


def time_shift(src: Source, got: list, res: dict, shift: float, a_names: Side, b_names: Side,
               labels: Dict[str, Tuple[dict, dict]], pairs, r0: float, r1: float, span0: Optional[float],
               how: dict) -> Optional[dict]:
    """IV10: whether one shift in time explains the partings (svcore/time_shift.py estimates it from the parted signals
    and some that stayed the same; here the parted ones - and those voters - are judged again lined up by it, kept in
    the memory cache by that lining up so *Line up by* reads nothing again). None when no shift is found, or lined up
    by it fewer than MIN_SUPPORT parted signals come together and the clocks do not drift. The fields: the route's
    docstring (app/routes/divergence.py, `timeShift`)."""
    from svcore.divergence import judge
    from svcore.time_shift import MIN_SUPPORT, VOTERS, estimate
    by = {n: (a, b) for n, a, b in got}
    parted = [x["name"] for x in res["ranked"] + res["already"] if not x.get("pseudo") and x["name"] in by]
    moving = [x["name"] for x in res["same"] if not x.get("pseudo") and x["name"] in by]
    voters = (parted + moving)[:VOTERS]
    est = estimate([(n, *by[n]) for n in voters], r0, r1)
    if est is None:
        return None
    at = shift - est["later"]                    # B later by `later`: A's time = B's time + shift - later
    still_same = {n for g in est["groups"] if not g["shifted"] for n in g["signals"]} - set(parted)
    check = (parted + [n for n in voters if n in still_same])[:RECHECK]
    kinds: Dict[str, Tuple[Optional[str], Optional[str]]] = {}
    prepared = _kept(src, a_names, b_names, at, {n: labels[n] for n in check}, kinds)
    still = []
    for n, a, b in pairs(at, check, {}):
        x = judge(prepared(n, a, b), a, b, n, r0, r1, span0=span0, **how)
        if x["status"] in ("parted", "already"):
            still.append(x)
    still.sort(key=lambda x: x["t"])
    gone = [n for n in check if n in parted and n not in {x["name"] for x in still}]
    # the shift is a finding only when the signals that show it come together lined up by it (signals that merely
    # stop parting in a shorter overlap say nothing about it)
    if len([n for n in gone if n in est["signals"]]) < MIN_SUPPORT and "drift" not in est:
        return None
    # of the signals judged again: how many would part lined up by it, against how many of them part now
    left, now = len(still), min(len(parted), RECHECK)
    out = {"shift": at, "later": est["later"], "uncertainty": est["uncertainty"], "signals": est["signals"],
           "explains": "all" if left == 0 else "some" if left < now else "none",
           "partedWith": left, "partedWithout": len(parted), "cameTogether": gone,
           **({"first": {"name": still[0]["name"], "t": still[0]["t"], "tUncertainty": still[0].get("tUncertainty", 0.0)}}
              if still else {}),
           **({"checked": RECHECK} if len(parted) > RECHECK else {}),
           **({"groups": est["groups"]} if len(est["groups"]) > 1 else {}),
           **({"drift": est["drift"]} if "drift" in est else {})}
    return out


def _asked(src: Source, req: PartedRequest, a_names: Side, b_names: Side,
           both: List[str], drop: str = "cols") -> Optional[tuple]:
    """IV perf: the key of a Where they parted answer whatever its heat map's width - the request but `cols`, and the
    version of every signal the answer reads (each name both runs have: `inputs` reads them all); `drop`
    "reference": of its judged pairs, whatever the reference. None when a version is unknown (not kept)."""
    vs = []
    for n in both:
        va, vb = _version(src, a_names[n]), _version(src, b_names[n])
        if va is None or vb is None:
            return None
        vs.append((n, va, vb))
    asked = {key: tuple(v) if isinstance(v, list) else v for key, v in asdict(req).items() if key != drop}
    return ("parted-answer" if drop == "cols" else "parted-judged", tuple(sorted(asked.items())), tuple(vs))


def _kept(src: Source, a_names: Side, b_names: Side, shift: float,
          labels: Dict[str, Tuple[dict, dict]], kinds: Dict[str, Tuple[Optional[str], Optional[str]]]):
    """IV perf: `divergence`'s `prepared` - what is read of each pair whatever is asked of it (svcore/divergence.py
    `prepare`), kept in the memory cache by both signals' versions and the lining up, so a question asked again (the
    heat map's width, the sensitivity, the range, the reference, Show all) judges it again without reading it again.
    Within the cache's budget: one question keeps at most half of it (300 signals of a million samples do not push
    everything else out, nor themselves). A stopped request stops here, between two signals. `kinds`: filled with
    what `uninformative` said of each pair compared by its values (for `inputs`)."""
    from svcore.divergence import prepare
    from svcore.load_common import check_cancelled
    from svcore.memcache import nbytes_of
    room = [CACHE.limit // 2]

    def prepared(name: str, a, b) -> dict:
        check_cancelled()
        va, vb = _version(src, a_names[name]), _version(src, b_names[name])
        key = ("parted", name, va, vb, shift) if va is not None and vb is not None else None
        p = CACHE.get(key) if key else None
        if p is None:
            p = prepare(a, b, name)
            kept = {k: v for k, v in p.items() if k != "_lined"}     # the lined-up pair is for this judge only
            nb = nbytes_of(kept)
            if key and nb <= room[0]:
                room[0] -= nb
                CACHE.put(key, kept, "parted", nbytes=nb)
        if "kinds" in p and not (labels[name][0] or labels[name][1]):      # a state by its texts: read as values there
            kinds[name] = p["kinds"]
        return p
    return prepared


CALENDAR = {"d", "day", "days", "wk", "week", "weeks", "yr", "year", "years", "date"}


def _record(name: str) -> str:
    """The record a name belongs to ("GPS[0]" of "GPS[0].GWk"; '' for a top-level column)."""
    from svcore.naming import without_unit
    bare = without_unit(name)
    return bare.rsplit(".", 1)[0] if "." in bare else ""


def inputs(src: Source, names: List[str], a_names: Side, b_names: Side, shift: float,
           kinds: Optional[Dict[str, Tuple[Optional[str], Optional[str]]]] = None) -> Tuple[List[dict], List[dict]]:
    """What differs in the inputs: of EVERY name both runs have (whatever signals were asked), the ones constant in
    both with different values - often the parameter that was changed. [{name, a, b}] (the same rule as the analysis'
    `constantDiffers`: svcore/divergence.py `constants`). `kinds`: what `uninformative` said of some pairs already.
    M2: a constant that is part of a time stamp - a whole number in a calendar unit (RMC.date [d]), or in a record
    whose clock or counter moves beside it (GPS[0].GWk beside GPS[0].GMS) - differs between two runs by definition and
    is not an input of the system: returned apart (the second list), said on a line of its own."""
    from svcore.divergence import constants
    from svcore.firstchange import uninformative
    found, ticking = [], set()
    for n in names:
        try:
            ta, ya = _read(src, a_names[n])
            tb, yb = _read(src, b_names[n])
        except (KeyError, ValueError):
            continue
        ta, ya, tb, yb = (np.asarray(x, dtype=np.float64) for x in (ta, ya, tb, yb))
        ta = ta - shift
        if len(ta) < 2 or len(tb) < 2:
            continue
        lo, hi = max(float(ta[0]), float(tb[0])), min(float(ta[-1]), float(tb[-1]))
        if hi <= lo:
            continue
        ka, kb = (kinds or {}).get(n) or (uninformative(ta, ya, lo, hi), uninformative(tb, yb, lo, hi))
        if "counter" in (ka, kb):
            ticking.add(_record(n))
        if not ka == kb == "constant":
            continue
        va, vb = constants(ta, ya, tb, yb, lo)
        if abs(va - vb) > 1e-9 * max(1.0, abs(va), abs(vb)):
            found.append({"name": n, "a": va, "b": vb})
    ticking.discard("")

    def stamp(x: dict) -> bool:
        whole = float(x["a"]).is_integer() and float(x["b"]).is_integer()
        return whole and ((_unit(x["name"]) or "").lower() in CALENDAR or _record(x["name"]) in ticking)
    return [x for x in found if not stamp(x)], [x for x in found if stamp(x)]


def _few(names: List[str], n: int = 5) -> str:
    return ", ".join(names[:n]) + (f", ... ({len(names)} in all)" if len(names) > n else f" ({len(names)})")


_SEP = re.compile(r"[._/:\- ]")


def _affix(names: List[str], end: bool) -> str:
    """What most names start (end: ends) with, up to a separator ("model." of model.lat, model.lon, ..., met_impact.lat):
    the affix at least half of them - and two or more - share; '' when none does (one odd name does not hide it)."""
    cut = []
    for x in names:
        m = [k.start() for k in _SEP.finditer(x)]
        if m and 0 < m[0] < len(x) - 1:
            cut.append(x[m[-1]:] if end else x[:m[0] + 1])
    if not cut:
        return ""
    p, k = Counter(cut).most_common(1)[0]
    return p if k >= max(2, len(names) / 2) else ""


def no_common(a: List[str], b: List[str], apart: Optional[List[Tuple[str, str]]] = None) -> str:
    """Why two runs have no signal in common, and what to do: what each side has, and what differs between names that
    look alike - their units, case, separators, a prefix / suffix (a name map is not supported yet - only said)."""
    msg = (f"The two runs have no signal of the same name: A has {_few(a)}; B has {_few(b)}.")
    alike = ""

    def meet(f) -> bool:
        return bool({f(x) for x in a} & {f(x) for x in b})
    if apart:
        x, y = apart[0]
        alike = f" The names match but their units differ ('{x}' in A, '{y}' in B): numbers of different units are not compared."
    elif meet(lambda x: _key(x).lower()):
        alike = " The names look alike except for upper / lower case."
    elif meet(lambda x: _SEP.sub(".", _key(x)).lower()):
        alike = " The names look alike except for their separators ('.', '_', ':', '-')."
    else:
        for end, word in ((False, "prefix"), (True, "suffix")):
            pa, pb = _affix(a, end), _affix(b, end)
            if not (pa or pb) or pa == pb:
                continue

            def strip(x: str, p: str) -> str:
                return (x[:-len(p)] if x.endswith(p) else x) if end else (x[len(p):] if x.startswith(p) else x)
            if {_key(strip(x, pa)).lower() for x in a} & {_key(strip(x, pb)).lower() for x in b}:
                said = " and ".join(f"'{p}' in {side}" for p, side in ((pa, "A"), (pb, "B")) if p)
                alike = f" The names look alike except for the {word} {said}."
                break
    return (msg + alike + " Signals are paired by name (apart from a unit written in the name, or '/' for '.'): give "
            "them the same names in both files (rename the columns, or write the files with matching names) - pairing "
            "different names (a name map) is not supported yet. Or check that these are the two runs you meant.")
