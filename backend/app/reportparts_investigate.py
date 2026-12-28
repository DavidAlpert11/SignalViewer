"""IV7: the report's parts of the two investigations across files - computed again each time the report is built (a
LIVE case: "this analysis with these settings"), by the same functions the app's routes and the command line call
(svcore/investigate_runs.py: `where_parted` for /api/divergence and `signalviewer-cli parted`, `what_changed` for
/api/firstchange and `signalviewer-cli changed`) - no second implementation.

    [[parted]]                     where the first two open recordings parted (A = the first, B = the second)
    [[parted A B]]                 ... these two, by name or tag ("a name with spaces" in quotes)
    | align start|aligned|auto [SIGNAL]|state SIGNAL      how A is lined up with B (default: from each one's start)
    | from T0, to T1               a span (B's time, s); | event T: from the start up to a moment of B
    | signals NAME; NAME           only these (default: every signal both have; the unit may be left out, globs)
    | ignore 2%                    the sensitivity: ignore differences smaller than this share of a signal's range
    | top N, table                 rows in the table (default 15); no heat map

    [[changed FILE | from T0, to T1]]                     what changed first in FILE between two moments
    | compare OTHER, state SIGNAL  the same analysis on another recording, lined up from its start (or a state's)
    | signals NAME; NAME, top N    (default: every signal of FILE; 20 rows)

The parts write only Markdown and their picture (a PNG in the text): what `freeze` stores as a FROZEN case is the
same text, its picture kept as the session's asset. Earlier is a candidate, not a cause: where two runs parted shows
how a change spread, not what caused it - both parts say so.
"""
import base64
import fnmatch
import io
import re
import shlex
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from app.reportparts_base import Part, PartError, PALETTE, fmt, run_tag, secs, table

Tags = Optional[Dict[str, str]]          # the recordings' tags for the runs' roles: {"A": tag, "B": tag}

PARTED_TOP, CHANGED_TOP = 15, 20
HEAT_COLS = 600            # the heat map's columns: fewer than the picture's pixels across, so no column is lost
HEAT_DPI = 150
HEAT_WIDTH = 9.0           # inches: 1350 pixels, the plot area about 1000 of them


# ------------------------------------------------------------------ the recordings a part names
def pick(store, rids: Sequence[str], want: str, S_: Dict[str, Any]) -> str:
    """A recording as the text names it: its name (any case, the extension may be left out), its tag (A, B ...) or a
    part of its name that only it has."""
    w = want.strip().strip('"').lower()
    names = {r: store.get(r).name for r in rids}
    for key in (lambda r: names[r].lower(), lambda r: re.sub(r"\.[A-Za-z0-9]{1,8}$", "", names[r]).lower(),
                lambda r: run_tag(store, r).lower()):
        hit = [r for r in rids if key(r) == w]
        if len(hit) == 1:
            return hit[0]
    hit = [r for r in rids if w and w in names[r].lower()]
    if len(hit) == 1:
        return hit[0]
    raise PartError(S_["pa_no_rec"].format(name=want, list=", ".join(names[r] for r in rids)))


def _words(arg: str, S_: Dict[str, Any]) -> List[str]:
    try:
        got = shlex.split(arg)
    except ValueError:
        raise PartError(S_["pa_args"]) from None
    return [x for x in got if x.lower() not in ("vs", "against")]


def said(S_: Dict[str, Any], msg: str) -> str:
    """An analysis' refusal (English, svcore) in the report's language: the first of `pa_err`'s patterns it matches."""
    for pat, words in S_.get("pa_err") or ():
        m = re.fullmatch(pat, msg, re.S)
        if m:
            return words.format(*m.groups())
    return msg


def _signals(store, rid: str, want: Sequence[str], S_: Dict[str, Any]) -> List[str]:
    """`signals` as the file names them: the exact name, without its unit, any case, or a pattern."""
    from svcore.naming import SignalNameError, resolve_signal_name
    have = list(store.get(rid).run.signals)
    out: List[str] = []
    for n in want:
        if any(c in n for c in "*?") and n not in have:
            got = [x for x in have if fnmatch.fnmatchcase(x.lower(), n.lower())]
            if not got:
                raise PartError(S_["pa_no_match"].format(f=store.get(rid).name, n=n))
            out += got
            continue
        try:
            out.append(resolve_signal_name(have, n, store.get(rid).name))
        except SignalNameError as e:
            raise PartError(said(S_, str(e))) from None
    return list(dict.fromkeys(out))


def _ask(fn, src, req, S_: Dict[str, Any]):
    from svcore.investigate_runs import RequestError
    try:
        return fn(src, req)
    except RequestError as e:
        raise PartError(said(S_, str(e))) from None


# ------------------------------------------------------------------ Where they parted
def parted_request(store, rids: Sequence[str], arg: str, o: Dict, S_: Dict[str, Any]):
    """The part's text and options -> (the request where_parted answers, A's run, B's run). The same request the
    app's screen sends to /api/divergence."""
    from svcore.investigate_runs import PartedRequest
    names = _words(arg, S_)
    if len(names) > 2:
        raise PartError(S_["pa_args"])
    a = pick(store, rids, names[0], S_) if names else (rids[0] if rids else None)
    b = pick(store, rids, names[1], S_) if len(names) > 1 else next((r for r in rids if r != a), None)
    if a is None or b is None:
        return None, a, b
    if a == b:
        raise PartError(S_["pa_same_rec"].format(name=store.get(a).name))
    align, by = o.get("align", "start"), o.get("alignName")
    span = o.get("t0") is not None or o.get("t1") is not None
    if span and o.get("event") is not None:
        raise PartError(S_["pa_span_event"])
    req = PartedRequest(runsA=[a], runsB=[b], align=align, state=by if align == "state" else None,
                        alignSignal=by if align == "auto" else None, shiftBy=o.get("shiftBy"),
                        range="span" if span else "event" if o.get("event") is not None else "whole",
                        t0=o.get("t0", float("-inf")) if span else None, t1=o.get("t1", float("inf")) if span else None,
                        event=o.get("event"), signals=_signals(store, a, o.get("signals") or [], S_),
                        floor=float(o.get("ignore") or 0.0), cols=HEAT_COLS, reference=o.get("reference", "A"))
    return req, a, b


def parted_result(store, rids: Sequence[str], arg: str, o: Dict, S_: Dict[str, Any]) -> Optional[Tuple[Dict, str, str]]:
    req, a, b = parted_request(store, rids, arg, o, S_)
    if req is None:
        return None
    from svcore.investigate_runs import where_parted
    return _ask(where_parted, store._source(), req, S_), a, b


