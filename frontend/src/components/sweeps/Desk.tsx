/* The chart desktop (MF02): 1, 2 or 4 panes, each a chart kind with its columns - points, bubble,
   histogram, box, scatter matrix (Pearson / Spearman), broken conditions. Every pane reads the same
   sets (the keep / exclude steps, hidden groups), colours them as the lines do (`colorBy`: a group,
   holds, a column) and filters with the ONE brush (`view.filters`): a range dragged on a histogram,
   a rectangle on the points, a bar of the broken conditions - the lines, the table and every other
   pane follow. */
import { fitText } from "../../sweeps/fitText";
import { useEffect, useMemo, useRef, useState } from "react";
import { useRunCharts } from "../../sweeps/runCharts";
import { api, decode, type ContourGrid } from "../../api";
import ContourCanvas from "../ContourCanvas";
import { paneHtml, paneImage } from "../../sweeps/paneImage";
import { pickPath, useApp } from "../../store";
import { Icon } from "../../icons";
import { openMenu } from "../Overlays";
import { notify, notifyError } from "../../sweeps/notify";
import { useT, type TFn, type TKey } from "../../i18n";
import { category, FAILS, FLAG_COLS, HOLDS } from "../../sweeps/colors";
import { hasFilter } from "../../sweeps/filters";
import { modeKeep, ownFilters } from "../../sweeps/tabs";
import type { Col, DeskPane, Filter, PaneKind } from "../../sweeps/model";
import { fmtValue, labelOf, niceTicks } from "../../sweeps/scales";
import { boxStats, histogram, pearson, spearman } from "../../sweeps/stats";
import { useSweeps, type Study } from "../../sweeps/state";
import { axisChoices, colLabel, groupRows, mapSpec, reorderedAxes, scaleOf, scopedColumns, shownAxes } from "../../sweeps/view";
import { MapPanel } from "./MapView";
import ParallelPlot from "./ParallelPlot";
import { ShapePane } from "./ShapePane";
import { ScatterPanel } from "./ScatterView";
import { limitsOn, type AxisLimit } from "../../sweeps/limits";

export const PANE_KINDS: PaneKind[] = ["lines", "scatter", "bubble", "histogram", "contour", "box", "matrix", "map", "history", "pareto", "compare", "broken", "pca", "som"];
const KIND_KEY: Record<PaneKind, TKey> = { lines: "swPaneLines", scatter: "swPaneScatter", bubble: "swPaneBubble", histogram: "swPaneHistogram", contour: "swPaneContour", box: "swPaneBox",
  matrix: "swPaneMatrix", map: "swPaneMap", history: "swPaneHistory", pareto: "swPaneParetoKind", compare: "swPaneCompare", broken: "swPaneBroken", pca: "swPanePca", som: "swPaneSom" };
const AUTO_KEYS: Record<string, TKey> = { all: "swGrpAll", holds: "swGrpHolds", pareto: "swGrpPareto", fails: "swGrpFails", error: "swGrpError", marked: "swGrpMarked" };
const BINS = 20;

/** The charts on screen: the study's (every one, `perRow` in a row), or two from its columns. */
const isObjective = (name: string) => name === "#goal" || /^#obj\d+$/.test(name);

export function deskOf(s: Study): { layout: 1 | 2 | 4; panes: DeskPane[]; perRow: 1 | 2 | 4 } {
  const d = s.view.desk;
  const first = firstPanes(s);
  if (!d) return { layout: 2, perRow: 2, panes: first.slice(0, 2) };
  // an older desk: always four panes, `layout` of them on screen
  if (d.perRow === undefined) return { layout: d.layout, perRow: d.layout, panes: first.map((p, i) => d.panes[i] ?? p).slice(0, d.layout) };
  return { layout: d.layout, perRow: d.perRow, panes: d.panes };
}
/** the first charts of a study: points, a histogram, (TB6) contours of the goal over the first two parameters, a box,
 *  a matrix - from its columns; *Add chart* takes the next of them */
function firstPanes(s: Study): DeskPane[] {
  const ch = axisChoices(s);
  const params = s.answer?.sets.filter((c) => c.group === "param").map((c) => c.name).filter((c) => ch.includes(c)) ?? [];
  const goal = ch.includes("#goal") ? "#goal" : s.answer?.sets.find((c) => c.group === "output")?.name ?? ch[0] ?? "";
  const first: DeskPane[] = [
    { kind: "scatter", x: params[0] ?? ch[0] ?? "", y: goal },
    { kind: "histogram", x: goal },
    ...(params.length >= 2 && goal ? [{ kind: "contour" as const, x: params[0], y: params[1], z: goal }] : []),
    { kind: "box", x: goal },
    { kind: "matrix", columns: [...params.slice(0, 4), goal].filter(Boolean), corr: "pearson" },
  ];
  return first;
}
/** a new chart: the next of the first ones not on screen, or points */
function newPane(s: Study, have: DeskPane[]): DeskPane {
  const firsts = firstPanes(s);
  return firsts.find((p) => !have.some((h) => h.kind === p.kind)) ?? { ...firsts[0] };
}


/** Rows in series by the colouring: a group / category per code, holds and the others, or one. */
function seriesOf(cols: Map<string, Col>, colorBy: string | null, t: TFn): { code: (r: number) => number; names: string[]; colours: string[] } {
  const c = colorBy ? cols.get(colorBy) : undefined;
  if (c && FLAG_COLS.has(colorBy!)) return { code: (r) => (c.values[r] === 1 ? 1 : 0), names: [t("swOthers"), t("swHolds")], colours: [FAILS, HOLDS] };
  if (c && c.kind === "cat") {
    const labels = c.labels ?? [];
    // the sets in no group (#group: NaN) are a last, grey series
    return { code: (r) => (Number.isFinite(c.values[r]) ? c.values[r] : labels.length), names: [...labels, t("swNoGroup")],
      colours: [...labels.map((_, i) => category(i)), FAILS] };
  }
  return { code: () => 0, names: [""], colours: [HOLDS] };
}

