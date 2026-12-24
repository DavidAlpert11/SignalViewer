"""TR14 (owner, 2026-12-07): the decision across working assumptions - from the Across answer to a choice a manager can
make, with the numbers an engineer can check.

The input is `transfer()`'s `grid` (svcore/sweep/transfer.py): one cell per parameter set and case (a case = one value,
or one combination of the working assumptions' values) with each carried column's least / largest / mean / P90 over
the case's runs, whether the set ran every scenario, and the verdict of each condition the page cannot edit. Every
rule below reads only the grid, so the saved page (`app/report_assets/decision_core.js`, the same rules written again
and compared with these by a test) answers a what-if - a limit moved, a condition off, a case or a parameter value left
out, another likelihood order, tolerance, plan or scope - exactly, without the server.

Definitions (HANDOFF, kept as argued):
* **holds** under a case: the set ran every scenario combination of the case and every condition's worst case over
  them is inside its limit (a run with an empty output fails - evaluate.py); the goal is its worst case by default.
* **loss** is relative to the best possible under that case: (goal - best) / |best| (as a plain difference when the
  best is 0) - never the raw goal: a case that is harder for every set must not decide alone.
* **good** = holds and loss <= T (default 5 %).
* **plan**: the most likely case (first in the order), a given case, or unknown (then Greedy bets on the case where the
  best goal is possible).
* **Greedy** = the best set of the planned case. **Balanced** = holds under the plan (when known), then good under the
  most cases (likelihood order breaks ties), then the smallest largest loss. **Safest** = holds under every case in
  scope, the smallest largest loss. Scope: the solvable cases (default) or all of them (an unsolvable one then fails).
* **Recommendation** (TR23, owner 2026-12-07: "★"): the trade-off's best trade when there is one (a setting that holds
  in every case in scope and that nothing beats both in the plan and elsewhere); else Safest when it exists and costs
  <= T in the planned case, else the planned case's best set, with the risk and the way out (`decision`: what the
  manager can say yes to, each with its price).
* **Three proposals** (TR23, owner: "one greedy offer with a good result and sometimes a risk, one really safe with
  lower performance, and a compromise in between"): greedy = the planned case's best; compromise = the best trade (else
  Balanced); safe = Safest. Each with its loss in the plan, its largest loss in the other cases and in how many it
  breaks a limit; one that is the same setting as an earlier proposal says so.
* **Needed limit** for one condition alone in a case: the best worst case among the sets that pass every other
  condition. **Loosen the limits**: per set, the smallest limits under which it holds in every case in scope, sorted
  by the largest stretch; rounded up to 3 significant digits (`nice_up`).
* **Trade-off** (TR22, owner 2026-12-07: "the 2nd or 3rd best in one assumption may fall less in the other and be
  better overall - a visual chart to decide"): the candidates are the best `tradeTop` (3) sets of each case in scope,
  Safest and Balanced. Each is a point: x = its loss in the planned case (None: it breaks a limit there), y = its
  largest loss in the other cases it holds in, `fails` = the other cases where it breaks a limit, `exp` = its loss
  weighted by likelihood (the case at place p of the order weighs n - p; over the cases it holds in). The front: the
  points that hold everywhere and that no other such point beats in both x and y. The knee: the front point with the
  smallest x + y (then the smaller x) - the planned case's best when nothing beats it; `kneeRank` its place among the
  sets that hold in the planned case.
* **Hardest case**: the worst goal for >= 90 % of the sets. **Critical limit** of a set: its smallest normalised margin
  over the solvable cases.
"""
import math
from functools import cmp_to_key
from typing import Any, Dict, List, Optional, Sequence

LOWER_WORSE = (">=", ">")
EPS = 1e-12


class DecisionError(ValueError):
    pass


REFUSE = {
    "combine": "The conditions are combined with \"or\": the decision page needs every condition to be met (and). "
               "Save the Across report instead, or combine the conditions with \"and\".",
    "objectives": "The study ranks by several objectives (a Pareto front or a weighted score): the decision page ranks "
                  "by one goal. Save the Across report instead, or keep one goal.",
    "robust": "The study asks for a robust tolerance around the parameters (S06): the decision page does not carry it. "
              "Save the Across report instead, or turn the tolerance off.",
}


