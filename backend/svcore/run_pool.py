"""EV1: the envelope as a pool, and each round takes part of it.

The pool is every parameter set the study's envelope allows: each shared parameter's values (as typed in Columns -
`search.params[p].text`, MATLAB-style `1:1:15, 18` - else its list, else `min:step:max`), linked parameters moving
together (value k of each - `search.params[p].link`, equal counts required), kept only where the conditions on the
inputs hold (`search.constraints`). Each set runs in every table's scenarios (`start.scenarios`; `next.scenarios` may
choose or sample them - svcore/scenarios.py), so runs = sets x the scenario combinations a set runs. (Not `svcore/envelope.py`: that is one signal's Monte-Carlo envelope.)

It is never listed out: a set is a number in a mixed radix (one digit per parameter or linked group, the last
fastest - `itertools.product`'s order), so a pool of 10^9 costs nothing until a round takes from it. A range with
no step is *continuous*: it has no count, and only *spread* samples it.

    count      the sets (and runs) in the envelope; with conditions counted exactly up to CHECK_CAP sets, else
               estimated from a spread sample (said: `estimated`)
    remaining  minus every set proposed in any round
    pick       all · first n · spread n (a Halton sequence over the digits, snapped to the values, duplicates
               skipped, deterministic) · where (an expression over the inputs, checked in chunks, at most
               CHECK_CAP sets checked - said when capped)
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Any, Dict, Iterator, List, Optional, Sequence, Set, Tuple

import numpy as np
import pandas as pd

from svcore import study as studies
from svcore.sweep.derived import DerivedError, row_formula

CHECK_CAP = 5_000_000          # sets checked against a condition / a `where` at most
CHUNK = 200_000                # sets turned into values at a time
HOW = ("all", "first", "spread", "where")


class PoolError(ValueError):
    """The envelope cannot be read or picked from as asked - the message says what to change."""


# ------------------------------------------------------------------ the values as typed

def parse_values(text: str) -> List[Any]:
    """'1, 2, 5, 8:0.1:9' -> [1, 2, 5, 8, 8.1, ..., 9] (start:step:end; start:end = step 1); text stays text.
    The same reading as Columns (`sweeps/setup.ts parseValues`) and the sweep wrapper's."""
    out: List[Any] = []
    for part in (p.strip() for p in re.split(r"[,;]", text or "")):
        if not part:
            continue
        nums = part.split(":")
        if len(nums) in (2, 3) and all(_is_num(x) for x in nums):
            a, s, b = (float(nums[0]), 1.0, float(nums[1])) if len(nums) == 2 else (float(nums[0]), float(nums[1]), float(nums[2]))
            if s == 0 or (b - a) / s < 0:
                raise PoolError(f"'{part}': the step goes away from the end (start:step:end) - turn its sign or swap the ends.")
            n = int((b - a) / s + 1e-9) + 1
            if n > 10_000_000:
                raise PoolError(f"'{part}' is {n:,} values - more than one parameter can hold; use a larger step.")
            out += list(np.round(a + s * np.arange(n), 12))
        else:
            out.append(float(part) if _is_num(part) else part)
    return out


def mistyped(vals: Sequence[Any]) -> bool:
    """Words that are numbers with something left on them: `20, 40x`, `20 m`. (`soft, hard`, `1, 2, auto`, `2stroke` are words.)"""
    words = [v for v in vals if isinstance(v, str)]
    return any(re.match(r"[-+.]?\d[\d.]*\s+\S", w) for w in words) or len(words) < len(vals) and any(w[:1].isdigit() for w in words)


def _is_num(x: str) -> bool:
    try:
        float(x)
        return True
    except ValueError:
        return False


# ------------------------------------------------------------------ the pool

@dataclass
class Axis:
    name: str
    values: Optional[np.ndarray]            # None: a continuous range (lo..hi, no step)
    lo: float = 0.0
    hi: float = 0.0
    link: str = ""
    log: bool = False                       # a continuous range sampled in log (`log a:b`)

    @property
    def count(self) -> Optional[int]:
        return None if self.values is None else len(self.values)


