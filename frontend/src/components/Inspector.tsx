import { shownKeys } from "../keymap";
import { addCursorNumbersToReport } from "../reportDoc";
import { momentText, stretchText } from "../moment";
import { countRender } from "../perf";
import { tagStyle } from "../tagInk";
import type { RunInfo } from "../api";
import { restoreView, setFindingStatus } from "../investigation";
import type { FindingStatus } from "../store";
import { Fragment, useEffect, useState } from "react";
import { api, type LimitResult, type Stats, latest } from "../api";
import { fileMark, plotNumber, shownPlot, showFileTags, actions, activeTab, rangeKey, signalName, TRACE_COLORS, useApp, type PlotSignal, type LineStyle, LINE_STYLES } from "../store";
import { recordingOf } from "../recordings";
import { setpointsIn } from "../desired";
import { fmtInt, fmtNum, useT, type TKey } from "../i18n";
import { cursorDecimals, cursorTime, cursorTimeText, inkOn, labelsOf, labelText, stateColor } from "../values";
import { Icon } from "../icons";
import { unitOf } from "../units";
import { copyText } from "../errorReport";
import { openMenu } from "./Overlays";
import { glanceLabel } from "../templates";
import { beforeAfter } from "../beforeAfter";
import BeforeAfter from "./BeforeAfter";
import { getPref, setPref } from "../prefs";
import MomentInput from "./MomentInput";
import StepInfo from "./StepInfo";
import FxSection from "./FxSection";
import type { GlanceStat } from "../store/model";
import { freqOf, sharedStem, shownStats } from "../shownStats";

/** 10 significant digits: hides floating-point noise such as 4.596540300000117 */
const clean = (v: number) => String(Number(v.toPrecision(10)));

/** T10: a state signal (flight mode, gear...) as its segments. A row zooms to its segment and
 *  puts the two cursors on its edges - the "Between cursors" statistics above then show that
 *  segment (no second statistics mechanism). Times include the signal's time offset in the plot. */
function Segments({ sig, tOffset }: { sig: string; tOffset: number }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const theme = useApp((s) => s.theme);
  const dataVersion = useApp((s) => s.dataVersion);
  const [data, setData] = useState<Awaited<ReturnType<typeof api.segments>> | null>(null);
  const [open, setOpen] = useState(false);
  useEffect(() => {
    let cancel = false;
    api.segments(sig).then((r) => { if (!cancel) setData(r); }).catch(() => { if (!cancel) setData(null); });
    return () => { cancel = true; };
  }, [sig, dataVersion]);
  if (!data || !data.segments.length) return null;
  const name = (x: { value: number; label: string | null }) => x.label ?? fmtNum(x.value, lang, 6);
  const dur = (d: number) => `${fmtNum(d, lang, 4)} s`;
  return (
    <div className="segments">
      <button className="linkbtn seg-toggle" aria-expanded={open} onClick={() => setOpen(!open)}>
        {t("segments", { n: data.total })}</button>
      <div className="seg-totals">
        {data.byValue.map((v) => (
          <span key={v.value} className="seg-total" title={t("segTotalHint", { n: v.count })}>
            <i style={{ background: stateColor(v.value, theme) }} />{name(v)} <b>{dur(v.duration)}</b></span>
        ))}
      </div>
      {open && (
        <ol className="seg-list">
          {data.segments.map((g, i) => (
            <li key={i}>
              <button onClick={() => actions.showSpan(g.t0 + tOffset, g.t1 + tOffset)} title={t("segShow")}>
                <i style={{ background: stateColor(g.value, theme) }} /><span className="seg-name">{name(g)}</span>
                <span className="seg-time">{momentText(g.t0 + tOffset, lang)}</span><span className="seg-dur">{dur(g.t1 - g.t0)}</span>
              </button>
            </li>
          ))}
          {data.total > data.segments.length && <li className="hint">{t("segMore", { n: data.total - data.segments.length })}</li>}
        </ol>
      )}
    </div>
  );
}

/** An optional number: empty = none (a limit that is not set). Committed on Enter / leaving. */
function OptNum({ value, onCommit, label }: { value: number | null | undefined; onCommit: (v: number | null) => boolean | void; label: string }) {
  const [text, setText] = useState(value == null ? "" : String(value));
  useEffect(() => setText(value == null ? "" : String(value)), [value]);
  const commit = () => {
    const v = text.trim() === "" ? null : Number(text.replace(",", "."));
    if ((v === null || Number.isFinite(v)) && onCommit(v) !== false) return;
    setText(value == null ? "" : String(value));          // not a number, or refused: back to what is set
  };
  return <input aria-label={label} placeholder="—" value={text} onChange={(e) => setText(e.target.value)} onBlur={commit}
    onKeyDown={(e) => { if (e.key === "Enter") (e.target as HTMLInputElement).blur(); }} inputMode="decimal" />;
}

/** T13: limits of the selected signal and their result. Checked over the same range as the
 *  statistics (between the cursors when both are on, else the whole signal). A violation row
 *  zooms to it (showSpan). */
