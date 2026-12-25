"""The report's `[[runs]]` part (1.50, owner 2026-12-09: several runs in one report - compare them, and when a
result is different in some of the runs, say what sets those runs apart).

    [[runs]]                      the runs side by side: the signals that differ most between them, a run that
                                  stands apart from the others, the plots of those signals with every run's line
    [[runs max Speed]]            one result per run (the Runs matrix's measures: max, min, mean, rms, std, range,
                                  first, final, argmax, argmin, overshoot, settle); the runs where it is different are
                                  found (the largest gap), and what else is different in exactly those runs is ranked
    [[runs final Alt > 30]]       ... the different runs are the ones the rule names
    | pattern kp_{kp}_wind_{w}    the file names' parameters join the numbers asked (the Runs matrix's pattern)
    | top N, table

Each run's numbers are every numeric signal's time mean, max, min, spread and final value on all its samples, the
recording's length, the parameters the file holds and the name pattern's. The ranking is svcore/apart.py - the same
function `[[sweep why COLUMN]]` asks of a Sweeps table's columns, and `signalviewer-cli why` of a table file.
"""
import re
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np

from app.reportparts_base import Part, PartError, _name, _sig, fmt, fmt_column, short_names, sig_line, table, PALETTE
from svcore import apart as ap
from svcore import reportparts as rp

STATS = ("mean", "max", "min", "std", "final")
MOST_SIGNALS = 400
MIN_EFFECT = 0.05      # a signal sets runs apart only when the two groups are this far apart, as a share of its range over the runs
MIN_NOISE = 2.0        # ... and at least this many times the signal's usual spread (std) within a run
ODD, REST = PALETTE[1], PALETTE[0]
_COUNTER = re.compile(r"(^|[._ \[])(time|timestamp|timeus|time_us|timems|time_boot_ms|t|tow|gms|gwk|lineno|seq|counter|index|sample)($|[._ \]])", re.I)


def run_numbers(store, rid: str, pattern: str = "") -> Tuple[Dict[str, Any], Dict[str, str]]:
    """One run's numbers {column: value} and each column's family (its signal): every numeric signal's statistics on
    all its samples (time-weighted, as the Inspector's), the recording's length, the file's parameters, the name's."""
    from app.reportparts_messages import byte_streams
    from svcore.ops import compute_signal_stats
    from svcore.summary import params_from_name
    lr = store.get(rid)
    run = lr.run
    out: Dict[str, Any] = {}
    fam: Dict[str, str] = {}
    streams = set(byte_streams(store, rid))
    if run.end_time > run.start_time:
        out["#duration"] = float(run.end_time - run.start_time)
    names = [n for n in run.signals if n not in streams and not _COUNTER.search(rp.bare(n))]
    for n in names[:MOST_SIGNALS]:
        sid = f"{rid}/{n}"
        if store.labels(sid):
            continue                                       # text states: no mean to speak of
        t, y = _sig(store, sid)
        ss = compute_signal_stats(t, y)
        if not ss:
            continue
        fin = y[np.isfinite(y)]
        vals = {"mean": ss.get("mean"), "max": ss.get("max"), "min": ss.get("min"), "std": ss.get("std"),
                "final": float(fin[-1]) if len(fin) else None}
        for k in STATS:
            v = vals[k]
            if v is not None:
                out[f"{n}\x1f{k}"] = float(v)
                fam[f"{n}\x1f{k}"] = n
    for k, v in (getattr(run, "file_params", None) or {}).items():
        if isinstance(v, (int, float, str)) and not isinstance(v, bool):
            out[f"#param\x1f{k}"] = v
    if pattern:
        for k, v in params_from_name(pattern, run.file_path or lr.name).items():
            out[f"#name\x1f{k}"] = v
    return out, fam


