/* CMP-1 (owner, 2026-12-27: "when files are compared and one is pressed, should it show the difference at once?"): under the
   two lines Compare has just drawn, on the same time axis, their difference - the allowed band shaded, what leaves it in red.
   It lines up with the plot and follows its zoom (the trace of the times on screen is asked again: a spike stays a spike at any
   zoom), as TabBand does over the plots. What it shows is chosen by the press (ui.ts `compareDiff`), kept in no session. */
import { useEffect, useRef, useState } from "react";
import { api, latest, type CompareRow } from "../api";
import { useT } from "../i18n";
import { Icon } from "../icons";
import { activeTab, fileLabel, fileMark, useApp } from "../store";
import { signalUnit } from "../units";
import DiffChart from "./DiffChart";

export default function CompareBand() {
  const d = useApp((s) => s.compareDiff);
  // its plot is on the screen, and still shows what was pressed (Undo, another signal dropped on it: no longer)
  const plot = useApp((s) => (d ? activeTab(s.ws).plots.find((p) => p.id === d.plotId) : undefined));
  const here = !!d && !!plot && d.signals.every((id) => plot.signals.some((x) => x.sig === id));
  return here ? <Band key={d.plotId} /> : null;
}

function Band() {
  const t = useT();
  const d = useApp((s) => s.compareDiff)!;
  const runs = useApp((s) => s.runs);
  const dataVersion = useApp((s) => s.dataVersion);
  const view = useApp((s) => s.xViews[d.plotId]);
  const [rows, setRows] = useState<CompareRow[] | null>(null);
  const [box, setBox] = useState<{ left: number; width: number } | null>(null);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {                                   // where the plot's drawing area is
    const measure = () => {
      const el = ref.current, over = document.querySelector(`[data-plot="${d.plotId}"] .u-over`);
      if (!el || !over) return;
      const r = el.getBoundingClientRect(), o = over.getBoundingClientRect();
      const left = Math.round(o.left - r.left), width = Math.round(o.width);
      setBox((b) => (b && b.left === left && b.width === width ? b : { left, width }));
    };
    measure();
    const id = window.setInterval(measure, 400);
    window.addEventListener("resize", measure);
    return () => { window.clearInterval(id); window.removeEventListener("resize", measure); };
  }, [d.plotId]);
  const key = JSON.stringify([d.signals, d.baseline, d.alignment, d.tolerances, d.windows]);
  useEffect(() => {
    let gone = false;
    const h = window.setTimeout(async () => {
      try {
        const r = await latest(`cmpband:${d.plotId}`, () => api.compare(d.signals, d.baseline, d.alignment, d.tolerances, d.windows, Math.max(300, Math.round(box?.width ?? 800)), view));
        if (!gone) setRows(r.rows);
      } catch { if (!gone) setRows(null); }          // (the panel says why it cannot be compared)
    }, 80);
    return () => { gone = true; window.clearTimeout(h); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, view?.[0], view?.[1], dataVersion, Math.round((box?.width ?? 0) / 100)]);
  const color = (id: string) => fileMark(runs, id.split("/")[0])?.color ?? "var(--select)";
  return (
    <div className="cmp-band" ref={ref}>
      {rows && box && view && <DiffChart segment={false} unit={rows.length ? signalUnit(runs, rows[0].id) : null} wide={{ ...box, view }}
        traces={rows.filter((r) => r.trace).map((r) => ({ id: r.id, color: color(r.id), name: fileLabel(runs, r.id.split("/")[0]), trace: r.trace! }))} />}
      <button className="iconbtn sm cmp-band-close" title={t("close")} aria-label={`${t("close")}: ${t("diffTitle")}`} onClick={() => useApp.setState({ compareDiff: null })}><Icon.X width={12} height={12} /></button>
    </div>
  );
}
