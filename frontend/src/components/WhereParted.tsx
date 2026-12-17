/* IV5: Where did the runs part - What changed's second mode (the first: around the cursors, WhatChanged.tsx). Two runs
   (or two files of one joined recording) lined up in time; which signals came apart first, and in what order - read
   from the recordings, not from the model's code. Earlier is a candidate, not a cause.
   The settings are one plain object in the UI state `parted` (parted.ts: DivergenceSettings, and the last answer's
   summary) - local: choosing A and B never changes the links or the groups (owner, 2026-12-17). The heat map asks the
   backend for one column per device pixel it is drawn with (every sample counted there, the max per column). */
import { useEffect, useMemo, useRef, useState } from "react";
import { api, isAborted, latest, type DivergenceResult, type PartedAlign, type PartedRange, type PartedSignal, type RunInfo } from "../api";
import { activeTab, onTimeAxis, useApp } from "../store";
import { dictionaries, fmtNum, translate, useT, type Lang, type TKey } from "../i18n";
import { Icon } from "../icons";
import { record } from "../investigation";
import { analysisTargets, apart, targetName, targetShort, type Target } from "../recordings";
import { caseAnswered } from "../cases";
import { CaseNotice } from "./CaseList";
import { heatPos, heatRGB, inputsOf, parseRGB, partedRequest, partedSnapshot, partedSummary, rankBlocks, refusalKey, scopeNames, targetOf, wordOf,
  type DivergenceSettings, type PartedScope, type RGB } from "../parted";
import { VIRIDIS } from "../colormap";
import { plotPartedRow, plotPartedTop } from "../compareRuns";
import TargetSelect from "./TargetSelect";
import WcModes from "./WcModes";
import { usePlace } from "../shell/PanelFrame";
import { showPlotsBeside } from "./rail";

type T = ReturnType<typeof useT>;
const TOP_N = 5;
const ROW_H = 14;                        // a heat-map row, CSS px

/** the names a target's runs have (a joined recording: its own and its files') */
const namesOf = (runs: RunInfo[], t: Target | null) => new Set(t ? runs.filter((r) => t.runIds.includes(r.id)).flatMap((r) => r.signals.map((s) => s.name)) : []);
const stateNamesOf = (runs: RunInfo[], t: Target | null) => new Set(t ? runs.filter((r) => t.runIds.includes(r.id)).flatMap((r) => r.signals)
  .filter((s) => (s.labels && Object.keys(s.labels).length > 0) || s.discrete).map((s) => s.name) : []);

