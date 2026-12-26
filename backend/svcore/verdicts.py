"""TM1 (spec docs/dev/SPEC_TEST_METHOD.md, section ★ - agreed by five reviewers): one verdict model for every report.

A *row* is one check judged once:

    {"id", "name", "run", "signal", "kind", "criterion", "measured", "unit", "limit", "margin", "at", "window",
     "rule", "verdict", "basis", "source", "normative", "partial", "reason", "severity"}

- `verdict`: pass / fail / inconclusive / not_evaluated / waived (A1). Worst wins: fail > inconclusive > not_evaluated
  > pass; waived is listed and counted apart.
- `normative` (A2): only a row judged against a *declared* criterion - a requirement in a checks file (basis
  "requirement") or a profile the user wrote / approved (basis "profile") - can fail. Everything the app finds by
  itself (heuristics, its own default thresholds) is an *observation*: shown and counted apart, never a Fail.
- `partial` (A4): the check could judge only part of what it names (a servo with no feedback) - it never adds to pass.

`summary(rows)` is THE one function that counts (A1): the opening's badge, its counts and every table footer are read
from it, so they cannot disagree. `results_doc` is the `<report>.results.json` beside a report: deterministic - the
same inputs and checks file give the same bytes (A11: no time stamps in it).
"""
import hashlib
import json
import math
import os
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from svcore.history import known_as

PASS, FAIL, INCONCLUSIVE, NOT_EVALUATED, WAIVED = "pass", "fail", "inconclusive", "not_evaluated", "waived"
VERDICTS = (FAIL, INCONCLUSIVE, NOT_EVALUATED, PASS, WAIVED)          # worst first
MARK = {PASS: "✔", FAIL: "✖", INCONCLUSIVE: "?", NOT_EVALUATED: "–", WAIVED: "w"}
SCHEMA = 2                        # 2 (TM sign-off): observations "outside" / "inside", events, the report id


def row(name: str, verdict: str, *, run: str = "", signal: str = "", kind: str = "", criterion: str = "",
        measured: Optional[float] = None, unit: str = "", limit: Optional[float] = None, margin: Optional[float] = None,
        at: Optional[float] = None, window: str = "", rule: str = "", basis: Optional[str] = None, source: str = "",
        partial: bool = False, reason: str = "", severity: Optional[int] = None, rid: str = "",
        outside: Optional[Sequence[Optional[float]]] = None) -> Dict[str, Any]:
    """One judged check. `basis` None = an observation (no declared criterion: never a Fail - a fail found by the
    app's own heuristic is said as an observation that something is outside). `outside`: (first, last, seconds) - when a
    failed check was outside its limit (engineer, sign-off round 6: an event spans the time outside, not the worst
    instant); m/s² written one way in the words (the id stays the one of the name as given)."""
    if verdict not in VERDICTS:
        raise ValueError("unknown verdict %r" % verdict)
    normative = basis in ("requirement", "profile")
    if partial and verdict == PASS:                  # A4: a partial check never adds to ✔
        verdict = NOT_EVALUATED
    rid = rid or _id(run, name)
    name, criterion, unit = (x.replace("m/s/s", "m/s²") for x in (name, criterion, unit))
    span = [_num(x) for x in (outside or [])] if verdict == FAIL else []
    first, last = (span + [None, None])[:2]
    if first is not None and at is not None:
        first, last = min(first, float(at)), max(last if last is not None else first, float(at))
    return {"id": rid, "name": name, "run": run, "signal": signal, "kind": kind, "criterion": criterion,
            "measured": _sig(_num(measured)), "unit": unit,
            "first": None if first is None else round(first, 3), "last": None if last is None else round(last, 3),
            "outside_s": round(span[2], 3) if len(span) > 2 and span[2] is not None and first is not None else None, "limit": _sig(_num(limit)), "margin": _sig(_num(margin)), "at": _round3(_num(at)),
            "window": window, "rule": rule, "verdict": verdict, "basis": basis, "source": source, "normative": normative,
            "partial": partial, "reason": reason,
            # A8: severity 1 only from a requirement or profile that declares it - never decided by the app
            "severity": severity if normative else None}


def _round3(x: Optional[float]) -> Optional[float]:
    return None if x is None else round(x, 3)          # a time to the ms (results.json without float noise)