def key(v: Any) -> str:
    """A value as text, the same in Python and in the page (2 and 2.0 alike)."""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        f = float(v)
        if math.isfinite(f) and f.is_integer() and abs(f) < 1e15:
            return str(int(f))
        return repr(f)
    return "" if v is None else str(v)


def nice_up(x: float, op: str) -> float:
    """A needed limit rounded outwards to 3 significant digits (4.208 -> 4.21 for <=; 0.4567 -> 0.456 for >=)."""
    if x is None or not math.isfinite(x) or x == 0:
        return x
    st = math.pow(10, math.floor(math.log10(abs(x))) - 2)
    v = math.floor(x / st + 1e-9) * st if op in LOWER_WORSE else math.ceil(x / st - 1e-9) * st
    return float(f"{v:.6g}")


def _cmp(a: Any, b: Any) -> int:
    return -1 if a < b else 1 if a > b else 0


def defaults(grid: Dict[str, Any], order: Optional[Dict[str, Sequence[Any]]] = None) -> Dict[str, Any]:
    """The settings as sent: every condition on at its limit, nothing left out, the order of the study."""
    return {"limits": [c["limit"] for c in grid["conditions"]], "on": [True] * len(grid["conditions"]),
            "offCases": [], "offLevels": {}, "order": order or None, "tol": 5.0, "plan": "likely",
            "scope": "solvable",
            # SX5: the goal judged as the question judges it, where Decide has that statistic (else the worst case)
            "goal": {**grid["goal"], "stat": (grid["goal"].get("judge") if grid["goal"].get("judge") in ("p90", "mean") else "worst")}}


def check(grid: Dict[str, Any]) -> None:
    bad = [REFUSE[u] for u in grid.get("unsupported") or [] if u in REFUSE]
    if bad:
        raise DecisionError(" ".join(bad))