export default function WhereParted() {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const runs = useApp((s) => s.runs);
  const ws = useApp((s) => s.ws);
  const cursor = useApp((s) => s.cursor);
  const pc = useApp((s) => s.parted)!;
  const s = pc.settings;
  const set = (p: Partial<DivergenceSettings>) => {
    const cur = useApp.getState().parted;
    if (cur) useApp.setState({ parted: { ...cur, settings: { ...cur.settings, ...p } } });
  };
  const place = usePlace();
  const targets = useMemo(() => analysisTargets(runs), [runs]);
  const A = targetOf(targets, s.a), B = targetOf(targets, s.b);
  const span = cursor.on && cursor.dual && cursor.t1 !== null && cursor.t2 !== null && cursor.t1 !== cursor.t2
    ? { a: Math.min(cursor.t1, cursor.t2), b: Math.max(cursor.t1, cursor.t2) } : null;
  // the span follows the cursors while it is the range
  useEffect(() => {
    if (s.range === "span" && span && (span.a !== s.t0 || span.b !== s.t1)) set({ t0: span.a, t1: span.b });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [s.range, span?.a, span?.b]);

  // what may line them up: a state both have, a signal both have
  const common = useMemo(() => { const b = namesOf(runs, B); return [...namesOf(runs, A)].filter((n) => b.has(n)); }, [runs, A?.id, B?.id]);  // eslint-disable-line react-hooks/exhaustive-deps
  const states = useMemo(() => { const b = stateNamesOf(runs, B); return [...stateNamesOf(runs, A)].filter((n) => b.has(n)); }, [runs, A?.id, B?.id]);  // eslint-disable-line react-hooks/exhaustive-deps
  const aligned = [...(A?.runIds ?? []), ...(B?.runIds ?? [])].some((id) => (runs.find((r) => r.id === id)?.timeOffset ?? 0) !== 0);
  // the signals a scope looks at
  const plotted = useMemo(() => {
    const tabs = s.scope === "tab" ? [activeTab(ws)] : s.scope === "plots" ? ws.tabs : [];
    return [...new Set(tabs.flatMap((tb) => tb.plots.filter(onTimeAxis).flatMap((p) => p.signals.map((x) => x.sig))))];
  }, [ws, s.scope]);
  const names = A && B ? scopeNames(runs, A, B, plotted) : [];

  // the heat map's columns: its drawn width in device pixels, asked again when it changes (debounced)
  const [cols, setCols] = useState(0);
  const colRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = colRef.current;
    if (!el) return;
    let timer = 0;
    const measure = () => setCols(Math.max(1, Math.min(4000, Math.round(el.clientWidth * (window.devicePixelRatio || 1)))));
    measure();
    const ro = new ResizeObserver(() => { window.clearTimeout(timer); timer = window.setTimeout(measure, 250); });
    ro.observe(el);
    return () => { ro.disconnect(); window.clearTimeout(timer); };
  }, []);

  // the sensitivity: typed as a percent, asked a moment after the last key
  const [floorText, setFloorText] = useState(s.floor ? String(+(s.floor * 100).toPrecision(6)) : "");
  useEffect(() => {
    const id = window.setTimeout(() => {
      const v = Number(floorText.replace(",", "."));
      const f = floorText.trim() && Number.isFinite(v) && v > 0 ? Math.min(v, 100) / 100 : 0;
      if (f !== useApp.getState().parted?.settings.floor) set({ floor: f });
    }, 400);
    return () => window.clearTimeout(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [floorText]);

  const req = A && B ? partedRequest(s, names, cols || 1) : { why: "pvWhyRuns" as TKey };
  const key = JSON.stringify(req);
  const [res, setRes] = useState<DivergenceResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  useEffect(() => {
    if (!cols || "why" in req) { setBusy(false); setErr(""); return; }
    let gone = false, counted = true;
    // the existing busy pattern: the status bar's Loading… and a busy pointer, the panel's own line
    useApp.setState((st) => ({ busy: st.busy + 1 }));
    document.body.classList.add("sv-working");
    const done = () => { if (!counted) return; counted = false; useApp.setState((st) => ({ busy: Math.max(0, st.busy - 1) })); document.body.classList.remove("sv-working"); };
    setBusy(true); setErr("");
    latest("divergence", () => api.divergence(req)).then((r) => {
      if (gone) return;
      setRes(r);
      const sum = partedSummary(r);
      const cur = useApp.getState().parted;
      if (cur) useApp.setState({ parted: { ...cur, summary: sum } });
      // IV6: the answer is a case (a new question makes one; the same one compares with its snapshot)
      const caseId = caseAnswered("divergence", s, partedSnapshot(sum, s, names, r)) ?? undefined;
      // the journal, as What changed writes it (once per answer that says something new)
      const L = useApp.getState().lang;
      const text = translate(L, "jParted", { a: A ? targetShort(A) : "A", b: B ? targetShort(B) : "B", from: fmtNum(r.range.t0, L, 6), to: fmtNum(r.range.t1, L, 6),
        list: sum.ranked.slice(0, 4).map((x) => `${x.name} (${fmtNum(x.t, L, 4)} s)`).join(", ") || "–" });
      const j = useApp.getState().journal;
      if (j[j.length - 1]?.text !== text) record(text, true, "changed", caseId);
    }).catch((e) => { if (!gone && !isAborted(e)) { setRes(null); setErr(String((e as Error).message)); } })
      .finally(() => { done(); if (!gone) setBusy(false); });
    return () => { gone = true; done(); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, cols > 0]);

  // the dashed lines on the plots: where each ranked signal parted (A on its own clock)
  useEffect(() => {
    if (res) useApp.setState({ changeMarks: Object.fromEntries(res.ranked.flatMap((x) => (x.t === undefined ? [] : [[x.idB, x.t], [x.idA, x.tA ?? x.t]]))) });
  }, [res]);
  useEffect(() => () => useApp.setState({ changeMarks: null }), []);

  const close = () => useApp.setState({ parted: null, changeMarks: null });
  const why = "why" in req ? t(req.why) : "";
  const errKey = err ? refusalKey(err) : null;
  const ranked = res?.ranked ?? [];
  const blocks = rankBlocks(ranked);
  const order = blocks.flatMap((b) => b.rows);
  const n = ranked.length;
  const onRow = (x: PartedSignal) => { if (res) void plotPartedRow(x, res).catch((e) => useApp.getState().toast({ kind: "error", text: String((e as Error).message) })); };
  const range = (r: PartedRange) => {
    const ev = r === "event" && s.event === undefined && cursor.on && cursor.t1 !== null ? { event: cursor.t1 } : {};
    set({ range: r, ...(r === "span" && span ? { t0: span.a, t1: span.b } : {}), ...ev });
  };

  return (
    <section className="wc-section pv-section" data-busy={busy ? "1" : "0"} data-n={res ? n : ""}>
      <div className="wc-head">
        <h3>{t("wcTitle")}</h3>
        {place === "stage" && <button className="btn outline sm wc-back" title={t("wcBackHint")} onClick={showPlotsBeside}>{t("wcBackToPlots")}</button>}
        <button className="iconbtn wc-close" aria-label={t("close")} onClick={close}><Icon.X /></button>
      </div>
      <WcModes mode="parted" />
      <CaseNotice />
      <p className="hint pv-caveat">{t("pvCaveat")}</p>

      <div className="pv-settings">
        <div className="pv-ab">
          <label className="pv-field"><span>{t("pvA")}</span>
            <TargetSelect className="pv-a" targets={targets} value={A?.id ?? ""} label={t("pvA")}
              onChange={(id) => { const x = targets.find((y) => y.id === id); if (x) set({ a: x.runIds, ...(B && !apart(x, B) ? { b: targets.find((y) => apart(y, x))?.runIds ?? s.b } : {}) }); }} /></label>
          <button className="btn outline sm pv-swap" title={t("pvSwap")} aria-label={t("pvSwap")} onClick={() => set({ a: s.b, b: s.a })}>⇄</button>
          <label className="pv-field"><span>{t("pvB")}</span>
            <TargetSelect className="pv-b" targets={A ? targets.filter((x) => apart(x, A)) : targets} value={B?.id ?? ""} label={t("pvB")}
              onChange={(id) => { const x = targets.find((y) => y.id === id); if (x) set({ b: x.runIds }); }} /></label>
        </div>
        <div className="pv-line">
          <label className="pv-field"><span>{t("pvLineUp")}</span>
            <select className="pv-align" value={s.align} onChange={(e) => set({ align: e.target.value as PartedAlign })}>
              <option value="start">{t("mrwAlignStart")}</option>
              {(aligned || s.align === "aligned") && <option value="aligned">{t("mrwAlignAligned")}</option>}
              {(states.length > 0 || s.align === "state") && <option value="state">{t("mrwAlignState")}</option>}
              <option value="auto">{t("pvAlignAuto")}</option>
            </select></label>
          {s.align === "state" && (
            <label className="pv-field"><span>{t("pvState")}</span>
              <select className="pv-state" dir="ltr" value={s.state ?? ""} onChange={(e) => set({ state: e.target.value || undefined })}>
                <option value="">–</option>
                {states.map((x) => <option key={x} value={x}>{x}</option>)}
              </select></label>
          )}
          {s.align === "auto" && (
            <label className="pv-field"><span>{t("pvAlignSignal")}</span>
              <select className="pv-alignsig" dir="ltr" value={s.alignSignal ?? ""} onChange={(e) => set({ alignSignal: e.target.value || undefined })}>
                <option value="">{t("pvAlignSignalAuto")}</option>
                {common.map((x) => <option key={x} value={x}>{x}</option>)}
              </select></label>
          )}
          <label className="pv-field"><span>{t("pvRange")}</span>
            <select className="pv-range" value={s.range} onChange={(e) => range(e.target.value as PartedRange)}>
              <option value="whole">{t("pvRangeWhole")}</option>
              <option value="span">{t("pvRangeSpan")}</option>
              <option value="event">{t("pvRangeEvent")}</option>
            </select></label>
          {s.range === "event" && (
            <span className="pv-event">
              <label className="pv-field"><span>{t("pvEvent")}</span>
                <input className="pv-event-at" type="number" step="any" dir="ltr" value={s.event ?? ""}
                  onChange={(e) => set({ event: e.target.value === "" ? undefined : Number(e.target.value) })} /></label>
              <button className="btn outline sm pv-event-cursor" disabled={!cursor.on || cursor.t1 === null}
                onClick={() => { if (cursor.t1 !== null) set({ event: cursor.t1 }); }}>{t("pvEventCursor")}</button>
              <span className="hint">{t("pvEventHint")}</span>
            </span>
          )}
          <label className="pv-field"><span>{t("pvScope")}</span>
            <select className="pv-scope" value={s.scope} onChange={(e) => set({ scope: e.target.value as PartedScope })}>
              <option value="all">{t("pvScopeAll")}</option>
              <option value="tab">{t("pvScopeTab")}</option>
              <option value="plots">{t("pvScopePlots")}</option>
            </select></label>
        </div>
        <div className="pv-line pv-sense" title={t("pvFloorHint")}>
          <label className="pv-field pv-floor-l"><span>{t("pvFloor")}</span>
            <input className="pv-floor" type="number" min={0} max={100} step="any" dir="ltr" placeholder={t("pvFloorOff")} value={floorText}
              onChange={(e) => setFloorText(e.target.value)} /><span>{t("pvFloorUnit")}</span></label>
          {res && <span className="pv-count" data-n={n}>{t(n === 0 ? "pvCountNone" : n === 1 ? "pvCountOne" : "pvCount", { n })}</span>}
        </div>
      </div>

      {why && <p className="hint pv-why">{why}</p>}
      {busy && <div className="pv-busy" role="status"><span className="pv-bar" /><span className="hint">{t("pvBusy")}</span></div>}
      {err && <p className="hint err pv-err">{errKey ? t(errKey) : err}</p>}

      {res && !why && !err && (
        <div className={`pv-answer${busy ? " stale" : ""}`}>
          <p className="hint pv-header">
            {t("pvHeader", { a: `\u2068${A ? targetName(A) : "A"}\u2069`, b: `\u2068${B ? targetName(B) : "B"}\u2069`,
              from: fmtNum(res.range.t0, lang, 6), to: fmtNum(res.range.t1, lang, 6) })}
            {Math.abs(res.shift) > 1e-12 ? t("pvShifted", { s: fmtNum(res.shift, lang, 4) }) : ""}</p>
          <div className={`card wc-verdict${n ? " warn" : ""}`}><p className="card-title wc-sum pv-sum">{summaryOf(t, lang, order, res)}</p></div>
          <Inputs t={t} lang={lang} res={res} />
        </div>
      )}
      {/* always there: its width is the heat map's columns */}
      <div className="pv-heatwrap" dir="ltr">
        <div className="pv-heatnames" />
        <div className="pv-heatcol" ref={colRef} />
      </div>
      {res && !why && !err && (
        <div className={`pv-answer${busy ? " stale" : ""}`}>
          {n > 0 && <Heat t={t} lang={lang} res={res} rows={order} onRow={onRow} cols={cols}
            onEvent={s.range === "event" ? (at) => set({ event: at }) : null} />}
          {n > 0 && <Ranking t={t} lang={lang} blocks={blocks} res={res} runs={runs} A={A} B={B} onRow={onRow} />}
          {n > 0 && (
            <div className="occ-actions">
              <button className="btn primary sm pv-plot-top" onClick={() => plotPartedTop(order.slice(0, TOP_N), res)}>
                {t("pvPlotTop", { n: Math.min(TOP_N, n) })}</button>
            </div>
          )}
          <Rest t={t} lang={lang} res={res} />
        </div>
      )}
    </section>
  );
}

/** The verdict in one sentence: the first that parted, then the order. */
function summaryOf(t: T, lang: Lang, order: PartedSignal[], res: DivergenceResult): string {
  if (!order.length) return t("pvSummaryNone", { from: fmtNum(res.range.t0, lang, 6), to: fmtNum(res.range.t1, lang, 6) });
  const [first, ...rest] = order;
  const at = fmtNum(first.t ?? 0, lang, 4);
  if (!rest.length) return t("pvSummaryOne", { first: first.name, t: at });
  return t("pvSummary", { first: first.name, t: at, rest: rest.slice(0, 5).map((x) => x.name).join(" → ") + (rest.length > 5 ? " …" : "") });
}

/** What differs in the inputs, above the ranking: the constants that differ, then the signals only one run has. */
function Inputs({ t, lang, res }: { t: T; lang: Lang; res: DivergenceResult }) {
  const [open, setOpen] = useState(false);
  const inputs = inputsOf(res);
  const val = (v: unknown) => (typeof v === "number" ? fmtNum(v, lang, 6) : v === null || v === undefined ? "–" : String(v));
  return (
    <div className="pv-inputs">
      <h4 className="eyebrow">{t("pvInputs")}</h4>
      {inputs.length ? (
        <table className="data pv-const">
          <thead><tr><th>{t("pvColConst")}</th><th>A</th><th>B</th></tr></thead>
          <tbody>{inputs.map((x) => (
            <tr key={x.name} data-name={x.name}><td><bdi dir="ltr">{x.name}</bdi></td><td className="num">{val(x.a)}</td><td className="num">{val(x.b)}</td></tr>))}</tbody>
        </table>
      ) : <p className="hint">{t("pvInputsNone")}</p>}
      {(res.onlyA.length > 0 || res.onlyB.length > 0) && (
        <p className="hint pv-only">{t("pvOnly", { a: res.onlyA.length, b: res.onlyB.length })}{" "}
          <button className="linklike pv-only-toggle" aria-expanded={open} onClick={() => setOpen(!open)}>{t(open ? "pvOnlyHide" : "pvOnlyShow")}</button></p>
      )}
      {open && <ul className="pv-only-list">
        {res.onlyA.length > 0 && <li><b>{t("pvOnlyA")}:</b> <bdi dir="ltr">{res.onlyA.join(", ")}</bdi></li>}
        {res.onlyB.length > 0 && <li><b>{t("pvOnlyB")}:</b> <bdi dir="ltr">{res.onlyB.join(", ")}</bdi></li>}
      </ul>}
    </div>
  );
}

const DICT = dictionaries.en as Record<string, string>;
/** a number inside a sentence of either language: isolated left to right (U+2066 ... U+2069) */
const ltr = (v: string) => `\u2066${v}\u2069`;

/** The ranking: earliest first, ties as one block; a row in one click (A, B and A − B on the plots). */
function Ranking({ t, lang, blocks, res, runs, A, B, onRow }: { t: T; lang: Lang; blocks: ReturnType<typeof rankBlocks>; res: DivergenceResult;
  runs: RunInfo[]; A: Target | null; B: Target | null; onRow: (x: PartedSignal) => void }) {
  let k = 0;
  const num = (v: number, d = 4) => fmtNum(v, lang, d);
  const colA = runs.find((r) => r.id === A?.id)?.color || A?.color || "var(--focus)";
  const colB = runs.find((r) => r.id === B?.id)?.color || B?.color || "var(--amber)";
  return (
    <div className="pv-rank">
      <h4 className="eyebrow">{t("pvRanking")}</h4>
      <table className="data pv-table">
        <thead><tr><th>#</th><th>{t("pvColSignal")}</th><th>{t("pvColWhen")}</th><th>{t("pvColSize")}</th><th>{t("pvColWhy")}</th><th>{t("pvColFollows")}</th></tr></thead>
        {blocks.map((bl, bi) => (
          <tbody key={bi} className={bl.rows.length > 1 ? "pv-tieblock" : undefined}>
            {bl.rows.length > 1 && <tr className="pv-tie"><td colSpan={6}>{t("pvTie", { a: num(bl.t0), b: num(bl.t1) })}</td></tr>}
            {bl.rows.map((x) => {
              k++;
              const u = x.tUncertainty ?? 0;
              const end = x.atEnd, ev = x.atEvent;
              return (
                <tr key={x.name} className="pv-row" data-name={x.name} data-t={x.t}>
                  <td className="num">{k}</td>
                  <td className="pv-sig">
                    <button className="linklike pv-name" dir="ltr" title={t("pvRowHint")} onClick={() => onRow(x)}>{x.name}</button>
                    <PairSpark x={x} res={res} a={colA} b={colB} />
                  </td>
                  <td className="num pv-when">{u > 0 ? t("pvAbout", { t: ltr(num(x.t ?? 0)), u: ltr(num(u, 2)) }) : <bdi dir="ltr">{num(x.t ?? 0)}</bdi>}</td>
                  <td className="pv-size">
                    <span className={x.up ? "up" : "down"}>{x.up ? "↑" : "↓"} {t(x.up ? "pvUp" : "pvDown")}</span>
                    {end && <span className="muted"> · {t("pvAtEnd", { d: ltr(num(end.d, 3)) })} ({t("pvTimes", { x: ltr(num(Math.min(end.ratio, 1e6), 2)) })})</span>}
                    {ev && <span className="muted"> · {t("pvAtEvent", { d: ltr(num(ev.d, 3)) })}</span>}
                  </td>
                  <td className="pv-from">{wordOf(t, "pvFrom_", x.thresholdFrom, DICT)}{x.by ? <span className="muted"> · {wordOf(t, "pvBy_", x.by, DICT)}</span> : null}</td>
                  <td className="pv-follows">{x.follows ? (x.follows.lag === null
                    ? t("pvFollowsOrder", { name: `\u2068${x.follows.name}\u2069` })
                    : t("pvFollows", { name: `\u2068${x.follows.name}\u2069`, lag: num(x.follows.lag, 2) })) : ""}</td>
                </tr>
              );
            })}
          </tbody>
        ))}
      </table>
    </div>
  );
}

/** A over B, small: each run's own samples (min/max-decimated by the server, every rise and fall kept), A on B's clock. */
function PairSpark({ x, res, a, b }: { x: PartedSignal; res: DivergenceResult; a: string; b: string }) {
  const W = 72, H = 18;
  const all = [...(x.sparkA?.y ?? []), ...(x.sparkB?.y ?? [])].filter((v): v is number => v !== null && Number.isFinite(v));
  if (all.length < 2) return null;
  const lo = Math.min(...all), hi = Math.max(...all), sp = hi - lo || 1;
  const t0 = res.range.t0, L = res.range.t1 - t0 || 1;
  const pts = (s?: { t: number[]; y: (number | null)[] }) => (s ? s.t.map((tt, i) => (s.y[i] === null ? null : `${((tt - t0) / L) * W},${H - 1 - ((s.y[i]! - lo) / sp) * (H - 2)}`)).filter(Boolean).join(" ") : "");
  return (
    <svg className="pv-spark" width={W} height={H} aria-hidden="true">
      <polyline points={pts(x.sparkB)} fill="none" stroke={b} strokeWidth={1.2} />
      <polyline points={pts(x.sparkA)} fill="none" stroke={a} strokeWidth={1.2} strokeDasharray="3 2" />
    </svg>
  );
}

/** The heat map: a row per ranked signal in the ranking's order, one column per device pixel (the server's max ratio
 *  in each, every sample counted), the colour on the server's log scale - grey under the threshold, the app's
 *  sequential palette from 1 (where a rule fires) up; ▏ where each parted. Time runs left to right in either language. */
function Heat({ t, lang, res, rows, onRow, onEvent, cols }: { t: T; lang: Lang; res: DivergenceResult; rows: PartedSignal[];
  onRow: (x: PartedSignal) => void; onEvent: ((at: number) => void) | null; cols: number }) {
  const ref = useRef<HTMLCanvasElement>(null);
  const theme = useApp((s) => s.theme);
  const [legend, setLegend] = useState("");
  const { t0, t1 } = res.range;
  useEffect(() => {
    // a frame later: a theme just chosen has put its colours on the page by then
    const id = requestAnimationFrame(() => draw());
    return () => cancelAnimationFrame(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [res, rows, theme, t0, t1]);
  const draw = () => {
    const cv = ref.current;
    if (!cv) return;
    const dpr = window.devicePixelRatio || 1;
    const C = res.cols, rh = Math.max(1, Math.round(ROW_H * dpr)), H = rh * rows.length;
    cv.width = C; cv.height = H;
    const css = getComputedStyle(cv);
    const bg = parseRGB(css.getPropertyValue("--panel"), [255, 255, 255]), muted = parseRGB(css.getPropertyValue("--muted"), [128, 128, 128]);
    const ink = css.getPropertyValue("--ink").trim() || "#000";
    const ctx = cv.getContext("2d");
    if (!ctx) return;
    const img = ctx.createImageData(C, H);
    rows.forEach((x, r) => {
      const heat = x.heat ?? [];
      for (let c = 0; c < C; c++) {
        const [R, G, B] = heatRGB(heat[c], res.heatScale, bg, muted, VIRIDIS);
        for (let y = r * rh; y < (r + 1) * rh - (rh > 3 ? 1 : 0); y++) {
          const o = (y * C + c) * 4;
          img.data[o] = R; img.data[o + 1] = G; img.data[o + 2] = B; img.data[o + 3] = 255;
        }
      }
    });
    ctx.putImageData(img, 0, 0);
    const X = (tt: number) => ((tt - t0) / (t1 - t0 || 1)) * C;
    ctx.fillStyle = ink;
    // the parting: a tick on the row's top third - the heat under it stays readable (a needle's own column)
    rows.forEach((x, r) => { if (x.t !== undefined) ctx.fillRect(Math.round(X(x.t)) - Math.round(dpr), r * rh, Math.max(2, Math.round(2 * dpr)), Math.max(2, Math.round(rh / 3))); });
    if (res.range.event !== null && res.range.event !== undefined) {
      ctx.setLineDash([3 * dpr, 3 * dpr]); ctx.strokeStyle = ink; ctx.lineWidth = dpr;
      ctx.beginPath(); ctx.moveTo(X(res.range.event), 0); ctx.lineTo(X(res.range.event), H); ctx.stroke();
    }
    cv.dataset.drawn = "1";
    // the legend: the same colours, low to high on the log scale
    const stops = Array.from({ length: 17 }, (_, i) => {
      const lr = Math.log10(res.heatScale.lo) + (i / 16) * (Math.log10(res.heatScale.hi) - Math.log10(res.heatScale.lo));
      const [R, G, B] = heatRGB(10 ** lr, res.heatScale, bg, muted, VIRIDIS as Uint8ClampedArray) as RGB;
      return `rgb(${R},${G},${B}) ${(i / 16) * 100}%`;
    });
    setLegend(`linear-gradient(to right, ${stops.join(", ")})`);
  };
  const at = (e: React.MouseEvent<HTMLCanvasElement>) => {
    const b = e.currentTarget.getBoundingClientRect();
    return { tt: t0 + ((e.clientX - b.left) / b.width) * (t1 - t0), r: Math.floor((e.clientY - b.top) / ROW_H) };
  };
  const one = (heatPos(1, res.heatScale) ?? 0) * 100;
  const mid = (t0 + t1) / 2;
  return (
    <figure className="pv-heat" dir="ltr" aria-label={t("pvHeat")}>
      <figcaption className="eyebrow">{t("pvHeat")}</figcaption>
      <div className="pv-heatgrid">
        <div className="pv-heatnames">
          {rows.map((x) => <button key={x.name} className="linklike pv-hname" style={{ height: ROW_H }} title={t("pvRowHint")} onClick={() => onRow(x)}>{x.name}</button>)}
        </div>
        <canvas ref={ref} className="pv-canvas" data-cols={res.cols} data-rows={rows.length} data-names={rows.map((x) => x.name).join("|")}
          data-t0={t0} data-t1={t1} data-want={cols}
          style={{ height: ROW_H * rows.length, cursor: onEvent ? "crosshair" : "pointer" }}
          onClick={(e) => { const p = at(e); if (onEvent) onEvent(+p.tt.toPrecision(8)); else if (rows[p.r]) onRow(rows[p.r]); }} />
        <div />
        <div className="pv-axis num"><span>{fmtNum(t0, lang, 5)}</span><span>{fmtNum(mid, lang, 5)}</span><span>{fmtNum(t1, lang, 5)} s</span></div>
      </div>
      <div className="pv-legend">
        <span className="pv-lbar" style={{ background: legend }}><i className="pv-lone" style={{ insetInlineStart: `${one}%` }} /></span>
        <span className="pv-ltext hint">
          <span>{t("pvLegendLo", { lo: fmtNum(res.heatScale.lo, lang, 3) })}</span>
          <span>{t("pvLegendOne")}</span>
          <span>{t("pvLegendHi", { hi: fmtNum(res.heatScale.hi, lang, 3) })}</span>
        </span>
      </div>
      <p className="hint">{t("pvHeatHint")}</p>
    </figure>
  );
}

/** Already apart at the span's start, the same (folded), left out with the reason (folded), no data. */
function Rest({ t, lang, res }: { t: T; lang: Lang; res: DivergenceResult }) {
  const skip = res.skipped;
  return (
    <>
      {res.already.length > 0 && (
        <details className="pv-already" open>
          <summary>{t("pvAlready", { n: res.already.length })}</summary>
          <ul>{res.already.map((x) => <li key={x.name} data-name={x.name}><bdi dir="ltr">{x.name}</bdi> <span className="muted">· {t("pvAlreadyAt", { t: fmtNum(x.t ?? 0, lang, 4) })}</span></li>)}</ul>
        </details>
      )}
      {res.same.length > 0 && (
        <details className="pv-same">
          <summary>{t("pvSame", { n: res.same.length })}</summary>
          <p className="hint" dir="ltr">{res.same.map((x) => x.name).join(", ")}</p>
        </details>
      )}
      {skip.length > 0 && (
        <details className="pv-skipped">
          <summary>{t("pvLeftOut", { n: skip.length })}</summary>
          <ul>{skip.map((x) => <li key={x.name}><bdi dir="ltr">{x.name}</bdi> <span className="muted">· {wordOf(t, x.skip === "constantDiffers" ? "pvSkip_" : "wcSkip_", x.skip, DICT)}</span></li>)}</ul>
        </details>
      )}
      {res.nodata.length > 0 && <p className="hint pv-nodata">{t("pvNoData", { names: res.nodata.join(", ") })}</p>}
    </>
  );
}