def parted(p: Part, rids: List[str], arg: str, o: Dict):
    st, S_ = p.store, p.S
    got = parted_result(st, rids, arg, o, S_)
    if got is None:
        p.say("*%s*" % S_["pa_need"])
        return
    res, a, b = got
    na, nb = st.get(a).name, st.get(b).name
    # the owner's decision (finding 21): the runs by the recordings' own tags, as the app shows them, never by role
    w0 = _Words(p.lang, {"A": run_tag(st, a), "B": run_tag(st, b)})
    tags = w0.tags
    if tags:
        S_ = {**S_, **_relabel({k: S_[k] for k in ("pa_intro", "pa_inputs_head", "pa_head", "pa_up", "pa_down", "pa_story", "pa_story_full")}, tags)}
    rng = res["range"]
    how = S_["pa_how"][res["align"]].format(state=(res.get("state") or {}).get("name", ""),
                                            value=_state_value(res.get("state")), signal=res.get("alignSignal") or "")
    shift = S_["pa_shift"].format(s=fmt(-res["shift"])) if abs(float(res.get("shift") or 0.0)) > 1e-12 else ""
    where = S_["pa_rng"][rng["kind"]].format(e=tsec(rng.get("event")))
    p.say(S_["pa_intro"].format(a=na, b=nb, how=how, shift=shift, rng=where, t0=tsec(rng["t0"]), t1=tsec(rng["t1"])))
    few = res.get("fewShared")
    p.say("**%s**" % answer_sentence(res, p.lang, tags))
    if few:                                       # finding 22: probably not runs of one system - said first
        p.say("**%s**" % S_["pa_few1" if few["common"] == 1 else "pa_few"].format(n=few["common"], a=few["a"], b=few["b"],
                                                                                  ta=w0.L("A"), tb=w0.L("B")))
    p.say("*%s*" % S_["pa_caveat"])
    # what the reader asks first: what was changed between the runs
    if res["inputs"]:
        p.say(S_["pa_inputs"])
        p.say(table(S_["pa_inputs_head"], [[x["name"], fmt(x["a"]), fmt(x["b"])] for x in res["inputs"]]))
    else:
        p.say(S_["pa_inputs_none"])
    if res.get("timeShift"):                     # IV10: a shift in time differs too - a row here; said in full above
        p.say("%s." % shift_row(res["timeShift"], p.lang, tags))
    only = [S_["pa_only"].format(side=side, n=len(res[k]), list=_list(res[k], 8)) for side, k in ((w0.L("A"), "onlyA"), (w0.L("B"), "onlyB")) if res[k]]
    if res.get("stampsDiffer"):                  # M2: a date or a GPS week differs as any two recordings' do - not an input
        p.say(S_["pa_stamps"].format(list=", ".join("%s %s / %s" % (x["name"], fmt(x["a"]), fmt(x["b"])) for x in res["stampsDiffer"])))
    # the names not matched one to one, as the screen and the CLI say them: paired apart from a unit in the name (U3),
    # units that differ (not compared)
    paired = res.get("pairedAs") or []
    if paired:
        only.append(S_["pa_paired"].format(n=len(paired), list=", ".join("%s = %s" % (short_name(x["a"], TEXT_NAME), short_name(x["b"], TEXT_NAME))
                                                                        for x in paired[:8]) + (" …" if len(paired) > 8 else "")))
    if res.get("unitsDiffer"):
        only.append(S_["pa_units"].format(list=", ".join("%s / %s" % (short_name(x["a"], TEXT_NAME), short_name(x["b"], TEXT_NAME))
                                                         for x in res["unitsDiffer"][:8]) + (" …" if len(res["unitsDiffer"]) > 8 else "")))
    if only:
        p.say(" ".join(only))
    told = story(p, res, o.get("story", "brief"), tags, S_)
    span = (float(rng["t0"]), float(rng["t1"]))
    ranked = res["ranked"]
    top = max(1, int(o.get("top") or PARTED_TOP))
    shown = ranked[:top]
    if ranked:
        ties = _ties(res.get("groups") or [])
        sh = res.get("timeShift") or {}
        if sh.get("explains") == "all":           # IV10: these are the shift's, not findings of their own
            p.say("*%s*" % S_["st"]["shift_before"].format(s=_iso(p.lang)(shift_number(sh["later"], sh["uncertainty"]))))
        m = len(ranked) + len(res["already"]) + len(res["same"])
        p.say(S_["pa_ranked"].format(n=len(ranked), m=m, tie=S_["pa_tie"] if any(x["name"] in ties for x in shown) else ""))
        notes = any(_note(x, S_) for x in shown)
        p.say(table(S_["pa_head"] + ([S_["pa_note"]] if notes else []),
                    [parted_row(x, i, ties, S_, span) + ([_note(x, S_)] if notes else []) for i, x in enumerate(shown)]))
        if len(ranked) > len(shown):
            p.say("*%s*" % S_["pa_more"].format(n=len(ranked) - len(shown), list=_list([x["name"] for x in ranked[len(shown):]], 20)))
        if not o.get("table"):
            drawn = [(i + 1, x) for i, x in enumerate(shown) if x.get("heat")]    # a signal made here (the attitudes' angle) has no row
            png = heat_png([x for _, x in drawn], rng["t0"], rng["t1"], p.lang, event=rng.get("event"), marks=told,
                           numbers=[n for n, _ in drawn])
            p.say("![%s](data:image/png;base64,%s)" % (S_["pa_heat_alt"], base64.b64encode(png).decode("ascii")))
            p.say("*%s*" % S_["pa_heat_cap"])
        x = ranked[0]
        given = res["inputs"][:3]                                     # the answer's line: what was changed, where it shows first
        arrow = "%s %s → %s" if p.lang == "en" else "\u2066%s %s → %s\u2069"    # in RTL: "0.05 → 0.055" read the other way
        inputs = S_["pa_hl_inputs"].format(list=", ".join(arrow % (_bare(c["name"]), fmt(c["a"]), fmt(c["b"])) for c in given)
                                           + (" …" if len(res["inputs"]) > 3 else "")) if given else ""
        p.hl("warn", 2.0, S_["pa_hl"].format(a=na, b=nb, said=answer_sentence(res, p.lang, tags), inputs=inputs),
             key="parted", t=(float(x["t"]), float(x["t"])), run=b)
    else:
        p.say("*%s*" % none_said(res, S_) + ("  \n%s" % short_head(res, S_) if short_head(res, S_) else ""))
    if res["already"]:
        p.say(S_["pa_already"].format(n=len(res["already"]), list="; ".join(
            S_["pa_already_one"].format(name=short_name(x["name"], TEXT_NAME), t=_when(x, S_)) for x in res["already"])))
    same = [x["name"] for x in res["same"]]
    p.say(S_["pa_same"].format(n=len(same), list=_list(same, 12) if same else "—"))
    noise = [x["name"] for x in res["same"] if x.get("onlyNoise")]   # no course in either run to compare
    if noise:
        p.say(S_["pa_only_noise"].format(n=len(noise), list=_list(noise, 12)))
    apart = [x["name"] for x in res["same"] if x.get("unrelated")]   # 'the same' of level and spread only
    if apart:
        p.say(S_["pa_unrelated"].format(n=len(apart), list=_list(apart, 12)))
    short = short_said(res, S_)
    if short:
        p.say(short)
    if res["skipped"]:
        p.say(S_["pa_left"].format(n=len(res["skipped"]), list="; ".join(
            "%s (%s)" % (short_name(x["name"], TEXT_NAME), S_["pa_skip"].get(x["skip"], x["skip"])) for x in res["skipped"])))
    if res.get("nodata"):
        p.say(S_["pa_nodata"].format(n=len(res["nodata"]), list=_list(res["nodata"], 12)))


def story(p: Part, res: Dict, how: str, tags: Tags = None, S2: Optional[Dict[str, Any]] = None) -> List[Tuple[int, float]]:
    """IV9: *Where to look first* and *What happened, in order* - the brief account (`story full`: every line; `story
    off`: none), one sentence per event in the report's language. Returns the lines told, (number, time), for the heat
    map's marks."""
    S_, lang = S2 or p.S, p.lang
    st = res.get("story") or []
    if how == "off" or not st:
        return []
    ref = res.get("reference", "A")
    span = (float(res["range"]["t0"]), float(res["range"]["t1"]))
    line = look_first(res.get("lookFirst"), ref, lang, label=False, rng=span, tags=tags)
    said_ref = _Words(lang, tags).L(ref)
    if line:
        p.say("**%s:** %s" % (S_["st"]["look_label"], line))
    shown = st if how == "full" else [e for e in st if e.get("brief")]
    p.say(S_["pa_story_full"].format(ref=said_ref, m=len(st)) if how == "full" else
          S_["pa_story"].format(ref=said_ref, n=len(shown), m=len(st), hint=p.hint("story") if len(shown) < len(st) else ""))
    if (res.get("timeShift") or {}).get("explains") == "all":       # IV10: nothing below is a finding of its own
        p.say("*%s*" % S_["st"]["shift_all_note"])
    p.say(table(S_["pa_story_head"], [["%d" % (k + 1), story_at(e, lang, span), story_sentence(e, ref, lang, tags, span)] for k, e in enumerate(shown)]))
    if res.get("storyLeft"):
        p.say("*%s*" % S_["pa_story_left"].format(n=res["storyLeft"]))
    return [(k + 1, float(e["t"])) for k, e in enumerate(shown)]


