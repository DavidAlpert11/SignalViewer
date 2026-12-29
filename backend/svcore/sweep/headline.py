"""W9: what state a conclusion is in and how it is opened - the headline, at most two lines, what is said besides, which action
is first and what the picture is called. Decided here once: Results, the picture's title, the page for the boss, the report and
the command line print it. Every part is a sentence as in conclude.py ({code, args, text}).

    state   ok | luck | no_goal | nothing (no result at all) | none_holds | by_scenario (a ready table, no combination in every
            scenario) | missing (runs did not come back) | unmatched (they came back with other inputs) | incomplete (no
            combination has every scenario it should have: none can be judged) | never_sent (some lack a scenario value added
            since) | so_far (a round runs now)
            | unranked (some meet the limits, and of none of them the goal is a number: "<0.05")
    mark    star | none (a best that is not final: an empty circle) | luck (a grey star) | chosen | null
    lines   [{mark, set, parts, text}]; notes: what may not be missed whatever the state
    main    the action that comes first; null: none does"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

import numpy as np
import pandas as pd

from svcore.sweep.conclude import exact, known, said, sure
from svcore.sweep.evaluate import Prepared, _goal_blank, _py, _run_meets, answer, is_ready, lacks_at, prepare, said_of_tables, source_of
from svcore.sweep.naming import called
from svcore.sweep.numbers import in_order

ROWS = 500                                   # combinations told one by one where they were measured
LIMITS = 2                                   # limits on other outputs told beside the goal
FEW = 3                                      # scenarios told one by one; more: from the lowest to the highest
NOT_FINAL = ("missing", "unmatched", "incomplete", "never_sent", "so_far")


def _set(values: Dict[str, Any]) -> str:
    return ", ".join(f"{k} {exact(v)}" for k, v in values.items() if known(v))


def _at(values: Dict[str, Any]) -> str:
    return "; ".join(f"{c} {', '.join(exact(v) for v in vs)}" for c, vs in values.items())


def _line(parts: Sequence[Optional[Dict[str, Any]]], mark: Any = None, set_: Optional[int] = None) -> Dict[str, Any]:
    return {"mark": mark, "set": set_, "parts": [x for x in parts if x]}


class _Head:
    def __init__(self, p: Prepared, a: Dict[str, Any], q: Dict[str, Any], c: Dict[str, Any], study: Any, table: Any):
        self.p, self.a, self.q, self.c, self.study, self.table = p, a, q, c, study, table
        d, goal = a["data"], q.get("goal") or {}
        self.goal, self.max = str(goal.get("column") or ""), goal.get("direction", "max") != "min"
        self.conds = q.get("conditions") or []
        self.many = len(q.get("objectives") or []) >= 2
        # the first of a ranking by several goals, or by the worst around each, is not "the lowest"
        self.lowest = not self.many and not q.get("robust")
        self.y = np.asarray(d["#goal"], float) if "#goal" in d else np.full(p.n_sets, np.nan)
        self.holds, self.complete = d["#holds"] == 1, d["#complete"] == 1
        self.warn = {w["code"]: w for w in reversed(a.get("warnings") or [])}
        self.can_run = bool(study is not None and study.launcher.submit)
        self._failed: Any = self
        # a screen of one table of several counts that table's runs: it says which
        self.name = str(table.name or table.id) if study is not None and table is not None and len(study.tables) > 1 else ""

    # ---- what is known of the runs
    @property
    def failed(self) -> Optional[Dict[str, Any]]:
        if self._failed is self:
            from svcore import whole
            try:
                k = (self.warn.get("runs_missing") or {}).get("rounds")          # (the last that lacks some: a later one may be whole)
                self._failed = whole.failures(self.study, round_=k[-1]) if self.study is not None and k else None
            except Exception:      # noqa: BLE001 - only the program's reason is lost with it
                self._failed = None
        return self._failed

    def open_(self) -> np.ndarray:
        """The sets nobody can judge yet: they lack a scenario, and nothing that came back breaks a limit."""
        p = self.p
        if is_ready(p):
            return np.zeros(p.n_sets, bool)
        broken = np.zeros(p.n_sets, bool)
        back = p.back if p.back is not None else np.ones(len(p.df), bool)
        if (self.q.get("combine") or "and") != "or" and (p.mc is None or p.mc.silent):
            bad = _goal_blank(p, self.q) & back
            for x in self.conds:
                ok = _run_meets(p, x) if (x.get("mode") or "all") in ("all", "only") else None
                if ok is not None:
                    bad = bad | (~ok & back)
            broken[p.set_id[bad]] = True
        return ~self.complete & ~broken

    def nowhere(self) -> Dict[str, List[Any]]:
        """The scenario values at which no combination has a result."""
        from svcore import whole
        p = self.p
        if not p.holds:
            return {}
        back = p.back if p.back is not None else np.ones(len(p.df), bool)
        had = np.bincount(p.combo_id[back], minlength=p.n_combos - len(p.unseen))
        first = np.unique(p.combo_id, return_index=True)[1]
        at = [{h: _py(p.df[h].iloc[int(r)]) for h in p.holds} for r in first]
        gone = [x for x, n in zip(at, had) if not n] + list(p.unseen)
        if not gone:
            return {}
        levels = {h: sorted({x[h] for x in [*at, *p.unseen] if h in x}, key=in_order) for h in p.holds}
        return whole.lacking_values(levels, gone)

    # ---- the parts of a line
    def value(self, i: int) -> List[Optional[Dict[str, Any]]]:
        """What it gives: the goal, and beside it each other output a limit is set on (K9)."""
        return [*self.goals(i), *(self.limit(k) for k in self.limits(i))]

    def limits(self, i: int) -> List[Dict[str, Any]]:
        """The limits on outputs that are not a goal, the nearest to its limit first: two of them, an output once (the rest: *Choose*, Data)."""
        from svcore.sweep.conclusion import _limits
        told = {self.goal, *(str(o["column"]) for o in self.q.get("objectives") or []), *self.p.params}
        out: Dict[str, Dict[str, Any]] = {}
        for k in sorted(_limits(self, i), key=lambda k: k["left"] / (abs(k["limit"]) or 1.0)):
            if k["column"] not in told:
                out.setdefault(k["column"], k)
        return list(out.values())[:LIMITS]

    def limit(self, k: Dict[str, Any]) -> Dict[str, Any]:
        if k["near"]:
            code = "h_on" if not k["left"] else "h_near_goal" if k["column"] == self.goal else "h_near"
            return said(code, column=k["column"], limit=k["limit"], **({} if code == "h_on" else {"left": abs(k["left"])}), **({"then": k["value"]} if code == "h_near" else {}))
        return said("h_lim_least" if k["op"] in (">", ">=") else "h_lim_most", column=k["column"], then=k.get("shown") or k["value"], limit=k["limit"])

    def goals(self, i: int) -> List[Dict[str, Any]]:
        if not self.goal:
            return []
        d, only = self.a["data"], {m["name"]: m.get("bounds") or {} for m in self.a["columns"] if m["group"] == "goal"}
        if not self.many:
            return [said("h_val", goal=self.goal, then=only.get("#goal", {}).get(str(i)) or _py(self.y[i]))]
        return [said("h_val", goal=str(o["column"]), then=only.get(f"#obj{k}" if k else "#goal", {}).get(str(i)) or _py((self.y if not k else d[f"#obj{k}"])[i]))
                for k, o in enumerate(self.q["objectives"]) if not k or f"#obj{k}" in d]

    def turns(self, x: Dict[str, Any]) -> List[Optional[Dict[str, Any]]]:
        """An assumption that turns out otherwise, then each limit nearly reached - of this place itself."""
        up = all(str(k.get("op")).startswith("<") and k.get("in") is None for k in self.conds)
        as_ = {"own_breaks": "h_over" if up else "h_out", "own_holds": "h_also", "own_gives": "h_gives"}
        out: List[Optional[Dict[str, Any]]] = [said(as_[s["code"]], **{k: s["args"][k] for k in ("column", "among", "goal", "then")})
               for s in x.get("assume") or [] if s["code"] in as_ and s["args"].get("then") is not None]
        out[:0] = [said("h_out_by", **{k: s["args"][k] for k in ("column", "among", "items")}) for s in x.get("assume") or [] if s["code"] == "own_breaks_by"]
        beside = {(k["column"], k["op"], k["limit"]) for k in self.limits(x["set"])}          # (told beside the goal already)
        return out + [self.limit(k) for k in x["limits"] if k["near"] and (k["column"], k["op"], k["limit"]) not in beside]

    def beside(self, x: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        b = x["beside"]
        if x["stands"] not in ("solid", "edge", "single", "unknown", "fails") or not b["all"]:
            return None
        return sure(b["hold"], b["run"], b["all"], b.get("blank", 0))

    # ---- the states
    def state(self) -> str:
        w, best, p = self.warn, self.c["best"], self.p
        lost = "runs_missing" in w or "round_not_matched" in w
        if not self.goal:
            return "no_goal"
        if self.c["state"] == "unranked":
            return "unranked"
        if (not p.n_sets or not np.isfinite(self.y).any()) and not lost:
            return "nothing"
        if "so_far" in w:
            return "so_far"
        never = w.get("never_sent")
        if best is None and p.n_combos > 1 and self.open_().any() and not self.complete.any():
            return "incomplete"
        if lost:
            m = w.get("runs_missing")
            return "unmatched" if m is None or self.unmatched(m) >= m["sent"] - m["back"] else "missing"
        if never is not None and not never["star"] and (best is not None or self.open_().any()):
            return "never_sent"
        if best is not None:
            return "luck" if self.c["state"] == "luck" else "ok"
        return "by_scenario" if is_ready(p) and (p.covered < p.n_combos).any() and (self.holds.any() or not self.conds) else "none_holds"

    def unmatched(self, w: Dict[str, Any]) -> int:
        """How many of the runs that are missing came back, with other inputs than were sent."""
        return sum(r["unmatched"] for r in self.a["computed_on"]["per_round"] if r["round"] in w["rounds"])

    def star(self) -> Dict[str, Any]:
        x = self.c["places"][0]
        return {"title": said("h_set", set=_set(x["values"])), "title_set": x["set"], "place": x}

    def no_goal(self) -> Dict[str, Any]:
        n = self.a["counts"]
        if not self.conds or not self.p.n_sets:
            return {"title": said("h_no_goal"), "lines": []}
        first = np.flatnonzero(np.asarray(self.a["data"].get("#rank", np.zeros(0)), float) == 1)
        lines = [_line([said("h_set_goal")])]
        if len(first):                                     # no goal: the one farthest inside the limits is named, and why
            i = int(first[0])
            inside = said("h_inside", set=_set({c: _py(self.a["data"][c][i]) for c in self.p.params}))
            lines = [_line([inside], None, i), _line([said("h_set_goal_instead")])]
        return {"title": said("h_meet_where" if n["where"] else "h_meet", k=n["holding"], of=n["sets"]), "lines": lines}

    def not_ranked(self) -> List[Dict[str, Any]]:
        """Of those that meet the limits, the ones whose goal is only known as below, or above, something."""
        return [x for x in self.c.get("only_known") or [] if x["holds"] is not False and self.complete[x["set"]]]

    def below(self, xs: List[Dict[str, Any]], code: str) -> List[Dict[str, Any]]:
        out = []
        for col, low in dict.fromkeys((x["column"], x["below"]) for x in xs):
            of = [x["x"] for x in xs if (x["column"], x["below"]) == (col, low)]
            out.append(said(f"{code}_{'below' if low else 'above'}" + ("" if self.conds else "_free"), k=len(of), goal=col, then=max(of) if low else min(of)))
        return out

    def unranked(self) -> Dict[str, Any]:
        xs, n = self.not_ranked(), self.a["counts"]
        line = _line([said("h_set", set=_set({k: _py(self.a["data"][k][xs[0]["set"]]) for k in self.p.params}))]) if len(xs) == 1 else None
        return {"title": said("h_meet", k=n["holding"], of=n["sets"]) if self.conds else said("h_no_rank"), "lines": [x for x in (line, _line(self.below(xs, "h_only"))) if x]}

    def nothing(self) -> Dict[str, Any]:
        return {"title": said("h_nothing_of", goal=self.goal) if self.p.n_sets else said("h_nothing"), "lines": []}

    def so_far(self) -> Dict[str, Any]:
        w = self.warn["so_far"]
        far = said("h_so_far_of", k=w["back"], of=w["sent"], name=self.name) if self.name else said("h_so_far", k=w["back"], of=w["sent"])
        if not self.c["best"]:
            return {"title": far, "lines": []}
        s = self.star()
        return {**s, "mark": "none", "lines": [_line([*self.value(s["title_set"]), *self.turns(s["place"])]), _line([far])]}

    def why(self, lost: int) -> List[Optional[Dict[str, Any]]]:
        """Why the runs that did not come back did not: each reason with how many of them it is true of, and what they have in common."""
        from svcore import counted, whole
        if self.study is None or self.p.raw is None or self.p.counting is None or self.p.rows is None:
            return []
        try:
            groups = whole.reasons_of(whole.why_missing(self.study, [x for _, x in counted.missing(self.p.raw, self.p.counting, self.p.rows)]))
        except Exception:      # noqa: BLE001 - only the program's reason is lost with it
            groups = []
        if not groups:
            return []
        items, f = whole.reasons_said(groups), self.failed
        mine = f if f is not None and f["n"] == lost == sum(g["n"] for g in groups) else None         # (the last round's failures are all that lack a result here)
        at = mine["at_values"] if mine else None
        if mine is None or at is None or at["n"] != lost:
            text = said("h_why", items=items)
        elif mine["one"]:
            text = said("h_all_at_2" if lost == 2 else "h_all_at", k=lost, column=at["column"], among=at["values"], reason=str(mine["reason"]).strip().rstrip("."))
        else:
            text = said("h_all_at_why", k=lost, column=at["column"], among=at["values"], items=items)
        return [text, said("h_again") if mine and (mine["twice"] or mine["again"]) else None]

    def rest(self) -> Dict[str, Any]:
        """The best of what did come back, or that there is none."""
        whole, best = int(self.complete.sum()), self.c["best"]
        if best is None:
            return _line([said("h_none_back", k=whole) if whole else said("h_none_whole")])
        s = {"goal": self.goal, "then": best["goal"], "set": _set(best["values"])}
        if not self.lowest:
            return _line([said("h_first_back", set=s["set"])], "none", best["set"])
        return _line([said("h_best_back", **s) if self.p.n_combos <= 1 else said("h_best_whole", k=whole, **s)], "none", best["set"])

    def missing(self) -> Dict[str, Any]:
        w = self.warn["runs_missing"]
        lost, other = w["sent"] - w["back"], self.unmatched(w)
        of = self.a["computed_on"]["sent"]               # of the whole study, as "384 of 480 came back" beside it - not of the rounds that lack some
        on = w["rounds"] if len(self.a["computed_on"]["rounds"]) > len(w["rounds"]) == 1 else []          # of one round, while others came back whole
        return {"title": said("h_missing_of" if lost != 1 else "h_missing1_of", k=lost, of=of, name=self.name) if self.name else said("h_missing" if lost != 1 else "h_missing1", k=lost, of=of) if not on else
                said("h_missing_in" if lost != 1 else "h_missing1_in", k=lost, of=of, now=on[0]),
                "lines": [x for x in (_line([*self.why(lost), said("h_and_unmatched", k=other) if other else None]), self.rest()) if x["parts"]]}

    def unmatched_(self) -> Dict[str, Any]:
        w = self.warn.get("runs_missing")
        k, of = (w["sent"] - w["back"], w["sent"]) if w else (self.warn["round_not_matched"]["sent"],) * 2
        return {"title": said("h_unmatched", k=k, of=of), "lines": [_line([said("h_unmatched_how")]), self.rest()]}

    def incomplete(self) -> Dict[str, Any]:
        gone = self.nowhere()
        w = self.warn.get("runs_missing")
        lines = []
        if "never_sent" not in self.warn or (gone and w):
            lines.append(_line(self.why(w["sent"] - w["back"]) if w else []))
        if gone:
            title = said("h_incomplete_at", col=" + ".join(gone), at=_at(gone))
            if not lines or not lines[0]["parts"]:
                lines = [_line([said("h_never_at", at=_at(gone))])] if not self.asked_at(gone) else []
            lines.append(self.without(gone))
        else:
            title = said("h_incomplete", col=" + ".join(self.p.holds))
            most = int(self.p.covered.max(initial=0))
            lines.append(_line([said("h_most", k=most, of=self.p.n_combos)]))
        return {"title": title, "lines": [x for x in lines if x["parts"]]}

    def asked_at(self, gone: Dict[str, List[Any]]) -> bool:
        """Whether a run was sent there at all (it failed) - or nobody ever ran it."""
        from svcore.sweep.evaluate import same_value
        return all(any(same_value(self.p.df[c], v).any() for v in vs) for c, vs in gone.items())

    def without(self, gone: Dict[str, List[Any]]) -> Dict[str, Any]:
        """The same question without the scenario value nobody has: what can be said meanwhile."""
        from svcore.scenarios import _key
        if len(gone) != 1 or self.p.asked is None or not self.lowest:
            return _line([])
        (c, vs), (table, q) = next(iter(gone.items())), self.p.asked
        off = {_key(v) for v in vs}
        keep = [v for v in (_py(x) for x in pd.unique(self.p.df[c].dropna())) if _key(v) not in off]
        q2 = {**q, **{k: v for k, v in self.q.items() if k != "holdValues"}, "holdValues": {**(q.get("holdValues") or {}), c: keep}, "_also": True}
        if self.p.counting is not None:
            q2["counting"] = self.p.counting
        if not keep:
            return _line([])
        p = prepare(table, q2)
        d = answer(p, q2)["data"]
        r = np.where((d["#complete"] == 1) & np.isfinite(d["#rank"]), d["#rank"], np.inf)
        if not len(r) or not (d["#complete"] == 1).any():
            return _line([])
        if not np.isfinite(r).any():
            return _line([said("h_without_none", at=_at(gone), k=int((d["#complete"] == 1).sum()))]) if self.conds and not self.open_of(p, d) else _line([])
        i = int(np.argmin(r))
        from svcore.sweep.naming import stem
        src = source_of(p.df)
        code = ("h_without_max" if self.max else "h_without_min") + ("" if self.conds else "_all")
        return _line([said(code, at=_at(gone), goal=self.goal, then=_py(d["#goal"][i]), set=_set({k: _py(d[k][i]) for k in p.params if k != src}) + (f" ({stem(str(d[src][i]))})" if src in d else ""))], "none")

    def open_of(self, p: Prepared, d: Dict[str, Any]) -> bool:
        return bool((d["#complete"] != 1).any())

    def never_sent(self) -> Dict[str, Any]:
        w = self.warn["never_sent"]
        at = _at(w["values"])
        if not w["completed"]:
            return {"title": said("h_never_at", at=at), "lines": []}
        if self.c["best"] is None:
            return {"title": said("h_none_of", k=w["completed"]), "lines": [_line([said("h_not_yet", k=w["combinations"], at=at)])]}
        s = self.star()
        return {**s, "mark": "none", "lines": [_line([*self.value(s["title_set"]), *self.turns(s["place"])]),
                                              _line([said("h_never_some", k=w["completed"], of=w["of"], at=at), said("h_ahead", k=w["ahead"]) if w["ahead"] else None])]}

    def by_scenario(self) -> Dict[str, Any]:
        from svcore.sweep.missed import missed
        p, h = self.p, " + ".join(self.p.holds)
        m = missed(p, self.q, self.holds, source_of(p.asked[0] if p.asked else p.df) or "")
        alone = bool((p.covered == 1).all())
        lines = [_line([said("h_only_one" if alone else "h_not_all" if not self.complete.any() else "h_whole_none", col=h, k=int(self.complete.sum()))])]
        title = None
        if m is not None and self.lowest and len(m["each"]) == m["scenarios"]:
            got = [(", ".join(exact(v) for v in x["at"].values()), x["best"]["goal"]) for x in m["each"] if x["best"] and x["best"]["goal"] is not None]
            none = len(m["each"]) - len(got)
            tail = "max" if self.max else "min"
            if got and len(m["each"]) <= FEW:
                title = said(f"h_each_{tail}" + ("" if self.conds else "_all"), goal=self.goal, items=[said("h_at" if i else "h_at_first", then=v, at=k, **({} if i else {"col": h})) for i, (k, v) in enumerate(got)])
            elif got:
                v = [x for _, x in got]
                title = said(f"h_range_{tail}" + ("" if self.conds else "_all"), goal=self.goal, col=h, low=min(v), high=max(v))
            if got and none:
                lines[0]["parts"].append(said("h_none_at", k=none, of=len(m["each"]), col=h))
        fair = [x for x in self.c["facts"] if x["code"].startswith("unequal")]
        lines.append(_line([said("h_meet_where", k=self.a["counts"]["holding"], of=p.n_sets) if self.conds else None, *fair]))
        if title is None:
            title, lines = lines[0]["parts"][0], [_line(lines[0]["parts"][1:]), lines[1]]
        return {"title": title, "lines": [x for x in lines if x["parts"]]}

    def none_holds(self) -> Dict[str, Any]:
        near = self.c["closest"]
        line = _line([near["said"]], None, near["set"]) if near else None
        open_ = int(self.open_().sum())
        if open_:                                          # (gone on without them: known of those that were run whole only)
            return {"title": said("h_none_of", k=int(self.complete.sum())), "lines": [x for x in (_line([said("h_not_known", k=open_)]), line) if x]}
        return {"title": said("h_none"), "lines": [line] if line else []}

    def ok(self) -> Dict[str, Any]:
        c, s = self.c, self.star()
        x = s["place"]
        free = None if self.conds else said("h_no_limit")
        lead = c["lead"]
        if lead and not self.mine():
            code = "h_lead_free" if lead["cost"] <= 1e-12 else "h_lead_max" if self.max else "h_lead_min"
            return {"title": said(f"{code}_{x['stands']}", goal=self.goal, then=x["goal"], then2=lead["solid"]["goal"]), "mark": "star",
                    "lines": [_line([said("h_set", set=_set(y["values"])), *(self.limit(k) for k in self.limits(y["set"])), self.beside(y), self.rival(y["set"], "*") if y["star"] else None, *self.turns(y)], "star" if y["star"] else y["n"], y["set"]) for y in (x, lead["solid"])]}
        return {**s, "mark": "star", "lines": [_line([*self.value(x["set"]), self.same(x["set"]), free, self.rival(x["set"], "*"), *self.turns(x)]), _line([x["said"]])]}

    def rival(self, i: int, n: str) -> Optional[Dict[str, Any]]:
        """One known only by a bound that is, or may be, better than set i (the best, or the chosen one)."""
        return (self.c.get("rivals") or {}).get((i, n))

    def same(self, i: int) -> Optional[Dict[str, Any]]:
        """The others that give the very same: the first of equals is not "the" best."""
        if not self.lowest:
            return None
        near = np.isclose(self.y, self.y[i], rtol=1e-12, atol=0) & self.holds & self.complete
        near[i] = False
        at = np.flatnonzero(near)
        if not len(at):
            return None
        if len(at) > 1:
            return said("h_same_k", k=len(at))
        d, src = self.a["data"], source_of(self.p.df)
        differ = {c: _py(d[c][at[0]]) for c in self.p.params if c != src and _py(d[c][at[0]]) != _py(d[c][i])}
        return said("h_same", set=_set(differ or {str(src): _py(d[src][at[0]])}))

    def luck(self) -> Dict[str, Any]:
        s = self.star()
        return {**s, "mark": "luck", "lines": [_line([*self.value(s["title_set"]), None if self.conds else said("h_no_limit"), *self.turns(s["place"])]),
                                              _line([next((x for x in self.c["said"] if x["code"] == "chance"), None)])]}

    def mine(self) -> Optional[Dict[str, Any]]:
        d = self.c["chosen"]
        return d["now"] if d else None

    def chosen(self, state: str, base: Dict[str, Any]) -> Dict[str, Any]:
        """The decision heads whatever the state is; the second line is what the best is beside it, or why it is not known."""
        x = self.mine()
        assert x is not None
        best = self.c["best"]
        first = _line([*self.value(x["set"]), said("chosen_fails") if x["holds"] is False else None, x["measured"]["said"], *self.turns(x), self.beside(x)])
        if state not in ("ok", "luck"):
            there = self.there(x) if state == "by_scenario" else None
            second = there or _line([base["title"], *(base["lines"][0]["parts"] if base["lines"] and not base.get("title_set") else [])])
            if base.get("title_set") is not None:           # (a best that is not final)
                second = _line([said("h_other_open", set=_set(best["values"])), *base["lines"][-1]["parts"]], "none", best["set"]) if best["set"] != x["set"] else base["lines"][-1]
        elif best["set"] == x["set"]:
            first["parts"].insert(1, self.rival(x["set"], "chosen") or said("h_is_best"))
            first["parts"] = [y for y in first["parts"] if not y["code"].startswith("sure")]
            second = base["lines"][-1]
        elif not x["measured"]["all"]:                     # (never its one wind against another's worst of three)
            star = self.c["places"][0]
            second = self.there(x) or _line([said("h_set", set=_set(best["values"])), *self.value(best["set"])], "luck" if state == "luck" else "star", star["set"])
        else:
            second = self.beaten(x, best, self.c["places"][0], state)
        return {"title": said("h_set", set=_set(x["values"])), "title_set": x["set"], "mark": "chosen", "lines": [y for y in (first, second) if y["parts"]]}

    def gone(self, state: str, base: Dict[str, Any]) -> Dict[str, Any]:
        """The decision heads by its own values also when it is not among those counted now - never another in its place, with the
        user's reason beside it (J13)."""
        d = self.c["chosen"]
        first = _line([d["said"], said("h_was", goal=self.goal, then=d["goal"]) if self.goal and isinstance(d["goal"], (int, float)) else None])
        x = self.c["places"][0] if self.c["places"] else None
        if x is not None and state in ("ok", "luck", *NOT_FINAL):
            mark = "luck" if state == "luck" else "none" if state in NOT_FINAL else "star"
            second = _line([said("h_set", set=_set(x["values"])), *self.value(x["set"])], mark, x["set"])
        else:
            second = _line([base["title"]])
        return {"title": said("h_set", set=_set(d["set"])), "title_set": None, "mark": "chosen", "lines": [first, second]}

    def beaten(self, x: Dict[str, Any], best: Dict[str, Any], star: Dict[str, Any], state: str) -> Dict[str, Any]:
        a, b = x["goal"], best["goal"]
        if x["holds"] is False or not self.lowest or a is None or b is None:
            text = said("h_star_first", set=_set(best["values"]))
        elif abs(a - b) <= 1e-12 * max(abs(a), abs(b)):
            text = said("h_star_same", set=_set(best["values"]))
        else:
            text = said("h_star_higher" if b > a else "h_star_lower", then=b, set=_set(best["values"]))
        how = next((y for y in self.c["said"] if y["code"] == "chance"), None) if state == "luck" else \
            said("h_how_" + star["stands"]) if star["stands"] in ("edge", "single", "unknown") else None
        return _line([text, how], "luck" if state == "luck" else "star", best["set"])

    def there(self, x: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Measured in one scenario only: beside the best of that same one, never another's."""
        from svcore.sweep.missed import missed
        at = x["measured"]["at"]
        m = missed(self.p, self.q, self.holds) if len(at) == 1 and self.lowest else None
        best = next((e["best"] for e in m["each"] if e["at"] == at[0]), None) if m else None
        if best is None or best["goal"] is None or x["goal"] is None:
            return None
        w = _at({k: [v] for k, v in at[0].items()})
        if x["holds"] is not False and abs(best["goal"] - x["goal"]) <= 1e-12 * max(abs(best["goal"]), abs(x["goal"])):
            return _line([said("h_best_there", at=w)])
        src = source_of(self.p.df)
        code = "h_there" if x["holds"] is False else "h_there_higher" if best["goal"] > x["goal"] else "h_there_lower"
        return _line([said(code, at=w, then=best["goal"], set=_set({k: v for k, v in best["params"].items() if k != src}))], None, best["set"])

    # ---- the rest
    def notes(self, state: str) -> List[Dict[str, Any]]:
        out, w = [], self.warn
        if state in ("ok", "luck") and (xs := self.not_ranked()):
            out += self.below(xs, "h_left_out")
        x = w.get("program_changed")
        if x is not None:
            out.append(said("h_program", was=x["was_round"], now=x["round"]) if x["round"] != x["was_round"] else said("h_program_in", now=x["round"]))
        w_ = (self.a.get("computed_on") or {}).get("written")
        if w_:
            out.append(said("h_written", k=w_["runs"], now=w_["rounds"][-1]))
        if state not in ("missing", "unmatched") and "runs_missing" in w:
            m = w["runs_missing"]
            out.append(said("h_missing" if m["sent"] - m["back"] != 1 else "h_missing1", k=m["sent"] - m["back"], of=self.a["computed_on"]["sent"]))
        if "round_not_matched" in w and (state != "unmatched" or "runs_missing" in w):
            out.append(said("h_unmatched_round", k=w["round_not_matched"]["sent"], now=w["round_not_matched"]["round"]))
        if "never_sent" in w and state in ("missing", "unmatched", "so_far", "no_goal"):
            out.append(said("h_never_some", k=w["never_sent"]["completed"], of=w["never_sent"]["of"], at=_at(w["never_sent"]["values"])))
        if is_ready(self.p):
            on = (self.a if "computed_on" in self.a else said_of_tables(self.p, self.q, []))["computed_on"]
            if on.get("no_result"):
                out.append(said("h_no_result", k=on["no_result"], of=on["rows"]))
            part = int((~self.complete).sum())
            if part and self.complete.any() and state in ("ok", "luck"):
                i = int(np.flatnonzero(~self.complete)[0])
                at = lacks_at(self.p, self.q, i) if part == 1 else []
                if 0 < len(at) <= FEW:                     # one, and what it lacks is short to say: it is named
                    out.append(said("h_part_set", set=called({c: _py(self.p.df[c].iloc[int(self.p.first_row[i])]) for c in self.p.params}), at="; ".join(_set(x) for x in at)))
                else:
                    out.append(said("h_part", k=part, of=self.p.n_sets, col=" + ".join(self.p.holds)))
        return out

    def titles(self, state: str, mark: Optional[str]) -> List[Dict[str, Any]]:
        """The picture's title, of the input it goes along - and the same for each other input it may go along (`inputs[c].head`)."""
        pic, c, objs = self.c["picture"], self.c, self.q.get("objectives") or []
        if pic is not None and pic["kind"] == "two":
            return [said("h_pic_two", a=pic["goals"][0], b=pic["goals"][1])]
        if pic is not None and pic["kind"] == "many" or len(objs) > 2:
            return [said("h_pic_many")]
        if not self.goal:
            return []
        inputs = (pic or {}).get("inputs") or {}
        names = [x for x in self.p.params if x != source_of(self.p.df)]
        first = ((pic or {}).get("chosen_input") if mark == "chosen" else None) or (pic or {}).get("input") or \
            next((x for x in names if pd.api.types.is_numeric_dtype(self.p.df[x]) and self.p.df[x].nunique(dropna=False) > 1), names[0] if names else None)          # (the one the page draws along: pictureOf.ts)
        if first is None:
            return []
        for x in inputs:
            inputs[x]["head"] = self.title(x, state, mark, inputs[x]["title"])
        return inputs[first]["head"] if first in inputs else self.title(first, state, mark, [])

    def title(self, x: str, state: str, mark: Optional[str], own: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        plain = [said("h_pic", goal=self.goal, input=x)]
        if state == "by_scenario":
            return plain if self.conds else [said("h_pic_scenario", goal=self.goal, input=x, col=" + ".join(self.p.holds))]
        if state == "luck" and mark != "chosen":
            return [said("h_pic_luck", goal=self.goal, input=x)]
        if state == "none_holds":
            near = self.c.get("closest")
            of = self.q["conditions"][near["draw"]]["column"] if near and near.get("draw") is not None else self.goal
            if of != self.goal:                            # nothing meets it: the picture is of the limit, not of the goal
                return [said("h_pic_limit", column=of, input=x)]
            lim = [k for k in self.conds if k.get("column") == self.goal and k.get("in") is None and k.get("op") in ("<", "<=", ">", ">=")]
            up = bool(lim) and str(lim[0]["op"]).startswith("<")
            v = self.y[np.isfinite(self.y)]
            if len(lim) == 1 and len(v) and ((v >= lim[0]["value"]).all() if up else (v <= lim[0]["value"]).all()):
                return [said("h_pic_none_under" if up else "h_pic_none_over")]
            return plain
        if state in NOT_FINAL and self.p.df[x].notna().all():
            v = pd.Series(self.y[self.p.set_id]).groupby(self.p.df[x].to_numpy()).apply(lambda s: bool(np.isfinite(s).any()))
            lost = [_py(k) for k, got in v.items() if not got]
            if 0 < len(lost) <= 5 and len(lost) < len(v):
                return [said("h_pic_lost", column=x, among=lost)]
        now = self.mine()
        star = ("*", "open")
        if mark == "chosen" and now:
            who = star if now["is"] == 1 else (now["is"] or "chosen",)
            return [said(t["code"], **{**t["args"], "n": "chosen"}) for t in own if t["args"]["n"] in who] or plain
        two = self.c["lead"]["solid"]["n"] if self.c["lead"] else 2
        return [t for t in own if t["args"]["n"] in (*star, two)] or plain


def first_action(state: str, c: Dict[str, Any], can_run: bool, again: bool, sent: bool = True) -> Optional[str]:
    """Which action is the black one (`left` - typed combinations nobody ran - comes later: conclusion.look_closer). again: the runs that failed would fail again; sent: the runs that are missing were sent."""
    if state == "no_goal":
        return "goal"
    if state == "nothing":
        return "start" if can_run else None
    if state == "so_far":
        return "wait"
    if state == "unmatched":
        return "match"
    if state == "missing":
        return "go_on" if again or not can_run else "run_again"
    if state == "incomplete":
        return "scenarios" if again or not can_run else "run_again" if sent else "complete"
    if state == "never_sent":
        return "complete" if can_run else "choose" if c["best"] else "scenarios"
    if state == "none_holds":
        return "between" if can_run else "limit"
    if state == "unranked":
        return "choose"
    if c["chosen"]:
        away = c["chosen"]["state"]
        return "tick" if away in ("round_off", "table_off") else "choose" if away != "counted" else "record" if can_run else "boss"
    return "again" if state == "luck" and can_run else "choose"


def head_of(p: Prepared, a: Dict[str, Any], q: Dict[str, Any], c: Dict[str, Any], study: Any = None, table: Any = None) -> Dict[str, Any]:
    """The head of the conclusion `c` of this answer. Where the best is not final the picture's sentences call it by its empty
    circle, never by the star."""
    h = _Head(p, a, q, c, study, table)
    state = h.state()
    base = getattr(h, {"unmatched": "unmatched_"}.get(state, state))()
    if state == "incomplete" and c["state"] != "missing":
        c["state"] = state
    made = h.chosen(state, base) if h.mine() else h.gone(state, base) if c["chosen"] else base
    mark = made.get("mark")
    for x in [*c["places"], *([c["chosen"]["now"]] if c["chosen"] and c["chosen"]["now"] else [])]:
        x["short"] = h.beside(x)                          # beside its row in a list: the same as in the headline
    never = h.warn.get("never_sent")
    if never is not None and c.get("tried"):                   # (tried, but not everywhere)
        c["tried"]["short"] = said("tried_short", k=never["combinations"], at=_at(never["values"]))
    told_with(c, len(h.conds))
    if state in NOT_FINAL:
        _open(c)
    # why the best is not final is said whoever heads: what the lines have no room for is a note
    seen = [y["code"] for x in made["lines"] for y in x["parts"]] + [made["title"]["code"]]
    facts = [base["title"]] if base["title"]["code"] != "h_set" else base["lines"][-1]["parts"]
    open_ = [x for x in facts if x["code"] not in seen] if state in NOT_FINAL and mark == "chosen" else []
    failed = h.failed if state in ("missing", "incomplete") else None
    main = first_action(state, c, h.can_run, bool(failed and (failed["again"] or failed["twice"])), "runs_missing" in h.warn)
    return finish({"state": state, "mark": mark, "tone": "warn" if state in NOT_FINAL and state != "so_far" else None, "title": made["title"], "title_set": made.get("title_set"),
                   "why": c["chosen"]["why"] if mark == "chosen" else "",       # (what a person wrote stands beside what it was written of only)
                   "lines": made["lines"][:2], "notes": [*open_, *h.notes(state)], "main": main, "picture_title": h.titles(state, mark)}, len(h.conds))


def partly(p: Prepared, a: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """Beside its values, for each combination that has no result in every scenario: where it has - else a list in the order of
    what each gave so far reads 4, 1, 9 with no word why. {set: sentence}, the first of them by the goal."""
    d = a["data"]
    lack = np.flatnonzero(d["#complete"] != 1)
    if p.n_combos <= 1 or not len(lack):
        return {}
    y = np.asarray(d["#goal"], float)[lack] if "#goal" in d else np.zeros(len(lack))
    maximize = any(c["name"] == "#goal" and c.get("direction") == "max" for c in a["columns"])
    lack = lack[np.argsort(-y if maximize else y, kind="stable")][:ROWS]          # (nan: last)
    back = p.back if p.back is not None else np.ones(len(p.df), bool)
    rows = np.flatnonzero(back & np.isin(p.set_id, lack))
    out = {str(int(i)): said("h_only_none") for i in lack}
    for i, at in pd.Series(rows).groupby(p.set_id[rows]):
        first = at[~pd.Series(p.combo_id[at.to_numpy()], index=at.index).duplicated()]
        seen = p.df[p.holds].iloc[first.to_numpy()]
        differ = [h for h in p.holds if p.df[h].nunique() > 1]
        if len(first) > FEW:
            out[str(int(i))] = said("h_only_k", k=len(first), of=p.n_combos)
        elif len(differ) == 1:
            out[str(int(i))] = said("h_only_at", at=_at({differ[0]: sorted((_py(v) for v in seen[differ[0]]), key=in_order)}))
        else:
            out[str(int(i))] = said("h_only_at", at="; ".join(_set({h: _py(r[h]) for h in differ}) for _, r in seen.iterrows()))
    return out


def told_with(c: Dict[str, Any], limits: int) -> None:
    from svcore.sweep.conclude import with_limits
    with_limits([x["short"] for x in c["places"] if x["short"]] + ([c["chosen"]["now"]["short"]] if c["chosen"] and c["chosen"]["now"] else []), limits)


def finish(head: Dict[str, Any], limits: int) -> Dict[str, Any]:
    from svcore.sweep.conclude import GOALS, TEXTS, enough, with_limits, worded
    with_limits(head, limits)
    parts = [head["title"], *(y for x in head["lines"] for y in x["parts"])]
    parts += [y for x in parts for y in x["args"].get("items", [])]
    digits = enough([x["args"].get(k) for x in parts for k in GOALS])       # (read together, so told apart together)
    for x in reversed(parts) if digits > 4 else []:
        x["args"]["digits"] = digits
        x["text"] = worded(x["code"], x["args"], TEXTS)
    for x in head["lines"]:
        x["text"] = _joined(x["parts"])
    head["text"] = " / ".join([_plain(head["title"]["text"]), *(x["text"] for x in head["lines"])])
    return head


def _plain(t: str) -> str:
    return t.rstrip(". ")


def _joined(parts: Sequence[Dict[str, Any]]) -> str:
    t = " · ".join(_plain(x["text"]) for x in parts)
    return t[:1].upper() + t[1:] if parts and parts[0]["code"] not in ("h_set", "h_val") else t


def _open(x: Any) -> None:
    """★ -> ○ in every sentence of an answer."""
    from svcore.sweep.conclude import TEXTS, worded
    if isinstance(x, list):
        for y in x:
            _open(y)
    elif isinstance(x, dict):
        for y in x.values():
            if isinstance(y, (dict, list)):
                _open(y)
        if isinstance(x.get("args"), dict) and x.get("code") in TEXTS:
            if x["args"].get("n") == "*":
                x["args"]["n"] = "open"
            if "n" in x["args"] or "reasons" in x["args"]:
                x["text"] = worded(x["code"], x["args"], TEXTS)


def of_ranking(study: Any, c: Dict[str, Any], limits: int) -> Dict[str, Any]:
    """Several systems together: they have no one table to read, only their ranking (`c`: from_study.conclusion_of_study)."""
    best, state = c["best"], c["state"]
    can = bool(study.launcher.submit)
    if state == "missing":
        title, lines = said("h_not_back"), [_line([said("h_first_back", set=_set(best["values"]))], "none")] if best else []
    elif best is None:
        title, lines = said("h_none"), []
    else:
        title, lines = said("h_set", set=_set(best["values"])), [_line([next((x for x in c["said"] if x["code"] == "chance"), None)])] if state == "luck" else []
    mark = None if best is None or state == "missing" else "luck" if state == "luck" else "star"
    main = "run_again" if state == "missing" and can else first_action(state, c, can, False)
    return finish({"state": state, "mark": mark, "tone": "warn" if state == "missing" else None, "title": title, "title_set": None, "lines": lines, "notes": [], "main": main, "picture_title": []}, limits)


def before(study: Any) -> Dict[str, Any]:
    """The head of a study nothing was run of yet."""
    can = bool(study.launcher.submit)
    return finish({"state": "nothing", "mark": None, "tone": None, "title": said("h_nothing"), "title_set": None, "lines": [], "notes": [], "main": "start" if can else None, "picture_title": []}, 0)
