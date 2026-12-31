"""AG1: a recording explored from Python, the command line and an AI agent - what is in it, its numbers, when
something holds, a picture of it. One implementation: `Recording.info / find / stats / when / overview / plot`
call these, the CLI (`info`, `stats`, `when`, `overview`, `plot`) prints them, the MCP server calls the CLI.

Every number is on all the samples (the app's own statistics, time-weighted on uneven sampling); a picture is
drawn by the app's own drawing (min / max per pixel), so a short spike is never left out of it."""
import fnmatch
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from svcore.palette import TRACE_COLORS

_COLORS = list(TRACE_COLORS)     # MR1: the app's palette (svcore/palette.py)
MAX_LABELS = 20                      # the text values listed per state signal


def _num(v: Any) -> Optional[float]:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if np.isfinite(f) else None


def _rate(t: np.ndarray) -> Optional[float]:
    if len(t) < 2:
        return None
    d = np.diff(t[: 200_001])
    d = d[d > 0]
    return round(1.0 / float(np.median(d)), 6) if len(d) else None


def _bytes_like(y: np.ndarray) -> bool:
    y = y[: 200_000]
    y = y[np.isfinite(y)]
    return len(y) >= 16 and bool(np.all((y >= 0) & (y <= 255) & (y == np.round(y)))) and len(np.unique(y)) >= 16


def kind_of(rec, name: str, y: np.ndarray) -> str:
    """number, state (a few whole-number levels: a mode, a gear), text (values with names) or bytes (a byte stream:
    `messages` decodes it)."""
    sid = f"{rec._id}/{name}"
    if rec._store.labels(sid):
        return "text"
    if rec._store.is_state(sid):
        return "state"
    return "bytes" if _bytes_like(y) else "number"


def matches(names: Sequence[str], pattern: str) -> List[str]:
    """The names a pattern picks, in the file's order: a glob (`ATT.*`, `*temp*`) or words that must all be in the
    name (`roll des`), case ignored either way."""
    p = (pattern or "").strip().lower()
    if not p:
        return list(names)
    if any(c in p for c in "*?["):
        return [n for n in names if fnmatch.fnmatchcase(n.lower(), p)]
    words = p.split()
    return [n for n in names if all(w in n.lower() for w in words)]


def info(rec, match: str = "", limit: int = 0) -> Dict[str, Any]:
    """The signals of a file: name, unit, samples, start, end, rate (Hz, from the median step), kind, min, max, and the
    text values of a state with names. `match` keeps the names a pattern picks; `limit` the first so many (the count
    of all is in `total`)."""
    from svcore.units import unit_of
    names = matches(rec.signals, match)
    total = len(names)
    if limit and limit > 0:
        names = names[:limit]
    rows = []
    for n in names:
        t, y = rec.signal(n)
        row: Dict[str, Any] = {"name": n, "samples": int(len(t)),
                               "start": float(t[0]) if len(t) else None, "end": float(t[-1]) if len(t) else None}
        row["unit"] = unit_of(n) or ""
        row["rate"] = _rate(t)
        row["kind"] = kind_of(rec, n, y)
        fin = y[np.isfinite(y)]
        row["min"], row["max"] = (float(fin.min()), float(fin.max())) if len(fin) else (None, None)
        labels = rec._store.labels(f"{rec._id}/{n}")
        if labels:
            row["values"] = [labels[k] for k in sorted(labels)][:MAX_LABELS]
        rows.append(row)
    run = rec._store.get(rec._id).run
    return {"file": rec.path, "name": rec.name, "total": total, "signals": rows,
            "start": _num(getattr(run, "start_time", None)), "end": _num(getattr(run, "end_time", None))}


def intervals(rec, where: str, min_duration: float = 0.0, merge_gap: float = 0.0) -> List[Tuple[float, float]]:
    """[(start, end)] where a condition holds - Investigate's language (`Speed > 20 and {Mode} == "CRUISE"`)."""
    got = rec._store.evaluate_condition(where, min_dur=min_duration, merge_gap=merge_gap, run_ids=[rec._id]).get(rec._id) or {}
    if got.get("missing"):
        raise KeyError(f"The condition reads signals {rec.name} does not have: {', '.join(got['missing'])}. "
                       f"`info --match` lists the names.")
    if got.get("error"):
        raise ValueError(str(got["error"]))
    return [(float(a), float(b)) for a, b in (got.get("intervals") or [])]


def when(rec, condition: str, min_duration: float = 0.0, merge_gap: float = 0.0, limit: int = 200) -> Dict[str, Any]:
    """When a condition holds: each stretch (start, end, duration), how many, and their total time."""
    iv = intervals(rec, condition, min_duration, merge_gap)
    total = float(sum(b - a for a, b in iv))
    run = rec._store.get(rec._id).run
    span = _num(getattr(run, "end_time", None)), _num(getattr(run, "start_time", None))
    length = (span[0] - span[1]) if span[0] is not None and span[1] is not None else None
    return {"file": rec.path, "condition": condition, "count": len(iv), "total": total,
            "share": (total / length) if length else None,
            "first": iv[0][0] if iv else None, "last": iv[-1][1] if iv else None,
            "stretches": [{"start": a, "end": b, "duration": b - a} for a, b in iv[: max(1, limit)]],
            "shown": min(len(iv), max(1, limit))}