def _num(x: Optional[float]) -> Optional[float]:
    if x is None:
        return None
    f = float(x)
    return f if math.isfinite(f) else None


def _sig(x: Optional[float], n: int = 6) -> Optional[float]:
    """TM sign-off note: results.json's measured values to 6 significant digits - a float32 sample's 17.087825775146484
    is 17.0878 (what the data can say), the same on every machine"""
    if x is None or x == 0:
        return x
    return float("%.*g" % (n, x))


def _id(run: str, name: str) -> str:
    """A stable id (results.json, regression): the run and the check's name, not their order."""
    return hashlib.sha1(("%s\x1f%s" % (run, name)).encode("utf-8")).hexdigest()[:10]


def worst(rows: Iterable[Dict[str, Any]]) -> Optional[str]:
    vs = {r["verdict"] for r in rows if r["verdict"] != WAIVED}
    return next((v for v in VERDICTS if v in vs), None)


def summary(rows: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """THE count of a report (A1): normative rows by verdict, partial among the not evaluated, waived apart, observations
    apart; `state` - the badge: fail / inconclusive / not_evaluated / pass, or findings_only when nothing was declared."""
    norm = [r for r in rows if r["normative"]]
    obs = [r for r in rows if not r["normative"]]
    counts = {v: sum(r["verdict"] == v for r in norm) for v in VERDICTS}
    state = worst(norm) or "findings_only"
    return {"state": state, "counts": counts, "partial": sum(r["partial"] for r in norm), "total": len(norm),
            "evaluated": counts[PASS] + counts[FAIL], "observations": len(obs),
            "observations_outside": sum(r["verdict"] == FAIL for r in obs)}


# ------------------------------------------------------------------------------------------------ sources -> rows

_UNITS = {"overshoot": "%", "settle": "s", "rise": "s"}     # the measured value's unit when the file names none
_REQ_VERDICT = {"pass": PASS, "fail": FAIL, "skipped": NOT_EVALUATED, "error": NOT_EVALUATED}


def from_requirements(results: Sequence[Dict[str, Any]], checks: Sequence[Dict[str, Any]], run: str,
                      source: str, basis: Optional[str] = "requirement") -> List[Dict[str, Any]]:
    """The rows of one run's checks file (app/checks.py run_checks results, in the file's order). `source` names the
    file and its revision ("checks.json a1b2c3d4"). A check the file marks `"waived": "<reason>"` is listed, not judged.
    `basis`: "profile" for a profile's checks the user chose (TM4), None for a guessed profile's (observations)."""
    out = []
    for k, r in enumerate(results):
        c = checks[k] if k < len(checks) else {}
        v = _REQ_VERDICT.get(str(r.get("judged", r.get("status"))), NOT_EVALUATED)
        if c.get("waived"):
            v = WAIVED
        kind = r.get("kind") or c.get("kind") or "range"
        lo, hi = r.get("lo"), r.get("hi")
        measured, limit, margin = _req_numbers(r, kind, lo, hi)
        out.append(row(r.get("name") or "", v, run=run, signal=r.get("signal") or c.get("signal") or "", kind=kind,
                       criterion=criterion_of(c, r), measured=measured, unit=r.get("unit") or c.get("unit") or _UNITS.get(kind, ""),
                       limit=limit, margin=margin, at=r.get("worstT", r.get("at", r.get("first", r.get("closestT")))),
                       window=r.get("window") or "", rule=_rule(kind), basis=basis, source=source,
                       reason=(r.get("message") or "") if v in (NOT_EVALUATED, WAIVED) and not c.get("waived") else
                       (str(c.get("waived")) if c.get("waived") else ""),
                       severity=c.get("severity"), outside=(r.get("first"), r.get("last"), r.get("timeOutside")),
                       # a stable id in every language: the file's own id, else the name as written / the profile's role
                       rid=str(c.get("id") or _id(run, str(c.get("_key") or c.get("_name") or r.get("name") or "")))))
    return out


def _req_numbers(r: Dict[str, Any], kind: str, lo, hi):
    """What was measured, what it may be, and the margin (positive = inside) of a requirement's result."""
    if kind == "range":
        # TM sign-off note: "|pitch| at most 45" is one limit, 45 - not "-45" when the nearer side is the lower one
        sym = lo is not None and hi is not None and float(hi) > 0 and abs(float(lo) + float(hi)) <= 1e-9 * float(hi)
        if r.get("judged", r.get("status")) == "fail" and r.get("worst") is not None:
            w = float(r["worst"])                          # how far outside the violated limit (signed: + above)
            lim = hi if w > 0 else lo
            if sym:
                return float(hi) + abs(w), hi, -abs(w)
            return (None if lim is None else float(lim) + w), lim, -abs(w)
        if r.get("closest") is not None:                 # a pass: the sample nearest a limit and the room left
            if sym:
                return abs(float(r["closest"])), hi, float(r.get("margin") or 0.0)
            return float(r["closest"]), (hi if r.get("near") == "hi" else lo), float(r.get("margin") or 0.0)
        return None, hi if hi is not None else lo, None
    v, lim = r.get("value"), r.get("limit")
    if v is None or lim is None:
        return v, lim, None
    # settle / rise / overshoot / sserror / rate / track: the measured value may be at most the limit
    return v, lim, float(lim) - float(v)


def _rule(kind: str) -> str:
    """How the check is evaluated (A3: any sample vs sustained) - the drill-down says it."""
    return {"range": "every sample in the window", "rate": "every sample in the window", "track": "every sample in the window",
            "settle": "from the step until it stays inside its band", "overshoot": "the peak after the step", "rise": "10 % to 90 % of the step",
            "sserror": "the mean of the last part of the window", "order": "the first moment of each"}.get(kind, "")


def criterion_of(c: Dict[str, Any], r: Optional[Dict[str, Any]] = None) -> str:
    """A requirement as a short criterion ("Roll ∈ [-30, 30]", "overshoot ≤ 10 %")."""
    kind = c.get("kind", "range")
    sig = str(c.get("signal") or "")
    if kind == "range":
        lo, hi = c.get("lo"), c.get("hi")
        if lo is not None and hi is not None:
            return "%s ∈ [%s, %s]" % (sig, fmt(lo), fmt(hi))
        return "%s %s %s" % (sig, "≤" if hi is not None else "≥", fmt(hi if hi is not None else lo))
    lim = (r or {}).get("limit")
    word = {"settle": "settling time ≤ %s s", "overshoot": "overshoot ≤ %s %%", "rise": "rise time ≤ %s s",
            "sserror": "steady-state error ≤ %s", "rate": "|rate| ≤ %s /s", "track": "|error| ≤ %s"}.get(kind)
    if word and lim is not None:
        return "%s %s" % (sig, word % fmt(lim))
    return "%s %s" % (sig, kind)


_HEALTH = {"ok": PASS, "warning": FAIL, "error": FAIL}


def from_health(findings: Sequence[Dict[str, Any]], run: str, say) -> List[Dict[str, Any]]:
    """The automatic check's findings (app/reportparts_health.findings). Its thresholds are the app's - observations
    (A2); a rule of the user's own check profile is declared by the user: normative, basis "profile". `say(f)` is the
    finding's sentence."""
    out = []
    for f in findings:
        if f.get("ignored"):
            continue
        code = f.get("code") or ""
        if code == "rule":
            req = f.get("req") or {}
            v = _REQ_VERDICT.get(str(req.get("status")), NOT_EVALUATED)
            out.append(row(f["vals"].get("name") or code, v, run=run, signal=(f.get("signals") or [""])[0], kind="range",
                           criterion=f["vals"].get("name") or "", at=req.get("worstT", req.get("first")),
                           outside=(req.get("first"), req.get("last"), req.get("timeOutside")),
                           basis="profile", source="profile %s" % f["vals"].get("profile", ""),
                           reason=req.get("message") or "" if v == NOT_EVALUATED else "", rid=_id(run, "rule:" + code + (f["vals"].get("name") or ""))))
            continue
        v = _HEALTH.get(str(f.get("level")), PASS)
        out.append(row(say(f), v, run=run, signal=",".join(f.get("signals") or []), kind=code, at=f.get("t"),
                       source="automatic check", rid=_id(run, "health:" + known_as(code) + ",".join(f.get("signals") or []))))
    return out


# ------------------------------------------------------------------------------------------------ numbers (A9)

def fmt(v: Any, sig: int = 4) -> str:
    """A number for a verdict row: about `sig` significant digits, never an exponent for an everyday size."""
    if v is None:
        return "—"
    if isinstance(v, str):
        return v
    f = float(v)
    if not math.isfinite(f):
        return "—"
    if f == int(f) and abs(f) < 1e15:
        return str(int(f))
    a = abs(f)
    d = max(0, sig - 1 - int(math.floor(math.log10(a))))
    if d > 12:
        return "%.*g" % (sig, f)                 # a genuinely tiny value (1e-13 s): its digits, not 0.000000000000
    s = "%.*f" % (d, f)
    return s.rstrip("0").rstrip(".") if "." in s else s


def fmt_row(values: Sequence[Any], sig: int = 4) -> List[str]:
    """A9: the numbers of one row in one unit (a signal's min / max / mean / std, a pair's errors): each in `sig`
    significant digits, and a value below the row's own resolution - under the `sig`-th digit of its largest value (a mean
    of -4.7e-09 next to a max of 107) - reads as 0: never an exponent."""
    nums = [abs(float(v)) for v in values if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v))]
    floor = max(nums, default=0.0) * 10.0 ** -sig
    out = []
    for v in values:
        if isinstance(v, str):
            out.append(v)
        elif v is None or isinstance(v, bool) or not math.isfinite(float(v)):
            out.append("—")
        else:
            out.append("0" if abs(float(v)) < floor else fmt(v, sig))
    return out


