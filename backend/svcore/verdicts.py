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
from typing import Any, Dict, Iterable, List, Optional, Sequence

PASS, FAIL, INCONCLUSIVE, NOT_EVALUATED, WAIVED = "pass", "fail", "inconclusive", "not_evaluated", "waived"
VERDICTS = (FAIL, INCONCLUSIVE, NOT_EVALUATED, PASS, WAIVED)          # worst first
MARK = {PASS: "✔", FAIL: "✖", INCONCLUSIVE: "?", NOT_EVALUATED: "–", WAIVED: "w"}
SCHEMA = 1


def row(name: str, verdict: str, *, run: str = "", signal: str = "", kind: str = "", criterion: str = "",
        measured: Optional[float] = None, unit: str = "", limit: Optional[float] = None, margin: Optional[float] = None,
        at: Optional[float] = None, window: str = "", rule: str = "", basis: Optional[str] = None, source: str = "",
        partial: bool = False, reason: str = "", severity: Optional[int] = None, rid: str = "") -> Dict[str, Any]:
    """One judged check. `basis` None = an observation (no declared criterion: never a Fail - a fail found by the
    app's own heuristic is said as an observation that something is outside)."""
    if verdict not in VERDICTS:
        raise ValueError("unknown verdict %r" % verdict)
    normative = basis in ("requirement", "profile")
    if partial and verdict == PASS:                  # A4: a partial check never adds to ✔
        verdict = NOT_EVALUATED
    return {"id": rid or _id(run, name), "name": name, "run": run, "signal": signal, "kind": kind, "criterion": criterion,
            "measured": _num(measured), "unit": unit, "limit": _num(limit), "margin": _num(margin), "at": _num(at),
            "window": window, "rule": rule, "verdict": verdict, "basis": basis, "source": source, "normative": normative,
            "partial": partial, "reason": reason,
            # A8: severity 1 only from a requirement or profile that declares it - never decided by the app
            "severity": severity if normative else None}


def _num(x: Optional[float]) -> Optional[float]:
    if x is None:
        return None
    f = float(x)
    return f if math.isfinite(f) else None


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
        v = _REQ_VERDICT.get(str(r.get("status")), NOT_EVALUATED)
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
                       severity=c.get("severity"), rid=str(c.get("id") or "")))
    return out


def _req_numbers(r: Dict[str, Any], kind: str, lo, hi):
    """What was measured, what it may be, and the margin (positive = inside) of a requirement's result."""
    if kind == "range":
        if r.get("status") == "fail" and r.get("worst") is not None:
            w = float(r["worst"])                          # how far outside the violated limit (signed: + above)
            lim = hi if w > 0 else lo
            return (None if lim is None else float(lim) + w), lim, -abs(w)
        if r.get("closest") is not None:                 # a pass: the sample nearest a limit and the room left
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
            "settle": "from the time given on", "overshoot": "the peak after the step", "rise": "10 % to 90 % of the step",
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
                           basis="profile", source="profile %s" % f["vals"].get("profile", ""),
                           reason=req.get("message") or "" if v == NOT_EVALUATED else "", rid=_id(run, "rule:" + code + (f["vals"].get("name") or ""))))
            continue
        v = _HEALTH.get(str(f.get("level")), PASS)
        out.append(row(say(f), v, run=run, signal=",".join(f.get("signals") or []), kind=code, at=f.get("t"),
                       source="automatic check", rid=_id(run, "health:" + code + ",".join(f.get("signals") or []))))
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
    return {"schema": SCHEMA, "configuration": config, "reproduce": command, "summary": summary(rows),
            "rows": rows, "deficiencies": [r["id"] for r in rows if r["normative"] and r["verdict"] == FAIL]}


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