export default function Desk({ study }: { study: Study }) {
  const t = useT();
  const desk = deskOf(study);
  const set = (p: Partial<typeof desk>) => useSweeps.getState().setView({ desk: { ...desk, ...p } });
  const setPane = (i: number, p: Partial<DeskPane>) => set({ panes: desk.panes.map((x, j) => (j === i ? { ...x, ...p } : x)) });
  const [big, setBig] = useState<number | null>(null);
  const shown = big !== null && desk.panes[big] ? [big] : desk.panes.map((_, i) => i);
  const add = () => set({ panes: [...desk.panes, newPane(study, desk.panes)] });
  const duplicate = (i: number) => set({ panes: [...desk.panes.slice(0, i + 1), { ...desk.panes[i] }, ...desk.panes.slice(i + 1)] });
  const remove = (i: number) => { setBig(null); set({ panes: desk.panes.filter((_, j) => j !== i) }); };
  return (
    <div className="sw-desk">
      <div className="sw-row sw-desk-bar">
        <button className="btn outline" onClick={add}><Icon.Plus width={14} height={14} /> {t("swAddChart")}</button>
        <span className="hint">{t("swDeskHint")}</span>
        <div className="sw-seg" role="radiogroup" aria-label={t("swDeskLayout")}>
          {([1, 2, 4] as const).map((n) => <button key={n} role="radio" aria-checked={desk.perRow === n} className={desk.perRow === n ? "on" : ""}
            onClick={() => { setBig(null); set({ perRow: n, layout: n }); }}>{t("swDeskPerRow", { n })}</button>)}
        </div>
      </div>
      {!desk.panes.length && <p className="empty-note">{t("swNoCharts")}</p>}
      <div className={`sw-desk-grid per${big !== null ? 1 : desk.perRow}`}>
        {shown.map((i) => (
          <Pane key={i} study={study} pane={desk.panes[i]} onChange={(p) => setPane(i, p)} big={big === i}
            onBig={() => setBig(big === i ? null : i)} onDuplicate={() => duplicate(i)} onRemove={() => remove(i)} />
        ))}
      </div>
    </div>
  );
}

function Pane({ study, pane, onChange, big, onBig, onDuplicate, onRemove }: { study: Study; pane: DeskPane; onChange: (p: Partial<DeskPane>) => void; big: boolean; onBig: () => void;
  onDuplicate: () => void; onRemove: () => void }) {
  const t = useT();
  const box = useRef<HTMLElement>(null);
  // PNG (scale 2: for a report), or the chart as a page of its own (HTML)
  const exportPng = async (scale = 1) => {
    const el = box.current;
    if (!el) return;
    const p = await pickPath({ mode: "save", title: t("swExportChart"), exts: [".png"], defaultName: `${pane.kind}${scale > 2 ? "_hires" : ""}.png` });
    if (!p) return;
    try {
      const url = await paneImage(el, scale);
      if (!url) { notify(t("swChartNoImage"), "error"); return; }
      const r = await api.saveImage(p, url);
      notify(t("swSaved", { path: r.path }));
    } catch (e) { notifyError(e); }
  };
  const exportHtml = async () => {
    const el = box.current;
    if (!el) return;
    const p = await pickPath({ mode: "save", title: t("swExportChartHtml"), exts: [".html"], defaultName: `${pane.kind}.html` });
    if (!p) return;
    try {
      const page = await paneHtml(el, `${study.name} - ${t(KIND_KEY[pane.kind])}`);
      if (!page) { notify(t("swChartNoImage"), "error"); return; }
      const r = await api.saveText(p, page, ".html", false);
      notify(t("swSaved", { path: r.path }));
    } catch (e) { notifyError(e); }
  };
  const menu = (e: React.MouseEvent) => {
    const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
    openMenu({ clientX: r.left, clientY: r.bottom + 4, preventDefault() {}, stopPropagation() {} } as React.MouseEvent, [
      { label: t("swDuplicateChart"), run: onDuplicate },
      { label: t("swExportChart") + "…", run: () => exportPng(2) },
      { label: t("swExportChartHires") + "…", run: () => exportPng(4) },
      { label: t("swExportChartHtml") + "…", run: exportHtml },
      { label: t("swRemoveChart"), run: onRemove },
    ]);
  };
  const choices = axisChoices(study);
  // a group gone (deleted) is all the sets again
  const g = pane.group && (pane.group in AUTO_KEYS || study.view.groups?.some((x) => x.id === pane.group)) ? pane.group : undefined;
  const sel = (key: "x" | "y" | "size" | "z", label: TKey) => (
    <label>{t(label)} <select value={pane[key] ?? ""} onChange={(e) => onChange({ [key]: e.target.value })}>
      {choices.map((c) => <option key={c} value={c}>{colLabel(t, study, c)}</option>)}
    </select></label>
  );
  const kind = (k: PaneKind) => {
    const p: Partial<DeskPane> = { kind: k };
    if ((k === "scatter" || k === "bubble") && !pane.y) p.y = choices[1] ?? choices[0];
    if (k === "bubble" && !pane.size) p.size = choices[2] ?? choices[0];
    if (k === "contour") {           // TB4: two parameters on the axes, the goal (or a result) as the colour - not another chart's axes
      const ps = study.answer?.sets.filter((c) => c.group === "param").map((c) => c.name).filter((c) => choices.includes(c)) ?? [];
      p.x = ps[0] ?? choices[0];
      p.y = ps[1] ?? choices.find((c) => c !== p.x) ?? choices[0];
      p.z = choices.find((c) => c === "#goal") ?? choices.find((c) => c !== p.x && c !== p.y && !ps.includes(c)) ?? choices.find((c) => c !== p.x && c !== p.y) ?? choices[0];
    }
    if ((k === "matrix" || k === "pca" || k === "som") && !pane.columns?.length) p.columns = choices.slice(0, 4);
    if (k === "map") { const ps = study.answer?.sets.filter((c) => c.group === "param").map((c) => c.name) ?? []; p.x = ps[0]; p.y = ps[1]; }
    onChange(p);
  };
  return (
    <section ref={box} className={`sw-pane${pane.inReport === false ? " sw-out-of-report" : ""}`} data-kind={pane.kind} aria-label={t(KIND_KEY[pane.kind])}>
      {/* R48-A4: the same head on every card - the kind, then In report, expand and the menu at the end of the first
          row; its group and its own columns on the row below (a Points chart's axes on its panel's row after it) */}
      <div className="sw-pane-head">
        <div className="sw-pane-top">
          <select aria-label={t("swPaneKind")} value={pane.kind} onChange={(e) => kind(e.target.value as PaneKind)}>
            {PANE_KINDS.map((k) => <option key={k} value={k}>{t(KIND_KEY[k])}</option>)}
          </select>
          <label className="acheck sw-in-report" title={t("swInReportHint")}><input type="checkbox" checked={pane.inReport !== false}
            onChange={(e) => onChange({ inReport: e.target.checked })} /> {t("swInReport")}</label>
          <button className="iconbtn sw-pane-big" aria-label={t(big ? "swPaneSmall" : "swPaneBig")} title={t(big ? "swPaneSmall" : "swPaneBig")} onClick={onBig}>{big ? "⤡" : "⤢"}</button>
          <button className="iconbtn sw-pane-menu" aria-label={t("swChartMenu")} title={t("swChartMenu")} onClick={menu}><Icon.More width={15} height={15} /></button>
        </div>
        <div className="sw-row sw-pane-fields">
        <label>{t("swPaneGroup")} <select aria-label={t("swPaneGroup")} value={g ?? "all"} onChange={(e) => onChange({ group: e.target.value === "all" ? undefined : e.target.value })}>
            {Object.entries(AUTO_KEYS).map(([k, key]) => <option key={k} value={k}>{t(key)}</option>)}
            {(study.view.groups ?? []).map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}
          </select></label>
        {(pane.kind === "histogram" || pane.kind === "box" || pane.kind === "history") && sel("x", "swPaneColumn")}
        {pane.kind === "contour" && <>{sel("x", "swAxisX")}{sel("y", "swAxisY")}{sel("z", "swContourZ")}
          <select className="sw-contour-levels" aria-label={t("swContourLevels")} title={t("swContourLevels")} value={pane.levels ?? 10}
            onChange={(e) => onChange({ levels: Number(e.target.value) })}>
            {[5, 8, 10, 15, 20].map((n) => <option key={n} value={n}>{t("swContourLevelsN", { n })}</option>)}
          </select></>}
        {(pane.kind === "pca" || pane.kind === "som") && <MatrixColumns study={study} value={pane.columns ?? []} onChange={(columns) => onChange({ columns })} />}
        {pane.kind === "matrix" && <>
          <select aria-label={t("swCorr")} value={pane.corr ?? "pearson"} onChange={(e) => onChange({ corr: e.target.value as "pearson" | "spearman" })}>
            <option value="pearson">Pearson</option><option value="spearman">Spearman</option></select>
          <MatrixColumns study={study} value={pane.columns ?? []} onChange={(columns) => onChange({ columns })} />
        </>}
        </div>
      </div>
      {(pane.kind === "scatter" || pane.kind === "bubble") && (
        <ScatterPanel study={study} group={g} pair={{ x: pane.x ?? choices[0] ?? "", y: pane.y ?? choices[1] ?? "", size: pane.kind === "bubble" ? pane.size ?? choices[2] ?? "" : undefined }}
          onChange={(q) => onChange(q)} />
      )}
      {pane.kind === "pareto" && (study.answer?.sets.some((c) => c.name === "#obj1")
        // any two of the objectives on the axes (three or more: a pane per pair - Duplicate)
        ? <ScatterPanel study={study} group={g} pair={{ x: pane.x && isObjective(pane.x) ? pane.x : "#goal", y: pane.y && isObjective(pane.y) ? pane.y : "#obj1" }}
            onChange={(q) => onChange(q)} objectivesOnly />
        : <p className="empty-note">{t("swParetoNeedsTwo")}</p>)}
      {pane.kind === "lines" && <LinesPane study={study} group={g} />}
      {pane.kind === "map" && <MapPanel key={`${pane.x}:${pane.y}`} study={study} spec={mapSpec(study, pane)} onChange={(p) => onChange({ x: p.x ?? pane.x, y: p.y ?? pane.y })} />}
      {pane.kind === "history" && <History study={study} column={pane.x ?? choices[0]} group={g} />}
      {pane.kind === "compare" && <CompareSets study={study} group={g} />}
      {pane.kind === "histogram" && <Histogram study={study} column={pane.x ?? choices[0]} group={g} />}
      {pane.kind === "contour" && <ContourPane study={study} x={pane.x ?? choices[0]} y={pane.y ?? choices[1] ?? choices[0]} z={pane.z ?? choices[2] ?? choices[0]}
        levels={pane.levels ?? 10} group={g} />}
      {pane.kind === "box" && <BoxPlot study={study} column={pane.x ?? choices[0]} group={g} />}
      {pane.kind === "matrix" && <Matrix study={study} columns={(pane.columns ?? []).filter((c) => choices.includes(c))} corr={pane.corr ?? "pearson"} group={g} />}
      {pane.kind === "broken" && <Broken study={study} group={g} />}
      {(pane.kind === "pca" || pane.kind === "som") && <ShapePane study={study} pane={{ ...pane, columns: (pane.columns ?? []).filter((c) => choices.includes(c)) }} group={g} onChange={onChange} />}
    </section>
  );
}

