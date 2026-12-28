/* IV5: Where did the runs part - What changed's second mode (the first: around the cursors, WhatChanged.tsx). Two runs
   (or two files of one joined recording) lined up in time; which signals came apart first, and in what order - read
   from the recordings, not from the model's code. Earlier is a candidate, not a cause.
   The settings are one plain object in the UI state `parted` (parted.ts: DivergenceSettings, and the last answer's
   summary) - local: choosing A and B never changes the links or the groups (owner, 2026-12-17). The heat map asks the
   backend for one column per device pixel it is drawn with (every sample counted there, the max per column). */
import { joined, marked, plainOf } from "../i18n/drawn";
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { api, isAborted, latest, type DivergenceRequest, type DivergenceResult, type PartedAlign, type PartedEvent, type PartedRange, type PartedSignal, type RunInfo } from "../api";
import { activeTab, onTimeAxis, useApp } from "../store";
import { dictionaries, fmtInt, fmtNum, translate, useT, type Lang, type TKey } from "../i18n";
import { Icon } from "../icons";
import MomentInput from "./MomentInput";
import { record } from "../investigation";
import { analysisTargets, apart, targetName, targetShort, type Target } from "../recordings";
import { caseAnswered } from "../cases";
import { CaseNotice } from "./CaseList";
import { aboutTime, heatPos, heatRGB, inputsOf, keepShown, lineUpBack, lineUpBy, nextCols, PARTED_LONG_S, PARTED_SORTS, parseRGB, partedRequest, partedSeconds, partedShown,
  partedSnapshot, partedSummary, rankBlocks, RATIO_CAP, refusalKey, scopeNames, shiftHelps, snapshotView, targetOf, targetSamples, viewFilters, withView, wordOf, type DivergenceSettings,
  type PartedPeak, type PartedScope, type PartedSort, type PartedView, type RGB } from "../parted";
import { VIRIDIS } from "../colormap";
import { plotPartedLine, plotPartedRow, plotPartedTop } from "../compareRuns";
import { momentFull, secondsText } from "../moment";
import { fmtSec, lineSignals, relabel, shiftNumber, shortName, shortNames, shortNote, Story } from "../partedStory";

type Tags = { A: string; B: string };
import TargetSelect from "./TargetSelect";
import WcModes from "./WcModes";
import { usePlace } from "../shell/PanelFrame";
import { showPlotsBeside } from "./rail";