def _note(x: Dict, S_: Dict[str, Any]) -> str:
    """What a ranked signal is beside a parting: the attitudes' angle (a signal made here), an artefact of the angles,
    a consequence after the cascade, a drift of two sums of noise."""
    N = S_["pa_notes"]
    return "; ".join(N[k] for k, on in (("attitudeAngle", x.get("pseudo") == "attitudeAngle"), ("artefact", bool(x.get("artefact"))),
                                         ("afterCascade", bool(x.get("afterCascade"))), ("drift", bool(x.get("drift"))),
                                         ("copy", bool(x.get("copy"))), ("fromStart", bool(x.get("fromStart")))) if on)


def _state_value(state: Optional[Dict]) -> str:
    if not state:
        return ""
    return str(state.get("text") or fmt(state.get("value")))


def _list(names: Sequence[str], most: int) -> str:
    return ", ".join(short_names(list(names[:most]))) + (" …" if len(names) > most else "")


def _ties(groups: Sequence[Dict]) -> Dict[str, str]:
    """A tie's signals -> its letter (a, b ...): parted together, their order cannot be told."""
    out: Dict[str, str] = {}
    letters = iter("abcdefghijklmnopqrstuvwxyz")
    for g in groups:
        if len(g["names"]) > 1:
            ch = next(letters, "*")
            for n in g["names"]:
                out[n] = ch
    return out


def short_said(res: Dict, S_: Dict[str, Any], most: int = 8) -> str:
    """Differences beyond the threshold for 1 - 2 samples, before any parting (the core's `short`): a quiet note -
    too short to be a parting, said so it is not missed. "" when there are none."""
    xs = [x for key in ("ranked", "already", "same") for x in res.get(key) or [] if x.get("short")]
    one = [(S_["pa_short_once"] if x["short"]["count"] == 1 else S_["pa_short_one"]).format(
        name=_bare(x["name"]), n=x["short"]["count"], t=sec(x["short"]["t"])) for x in xs]
    return S_["pa_short"].format(list="; ".join(one[:most]) + (" …" if len(one) > most else "")) if one else ""


def short_head(res: Dict, S_: Dict[str, Any]) -> str:
    """Nothing parted, but some signals differ for single samples: a quiet second line under the headline (the notes
    themselves are below) - "" when none do."""
    k = sum(1 for key in ("ranked", "already", "same") for x in res.get(key) or [] if x.get("short"))
    return "" if not k else S_["pa_short_head1"] if k == 1 else S_["pa_short_head"].format(n=k)


def none_said(res: Dict, S_: Dict[str, Any]) -> str:
    """Nothing parted: the runs stayed within their thresholds - or, where some signals share no common variation
    (`unrelated`: two byte streams), nothing that can be compared parted; never "the same" for those."""
    k = sum(1 for x in res.get("same") or [] if x.get("unrelated"))
    return S_["pa_none_unrelated1"] if k == 1 else S_["pa_none_unrelated"].format(n=k) if k else S_["pa_none"]


def tsec(v: Optional[float]) -> str:
    """A moment in seconds as precisely as the recordings say it (291.717, not 291.7): where to put a cursor."""
    return "—" if v is None else sec(v, 6)


SHARE_CAP = 1000.0      # of a reference that stood still (all zeros) there is no percent of its range to say: 3e16 % says nothing
STRENGTH_CAP = 999.0    # how far beyond its usual noise a change is said, up to this (the screen's cap too): a signal
                        # still before the moment has a noise of ~0 and a ratio of 1e14 that means only "any change"


def strength(v: Optional[float]) -> str:
    """What changed's strength (x its usual noise) as a reader uses it: capped at STRENGTH_CAP ("> 999")."""
    if v is None:
        return "—"
    return "> %g" % STRENGTH_CAP if v > STRENGTH_CAP else "%.3g" % v


def change_said(x: Dict, S_: Dict[str, Any]) -> Tuple[str, str]:
    """(what changed, how much) of one changed signal (svcore/firstchange.py `kind`) - the screen's words (changeSaid.ts)."""
    kind, K, Z = x.get("kind"), S_["wc_kind"], S_["wc_size"]
    if kind == "scatter":
        return K["more" if x.get("up") else "less"], Z["scatter"].format(x="%.2g" % x["times"]) if x.get("times") else Z["steps"]
    if kind == "frozen":
        return K["frozen"], Z["frozen"].format(s="%.3g" % x["seconds"])
    size = Z["steps"] if x.get("of") == "steps" else strength(x.get("strength"))
    if kind == "cycle":
        return K["cycle"], size
    if kind == "slope":
        before, after = x["slopes"]
        way = "turned" if before * after < 0 and abs(after) > 0.1 * abs(before) else ("" if before > 0 else "drops_") + ("faster" if abs(after) > abs(before) else "slower")
        return K[way], size
    return S_["wc_up"] if x.get("up") else S_["wc_down"], size