@dataclass
class Pool:
    names: List[str]
    axes: List[Axis]
    digits: List[List[int]]                 # each digit: the axes it moves (one, or a linked group)
    radix: List[Optional[int]]              # values per digit (None: continuous)
    constraints: List[str] = field(default_factory=list)
    combos: int = 1                          # scenario combinations over the tables (runs = sets x combos)
    taken: Set[Tuple] = field(default_factory=set)

    @property
    def continuous(self) -> List[str]:
        return [a.name for a in self.axes if a.values is None]

    @property
    def raw(self) -> Optional[int]:
        """The sets before the conditions (None: a continuous range)."""
        if any(r is None for r in self.radix):
            return None
        return int(math.prod(int(r) for r in self.radix if r is not None)) if self.radix else 0

    # -------------------------------------------------------------- index <-> set
    def digits_of(self, idx: np.ndarray) -> np.ndarray:
        """Indices -> one digit per column (mixed radix, the last fastest)."""
        out = np.zeros((len(idx), len(self.radix)), dtype=np.int64)
        rest = np.asarray(idx, dtype=np.int64).copy()
        for k in range(len(self.radix) - 1, -1, -1):
            r = int(self.radix[k] or 1)
            out[:, k] = rest % r
            rest //= r
        return out

    def index_of(self, dig: np.ndarray) -> np.ndarray:
        idx = np.zeros(len(dig), dtype=np.int64)
        for k, r in enumerate(self.radix):
            idx = idx * int(r or 1) + dig[:, k]
        return idx

    def values_of(self, dig: np.ndarray, u: Optional[np.ndarray] = None) -> pd.DataFrame:
        """Digits -> the parameter values (a continuous axis from u in 0..1, per digit column)."""
        cols: Dict[str, Any] = {}
        for k, axes in enumerate(self.digits):
            for j in axes:
                a = self.axes[j]
                if a.values is None:
                    uu = u[:, k] if u is not None else np.zeros(len(dig))
                    x = a.lo * (a.hi / a.lo) ** uu if a.log and a.lo > 0 and a.hi > 0 else a.lo + uu * (a.hi - a.lo)
                    cols[a.name] = np.round(x, 12)
                else:
                    cols[a.name] = a.values[dig[:, k]]
        return pd.DataFrame(cols, columns=self.names)

    def holds(self, df: pd.DataFrame) -> np.ndarray:
        ok = np.ones(len(df), bool)
        for c in self.constraints:
            try:
                ok &= np.asarray(row_formula(df, c)) != 0
            except DerivedError as e:
                raise PoolError(f"Condition on the inputs '{c}': {e}") from None
        return ok

    def _fresh(self, df: pd.DataFrame) -> np.ndarray:
        if not self.taken:
            return np.ones(len(df), bool)
        keys = [tuple(round(float(x), 12) if isinstance(x, (int, float, np.floating, np.integer)) else x for x in r)
                for r in df.itertuples(index=False, name=None)]
        return np.array([k not in self.taken for k in keys], bool)

    def _chunks(self, start: int = 0) -> Iterator[Tuple[np.ndarray, pd.DataFrame]]:
        raw = self.raw or 0
        for a in range(start, raw, CHUNK):
            idx = np.arange(a, min(raw, a + CHUNK), dtype=np.int64)
            yield idx, self.values_of(self.digits_of(idx))

    # -------------------------------------------------------------- counting
    def count(self) -> Dict[str, Any]:
        """The sets (and runs) in the envelope and how many are left; `estimated` when the conditions were checked
        on a spread sample only (a pool larger than CHECK_CAP)."""
        raw = self.raw
        if raw is None:
            return {"sets": None, "runs": None, "remaining": None, "estimated": False, "raw": None}
        if not self.constraints:
            sets, est = raw, False
        elif raw <= CHECK_CAP:
            sets = sum(int(self.holds(df).sum()) for _, df in self._chunks())
            est = False
        else:
            df = self.values_of(self.digits_of(self._spread_idx(100_000)))
            sets, est = int(round(raw * float(self.holds(df).mean()))), True
        taken = self.taken_inside()
        return {"sets": sets, "runs": sets * self.combos, "remaining": max(0, sets - taken),
                "remaining_runs": max(0, sets - taken) * self.combos, "estimated": est, "raw": raw}

    def taken_inside(self) -> int:
        """MS-1: the sets already proposed that are in the envelope of now. A set run before the envelope was narrowed
        (or moved) is not one of its sets: counted as taken, "not run yet" came out too small."""
        return int(self.inside(list(self.taken)).sum()) if self.taken else 0

    def inside(self, sets: Sequence[Tuple]) -> np.ndarray:
        """Per set (its values in the order of `names`): one of the envelope's."""
        df = pd.DataFrame(list(sets), columns=self.names)
        ok = np.ones(len(df), bool)
        for axes in self.digits:
            at: Optional[np.ndarray] = None            # a linked group: the same position in each of its lists
            for j in axes:
                a = self.axes[j]
                col = df[a.name]
                if a.values is None:
                    x = pd.to_numeric(col, errors="coerce").to_numpy(dtype=float)
                    ok &= (x >= min(a.lo, a.hi) - 1e-12) & (x <= max(a.lo, a.hi) + 1e-12)
                    continue
                where = {_k(v.item() if hasattr(v, "item") else v): i for i, v in enumerate(a.values)}
                pos = np.array([where.get(_k(v), -1) for v in col], dtype=np.int64)
                ok &= pos >= 0
                if at is not None:
                    ok &= pos == at
                at = pos
        if self.constraints and ok.any():
            inside = df[ok]
            ok[np.flatnonzero(ok)] = self.holds(inside)
        return ok

    # -------------------------------------------------------------- picking
    def _spread_idx(self, n: int, skip: int = 0) -> np.ndarray:
        dig, _ = self._halton_digits(n, skip)
        return self.index_of(dig)

    def _halton_digits(self, n: int, skip: int = 0) -> Tuple[np.ndarray, np.ndarray]:
        u = halton(n, len(self.radix), skip)
        dig = np.zeros((n, len(self.radix)), dtype=np.int64)
        for k, r in enumerate(self.radix):
            if r is not None:
                dig[:, k] = np.minimum((u[:, k] * r).astype(np.int64), r - 1)
        return dig, u

    def pick(self, how: str = "first", n: Optional[int] = None, where: str = "") -> Dict[str, Any]:
        """The sets a round takes: {"sets": DataFrame, "checked": k, "capped": bool}. Sets already proposed and
        sets the conditions refuse are never taken."""
        if how not in HOW:
            raise PoolError(f"Take '{how}'? One of: {', '.join(HOW)}.")
        if how != "spread" and self.continuous:
            raise PoolError(f"{', '.join(self.continuous)} has a range with no step (continuous): it has no list of values to "
                            "take 'all', 'first' or 'where' from - give it a step (start:step:end) or take 'spread'.")
        if how in ("first", "spread") and not n:
            raise PoolError(f"Take {how} how many? Give a number of sets.")
        want = int(n) if n else None
        got: List[pd.DataFrame] = []
        have = 0
        checked = 0
        capped = False
        seen: Set[Tuple] = set()
        if how == "spread":
            skip = 0
            batch = max(64, 4 * (want or 0))
            while have < (want or 0) and checked < CHECK_CAP:
                dig, u = self._halton_digits(batch, skip)
                skip += batch
                checked += batch
                df = self.values_of(dig, u)
                keep = self.holds(df) & self._fresh(df)
                for i in np.flatnonzero(keep):
                    key = tuple(df.iloc[i].tolist())
                    if key in seen:
                        continue
                    seen.add(key)
                    got.append(df.iloc[[i]])
                    have += 1
                    if have >= (want or 0):
                        break
                if not self.continuous and skip > 4 * (self.raw or 0) + 1024:
                    break                                  # a small pool: every set seen several times over
            capped = have < (want or 0) and checked >= CHECK_CAP
        else:
            if how == "all" and (self.raw or 0) > CHECK_CAP:
                raise PoolError(f"The envelope holds {(self.raw or 0):,} sets - too many to take all at once; take the first or "
                                "a spread number of them, or 'where' a condition narrows them.")
            for _, df in self._chunks():
                checked += len(df)
                keep = self.holds(df) & self._fresh(df)
                if how == "where" and where.strip():
                    try:
                        keep &= np.asarray(row_formula(df, where)) != 0
                    except DerivedError as e:
                        raise PoolError(f"Take where '{where}': {e}") from None
                part = df[keep]
                if want is not None:
                    part = part.iloc[:want - have]
                got.append(part)
                have += len(part)
                if (want is not None and have >= want) or checked >= CHECK_CAP:
                    capped = checked >= CHECK_CAP and checked < (self.raw or 0) and (want is None or have < want)
                    break
        sets = pd.concat(got, ignore_index=True) if got else pd.DataFrame(columns=self.names)
        return {"sets": sets, "checked": int(checked), "capped": bool(capped)}