type T = ReturnType<typeof useT>;
const NO_VIEW: PartedView = {};          // the defaults - one object, so the shown list is not worked out at every render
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
  // P1 - P5: how the answer is looked at - the settings (the question) untouched, so nothing is asked again
  const view: PartedView = pc.view ?? NO_VIEW;
  const setView = (p: Partial<PartedView>) => {
    const cur = useApp.getState().parted;
    if (cur) useApp.setState({ parted: withView(cur, p) });
  };
  // a case opened again (no answer yet, no view of its own): the view its snapshot kept
  const caseOpen = useApp((st) => st.caseOpen);
  useEffect(() => {
    const cur = useApp.getState().parted;
    if (!cur || cur.view || cur.summary || !caseOpen) return;
    const v = snapshotView((useApp.getState().ws.cases ?? []).find((c) => c.id === caseOpen)?.snapshot);
    if (Object.keys(v).length) setView(v);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [caseOpen]);
  const place = usePlace();
  const targets = useMemo(() => analysisTargets(runs), [runs]);
  const A = targetOf(targets, s.a), B = targetOf(targets, s.b);
  const span = cursor.on && cursor.dual && cursor.t1 !== null && cursor.t2 !== null && cursor.t1 !== cursor.t2
    ? { a: Math.min(cursor.t1, cursor.t2), b: Math.max(cursor.t1, cursor.t2) } : null;
  // the span follows the cursors while it is the range - once they rest (IV perf: a drag asked at every move)
  useEffect(() => {
    if (!(s.range === "span" && span && (span.a !== s.t0 || span.b !== s.t1))) return;
    const id = window.setTimeout(() => set({ t0: span.a, t1: span.b }), 300);
    return () => window.clearTimeout(id);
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
  // IV perf: every signal of two long runs takes minutes the first time - said BEFORE it starts, the plots' signals
  // offered first (one click); comparing all of them is the user's choice for this pair (UI-only, not undone)
  const plotsAll = useMemo(() => [...new Set(ws.tabs.flatMap((tb) => tb.plots.filter(onTimeAxis).flatMap((p) => p.signals.map((x) => x.sig))))], [ws]);
  const plotsNames = A && B ? scopeNames(runs, A, B, plotsAll) : [];
  const pairKey = `${s.a.join(",")}|${s.b.join(",")}`;
  const [whole, setWhole] = useState("");
  const seconds = A && B && s.scope === "all" ? partedSeconds(runs, A, B, common.length) : 0;
  const hold = seconds >= PARTED_LONG_S && whole !== pairKey;

  // the heat map's columns: its drawn width in device pixels, asked again when it changes (debounced)
  const [cols, setCols] = useState(0);
  const colRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = colRef.current;
    if (!el) return;
    let timer = 0;
    const measure = () => setCols((c) => nextCols(c, el.clientWidth * (window.devicePixelRatio || 1)));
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

  const req = A && B ? (hold ? { why: "pvLong" as TKey } : partedRequest(s, names, cols || 1)) : { why: "pvWhyRuns" as TKey };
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
      keepShown(req as DivergenceRequest, r);
      const sum = partedSummary(r);
      const cur = useApp.getState().parted;
      if (cur) useApp.setState({ parted: { ...cur, summary: sum } });
      // IV6: the answer is a case (a new question makes one; the same one compares with its snapshot)
      const caseId = caseAnswered("divergence", s, partedSnapshot(sum, s, names, r, useApp.getState().parted?.view)) ?? undefined;
      // the journal, as What changed writes it (once per answer that says something new)
      const L = useApp.getState().lang;
      const text = translate(L, "jParted", { a: A ? targetShort(A) : "A", b: B ? targetShort(B) : "B", from: fmtSec(r.range.t0, L, 6), to: fmtSec(r.range.t1, L, 6),
        list: sum.ranked.slice(0, 4).map((x) => `${x.name} (${momentFull(x.t, L, 4)})`).join(", ") || "–" });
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
  useEffect(() => () => { useApp.setState({ changeMarks: null }); keepShown(null); }, []);

  const close = () => useApp.setState({ parted: null, changeMarks: null });
  const ref = s.reference ?? "A";
  // the owner's decision (finding 21): the account names the runs by the recordings' own letters, never by role
  const tags: Tags = { A: A?.tag || "A", B: B?.tag || "B" };
  // IV9: an account line and its tick on the heat map light up together; a table row's heat-map row is outlined
  const [hot, setHot] = useState<number | null>(null);
  const [sel, setSel] = useState<string | null>(null);
  const why = "why" in req && !hold ? t(req.why) : "";
  const about = aboutTime(seconds);
  const errKey = err ? refusalKey(err) : null;
  const ranked = res?.ranked ?? [];
  // the headline reads the whole answer in time order; the heat map and the table read the view's ONE list
  const order = rankBlocks(ranked).flatMap((b) => b.rows);
  const n = ranked.length;
  const shown = useMemo(() => (res ? partedShown(res, view) : null), [res, view]);
  const onRow = (x: PartedSignal) => { if (res) void plotPartedRow(x, res).catch((e) => useApp.getState().toast({ kind: "error", text: String((e as Error).message) })); };
  const range = (r: PartedRange) => {
    const ev = r === "event" && s.event === undefined && cursor.on && cursor.t1 !== null ? { event: cursor.t1 } : {};
    set({ range: r, ...(r === "span" && span ? { t0: span.a, t1: span.b } : {}), ...ev });
  };

  // IV10: the shift found, said once (where to look first when it explains every parting, else the account's line)
  // with its one action
  const ts = res?.timeShift;
  const allShift = ts?.explains === "all";
  const lineUp = shiftHelps(ts) ? (
    <button className="btn outline sm pv-lineup" title={t("pvLineUpByHint")} onClick={() => set(lineUpBy(s, ts))}>
      {t("pvLineUpBy", { s: marked`\u2066${shiftNumber(ts.later, 0)}\u2069` })}</button>) : null;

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
          {/* IV9: Swap keeps the same RUN the reference - its letter turns with it */}
          <button className="btn outline sm pv-swap" title={t("pvSwap")} aria-label={t("pvSwap")}
            onClick={() => set({ a: s.b, b: s.a, reference: ref === "A" ? "B" : "A" })}>⇄</button>
          <label className="pv-field"><span>{t("pvB")}</span>
            <TargetSelect className="pv-b" targets={A ? targets.filter((x) => apart(x, A)) : targets} value={B?.id ?? ""} label={t("pvB")}
              onChange={(id) => { const x = targets.find((y) => y.id === id); if (x) set({ b: x.runIds }); }} /></label>
          <label className="pv-field" title={t("pvRefHint")}><span>{t("pvReference")}</span>
            <select className="pv-ref" value={ref} onChange={(e) => set({ reference: e.target.value as "A" | "B" })}>
              {/* named as Run A / Run B name them (the recording's own tag): after Swap one file keeps one letter */}
              <option value="A">{A ? targetName(A) : "A"}</option>
              <option value="B">{B ? targetName(B) : "B"}</option>
            </select></label>
        </div>
        <div className="pv-line">
          <label className="pv-field"><span>{t("pvLineUp")}</span>
            <select className="pv-align" value={s.align} onChange={(e) => set({ align: e.target.value as PartedAlign })}>
              <option value="start">{t("mrwAlignStart")}</option>
              {(aligned || s.align === "aligned") && <option value="aligned">{t("mrwAlignAligned")}</option>}
              {(states.length > 0 || s.align === "state") && <option value="state">{t("mrwAlignState")}</option>}
              <option value="auto">{t("pvAlignAuto")}</option>
              {s.align === "shift" && <option value="shift">{t("pvAlignShift")}</option>}
            </select></label>
          {s.align === "shift" && (
            // the field says it as the sentence does ("B later than A by 0.37"); shiftBy keeps its meaning (A's time =
            // B's time + shiftBy): the sign turned here, both ways
            <label className="pv-field"><span>{t("pvLaterBy")}</span>
              <input className="pv-shiftby" type="number" step="any" dir="ltr" value={s.shiftBy === undefined ? "" : -s.shiftBy}
                onChange={(e) => set({ shiftBy: e.target.value === "" ? undefined : -Number(e.target.value) })} /></label>
          )}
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
                <MomentInput className="pv-event-at" label={t("pvEvent")} placeholder="" value={s.event ?? null} onCommit={(v) => set({ event: v ?? undefined })} /></label>
              <button className="btn outline sm pv-event-cursor" disabled={!cursor.on || cursor.t1 === null}
                onClick={() => { if (cursor.t1 !== null) set({ event: cursor.t1 }); }}>{t("pvEventCursor")}</button>
              <span className="hint">{t(res && !why ? "pvEventHint" : "pvEventHintNoMap")}</span>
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
          {res && !why && <span className="pv-count" data-n={n}>{t(n === 0 ? "pvCountNone" : n === 1 ? "pvCountOne" : "pvCount", { n })}</span>}
        </div>
      </div>

      {why && <p className="hint pv-why">{why}</p>}
      {hold && A && B && (
        <div className="pv-long" role="note">
          <p className="hint">{t("pvLong", { n: common.length, samples: fmtInt(Math.max(targetSamples(runs, A), targetSamples(runs, B)), lang),
            time: t(about.unit === "s" ? "pvLongS" : "pvLongMin", { n: about.n }) })}</p>
          <div className="pv-long-acts">
            <button className="btn sm pv-long-plots" disabled={!plotsNames.length} title={plotsNames.length ? undefined : t("pvLongNoPlots")}
              onClick={() => set({ scope: "plots" })}>{t("pvLongPlots", { n: plotsNames.length })}</button>
            <button className="btn outline sm pv-long-all" onClick={() => setWhole(pairKey)}>{t("pvLongAll", { n: common.length })}</button>
          </div>
        </div>
      )}
      {busy && <div className="pv-busy" role="status"><span className="pv-bar" /><span className="hint">{t("pvBusy")}</span></div>}
      {err && <p className="hint err pv-err">{errKey ? t(errKey) : err}</p>}

      {res && !why && !err && !hold && (
        <div className={`pv-answer${busy ? " stale" : ""}`}>
          <p className="hint pv-header">
            {t("pvHeader", { a: marked`\u2068${A ? targetName(A) : "A"}\u2069`, b: marked`\u2068${B ? targetName(B) : "B"}\u2069`,
              from: fmtSec(res.range.t0, lang, 6), to: fmtSec(res.range.t1, lang, 6) })}
            {/* A's time = B's time + shift: A moved by -shift (the CLI's and the report's number); two epoch clocks a day
                apart are ~1e5 s apart - never an exponent */}
            {Math.abs(res.shift) > 1e-12 ? t("pvShifted", { s: secondsText(-res.shift, lang, 6) }) : ""}</p>
          {/* IV9, the order for a reader who wants the answer in ten seconds: where to look first (the headline), what
              was changed (the inputs - usually a line), then what happened, in order */}
          {/* finding 22: two recordings that share few names - probably not runs of one system; said first, still analysed */}
          {res.fewShared && <p className="card warn pv-few" data-common={res.fewShared.common}>{t(res.fewShared.common === 1 ? "pvFewSharedOne" : "pvFewShared",
            { n: res.fewShared.common, a: res.fewShared.a, b: res.fewShared.b, ta: tags.A, tb: tags.B })}</p>}
          <LookFirst t={t} lang={lang} res={res} order={order} ref_={ref} tags={tags} action={allShift ? lineUp : null} />
          <Inputs t={t} lang={lang} res={res} ref_={ref} tags={tags} settings={s} set={set} action={allShift ? null : lineUp} />
          {(res.story?.length ?? 0) > 0 && <StoryBlock t={t} lang={lang} res={res} ref_={ref} tags={tags} hot={hot} setHot={setHot}
            onLine={(e) => plotPartedLine(lineSignals(e), e.t, res, (e as { pairs?: string[][] }).pairs)} />}
        </div>
      )}
      {/* always there: its width is the heat map's columns */}
      <div className="pv-heatwrap" dir="ltr">
        <div className="pv-heatnames" />
        <div className="pv-heatcol" ref={colRef} />
      </div>
      {res && !why && !err && !hold && (
        <div className={`pv-answer${busy ? " stale" : ""}${allShift && n > 0 ? " pv-before" : ""}`}>
          {allShift && n > 0 && res.timeShift && <p className="hint pv-asrecorded">
            {t("pvAsRecorded", { s: marked`\u2066${shiftNumber(res.timeShift.later, res.timeShift.uncertainty)}\u2069` })}</p>}
          {(n > 0 || viewFilters(view)) && <ViewBar t={t} lang={lang} res={res} view={view} setView={setView} shown={shown?.rows.length ?? 0} />}
          {n > 0 && shown && !shown.rows.length && <p className="hint pv-none-shown">{t("pvNoneShown")}</p>}
          {shown && shown.rows.length > 0 && <Heat t={t} lang={lang} res={res} rows={shown.rows} onRow={onRow} cols={cols} sel={sel} hot={hot} setHot={setHot}
            onEvent={s.range === "event" ? (at) => set({ event: at }) : null} />}
          {shown && shown.rows.length > 0 && <Ranking t={t} lang={lang} blocks={shown.blocks} sort={view.sort ?? "when"} setSort={(x) => setView({ sort: x })}
            res={res} runs={runs} A={A} B={B} tags={tags} onRow={onRow} sel={sel} setSel={setSel} />}
          {shown && shown.rows.length > 0 && (
            <div className="occ-actions">
              <button className="btn primary sm pv-plot-top" onClick={() => plotPartedTop(shown.rows.slice(0, TOP_N), res)}>
                {t("pvPlotTop", { n: Math.min(TOP_N, shown.rows.length) })}</button>
            </div>
          )}
          {shown && <Rest t={t} lang={lang} shown={shown} />}
        </div>
      )}
    </section>
  );
}

/** The headline: which signal parted first - the backend's one answer, in its own sentence (the report and the command
 *  line print the same) - or one shift in time that explains every parting; then the first thing the other run did that
 *  the reference never did. */
function LookFirst({ t, lang, res, order, ref_, tags, action }: { t: T; lang: Lang; res: DivergenceResult; order: PartedSignal[]; ref_: "A" | "B";
  tags: Tags; action: ReactNode }) {
  const beside = new Story(t, lang, ref_, [res.range.t0, res.range.t1]).beside(res.lookFirst, res.range.t0, res.range.t1).map((x) => relabel(x, tags));
  const lines = res.answer.kind === "shift" ? beside : [res.answer.text[lang], ...beside];
  const same = !order.length && !(res.story?.length);
  // differences of single samples (notes below, folded): said under the headline, quietly
  const shorts = [...order, ...(res.already ?? []), ...res.same].filter((x) => x.short).length;
  return (
    <div className={`card wc-verdict pv-look${order.length ? " warn" : ""}`} data-same={same ? "1" : "0"} data-kind={res.answer.kind}>
      <p className="eyebrow pv-look-title">{t("stLookTitle")}</p>
      {lines.map((x, i) => <p key={i} className={i === 0 ? "card-title wc-sum pv-sum pv-look-line" : "pv-look-line"}>{x}{i === 0 && action ? <>{" "}{action}</> : null}</p>)}
      {same && shorts > 0 && <p className="hint pv-short-head">{t(shorts === 1 ? "stShortHeadOne" : "stShortHead", { n: shorts })}</p>}
    </div>
  );
}

/** IV9: *What happened, in order* - the brief account (each line: its time, its sentence), every line on demand; a
 *  click on a line puts cursor 1 there and plots its signals of A and B (one Undo). A singular line keeps the partings
 *  it explains folded under it. */
function StoryBlock({ t, lang, res, ref_, tags, hot, setHot, onLine }: { t: T; lang: Lang; res: DivergenceResult; ref_: "A" | "B"; tags: Tags;
  hot: number | null; setHot: (i: number | null) => void; onLine: (e: PartedEvent) => void }) {
  const [all, setAll] = useState(false);
  const story = res.story ?? [];
  const brief = story.filter((e) => e.brief);
  const shown = all || !brief.length ? story : brief;
  const st = new Story(t, lang, ref_, [res.range.t0, res.range.t1]);
  return (
    <div className="pv-story" data-lines={shown.length} data-all={all ? "1" : "0"}>
      <h4 className="eyebrow">{t("stHappened")}</h4>
      <p className="hint pv-story-hint">{t("stHappenedHint", { ref: tags[ref_] })}</p>
      {res.timeShift?.explains === "all" && <p className="hint pv-shift-note">{t("pvShiftAllNote")}</p>}
      <ol className="pv-story-list">
        {shown.map((e) => {
          const i = story.indexOf(e);
          const arts = e.kind === "singular" ? st.artefacts(e).map((x) => relabel(x, tags)) : [];
          return (
            <li key={i} className={`pv-line-ev${hot === i ? " hot" : ""}${e.brief ? "" : " full"}`} data-kind={e.kind} data-t={e.t}
              onMouseEnter={() => setHot(i)} onMouseLeave={() => setHot(null)}>
              <button className="linklike pv-ev" title={t("stLineHint")} onClick={() => onLine(e)}>
                <span className="pv-ev-t num">{plainOf(st.at(e, res.range.t0, res.range.t1))}</span>
                <span className="pv-ev-text">{relabel(st.line(e), tags)}</span>
              </button>
              {arts.length > 0 && <details className="pv-arts"><summary>{t("stArtsSummary", { n: arts.length })}</summary><ul>{arts.map((x, k) => <li key={k}>{x}</li>)}</ul></details>}
            </li>
          );
        })}
      </ol>
      {(res.storyLeft ?? 0) > 0 && <p className="hint pv-left">{t("stLeft", { n: res.storyLeft! })}</p>}
      {brief.length > 0 && brief.length < story.length && (
        <button className="linklike pv-all" aria-expanded={all} onClick={() => setAll(!all)}>
          {all ? t("stShowBrief", { n: brief.length }) : t("stShowAll", { n: story.length })}</button>
      )}
    </div>
  );
}

/** What differs between the runs before any signal is looked at, above the ranking: IV10's shift in time (said, with
 *  *Line up by ...* - never applied by itself), the constants that differ, then the signals only one run has. */
function Inputs({ t, lang, res, ref_, tags, settings, set, action }: { t: T; lang: Lang; res: DivergenceResult; ref_: "A" | "B"; tags: Tags;
  settings: DivergenceSettings; set: (p: Partial<DivergenceSettings>) => void; action: ReactNode }) {
  const [open, setOpen] = useState(false);
  const inputs = inputsOf(res);
  const val = (v: unknown) => (typeof v === "number" ? fmtNum(v, lang, 6) : v === null || v === undefined ? "–" : String(v));
  const ts = res.timeShift;
  const paired = res.pairedAs ?? [], units = res.unitsDiffer ?? [], stamps = res.stampsDiffer ?? [];
  const stamp = (v: unknown) => (Number.isInteger(v) ? String(v) : val(v));       // a week, a day: 2290, never 2,290
  return (
    <div className="pv-inputs">
      <h4 className="eyebrow">{t("pvInputs")}</h4>
      {ts && (
        // IV10: the fact as a row, like the constants - said in full once: where to look first, or the account's line
        <p className="pv-shift" data-explains={ts.explains}>
          {relabel(new Story(t, lang, ref_).shiftRow({ t: res.range.t0, kind: "shift", ...ts }), tags)}
          {action && <>{" "}{action}</>}
        </p>
      )}
      {settings.align === "shift" && settings.alignBefore && (
        <p className="hint pv-shift-back"><button className="linklike pv-lineup-back" onClick={() => set(lineUpBack(settings))}>
          {t("pvLineUpBack")}</button></p>
      )}
      {inputs.length ? (
        <table className="data pv-const">
          <thead><tr><th>{t("pvColConst")}</th><th>{tags.A}</th><th>{tags.B}</th></tr></thead>
          <tbody>{inputs.map((x) => (
            <tr key={x.name} data-name={x.name}><td><bdi dir="ltr" title={x.name}>{shortName(x.name)}</bdi></td><td className="num">{val(x.a)}</td><td className="num">{val(x.b)}</td></tr>))}</tbody>
        </table>
      ) : <p className="hint">{t("pvInputsNone")}</p>}
      {/* M2: a date or a GPS week differs as any two recordings' do - said, not an input (the CLI's line) */}
      {stamps.length > 0 && <p className="hint pv-stamps">{t("pvStamps", { list: joined(stamps.map((x) => marked`\u2068${x.name}\u2069 ${ltr(`${stamp(x.a)} / ${stamp(x.b)}`)}`), ", ") })}</p>}
      {/* the names not matched one to one - only one run's, paired apart from a unit in the name (U3), units that differ */}
      {(res.onlyA.length > 0 || res.onlyB.length > 0 || paired.length > 0 || units.length > 0) && (
        <p className="hint pv-only">{[res.onlyA.length || res.onlyB.length ? relabel(t("pvOnly", { a: res.onlyA.length, b: res.onlyB.length }), tags) : "",
          paired.length ? t("pvPairedN", { n: paired.length }) : "", units.length ? t("pvUnitsN", { n: units.length }) : ""].filter(Boolean).join(" · ")}{" "}
          <button className="linklike pv-only-toggle" aria-expanded={open} onClick={() => setOpen(!open)}>{t(open ? "pvOnlyHide" : "pvOnlyShow")}</button></p>
      )}
      {open && <ul className="pv-only-list">
        {res.onlyA.length > 0 && <li><b>{relabel(t("pvOnlyA"), tags)}:</b> <bdi dir="ltr">{res.onlyA.join(", ")}</bdi></li>}
        {res.onlyB.length > 0 && <li><b>{relabel(t("pvOnlyB"), tags)}:</b> <bdi dir="ltr">{res.onlyB.join(", ")}</bdi></li>}
        {paired.length > 0 && <li className="pv-paired"><b>{t("pvPairedList")}:</b> <bdi dir="ltr">{paired.map((x) => `${x.a} = ${x.b}`).join(", ")}</bdi></li>}
        {units.length > 0 && <li className="pv-units"><b>{t("pvUnitsList")}:</b> <bdi dir="ltr">{units.map((x) => `${x.a} / ${x.b}`).join(", ")}</bdi></li>}
      </ul>}
    </div>
  );
}

const DICT = dictionaries.en as Record<string, string>;
/** a number inside a sentence of either language: isolated left to right (U+2066 ... U+2069) */
const ltr = (v: string) => marked`\u2066${v}\u2069`;

/** A tie's window: from its earliest row's earliest possible time to its latest row's latest (each row's own uncertainty,
 *  within the range looked at) - never narrower than a row it holds. */
function tieWindow(rows: PartedSignal[], t0: number, t1: number, range: { t0: number; t1: number }, num: (v: number) => string) {
  const lo = Math.min(t0, ...rows.map((x) => (x.t ?? t0) - (x.tUncertainty ?? 0)));
  const hi = Math.max(t1, ...rows.map((x) => (x.t ?? t1) + (x.tUncertainty ?? 0)));
  return { a: num(Math.max(range.t0, lo)), b: num(Math.min(range.t1, hi)) };
}

/** WCH-1: the time axis the bars of the ranking share: from the first window to the last, of those that are placed (a signal known only
 *  to a wide window reaches past its ends); null when there is nothing to lay out. */
function whenLane(res: DivergenceResult): { a: number; b: number } | null {
  const xs = res.ranked.filter((x) => x.t !== undefined), placed = xs.filter((x) => !x.vague);
  const win = (placed.length ? placed : xs).flatMap((x) => [x.t! - (x.tUncertainty ?? 0), x.t! + (x.tUncertainty ?? 0)]);
  if (!win.length || xs.length < 2) return null;
  const a = Math.max(res.range.t0, Math.min(...win)), b = Math.min(res.range.t1, Math.max(...win)), pad = Math.max((b - a) * 0.06, 1e-3);
  return { a: a - pad, b: b + pad };
}

/** When a signal parted, drawn: the window it is known to, as a bar on the axis they all share. Bars that overlap: their order cannot be told. */
function WhenBar({ lane, x }: { lane: { a: number; b: number } | null; x: PartedSignal }) {
  if (!lane || x.t === undefined) return null;
  const u = x.tUncertainty ?? 0, at = (v: number) => Math.max(0, Math.min(100, (100 * (v - lane.a)) / (lane.b - lane.a)));
  const l = at(x.t - u), r = at(x.t + u);
  return (
    <span className={`pv-lane${x.vague ? " vague" : ""}`} aria-hidden="true" data-from={l.toFixed(1)} data-to={r.toFixed(1)}>
      <i className="pv-win" style={{ left: `${l}%`, width: `max(3px, ${r - l}%)` }} />
    </span>
  );
}

/** The ranking: earliest first, ties as one block; a row in one click (A, B and A − B on the plots). */
function Ranking({ t, lang, blocks, sort, setSort, res, runs, A, B, tags, onRow, sel, setSel }: { t: T; lang: Lang; blocks: ReturnType<typeof rankBlocks>;
  sort: PartedSort; setSort: (x: PartedSort) => void; res: DivergenceResult;
  runs: RunInfo[]; A: Target | null; B: Target | null; tags: Tags; onRow: (x: PartedSignal) => void; sel: string | null; setSel: (n: string | null) => void }) {
  let k = 0;
  const st = new Story(t, lang, "A");
  const lane = whenLane(res);
  const num = (v: number, d = 4) => fmtNum(v, lang, d);
  // a name of 200 characters: its middle left out, the whole in the row's tooltip; two different names never alike
  const all = blocks.flatMap((bl) => bl.rows.map((x) => x.name));
  const shown = Object.fromEntries(shortNames(all).map((n, i) => [all[i], n])) as Record<string, string>;
  const colA = runs.find((r) => r.id === A?.id)?.color || A?.color || "var(--focus)";
  const colB = runs.find((r) => r.id === B?.id)?.color || B?.color || "var(--amber)";
  return (
    <div className="pv-rank">
      {/* the heading says which order is shown */}
      <h4 className="eyebrow pv-rank-title" data-sort={sort}>{t(sort === "when" ? "pvRanking" : `pvRankingBy_${sort}` as TKey)}</h4>
      <table className="data pv-table" data-sort={sort}>
        <thead><tr><th>#</th><th>{t("pvColSignal")}</th>
          <th aria-sort={sort === "when" ? "ascending" : undefined}><button className="linklike pv-sorth pv-sort-when" title={t("pvColWhenHint")}
            onClick={() => setSort("when")}>{t("pvColWhen")}</button></th>
          {/* P3: a click orders by it; again: back to when it parted */}
          <th aria-sort={sort === "peak" ? "descending" : undefined}><button className="linklike pv-sorth pv-sort-peak" title={t("pvColTimesHint")}
            onClick={() => setSort(sort === "peak" ? "when" : "peak")}>{t("pvColTimes")}{sort === "peak" ? " ↓" : ""}</button></th>
          <th>{relabel(t("pvColSize"), tags)}</th><th>{t("pvColWhy")}</th><th>{t("pvColFollows")}</th></tr></thead>
        {blocks.map((bl, bi) => (
          <tbody key={bi} className={bl.rows.length > 1 ? "pv-tieblock" : undefined}>
            {/* the tie's window holds its rows' own windows (it read "3 – 3.66" above a row "between 2.92 and 4.4") */}
            {bl.rows.length > 1 && <tr className="pv-tie"><td colSpan={7}>{t("pvTie", tieWindow(bl.rows, bl.t0, bl.t1, res.range, (v) => fmtSec(v, lang)))}</td></tr>}
            {bl.rows.map((x) => {
              k++;
              const u = x.tUncertainty ?? 0;
              const end = x.atEnd, ev = x.atEvent, pk = x.peak as PartedPeak | undefined;
              return (
                // a click on the row outlines its heat-map row; on the name: A, B and A − B on the plots
                <tr key={x.name} className={`pv-row${sel === x.name ? " sel" : ""}`} data-name={x.name} data-t={x.t}
                  onClick={() => setSel(sel === x.name ? null : x.name)}>
                  <td className="num">{k}</td>
                  <td className="pv-sig">
                    {x.pseudo ? <span className="pv-name pv-pseudo" dir="ltr" title={x.name}>{shown[x.name] ?? x.name}</span>
                      : <button className="linklike pv-name" dir="ltr" title={`${x.name}\n${t("pvRowHint")}`} onClick={(e) => { e.stopPropagation(); onRow(x); }}>{shown[x.name] ?? x.name}</button>}
                    <PairSpark x={x} res={res} a={colA} b={colB} />
                    {(x.pseudo || x.artefact || x.afterCascade || x.drift || x.copy || x.fromStart || x.short) && <span className="hint pv-note">{[x.pseudo ? t("pvNotePseudo") : "",
                      x.artefact ? t("pvNoteArtefact") : "", x.afterCascade ? t("pvNoteCascade") : "",
                      x.drift ? t("pvNoteDrift") : "", x.copy ? t("pvNoteCopy") : "", x.fromStart ? t("pvNoteFromStart") : "", shortNote(t, lang, x)].filter(Boolean).join("; ")}</span>}
                  </td>
                  {/* IV9: an uncertain time as the range it lies in */}
                  <td className="num pv-when">{u > 0 ? plainOf(st.when(x.t ?? 0, u, res.range.t0, res.range.t1)) : <bdi dir="ltr">{fmtSec(x.t ?? 0, lang)}</bdi>}
                    {x.vague && <span className="hint pv-vague">{t("pvVague")}</span>}
                    <WhenBar lane={lane} x={x} /></td>
                  <td className="num pv-times" data-ratio={pk?.ratio ?? ""} title={pk ? [pk.t !== undefined ? t("pvPeakAt", { t: fmtSec(pk.t, lang) }) : "",
                    typeof pk.threshold === "number" ? t("pvPeakThreshold", { v: num(pk.threshold, 3) }) : ""].filter(Boolean).join("\n") : undefined}>
                    {pk && Number.isFinite(pk.ratio) ? <bdi dir="ltr">{t("pvTimesShort", { x: num(Math.min(pk.ratio, RATIO_CAP), 2) })}</bdi> : "–"}</td>
                  <td className="pv-size">
                    <span className={x.up ? "up" : "down"}>{x.up ? "↑" : "↓"} {relabel(t(x.up ? "pvUp" : "pvDown"), tags)}</span>
                    {end && <span className="muted"> · {t("pvAtEnd", { d: ltr(num(end.d, 3)) })} ({t("pvTimes", { x: ltr(num(Math.min(end.ratio, RATIO_CAP), 2)) })})</span>}
                    {ev && <span className="muted"> · {t("pvAtEvent", { d: ltr(num(ev.d, 3)) })}</span>}
                  </td>
                  <td className="pv-from">{wordOf(t, "pvFrom_", x.thresholdFrom, DICT)}{x.by ? <span className="muted"> · {wordOf(t, "pvBy_", x.by, DICT)}</span> : null}
                    {typeof x.thresholdAt === "number" && <span className="muted pv-thr"> · {t("pvThresholdAt", { v: ltr(num(x.thresholdAt, 3)) })}</span>}</td>
                  <td className="pv-follows">{x.follows ? (x.follows.lag === null
                    ? t("pvFollowsOrder", { name: marked`\u2068${shortName(x.follows.name)}\u2069` })
                    : t("pvFollows", { name: marked`\u2068${shortName(x.follows.name)}\u2069`, lag: num(x.follows.lag, 2) })) : ""}</td>
                </tr>
              );
            })}
          </tbody>
        ))}
      </table>
    </div>
  );
}

/** P1 - P4: how the answer is looked at - a search over the full names (a moment after the last key; Esc clears), the
 *  order, the quick filters; how many of how many are shown. UI only: nothing here asks the server again. */
function ViewBar({ t, lang, res, view, setView, shown }: { t: T; lang: Lang; res: DivergenceResult; view: PartedView;
  setView: (p: Partial<PartedView>) => void; shown: number }) {
  const [q, setQ] = useState(view.q ?? "");
  // the search typed elsewhere (a case opened again): the box follows it
  useEffect(() => { setQ((cur) => (cur.trim() === (view.q ?? "").trim() ? cur : view.q ?? "")); }, [view.q]);
  useEffect(() => {
    if (q === (view.q ?? "")) return;
    const id = window.setTimeout(() => setView({ q }), 150);
    return () => window.clearTimeout(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [q]);
  const clear = () => { setQ(""); setView({ q: "" }); };
  const words = (key: "by" | "regime") => [...new Set(res.ranked.map((x) => x[key]).filter((w): w is string => !!w))].sort();
  const bys = words("by"), regimes = words("regime");
  const notes = res.ranked.some((x) => x.pseudo || x.artefact || x.afterCascade || x.copy);
  return (
    <div className="pv-view" role="search">
      <span className="pv-search-wrap">
        <input className="pv-search" type="search" dir="auto" value={q} placeholder={t("pvSearch")} aria-label={t("pvSearch")} title={t("pvSearchHint")}
          onChange={(e) => setQ(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Escape" && q) { e.preventDefault(); e.stopPropagation(); clear(); } }} />
        {q && <button className="iconbtn pv-search-clear" aria-label={t("pvSearchClear")} title={t("pvSearchClear")} onClick={clear}><Icon.X /></button>}
      </span>
      {viewFilters(view) && <span className="pv-shown" data-n={shown} data-m={res.ranked.length}>
        {t("pvShownOf", { n: fmtInt(shown, lang), m: fmtInt(res.ranked.length, lang) })}</span>}
      <label className="pv-field pv-inline"><span>{t("pvSortBy")}</span>
        <select className="pv-sort" value={view.sort ?? "when"} onChange={(e) => setView({ sort: e.target.value as PartedSort })}>
          {PARTED_SORTS.map((x) => <option key={x} value={x}>{t(`pvSort_${x}` as TKey)}</option>)}
        </select></label>
      <label className="pv-check"><input type="checkbox" className="pv-endapart" checked={!!view.endApart}
        onChange={(e) => setView({ endApart: e.target.checked })} />{t("pvEndApart")}</label>
      {(notes || view.noNotes) && <label className="pv-check" title={t("pvNoNotesHint")}><input type="checkbox" className="pv-nonotes" checked={!!view.noNotes}
        onChange={(e) => setView({ noNotes: e.target.checked })} />{t("pvNoNotes")}</label>}
      {(bys.length > 1 || view.by) && <label className="pv-field pv-inline"><span>{t("pvByLabel")}</span>
        <select className="pv-by" value={view.by ?? ""} onChange={(e) => setView({ by: e.target.value || undefined })}>
          <option value="">{t("pvByAny")}</option>
          {[...new Set([...bys, ...(view.by ? [view.by] : [])])].map((x) => <option key={x} value={x}>{wordOf(t, "pvBy_", x, DICT)}</option>)}
        </select></label>}
      {(regimes.length > 1 || view.regime) && <label className="pv-field pv-inline"><span>{t("pvRegimeLabel")}</span>
        <select className="pv-regime" value={view.regime ?? ""} onChange={(e) => setView({ regime: e.target.value || undefined })}>
          <option value="">{t("pvRegimeAny")}</option>
          {[...new Set([...regimes, ...(view.regime ? [view.regime] : [])])].map((x) => <option key={x} value={x}>{wordOf(t, "pvRegime_", x, DICT)}</option>)}
        </select></label>}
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
function Heat({ t, lang, res, rows, onRow, onEvent, cols, sel, hot, setHot }: { t: T; lang: Lang; res: DivergenceResult; rows: PartedSignal[];
  onRow: (x: PartedSignal) => void; onEvent: ((at: number) => void) | null; cols: number; sel: string | null;
  hot: number | null; setHot: (i: number | null) => void }) {
  const ref = useRef<HTMLCanvasElement>(null);
  // the names' column is 130 px: about 22 characters - its middle left out, never two rows alike (the whole: tooltip)
  const labels = shortNames(rows.map((x) => x.name), 22);
  const [cell, setCell] = useState<{ x: number; y: number; text: string } | null>(null);
  const theme = useApp((s) => s.theme);
  const [legend, setLegend] = useState("");
  const { t0, t1 } = res.range;
  useEffect(() => {
    // a frame later: a theme just chosen has put its colours on the page by then
    const id = requestAnimationFrame(() => draw());
    return () => cancelAnimationFrame(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [res, rows, theme, t0, t1, sel]);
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
    // its uncertainty: a whisker through the tick, over the range the parting lies in
    rows.forEach((x, r) => {
      const u = x.tUncertainty ?? 0;
      if (x.t === undefined || !(u > 0)) return;
      const y = r * rh + Math.max(1, Math.round(rh / 6)), a = Math.round(X(Math.max(t0, x.t - u))), b = Math.round(X(Math.min(t1, x.t + u)));
      ctx.fillRect(a, y, Math.max(1, b - a), Math.max(1, Math.round(dpr)));
      ctx.fillRect(a, r * rh, Math.max(1, Math.round(dpr)), Math.max(2, Math.round(rh / 3)));
      ctx.fillRect(b - Math.max(1, Math.round(dpr)), r * rh, Math.max(1, Math.round(dpr)), Math.max(2, Math.round(rh / 3)));
    });
    // the table row clicked: its heat-map row outlined
    const si = rows.findIndex((x) => x.name === sel);
    if (si >= 0) { ctx.strokeStyle = ink; ctx.lineWidth = Math.max(1, Math.round(dpr)); ctx.setLineDash([]); ctx.strokeRect(0.5, si * rh + 0.5, C - 1, rh - 1); }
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
          {rows.map((x, i) => <button key={x.name} className="linklike pv-hname" style={{ height: ROW_H }} title={`${x.name}\n${t("pvRowHint")}`} onClick={() => onRow(x)}>{labels[i]}</button>)}
        </div>
        <canvas ref={ref} className="pv-canvas" data-cols={res.cols} data-rows={rows.length} data-names={rows.map((x) => x.name).join("|")}
          data-t0={t0} data-t1={t1} data-want={cols}
          style={{ height: ROW_H * rows.length, cursor: onEvent ? "crosshair" : "pointer" }}
          onMouseMove={(e) => {
            // the cell under the pointer: its time and ratio (the column's largest, every sample counted)
            const b = e.currentTarget.getBoundingClientRect(), x = rows[Math.floor((e.clientY - b.top) / ROW_H)];
            const c = Math.min(res.cols - 1, Math.max(0, Math.floor(((e.clientX - b.left) / b.width) * res.cols)));
            if (!x) { setCell(null); return; }
            const v = x.heat?.[c], tt = fmtSec(t0 + ((c + 0.5) / res.cols) * (t1 - t0), lang, 5);
            setCell({ x: e.clientX - b.left, y: e.clientY - b.top, text: v === null || v === undefined ? t("pvCellNone", { name: x.name, t: tt })
              : t("pvCell", { name: x.name, t: tt, x: fmtNum(v, lang, 3) }) });
          }}
          onMouseLeave={() => setCell(null)}
          onClick={(e) => { const p = at(e); if (onEvent) onEvent(+p.tt.toPrecision(8)); else if (rows[p.r]) onRow(rows[p.r]); }} />
        {cell && <span className="pv-cell" style={{ left: `calc(130px + 6px + ${cell.x}px)`, top: cell.y + 14 }}>{cell.text}</span>}
        <div />
        {/* IV9: each brief line of the account as a tick on the time axis - hovering either lights the other */}
        <div className="pv-evaxis">
          {(res.story ?? []).map((e, i) => (e.brief && e.t >= t0 && e.t <= t1 ? (
            <i key={i} className={`pv-evtick${hot === i ? " hot" : ""}`} data-i={i} style={{ left: `${((e.t - t0) / (t1 - t0 || 1)) * 100}%` }}
              onMouseEnter={() => setHot(i)} onMouseLeave={() => setHot(null)} />) : null))}
        </div>
        <div />
        <div className="pv-axis num" dir="ltr"><span>{fmtSec(t0, lang, 5)}</span><span>{fmtSec(mid, lang, 5)}</span><span>{momentFull(t1, lang, 5)}</span></div>
      </div>
      <div className="pv-legend" dir="ltr">
        <span className="pv-lbar" style={{ background: legend }}><i className="pv-lone" style={{ left: `${one}%` }} /></span>
        <span className="pv-ltext hint">
          <span dir="auto">{t("pvLegendLo", { lo: fmtNum(res.heatScale.lo, lang, 3) })}</span>
          <span dir="auto">{t("pvLegendOne")}</span>
          <span dir="auto">{t("pvLegendHi", { hi: fmtNum(res.heatScale.hi, lang, 3) })}</span>
        </span>
      </div>
      <p className="hint">{t("pvHeatHint")}</p>
    </figure>
  );
}

/** Already apart at the span's start, the same (folded), left out with the reason (folded), no data - as the search
 *  keeps them. */
function Rest({ t, lang, shown: res }: { t: T; lang: Lang; shown: ReturnType<typeof partedShown> }) {
  const skip = res.skipped;
  return (
    <>
      {res.already.length > 0 && (
        <details className="pv-already" open>
          <summary>{t("pvAlready", { n: res.already.length })}</summary>
          <ul>{res.already.map((x) => <li key={x.name} data-name={x.name}><bdi dir="ltr" title={x.name}>{shortName(x.name)}</bdi> <span className="muted">· {t("pvAlreadyAt", { t: fmtSec(x.t ?? 0, lang) })}</span></li>)}</ul>
        </details>
      )}
      {res.same.length > 0 && (
        <details className="pv-same">
          <summary>{t("pvSame", { n: res.same.length })}</summary>
          <p className="hint" dir="ltr" title={res.same.map((x) => x.name).join("\n")}>{shortNames(res.same.map((x) => x.name)).join(", ")}</p>
          {res.same.some((x) => x.onlyNoise) && <p className="hint pv-note pv-only-noise">{t("pvNoteOnlyNoise")}: <bdi dir="ltr">
            {shortNames(res.same.filter((x) => x.onlyNoise).map((x) => x.name)).join(", ")}</bdi></p>}
          {res.same.some((x) => x.unrelated) && <p className="hint pv-note">{t("pvNoteUnrelated")}: <bdi dir="ltr">
            {shortNames(res.same.filter((x) => x.unrelated).map((x) => x.name)).join(", ")}</bdi></p>}
          {res.same.filter((x) => x.short).map((x) =>
            <p key={x.name} className="hint pv-note pv-short"><bdi dir="ltr" title={x.name}>{shortName(x.name)}</bdi>: {shortNote(t, lang, x)}</p>)}
        </details>
      )}
      {skip.length > 0 && (
        <details className="pv-skipped">
          <summary>{t("pvLeftOut", { n: skip.length })}</summary>
          <ul>{skip.map((x) => <li key={x.name}><bdi dir="ltr" title={x.name}>{shortName(x.name)}</bdi> <span className="muted">· {wordOf(t, x.skip === "constantDiffers" ? "pvSkip_" : "wcSkip_", x.skip, DICT)}</span></li>)}</ul>
        </details>
      )}
      {res.nodata.length > 0 && <p className="hint pv-nodata">{t("pvNoData", { names: res.nodata.join(", ") })}</p>}
    </>
  );
}
