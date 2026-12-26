"""RG (owner, 2026-12-16): several files that are really ONE recording - a simulation written as one file per part
(the 6-DOF in one, the navigation in another, the control in a third) - joined into one recording, and found by
themselves.

* `link_run` makes the joined recording: a Run whose signals *link* to the members' signals (no copy - the values
  stay in the members; a member read again is followed, since each signal finds its member's current Run when read).
  A name found in two members is given the member's part as a prefix (`nav.lat`, `gps.lat`); the rest keep their
  names, so the chain, the checks and the report find them as in one file.
* `part_labels` names each member by what differs in the file names (mission_6dof / mission_nav -> 6dof, nav).
* `suggest` finds the files that look like one recording (same folder, a common name stem, time spans that overlap,
  few names in common, chain stages that complete each other) and the files that look like *different flights* of
  the same kind (the same signals, another recording).

Pure numpy, no app imports."""
from __future__ import annotations

import os
import re
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np

from svcore.models import Run, Signal

SEP = re.compile(r"[ _\-.]+")
# a column that is a clock, not a quantity: never counts as a name two files share
_TIME = re.compile(r"^(t|time|timestamp|time_s|time_us|timeus|sec|seconds)$", re.I)


class LinkedSignal(Signal):
    """A signal of a joined recording: its values, time, offsets, labels and unit are its member's, read through
    `resolve()` (the member's current Run - a reload gives a new one) each time."""

    def __init__(self, name: str, resolve: Callable[[], Optional[Run]], src: str):
        self._resolve = resolve
        self._src = src
        super().__init__(name=name, data=None)  # type: ignore[arg-type]

    def _sig(self) -> Tuple[Optional[Run], Optional[Signal]]:
        r = self._resolve()
        return (r, r.signals.get(self._src)) if r is not None else (None, None)

    @property  # type: ignore[override]
    def data(self) -> np.ndarray:
        _, s = self._sig()
        return s.data if s is not None else np.array([])

    @data.setter
    def data(self, value: Any) -> None:       # the dataclass __init__ sets it: the values stay the member's
        pass

    @property  # type: ignore[override]
    def time(self) -> Optional[np.ndarray]:
        r, s = self._sig()
        if s is None or r is None:
            return np.array([])
        return s.time if s.time is not None else r.time

    @time.setter
    def time(self, value: Any) -> None:
        pass

    @property  # type: ignore[override]
    def time_offset(self) -> float:
        """The member's own shift (its file's and its signal's); the joined recording's is added by Run."""
        r, s = self._sig()
        return float((r.time_offset or 0.0) + (s.time_offset or 0.0)) if (r is not None and s is not None) else 0.0

    @time_offset.setter
    def time_offset(self, value: Any) -> None:
        pass

    @property  # type: ignore[override]
    def labels(self) -> Optional[Dict[int, str]]:
        _, s = self._sig()
        return s.labels if s is not None else None

    @labels.setter
    def labels(self, value: Any) -> None:
        pass

    @property  # type: ignore[override]
    def unit(self) -> Optional[str]:
        _, s = self._sig()
        return s.unit if s is not None else None

    @unit.setter
    def unit(self, value: Any) -> None:
        pass

    @property  # type: ignore[override]
    def role(self) -> Optional[str]:
        _, s = self._sig()
        return s.role if s is not None else None

    @role.setter
    def role(self, value: Any) -> None:
        pass

    @property
    def loaded(self) -> bool:
        _, s = self._sig()
        return bool(getattr(s, "loaded", True)) if s is not None else True


def _stem(name: str) -> str:
    return os.path.splitext(os.path.basename(name))[0]


def _common(names: Sequence[str]) -> Tuple[str, str]:
    """The common start and end of the names, each cut at a separator (mission_42_6dof, mission_42_nav ->
    "mission_42_", "")."""
    if not names:
        return "", ""
    pre = os.path.commonprefix(list(names))
    suf = os.path.commonprefix([n[::-1] for n in names])[::-1]
    if len(names) > 1:
        shortest = min(len(n) for n in names)
        m = [x.start() for x in SEP.finditer(pre)]
        pre = pre[:m[-1] + 1] if m and pre != names[0] else ("" if len(pre) < shortest else pre)
        m2 = [x.end() for x in SEP.finditer(suf)]
        suf = suf[m2[0] - 1:] if m2 and suf != names[0] else ""
        if suf and not SEP.match(suf[0]):
            suf = ""
    return pre, suf