def halton(n: int, d: int, skip: int = 0) -> np.ndarray:
    """n points of the Halton sequence in [0, 1)^d (bases the first d primes), from point `skip` + 1."""
    primes = _primes(d)
    out = np.zeros((n, d))
    idx = np.arange(skip + 1, skip + n + 1, dtype=np.int64)
    for k, b in enumerate(primes):
        f, x, i = 1.0, np.zeros(n), idx.copy()
        while np.any(i > 0):
            f /= b
            x += f * (i % b)
            i //= b
        out[:, k] = x
    return out


def _primes(d: int) -> List[int]:
    ps: List[int] = []
    k = 2
    while len(ps) < d:
        if all(k % p for p in ps):
            ps.append(k)
        k += 1
    return ps


# ------------------------------------------------------------------ from a study

def axis_of(name: str, p: studies.SearchParam) -> Axis:
    text = str(p.extra.get("text") or "").strip()
    link = str(p.extra.get("link") or "")
    if text:
        # as Columns reads it (setup.ts paramFromText): a range alone with no step - or `log a:b` - is continuous
        log = bool(re.match(r"(?i)^log\s+", text))
        r = re.sub(r"(?i)^log\s+", "", text).split(":")
        if "," not in text and ";" not in text and all(_is_num(x) for x in r) and (len(r) == 2 or (log and len(r) == 3)):
            return Axis(name, None, float(r[0]), float(r[-1]), link, log)
        vals = parse_values(text)
        return Axis(name, np.array(vals, dtype=float if all(isinstance(v, float) for v in vals) else object), link=link)
    if p.values:
        return Axis(name, np.array(sorted(set(p.values)), float), link=link)
    if p.min is not None and p.max is not None:
        if p.step:
            n = int((float(p.max) - float(p.min)) / float(p.step) + 1e-9) + 1
            return Axis(name, np.round(float(p.min) + float(p.step) * np.arange(n), 12), link=link)
        return Axis(name, None, float(p.min), float(p.max), link, bool(p.log))
    raise PoolError(f"{name} has no values to run yet: type them in Columns (e.g. 1:0.5:10, or 1, 2, 5).")