def _mask(t: np.ndarray, iv: Sequence[Tuple[float, float]]) -> np.ndarray:
    m = np.zeros(len(t), dtype=bool)
    for a, b in iv:
        m[int(np.searchsorted(t, a, "left")): int(np.searchsorted(t, b, "right"))] = True
    return m


def stats(rec, names: Sequence[str], t0: Optional[float] = None, t1: Optional[float] = None,
          where: str = "") -> Dict[str, Any]:
    """Each signal's statistics on all its samples in [t0, t1] (and where a condition holds): min, max and when,
    mean, rms, std (time-weighted on uneven sampling), the first and last value, samples, duration."""
    from svcore.naming import resolve_signal_name
    from svcore.ops import compute_signal_stats
    iv = intervals(rec, where) if (where or "").strip() else None
    out: List[Dict[str, Any]] = []
    for n in names:
        full = resolve_signal_name(rec.signals, n, rec.name)
        t, y = rec.signal(full)
        mask = _mask(t, iv) if iv is not None else None
        st = compute_signal_stats(t, y, t0, t1, mask)
        row: Dict[str, Any] = {"name": full}
        if not st:
            row["empty"] = True
            out.append(row)
            continue
        i0 = 0 if t0 is None else int(np.searchsorted(t, t0, "left"))
        i1 = len(t) if t1 is None else int(np.searchsorted(t, t1, "right"))
        tt, yy = t[i0:i1], y[i0:i1]
        keep = np.isfinite(yy) & (mask[i0:i1] if mask is not None else True)
        tk, yk = tt[keep], yy[keep]
        for k in ("min", "max", "mean", "rms", "std", "peak_to_peak", "abs_max", "p95_abs", "duration"):
            row[k] = _num(st.get(k))
        row["samples"] = int(st.get("samples", len(yk)))
        row["t_min"], row["t_max"] = float(tk[int(np.argmin(yk))]), float(tk[int(np.argmax(yk))])
        row["first"], row["last"] = float(yk[0]), float(yk[-1])
        row["t_first"], row["t_last"] = float(tk[0]), float(tk[-1])
        if st.get("weighting"):
            row["weighting"] = st["weighting"]
        labels = rec._store.labels(f"{rec._id}/{full}")
        if labels:
            row["first_text"], row["last_text"] = labels.get(int(yk[0])), labels.get(int(yk[-1]))
        out.append(row)
    return {"file": rec.path, "t0": t0, "t1": t1, "where": where or None,
            "stretches": len(iv) if iv is not None else None, "signals": out}


def overview(rec) -> Dict[str, Any]:
    """A first look: the run's phases (its mode / phase signal) and what stands out - gaps in the recording, stuck
    and saturated signals, spikes (the app's *run at a glance* flags)."""
    ov = rec._store.overview(rec._id)
    return {"file": rec.path, "name": rec.name, "start": ov.get("start"), "end": ov.get("end"),
            "signals": len(rec.signals), "phaseSignal": ov.get("phaseSignal"),
            "phases": [{"start": p["a"], "end": p["b"], "value": p["label"]} for p in ov.get("phases") or []][:200],
            "flags": [{k: v for k, v in f.items()} for f in ov.get("flags") or []],
            "scanned": ov.get("scanned"), "partial": bool(ov.get("partial"))}


