"""Which signal parted first - one answer, from the partings `investigate_runs.where_parted` found.

The earliest signal that left its own noise, when, how far in times its noise, and what followed it in time. Two that
left within what their times can be told by are one answer together: their order is not known (`divergence.ties`). "Came
first" and "followed" are about time; nothing here says what caused what. The screen, the report and the command line
print the same sentence of it (`app/reportparts_investigate.answer_sentence`)."""
from typing import Any, Dict, List

FOLLOWERS = 3               # named in the sentence; the rest are counted (the table lists them all)


def answer(res: Dict[str, Any]) -> Dict[str, Any]:
    """{kind: "first" | "shift" | "already" | "none", ...}. first: signals (the earliest, alone or together), t0, t1 (the window they
    left in), exact (one known moment), signal and times / of (the one farthest out, in its noise), stayed (of several:
    those still apart most of the time after), fromStart, then [{signals, after, about}], more, mayBeEarlier
    [{signal, t0, t1}] (known only to a window that began before the first left: its order cannot be told); left: how many signals
    cannot be judged ({few, unrelated, wanders})."""
    ranked = [x for x in res.get("ranked") or [] if not x.get("pseudo") and not x.get("artefact") and x.get("drift") != "walk"]
    judged = [x for x in ranked if not x.get("few")]
    left: Dict[str, int] = {"few": sum(1 for k in ("ranked", "already", "same") for x in res.get(k) or [] if x.get("few")),
            "unrelated": sum(1 for x in res.get("same") or [] if x.get("unrelated")),
            "wanders": sum(1 for x in res.get("same") or [] if x.get("wanders") and not x.get("unrelated"))}
    out: Dict[str, Any] = {"left": {k: v for k, v in left.items() if v}, "of": len(res.get("same") or []) + len(res.get("ranked") or [])}
    if (res.get("timeShift") or {}).get("explains") == "all":
        return {"kind": "shift", **out}
    if not judged:
        walks = [x["name"] for x in res.get("ranked") or [] if x.get("drift") == "walk"]
        before = len(res.get("already") or [])
        return {"kind": "already" if before else "none", "already": before, **({"walks": walks} if walks else {}), **out}
    groups: Dict[int, List[Dict[str, Any]]] = {}
    # WCH-1: known only to a wide window (`divergence.ties`): it does not decide who came first, and it is said that it may have
    unplaced = [x for x in judged if x.get("vague")]
    judged = [x for x in judged if not x.get("vague")] or judged
    for x in judged:
        groups.setdefault(x["group"], []).append(x)
    order = [groups[k] for k in sorted(groups)]
    first = order[0]
    lo, hi = res["range"]["t0"], res["range"]["t1"]
    t0 = max(lo, min(x["t"] - (x.get("tUncertainty") or 0.0) for x in first))
    t1 = min(hi, max(x["t"] + (x.get("tUncertainty") or 0.0) for x in first))
    top = max(first, key=lambda x: (x.get("timesOf") == "noise", x.get("times") or 0.0))      # one measure: a digit is no noise
    stayed = [x["name"] for x in first if x.get("stay", 0.0) > 0.5]
    then = []
    at = max(x["t"] for x in first)
    for later in order[1:]:
        unc = max(x.get("tUncertainty") or 0.0 for x in later + first)
        then.append({"signals": [x["name"] for x in later], "after": later[0]["t"] - at, "about": unc > 0})

    def window(x: Dict[str, Any]) -> List[float]:            # (it changed after its sample before: 19 .. 20 s of a 1 Hz signal)
        u = x.get("tUncertainty") or 0.0
        return [max(lo, x["t"] - max(u, 1.0 / (x.get("rate") or 1e9))), min(hi, x["t"] + u)]
    may = [{"signal": x["name"], "t0": window(x)[0], "t1": window(x)[1]} for x in unplaced if window(x)[0] <= t0]
    names = len(unplaced) - len(may) + sum(len(g["signals"]) for g in then)
    told: List[Dict[str, Any]] = []
    n = 0
    for g in then:
        if n >= FOLLOWERS:
            break
        told.append({**g, "signals": g["signals"][:FOLLOWERS - n]})
        n += len(told[-1]["signals"])
    return {"kind": "first", "signals": [x["name"] for x in first], "t0": t0, "t1": t1, "exact": t1 <= t0,
            "signal": top["name"], "times": top.get("times"), "in": top.get("timesOf", "noise"),
            "fromStart": all(x.get("fromStart") for x in first), "copy": all(x.get("copy") for x in first),
            **({"stayed": stayed} if 0 < len(stayed) < len(first) else {}),
            "then": told, "more": names - n, **({"mayBeEarlier": may} if may else {}), **out}