# ------------------------------------------------------------------------------------------------ results.json (A11)

def file_hash(path: str, n: int = 12) -> Optional[str]:
    """The first `n` hex digits of a file's SHA-256 (None: not a readable file)."""
    try:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()[:n]
    except OSError:
        return None


def configuration(inputs: Sequence[str], app: str, checks: Sequence[str] = (), profile: Optional[Dict[str, str]] = None,
                  settings: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """What a report's verdicts depend on (A11): each input and checks file by name and short hash, the profile, the app
    version, the settings that change a result - and one short hash of all of it for the identity line."""
    ins = [{"name": os.path.basename(p), "sha256": file_hash(p)} for p in inputs]
    chk = [{"name": os.path.basename(p), "sha256": file_hash(p)} for p in checks]
    cfg = {"inputs": ins, "checks": chk, "profile": profile or None, "app": app, "settings": settings or {}}
    cfg["hash"] = hashlib.sha256(json.dumps({k: cfg[k] for k in ("inputs", "checks", "profile", "settings")},
                                            sort_keys=True).encode("utf-8")).hexdigest()[:8]
    return cfg


def results_doc(rows: Sequence[Dict[str, Any]], config: Dict[str, Any], command: str = "") -> Dict[str, Any]:
    """The results file's content: the configuration, the reproduce command, the summary (from `summary`), the rows,
    and the deficiencies (failed normative rows) listed apart - for regression, an archive, an agent."""
    rows = list(rows)
    # A2: an observation is never a pass or a fail in the evidence file - "outside" / "inside" the app's own bounds
    said = [r if r["normative"] else {**r, "verdict": OBS_WORD.get(r["verdict"], r["verdict"])} for r in rows]
    cfg = config.get("hash") or ""
    return {"schema": SCHEMA, "report": {"id": "TR-%s" % cfg, "revision": 1}, "configuration": config, "reproduce": command,
            "summary": summary(rows), "events": events(rows),
            "rows": said, "deficiencies": [r["id"] for r in rows if r["normative"] and r["verdict"] == FAIL]}


OBS_WORD = {FAIL: "outside", PASS: "inside"}


def dumps(doc: Dict[str, Any]) -> str:
    """Deterministic text: keys sorted, one layout - the same inputs give the same bytes."""
    return json.dumps(doc, sort_keys=True, ensure_ascii=False, indent=1) + "\n"


# ------------------------------------------------------------------------------------------------ regression (TM5)

CHANGED = 0.10                    # a margin that moved by more than this share of its limit (or of 1 when the limit is 0)


def _key(r: Dict[str, Any], by_run: bool) -> str:
    """A check's identity across reports: a requirement by its own name; a profile's by its signal (its name holds the
    limit - a limit changed is the same check, moved)."""
    what = r.get("signal") if r.get("basis") == "profile" and r.get("signal") else r["name"]
    return "%s\x1f%s\x1f%s" % (r["run"] if by_run else "", r.get("basis") or "obs", what)


def regression(rows: Sequence[Dict[str, Any]], baseline: Dict[str, Any]) -> Dict[str, Any]:
    """TM5: this report's rows against a baseline results file - what newly fails, what was fixed, what still fails,
    what moved (the margin by more than CHANGED of the limit), what is new and what is gone. Rows match by their check
    (basis and name) - and by run too when both sides have several runs: a new flight is compared with the old one."""
    old = list(baseline.get("rows") or [])
    by_run = len({r["run"] for r in rows}) > 1 and len({r["run"] for r in old}) > 1
    before = {_key(r, by_run): r for r in old if r.get("normative")}
    now = {_key(r, by_run): r for r in rows if r["normative"]}
    out: Dict[str, List[Dict[str, Any]]] = {k: [] for k in ("new_fail", "fixed", "still_fail", "changed", "new", "gone")}
    for k, r in now.items():
        b = before.get(k)
        if b is None:
            out["new"].append({"now": r})
            continue
        was, isn = b.get("verdict"), r["verdict"]
        pair = {"now": r, "before": b}
        if isn == FAIL and was != FAIL:
            out["new_fail"].append(pair)
        elif was == FAIL and isn == PASS:
            out["fixed"].append(pair)
        elif was == FAIL and isn == FAIL:
            out["still_fail"].append(pair)
        elif r["limit"] != b.get("limit"):
            out["changed"].append(pair)                  # the criterion itself changed
        elif r["margin"] is not None and b.get("margin") is not None:
            scale = abs(r["limit"]) if r["limit"] else 1.0
            if abs(r["margin"] - float(b["margin"])) > CHANGED * scale:
                out["changed"].append(pair)
    out["gone"] = [{"before": b} for k, b in before.items() if k not in now]
    cfg = baseline.get("configuration") or {}
    obs_now = sum(1 for r in rows if not r["normative"] and r["verdict"] == FAIL)
    return {**out, "baseline": {"hash": cfg.get("hash"), "app": cfg.get("app"),
                                "inputs": [i.get("name") for i in cfg.get("inputs") or []],
                                "state": (baseline.get("summary") or {}).get("state")},
            "observations": [(baseline.get("summary") or {}).get("observations_outside"), obs_now],
            "counts": {k: len(v) for k, v in out.items()}}


# ------------------------------------------------------------------------------------------------ campaign / comparison (TM7)

CPK_RUNS = 30                     # a process capability only from this many judged runs of one check (C: appendix)


def _judged_rows(rows: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """The rows a campaign or a comparison counts: the normative ones; when there is none, a profile's suggested checks
    (observations - said so) - never the app's free-text findings, whose names change from run to run."""
    rows = [r for r in rows if r.get("kind") != "fidelity"]     # a pair's check (TM6), not one run's
    norm = [r for r in rows if r["normative"]]
    return norm or [r for r in rows if of_profile(r) and r.get("kind") != "health"]


AUTO_SOURCE = "automatic check"   # the `source` of the app's own findings (from_health) - a key, the same in every language


def of_profile(r: Dict[str, Any]) -> bool:
    """A row judged by a profile's limits - chosen (basis "profile") or only suggested (an observation). Decided by what
    the row is, never by its `source` text: that is written in the report's language ("פרופיל drone v1, ..."). The app's
    own findings (`from_health`) carry no criterion; a suggested profile's limit always does."""
    if r.get("basis") == "profile":
        return True
    return r.get("basis") is None and r.get("source") != AUTO_SOURCE and bool(r.get("criterion"))


def runs_summary(rows: Sequence[Dict[str, Any]], runs: Sequence[str]) -> List[Dict[str, Any]]:
    """Each run's own count, from `summary` (one function counts, A1), in the order given."""
    return [{"run": n, **summary([r for r in rows if r["run"] == n])} for n in runs]


def campaign(rows: Sequence[Dict[str, Any]], runs: Sequence[str]) -> Dict[str, Any]:
    """TM7: N runs judged by the same checks. Per check: in how many runs it was judged, passed, failed, its pass rate,
    the worst run (the smallest margin) and whether it is intermittent (passed in some runs, failed in others); a
    one-sided capability index from the margins only with >= CPK_RUNS judged runs. Per run: its own summary. The
    counts are requirement x run, labelled so (A1)."""
    use = _judged_rows(rows)
    normative = any(r["normative"] for r in use)
    by: Dict[str, List[Dict[str, Any]]] = {}
    for r in use:
        by.setdefault(_key(r, False), []).append(r)
    checks = []
    for k, rs in by.items():
        ev = [r for r in rs if r["verdict"] in (PASS, FAIL)]
        npass = sum(r["verdict"] == PASS for r in ev)
        nfail = len(ev) - npass
        with_m = [r for r in ev if r["margin"] is not None]
        w = min(with_m, key=lambda r: r["margin"]) if with_m else (next((r for r in ev if r["verdict"] == FAIL), None))
        cpk = None
        if len(with_m) >= CPK_RUNS:
            ms = [float(r["margin"]) for r in with_m]
            mean = sum(ms) / len(ms)
            sd = math.sqrt(sum((m - mean) ** 2 for m in ms) / (len(ms) - 1))
            cpk = mean / (3 * sd) if sd > 0 else None
        checks.append({"key": k, "name": rs[0]["name"], "criterion": rs[0]["criterion"], "signal": rs[0]["signal"],
                       "unit": unit(rs[0]), "limit": rs[0]["limit"], "basis": rs[0]["basis"], "source": rs[0]["source"],
                       "runs": len(rs), "judged": len(ev), "pass": npass, "fail": nfail,
                       "not_evaluated": sum(r["verdict"] in (NOT_EVALUATED, INCONCLUSIVE) for r in rs),
                       "rate": (npass / len(ev)) if ev else None, "intermittent": npass > 0 and nfail > 0,
                       "worst": None if w is None else {"run": w["run"], "measured": w["measured"], "margin": w["margin"],
                                                       "at": w["at"], "verdict": w["verdict"]},
                       "failed_in": sorted({r["run"] for r in rs if r["verdict"] == FAIL}),
                       "cpk": cpk, "n_cpk": len(with_m), "margins": [float(r["margin"]) for r in with_m]})
    checks.sort(key=lambda c: (-(c["fail"] > 0), c["rate"] if c["rate"] is not None else 2.0, c["name"]))
    per_run: List[Dict[str, Any]] = runs_summary(use, runs) if normative else [
        {"run": n, "state": "findings_only", "outside": sum(r["run"] == n and r["verdict"] == FAIL for r in use)} for n in runs]
    bad: List[str] = [x["run"] for x in per_run if (x["state"] == FAIL if normative else x["outside"])]
    worst_run = None
    if bad:                                 # the run that failed the most checks, then by its smallest margin
        def score(n: str) -> Tuple[int, float]:
            mine = [r for r in use if r["run"] == n]
            return (-sum(r["verdict"] == FAIL for r in mine), min((r["margin"] for r in mine if r["margin"] is not None), default=0.0))
        worst_run = sorted(bad, key=score)[0]
    return {"normative": normative, "runs": list(runs), "checks": checks, "per_run": per_run,
            "runs_failed": bad, "runs_clean": [n for n in runs if n not in bad], "worst_run": worst_run,
            "intermittent": [c["name"] for c in checks if c["intermittent"]],
            "cells": {"pass": sum(c["pass"] for c in checks), "fail": sum(c["fail"] for c in checks),
                      "not_evaluated": sum(c["not_evaluated"] for c in checks)}}


def comparison(rows: Sequence[Dict[str, Any]], a: str, b: str) -> Dict[str, Any]:
    """TM7: two runs judged by the same checks, the change first - what fails only in B (newly), only in A (fixed in
    B), in both, then what moved most (the margin, as a share of the limit), then the rest unchanged."""
    use = _judged_rows(rows)
    ra = {_key(r, False): r for r in use if r["run"] == a}
    rb = {_key(r, False): r for r in use if r["run"] == b}
    out = []
    for k in list(ra) + [k for k in rb if k not in ra]:
        x, y = ra.get(k), rb.get(k)
        r = y or x
        assert r is not None
        va, vb = (x or {}).get("verdict"), (y or {}).get("verdict")
        if va != FAIL and vb == FAIL:
            what = "only_b"
        elif va == FAIL and vb != FAIL:
            what = "only_a"
        elif va == FAIL and vb == FAIL:
            what = "both"
        elif x is None or y is None:
            what = "one_side"
        else:
            what = "same"
        dm = None
        if x and y and x["measured"] is not None and y["measured"] is not None:
            dm = float(y["measured"]) - float(x["measured"])
        dmargin = None
        if x and y and x["margin"] is not None and y["margin"] is not None:
            dmargin = float(y["margin"]) - float(x["margin"])
        scale = abs(r["limit"]) if r.get("limit") else 1.0
        out.append({"key": k, "name": r["name"], "criterion": r["criterion"], "unit": unit(r), "limit": r["limit"],
                    "basis": r["basis"], "what": what, "a": x, "b": y, "delta": dm, "dmargin": dmargin,
                    "moved": None if dmargin is None else abs(dmargin) / scale})
    order = {"only_b": 0, "only_a": 1, "both": 2, "one_side": 4, "same": 3}
    out.sort(key=lambda d: (order[d["what"]], -(d["moved"] or 0.0), d["name"]))
    counts = {k: sum(d["what"] == k for d in out) for k in order}
    counts["moved"] = sum(1 for d in out if d["what"] == "same" and (d["moved"] or 0.0) > CHANGED)
    return {"a": a, "b": b, "normative": any(r["normative"] for r in use), "rows": out, "counts": counts}


# ------------------------------------------------------------------------------------------------ units, events (sign-off)

def unit(r: Dict[str, Any]) -> str:
    """A9: a row's unit - its own, else the one its signal's name carries ("Flow [l/min]"); written one way (m/s²)."""
    u = r.get("unit") or ""
    if not u:
        sig = str(r.get("signal") or "")
        if sig.endswith("]") and "[" in sig:
            u = sig[sig.rindex("[") + 1:-1]
    if not u:                                        # the criterion's own words: "Speed 2850 - 2950 rpm while steady"
        import re
        m = re.search(r"[\d.]\s*(rpm|°C|°F|l/min|km/h|m/s²|m/s|bar|kPa|Pa|psi|Hz|kW|W|V|A|mA|g|deg|°|m|s|%)(?![\w/])", str(r.get("name") or ""))
        u = m.group(1) if m else ""
    return u.replace("m/s/s", "m/s²").replace("m/s^2", "m/s²")


def with_unit(v: Any, u: str) -> str:
    return "—" if v is None else ("%s %s" % (fmt(v), u)).strip()


EVENT_GAP = 5.0                  # s: failures of one run closer than this are one event (A7)


def events(rows: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """A7: the failures (normative) and the observations outside, clustered per run by time - one event per moment, with
    a stable id (from its rows' ids), its span, the rows merged, and the worst normative row in it (or None)."""
    def span(r: Dict[str, Any]) -> Tuple[float, float]:     # when it was outside (first - last), else its moment
        a = r["first"] if r.get("first") is not None else r["at"]
        return a, max(r["last"] if r.get("last") is not None else a, r["at"])
    bad = sorted((r for r in rows if r["verdict"] == FAIL and r["at"] is not None),
                 key=lambda r: (r["run"], span(r)[0]))
    out: List[Dict[str, Any]] = []
    for r in bad:
        e = out[-1] if out else None
        a, b = span(r)
        if e and e["run"] == r["run"] and a - e["t1"] <= EVENT_GAP:
            e["rows"].append(r)
            e["t1"] = max(e["t1"], b)
        else:
            out.append({"run": r["run"], "t0": a, "t1": b, "rows": [r]})
    res = []
    for e in out:
        norm = [r for r in e["rows"] if r["normative"]]
        worst_row = min(norm, key=lambda r: r["margin"] if r["margin"] is not None else 0.0) if norm else None
        res.append({"id": "E" + hashlib.sha1("|".join(sorted(r["id"] for r in e["rows"])).encode("utf-8")).hexdigest()[:8],
                    "run": e["run"], "t0": round(e["t0"], 3), "t1": round(e["t1"], 3), "normative": bool(norm), "merged": len(e["rows"]),
                    "rows": [r["id"] for r in e["rows"]], "worst": worst_row["id"] if worst_row else None})
    # the events with a failed criterion first, the worst margin first; then the observations' by size
    res.sort(key=lambda e: (not e["normative"], min((r["margin"] or 0.0) for r in rows if r["id"] in e["rows"] and r["normative"])
                            if e["normative"] else -e["merged"], e["t0"]))
    return res