function MatrixColumns({ study, value, onChange }: { study: Study; value: string[]; onChange: (v: string[]) => void }) {
  const t = useT();
  const choices = axisChoices(study);
  return (
    <details className="sw-matrix-cols">
      <summary>{t("swColumnsOf", { n: value.length, of: choices.length })}</summary>
      <div className="sw-matrix-cols-list">
        {choices.map((c) => <label key={c} className="acheck"><input type="checkbox" checked={value.includes(c)}
          onChange={(e) => onChange(e.target.checked ? [...value, c].slice(-8) : value.filter((x) => x !== c))} />{colLabel(t, study, c)}</label>)}
      </div>
    </details>
  );
}

/** The sets on screen (scope, hidden groups) and the brush's mask over them. */
function useRows(study: Study, group?: string) {
  const { cols, n, index } = useMemo(() => scopedColumns(study), [study]);
  const inGroup = useMemo(() => groupRows(study, group, cols, n, index), [cols, study, n, group, index]);
  const kept = useMemo(() => {
    const k = modeKeep(study, cols, n, index), g = inGroup;
    if (g) for (let r = 0; r < n; r++) k[r] &= g[r];
    return k;
  }, [cols, study, n, index, inGroup]);
  return { cols, n, kept, index, inGroup };
}

const HW = 520, HH = 260, HL = 52, HB = 38, HT = 12, HR = 14;

/** TR13 (owner, 2026-12-06: "the Y axis has no numbers, the chart is hard to see"): an axis's numbers and the grid -
 *  nice steps between its ends, not only the two ends. `y`: along the left side; else along the bottom. */