class Decision:
    """The answer for one set of settings (`defaults` + what-ifs). `case_names`: each case's assumption columns."""

    def __init__(self, grid: Dict[str, Any], settings: Optional[Dict[str, Any]] = None, columns: Sequence[str] = ()):
        check(grid)
        S = {**defaults(grid), **(settings or {})}
        self.g, self.S = grid, S
        self.columns = list(columns)
        self.conds = grid["conditions"]
        self.lims: List[Any] = [float(x) if x is not None else None for x in S["limits"]]
        self.on = [bool(x) for x in S["on"]]
        goal = S["goal"]
        self.gcol, self.dir_min, self.stat = goal["column"], goal.get("direction", "min") == "min", goal.get("stat", "worst")
        self.T = float(S.get("tol", 5.0)) / 100.0
        cases = grid["cases"]
        allc = list(range(len(cases)))
        order = S.get("order")
        if order and self.columns:
            places = [{key(x): i for i, x in enumerate(order.get(c) or [])} for c in self.columns]

            def rank(w: int):
                p = [pl.get(key(x), len(pl)) for pl, x in zip(places, cases[w]["combo"])]
                return (sum(p), *p)
            allc = sorted(allc, key=rank)
        self.all = allc
        off = {key(x) for x in S.get("offCases") or []}
        self.W = [w for w in allc if key(cases[w]["value"]) not in off]
        offl = {p: {key(x) for x in v} for p, v in (S.get("offLevels") or {}).items()}
        params = grid["params"]
        self.cand = [i for i, s in enumerate(grid["sets"])
                     if not any(key(v) in offl.get(p, ()) for p, v in zip(params, s))]
        self.pos = [{i: j for j, i in enumerate(c["set"])} for c in cases]
        self.fixed_at = []
        n = 0
        for c in self.conds:
            self.fixed_at.append(None if c["editable"] else n)
            n += 0 if c["editable"] else 1
        self._cells: Dict[Any, Any] = {}
        self._solve()

    # ------------------------------------------------------------------ one cell
    def _stat(self, w: int, j: int, col: str, which: str) -> Optional[float]:
        st = self.g["cases"][w]["stats"].get(col)
        return None if st is None else st[which][j]

    def cell(self, i: int, w: int) -> Any:
        k_ = (i, w)
        if k_ in self._cells:
            return self._cells[k_]
        j = self.pos[w].get(i)
        if j is None:
            self._cells[k_] = None
            return None
        case = self.g["cases"][w]
        which = {"worst": "hi" if self.dir_min else "lo", "p90": "p90hi" if self.dir_min else "p90lo",
                 "mean": "mean"}[self.stat]
        g = self._stat(w, j, self.gcol, which)
        complete = bool(case["complete"][j])
        worst: List[Any] = []
        nans: List[Any] = []
        passes: List[bool] = []
        margins: List[Any] = []
        holds = complete
        lm, lim_k = math.inf, -1
        for k, c in enumerate(self.conds):
            if not c["editable"]:
                ok = bool(case["fixed"][self.fixed_at[k]][j])
                worst.append(None)
                nans.append(0)
                passes.append(ok)
                margins.append(None)
                holds = holds and ok
                continue
            x = self._stat(w, j, c["column"], "hi" if c["op"] not in LOWER_WORSE else "lo")
            nn = self._stat(w, j, c["column"], "nan") or 0
            worst.append(x)
            nans.append(nn)
            lim = self.lims[k]
            if x is None or nn > 0:
                m = -math.inf
            else:
                s = abs(lim) or 1.0
                m = (x - lim) / s if c["op"] in LOWER_WORSE else (lim - x) / s
            margins.append(m)
            if not self.on[k]:
                passes.append(True)
                continue
            p = x is not None and nn == 0 and _pass(c["op"], x, lim)
            passes.append(p)
            holds = holds and p
            if m < lm:
                lm, lim_k = m, k
        ok = holds and g is not None
        out = {"i": i, "w": w, "j": j, "g": g, "c": (g if self.dir_min else -g) if g is not None else None,
               "complete": complete, "holds": holds, "ok": ok, "worst": worst, "nan": nans, "pass": passes,
               "margin": margins, "lm": lm, "lim": lim_k}
        self._cells[k_] = out
        return out

    def cost(self, i: Any, w: Any) -> float:
        x = self.cell(i, w)
        return x["c"] if x is not None and x["c"] is not None else math.inf

    def ok(self, i: Any, w: Any) -> bool:
        x = self.cell(i, w)
        return bool(x and x["ok"])

    def judged(self, i: Any, w: Any) -> bool:
        """It has a result in every scenario of the case: else that it breaks a limit there is not known."""
        x = self.cell(i, w)
        return bool(x and x["complete"])

    # ------------------------------------------------------------------ the rules
    def _solve(self) -> None:
        W, cand = self.W, self.cand
        self.best: Dict[int, int] = {}
        self.holding: Dict[int, int] = {}
        for w in W:
            b, n = -1, 0
            for i in cand:
                x = self.cell(i, w)
                if x is None:
                    continue
                n += 1 if x["holds"] else 0
                if x["ok"] and (b < 0 or (x["c"], x["j"]) < (self.cost(b, w), self.pos[w][b])):
                    b = i
            self.best[w], self.holding[w] = b, n
        self.solv = [w for w in W if self.best[w] >= 0]
        self.D = list(W) if self.S.get("scope") == "all" else list(self.solv)
        pm = self.S.get("plan") or "likely"
        self.plan_known = pm != "unknown"
        plan: Any = W[0] if W else None
        if pm == "unknown":
            bw = None
            for w in self.solv:
                if bw is None or self.cost(self.best[w], w) < self.cost(self.best[bw], bw):
                    bw = w
            if bw is not None:
                plan = bw
        elif pm != "likely":
            for w in W:
                if key(self.g["cases"][w]["value"]) == key(pm):
                    plan = w
        self.plan = plan
        D, T = self.D, self.T
        gb = self.best.get(plan, -1) if plan is not None else -1
        self.greedy: Optional[int] = gb if gb >= 0 else None

        def plan_c(i: int) -> float:
            return self.cost(i, plan) if plan is not None and self.ok(i, plan) else math.inf
        prof: Dict[int, Dict[str, Any]] = {i: {"held": sum(1 for w in D if self.ok(i, w)), "good": sum(1 for w in D if self.good(i, w)),
                    "maxRel": self.max_rel(i), "planC": plan_c(i)} for i in cand}
        self.profile = prof
        order4 = ([plan] + [w for w in D if w != plan]) if plan in D else list(D)
        pool = [i for i in cand if self.ok(i, plan)] if self.plan_known and self.greedy is not None else list(cand)

        def bal(a: Any, b: Any) -> int:
            d = prof[b]["good"] - prof[a]["good"]
            if d:
                return d
            if self.plan_known:
                for w in order4:
                    x, y = self.good(a, w), self.good(b, w)
                    if x != y:
                        return int(y) - int(x)
            return (_cmp(prof[a]["maxRel"], prof[b]["maxRel"]) or (prof[b]["held"] - prof[a]["held"])
                    or _cmp(prof[a]["planC"], prof[b]["planC"]))
        sb = sorted(pool, key=cmp_to_key(bal))
        self.balanced = sb[0] if sb else None
        adm = [i for i in cand if D and prof[i]["held"] == len(D)]
        def safe(a: Any, b: Any) -> int:
            return _cmp(prof[a]["maxRel"], prof[b]["maxRel"]) or _cmp(prof[a]["planC"], prof[b]["planC"])
        ss = sorted(adm, key=cmp_to_key(safe))
        self.safest = ss[0] if ss else None
        opts: List[Dict[str, Any]] = [{"key": "w:" + key(self.g["cases"][w]["value"]), "kind": "case", "case": w, "set": self.best[w]}
                for w in W if self.best[w] >= 0]
        if self.safest is not None:
            opts.append({"key": "safe", "kind": "safe", "case": None, "set": self.safest})
        # what is known of the sets over the whole scope: run in every case of it, or in some and breaking nothing there (`open`)
        self.everywhere = sum(1 for i in cand if all(self.judged(i, w) for w in D))
        self.open = sum(1 for i in cand if not all(self.judged(i, w) for w in D) and all(self.ok(i, w) or not self.judged(i, w) for w in D))
        self.apart = len(D) > 1 and not self.everywhere          # no set was run in every case: nothing can be weighed between them
        self.trade = self._tradeoff(int(self.S.get("tradeTop") or 3))
        knee = self.trade["knee"] if self.trade else None
        # the one compromise, on every part of the page: the best trade, else the balanced one
        self.compromise = None if self.apart else knee if knee is not None else self.balanced
        if self.compromise is not None and not any(o["set"] == self.compromise for o in opts):
            how = "bal" if knee is None else "knee"
            opts.append({"key": how, "kind": how, "case": None, "set": self.compromise})
        self.options = opts
        plan_opt = next((o for o in opts if o["case"] == plan), None)
        safe_opt = next((o for o in opts if o["kind"] == "safe"), None)
        rec: Any = None
        if knee is not None:                     # TR23: the best trade (★) - safe first when it is the same setting
            rec = next(o for o in sorted(opts, key=lambda o: {"safe": 0, "knee": 1, "case": 2, "bal": 3}[o["kind"]]) if o["set"] == knee)
        elif safe_opt and (self.best.get(plan, -1) < 0 or (self.rel(self.safest, plan) or 0) <= T + EPS):
            rec = safe_opt
        else:
            rec = plan_opt or (opts[0] if opts else None)
        self.rec = rec
        self.alone = {w: self.alone_of(w) for w in W if self.best[w] < 0}
        self.relax = self.relax_list(D, 6) if D else []
        self.hardest = self._hardest()
        self.proposals = self._proposals()
        self.decision = self._decision()

    def _proposals(self) -> List[Dict[str, Any]]:
        """TR23: greedy / compromise / safe (module docstring) - each its set and numbers; `same`: the earlier one it is."""
        others = [w for w in self.D if w != self.plan]
        out: List[Dict[str, Any]] = []
        for kind, i in (("greedy", self.greedy), *([] if self.apart else [("compromise", self.compromise)]), ("safe", self.safest)):
            if i is None:
                out.append({"kind": kind, "set": None})
                continue
            ys = [y for y in (self.rel(i, w) for w in others if self.ok(i, w)) if y is not None]
            same = next((p["kind"] for p in out if p["set"] == i), None)
            out.append({"kind": kind, "set": i, "same": same,
                        "x": self.rel(i, self.plan) if self.plan is not None and self.ok(i, self.plan) else None,
                        "y": max(ys) if ys else None, "fails": sum(1 for w in self.D if not self.ok(i, w)),
                        "open": sum(1 for w in self.D if not self.judged(i, w))})
        return out

    def _tradeoff(self, n: int) -> Optional[Dict[str, Any]]:
        """The trade-off between the planned case and the others (module docstring)."""
        plan, D = self.plan, self.D
        if plan is None or self.best.get(plan, -1) < 0 or len(D) < 2 or self.apart:
            return None
        others = [w for w in D if w != plan]
        seen: Dict[int, bool] = {}
        for w in D:
            ranked = sorted((i for i in self.cand if self.ok(i, w)), key=lambda i: (self.cost(i, w), self.pos[w][i]))
            for i in ranked[:n]:
                seen[i] = True
        for extra in (self.safest, self.balanced):
            if extra is not None:
                seen[extra] = True
        place = {w: p for p, w in enumerate(self.W)}
        pts: List[Dict[str, Any]] = []
        for i in sorted(seen):
            held = [w for w in D if self.ok(i, w)]
            x = self.rel(i, plan) if self.ok(i, plan) else None
            ys = [y for y in (self.rel(i, w) for w in others if self.ok(i, w)) if y is not None]
            wsum = sum(len(self.W) - place[w] for w in held)
            exp = (sum((len(self.W) - place[w]) * (self.rel(i, w) or 0.0) for w in held) / wsum) if wsum else None
            pts.append({"set": i, "x": x, "y": max(ys) if ys else 0.0, "fails": len(others) - len([w for w in others if self.ok(i, w)]), "open": sum(1 for w in others if not self.judged(i, w)),
                        "exp": exp})
        whole: List[Dict[str, Any]] = [p for p in pts if p["x"] is not None and p["fails"] == 0]
        front = [p["set"] for p in whole if not any(q is not p and q["x"] <= p["x"] + EPS and q["y"] <= p["y"] + EPS
                                                     and (q["x"] < p["x"] - EPS or q["y"] < p["y"] - EPS) for q in whole)]
        on = [p for p in whole if p["set"] in front]
        knee = min(on, key=lambda p: (p["x"] + p["y"], p["x"], p["set"]))["set"] if on else None
        rank = None
        if knee is not None:
            rank = 1 + sum(1 for i in self.cand if self.ok(i, plan) and (self.cost(i, plan), self.pos[plan][i])
                           < (self.cost(knee, plan), self.pos[plan][knee]))
        return {"plan": plan, "greedy": self.greedy, "points": pts, "front": front, "knee": knee, "kneeRank": rank}

    def rel(self, i: Any, w: Any) -> Optional[float]:
        b = self.best.get(w, -1)
        if b < 0 or self.cell(i, w) is None or self.cell(i, w)["c"] is None:
            return None
        gb = self.cell(b, w)["g"]
        return (self.cost(i, w) - self.cost(b, w)) / (abs(gb) or 1.0)

    def good(self, i: int, w: int) -> bool:
        r = self.rel(i, w)
        return self.ok(i, w) and r is not None and r <= self.T + EPS

    def max_rel(self, i: int) -> float:
        m = 0.0
        for w in self.D:
            if self.ok(i, w):
                r = self.rel(i, w)
                if r is not None and r > m:
                    m = r
        return m

    def broken(self, i: Any, w: Any) -> List[Dict[str, Any]]:
        """The limits set `i` breaks in case `w`: each condition and how far past it (a share of its limit)."""
        x = self.cell(i, w)
        if x is None:
            return []
        out = []
        for k, c in enumerate(self.conds):
            if not c["editable"]:
                if not x["pass"][k]:
                    out.append({"k": k, "past": None})
            elif self.on[k] and not x["pass"][k]:
                v, lim = x["worst"][k], self.lims[k]          # (one run of it lacks the value: another can break the limit all the same)
                sure = v is not None and not _pass(c["op"], v, lim)
                out.append({"k": k, "past": abs(v - lim) / (abs(lim) or 1.0) if sure else None})
        return out

    def alone_of(self, w: int) -> List[Dict[str, Any]]:
        """An unsolvable case: each condition loosened alone - the value it would need for a set to hold there."""
        out: List[Dict[str, Any]] = []
        for k, c in enumerate(self.conds):
            if not c["editable"] or not self.on[k]:
                continue
            need: Any = None
            who = -1
            for i in self.cand:
                x = self.cell(i, w)
                if x is None or not x["complete"] or x["g"] is None or x["nan"][k] or x["worst"][k] is None:
                    continue
                if not all(j == k or x["pass"][j] for j in range(len(self.conds))):
                    continue
                v = x["worst"][k]
                if need is None or (v > need if c["op"] in LOWER_WORSE else v < need):
                    need, who = v, i
            lim = self.lims[k]
            if need is None:
                out.append({"k": k, "none": True, "stretch": math.inf})
            else:
                out.append({"k": k, "need": need, "nice": nice_up(need, c["op"]), "set": who,
                            "stretch": abs(need - lim) / (abs(lim) or 1.0)})
        out.sort(key=lambda a: a["stretch"])
        return out

    def needed(self, i: int, ws: Sequence[int]) -> Optional[List[Optional[Dict[str, Any]]]]:
        """The smallest limits under which set `i` holds in every case of `ws` (None: it cannot - an empty output, a
        fixed condition, a scenario not run or no goal)."""
        out: List[Optional[Dict[str, Any]]] = []
        cells = [self.cell(i, w) for w in ws]
        if any(x is None or not x["complete"] or x["g"] is None for x in cells):
            return None
        for k, c in enumerate(self.conds):
            if not c["editable"]:
                if not all(x["pass"][k] for x in cells):
                    return None
                out.append(None)
                continue
            if not self.on[k]:
                out.append(None)
                continue
            xs = [x["worst"][k] for x in cells]
            if any(v is None for v in xs) or any(x["nan"][k] for x in cells):
                return None
            nd = min(xs) if c["op"] in LOWER_WORSE else max(xs)
            lim = self.lims[k]
            s = abs(lim) or 1.0
            st = max(0.0, (lim - nd) / s if c["op"] in LOWER_WORSE else (nd - lim) / s)
            out.append({"k": k, "need": nd, "nice": nice_up(nd, c["op"]), "stretch": st})
        return out

    def relax_list(self, ws: Sequence[int], n: int) -> List[Dict[str, Any]]:
        rows: List[Dict[str, Any]] = []
        for i in self.cand:
            nd = self.needed(i, ws)
            if nd is None:
                continue
            st = max([0.0] + [x["stretch"] for x in nd if x])
            rows.append({"set": i, "needs": [x for x in nd if x and x["stretch"] > 0], "stretch": st,
                         "worst": max(self.cost(i, w) for w in ws)})
        rows.sort(key=cmp_to_key(lambda a, b: _cmp(a["stretch"], b["stretch"]) or _cmp(a["worst"], b["worst"])))
        return rows[:n]

    def _hardest(self) -> Optional[Dict[str, int]]:
        D = self.D
        if len(D) < 2:
            return None
        cnt: Dict[int, int] = {}
        n = 0
        for i in self.cand:
            xs = [(self.cost(i, w), w) for w in D if self.cell(i, w) is not None and self.cell(i, w)["c"] is not None]
            if len(xs) < len(D):
                continue
            n += 1
            h = xs[0]
            for x in xs[1:]:
                if x[0] > h[0]:
                    h = x
            cnt[h[1]] = cnt.get(h[1], 0) + 1
        if not n or not cnt:
            return None
        w, k = sorted(cnt.items(), key=lambda e: (-e[1], e[0]))[0]
        return {"case": w, "count": k, "of": n} if k >= 0.9 * n else None

    def critical(self, i: Any) -> List[Dict[str, Any]]:
        """Set `i`'s limits from the tightest: its smallest normalised margin over the solvable cases (all when none)
        and where it is broken - the first is the critical limit."""
        WS = self.D or self.W
        out: List[Dict[str, Any]] = []
        for k, c in enumerate(self.conds):
            if not c["editable"] or not self.on[k]:
                continue
            ms = [self.cell(i, w)["margin"][k] for w in WS if self.cell(i, w) is not None]
            fin = [m for m in ms if m is not None and math.isfinite(m)]
            out.append({"k": k, "margin": min(fin) if fin else math.inf,
                        "brokenIn": [w for w in WS if self.cell(i, w) is not None and not self.cell(i, w)["pass"][k]]})
        out.sort(key=cmp_to_key(lambda a, b: _cmp(a["margin"], b["margin"])))
        return out

    def _decision(self) -> List[Dict[str, Any]]:
        """What the manager is asked to say yes to, each with its price (the page's last line)."""
        out: List[Dict[str, Any]] = []
        rec = self.rec
        if rec is None:
            return [{"kind": "unsolvable", "case": w, "alone": next(iter(self.alone.get(w) or []), None)} for w in self.W]
        r = rec["set"]
        if rec["kind"] in ("safe", "knee") or (self.trade and self.trade["knee"] == r):
            out.append({"kind": "use", "set": r, "cost": self.rel(r, self.plan) if self.plan is not None else None})
            g = self.greedy
            if g is not None and g != r:         # TR23: the greedy offer and its risk
                br = [{"case": w, "broken": self.broken(g, w), "complete": self.cell(g, w) is not None
                       and self.cell(g, w)["complete"]} for w in self.D if not self.ok(g, w)]
                ys = [y for y in (self.rel(g, w) for w in self.D if w != self.plan and self.ok(g, w)) if y is not None]
                out.append({"kind": "greedy", "set": g, "breaks": br, "loss": max(ys) if ys else None})
            if self.safest is not None and self.safest != r:
                out.append({"kind": "safest", "set": self.safest, "cost": self.rel(self.safest, self.plan)})
        else:
            br = [{"case": w, "broken": self.broken(r, w), "complete": self.cell(r, w) is not None
                   and self.cell(r, w)["complete"]} for w in self.D if not self.ok(r, w)]
            out.append({"kind": "accept", "set": r, "case": rec["case"], "breaks": br})
            if self.safest is not None:
                out.append({"kind": "safest", "set": self.safest, "cost": self.rel(self.safest, self.plan)})
            elif self.relax and br:
                out.append({"kind": "loosen", "set": self.relax[0]["set"], "needs": self.relax[0]["needs"],
                            "cases": list(self.D)})
        for w in self.W:
            if self.best[w] < 0 and w not in self.D:
                out.append({"kind": "unsolvable", "case": w, "alone": next((a for a in self.alone[w] if not a.get("none")), None)})
        return out

    def summary(self) -> Dict[str, Any]:
        """The answer as numbers (the test compares it with the page's; the Markdown part reads it)."""
        rnd = lambda x: None if x is None or (isinstance(x, float) and not math.isfinite(x)) else x
        return {
            "cases": list(self.W), "plan": self.plan, "solvable": list(self.solv), "scope": list(self.D),
            "best": [self.best[w] for w in self.W], "holding": [self.holding[w] for w in self.W],
            "bestGoal": [self.cell(self.best[w], w)["g"] if self.best[w] >= 0 else None for w in self.W],
            "greedy": self.greedy, "balanced": self.balanced, "compromise": self.compromise, "safest": self.safest,
            "options": [{"key": o["key"], "set": o["set"]} for o in self.options],
            "everywhere": self.everywhere, "open": self.open, "apart": self.apart,
            "recommended": self.rec["key"] if self.rec else None,
            "relax": [{"set": x["set"], "stretch": x["stretch"],
                       "needs": [{"k": y["k"], "nice": y["nice"]} for y in x["needs"]]} for x in self.relax],
            "alone": [[w, [{"k": a["k"], "nice": a.get("nice"), "stretch": rnd(a["stretch"])} for a in self.alone[w]]]
                      for w in self.W if w in self.alone],
            "hardest": self.hardest,
            "critical": [{"k": c["k"], "margin": rnd(c["margin"]), "brokenIn": c["brokenIn"]}
                         for c in (self.critical(self.rec["set"]) if self.rec else [])],
            "decision": [d["kind"] for d in self.decision],
            "proposals": [{k: rnd(v) for k, v in p.items()} for p in self.proposals],     # (set None: kind and set only)
            "trade": None if self.trade is None else {**self.trade, "points": [{k: rnd(v) for k, v in p.items()} for p in self.trade["points"]]},
        }


def _pass(op: str, x: float, lim: float) -> bool:
    return {"<=": x <= lim, "<": x < lim, ">=": x >= lim, ">": x > lim}[op]


def decide(r: Dict[str, Any], settings: Optional[Dict[str, Any]] = None) -> Decision:
    """The decision on an Across answer (`transfer()`'s result) with the page's settings (default: as sent)."""
    grid = r.get("grid")
    if not grid:
        raise DecisionError("This Across answer has no decision grid: ask it again (svcore/sweep/transfer.py)")
    st = {"order": r.get("order")}
    st.update(settings or {})
    return Decision(grid, st, r.get("columns") or [r["column"]])
