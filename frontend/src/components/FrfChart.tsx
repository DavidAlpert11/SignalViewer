import { runsDataKey } from "../values";
import { useEffect, useRef, useState } from "react";
import uPlot from "uplot";
import { api, latest, type FrfResult } from "../api";
import { useT } from "../i18n";
import { actions, TRACE_COLORS, useApp, type Plot } from "../store";
import { attachBoxZoom, axisStyle, boxZoomSelect, ink, tickValues, useSize, zoomRange, type BoxZoom } from "./chartUtil";
import { lineFactor } from "../presenter";

interface Props { plot: Plot; index: number; onLoading: (b: boolean) => void }

/** ANC C5: one part of the frequency response from `plot.frf.a` (input) to the plot's signal (output) - gain (dB),
 *  phase (deg) or coherence - against log frequency. The span is the one saved with the plot (the cursors or the
 *  view when it was made); absent, the time the two share. The server computes it (svcore/chain_freq.py). */
export default function FrfChart({ plot, index, onLoading }: Props) {
  const theme = useApp((s) => s.theme);
  const lf = useApp(lineFactor);
  const runs = useApp((s) => s.runs);
  const dataVersion = useApp((s) => s.dataVersion);
  const t = useT();
  const wrapRef = useRef<HTMLDivElement>(null);
  const uRef = useRef<uPlot | null>(null);
  const zoom = useRef<BoxZoom>({ x: null, y: null }).current;
  const size = useSize(wrapRef);
  const [res, setRes] = useState<FrfResult | null>(null);
  const frf = plot.frf!;
  const b = plot.signals[0]?.sig ?? "";
  const runsKey = runsDataKey(runs);

  useEffect(() => {
    if (!b) { setRes(null); return; }
    let off = false;
    onLoading(true);
    latest(`frf:${plot.id}`, () => api.frf(frf.a, b, frf.t0 ?? null, frf.t1 ?? null))
      .then((r) => { if (!off) setRes(r); })
      .catch((e) => { if (!off) { setRes(null); useApp.getState().toast({ kind: "error", text: String((e as Error).message) }); } })
      .finally(() => { if (!off) onLoading(false); });
    return () => { off = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [frf.a, b, frf.t0, frf.t1, dataVersion, runsKey]);

  const color = plot.signals[0]?.color ?? TRACE_COLORS[0];
  const width = plot.signals[0]?.width ?? 1.5;
  useEffect(() => {
    const host = wrapRef.current;
    uRef.current?.destroy();
    uRef.current = null;
    if (!host || res?.status !== "ok" || !res.f?.length || size.w < 50 || size.h < 50) return;
    const axis = axisStyle(theme);
    const ys = res[frf.part] ?? [];
    const data: uPlot.AlignedData = [res.f, ys.map((v) => (Number.isFinite(v) ? v : null))];
    const unit = frf.part === "gain" ? "dB" : frf.part === "phase" ? "°" : "γ²";
    const opts: uPlot.Options = {
      width: size.w, height: size.h,
      padding: [8, 12, 0, 4],
      legend: { show: false },
      cursor: { y: false, points: { size: 6 }, drag: { x: true, y: true, uni: 20, setScale: false } },
      scales: {
        x: { time: false, auto: true, distr: 3, range: zoomRange(zoom, "x", (mn, mx) => plot.xlim ?? [mn, mx]) },
        y: { auto: true, range: zoomRange(zoom, "y", (mn, mx) => plot.ylim
          ?? (frf.part === "coh" ? [0, 1.05] : uPlot.rangeNum(mn, mx, 0.1, true) as [number, number])) },
      },
      hooks: { setSelect: [boxZoomSelect(zoom)] },
      axes: [{ ...axis, size: 46, label: "Hz", labelSize: 14, labelGap: 2 },
        { ...axis, size: 60, values: tickValues, label: unit, labelSize: 14, labelGap: 2 }],
      series: [{}, { stroke: ink(color, theme), width: width * lf, points: { show: false } }],
    };
    const u = new uPlot(opts, data, host);
    uRef.current = u;
    const offZoom = attachBoxZoom(u, zoom, { logY: false });
    host.addEventListener("mousedown", () => actions.setActivePlot(index), true);
    return () => { offZoom(); u.destroy(); uRef.current = null; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [res, frf.part, color, width, theme, lf, size.w > 0 && size.h > 0, plot.xlim?.[0], plot.xlim?.[1], plot.ylim?.[0], plot.ylim?.[1]]);

  useEffect(() => { uRef.current?.setSize({ width: size.w, height: size.h }); }, [size]);
  const fs = res?.status === "ok" ? res.fs : undefined;
  return <>
    <div className="plot-canvas frf-canvas" ref={wrapRef} data-frf={res?.status ?? ""} data-points={res?.f?.length ?? 0} />
    {res && res.status !== "ok" && <div className="fft-grid-note">{t(res.status === "short" ? "ancFrfShort" : "ancFrfNoOverlap")}</div>}
    {fs !== undefined && frf.part !== "coh" && <div className="fft-grid-note" title={t("ancFrfCohHint")}>{t("ancFrfTrust")}</div>}
  </>;
}