def plot(rec, names: Sequence[str], path: str, mode: str = "time", t0: Optional[float] = None,
         t1: Optional[float] = None, x: Optional[str] = None, panels: bool = False, title: str = "",
         theme: str = "light", width: float = 10.0, height: float = 0.0, dpi: int = 110) -> str:
    """A picture of signals (.png / .svg; .html: an interactive page - zoom, values under the pointer): over time (`time`), their spectrum (`fft`) or against another signal
    (`xy`, `x` the signal across). `panels`: one panel per signal, one time axis (signals of different units).
    Drawn by the app's own drawing - min / max per pixel, so a short spike stays in the picture."""
    from app.report import FIG_THEME, _pyplot, draw_axes, figure_bytes, plot_data
    from svcore.naming import resolve_signal_name
    if mode not in ("time", "fft", "xy"):
        raise ValueError("mode is time, fft or xy.")
    if not names:
        raise ValueError("Name the signals to draw (`info --match` lists them).")
    full = [resolve_signal_name(rec.signals, n, rec.name) for n in names]
    rng = None
    if t0 is not None or t1 is not None:
        ends = [rec.signal(n)[0] for n in full]
        lo = min(float(t[0]) for t in ends if len(t)) if any(len(t) for t in ends) else 0.0
        hi = max(float(t[-1]) for t in ends if len(t)) if any(len(t) for t in ends) else 0.0
        rng = [max(lo, t0) if t0 is not None else lo, min(hi, t1) if t1 is not None else hi]
        if rng[1] <= rng[0]:
            raise ValueError(f"No samples between {t0} and {t1} s (the signals run from {lo:g} to {hi:g} s).")

    def spec(group: Sequence[str], k0: int) -> Dict[str, Any]:
        s: Dict[str, Any] = {"mode": mode, "range": rng, "signals": [
            {"id": f"{rec._id}/{n}", "label": n, "color": _COLORS[(k0 + i) % len(_COLORS)],
             "state": bool(mode == "time" and rec._store.is_state(f"{rec._id}/{n}"))} for i, n in enumerate(group)]}
        if mode == "xy":
            if not x:
                raise ValueError("An xy picture needs the signal across (x).")
            s["xSignal"] = f"{rec._id}/{resolve_signal_name(rec.signals, x, rec.name)}"
        return s

    if path.lower().endswith(".html"):          # AG8: the report's interactive page with this one plot (every sample kept)
        from app.report import build_plot_html
        page = build_plot_html(rec._store, {**spec(full, 0), "title": title}, theme)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(page)
        return path
    groups = [[n] for n in full] if panels and mode == "time" else [full]
    plt = _pyplot()
    th = FIG_THEME.get(theme, FIG_THEME["light"])
    h = height or (2.2 * len(groups) + 0.8 if len(groups) > 1 else 4.0)
    fig, axes = plt.subplots(len(groups), 1, figsize=(width, h), dpi=dpi, sharex=len(groups) > 1, squeeze=False)
    fig.patch.set_facecolor(th["bg"])
    k = 0
    for ax, g in zip(axes[:, 0], groups):
        draw_axes(ax, plot_data(rec._store, spec(g, k), for_html=False, points=4000), theme)
        k += len(g)
    for ax in axes[:-1, 0]:
        ax.set_xlabel("")
    if rng is not None and mode == "time":
        axes[0, 0].set_xlim(rng[0], rng[1])
    if title:
        fig.suptitle(title, fontsize=11, weight="bold", color=th["fg"])
    fig.tight_layout()
    fmt = "svg" if path.lower().endswith(".svg") else "png"
    data = figure_bytes(fig, fmt)
    with open(path, "wb") as f:
        f.write(data)
    return path


def peaks(rec, names: Sequence[str]) -> List[Dict[str, Any]]:
    """The largest peak of each signal's spectrum as `plot --mode fft` draws it: frequency and amplitude, read between
    the bins."""
    from svcore.analysis import burst_spectrum, fft_display
    out = []
    for n in names:
        t, y = rec.signal(n)
        f, m = burst_spectrum(np.asarray(t, dtype=np.float64), np.asarray(y, dtype=np.float64), "hanning", "fft", {})
        _, _, hz, amp = fft_display(f, m, 4000, "hanning")
        out.append({"signal": n, "hz": hz, "amplitude": amp})
    return out


def resolve(rec, names: Sequence[str]) -> List[str]:
    """Names as written (with or without unit, any case) -> the file's names; a comma list or patterns."""
    from svcore.naming import resolve_signal_name
    out: List[str] = []
    for n in names:
        if n in rec.signals:                  # a name as the file has it: "ctrl.alt [m]" is a name, not a pattern
            out.append(n)
        elif any(c in n for c in "*?["):
            got = matches(rec.signals, n)
            if got:
                out += got
            elif "[" in n and not any(c in n for c in "*?"):
                out.append(resolve_signal_name(rec.signals, n, rec.name))     # a unit written another way, any case
            else:
                raise KeyError(f"No signal of {rec.name} matches {n!r}.")
        else:
            out.append(resolve_signal_name(rec.signals, n, rec.name))
    return out


def jsonable(v: Any) -> Any:
    """Plain JSON: numpy numbers as numbers, NaN / inf as null, tuples as lists - everywhere in a nested answer."""
    if isinstance(v, dict):
        return {str(k): jsonable(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [jsonable(x) for x in v]
    if isinstance(v, np.ndarray):
        return [jsonable(x) for x in v.tolist()]
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (float, np.floating)):
        f = float(v)
        return f if np.isfinite(f) else None
    if isinstance(v, np.bool_):
        return bool(v)
    return v


def split_names(text: Optional[str]) -> List[str]:
    """`"A, B [m/s], C"` -> names; a comma inside brackets stays (`Pos [m, NED]`)."""
    if not text:
        return []
    parts, depth, cur = [], 0, ""
    for ch in text:
        depth += ch in "[("
        depth -= ch in "])"
        if ch == "," and depth <= 0:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    parts.append(cur)
    return [p.strip() for p in parts if p.strip()]