def sec(t: float, sig: int = 4) -> str:
    """A moment, whatever its magnitude (U1): `sig` significant digits, but never fewer decimals than a moment of
    10^(sig-1) s gets - a clock in epoch seconds (1.7e9) keeps its hundredths ("1702912345.25", never "1.7e+09"); the
    same rule as the screen's (frontend partedStory.ts `sec`)."""
    t = float(t)
    if np.isfinite(t) and 0 < abs(t) < 1e-3:                         # below a ms: never an exponent - 0 at 4 digits
        return "0" if round(t, sig - 1) == 0 else _strip("%.*f" % (sig - 1, t))
    if not np.isfinite(t) or abs(t) < 10 ** (sig - 1):
        return _g(t, ".%dg" % sig)
    return _strip("%.*f" % (sig // 2, t))


def _strip(x: str) -> str:
    return x.rstrip("0").rstrip(".") if "." in x else x


def moments(ts: Sequence[float], sig: int = 4) -> List[str]:
    """Moments said together (a window's two ends): as `sec`, with more digits until different moments read
    differently (U2); a moment within a billionth of the other's size of zero is 0 (the float left of t - u: "between
    6.384e-15 and 0.76 s" is the range's start)."""
    big = max([abs(float(t)) for t in ts] + [1.0])
    ts = [0.0 if abs(float(t)) < 1e-9 * big else float(t) for t in ts]
    return _apart(ts, lambda v, k: sec(v, k), sig)


def nums(vs: Sequence[float], sig: int = 4) -> List[str]:
    """Numbers said together (a value and the range it left, a jump's two ends): `sig` significant digits each, more
    for those that read like a different one, until two different numbers never read the same (U2: "35.64 .. 35.64",
    "34.87 -> 34.87"). The screen's rule too."""
    return _apart(vs, lambda v, k: _g(v, ".%dg" % k), sig)


def _apart(vs: Sequence[float], f, sig: int) -> List[str]:
    """Each number with `sig` digits; only those that read like a different one get more (both of the pair)."""
    ks = [sig] * len(vs)
    while True:
        out = [f(v, k) for v, k in zip(vs, ks)]
        clash = {i for a in range(len(vs)) for b in range(a) if out[a] == out[b] and float(vs[a]) != float(vs[b]) for i in (a, b)}
        if not clash or max(ks) >= 17:
            return out
        for i in clash:
            ks[i] += 1


Range = Optional[Tuple[float, float]]


def between(t: float, u: float, S_: Dict[str, Any], rng: Range = None, i=lambda v: v) -> str:
    """An uncertain moment as the time window it lies in - "between 2.92 and 4.4 s", as the screen says it ("3.66 ± 0.74"
    reads like a size); within the range looked at (`rng`). `i` isolates a number (the account's Hebrew)."""
    lo, hi = rng if rng else (-np.inf, np.inf)
    a, b = moments([max(lo, t - u), min(hi, t + u)])
    return S_["st"]["between"].format(a=i(a), b=i(b))


def _when(x: Dict, S_: Dict[str, Any], rng: Range = None) -> str:
    u = float(x.get("tUncertainty") or 0.0)
    return between(float(x["t"]), u, S_, rng) if u > 0 else tsec(x["t"])


def parted_row(x: Dict, i: int, ties: Dict[str, str], S_: Dict[str, Any], rng: Range = None) -> List[str]:
    """One ranked signal as the table says it: rank (and its tie's letter), the signal, when it parted (uncertain: the
    window it lies in), the largest A - B and when, A above / below B where it parted, the threshold and what set it,
    which it follows - a lag only as "the same shape, behind" (never read as the time between two partings)."""
    pk = x.get("peak") or {}
    f = x.get("follows")
    if not f:
        fol = "—"
    elif f.get("lag") is not None:
        fol = S_["pa_follows_lag"].format(name=f["name"], lag=secs(f["lag"]))
    else:
        fol = S_["pa_follows_order"].format(name=f["name"])
    rank = "%d" % (i + 1) + (" (%s)" % ties[x["name"]] if x["name"] in ties else "")
    return [rank, x["name"], _when(x, S_, rng), S_["pa_at"].format(d=fmt(pk.get("d")), t=tsec(pk.get("t"))),
            S_["pa_up"] if x.get("up") else S_["pa_down"],
            _threshold(x, S_), fol]


def _threshold(x: Dict, S_: Dict[str, Any]) -> str:
    """The threshold crossed at the parting (`thresholdAt`; a noise that grows has a threshold that grows) and what set
    it; "—" for a signal made here (the attitudes' angle has none)."""
    v = x.get("thresholdAt", x.get("threshold"))
    if v is None:
        return "—"
    return S_["pa_thr"].format(v=fmt(v), by=S_["pa_by"].get(x.get("thresholdFrom"), x.get("thresholdFrom") or ""))


# ------------------------------------------------------------------ the heat map, as a picture
HEAT_LO, HEAT_HI = 0.1, 1000.0      # svcore/divergence.py's heatScale: below a tenth of the threshold - background


def heat_matrix(rows: Sequence[Dict]) -> np.ndarray:
    """The picture's data: one row per signal (the ranking's order), each column the largest |A - B| / threshold
    in it over every sample (the analysis' `heat`); NaN where the two runs have no samples together."""
    return np.array([[np.nan if v is None else float(v) for v in x["heat"]] for x in rows], dtype=np.float64).reshape(len(rows), -1)


MARK_PX_PER_CHAR = 8.5     # a digit at font size 7 at the picture's 150 dpi, in pixels (with a little room)


def _mark_labels(marks: Sequence[Tuple[int, float]], t0: float, t1: float) -> List[Tuple[float, str]]:
    """The account's lines on the time axis: one tick per moment; lines whose numbers would touch share one tick
    ("3-5", or "3,5"), so the numbers never overprint, however many lines the full account has."""
    px = HEAT_WIDTH * HEAT_DPI * 0.7 / max(t1 - t0, 1e-12)            # the plot area's pixels a second

    def said(ns: List[int]) -> str:
        ns = sorted(ns)
        return "%d-%d" % (ns[0], ns[-1]) if len(ns) > 2 and ns[-1] - ns[0] == len(ns) - 1 else ",".join(str(n) for n in ns)
    out: List[Tuple[float, List[int]]] = []
    for n, t in sorted(marks, key=lambda m: m[1]):
        if not t0 <= t <= t1:
            continue
        if out:
            room = (len(said(out[-1][1])) + len(str(n))) / 2 * MARK_PX_PER_CHAR + 6
            if (t - out[-1][0]) * px < room:
                out[-1][1].append(n)
                continue
        out.append((t, [n]))
    return [(t, said(ns)) for t, ns in out]


def heat_png(rows: Sequence[Dict], t0: float, t1: float, lang: str = "en", event: Optional[float] = None,
             marks: Sequence[Tuple[int, float]] = (), numbers: Optional[Sequence[int]] = None) -> bytes:
    """The heat map: one row per ranked signal in the ranking's order, colour = |A - B| / threshold on the
    analysis' log scale (white below a tenth of it, a cool grey up to it, warm above it: 1 = the threshold, where
    the colour turns), the parting time marked with its uncertainty, a legend. Every column is a pixel or more wide:
    no column - so no sample - is lost. Time runs left to right in either language."""
    from matplotlib.colors import LinearSegmentedColormap, Normalize
    from matplotlib.lines import Line2D
    from matplotlib.transforms import ScaledTranslation

    from app.report import FIG_THEME, _bidi, _pyplot, figure_bytes
    from app.reportparts_base import S
    W = S.get(lang, S["en"])
    words = lambda k: _bidi(W[k], rtl=lang == "he")                      # noqa: E731
    th = FIG_THEME["light"]
    m = heat_matrix(rows)
    lo, hi = np.log10(HEAT_LO), np.log10(HEAT_HI)
    turn = (0.0 - lo) / (hi - lo)                                     # where the threshold (ratio 1) sits
    cmap = LinearSegmentedColormap.from_list("parted", [(0.0, "#ffffff"), (turn - 1e-3, "#b9c7d6"), (turn, "#f2c14e"),
                                                        ((turn + 1) / 2, PALETTE[1]), (1.0, "#5c1300")]
                                            ).with_extremes(bad="#e9ecef", under="#ffffff")
    with np.errstate(divide="ignore", invalid="ignore"):
        z = np.log10(np.clip(m, HEAT_LO * 0.999, HEAT_HI))
    plt = _pyplot()
    n = max(1, len(rows))
    fig, ax = plt.subplots(figsize=(HEAT_WIDTH, 0.34 * n + 1.5), dpi=HEAT_DPI)
    fig.patch.set_facecolor(th["bg"])
    img = ax.imshow(np.ma.masked_invalid(z), aspect="auto", interpolation="nearest", cmap=cmap,
                    norm=Normalize(vmin=lo, vmax=hi), extent=(t0, t1, n, 0))
    for i, x in enumerate(rows):
        t, u = x.get("t"), float(x.get("tUncertainty") or 0.0)
        if t is None:
            continue
        if u > 0:
            ax.plot([max(t0, t - u), min(t1, t + u)], [i + 0.5, i + 0.5], color="#1f2a36", linewidth=1.0, solid_capstyle="butt")
        ax.plot([t, t], [i + 0.08, i + 0.92], color="#1f2a36", linewidth=2.0)
    if event is not None and t0 <= event <= t1:
        ax.axvline(event, color="#1f2a36", linestyle="--", linewidth=1.0)
    told = _mark_labels(marks, t0, t1)
    if told:                                                          # IV9: the account's lines, by their numbers, on top
        top = ax.secondary_xaxis("top")
        top.set_xticks([t for t, _ in told])
        top.set_xticklabels([lab for _, lab in told], fontsize=7, color=th["fg"])
        top.tick_params(axis="x", length=4, colors=th["fg"], pad=1)
        top.set_xlabel(words("pa_heat_story"), fontsize=7, color=th["axis"], labelpad=2)
    ax.set_yticks([i + 0.5 for i in range(n)])
    ax.set_yticklabels(["%d. %s" % (numbers[i] if numbers else i + 1, nm) for i, nm in enumerate(short_names([x["name"] for x in rows], HEAT_LABEL))],
                       fontsize=8, color=th["fg"])
    ax.set_ylim(n, 0)
    ax.set_xlim(t0, t1)
    from matplotlib.ticker import FuncFormatter                       # a moment as the text says it: no "+1.7e9" offset
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: sec(v, 6)))
    ax.set_xlabel(words("pa_heat_axis"), fontsize=8, color=th["axis"])
    ax.tick_params(axis="x", labelsize=8, colors=th["axis"])
    for s in ax.spines.values():
        s.set_color(th["grid"])
    bar = fig.colorbar(img, ax=ax, pad=0.015, fraction=0.04, extend="min")
    ticks = [-1.0, 0.0, 1.0, 2.0, 3.0]
    bar.set_ticks(ticks)
    bar.set_ticklabels(["0.1", _bidi("1 " + W["pa_heat_thr"]), "10", "100", "≥1000"])
    bar.ax.tick_params(labelsize=7, colors=th["axis"])
    # a formula reads left to right in Hebrew too ("|A − B| / סף"; a right-to-left line put "סף" first)
    bar.set_label(_bidi(W["pa_heat_bar"]), fontsize=8, color=th["axis"])
    keys = [Line2D([0], [0], color="#1f2a36", linewidth=2.0, marker="|", markersize=8, linestyle="none", label=words("pa_heat_mark")),
            Line2D([0], [0], color="#e9ecef", linewidth=6, label=words("pa_heat_nodata"))]
    if event is not None:
        keys.append(Line2D([0], [0], color="#1f2a36", linestyle="--", linewidth=1.0, label=words("pa_heat_event")))
    under = ax.transAxes + ScaledTranslation(0, -34 / 72, fig.dpi_scale_trans)     # under the time axis' title: the top is the account's
    ax.legend(handles=keys, loc="upper left", bbox_to_anchor=(0.0, 0.0), bbox_transform=under, ncol=len(keys), fontsize=7,
              frameon=False, borderaxespad=0.0, handlelength=1.6)
    fig.tight_layout()
    width = ax.get_window_extent().width                             # every column at least a pixel: none dropped -
    if m.shape[1] > width:                                           # the labels took the room: the picture grows
        fig.set_figwidth(fig.get_figwidth() + (m.shape[1] - width) / fig.dpi + 0.2)
        fig.tight_layout()
    return figure_bytes(fig, "png")