function Limits({ plotId, ps, region }: { plotId: string; ps: PlotSignal; region: [number, number] | null }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const dataVersion = useApp((s) => s.dataVersion);
  const lo = ps.limits?.lo ?? null, hi = ps.limits?.hi ?? null;
  const [res, setRes] = useState<LimitResult | null>(null);
  useEffect(() => {
    if (lo === null && hi === null) { setRes(null); return; }
    let cancel = false;
    api.limits([{ id: ps.sig, lo, hi, scale: ps.scale, offset: ps.offset, tOffset: ps.tOffset ?? 0 }], region?.[0] ?? null, region?.[1] ?? null)
      .then((r) => { if (!cancel) setRes(r.results[ps.sig] ?? null); }).catch(() => { if (!cancel) setRes(null); });
    return () => { cancel = true; };
  }, [ps.sig, lo, hi, ps.scale, ps.offset, ps.tOffset, region?.[0], region?.[1], dataVersion]);
  const set = (k: "lo" | "hi", v: number | null) => {
    const next = { lo, hi, [k]: v };
    if (next.lo !== null && next.hi !== null && next.lo > next.hi) {      // 10 .. 5 would flag nonsense levels
      useApp.getState().toast({ kind: "error", text: t("limitOrder") });
      return false;
    }
    actions.updateSignal(plotId, ps.sig, { limits: next.lo === null && next.hi === null ? undefined : next });
  };
  return (
    <div className="limits">
      <div className="field"><label>{t("limits")}</label>
        <span className="lim-inputs">
          <OptNum label={t("limitLo")} value={lo} onCommit={(v) => set("lo", v)} /><span aria-hidden="true">…</span>
          <OptNum label={t("limitHi")} value={hi} onCommit={(v) => set("hi", v)} />
        </span></div>
      {res && (res.pass
        ? <p className="lim-result pass">✓ {t("limitPass")}</p>
        : <>
            <p className="lim-result fail">✗ {t("limitFail", { n: res.violations, s: fmtNum(res.timeOutside, lang, 3) })}
              {res.worst !== null && <> · {t("limitWorst", { v: fmtNum(res.worst, lang, 4), t: momentText(res.worstT, lang) })}</>}</p>
            <ol className="seg-list">
              {res.spans.slice(0, 50).map(([a, b], i) => (
                <li key={i}><button onClick={() => actions.showSpan(a, b)} title={t("segShow")}>
                  <span className="seg-name">{momentText(a, lang)}</span><span className="seg-dur">{fmtNum(b - a, lang, 3)} s</span></button></li>
              ))}
            </ol>
          </>)}
    </div>
  );
}

/** map: what the model keeps of the typed number (the box shows that); ok: false = not allowed, the old value comes back. */
function NumInput({ value, onCommit, label, map, ok }: { value: number; onCommit: (v: number) => void; label: string;
  map?: (v: number) => number; ok?: (v: number) => boolean }) {
  const [txt, setTxt] = useState(clean(value));
  useEffect(() => setTxt(clean(value)), [value]);
  return (
    <input className="num" aria-label={label} value={txt} inputMode="decimal"
      onChange={(e) => setTxt(e.target.value)}
      onBlur={() => {
        const v = map ? map(Number(txt)) : Number(txt);
        if (Number.isFinite(v) && (!ok || ok(v)) && txt !== clean(value)) { onCommit(v); setTxt(clean(v)); } else setTxt(clean(value));
      }}
      onKeyDown={(e) => { if (e.key === "Enter") (e.target as HTMLInputElement).blur(); }} />
  );
}

/** Number field for batch editing: shows the shared value, or "mixed" when values differ. */
function BatchInput({ value, onCommit, label }: { value: number | null; onCommit: (v: number) => void; label: string }) {
  const t = useT();
  const [txt, setTxt] = useState(value === null ? "" : String(value));
  useEffect(() => setTxt(value === null ? "" : String(value)), [value]);
  return (
    <input className="num" aria-label={label} value={txt} inputMode="decimal" placeholder={value === null ? t("mixed") : ""}
      onChange={(e) => setTxt(e.target.value)}
      onBlur={() => { const v = Number(txt); if (txt.trim() !== "" && Number.isFinite(v) && v !== value) onCommit(v); else setTxt(value === null ? "" : String(value)); }}
      onKeyDown={(e) => { if (e.key === "Enter") (e.target as HTMLInputElement).blur(); }} />
  );
}