def stem_of(names: Sequence[str]) -> str:
    """What the names share (their stem) - "" when nothing of at least two letters or digits."""
    stems = [_stem(n) for n in names]
    pre, suf = _common(stems)
    s = (pre + "_" + suf).strip(" _-.") if pre and suf else (pre or suf).strip(" _-.")
    return s if len(re.sub(r"[^0-9a-z]", "", s)) >= 2 else ""


def part_labels(names: Sequence[str]) -> List[str]:
    """Each file's part: its name without what all of them share (mission_6dof, mission_nav -> 6dof, nav); a name
    with nothing of its own is numbered (part1, part2)."""
    stems = [_stem(n) for n in names]
    pre, suf = _common(stems)
    out: List[str] = []
    for i, s in enumerate(stems):
        mid = s[len(pre):len(s) - len(suf) if suf else None].strip(" _-.")
        mid = re.sub(r"[^0-9A-Za-z_]+", "_", mid).strip("_")
        out.append(mid or "part%d" % (i + 1))
    seen: Dict[str, int] = {}
    for i, x in enumerate(out):                         # two parts named alike: numbered
        if x in seen:
            out[i] = "%s%d" % (x, i + 1)
        seen[x] = i
    return out


def link_run(name: str, members: Sequence[Tuple[str, str, Callable[[], Optional[Run]]]], path: str,
             beside: Optional[str] = None) -> Run:
    """The joined recording: `members` = (label, file name, resolve) in order. A signal name in two members is
    `label.name` in each; every other keeps its name."""
    seen: Dict[str, int] = {}
    runs = [m[2]() for m in members]
    for r in runs:
        for n in (r.signals if r is not None else {}):
            seen[n] = seen.get(n, 0) + 1
    run = Run(file_path=path, csv_display_name=name, time=np.array([]))
    run.import_settings = {"format": "group"}
    run.beside = beside
    for (label, _file, resolve), r in zip(members, runs):
        for n in (r.signals if r is not None else {}):
            new = "%s.%s" % (label, n) if seen[n] > 1 else n
            run.signals[new] = LinkedSignal(new, resolve, n)
    refresh(run, runs)
    return run


def refresh(run: Run, runs: Sequence[Optional[Run]]) -> None:
    """The joined recording's span and samples from its members as they are now (a member read again)."""
    live = [r for r in runs if r is not None and len(r.time)]
    if not live:
        run.time = np.array([])
    else:
        # the clock of the member with the most samples, shifted by its own offset: the span shown, the sample count
        big = max(live, key=lambda r: len(r.time))
        t0 = min(float(r.time[0]) + float(r.time_offset or 0) for r in live)
        t1 = max(float(r.time[-1]) + float(r.time_offset or 0) for r in live)
        t = np.asarray(big.time, dtype=float)
        run.time = t + float(big.time_offset or 0) if (big.time_offset or 0) else t
        if run.time[0] > t0 or run.time[-1] < t1:        # another member starts earlier / ends later
            run.time = np.concatenate([[t0], run.time[(run.time > t0) & (run.time < t1)], [t1]])
    run.compute_metadata()


# ---------------------------------------------------------------- finding them

def _span_overlap(a: Dict, b: Dict) -> float:
    lo, hi = max(a["start"], b["start"]), min(a["end"], b["end"])
    short = min(a["end"] - a["start"], b["end"] - b["start"])
    if short <= 0:
        return 1.0 if abs(a["start"] - b["start"]) < 1e-9 else 0.0
    return max(0.0, hi - lo) / short


def _names(f: Dict) -> set:
    return {n for n in f.get("names") or [] if not _TIME.match(n)}


def _shared(a: Dict, b: Dict) -> float:
    """The share of the smaller file's names the other has too."""
    na, nb = _names(a), _names(b)
    if not na or not nb:
        return 0.0
    return len(na & nb) / min(len(na), len(nb))


def _folder(f: Dict) -> str:
    return os.path.dirname(os.path.abspath(f.get("path") or "")) if f.get("path") else ""


def _components(ids: List[str], edges: Dict[str, set]) -> List[List[str]]:
    seen: set = set()
    out = []
    for i in ids:
        if i in seen:
            continue
        stack, comp = [i], []
        while stack:
            x = stack.pop()
            if x in seen:
                continue
            seen.add(x)
            comp.append(x)
            stack += sorted(edges.get(x, ()))
        out.append([j for j in ids if j in comp])
    return out