def label(col: str, S_: Dict[str, Any]) -> str:
    """A column as the report names it: `Speed · mean`, `parameter KP`, `kp (file name)`, `recording length [s]`."""
    if col == "#duration":
        return S_["rn_duration"]
    if col.startswith("#param\x1f"):
        return S_["rn_param"].format(n=col.split("\x1f", 1)[1])
    if col.startswith("#name\x1f"):
        return S_["rn_name_param"].format(n=col.split("\x1f", 1)[1])
    if "\x1f" in col:
        n, k = col.rsplit("\x1f", 1)
        return "%s · %s" % (n, S_["rn_stat"].get(k, k))
    return col


def _columns(rows: Sequence[Dict[str, Any]], least: float = 0.5) -> Dict[str, List[Any]]:
    """The runs' numbers by column - the columns at least half the runs have."""
    keys: Dict[str, int] = {}
    for r in rows:
        for k in r:
            keys[k] = keys.get(k, 0) + 1
    return {k: [r.get(k) for r in rows] for k, c in keys.items() if c >= max(2, least * len(rows))}


def _rng(a: Sequence[float]) -> str:
    lo, hi = fmt_column([a[0], a[1]])
    return lo if lo == hi else "%s … %s" % (lo, hi)


def _names(names: Sequence[str], most: int = 6) -> str:
    return ", ".join(names[:most]) + (" … (+%d)" % (len(names) - most) if len(names) > most else "")