def taken_sets(s: studies.Study, names: Sequence[str], but: Sequence[int] = (), ran: bool = False) -> Set[Tuple]:
    """Every set proposed in any round (the table's own names mapped back to the shared ones); but: not in these; ran: only what a program ended for."""
    from svcore import launcher
    from svcore.sweeps_common import scenario_names, table_fill, table_only
    out: Set[Tuple] = set()
    own = {t.id: {c: o for o, c in t.rename.items()} for t in s.tables}
    # MS-1: a run made before an input was added has the value the study gives it (`fill`); one made with another
    # value of an input no longer varied (`only`) is not a set of the study
    fill = {t.id: table_fill(t) for t in s.tables}
    only = {t.id: table_only(t) for t in s.tables}
    # MS-2: a set run only before a scenario column was added, whose value then nobody said, was not run as the study is now: it can be chosen again
    asked = {t.id: [c for c in scenario_names(s, t) if c not in fill[t.id]] for t in s.tables}
    out_of = studies.round_choice(s, "left_out")            # B7: a round left out gave nothing - its sets can be run
    for r in s.history:
        if r.round in out_of or r.round in but:
            continue
        did = launcher.ran_to_its_end(s, r) if ran else None
        for p in r.proposals:
            if did is not None and p.run_id not in did:
                continue
            m = own.get(p.table, {})
            if any(p.values.get(m.get(c, c)) is not None and _k(p.values[m.get(c, c)]) != _k(v) for c, v in only.get(p.table, {}).items()):
                continue
            if any(m.get(c, c) not in p.values for c in asked.get(p.table, [])):
                continue
            f = fill.get(p.table, {})
            try:
                key = tuple(_k(p.values[m.get(n, n)] if m.get(n, n) in p.values else f[n]) for n in names)
            except KeyError:
                continue
            out.add(key)
    return out