def suggest(files: Sequence[Dict], overlap: float = 0.8, shared_max: float = 0.3, same_min: float = 0.7) -> Dict[str, Any]:
    """`files`: {id, name, path, start, end, names, stages} per open recording (not joined ones). Returns
    {"groups": [{ids, name, labels, why}], "flights": [[id...]]}: the groups of files that look like ONE recording,
    and the sets of recordings (a group counts as one, by its first member) that look like different flights of the
    same kind."""
    fs = [f for f in files if f.get("names")]
    by_id = {f["id"]: f for f in fs}
    edges: Dict[str, set] = {}
    why: Dict[Tuple[str, str], List[str]] = {}
    ids = [f["id"] for f in fs]
    for i, a in enumerate(fs):
        for b in fs[i + 1:]:
            if _folder(a) != _folder(b):
                continue
            if _span_overlap(a, b) < overlap or _shared(a, b) > shared_max:
                continue
            stem = stem_of([a["name"], b["name"]])
            sa, sb = set(a.get("stages") or ()), set(b.get("stages") or ())
            completes = bool(sa ^ sb) and bool(sa or sb)
            # each whole by itself (both with a model, a navigation, a guidance), or told apart by a number alone and recorded over the same time
            # (shot_17, shot_18): two runs, whatever their names share
            if len(sa & sb) >= 2 or stem and all(x.isdigit() for x in part_labels([a["name"], b["name"]])):
                continue
            if not stem and not completes:
                continue
            # neither a name in common nor a signal both have, or one of them much longer: nothing says they are one recording
            if not stem and (_shared(a, b) == 0 or _span_overlap(a, b) * min(a["end"] - a["start"], b["end"] - b["start"]) < 0.9 * max(a["end"] - a["start"], b["end"] - b["start"])):
                continue
            r = (["names"] if stem else []) + ["time"] + (["stages"] if completes else [])
            edges.setdefault(a["id"], set()).add(b["id"])
            edges.setdefault(b["id"], set()).add(a["id"])
            why[(a["id"], b["id"])] = r
    groups = []
    for comp in _components(ids, edges):
        if len(comp) < 2:
            continue
        # two members alike (two 6-DOF files of two scenarios) cannot be one recording: split by the name stem
        parts = [comp]
        if any(_shared(by_id[x], by_id[y]) >= same_min for k, x in enumerate(comp) for y in comp[k + 1:]):
            parts = _split_by_stem(comp, by_id)
        for c in parts:
            if len(c) < 2:
                continue
            names = [by_id[x]["name"] for x in c]
            reasons = sorted({r for k, x in enumerate(c) for y in c[k + 1:] for r in why.get((x, y), why.get((y, x), []))})
            groups.append({"ids": c, "name": stem_of(names) or "recording", "labels": part_labels(names), "why": reasons})
    # different flights: whole recordings (a group by its members' names together) with the same signals
    joined = {x for g in groups for x in g["ids"]}
    units: List[Tuple[str, set, str]] = [(g["ids"][0], set().union(*(_names(by_id[x]) for x in g["ids"])), "g") for g in groups]
    units += [(f["id"], _names(f), "f") for f in fs if f["id"] not in joined]
    fl: Dict[str, set] = {}
    for i, (ia, na, _) in enumerate(units):
        for ib, nb, _ in units[i + 1:]:
            if na and nb and len(na & nb) / max(len(na | nb), 1) >= same_min:
                fl.setdefault(ia, set()).add(ib)
                fl.setdefault(ib, set()).add(ia)
    flights = [c for c in _components([u[0] for u in units], fl) if len(c) >= 2]
    return {"groups": groups, "flights": flights}


def _split_by_stem(comp: List[str], by_id: Dict[str, Dict]) -> List[List[str]]:
    """Files of several scenarios in one folder (A_6dof, A_nav, B_6dof, B_nav): grouped by what is left of each name
    once the part (6dof, nav) is taken off - the scenario."""
    stems = {x: _stem(by_id[x]["name"]) for x in comp}
    tokens = {x: [t for t in SEP.split(s) if t] for x, s in stems.items()}
    by: Dict[str, List[str]] = {}
    for x in comp:
        # the part's words are those it shares with a file alike (A_6dof and B_6dof share "6dof"); the rest is the scenario
        alike = [y for y in comp if y != x and _shared(by_id[x], by_id[y]) >= 0.7]
        part = set().union(*(set(tokens[x]) & set(tokens[y]) for y in alike)) if alike else set()
        key = "_".join(t for t in tokens[x] if t not in part) or stems[x]
        by.setdefault(key, []).append(x)
    return list(by.values())