def why(p: Part, what: str, labels: Sequence[str], result: Sequence[Optional[float]], columns: Mapping[str, Sequence[Any]],
        rule: Optional[Tuple[str, float]], family: Optional[Dict[str, str]], skip: Sequence[str], top: int,
        name_of=lambda c: c, unit: str = "runs", list_runs: bool = True) -> Dict:
    """The shared answer: which runs are the different ones (the rule, else the largest gap), then what sets them
    apart - written into the part. Returns {odd, found} for the caller's plots. `unit`: "runs" or "rows"."""
    S_ = p.S
    U = S_["why_unit"][unit]
    have = [v for v in result if v is not None]
    if len(have) < 3:
        p.say("*%s*" % S_["why_few"].format(what=what, n=len(have), u=U))
        return {"odd": [], "found": []}
    lo, hi = fmt_column([min(have), max(have)])
    if rule:
        odd = ap.by_rule(result, rule[0], rule[1])
        how = S_["why_by_rule"].format(what=what, rule="%s %s" % (rule[0], fmt(rule[1])))
    else:
        g = ap.by_gap(result)
        odd = g["odd"] if g else []
        how = S_["why_by_gap"].format(what=what, side=S_["why_side"][g["side"]], thr=fmt(g["threshold"])) if g else ""
    n_o, n_r = sum(d is True for d in odd), sum(d is False for d in odd)
    if not n_o or not n_r:
        # no two groups: the rule names all or none, or the result changes smoothly - what it rises and falls with
        p.say((S_["why_rule_none"].format(what=what, rule="%s %s" % (rule[0], fmt(rule[1])), lo=lo, hi=hi, n=len(have), u=U) if rule
               else S_["why_smooth"].format(what=what, lo=lo, hi=hi, n=len(have), u=U)))
        fol = ap.follows(columns, result, skip=skip, family=family)[:top]
        if fol:
            p.say(S_["why_follows"].format(what=what))
            p.say(table(S_["why_follows_head"], [[name_of(f["name"]), "%+.2f" % f["r"], S_["why_dir"]["up" if f["r"] > 0 else "down"].format(what=what),
                                                  _rng([f["lo"], f["hi"]]), str(f["n"])] for f in fol]))
            p.say("*%s*" % S_["why_follows_note"])
            p.hl("info", 0.6 + abs(fol[0]["r"]) * 0.4, S_["why_hl_follows"].format(what=what, c=name_of(fol[0]["name"]), r="%+.2f" % fol[0]["r"]))
        else:
            p.say("*%s*" % S_["why_follows_none"].format(what=what))
        return {"odd": [], "found": [], "follows": fol}
    odd_names = [n for n, d in zip(labels, odd) if d is True]
    o_vals = [v for v, d in zip(result, odd) if d is True and v is not None]
    r_vals = [v for v, d in zip(result, odd) if d is False and v is not None]
    p.say(how + " " + S_["why_groups"].format(no=n_o, nr=n_r, n=n_o + n_r, u=U, o=_rng([min(o_vals), max(o_vals)]), r=_rng([min(r_vals), max(r_vals)]))
          + (" " + S_["why_which"].format(list=_names(odd_names, 12)) if list_runs else ""))
    found = ap.apart(columns, odd, skip=skip, family=family)
    sep = [f for f in found if f["kind"] == "apart"]
    shared = [f for f in found if f["kind"] == "shared"]
    lean = [f for f in found if f["kind"] == "leaning" and f.get("effect", 0) >= 1.0]
    shown = (sep + shared + lean)[:top]
    if not shown:
        p.say("*%s*" % S_["why_nothing"].format(n=len(columns), u=U))
        p.hl("info", 0.5, S_["why_hl_nothing"].format(what=what, no=n_o, n=n_o + n_r, u=U))
        return {"odd": odd, "found": []}
    rows = []
    for f in shown:
        if f["kind"] == "shared":
            others = _rng(f["rest"]) if "rest" in f else ", ".join(f["rest_values"][:6])
            rows.append([name_of(f["name"]), fmt(f["value"]), others, S_["why_k_shared"].format(pct=fmt(round(f["share"] * 100)))])
        elif f["side"] == "values":
            rows.append([name_of(f["name"]), ", ".join(f["odd_values"][:6]), ", ".join(f["rest_values"][:6]), S_["why_k_values"]])
        else:
            kind = S_["why_k_apart"][f["side"]] if f["kind"] == "apart" else S_["why_k_lean"][f["side"]].format(d=fmt(round(f["effect"], 1)))
            rows.append([name_of(f["name"]), _rng(f["odd"]), _rng(f["rest"]), kind])
    p.say(S_["why_found"].format(n=len(sep), u=U) if sep else S_["why_found_shared"].format(u=U) if shared else S_["why_found_lean"].format(u=U))
    p.say(table(S_["why_head"][unit], rows))
    tg = ap.together(columns, odd, shown)
    if tg:
        p.say(S_["why_together"].format(u=U, list=", ".join("%s = %s" % (name_of(n), fmt(v)) for n, v in zip(tg["names"], tg["values"])),
                                        k=tg["rest"], nr=tg["n_rest"]))
    ch = ap.chance(n_o, n_r)
    tried = sum(1 for c in columns if c not in skip)
    pct_ = S_["why_tiny"] if ch < 0.001 else fmt(round(ch * 100, 1 if ch < 0.1 else 0))
    p.say("*%s*" % (S_["why_chance_high"] if ch * tried >= 0.5 else S_["why_chance"]).format(pct=pct_, no=n_o, nr=n_r, n=tried, u=U))
    best = shown[0]
    if best["kind"] == "apart":
        said = (S_["why_hl_values"].format(c=name_of(best["name"]), v=", ".join(best["odd_values"][:4])) if best["side"] == "values"
                else S_["why_hl_side"][best["side"]].format(c=name_of(best["name"]), o=_rng(best["odd"]), r=_rng(best["rest"])))
        p.hl("warn", 2.4, S_["why_hl"].format(what=what, no=n_o, n=n_o + n_r, u=U, runs=(" (%s)" % _names(odd_names, 4)) if list_runs else "", said=said))
    elif best["kind"] == "shared":
        said = (S_["why_hl_together"].format(list=", ".join("%s = %s" % (name_of(n), fmt(v)) for n, v in zip(tg["names"], tg["values"])), k=tg["rest"], nr=tg["n_rest"]) if tg
                else S_["why_hl_shared"].format(c=name_of(best["name"]), v=fmt(best["value"]), pct=fmt(round(best["share"] * 100))))
        p.hl("warn", 2.0, S_["why_hl"].format(what=what, no=n_o, n=n_o + n_r, u=U, runs=(" (%s)" % _names(odd_names, 4)) if list_runs else "", said=said))
    else:
        p.hl("info", 0.8, S_["why_hl_lean"].format(what=what, no=n_o, n=n_o + n_r, u=U, c=name_of(best["name"])))
    return {"odd": odd, "found": shown}