def _k(v: Any) -> Any:
    return round(float(v), 12) if isinstance(v, (int, float)) else v


def scenario_combos(s: studies.Study) -> int:
    """Runs one set costs over the tables, as the study's `next.scenarios` meets the scenarios (svcore/scenarios.py)."""
    from svcore import scenarios
    return scenarios.per_point(s)


def of_study(s: studies.Study, texts: Optional[Dict[str, str]] = None) -> Pool:
    """The study's envelope as a pool. texts (EV5, a round's envelope by hand): a parameter's values typed anew for
    this round (its link kept); the others as the study has them."""
    from svcore.loop import start_names
    from svcore.sweeps_common import input_limits
    names = start_names(s)
    if not names:
        raise PoolError("The study varies no parameter yet: add one in Columns (its values to run).")
    unknown = sorted(set(texts or {}) - set(names))
    if unknown:
        raise PoolError(f"{', '.join(unknown)}: not a parameter of the study (they are: {', '.join(names)}).")

    def param(n: str) -> studies.SearchParam:
        p = s.search.params.get(n) or studies.SearchParam()
        t = (texts or {}).get(n)
        return studies.SearchParam(extra={"text": str(t), "link": p.extra.get("link", "")}) if t is not None and str(t).strip() else p
    axes = [axis_of(n, param(n)) for n in names]
    groups: Dict[str, List[int]] = {}
    digits: List[List[int]] = []
    for j, a in enumerate(axes):
        if a.link:
            if a.link not in groups:
                groups[a.link] = []
                digits.append(groups[a.link])
            groups[a.link].append(j)
        else:
            digits.append([j])
    radix: List[Optional[int]] = []
    for d in digits:
        counts = {axes[j].count for j in d}
        if len(counts) > 1:
            raise PoolError(f"Linked parameters move together, value k of each: {', '.join(axes[j].name for j in d)} need the "
                            f"same number of values ({', '.join(f'{axes[j].name} {axes[j].count}' for j in d)}).")
        if None in counts and len(d) > 1:
            raise PoolError(f"{', '.join(axes[j].name for j in d)}: a continuous range cannot be linked - give it a step.")
        radix.append(next(iter(counts)))
    pool = Pool(names, axes, digits, radix, [*s.search.constraints, *input_limits(s, names)], scenario_combos(s))
    pool.taken = taken_sets(s, names)
    return pool