function AxisTicks({ lo, hi, y, n = 5, whole }: { lo: number; hi: number; y?: boolean; n?: number; whole?: boolean }) {
  const ts = niceTicks(lo, hi, n).filter((v) => v >= lo - 1e-9 * Math.abs(hi - lo) && v <= hi + 1e-9 * Math.abs(hi - lo) && (!whole || Number.isInteger(v)));
  return <g className="sw-ticks">{ts.map((v) => {
    const f = (v - lo) / (hi - lo || 1);
    if (y) {
      const Y = HH - HB - f * (HH - HB - HT);
      return <g key={v}><line x1={HL} x2={HW - HR} y1={Y} y2={Y} className="sw-grid-line" />
        <line x1={HL - 4} x2={HL} y1={Y} y2={Y} className="sw-ax-line" /><text x={HL - 6} y={Y + 4} textAnchor="end" className="sw-ax">{fmtValue(v)}</text></g>;
    }
    const X = HL + f * (HW - HL - HR);
    return <g key={v}><line x1={X} x2={X} y1={HT} y2={HH - HB} className="sw-grid-line" />
      <line x1={X} x2={X} y1={HH - HB} y2={HH - HB + 4} className="sw-ax-line" /><text x={X} y={HH - HB + 16} textAnchor="middle" className="sw-ax">{fmtValue(v)}</text></g>;
  })}</g>;
}

/** R48-A4: the goal's limits on a chart's axis - a dashed line across the plot at each, marked with its comparison
 *  (a limit beyond the axis: at the end it lies past, its mark saying so). `y`: a value up the left side. */
function LimitMarks({ lims, lo, hi, y }: { lims: AxisLimit[]; lo: number; hi: number; y?: boolean }) {
  const t = useT();
  return <g className="sw-limits">{lims.map((l, k) => {
    const f = Math.max(0, Math.min(1, (l.value - lo) / (hi - lo || 1)));
    const off = l.value < lo || l.value > hi;
    const label = `${l.op.replace("<=", "≤").replace(">=", "≥")} ${fmtValue(l.value)}${off ? (l.value < lo ? " ←" : " →") : ""}`;
    const tip = t("swLimitLineHint", { v: label });
    if (y) {
      const Y = HH - HB - f * (HH - HB - HT);
      return <g key={k} data-limit={l.value}><title>{tip}</title><line x1={HL} x2={HW - HR} y1={Y} y2={Y} className={`sw-limit-line${off ? " off" : ""}`} />
        <text x={HW - HR - 2} y={Y - 3} textAnchor="end" className="sw-limit-text">{label}</text></g>;
    }
    const X = HL + f * (HW - HL - HR);
    return <g key={k} data-limit={l.value}><title>{tip}</title><line x1={X} x2={X} y1={HT} y2={HH - HB} className={`sw-limit-line${off ? " off" : ""}`} />
      <text x={X + 3} y={HT + 10} className="sw-limit-text">{label}</text></g>;
  })}</g>;
}

function extentOf(c: Col, keep?: Uint8Array): [number, number] {
  let lo = Infinity, hi = -Infinity;
  for (let i = 0; i < c.values.length; i++) if ((!keep || keep[i]) && Number.isFinite(c.values[i])) { lo = Math.min(lo, c.values[i]); hi = Math.max(hi, c.values[i]); }
  return Number.isFinite(lo) ? (lo === hi ? [lo - 0.5, hi + 0.5] : [lo, hi]) : [0, 1];
}

