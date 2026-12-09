import { runsDataKey } from "../values";
import { useEffect, useRef, useState } from "react";
import uPlot from "uplot";
import { api, latest, type HistSeries } from "../api";
import { fmtNum, useT } from "../i18n";
import { actions, useApp, type Plot } from "../store";
import { attachBoxZoom, axisStyle, boxZoomSelect, ink, tickValues, useSize, zoomRange, type BoxZoom } from "./chartUtil";

interface Props { plot: Plot; index: number; onLoading: (b: boolean) => void; onStats: (s: Record<string, string>) => void }

/** A colour with transparency (the bars of several signals overlap). */
function alpha(c: string, a: number): string {
  const m = /^#([0-9a-f]{6})$/i.exec(c);
  if (!m) return c;
  const n = parseInt(m[1], 16);
  return `rgba(${n >> 16},${(n >> 8) & 255},${n & 255},${a})`;
}

/* TB3 (owner, 2026-12-02: "a histogram - in Recordings too"): how the values of each signal are spread - every sample
   between the two cursors when they are on (as the FFT), else of the whole signal, counted by the server on one set
   of bins for all the plot's signals (svcore/plotgrid.py), so their bars compare. Bars overlap with transparency;
   counts or % of each signal's samples (the plot's header). Drag = zoom, double-click = everything. */
export default function HistChart({ plot, index, onLoading, onStats }: Props) {
  const theme = useApp((s) => s.theme);
  const runs = useApp((s) => s.runs);
  const lang = useApp((s) => s.lang);
  const cursor = useApp((s) => s.cursor);
  const dataVersion = useApp((s) => s.dataVersion);
  const t = useT();
  const wrapRef = useRef<HTMLDivElement>(null);
  const uRef = useRef<uPlot | null>(null);
  const zoom = useRef<BoxZoom>({ x: null, y: null }).current;
  const size = useSize(wrapRef);
  const [data, setData] = useState<{ edges: Float64Array; series: HistSeries[] } | null>(null);
  const ids = plot.signals.map((s) => s.sig);
  const idKey = ids.join("|");
  const region = cursor.on && cursor.dual && cursor.t1 !== null && cursor.t2 !== null
    ? [Math.min(cursor.t1, cursor.t2), Math.max(cursor.t1, cursor.t2)] : null;
  const runsKey = runsDataKey(runs);

  useEffect(() => {
    if (!ids.length) { setData(null); onStats({}); return; }
    let off = false;
    const h = window.setTimeout(async () => {
      onLoading(true);
      try {
        const r = await latest(`hist:${plot.id}`, () => api.hist(ids, region?.[0] ?? null, region?.[1] ?? null, plot.histBins ?? null));
        if (off) return;
        setData(r.edges.length ? r : null);

      } catch (e) {
        if (!off) { setData(null); useApp.getState().toast({ kind: "error", text: String((e as Error).message) }); }
      } finally { if (!off) onLoading(false); }
    }, region ? 200 : 60);
    return () => { off = true; window.clearTimeout(h); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [idKey, plot.histBins, region?.[0], region?.[1], dataVersion, runsKey]);
  // the legend's value: mean ± standard deviation, and how many samples (written again on a language switch)
  useEffect(() => {
    const n = (s: HistSeries) => `n=${s.n.toLocaleString(lang === "he" ? "he-IL" : "en-US")}`;
    // a state signal's mean of codes means nothing: only how many samples
    const isState = (id: string) => !!runs.flatMap((r) => r.signals).find((x) => x.id === id)?.labels;
    onStats(Object.fromEntries((data?.series ?? []).map((s) => [s.id, s.mean === null ? "" : isState(s.id) ? n(s) :
      `${fmtNum(s.mean, lang, 4)} ± ${fmtNum(s.std ?? 0, lang, 3)} · ${n(s)}`])));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [data, lang]);

  const styleKey = plot.signals.map((s) => `${s.sig}:${s.color}:${s.width}`).join("|");
  useEffect(() => {
    const host = wrapRef.current;
    uRef.current?.destroy();
    uRef.current = null;
    if (!host || !data || size.w < 50 || size.h < 50) return;
    const rows = plot.signals.map((ps) => ({ ps, d: data.series.find((s) => s.id === ps.sig) })).filter((r) => r.d);
    if (!rows.length) return;
    const pct = plot.histNorm === "pct";
    const x = Array.from(data.edges);
    // a stepped line through the edges: the last count repeated so the last bar has its right side
    const ys = rows.map(({ d }) => {
      const k = pct ? 100 / Math.max(1, d!.n) : 1;
      const c = Array.from(d!.counts, (v) => v * k);
      return [...c, c[c.length - 1] ?? 0];
    });
    const axis = axisStyle(theme);
    // a state signal's bars sit on its codes: the tick that is a code reads as the state's name
    const names: Record<string, string> = {};
    for (const ps of plot.signals) {
      const lb = runs.flatMap((r) => r.signals).find((x) => x.id === ps.sig)?.labels;
      if (lb) Object.assign(names, lb);
    }
    const xTicks = (u: uPlot, splits: number[]) => tickValues(u, splits).map((s, i) => names[String(splits[i])] ?? s);
    const many = rows.length > 1;
    const opts: uPlot.Options = {
      width: size.w, height: size.h,
      padding: [8, 12, 0, 4],
      legend: { show: false },
      cursor: { y: false, points: { show: false }, drag: { x: true, y: true, uni: 20, setScale: false } },
      scales: {
        x: { time: false, auto: true, range: zoomRange(zoom, "x", (mn, mx) => plot.xlim ?? [mn, mx]) },
        y: { auto: true, range: zoomRange(zoom, "y", (_mn, mx) => plot.ylim ?? [0, mx > 0 ? mx * 1.05 : 1]) },
      },
      hooks: { setSelect: [boxZoomSelect(zoom)] },
      axes: [{ ...axis, size: 46, values: xTicks }, { ...axis, size: 60, values: tickValues, label: pct ? "%" : t("histCount"), labelSize: 14, labelGap: 2 }],
      series: [{}, ...rows.map(({ ps }) => ({
        stroke: ink(ps.color, theme), width: Math.max(1, ps.width - 0.5), fill: alpha(ink(ps.color, theme), many ? 0.3 : 0.5),
        paths: uPlot.paths.stepped!({ align: 1 }), points: { show: false } }))],
    };
    const u = new uPlot(opts, [x, ...ys] as uPlot.AlignedData, host);
    uRef.current = u;
    const off = attachBoxZoom(u, zoom);
    host.addEventListener("mousedown", () => actions.setActivePlot(index), true);
    return () => { off(); u.destroy(); uRef.current = null; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [data, size.w > 0 && size.h > 0, theme, styleKey, plot.histNorm, plot.xlim?.[0], plot.xlim?.[1], plot.ylim?.[0], plot.ylim?.[1]]);

  useEffect(() => { uRef.current?.setSize({ width: size.w, height: size.h }); }, [size]);
  return <div className="plot-canvas hist-canvas" ref={wrapRef} data-bins={data ? data.edges.length - 1 : undefined} />;
}