def _measure(store, rid: str, op: str, signal: str) -> Tuple[Optional[float], Optional[str]]:
    from svcore.naming import SignalNameError, resolve_signal_name
    from svcore.summary import take
    lr = store.get(rid)
    try:
        n = resolve_signal_name(list(lr.run.signals), signal, lr.name)
    except SignalNameError:
        return None, None
    t, y = _sig(store, f"{rid}/{n}")
    return take(t, y, op), n


def clearest(columns: Dict[str, List[Any]], family: Dict[str, str], least: float = 3.0) -> Optional[str]:
    """The signal number (max, mean or final value) that falls most clearly into two groups of runs: the largest
    gap against the largest gap inside either group, `least` times at least."""
    best: Optional[Tuple[bool, float, str]] = None
    for c, col in columns.items():
        if c not in family or c.rsplit("\x1f", 1)[1] not in ("max", "mean", "final"):
            continue
        vals = [ap._num(v) for v in col]
        g = ap.by_gap(vals, clear=least)
        if not g:
            continue
        have = [v for v in vals if v is not None]
        sig = family[c]
        his = [x for x in (ap._num(v) for v in columns.get(f"{sig}\x1fmax", [])) if x is not None]
        los = [x for x in (ap._num(v) for v in columns.get(f"{sig}\x1fmin", [])) if x is not None]
        span = (max(his) - min(los)) if his and los else max(have) - min(have)
        sds = sorted(v for v in (ap._num(x) for x in columns.get(f"{sig}\x1fstd", [])) if v is not None)
        noise = sds[len(sds) // 2] if sds else 0.0
        if span <= 0 or g["gap"] < MIN_EFFECT * span or g["gap"] < MIN_NOISE * noise:       # noise: groups a hair apart beside the signal's own range / spread
            continue
        ratio = g["gap"] / g["inside"] if g["inside"] > 0 else g["gap"] / (1e-9 * max(1.0, max(abs(v) for v in have)))
        # a group of runs before one run alone (a run far from the others is [[runs]]'s to say), then the clearest
        key = (sum(d is True for d in g["odd"]) >= 2, min(ratio, 1e6), c)
        if best is None or key[:2] > best[:2]:
            best = key
    return best[2] if best else None


def runs(p: Part, rids: List[str], arg: str, o: Dict):
    from svcore.summary import OPS
    st, S_ = p.store, p.S
    if len(rids) < 2:
        p.say("*%s*" % S_["rn_need"])
        return
    labels = [_name(st, r) for r in rids]
    short = short_names(labels)                          # the plots' legends: the run only, compact
    numbers, family = [], {}
    for rid in rids:
        row, fam = run_numbers(st, rid, str(o.get("pattern") or ""))
        numbers.append(row)
        family.update(fam)
    columns = _columns(numbers)
    top = int(o.get("top") or 8)
    text, rule = ap.parse_rule(arg.strip())
    if not text:
        if rule:
            raise PartError(S_["rn_usage"])
        _side_by_side(p, rids, labels, columns, family, o, top, short)
        return
    if text.lower() == "why":
        # [[runs why]]: the result is found too - the number that falls most clearly into two groups of runs
        if len(rids) < 5:                                # with fewer, any number splits the runs by chance
            p.say("*%s*" % S_["rn_why_few"].format(n=len(rids)) + p.hint("why_few"))
            return
        pick = clearest(columns, family)
        if pick is None:
            p.say("*%s*" % (S_["rn_why_none"] + p.hint("why_none")))
            return
        real, op = pick.rsplit("\x1f", 1)
        result = [ap._num(v) for v in columns[pick]]
        names = [real if real in st.get(rid).run.signals else None for rid in rids]
        p.say(S_["rn_why_picked"].format(what="%s %s" % (S_["rn_stat"].get(op, op), real)))
    else:
        m = re.fullmatch(r"(\w+)\s+(.+)", text)
        ops = [x for x in OPS if x != "at"]
        if not m or m.group(1).lower() not in ops:
            raise PartError(S_["rn_usage"] + " " + S_["rn_ops"].format(ops=", ".join(ops)))
        op, signal = m.group(1).lower(), m.group(2).strip()
        got = [_measure(st, rid, op, signal) for rid in rids]
        result = [g[0] for g in got]
        names = [g[1] for g in got]
        real = next((n for n in names if n), "")
        if not real:
            raise PartError(S_["rn_no_signal"].format(s=signal))
    what = "%s %s" % (S_["rn_stat"].get(op, op), real)
    vals = fmt_column([v for v in result])
    skip = [c for c in columns if family.get(c) == real]         # the result's own signal explains nothing
    if o.get("table"):
        p.say(table([S_["rn_run"], what], [[labels[i], vals[i]] for i in range(len(rids))]))
        return
    at = len(p.md)
    res = why(p, what, labels, result, columns, rule, family, skip, top, name_of=lambda c: label(c, S_))
    odd = res.get("odd") or []
    mark = (lambda i: (S_["rn_mark_odd"] if odd[i] is True else "") if odd else "")
    # each run's result right after the sentence that says which are the different ones
    p.md.insert(min(at + 1, len(p.md)), table([S_["rn_run"], what, ""], [[labels[i], vals[i], mark(i)] for i in range(len(rids))]))
    # the result's signal with every run's line (the different runs in one colour, the rest in another), then the
    # signals that set them apart, the same way
    col = (lambda i: {"color": ODD if odd and odd[i] is True else REST}) if odd else (lambda i: {})
    order = sorted(range(len(rids)), key=lambda i: (odd[i] is True) if odd else 0)[:16]     # the different ones drawn last, on top
    p.plot(real, [sig_line(f"{rids[i]}/{names[i]}", short[i], k, **col(i)) for k, i in enumerate(order) if names[i]],
           caption=S_["rn_cap_result"].format(what=what) if odd else "")
    done = {real}
    for f in (res.get("found") or res.get("follows") or []):
        sig = family.get(f["name"])
        if not sig or sig in done or len(done) > 3:
            continue
        done.add(sig)
        lines = [sig_line(f"{rids[i]}/{sig}", short[i], k, **col(i)) for k, i in enumerate(order) if sig in st.get(rids[i]).run.signals]
        if lines:
            p.plot(sig, lines, caption=S_["rn_cap_apart"] if odd else "")


def _side_by_side(p: Part, rids: List[str], labels: List[str], columns: Dict[str, List[Any]], family: Dict[str, str], o: Dict, top: int,
                  short: Sequence[str]):
    """[[runs]]: the signals whose mean differs most between the runs (against the signal's own range in the runs),
    one row per run; the runs far from the others; the plots."""
    st, S_ = p.store, p.S
    spread: List[Tuple[float, str]] = []
    for sig in dict.fromkeys(family.values()):
        means = [v for v in columns.get(f"{sig}\x1fmean", []) if v is not None]
        his = [v for v in columns.get(f"{sig}\x1fmax", []) if v is not None]
        los = [v for v in columns.get(f"{sig}\x1fmin", []) if v is not None]
        if len(means) < 2 or not his or not los:
            continue
        span = max(his) - min(los)
        if span > 0:
            spread.append(((max(means) - min(means)) / span, sig))
    spread.sort(key=lambda x: -x[0])
    sigs = [s for sc, s in spread if sc > 0.01][:min(top, 6)]
    p.say(S_["rn_intro"].format(n=len(rids), m=len(dict.fromkeys(family.values()))))
    extra = [c for c in columns if c.startswith("#name\x1f")]
    head = [S_["rn_run"], S_["rn_duration"]] + [label(c, S_) for c in extra] + [label(f"{s}\x1fmean", S_) for s in sigs]
    cols = [fmt_column(columns.get("#duration", [None] * len(rids)))] + [[("" if v is None else str(v)) for v in columns[c]] for c in extra] + \
           [fmt_column(columns[f"{s}\x1fmean"]) for s in sigs]
    # a run far from the others in a signal's mean (five runs at least): marked in the table, said below
    far: Dict[int, List[str]] = {}
    for j, s in enumerate(sigs):
        for i in ap.outliers(columns[f"{s}\x1fmean"]):
            far.setdefault(i, []).append(s)
            cols[1 + len(extra) + j][i] = "**%s**" % cols[1 + len(extra) + j][i]
    most = 40
    p.say(table(head, [[labels[i]] + [c[i] for c in cols] for i in range(min(len(rids), most))]))
    if len(rids) > most:
        p.say("*%s*" % S_["rn_more_runs"].format(n=len(rids) - most))
    if not sigs:
        p.say("*%s*" % S_["rn_same"])
    from app.run_nav import group
    nav = group(st, rids, p.lang)                        # their navigation: what they share, and which is unlike the others
    if nav:
        p.say(nav["line"])
    for i, ss in sorted(far.items(), key=lambda kv: -len(kv[1])):
        p.say(S_["rn_far"].format(run=labels[i], list=", ".join(ss)))
        p.hl("warn", 1.8 + 0.2 * min(len(ss), 5), S_["rn_far"].format(run=labels[i], list=", ".join(ss)))
    if o.get("table"):
        return
    for s in sigs[:3]:
        lines = [sig_line(f"{rid}/{s}", short[i], i) for i, rid in enumerate(rids[:16]) if s in st.get(rid).run.signals]
        p.plot(s, lines)
    if sigs and not p.final:
        p.say("*%s*" % p.hint("runs", s=rp.bare(sigs[0])))


def sweep_why(p: Part, req: Dict[str, Any], text: str, o: Dict) -> None:
    """`[[sweep why COLUMN]]` / `[[sweep NAME why COLUMN > 3]]`: the same question of a Sweeps table - its rows are
    the runs, its other columns what may set them apart (the whole table, every row)."""
    from app.reportparts_sweep import _table_df
    S_ = p.S
    try:
        df = _table_df(str(req.get("id") or ""))
    except Exception as e:
        p.say("*%s*" % S_["sweep_gone"].format(e=getattr(e, "detail", None) or e))
        return
    table_why(p, df, text, int(o.get("top") or 8))


def table_why(p: Part, df, text: str, top: int = 8) -> Dict:
    """A table (a DataFrame: one row per run) asked why `COLUMN` is different in some rows."""
    S_ = p.S
    name, rule = ap.parse_rule(text.strip())
    cols = [str(c) for c in df.columns]
    hit = [c for c in cols if c == name] or [c for c in cols if c.lower() == name.lower()] or [c for c in cols if rp.bare(c).lower() == rp.bare(name).lower()]
    if not name or len(hit) != 1:
        raise PartError(S_["why_no_column"].format(c=name or "?", known=", ".join(cols[:12]) + (" …" if len(cols) > 12 else "")))
    col = hit[0]
    raw = df[col].tolist()
    result = [ap._num(v) for v in raw]
    if not any(v is not None for v in result):
        raise PartError(S_["why_not_number"].format(c=col))
    columns = {str(c): df[c].tolist() for c in df.columns if str(c) != col}
    for c, vs in columns.items():                          # NaN in a text column is a missing value
        columns[c] = [None if isinstance(v, float) and v != v else v for v in vs]
    return why(p, col, [str(i + 1) for i in range(len(df))], result, columns, rule, None, [], top, unit="rows", list_runs=len(df) <= 40)