/** TB4: z over x and y as filled contours, of the runs the brush keeps (every one: on the page, else from the server). */
function ContourPane({ study, x, y, z, levels, group }: { study: Study; x: string; y: string; z: string; levels: number; group?: string }) {
  const t = useT();
  const theme = useApp((s) => s.theme);
  const lang = useApp((s) => s.lang);
  const { cols, n, kept } = useRows(study, group);
  const srv = useRunCharts(study, group, { contour: { x, y, z } });
  const [grid, setGrid] = useState<ContourGrid | null>(null);
  const [err, setErr] = useState("");
  const cx = cols.get(x), cy = cols.get(y), cz = cols.get(z);
  const local = !srv.partial && !!cx && !!cy && !!cz;
  // the rows on the page: the kept ones' three columns, gridded by the server (svcore/plotgrid.py)
  const keptKey = useMemo(() => kept.reduce((a, v, i) => (v ? (a * 31 + i) % 1e9 : a), 7), [kept]);
  const key = local ? `${x}|${y}|${z}|${n}|${keptKey}` : "";
  useEffect(() => {
    if (!local) return;
    const xs: number[] = [], ys: number[] = [], zs: number[] = [];
    for (let r = 0; r < n; r++) if (kept[r]) { xs.push(cx!.values[r]); ys.push(cy!.values[r]); zs.push(cz!.values[r]); }
    let off = false;
    api.grid(Float64Array.from(xs), Float64Array.from(ys), Float64Array.from(zs))
      .then((g) => { if (!off) { setGrid(g); setErr(""); } }, (e: Error) => { if (!off) { setGrid(null); setErr(e.message); } });
    return () => { off = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  const sc = srv.partial ? srv.data?.contour : undefined;
  const shown: ContourGrid | null = srv.partial
    ? (sc && !("error" in sc) ? { ...sc, z: decode(sc.z, Float32Array) } : null)
    : grid;
  const why = srv.partial ? (sc && "error" in sc ? sc.error : "") : err;
  if (!cx || !cy || !cz) return <p className="empty-note">{t("swNoAxes")}</p>;
  if (cx.kind === "cat" || cy.kind === "cat" || cz.kind === "cat") return <p className="empty-note">{t("swContourNumbers")}</p>;
  if (why) return <p className="empty-note" role="alert">{why}</p>;
  if (!shown) return <p className="empty-note">{t("swReading")}</p>;
  return (
    <div className="sw-contour" data-points={shown.points}>
      <ContourCanvas grid={shown} labels={[colLabel(t, study, x), colLabel(t, study, y), colLabel(t, study, z)]} levels={levels} theme={theme} lang={lang} />
    </div>
  );
}

function Histogram({ study, column, group }: { study: Study; column: string; group?: string }) {
  const t = useT();
  const { cols, n, kept, inGroup } = useRows(study, group);
  const c = cols.get(column);
  const ser = seriesOf(cols, study.view.colorBy, t);
  const [drag, setDrag] = useState<[number, number] | null>(null);
  // not every run on the page (All runs above the cap): the counts of every run, from the server (FT6)
  const srv = useRunCharts(study, group, { hist: { column, bins: BINS } });
  if (!c) return <p className="empty-note">{t("swNoAxes")}</p>;
  if (srv.partial && !srv.data?.hist) return <p className="empty-note">{t("swReading")}</p>;
  const cat = c.kind === "cat";
  const sh = srv.data?.hist;
  const [lo, hi] = sh ? [sh.lo, sh.hi] : cat ? [-0.5, (c.labels?.length ?? 1) - 0.5] : extentOf(c, inGroup ?? undefined);   // the pane's own sets
  const bins = sh ? sh.bins : cat ? c.labels?.length ?? 1 : BINS;
  const h = sh ? sh.counts : histogram(c.values, lo, hi, bins, kept, Float32Array.from({ length: n }, (_, r) => ser.code(r)), ser.names.length);
  const tot = h[0].map((_, b) => h.reduce((s, row) => s + row[b], 0));
  const max = Math.max(1, ...tot);
  const bw = (HW - HL - HR) / bins;
  const X = (v: number) => HL + ((v - lo) / (hi - lo)) * (HW - HL - HR);
  const val = (px: number) => lo + ((px - HL) / (HW - HL - HR)) * (hi - lo);
  const own = ownFilters(study)[column];        // FT9: a brush made in the other tab is not drawn on this axis
  const filtered = hasFilter(own);
  const at = (e: React.PointerEvent) => { const r = (e.currentTarget as SVGElement).getBoundingClientRect(); return ((e.clientX - r.left) / r.width) * HW; };
  const finish = () => {
    if (!drag) return;
    const [a, b] = drag; setDrag(null);
    const st = useSweeps.getState();
    if (Math.abs(b - a) < 4) { if (filtered) st.setFilter(column, null); return; }
    const u = val(Math.min(a, b)), w = val(Math.max(a, b));
    const f: Filter = cat ? { kind: "values", values: (c.labels ?? []).map((_, i) => i).filter((i) => i >= u && i <= w) }
      : { kind: "ranges", ranges: [[u, w]] };
    st.setFilter(column, f);
  };
  return (
    <div className="sw-hist">
      <svg ref={fitText} viewBox={`0 0 ${HW} ${HH}`} className="sw-chart" direction="ltr" role="img" aria-label={t("swPaneHistogramOf", { c: colLabel(t, study, column) })} data-lo={lo} data-hi={hi}
        onPointerDown={(e) => { (e.currentTarget as Element).setPointerCapture(e.pointerId); const x = at(e); setDrag([x, x]); }}
        onPointerMove={(e) => drag && setDrag([drag[0], at(e)])} onPointerUp={finish}>
        <AxisTicks lo={0} hi={max} y n={Math.min(5, max)} whole />
        {!cat && <AxisTicks lo={lo} hi={hi} n={6} />}
        <line x1={HL} y1={HH - HB} x2={HW - HR} y2={HH - HB} className="sw-ax-line" />
        <line x1={HL} y1={HT} x2={HL} y2={HH - HB} className="sw-ax-line" />
        {tot.map((_, b) => {
          let y = HH - HB;
          return h.map((row, s) => {
            // a bin of one set among hundreds is still seen (CLAUDE.md: no point left out of a picture)
            const hgt = row[b] ? Math.max(2, (row[b] / max) * (HH - HB - HT)) : 0;
            y -= hgt;
            return row[b] ? <rect key={`${b}:${s}`} x={HL + b * bw + 1} y={y} width={Math.max(1, bw - 2)} height={hgt} fill={ser.colours[s]}><title>{`${ser.names[s]} ${row[b]}`}</title></rect> : null;
          });
        })}
        {cat && (c.labels ?? []).map((l, i) => <text key={i} x={HL + (i + 0.5) * bw} y={HH - HB + 16} textAnchor="middle" className="sw-ax">{l}</text>)}
        <text x={(HL + HW - HR) / 2} y={HH - 4} textAnchor="middle" className="sw-ax">{colLabel(t, study, column)}</text>
        {!cat && filtered && own!.kind === "ranges" && own!.ranges.map(([a, b], k) => (
          <rect key={k} className="sw-brush-mark" x={X(Math.max(lo, Math.min(a, b)))} y={HT} width={Math.max(1, X(Math.min(hi, Math.max(a, b))) - X(Math.max(lo, Math.min(a, b))))} height={HH - HB - HT} />
        ))}
        {drag && <rect className="sw-brush-mark" x={Math.min(...drag)} y={HT} width={Math.abs(drag[1] - drag[0])} height={HH - HB - HT} />}
        {!cat && <LimitMarks lims={limitsOn(study.question.conditions, column, c)} lo={lo} hi={hi} />}
      </svg>
      <Legend ser={ser} present={h.map((row) => row.some((x) => x > 0))} />
    </div>
  );
}

/** The colours' names - only those of groups drawn (R48-A4: no "holds" when no set holds). */
function Legend({ ser, present }: { ser: { names: string[]; colours: string[] }; present?: boolean[] }) {
  if (ser.names.length < 2) return null;
  const shown = ser.names.map((nm, i) => ({ nm, i })).filter(({ i }) => !present || present[i]);
  if (!shown.length) return null;
  return <div className="sw-legend">{shown.map(({ nm, i }) => <span key={i} data-series={nm}><i style={{ background: ser.colours[i] }} />{nm}</span>)}</div>;
}

function BoxPlot({ study, column, group }: { study: Study; column: string; group?: string }) {
  const t = useT();
  const { cols, n, kept } = useRows(study, group);
  const c = cols.get(column);
  const ser = seriesOf(cols, study.view.colorBy, t);
  const srv = useRunCharts(study, group, { box: { column } });            // every run, when the page has only some (FT6)
  if (!c || c.kind !== "num") return <p className="empty-note">{t("swPaneNeedsNumber")}</p>;
  if (srv.partial && !srv.data?.box) return <p className="empty-note">{t("swReading")}</p>;
  let boxes: { i: number; b: ReturnType<typeof boxStats> }[], lo: number, hi: number;
  if (srv.data?.box) {
    boxes = srv.data.box.map((b, i) => ({ i, b })).filter((x) => x.b);
    [lo, hi] = srv.data.boxRange ?? [0, 1];
    if (lo === hi) { lo -= 0.5; hi += 0.5; }
  } else {
    const groups: number[][] = ser.names.map(() => []);
    for (let r = 0; r < n; r++) if (kept[r]) { const s = ser.code(r); if (groups[s]) groups[s].push(c.values[r]); }
    boxes = groups.map((g, i) => ({ i, b: boxStats(g) })).filter((x) => x.b);
    [lo, hi] = extentOf(c, kept);
  }
  const pad = (hi - lo) * 0.05;                          // the whiskers' ends off the frame
  lo -= pad; hi += pad;
  const Y = (v: number) => HH - HB - ((v - lo) / (hi - lo)) * (HH - HB - HT);
  const bw = (HW - HL - HR) / Math.max(1, boxes.length);
  return (
    <svg ref={fitText} viewBox={`0 0 ${HW} ${HH}`} className="sw-chart" direction="ltr" role="img" aria-label={t("swPaneBoxOf", { c: colLabel(t, study, column) })}>
      <AxisTicks lo={lo} hi={hi} y />
      <line x1={HL} y1={HT} x2={HL} y2={HH - HB} className="sw-ax-line" />
      <line x1={HL} y1={HH - HB} x2={HW - HR} y2={HH - HB} className="sw-ax-line" />
      {boxes.map(({ i, b }, k) => {
        const cx = HL + (k + 0.5) * bw, w = Math.min(60, bw * 0.5);
        return (
          <g key={i} data-series={ser.names[i]}>
            <title>{`${ser.names[i] || colLabel(t, study, column)} · n ${b!.n} · ${fmtValue(b!.q1)} / ${fmtValue(b!.med)} / ${fmtValue(b!.q3)}`}</title>
            <line x1={cx} x2={cx} y1={Y(b!.lo)} y2={Y(b!.hi)} className="sw-ax-line" />
            <rect x={cx - w / 2} y={Y(b!.q3)} width={w} height={Math.max(1, Y(b!.q1) - Y(b!.q3))} fill={ser.colours[i]} fillOpacity={0.55} stroke={ser.colours[i]} />
            <line x1={cx - w / 2} x2={cx + w / 2} y1={Y(b!.med)} y2={Y(b!.med)} stroke={ser.colours[i]} strokeWidth={2} />
            {b!.out.slice(0, 200).map((v, j) => <circle key={j} cx={cx} cy={Y(v)} r={2.5} fill={ser.colours[i]} />)}
            <text x={cx} y={HH - HB + 14} textAnchor="middle" className="sw-ax">{ser.names[i]}</text>
          </g>
        );
      })}
      <text x={(HL + HW - HR) / 2} y={HH - 4} textAnchor="middle" className="sw-ax">{colLabel(t, study, column)}</text>
      <LimitMarks lims={limitsOn(study.question.conditions, column, c)} lo={lo} hi={hi} y />
    </svg>
  );
}

/** Correlation as a colour: blue negative, purple positive (the palette's first two; B7: not the cursor's amber). */
const corrFill = (r: number) => (Number.isFinite(r) ? (r >= 0 ? `rgba(199,155,242,${Math.abs(r) * 0.85})` : `rgba(111,168,255,${Math.abs(r) * 0.85})`) : "transparent");

function Matrix({ study, columns, corr, group }: { study: Study; columns: string[]; corr: "pearson" | "spearman"; group?: string }) {
  const t = useT();
  const { cols, n, kept } = useRows(study, group);
  const ser = seriesOf(cols, study.view.colorBy, t);
  const cs = columns.map((c) => cols.get(c)).filter((c): c is Col => !!c);
  const k = cs.length;
  // not every run on the page (All runs above the cap): the numbers and each cell's points of every run (FT6)
  const srv = useRunCharts(study, group, { corr: { columns: cs.map((c) => c.name), method: corr } });
  const sc = srv.data?.corr;
  const at = (name: string) => sc?.columns.indexOf(name) ?? -1;
  const coef = useMemo(() => cs.map((a) => cs.map((b) => {
    if (sc) { const v = sc.coef[at(a.name)]?.[at(b.name)]; return v ?? NaN; }
    return corr === "spearman" ? spearman(a.values, b.values, kept) : pearson(a.values, b.values, kept);
  })), [cs.map((c) => c.name).join("|"), corr, kept, cols, sc]); // eslint-disable-line react-hooks/exhaustive-deps
  if (k < 2) return <p className="empty-note">{t("swMatrixPick")}</p>;
  if (srv.partial && !sc) return <p className="empty-note">{t("swReading")}</p>;
  const S = 100, PAD = 7;      // a point on a cell's edge stays whole
  // a cell's points: every kept run (a cell of 100 px holds them) - never every m-th one (CLAUDE.md: no point left
  // out of a picture); above about 3,000 runs the cell is drawn as shades of how many fall in each spot plus the rare ones
  const rows: number[] = [];
  for (let r = 0; r < n; r++) if (kept[r]) rows.push(r);
  const ext = cs.map((c) => (sc && at(c.name) >= 0 ? sc.ranges[at(c.name)] : extentOf(c, kept)) as [number, number]);
  const K = 40;
  /** A cell's picture (column j across, column i up): squares - how many runs in each of K x K spots - and the
   *  points of the spots with at most 3 runs; with few runs, every point. */
  const cellOf = (i: number, j: number): { sq: { x: number; y: number; n: number }[]; pts: { x: number; y: number; s: number }[]; max: number } => {
    const cell = sc?.cells[at(cs[i].name)]?.[at(cs[j].name)];
    const fx = (v: number) => (v - ext[j][0]) / (ext[j][1] - ext[j][0]), fy = (v: number) => (v - ext[i][0]) / (ext[i][1] - ext[i][0]);
    if (cell) {
      let max = 1;
      const sq = cell.x.map((x, q) => { max = Math.max(max, cell.n[q]); return { x: (x + 0.5) / cell.k, y: (cell.y[q] + 0.5) / cell.k, n: cell.n[q] }; })
        .filter((q) => q.x <= 1 && q.y <= 1);
      return { sq, max, pts: cell.px.map((x, q) => ({ x: fx(x), y: fy(cell.py[q]), s: cell.ps[q] })) };
    }
    const a = cs[j].values, b = cs[i].values;
    if (rows.length <= 3000) return { sq: [], max: 1, pts: rows.map((r) => ({ x: fx(a[r]), y: fy(b[r]), s: ser.code(r) })) };
    const cnt = new Map<number, number[]>();
    for (const r of rows) {
      const x = fx(a[r]), y = fy(b[r]);
      if (!Number.isFinite(x) || !Number.isFinite(y)) continue;
      const key = Math.min(K - 1, Math.floor(x * K)) * K + Math.min(K - 1, Math.floor(y * K));
      const g = cnt.get(key);
      if (g) g.push(r); else cnt.set(key, [r]);
    }
    let max = 1;
    const sq: { x: number; y: number; n: number }[] = [], pts: { x: number; y: number; s: number }[] = [];
    for (const [key, rs] of cnt) {
      max = Math.max(max, rs.length);
      sq.push({ x: (Math.floor(key / K) + 0.5) / K, y: ((key % K) + 0.5) / K, n: rs.length });
      if (rs.length <= 3) for (const r of rs) pts.push({ x: fx(a[r]), y: fy(b[r]), s: ser.code(r) });
    }
    return { sq, pts, max };
  };
  return (
    <div className="sw-matrix-wrap">
      <svg ref={fitText} viewBox={`0 0 ${k * S + 60} ${k * S + 60}`} className="sw-chart sw-matrix" direction="ltr" role="img" aria-label={t("swPaneMatrix")}>
        {cs.map((a, i) => cs.map((b, j) => {
          const x0 = 60 + j * S, y0 = i * S;
          if (i === j) {
            const [lo, hi] = ext[i];
            const h = sc && at(a.name) >= 0 ? sc.hists[at(a.name)] : histogram(a.values, lo, hi, 12, kept)[0], mx = Math.max(1, ...h), w = (S - 2 * PAD) / 12;
            return <g key={`${i}${j}`} transform={`translate(${x0},${y0})`}><rect width={S} height={S} className="sw-matrix-cell" />
              {h.map((v, q) => <rect key={q} x={PAD + q * w} y={S - PAD - (v / mx) * (S - 2 * PAD)} width={w - 1} height={(v / mx) * (S - 2 * PAD)} fill={HOLDS} />)}</g>;
          }
          if (i > j) return (
            <g key={`${i}${j}`} transform={`translate(${x0},${y0})`} data-coef={coef[i][j]}>
              <rect width={S} height={S} className="sw-matrix-cell" fill={corrFill(coef[i][j])} />
              <text x={S / 2} y={S / 2 + 5} textAnchor="middle" className="sw-matrix-r">{Number.isFinite(coef[i][j]) ? coef[i][j].toFixed(2) : "–"}</text>
              <title>{`${corr === "spearman" ? "ρ" : "r"}(${colLabel(t, study, a.name)}, ${colLabel(t, study, b.name)}) = ${Number.isFinite(coef[i][j]) ? coef[i][j].toFixed(3) : "–"}`}</title>
            </g>
          );
          const cd = cellOf(i, j), span = S - 2 * PAD, q = span / K, lm = Math.log1p(cd.max);
          return (
            <g key={`${i}${j}`} transform={`translate(${x0},${y0})`}><rect width={S} height={S} className="sw-matrix-cell" />
              {cd.sq.map((c, z) => <rect key={`q${z}`} x={PAD + c.x * span - q / 2} y={S - PAD - c.y * span - q / 2} width={q} height={q}
                fill={HOLDS} fillOpacity={0.12 + 0.6 * (Math.log1p(c.n) / lm)} />)}
              {cd.pts.map((p2, z) => { const X = PAD + p2.x * span, Y = S - PAD - p2.y * span;
                return Number.isFinite(X) && Number.isFinite(Y) ? <circle key={z} cx={X} cy={Y} r={2.2} fill={ser.colours[p2.s] ?? HOLDS} /> : null; })}</g>
          );
        }))}
        {cs.map((c, i) => <text key={`l${i}`} x={56} y={i * S + S / 2} textAnchor="end" className="sw-ax">{short(colLabel(t, study, c.name), 9)}<title>{colLabel(t, study, c.name)}</title></text>)}
        {cs.map((c, j) => <text key={`b${j}`} x={60 + j * S + S / 2} y={k * S + 14} textAnchor="middle" className="sw-ax">{short(colLabel(t, study, c.name))}</text>)}
      </svg>
    </div>
  );
}
/** a name cut to fit beside its row (the left margin holds ~9 characters) or under its column (~14) */
const short = (s: string, n = 14) => (s.length > n ? `${s.slice(0, n - 1)}…` : s);

/** Which condition fails how often (among the sets on screen); a bar's click keeps the sets that fail it. */
function Broken({ study, group }: { study: Study; group?: string }) {
  const t = useT();
  const { cols, n, kept } = useRows(study, group);
  const a = study.answer!;
  const list = a.conditions.map((c, i) => {
    const m = cols.get(`#c${i}.margin`), p = cols.get(`#c${i}.passed`), need = c.needed ?? 0;
    let k = 0;
    for (let r = 0; r < n; r++) if (kept[r] && (need > 0 && p ? p.values[r] < need : m ? m.values[r] < 0 : false)) k++;
    return { i, label: c.label, k, margin: m };
  });
  if (!list.length) return <p className="empty-note">{t("swBrokenNone")}</p>;
  let shown = 0;
  for (let r = 0; r < n; r++) shown += kept[r];
  const max = Math.max(1, ...list.map((x) => x.k));
  const keepFailing = (x: (typeof list)[number]) => {
    if (!x.margin) return;
    const [lo] = extentOf(x.margin);
    useSweeps.getState().setFilter(x.margin.name, { kind: "ranges", ranges: [[Math.min(lo, -1e-9), -1e-9]] });
  };
  return (
    <div className="sw-broken" role="list">
      {list.map((x) => (
        <button key={x.i} role="listitem" className="sw-broken-row" onClick={() => keepFailing(x)} title={t("swBrokenKeep")}>
          <span className="sw-broken-label mono">{x.label}</span>
          <span className="sw-broken-bar"><i style={{ width: `${(x.k / max) * 100}%` }} /></span>
          <span className="sw-broken-n">{t("swBrokenN", { k: x.k.toLocaleString(), n: shown.toLocaleString() })}</span>
        </button>
      ))}
    </div>
  );
}


/** The lines in a pane: the study's axes, the same brush (a range on an axis filters everything). */
function LinesPane({ study, group }: { study: Study; group?: string }) {
  const t = useT();
  const st = useSweeps.getState();
  const { cols, n, kept, index } = useRows(study, group);
  const axes = shownAxes(study);
  const v = study.view;
  const scale = useMemo(() => (name: string) => scaleOf(study, name, cols.get(name)), [study, cols]);
  if (!axes.length) return <p className="empty-note">{t("swNoAxes")}</p>;
  const setOf = (r: number) => (v.mode === "runs" ? cols.get("#set")?.values[r] ?? r : index ? index[r] : r);
  // above the cap the lines are the outliers and the density is every run of the main plot: a pane of one group
  // cannot show every run of it - said, not drawn from the outliers alone (CLAUDE.md: no point left out of a picture)
  const runs = v.mode === "runs" ? study.answer?.runs : undefined;
  if (group && group !== "all" && (runs?.sampled || runs?.density)) return <p className="empty-note">{t("swPaneGroupAboveCap")}</p>;
  return (
    <ParallelPlot cols={cols} n={n} axes={axes} scaleOf={scale} reversed={v.reversed} colorBy={v.colorBy && cols.has(v.colorBy) ? v.colorBy : null}
      filters={ownFilters(study)} keep={kept} highlight={null} labelOf={(a) => colLabel(t, study, a)} height={280}
      density={runs?.density ?? null} keptTotal={runs?.density || runs?.sampled ? runs.kept : undefined}
      onPick={(r) => st.setView({ pinned: setOf(r) })} onFilter={(name, f) => st.setFilter(name, f)} onAxisMenu={() => {}}
      onMoveAxis={(name, to) => st.setAxes(reorderedAxes(study, name, to))} />
  );
}

/** A column against the sets' order (their order in the table: the order they were run in), with
 *  the best so far when the column is the goal. */
function History({ study, column, group }: { study: Study; column: string; group?: string }) {
  const t = useT();
  const { cols, n, kept } = useRows(study, group);
  const c = cols.get(column);
  const dir = column === "#goal" ? study.question.goal?.direction : undefined;
  // not every run on the page (All runs above the cap): every run from the server, every peak kept (FT6)
  const srv = useRunCharts(study, group, { history: { column, direction: dir } });
  if (!c || c.kind !== "num") return <p className="empty-note">{t("swPaneNeedsNumber")}</p>;
  if (srv.partial && !srv.data?.history) return <p className="empty-note">{t("swReading")}</p>;
  // the points to draw, by their place in the order (k) and value
  let pts: [number, number][], count: number, bestXY: [number, number][] = [];
  const sh = srv.data?.history;
  if (sh) {
    pts = sh.x.map((x, q) => [x, sh.y[q]]);
    count = sh.n;
    if (sh.bx && sh.by) bestXY = sh.bx.map((x, q) => [x, sh.by![q]]);
  } else {
    const rows: number[] = [];
    for (let r = 0; r < n; r++) if (kept[r] && Number.isFinite(c.values[r])) rows.push(r);
    pts = rows.map((r, k) => [k, c.values[r]]);
    count = rows.length;
    let best = NaN;
    if (dir) bestXY = rows.map((r, k) => { const v = c.values[r]; best = !Number.isFinite(best) || (dir === "max" ? v > best : v < best) ? v : best; return [k, best]; });
  }
  if (!count) return <p className="empty-note">{t("swNoSetsShown")}</p>;
  let lo = Infinity, hi = -Infinity;
  for (const [, v] of pts) if (Number.isFinite(v)) { lo = Math.min(lo, v); hi = Math.max(hi, v); }
  if (!(hi > lo)) { lo -= 0.5; hi += 0.5; }
  { const pad = (hi - lo) * 0.05; lo -= pad; hi += pad; }            // the points off the frame
  const X = (k: number) => HL + (count > 1 ? k / (count - 1) : 0.5) * (HW - HL - HR);
  const Y = (v: number) => HH - HB - ((v - lo) / (hi - lo)) * (HH - HB - HT);
  const bestPts = bestXY.map(([k, v]) => `${X(k)},${Y(v)}`);
  return (
    <svg ref={fitText} viewBox={`0 0 ${HW} ${HH}`} className="sw-chart" direction="ltr" role="img" aria-label={t("swPaneHistoryOf", { c: colLabel(t, study, column) })}>
      <AxisTicks lo={lo} hi={hi} y />
      <AxisTicks lo={1} hi={Math.max(2, count)} n={6} whole />
      <line x1={HL} y1={HH - HB} x2={HW - HR} y2={HH - HB} className="sw-ax-line" />
      <line x1={HL} y1={HT} x2={HL} y2={HH - HB} className="sw-ax-line" />
      {pts.map(([k, v], q) => <circle key={q} cx={X(k)} cy={Y(v)} r={2.5} fill={FAILS} />)}
      {bestPts.length > 0 && <polyline points={bestPts.join(" ")} fill="none" stroke={HOLDS} strokeWidth={2} className="sw-history-best" />}
      <text x={(HL + HW - HR) / 2} y={HH - 4} textAnchor="middle" className="sw-ax">{t("swHistoryX", { c: colLabel(t, study, column) })}</text>
    </svg>
  );
}

/** Up to four sets side by side - the marked ones (the table's ticks), else the best of the group -
 *  their parameters and results, the values that differ marked. */
function CompareSets({ study, group }: { study: Study; group?: string }) {
  const t = useT();
  const a = study.answer!;
  const { kept } = useRows(study, group);
  const v = study.view;
  const rank = a.sets.find((c) => c.name === "#rank")?.values;
  let sets = v.rerun.slice(0, 4);
  if (sets.length < 2 && v.mode === "sets") {
    const order = [...Array(kept.length).keys()].filter((r) => kept[r]).sort((x, y) => (rank ? (Number.isFinite(rank[x]) ? rank[x] : 1e9) - (Number.isFinite(rank[y]) ? rank[y] : 1e9) : x - y));
    sets = order.slice(0, 4);
  }
  if (sets.length < 2) return <p className="empty-note">{t("swCompareSetsPick")}</p>;
  const rows = a.sets.filter((c) => c.group === "param" || c.group === "goal" || c.name === "#holds" || (c.group === "condition" && c.part === "worst"));
  return (
    <div className="sw-table-wrap">
      <table className="sw-table sw-compare-sets">
        <thead><tr><th />{sets.map((s) => <th key={s} className="num">{t("swSetN", { n: s + 1 })}</th>)}</tr></thead>
        <tbody>
          {rows.map((c) => {
            const vals = sets.map((s) => labelOf(c, c.values[s]));
            const differ = new Set(vals).size > 1;
            return <tr key={c.name} className={differ ? "differs" : ""}><th>{colLabel(t, study, c.name)}</th>{vals.map((x, i) => <td key={i} className="num">{x}</td>)}</tr>;
          })}
        </tbody>
      </table>
      {v.rerun.length < 2 && <p className="hint">{t("swCompareSetsHint")}</p>}
    </div>
  );
}