export default function Inspector() {
  countRender("Inspector");
  const t = useT();
  const lang = useApp((s) => s.lang);
  const ws = useApp((s) => s.ws);
  const runs = useApp((s) => s.runs);
  const cursor = useApp((s) => s.cursor);
  const cvals = useApp((s) => s.cvals);
  const themeName = useApp((s) => s.theme);
  const stylePill = (code: number | null): React.CSSProperties => {
    if (code === null || !Number.isFinite(code)) return {};
    const bg = stateColor(code, themeName);
    return { background: bg, color: inkOn(bg) };
  };
  const scope = useApp((s) => s.inspectorScope);
  const selected = useApp((s) => s.selected);
  const stepInfoFor = useApp((s) => s.stepInfoFor);       // ANB F8: the span's Step-response numbers
  const multi = useApp((s) => s.multi);
  const valuesOnPlot = useApp((s) => s.valuesOnPlot);
  const ranges = useApp((s) => s.ranges);
  const dataVersion = useApp((s) => s.dataVersion);
  const [stats, setStats] = useState<Record<string, Stats>>({});
  const [statsLoading, setStatsLoading] = useState(false);
  const [lazyDiscrete, setLazyDiscrete] = useState<Record<string, boolean>>({});

  const tab = activeTab(ws);
  const split = useApp((s) => s.statsSplit);
  const tDec = cursorDecimals(runs);        // RW-1.9: the same text as the plot's flag, the timeline and the status bar
  // UAT2: a spectrum / frequency response is not read at a time - its values are on the plot under the mouse; the
  // time cursors' values and the time statistics are not shown for it
  const onFreqAxis = (p: typeof tab.plots[number]) => p.mode === "fft" || p.mode === "spec";
  const freqActive = scope !== "all" && !!tab.plots[tab.active] && onFreqAxis(tab.plots[tab.active]);
  const hiddenRecs = useApp((s) => s.hiddenRecs);
  const scoped = (scope === "all" ? tab.plots : tab.plots.slice(tab.active, tab.active + 1)).filter((p) => !onFreqAxis(p));
  /* FINB: a recording hidden with the eye is left out here as in the plots and the report - one muted line says so */
  const plots = scoped.map((p) => shownPlot(p, runs, hiddenRecs));
  const hiddenHere = hiddenRecs.length ? new Set(scoped.flatMap((p) => p.signals.map((s) => recordingOf(runs, s.sig) ?? ""))
    .filter((r) => hiddenRecs.includes(r))).size : 0;
  const hiddenNote = hiddenHere > 0 && <p className="hint insp-rec-hidden">{hiddenHere === 1 ? t("ly4InspHidden1") : t("ly4InspHiddenN", { n: hiddenHere })}</p>;
  const rows: { plotTitle: string; s: PlotSignal }[] = plots.flatMap((p) =>
    p.signals.map((s) => ({ plotTitle: p.title || t("plotTitle", { n: plotNumber(tab, p) }), s })));
  // UAT: the cursor table's narrow name column showed "q_euler321…" three times - the part the names share is left out
  const rowName = (s: PlotSignal) => s.label || signalName(runs, s.sig, false);
  const shared = sharedStem(rows.map(({ s }) => rowName(s)));

  const activePlot = tab.plots[tab.active];
  const visible = activePlot ? ranges[rangeKey(tab, activePlot)] ?? null : null;
  const between: [number, number] | null = cursor.on && cursor.dual && cursor.t1 !== null && cursor.t2 !== null
    ? [Math.min(cursor.t1, cursor.t2), Math.max(cursor.t1, cursor.t2)] : null;
  const region: [number, number] | null = between ?? visible;
  /* ANA B5: the statistics follow the scope - the active plot, or every plot of the tab (grouped by plot), each
     over its own shown window (or between the cursors). One request per window and time offset. */
  const statPlots = plots.filter((p) => p.signals.length);
  const regionOf = (p: typeof tab.plots[number]): [number, number] | null => between ?? ranges[rangeKey(tab, p)] ?? null;
  const groupOf = (reg: [number, number] | null, off: number) => `${reg?.[0] ?? ""}:${reg?.[1] ?? ""}:${off}`;
  const statId = (p: typeof tab.plots[number], ps: PlotSignal) => `${groupOf(regionOf(p), ps.tOffset ?? 0)}|${ps.sig}`;
  const statGroups = new Map<string, { reg: [number, number] | null; off: number; sigs: string[] }>();
  for (const p of statPlots) for (const ps of p.signals) {
    const reg = regionOf(p), off = ps.tOffset ?? 0, g = groupOf(reg, off);
    const cur = statGroups.get(g) ?? { reg, off, sigs: [] };
    if (!cur.sigs.includes(ps.sig)) cur.sigs.push(ps.sig);
    statGroups.set(g, cur);
  }
  const statSigs = statPlots.flatMap((p) => p.signals.map((s) => s.sig));
  const statKey = JSON.stringify([...statGroups]);
  /* statistics only while a state signal of these plots has a chosen value ("while MODE = LOITER") */
  const [where, setWhere] = useState<{ sig: string; value: number } | null>(null);
  const stateSigs = statPlots.flatMap((p) => p.signals).filter((ps, i, all) => (ps.state || labelsOf(runs, ps.sig)) && all.findIndex((x) => x.sig === ps.sig) === i);
  const [stateVals, setStateVals] = useState<Record<string, number[]>>({});
  const stateKey = stateSigs.map((x) => x.sig).join("|");
  useEffect(() => {
    if (where && !stateSigs.some((x) => x.sig === where.sig)) setWhere(null);
    for (const ps of stateSigs) {
      const lab = labelsOf(runs, ps.sig);
      if (lab || stateVals[ps.sig]) continue;
      api.states([ps.sig], null, null, 400).then((r) => {
        const pts = r.states[ps.sig]?.points ?? [];
        const vs = Array.from(new Set(pts.map((p) => p[1]).filter((v): v is number => v !== null))).sort((a, b) => a - b).slice(0, 60);
        setStateVals((m) => ({ ...m, [ps.sig]: vs }));
      }).catch(() => {});
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [stateKey, dataVersion]);
  const whereOptions = stateSigs.flatMap((ps) => {
    const lab = labelsOf(runs, ps.sig);
    const vals = lab ? Object.keys(lab).map(Number) : stateVals[ps.sig] ?? [];
    return vals.map((v) => ({ sig: ps.sig, value: v, label: `${ps.label || signalName(runs, ps.sig, false)} = ${labelText(lab, v) ?? fmtNum(v, lang)}` }));
  });

  useEffect(() => {
    if (!statSigs.length) { setStats({}); return; }
    let cancel = false;
    setStatsLoading(true);
    const h = window.setTimeout(() => {
      const stOff = where ? (stateSigs.find((p) => p.sig === where.sig)?.tOffset ?? 0) : 0;
      const groups = [...statGroups];
      Promise.all(groups.map(([g, { reg, off, sigs }]) => latest(`insp:${g}`, () => api.stats(sigs, reg ? reg[0] - off : null, reg ? reg[1] - off : null,
        where ? { state: where.sig, values: [where.value], offset: stOff - off } : null))))
        .then((rs) => {
          if (cancel) return;
          const out: Record<string, Stats> = {};
          rs.forEach((r, i) => { for (const [sig, v] of Object.entries(r.stats)) out[`${groups[i][0]}|${sig}`] = v; });
          setStats(out);
        })
        .catch(() => {}).finally(() => { if (!cancel) setStatsLoading(false); });
    }, 150);
    return () => { cancel = true; window.clearTimeout(h); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [statKey, dataVersion, where?.sig, where?.value]);

  // wide files skip discrete detection at load; ask for the selected signal only
  useEffect(() => {
    const sig = selected?.sig;
    if (!sig || sig in lazyDiscrete) return;
    const info = runs.flatMap((r) => r.signals).find((x) => x.id === sig);
    if (info && (info.discrete === null || info.discrete === undefined) && !sig.startsWith("derived/")) {
      api.discrete(sig).then((r) => setLazyDiscrete((m) => ({ ...m, [sig]: r.discrete }))).catch(() => {});
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selected?.sig]);

  const sel = selected ? tab.plots.find((p) => p.id === selected.plotId)?.signals.find((s) => s.sig === selected.sig) : undefined;
  const dual = cursor.on && cursor.dual && cursor.t2 !== null;
  // H (fewer.ts): what the data calls for
  const steps = useApp((s) => s.steps), unfolded = useApp((s) => s.unfolded);
  const discrete = (sig: string) => !!lazyDiscrete[sig] || !!labelsOf(runs, sig) || runs.some((r) => r.signals.some((x) => x.id === sig && x.discrete));
  const looksDiscrete = !!sel && discrete(sel.sig);
  const [ratesPref, setRatesPref] = useState(() => getPref("sv3.cursorRates") === "true");
  const rates = ratesPref || !!unfolded.rates;
  const setRates = (on: boolean) => { setPref("sv3.cursorRates", on); setRatesPref(on); useApp.setState({ unfolded: { ...unfolded, rates: false } }); };

  const plotName = (p: typeof tab.plots[number]) => p.title || t("plotTitle", { n: plotNumber(tab, p) });
  const manyStatPlots = statPlots.length > 1;
  const copyRows = async (lines: string[]) => {
    if (await copyText(lines.join("\n"))) useApp.getState().toast({ kind: "info", text: t("copiedTable") });
    else useApp.getState().toast({ kind: "error", text: t("copyTextFailed") });
  };
  const copyStats = async () => {
    if (!statPlots.length) return;
    // ANA F5: the times of the min and the max (on the plot's axis); the plot when several are listed
    const head = ["signal", "min", "max", "mean", "rms", "std", "p2p", "samples", "t_min", "t_max", ...(manyStatPlots ? ["plot"] : [])];
    const lines = [head.join("\t")].concat(statPlots.flatMap((p) => p.signals.map((s) => {
      const st = stats[statId(p, s)];
      const v = st ? shownStats(st, s.scale, s.offset) : null, off = s.tOffset ?? 0;
      const at = (x?: number) => (x === undefined ? "" : x + off);
      return [s.label || signalName(runs, s.sig, false), v?.min ?? "", v?.max ?? "", v?.mean ?? "", v?.rms ?? "", v?.std ?? "", v?.p2p ?? "",
        v?.samples ?? "", at(v?.tMin), at(v?.tMax), ...(manyStatPlots ? [plotName(p)] : [])].join("\t");
    })));
    await copyRows(lines);
  };
  /** ANA F6: the cursor table as TSV - the times, then T1 / T2 / Δ / slope per line (as shown: scale and offset). */
  const copyCursor = async () => {
    if (!cursor.on) return;
    const t1 = cursor.t1 ?? 0, t2 = cursor.t2 ?? 0;
    const head = dual ? ["", "T1", "T2", "Δ", "Δ/ΔT"] : ["", "T1"];
    const f = dual ? freqOf(t1, t2) : null;
    const lines = [head.join("\t"), (dual ? ["t", t1, t2, t2 - t1, f === null ? "" : `${f} Hz`] : ["t", t1]).join("\t")];
    for (const { s } of rows) {
      const [a, b] = cvals[s.sig] ?? [null, null];
      const labels = labelsOf(runs, s.sig);
      const name = s.label || signalName(runs, s.sig, false);
      if (labels) { lines.push([name, labelText(labels, a) ?? a ?? "", ...(dual ? [labelText(labels, b) ?? b ?? ""] : [])].join("\t")); continue; }
      const v1 = a === null ? null : a * s.scale + s.offset, v2 = b === null ? null : b * s.scale + s.offset;
      lines.push((dual ? [name, v1 ?? "", v2 ?? "", v1 !== null && v2 !== null ? v2 - v1 : "",
        v1 !== null && v2 !== null && t2 !== t1 ? (v2 - v1) / (t2 - t1) : ""] : [name, v1 ?? ""]).join("\t"));
    }
    await copyRows(lines);
  };
  // D14 (3) / D8: a statistic of a line pinned to the run at a glance (by the signal's NAME, so it works on the
  // next file of the same kind; the profile's number is over the whole run - the mean a plain sample mean)
  const pinMenu = (e: React.MouseEvent, name: string) => openMenu(e, (["min", "max", "mean", "range"] as GlanceStat[]).map((stat) => ({
    cmd: "glance-pin",
    label: t(`glStat_${stat}` as "glStat_max"),
    run: () => {
      const st = useApp.getState();
      if (actions.pinGlance(name, stat)) st.toast({ kind: "info", text: t("glPinned", { label: glanceLabel({ name, stat }) }) });
      else st.toast({ kind: "error", text: t("glFull") });
    },
  })));
  // ANA B2: a typed time is brought into view (and is a zoom step, B3)
  const setT = (k: "t1" | "t2", v: number) => actions.goToTime(v, k);

  return (
    <aside className="inspector" aria-label={t("inspector")}>
      <div className="section">
        <h3>
          <span className="eyebrow">{t("cursorValues")}</span>
          <span className="seg" role="group">
            <button className={scope === "active" ? "on" : ""} onClick={() => useApp.setState({ inspectorScope: "active" })}>{t("activePlotOnly")}</button>
            <button className={scope === "all" ? "on" : ""} onClick={() => useApp.setState({ inspectorScope: "all" })}>{t("allPlots")}</button>
          </span>
          <button className="iconbtn sm ana-copy-cursor" title={t("anaCopyCursor")} aria-label={t("anaCopyCursor")} disabled={!cursor.on} onClick={copyCursor}><Icon.Copy /></button>
          {/* RP (1.58): the numbers shown here as a table of the report (values computed again on every sample) */}
          <button className="iconbtn sm ana-report-cursor" title={`${t("rdAddCursor")} - ${t("rdAddCursorHint")}`} aria-label={t("rdAddCursor")} disabled={!rows.length} onClick={addCursorNumbersToReport}><Icon.Report /></button>
        </h3>
        {hiddenNote}
        {freqActive ? <p className="hint insp-freq">{t("inspFreqPlot")}</p> : !cursor.on ? <p className="hint">{t("cursorOff")}</p> : (
          <>
            <label className="acheck" style={{ marginBottom: 6 }}>
              <input type="checkbox" checked={valuesOnPlot} onChange={(e) => useApp.setState({ valuesOnPlot: e.target.checked })} />{t("valuesOnPlot")}</label>
            <div className="ctime"><span className="lbl">T1</span>
              <MomentInput label="T1" value={cursor.t1 ?? 0} onCommit={(v) => { if (v !== null) setT("t1", v); }} /></div>
            {dual && <>
              <div className="ctime"><span className="lbl">T2</span>
                <MomentInput label="T2" value={cursor.t2 ?? 0} onCommit={(v) => { if (v !== null) setT("t2", v); }} /></div>
              <div className="ctime"><span className="lbl" title={t("anaDtHint")}>ΔT</span>
                <span className="num">{cursorTimeText(cursorTime(cursor.t2 ?? 0, tDec) - cursorTime(cursor.t1 ?? 0, tDec), tDec)}</span></div>
              {/* ANA F6: the frequency of one period between the cursors */}
              {rates && <div className="ctime ana-freq" title={t("anaFreqHint")}><span className="lbl">1/ΔT</span>
                <span className="num">{(() => { const f = freqOf(cursor.t1, cursor.t2); return f === null ? "—" : <bdi dir="ltr">{fmtNum(f, lang, 5)} Hz</bdi>; })()}</span></div>}
              {/* H: 1/ΔT and Δ/ΔT were read by none of five people - behind their own name, which stays open once opened */}
              <button className={`linklike ana-rates fold${rates ? " on" : ""}`} aria-expanded={rates} title={t("anaRatesHint")} onClick={() => setRates(!rates)}>{t("anaRates")}</button>
            </>}
            {rows.length > 0 && (
              <table className={`vals${dual ? " dualtbl" : ""}`}>
                {/* RW-1.9: one cursor - its "T1" is the field above, not a column head again */}
                {dual && <thead><tr><th></th><th>T1</th><th>T2</th><th title={t("anaDiffHint")}>Δ</th>{rates && <th title={t("anaSlopeHint")}>{t("slope")}</th>}</tr></thead>}
                <tbody>
                  {rows.map(({ s }) => {
                    const [a, b] = cvals[s.sig] ?? [null, null];
                    const v1 = a === null ? null : a * s.scale + s.offset;
                    const v2 = b === null ? null : b * s.scale + s.offset;
                    const labels = labelsOf(runs, s.sig);
                    const name = <td className="vals-name" title={signalName(runs, s.sig) + (unitOf(signalName(runs, s.sig, false)) ? ` [${unitOf(signalName(runs, s.sig, false))}]` : "")}><span><span className="sw" style={{ background: s.color }} /><FileTag runs={runs} sig={s.sig} /><bdi>{shared ? `…${rowName(s).slice(shared)}` : rowName(s)}</bdi></span></td>;
                    if (labels) {        // text values: the text at each cursor; a difference means nothing here
                      const l1 = labelText(labels, a) ?? fmtNum(a, lang), l2 = labelText(labels, b) ?? fmtNum(b, lang);
                      return (
                        <tr key={s.sig + s.color} className="text-row">
                          {name}
                          <td title={l1}><span className="state-pill" style={stylePill(a)}>{l1}</span></td>
                          {dual && <><td title={l2}><span className="state-pill" style={stylePill(b)}>{l2}</span></td>
                            <td colSpan={rates ? 2 : 1}>{a !== null && b !== null ? (a === b ? "=" : "≠") : "—"}</td></>}
                        </tr>
                      );
                    }
                    return (
                      <tr key={s.sig + s.color}>
                        {name}
                        <td className="num" title={fmtNum(v1, lang, 10)}>{fmtNum(v1, lang, dual ? 4 : 5)}</td>
                        {dual && <><td className="num" title={fmtNum(v2, lang, 10)}>{fmtNum(v2, lang, 4)}</td><td className="num">{v1 !== null && v2 !== null ? fmtNum(v2 - v1, lang, 4) : "—"}</td>
                          {rates && <td className="num">{v1 !== null && v2 !== null && cursor.t2 !== cursor.t1 ? fmtNum((v2 - v1) / ((cursor.t2 ?? 0) - (cursor.t1 ?? 0)), lang, 4) : "—"}</td>}</>}
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            )}
          </>
        )}
      </div>

      <div className="section">
        <h3><span className="eyebrow">{t("statistics")}</span><span style={{ marginInlineStart: "auto", color: "var(--faint)", fontWeight: 400 }}>
          {split ? "" : dual ? t("statsRegion") : t("statsVisible")}</span>
          {!split && <button className="iconbtn sm ba-open" title={t("baHint")} aria-label={t("baMenu")} onClick={() => beforeAfter()}><Icon.Split /></button>}
          <button className="iconbtn sm ana-copy-stats" title={t("copyStats")} aria-label={t("copyStats")} disabled={!statSigs.length} onClick={copyStats}><Icon.Copy /></button></h3>
        {hiddenNote}
        {split && !freqActive && <BeforeAfter lines={statPlots.flatMap((p) => p.signals)} visible={visible} />}
        {!split && whereOptions.length > 0 && (
          <label className="afield stats-where"><span>{t("statsWhere")}</span>
            <select value={where ? `${where.sig}|${where.value}` : ""} onChange={(e) => {
              const v = e.target.value;
              if (!v) { setWhere(null); return; }
              const i = v.lastIndexOf("|");
              setWhere({ sig: v.slice(0, i), value: Number(v.slice(i + 1)) });
            }}>
              <option value="">{t("statsWhereAll")}</option>
              {whereOptions.map((o) => <option key={`${o.sig}|${o.value}`} value={`${o.sig}|${o.value}`}>{o.label}</option>)}
            </select></label>
        )}
        {!split && where && Object.values(stats)[0]?.segments !== undefined && (
          <p className="hint stats-where-note">{t("statsWhereNote", { n: Object.values(stats)[0]!.segments!, s: fmtNum(Object.values(stats)[0]!.duration, lang, 4) })}</p>
        )}
        {freqActive ? <p className="hint insp-freq">{t("inspFreqStats")}</p> : split ? null : !statSigs.length ? <p className="hint">{t("emptyPlot")}</p> : (
          // ANA B6: std and peak-to-peak as columns (two rows of three keep it readable in the Inspector's width);
          // F5: min and max are links to when they happened
          // LK-1: each number carries its name in its cell (data-l, drawn by index.css) - two rows of headers over two rows
          // of numbers had to be paired by position
          <table className="vals stats">
            {statPlots.map((p) => (
              <Fragment key={p.id}>
                {manyStatPlots && <tbody className="stats-plot"><tr><td colSpan={3} className="stats-plot-title">{plotName(p)}</td></tr></tbody>}
                {p.signals.map((s) => {
                  const st = stats[statId(p, s)];
                  const v = st ? shownStats(st, s.scale, s.offset) : null;
                  const off = s.tOffset ?? 0;
                  const cell = (x: number | null | undefined, l: TKey) => <td className="num" data-l={t(l)} title={fmtNum(x ?? null, lang, 10)}>{!st && statsLoading ? "…" : fmtNum(x ?? null, lang, 4)}</td>;
                  const link = (x: number | undefined, at: number | undefined, cls: string, hint: TKey, l: TKey) => at === undefined || x === undefined ? cell(x, l) : (
                    <td className="num" data-l={t(l)} title={`${fmtNum(x, lang, 10)} · t = ${momentText(at + off, lang, 8)}`}>
                      <button className={`linklike stats-goto ${cls}`} aria-label={`${t(hint)}: ${momentText(at + off, lang, 8)}`}
                        onClick={() => actions.goToTime(at + off)}>{fmtNum(x, lang, 4)}</button></td>);
                  return (
                    <tbody key={s.sig + s.color} title={st ? `${t("count")}: ${fmtInt(st.samples, lang)}` : ""}>
                      <tr className="name-row"><td colSpan={3}><span className="sw" style={{ background: s.color }} /><FileTag runs={runs} sig={s.sig} /><bdi>{s.label || signalName(runs, s.sig, false)}</bdi>
                        {st?.weighting === "time" && <span className="stats-tw" data-gaps={st.gaps ?? 0} title={t("statsTimeWeighted", { n: st.gaps ?? 0 })}>⏱</span>}
                        {!labelsOf(runs, s.sig) && !s.sig.startsWith("derived/") && <button className="iconbtn sm stats-pin" title={t("glPinTo")} aria-label={`${t("glPinTo")}: ${s.label || signalName(runs, s.sig, false)}`}
                          onClick={(e) => pinMenu(e, s.sig.slice(s.sig.indexOf("/") + 1))}><Icon.Star width={12} height={12} /></button>}</td></tr>
                      {labelsOf(runs, s.sig)
                        ? <tr><td colSpan={3} className="hint">{t("textStatsNote", { n: Object.keys(labelsOf(runs, s.sig)!).length })}</td></tr>
                        : <>
                            <tr>{link(v?.min, v?.tMin, "stats-min", "anaGoMin", "minimal")}{link(v?.max, v?.tMax, "stats-max", "anaGoMax", "maximal")}{cell(v?.mean, "mean")}</tr>
                            <tr className="stats-2">{cell(v?.rms, "rms")}{cell(v?.std, "std")}{cell(v?.p2p, "p2p")}</tr>
                          </>}
                    </tbody>
                  );
                })}
              </Fragment>
            ))}
          </table>
        )}
      </div>

      {multi.length > 1 && (
        <div className="section">
          <h3><span className="eyebrow">{t("nSelected", { n: multi.length })}</span>
            <button className="linklike" style={{ marginInlineStart: "auto", fontWeight: 400 }} onClick={() => useApp.setState({ multi: [] })}>{t("clearSelection")}</button></h3>
          <p className="hint" style={{ fontSize: "var(--fs-m)", margin: "0 0 8px" }}>{t("batchHint")}</p>
          {(() => {
            const items = multi.map((m) => ({ m, s: tab.plots.find((p) => p.id === m.plotId)?.signals.find((x) => x.sig === m.sig) })).filter((x) => x.s);
            const same = (k: "scale" | "offset" | "width" | "tOffset") => {
              const vals = items.map((x) => (x.s as any)[k] ?? 0);
              return vals.length && vals.every((v) => v === vals[0]) ? vals[0] : null;   // (WC: lines of another tab: "undefined")
            };
            const field = (k: "scale" | "offset" | "width" | "tOffset", label: string) => (
              <div className="field" key={k}><label>{label}</label>
                <BatchInput label={label} value={same(k)} onCommit={(v) => actions.updateSignals(multi, { [k]: k === "width" ? Math.max(0.5, Math.min(6, v)) : v })} /></div>
            );
            return <>
              {field("scale", t("scale"))}{field("offset", t("offset"))}{field("tOffset", t("signalTimeOffset"))}{field("width", t("width"))}
              {/* N4: colour and line style through the same change as the Style lines dialog (one Undo) */}
              <div className="field"><label>{t("color")}</label>
                <div className="swatches batch-colors">
                  <button className="sl-palette" title={t("stylePaletteHint")} onClick={() => actions.styleLines(multi, { color: "palette" })}>{t("stylePalette")}</button>
                  {TRACE_COLORS.slice(0, 8).map((c) => (
                    <button key={c} className={items.every((x) => x.s!.color === c) ? "on" : ""} style={{ background: c }} aria-label={c}
                      onClick={() => actions.styleLines(multi, { color: c })} />
                  ))}
                </div></div>
              <div className="field"><label>{t("lineStyle")}</label>
                <select className="batch-style" value="" aria-label={t("lineStyle")}
                  onChange={(e) => { const v = e.target.value as "auto" | LineStyle; if (v) actions.styleLines(multi, { lineStyle: v }); }}>
                  <option value="">{t("styleKeep")}</option>
                  <option value="auto">{t("lineAuto")}</option>
                  {LINE_STYLES.map((k) => <option key={k} value={k}>{t(`lineStyle_${k}` as "lineStyle_solid")}</option>)}
                </select></div>
              {(unfolded.lane || items.some((x) => x.s!.state || discrete(x.m.sig))) && <div className="field"><label>{t("display")}</label>
                <span className="seg">
                  <button onClick={() => actions.updateSignals(multi, { state: false })}>{t("asLine")}</button>
                  <button onClick={() => actions.updateSignals(multi, { state: true })}>{t("asStates")}</button>
                </span></div>}
              <div className="arow">
                {/* hand the legend selection over: Change them / New signals start with exactly these signals */}
                {(() => {
                  const sigs = Array.from(new Set(multi.map((m) => m.sig)));
                  return <>
                    <button className="btn outline" onClick={() => useApp.setState({ transformTargets: sigs })}>{t("editSelected")}</button>
                    <button className="btn outline" onClick={() => useApp.setState({ analysisSeed: sigs, panel: "analysis" })}>{t("batchDerived")}</button>
                  </>;
                })()}
                <button className="btn outline batch-style-dlg" onClick={() => useApp.setState({ styleDialog: { name: t("nSelected", { n: multi.length }), sigs: Array.from(new Set(multi.map((m) => m.sig))), lines: multi } })}>{t("styleSelected")}</button>
                <button className="btn outline" onClick={() => actions.removeSignals(multi)}>{t("remove")}</button>
              </div>
            </>;
          })()}
        </div>
      )}

      <FxSection />{/* MR9 (W8): the ƒ of the selected line(s) */}

      <div className="section">
        <h3><span className="eyebrow">{t("properties")}</span></h3>
        {!sel || !selected ? <p className="hint">{t("selectSignalHint")}</p> : (
          <div key={selected.plotId + selected.sig}>
            <div className="field"><label>{t("label")}</label>
              <input defaultValue={sel.label ?? ""} placeholder={signalName(runs, sel.sig, false)}
                onBlur={(e) => actions.updateSignal(selected.plotId, sel.sig, { label: e.target.value.trim() || undefined })}
                onKeyDown={(e) => { if (e.key === "Enter") (e.target as HTMLInputElement).blur(); }} /></div>
            <div className="field"><label>{t("color")}</label>
              <div className="swatches">
                {TRACE_COLORS.map((c) => (
                  <button key={c} className={c === sel.color ? "on" : ""} style={{ background: c }} aria-label={c}
                    onClick={() => actions.updateSignal(selected.plotId, sel.sig, { color: c })} />
                ))}
                {/* MR1: a chosen colour back to the colour rule (its name's colour, or its recording's) */}
                {sel.colorSet && <button className="mrc-auto-colour" title={t("mrcAutoColourHint")} onClick={() => actions.updateSignal(selected.plotId, sel.sig, { colorSet: false })}>{t("mrcAutoColour")}</button>}
              </div></div>
            {/* H: a lane is for a signal of a few values; any other: the line's right-click ▸ Display, or Ctrl+K */}
            {(sel.state || looksDiscrete || unfolded.lane) && <div className="field"><label>{t("display")}</label>
              <span className="seg">
                <button className={!sel.state ? "on" : ""} onClick={() => actions.updateSignal(selected.plotId, sel.sig, { state: false })}>{t("asLine")}</button>
                <button className={sel.state ? "on" : ""} onClick={() => actions.updateSignal(selected.plotId, sel.sig, { state: true })}>{t("asStates")}</button>
              </span></div>}
            {!sel.state && looksDiscrete &&
              <p className="hint" style={{ margin: "-2px 0 10px", fontSize: "var(--fs-m)" }}>{t("looksDiscrete")}</p>}
            {sel.state && <Segments sig={sel.sig} tOffset={sel.tOffset ?? 0} />}
            {!sel.state && (() => {
              // U4: a setpoint beside its measured value is dashed by itself; Solid / Dashed by hand win
              // N3: lineStyle by hand > the old dash by hand > automatic; Solid / Dashed keep writing the old
              // dash (sessions of 1.23 read it), Dotted / Dash-dot the new lineStyle
              const v = sel.lineStyle && sel.lineStyle !== "solid" && sel.lineStyle !== "dash" ? sel.lineStyle
                : sel.lineStyle ?? (sel.dash === true ? "dash" : sel.dash === false ? "solid" : "auto");
              const plotSigs = ws.tabs.flatMap((tb) => tb.plots).find((p) => p.id === selected.plotId)?.signals ?? [];
              const autoDashed = setpointsIn(plotSigs).has(sel.sig);
              const set = (k: "auto" | LineStyle) => actions.updateSignal(selected.plotId, sel.sig, k === "auto" ? { lineStyle: undefined, dash: undefined }
                : k === "solid" || k === "dash" ? { lineStyle: undefined, dash: k === "dash" } : { lineStyle: k, dash: undefined });
              return <div className="field"><label>{t("lineStyle")}</label>
                <span className="seg wrap" title={t("lineAutoHint")}>
                  <button className={v === "auto" ? "on" : ""} onClick={() => set("auto")}>{`${t("lineAuto")} (${autoDashed ? t("lineDashed") : sel.autoStyle && sel.autoStyle !== "solid" ? t(`lineStyle_${sel.autoStyle}` as TKey) : t("lineSolid")})`}</button>
                  {LINE_STYLES.map((k) => <button key={k} className={v === k ? "on" : ""} onClick={() => set(k)}>{t(`lineStyle_${k}` as TKey)}</button>)}
                </span></div>;
            })()}
            <div className="field"><label>{t("width")}</label>
              <NumInput label={t("width")} value={sel.width} map={(v) => Math.max(0.5, Math.min(6, v))}
                onCommit={(v) => actions.updateSignal(selected.plotId, sel.sig, { width: v })} /></div>
            <div className="field"><label>{t("scale")}</label>
              <NumInput label={t("scale")} value={sel.scale} ok={(v) => v !== 0} onCommit={(v) => actions.updateSignal(selected.plotId, sel.sig, { scale: v })} /></div>
            <div className="field"><label>{t("offset")}</label>
              <NumInput label={t("offset")} value={sel.offset} onCommit={(v) => actions.updateSignal(selected.plotId, sel.sig, { offset: v })} /></div>
            {!sel.state && <Limits plotId={selected.plotId} ps={sel} region={region} />}
            {!sel.state && !labelsOf(runs, sel.sig) && (steps[sel.sig] || unfolded.step || stepInfoFor === sel.sig) && <StepInfo key={sel.sig} ps={sel} region={region} startOpen={stepInfoFor === sel.sig} />}
            <div className="field"><label>{t("signalTimeOffset")}</label>
              <NumInput label={t("signalTimeOffset")} value={sel.tOffset ?? 0} onCommit={(v) => actions.updateSignal(selected.plotId, sel.sig, { tOffset: v })} /></div>
            <button className="btn outline" onClick={() => actions.removeSignal(selected.plotId, sel.sig)}>{t("remove")}</button>
          </div>
        )}
      </div>
      <div className="section notes-section">
        <h3><span className="eyebrow">{t("notes")}</span>
          <button className="iconbtn sm" style={{ marginInlineStart: "auto" }} onClick={() => actions.addNoteAtCursor()}
            title={`${t("noteAdd")} (${shownKeys("N")})`} aria-label={t("noteAdd")}><Icon.Plus /></button></h3>
        {!(ws.notes ?? []).length ? <p className="hint" title={t("notesEmpty")}>{t("notesEmptyShort")}</p> : (
          <ol className="notes-list">
            {[...(ws.notes ?? [])].sort((a, b) => a.t - b.t).map((n) => (
              <li key={n.id}>
                {/* ANA B4: a span note brings both cursors and the span back */}
                <button className="pchange" onClick={() => (n.t2 !== undefined ? actions.showSpan(Math.min(n.t, n.t2), Math.max(n.t, n.t2)) : actions.goToTime(n.t))} title={t("logGoTo")}>
                  {n.t2 !== undefined ? stretchText(n.t, n.t2, lang) : momentText(n.t, lang)}</button>
                <span className={`note-text${n.status ? ` fs-${n.status}` : ""}`} onDoubleClick={() => actions.editNote(n.id)}>{n.text}</span>
                <select className="note-status" value={n.status ?? ""} aria-label={t("fsLabel")} title={t("fsLabel")}
                  onChange={(e) => setFindingStatus(n.id, e.target.value as FindingStatus | "")}>
                  <option value="">{t("fs_mark")}</option><option value="open">{t("fs_open")}</option>
                  <option value="explained">{t("fs_explained")}</option><option value="fault">{t("fs_fault")}</option>
                  <option value="rejected">{t("fs_rejected")}</option>
                </select>
                {n.view && <button className="iconbtn sm note-view" onClick={() => restoreView(n.view!)} aria-label={t("fsView")} title={t("fsView")}>⌖</button>}
                <button className="iconbtn sm" onClick={() => actions.editNote(n.id)} aria-label={t("noteEdit")} title={t("noteEdit")}><Icon.Edit /></button>
                <button className="iconbtn sm" onClick={() => actions.removeNote(n.id)} aria-label={t("remove")} title={t("remove")}><Icon.Trash /></button>
              </li>
            ))}
          </ol>
        )}
      </div>
    </aside>
  );
}

/** T46: the file's tag before a signal name when several files are open. */
function FileTag({ runs, sig }: { runs: RunInfo[]; sig: string }) {
  const m = showFileTags(runs) ? fileMark(runs, sig) : null;
  return m ? <span className="file-tag" style={tagStyle(m.color, { marginInlineEnd: 4 })}>{m.tag}</span> : null;
}