def summary(s: studies.Study, preview: int = 0, pick: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """The /api/sweeps/pool answer: the counts, each parameter, the links, and a preview of what a pick would take.
    SX3: a study with design choices counts branch by branch (a parameter of one branch never times another's)."""
    from svcore import branches
    if branches.tree(s) is not None:
        return _summary_branches(s, preview, pick)
    return _summary(s, preview, pick)


def _summary_branches(s: studies.Study, preview: int, pick: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    from svcore import branches
    from svcore.sweep.options import path_label
    parts = []
    for path in branches.all_branches(s):
        parts.append((path, _summary(branches.view(s, path), preview, pick)))
    if not parts:
        return _summary(s, preview, pick)
    add = lambda k: (None if any(p.get(k) is None for _, p in parts) else sum(p[k] for _, p in parts))   # noqa: E731
    out: Dict[str, Any] = {k: add(k) for k in ("sets", "runs", "remaining", "remaining_runs", "not_run_runs", "raw") if k in parts[0][1]}
    out.update({"estimated": any(p.get("estimated") for _, p in parts), "combos": parts[0][1]["combos"],
                "continuous": any(p["continuous"] for _, p in parts), "taken": sum(p["taken"] for _, p in parts),
                "scenarios": parts[0][1].get("scenarios")})
    seen: Dict[str, Dict[str, Any]] = {}
    opts, _ = branches.tree_columns(branches.tree(s))
    for c in sorted(opts):
        vals = {v for path, _ in parts for col, v in path if col == c}
        seen[c] = {"name": c, "count": len(vals), "link": None}
    for _, p in parts:
        for a in p["params"]:
            seen.setdefault(a["name"], a)
    out["params"] = list(seen.values())
    out["branches"] = [{"branch": path_label(path), "sets": p.get("sets"), "runs": p.get("runs")} for path, p in parts]
    if pick:
        out["pick"] = {"sets": sum(p["pick"]["sets"] for _, p in parts), "runs": sum(p["pick"]["runs"] for _, p in parts),
                       "checked": sum(p["pick"]["checked"] for _, p in parts), "capped": any(p["pick"]["capped"] for _, p in parts),
                       "preview": [{**dict(path), **r} for path, p in parts for r in p["pick"]["preview"]][:preview]}
    return out


def _summary(s: studies.Study, preview: int = 0, pick: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    from svcore import launcher
    pool = of_study(s)
    count = pool.count()
    count["not_run_runs"] = count.get("remaining_runs")
    waiting = [r.round for r in s.history if launcher.only_written(s, r)]
    if waiting and count["not_run_runs"] is not None:   # only written, nobody sent them: not chosen again, and not run either
        all_, pool.taken = pool.taken, taken_sets(s, pool.names, waiting)
        count["not_run_runs"] = pool.count()["remaining_runs"]
        pool.taken = all_
    if count["not_run_runs"] is not None:               # ... and those of a round that was stopped before they ran
        ended = {r.round: launcher.ran_to_its_end(s, r) for r in s.history}                      # (one that ended and wrote nothing did run)
        ran = {studies.same_run(p) for r in s.history for p in r.proposals if p.run_id in ended[r.round]}
        cut = {studies.same_run(p): p for r in s.history if r.round not in waiting for p in r.proposals if p.run_id not in ended[r.round]}
        cut = {k: p for k, p in cut.items() if k not in ran}
        if cut:                                         # (of the values typed now: one of a value taken away since is not to be run)
            own = {t.id: {c: o for o, c in t.rename.items()} for t in s.tables}
            count["not_run_runs"] += int(pool.inside([tuple(_k(p.values.get(own.get(p.table, {}).get(n, n))) for n in pool.names) for p in cut.values()]).sum())
    out: Dict[str, Any] = {
        **count, "combos": pool.combos, "continuous": pool.continuous,
        "params": [{"name": a.name, "count": a.count, "link": a.link or None,
                    **({"min": a.lo, "max": a.hi} if a.values is None else {})} for a in pool.axes],
        "taken": len(pool.taken),
        "scenarios": _scenarios(s),
    }
    if pick:
        r = pool.pick(pick.get("how", "first"), pick.get("n"), pick.get("where", ""))
        df = r["sets"]
        out["pick"] = {"sets": int(len(df)), "runs": int(len(df)) * pool.combos, "checked": r["checked"], "capped": r["capped"],
                       "preview": _records(df.head(preview)) if preview else []}
    return out


def _scenarios(s: studies.Study) -> Optional[Dict[str, Any]]:
    """SC: the study's scenario setting and what one set costs (the panel's Scenarios control); None when unreadable."""
    from svcore import scenarios
    from svcore.sweeps_common import StudyError
    try:
        return scenarios.describe(s)
    except (StudyError, ValueError):
        return None


def _records(df: pd.DataFrame) -> List[Dict[str, Any]]:
    return [{k: (v.item() if hasattr(v, "item") else v) for k, v in r.items()} for r in df.to_dict("records")]