HEAT_LABEL = 36         # a signal's name beside the heat map: at most this many characters (its middle left out - the
                        # table below has it whole); a name of 60 or 200 characters must not take the map's pixels


TEXT_NAME = 48          # a signal's name in a sentence or a list: at most this many characters (the table has it whole)


def short_name(name: str, most: int = HEAT_LABEL) -> str:
    """A name shortened in its middle to `most` characters: its start and its end (the unit) are what tell it."""
    if len(name) <= most:
        return name
    k = most - 1
    return name[:(k + 1) // 2] + "…" + name[len(name) - k // 2:]


def short_names(names: Sequence[str], most: int = TEXT_NAME) -> List[str]:
    """Names listed together, each shortened as `short_name`; two different names that would read the same keep more of
    their END (where names of one system differ: "..._alpha [A]" / "..._beta [A]") within the same length, else grow
    (the screen's shortNames, the same rule)."""
    ks = [most] * len(names)
    tails = [(most - 1) // 2] * len(names)

    def cut(n: str, k: int, tail: int) -> str:
        return n if len(n) <= k else n[:max(1, k - 1 - tail)] + "…" + n[len(n) - tail:]
    while True:
        out = [cut(n, k, tl) for n, k, tl in zip(names, ks, tails)]
        clash = {i for a in range(len(names)) for b in range(a) if out[a] == out[b] and names[a] != names[b] for i in (a, b)}
        if not clash:
            return out
        for i in clash:
            if tails[i] < ks[i] - 4:
                tails[i] += 2
            else:
                ks[i] += 8
                tails[i] = (ks[i] - 1) // 2


# ------------------------------------------------------------------ What changed
def changed_result(store, rids: Sequence[str], arg: str, o: Dict, S_: Dict[str, Any]) -> Optional[Tuple[Dict, str, Optional[str]]]:
    """The part's text and options -> (what_changed's answer, the recording looked at, the compared one). The same
    request the app's What changed sends to /api/firstchange."""
    from svcore.investigate_runs import ChangedRequest, what_changed
    names = _words(arg, S_)
    if len(names) > 1:
        raise PartError(S_["wc_args"])
    if not rids:
        return None
    rid = pick(store, rids, names[0], S_) if names else rids[0]
    if o.get("t0") is None or o.get("t1") is None:
        raise PartError(S_["wc_need_span"])
    other = pick(store, [r for r in rids if r != rid], o["compare"], S_) if o.get("compare") else None
    sigs = ["%s/%s" % (rid, n) for n in _signals(store, rid, o.get("signals") or [], S_)]
    req = ChangedRequest(a=float(o["t0"]), b=float(o["t1"]), sigs=sigs, runs=[] if sigs else [rid], recording=[rid],
                         compare=[other] if other else [], align="state" if o.get("alignName") else "start",
                         state=o.get("alignName"))
    return _ask(what_changed, store._source(), req, S_), rid, other


def changed(p: Part, rids: List[str], arg: str, o: Dict):
    """What changed between two moments - as the app's What changed adds it to the report (its frozen text,
    WhatChanged.tsx changedText): the moment and the recording, the sentence of its verdict, the signals with their
    first change; with `compare`, the other recording's column."""
    st, S_ = p.store, p.S
    got = changed_result(st, rids, arg, o, S_)
    if got is None:
        p.say("*%s*" % S_["pa_need"])
        return
    res, rid, other = got
    name = st.get(rid).name
    a, b = float(o["t0"]), float(o["t1"])
    if res["noRoom"]:
        p.say("*%s*" % S_["wc_noroom"].format(rec=name, a=tsec(a)))
        return
    p.say(S_["wc_head"].format(a=tsec(a), b=tsec(b), rec=name))
    items = [x for x in res["items"] if not x.get("skip")]
    live = sorted([x for x in items if x["status"] == "changed" and x.get("t") is not None], key=lambda x: x["t"])
    timed = [x for x in live if not x.get("isEvent")]
    rel = lambda v: ("+" if v - a >= 0 else "") + "%.4g" % (v - a)                # noqa: E731
    if timed:
        first, likely = timed[0], max(timed, key=lambda x: x.get("score") or 0.0)
        p.say(S_["wc_summary1" if len(live) == 1 else "wc_summary"].format(
            n=len(live), first=first["name"], abs=tsec(first["t"]), at=rel(first["t"]), likely=likely["name"]))
    b0, b1 = res["base"]
    p.say(S_["wc_base"].format(b0=tsec(b0), b1=tsec(b1)) + " *%s*" % S_["wc_caveat"])
    ev = [x for x in live if x.get("isEvent")]
    if ev:
        p.say(S_["wc_event"].format(list=", ".join("%s (%s)" % (x["name"], S_["wc_at"].format(t=tsec(x["t"]))) for x in ev)))
    cmp = res.get("compared")
    top = max(1, int(o.get("top") or CHANGED_TOP))
    shown = timed[:top]
    if shown:
        head = list(S_["wc_cols"])
        with_cmp = bool(cmp and cmp.get("items"))
        if with_cmp and other:
            head.append(S_["wc_col_in"].format(name=st.get(other).name))
        rows = []
        for x in shown:
            r = [x["name"], rel(x["t"]), *change_said(x, S_),
                 "—" if x.get("score") is None else "%d" % round(100 * float(x["score"]))]
            if with_cmp and cmp:
                c = cmp["items"].get(x["name"]) or {"status": "missing"}
                r.append(S_["wc_in"].get(c["status"], c["status"]).format(rel=("+" if (c.get("rel") or 0) >= 0 else "") + ("—" if c.get("rel") is None else "%.4g" % c["rel"])))
            rows.append(r)
        p.say(table(head, rows))
        if len(timed) > len(shown):
            p.say("*%s*" % S_["wc_more"].format(n=len(timed) - len(shown), list=_list([x["name"] for x in timed[len(shown):]], 20)))
        x = shown[0]
        p.hl("info", 1.5, S_["wc_hl"].format(rec=name, n=len(live), a=tsec(a), b=tsec(b), name=x["name"], t=tsec(x["t"])),
             key="changed", t=(float(x["t"]), float(x["t"])), run=rid)
    elif not ev:
        p.say("*%s*" % S_["wc_none"])
    if cmp is not None and other:
        oname = st.get(other).name
        if not cmp.get("items"):
            p.say(S_["wc_cmp_failed"].format(name=oname, why=S_["wc_why"].get(cmp.get("why") or "", cmp.get("why") or "")))
        else:
            how = S_["wc_cmp_how"]["state" if cmp.get("align") == "state" else "start"].format(state=(cmp.get("state") or {}).get("name", ""))
            p.say(S_["wc_cmp"].format(name=oname, how=how, s=fmt(cmp.get("shift"))))
    same = [x["name"] for x in items if x["status"] == "same"]
    p.say(S_["wc_same"].format(n=len(same), list=_list(same, 12) if same else "—"))
    unsure = [x["name"] for x in items if x["status"] == "unsure"]
    if unsure:
        p.say(S_["wc_unsure"].format(n=len(unsure), list=_list(unsure, 12)))
    if res["skipped"]:
        p.say(S_["wc_left"].format(list=", ".join("%s: %d" % (S_["pa_skip"].get(k, k), n) for k, n in res["skipped"].items())))
    nodata = [x["name"] for x in items if x["status"] == "nodata"]
    if nodata:
        p.say(S_["wc_nodata"].format(n=len(nodata), list=_list(nodata, 12)))


# ------------------------------------------------------------------ a frozen case
def _fnv(data: bytes) -> str:
    """The asset id the app gives a picture (reportPaste.ts: FNV-1a over its bytes, 8 hex digits)."""
    x = 2166136261
    for c in data:
        x = ((x ^ c) * 16777619) & 0xFFFFFFFF
    return "%08x" % x


def freeze(store, ref: str, runs: Optional[Sequence[str]] = None, lang: str = "en") -> Dict[str, Any]:
    """A case FROZEN: the part `ref` as written between [[ ]] ("parted A B | from 2, to 8", "changed run.csv | from
    2, to 8") built once now, for a closed investigation - its Markdown as a delivered report says it (no editing
    hints), each picture moved out of the text into an asset the session keeps (`![...](asset:<id>)`,
    ws.report.assets). Returns {"markdown", "assets": {id: {name, mime, data (base64), w, h}}}.
    Raises PartError (its message is the reader's) when the part cannot be built."""
    from PIL import Image

    from app.reportparts import expand_all
    target, _, rest = ref.partition("|")
    head = target.strip().split()[0].lower() if target.strip() else ""
    if head not in ("parted", "changed"):
        raise PartError("freeze: a case is [[parted ...]] or [[changed ...]], not \"%s\"." % ref.strip())
    items: List[Dict[str, Any]] = [{"kind": "part", "part": head, "arg": target.strip()[len(head):].strip(),
                                    "opts": [x.strip() for x in rest.split(",") if x.strip()], "runs": list(runs) if runs else None}]
    md, _ = expand_all(store, "\u27e60\u27e7", items, lang, final=True)
    if items[0].get("kind") == "error":
        raise PartError(str(items[0].get("error")))
    assets: Dict[str, Dict[str, Any]] = {}

    def keep(m: "re.Match[str]") -> str:
        data = m.group(2)
        raw = base64.b64decode(data)
        aid = _fnv(raw)
        w, h = Image.open(io.BytesIO(raw)).size
        assets[aid] = {"name": m.group(1) or head, "mime": "image/png", "data": data, "w": w, "h": h}
        return "![%s](asset:%s)" % (m.group(1), aid)
    md = re.sub(r"!\[([^\]]*)\]\(data:image/png;base64,([A-Za-z0-9+/=]+)\)", keep, md)
    return {"markdown": md.strip() + "\n", "assets": assets}


# ------------------------------------------------------------------ the account of a divergence (IV9), in words
def _iso(lang: str):
    """A name or a number inside a sentence: kept whole and left to right in a right-to-left one (Unicode isolates)."""
    return (lambda x: "\u2068%s\u2069" % x) if lang == "he" else (lambda x: str(x))


def _bare(name: str) -> str:
    """A name in a sentence: without its unit, shortened in its middle (TEXT_NAME)."""
    return short_name(_unitless(name), TEXT_NAME)


def _unitless(name: str) -> str:
    return re.sub(r"\s*\[[^\]]*\]\s*$", "", name)


def _g(v: float, spec: str) -> str:
    return format(float(v), spec)


def _relabel(x: Any, tags: Dict[str, str]) -> Any:
    """The account's templates with each standalone A / B (never a {placeholder}) as the recordings' tags - at once."""
    if isinstance(x, dict):
        return {k: _relabel(v, tags) for k, v in x.items()}
    if isinstance(x, list):
        return [_relabel(v, tags) for v in x]
    if isinstance(x, str):
        return re.sub(r"(?<![\w{])([AB])(?![\w}])", lambda m: tags[m.group(1)], x)
    return x


class _Words:
    """One language's sentences of the account (S[lang]["st"]); the numbers formatted as the command line prints them."""

    def __init__(self, lang: str, tags: Tags = None):
        from app.reportparts_base import S
        self.W = S.get(lang, S["en"])["st"]
        self.i = _iso(lang)
        self.tags = tags if tags and tags.get("A") and tags.get("B") and tags["A"] != tags["B"] and (tags["A"], tags["B"]) != ("A", "B") else None
        if self.tags:                                         # the sentences' own letters ("A above B", "A - B") too
            self.W = _relabel(self.W, self.tags)

    def L(self, role: Optional[str]) -> str:
        """A run's letter as its recording's tag (the plots and the lists show it), not its role in the analysis."""
        return (self.tags or {}).get(role or "", role or "")

    def names(self, names: Sequence[str], most: int = 6) -> str:
        said = ", ".join(self.i(n) for n in short_names([_unitless(n) for n in names[:most]]))
        return said + (self.W["more"].format(n=len(names) - most) if len(names) > most else "")

    def said(self, e: Dict, names: Sequence[str], most: int = 6) -> str:
        """Signals for a sentence: a vector's components by their group's label."""
        groups = e.get("vgroups") or []
        inside = {n for g in groups for n in g["names"]}
        told = [self.i(g["label"]) for g in groups] + [self.i(n) for n in short_names([_unitless(n) for n in names if n not in inside])]
        return ", ".join(told[:most]) + (self.W["more"].format(n=len(told) - most) if len(told) > most else "")

    def count(self, e: Dict, names: Sequence[str]) -> int:
        """How many things a sentence names (a vector's components are one: its group) - for a verb's number."""
        inside = {n for g in e.get("vgroups") or [] for n in g["names"]}
        return len(e.get("vgroups") or []) + sum(1 for n in names if n not in inside)

    def at(self, e: Dict, rng: Range = None) -> str:
        if e.get("between"):
            a, b = e["between"]
            return between((a + b) / 2, (b - a) / 2, {"st": self.W}, rng, self.i)
        u = float(e.get("tUncertainty") or 0.0)
        return between(float(e["t"]), u, {"st": self.W}, rng, self.i) if u > 0 else self.W["at"].format(t=self.i(sec(e["t"])))

    def after(self, e: Dict, ref: str) -> str:
        a = e.get("after")
        if not a:
            return ""
        plural = self.W.get("after_what_n", {}) if len(a["signals"]) > 1 else {}      # a language whose verbs have a number
        what = plural.get(a["kind"]) or self.W["after_what"].get(a["kind"])
        what = what.format(ref=ref) if what else self.kind(a["kind"])
        return self.W["after"].format(dt=self.i(_g(a["dt"], ".3g")), names=self.names(a["signals"], 2), what=what)

    def kind(self, k: str) -> str:
        return self.W["kinds"].get(k) or re.sub(r"(?<=[a-z])(?=[A-Z])", " ", str(k)).lower()


def story_sentence(e: Dict, ref: str, lang: str = "en", tags: Tags = None, rng: Range = None) -> str:
    """One event of the account (svcore/divergence_story.py) as a plain sentence in the report's language - the one
    wording of the report part and of `signalviewer-cli parted` (English). A kind added later is said by its name."""
    w = _Words(lang, tags)
    L = w.L
    W, i = w.W, w.i
    k, sig = e["kind"], e["signals"]
    oth = "B" if e.get("run") == "A" else "A"
    n4 = lambda v: i(_g(v, ".4g"))                                     # noqa: E731
    t4 = lambda v: i(sec(v))                                           # noqa: E731
    n4s = lambda *vs: [i(x) for x in nums(vs)]                         # noqa: E731
    if k == "shift":
        return shift_sentence(e, lang, tags, rng)          # its moments within the range asked (N-M2)
    if k == "parted":
        if len(sig) == 1:
            text = W["parted"].format(sig=w.said(e, sig), first=W["first"] if e.get("first") else "",
                                      dir=W["above"] if e["up"][0] else W["below"])
        else:
            text = W["parted_tie"].format(sig=w.said(e, sig), first=W["first_tie"] if e.get("first") else "")
        if e.get("artefact"):
            text += W["artefact"].format(names=w.names(e["artefact"]))
        if e.get("then"):
            items = ", ".join(W["then_one"].format(sig=w.said(x, x["signals"], 3), t=t4(x["t"])) for x in e["then"][:4])
            text += W["then"].format(list=items + (W["more"].format(n=len(e["then"]) - 4) if len(e["then"]) > 4 else ""))
        return text
    if k == "outside":
        lo, hi = e["refRange"]
        back = W["back"].format(t=t4(e["back"])) if e.get("back") is not None else ""
        value, lo_, hi_, extreme = n4s(e["value"], lo, hi, e["extreme"])
        return W["outside" if w.count(e, sig) == 1 else "outside_n"].format(sig=w.said(e, sig), ref=L(ref), value=value, lo=lo_, hi=hi_, extreme=extreme,
                                   share=W["out_share"].format(pct=i(_g(100 * e["beyond"], ".0f")), ref=L(ref)) if e["beyond"] < SHARE_CAP else "", back=back, after=w.after(e, L(ref)))
    if k == "limit":
        until = W["until"].format(t=t4(e["until"])) if e.get("until") is not None else W["to_end"]
        return W["limit" if len(sig) == 1 else "limit_n"].format(sig=w.names(sig), side=W["side"].get(e["side"], e["side"]), value=n4(e["value"]), run=L(e["run"]),
                                 until=until, after=w.after(e, L(ref)))
    if k == "singular":
        tr = e["triple"]
        said = [W["art"].format(names=w.names(x["signals"]), t=t4(x["t"]),
                                verb=W[("art_jumped" if x["kind"] == "jump" else "art_parted") + ("1" if len(x["signals"]) == 1 else "")])
                for x in e.get("artefacts") or []]
        arts = W["arts"].format(list="; ".join(said)) if said else ""
        return W["singular"].format(r=i(_bare(tr["roll"])), p=i(_bare(tr["pitch"])), y=i(_bare(tr["yaw"])), run=L(e["run"]),
                                    value=n4(e["value"]), margin=i(_g(e["margin"], "g")), arts=arts)
    if k == "nodata" and e.get("cause") == "gap":
        return W["gap" if e.get("count", 1) == 1 else "gaps"].format(sig=w.names(sig), run=L(e["run"]), t0=t4(e["t0"]), t1=t4(e["t1"]),
                                                                    n=i(str(e.get("count", 1))))
    if k == "nodata":
        return W["nodata"].format(sig=w.names(sig), what=W["nan" if e.get("cause") == "nan" else "nosamples"], run=L(e["run"]), oth=L(oth))
    if k == "ends":
        return W["ends"].format(run=L(e["run"]), by=i(_g(e["by"], ".3g")), oth=L(oth))
    if k == "state":
        known = [x for x in ("a", "b", "was") if e.get(x) is not None]
        said_ = dict(zip(known, nums([e[x] for x in known])))

        def val(side: str) -> str:
            text = e.get("text" + side)
            return i(text if text else said_.get(side.lower(), "-"))
        run = e.get("run", "B")
        o = "A" if run == "B" else "B"
        first = W["state_first"] if e.get("first") else ""
        step = stepped(e)
        if step:                                   # a number with few levels steps; a named state switches
            both = step == "both"
            text = W["step_both" if both else "step_one"].format(sig=w.names(sig, 3), steps=W["steps1" if len(sig) == 1 else "stepsn"],
                                                                 val=val(run), run=L(run), o=L(o), oval=val(o), was=i(said_["was"]), first=first)
        else:
            text = W["state"].format(sig=w.names(sig, 3), is_=W["is1" if len(sig) == 1 else "isn"], val=val(run), run=L(run), o=L(o),
                                     oval=val(o), first=first)
        if e.get("otherSwitch") is not None:
            lag = e["lag"]
            text += W["step_switch" if step else "switch"].format(o=L(o), t=t4(e["otherSwitch"]), lag=i(_g(abs(lag), ".3g")),
                                                                  when=W["later" if lag > 0 else "earlier"])
        elif step != "both":                       # both stepped at once: each to its own value, nothing more to say
            text += W["step_never" if step else "never"].format(o=L(o))
        if e.get("back") is not None:
            text += W["again"].format(t=t4(e["back"]))
        sch = e.get("scheduledBy")
        if sch:
            at = sorted({round(lv["at"], 3) for lv in sch["levels"]})
            text += W["sched"].format(name=i(_bare(sch["name"])), levels=", ".join(n4s(*at)))
        return text + w.after(e, L(ref))
    if k == "relation":
        a, b = (i(_bare(n)) for n in sig[:2])
        lo, hi = e["refRange"]
        also = ["%s / %s" % (i(_bare(p[0])), i(_bare(p[1]))) for p in (e.get("pairs") or [])[1:]]
        more = W["also"].format(list=", ".join(also[:3]), more=W["also_more"] if len(also) > 3 else "") if also else ""
        # a range of zero (a simulation's estimate equal to its truth) read "within 0 .. 0": kept them equal
        value = n4s(e["value"], lo, hi)[0]
        lo_, hi_ = (i(x) for x in nums([lo, hi], 3))
        return W["relation_eq" if lo == hi == 0 else "relation"].format(a=a, b=b, run=L(e["run"]), value=value, ref=L(ref), lo=lo_, hi=hi_,
                                    also=more, after=w.after(e, L(ref)))
    if k == "jump":
        more = W["with_it"].format(names=w.names(sig[1:], 4)) if len(sig) > 1 else ""
        frm, to = n4s(e["from"], e["to"])
        return W["jump"].format(sig=i(_bare(sig[0])), run=L(e["run"]), frm=frm, to=to, ref=L(ref),
                                step=i(_g(e["refMaxStep"], ".3g")), more=more, after=w.after(e, L(ref)))
    if k == "runaway":
        return W["runaway"].format(sig=i(_bare(sig[0])), d=i(_g(e["doubling"], ".2g")), run=L(e["run"]), after=w.after(e, L(ref)))
    if k == "drift":
        return W["drift"].format(sig=w.names(sig, 4))
    if k == "copy":
        return W["copy"].format(sig=w.names(sig)) if len(sig) == 1 else W["copy_n"].format(n=i(len(sig)), sig=w.names(sig, 4))
    if k == "cascade":
        return W["cascade"].format(n=i(e["count"]), of=i(e["of"]), w=i(_g(e["window"], ".2g")))
    return W["unknown"].format(sig=w.names(sig), kind=w.kind(k))


def shift_number(later: float, unc: float) -> str:
    """IV10: a shift as a reader uses it: three significant digits, its uncertainty (one digit) only where it matters
    at the precision shown - "0.37", "0.370 ± 0.006". The screen's rule too (frontend partedStory.ts shiftNumber)."""
    v = abs(later)
    dec = max(0, 2 - int(np.floor(np.log10(v)))) if v > 0 else 0
    shown = ("%.*f" % (dec, v)).rstrip("0").rstrip(".") if dec else "%.0f" % v
    places = len(shown.split(".")[1]) if "." in shown else 0
    u = float("%.1g" % unc) if unc > 0 else 0.0
    if u < 0.5 * 10 ** -places:
        return shown
    ud = max(0, -int(np.floor(np.log10(u))))
    return "%.*f ± %.*f" % (ud, v, ud, u)


def _shift_parts(e: Dict, lang: str, tags: Tags = None):
    """(words, which run is late, the earlier one, the shift as said, the signals in groups not shifted)."""
    w = _Words(lang, tags)
    late, early = (w.L("B"), w.L("A")) if e["later"] >= 0 else (w.L("A"), w.L("B"))
    rest = [n for g in e.get("groups") or [] if not g.get("shifted") for n in g["signals"]]
    return w, late, early, w.i(shift_number(e["later"], e["uncertainty"])), rest


def shift_sentence(e: Dict, lang: str = "en", tags: Tags = None, rng: Range = None) -> str:
    """IV10: the runs differ by a shift in time (svcore/investigate_runs.py `time_shift`) in full - which run is later,
    by how much, and what lining them up that way would leave: where to look first (it explains every parting) or the
    account's first line (some still part)."""
    w, late, early, s, rest = _shift_parts(e, lang, tags)
    W, i = w.W, w.i
    one = lambda n: "1" if n == 1 else ""                         # noqa: E731 - a verb agrees with one signal or several
    if rest:
        text = W["shift_part" + one(len(e["signals"]))].format(sig=w.names(e["signals"]), late=late, early=early, s=s,
                                                                rest=W["shift_rest" + one(len(rest))].format(n=i(len(rest))))
    else:
        text = W["shift" + one(len(e["signals"]))].format(late=late, early=early, s=s, n=i(len(e["signals"])))
    checked = e.get("checked")
    if e.get("explains") == "all":
        text += W["shift_all"]
    elif e.get("explains") == "some" and e.get("first"):
        f = e["first"]
        text += W["shift_some" + one(e["partedWith"])].format(k=i(e["partedWith"]), m=i(min(e["partedWithout"], checked or e["partedWithout"])),
                                                               name=i(_bare(f["name"])), at=w.at(f, rng))
    if checked and e.get("explains") in ("all", "some"):
        text += W["shift_checked"].format(n=i(checked))
    d = e.get("drift")
    if d:
        text += W["shift_drift"].format(a=i(shift_number(d["start"], 0)), b=i(shift_number(d["end"], 0)),
                                        t0=i(sec(d["t0"])), t1=i(sec(d["t1"])))
    return text


def shift_row(e: Dict, lang: str = "en", tags: Tags = None) -> str:
    """IV10: the same fact as a row of *what differs between the runs* (beside the constants) - short."""
    w, late, early, s, rest = _shift_parts(e, lang, tags)
    W, i = w.W, w.i
    text = (W["shift_row_part" + ("1" if len(e["signals"]) == 1 else "")].format(sig=w.names(e["signals"]), s=s, late=late) if rest
            else W["shift_row"].format(late=late, early=early, s=s))
    d = e.get("drift")
    if d:
        text += W["shift_row_drift"].format(a=i(shift_number(d["start"], 0)), b=i(shift_number(d["end"], 0)))
    return text


def stepped(e: Dict) -> Optional[str]:
    """A state line of a NUMBER (no names for its values) said as a step: "both" - the two runs stepped at the same
    moment, each to its own value (just before the parting they held one value, `was`); "one" - only the run that
    switched stepped. None: a named state, or too little known to say it as a step."""
    if e.get("kind") != "state" or e.get("textA") or e.get("textB") or e.get("was") is None:
        return None
    o = "a" if e.get("run", "B") == "B" else "b"
    if e.get(o) is None or e.get("a" if o == "b" else "b") is None:
        return None
    return "both" if e[o] != e["was"] else "one"


def story_at(e: Dict, lang: str = "en", rng: Range = None) -> str:
    """An event's time as the account says it: where it is uncertain, the window it lies in (within `rng`)."""
    return _Words(lang).at(e, rng)


def answer_sentence(res: Dict, lang: str = "en", tags: Tags = None) -> str:
    """The one answer to "which parted first" (svcore/parted_answer.py) in words - the screen, the report and the command
    line all print this. In time only: "came first", "followed"."""
    a = res["answer"]
    w = _Words(lang, tags)
    W, i = w.W["ans"], w.i
    rng = (float(res["range"]["t0"]), float(res["range"]["t1"]))
    if a["kind"] == "shift":
        return shift_sentence(res["lookFirst"]["shift"], lang, tags, rng)
    left = a["left"]
    aside = [W["left_" + k + ("1" if n == 1 else "")].format(n=i(str(n))) for k, n in left.items()]
    if a["kind"] != "first":
        said = W["already" + ("1" if a["already"] == 1 else "")].format(n=i(str(a["already"]))) if a["kind"] == "already" else W["none"]
        if a.get("walks"):
            said = W["walks"].format(names=w.names(a["walks"], 3))
        return " ".join([said, *aside])
    names = a["signals"]
    if a["fromStart"]:
        at = W["start"]
    elif a["exact"]:
        at = W["at"].format(t=i(sec(a["t0"])))
    else:
        x, y = moments([a["t0"], a["t1"]])
        at = w.W["between"].format(a=i(x), b=i(y))
    times = _times_said(a["times"])
    if a["copy"]:
        out = [W["copy"].format(names=w.names(names, 3), at=at)]
    elif len(names) == 1:
        out = [W["one_digits" if a["in"] == "digits" else "one"].format(name=w.names(names), at=at)]
        if times:
            out[0] += W["by_" + a["in"]].format(x=i(times))
        out[0] += "."
    else:
        out = [W["tie"].format(names=w.names(names, 4), at=at)]
        if times:
            out.append(W["farthest"].format(name=w.names([a["signal"]]), by=W["size_" + a["in"]].format(x=i(times))))
        if a.get("stayed"):
            out.append(W["stayed"].format(names=w.names(a["stayed"], 3)))
    for x in a.get("mayBeEarlier", [])[:3]:              # known only to a window: said, and it ties no one
        x0, x1 = moments([x["t0"], x["t1"]])
        out.append(W["may"].format(name=w.names([x["signal"]]), at=w.W["between"].format(a=i(x0), b=i(x1))))
    if a["then"]:
        items = [W["later_about" if g["about"] else "later"].format(names=w.names(g["signals"]), dt=i(_g(g["after"], ".2g" if g["about"] else ".3g")))
                 for g in a["then"]]
        out.append(W["then"].format(list=", ".join(items) + (w.W["more"].format(n=i(str(a["more"]))) if a["more"] else "")))
    return " ".join(out)


def _times_said(v: Optional[float]) -> str:
    """How many times its noise: two digits (a noise is not known better), whole from ten up."""
    if not v:
        return ""
    if v >= 1e6:
        return "%.0e" % v
    return "%.0f" % float("%.2g" % v) if v >= 10 else "%.2g" % v


def noise_said(v: Dict, lang: str = "en") -> str:
    """One signal's verdict (svcore/against_noise.py) in a table's cell."""
    from app.reportparts_base import S
    W = S.get(lang, S["en"])["st"]["cell"]
    iso = _iso(lang)
    late = v.get("delay")
    if late:                                             # CMP-1: a delay by itself, not how large it made the difference
        said = W["delay" if late["later"] > 0 else "delay_early"].format(t=iso("%.3g" % abs(late["later"])), u=iso("%.2g" % late["uncertainty"]))
        return said + (W["delay_same"] if late["left"]["verdict"] == "same" else W["delay_left"].format(x=noise_said(late["left"], lang)))
    if v["why"] == "missing":
        return W["unknown_missing"].format(p=iso("%.2g" % v["missing"]))
    if v["verdict"] in ("different", "usual") and v.get("times") and v.get("of") == "noise":
        x = W["times"].format(x=iso(_times_said(v["times"])))
        return W["usual"].format(x=x) if v["verdict"] == "usual" else x
    key = "%s_%s" % (v["verdict"], v["why"])
    return W.get(key) or W[v["verdict"]]


def look_first(lf: Optional[Dict], ref: str, lang: str = "en", label: bool = True, rng: Range = None, tags: Tags = None) -> str:
    """*Where to look*, beside the answer (`answer_sentence`): the first thing the other run did that the reference never
    did - "" when there is none, or when one shift in time explains every parting. `label`: the sentence starts with
    its label; False - the report writes the label itself, in bold."""
    e2 = None if not lf or lf.get("shift") else lf.get("event")
    if not e2:
        return ""
    w = _Words(lang, tags)
    what = w.W["look_of"].format(kind=w.kind(e2["kind"]), names=w.names(e2["signals"], 3)) if e2.get("signals") else w.kind(e2["kind"])
    line = w.W["look_event"].format(run=w.L(e2.get("run", "")), ref=w.L(ref), what=what, at=w.at(e2, rng))
    return "%s: %s" % (w.W["look_label"], line) if label else line
