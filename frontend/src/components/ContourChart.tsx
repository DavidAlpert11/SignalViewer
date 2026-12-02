import { runsDataKey } from "../values";
import { useEffect, useState } from "react";
import { api, latest, type ContourGrid } from "../api";
import { signalName, useApp, type Plot } from "../store";
import ContourCanvas from "./ContourCanvas";

interface Props { plot: Plot; onLoading: (b: boolean) => void; emptyText: string }

/** TB4: filled contours of the plot's first three signals - X, Y and Z (Y and Z on X's samples) - over the stretch
 *  between the two cursors when they are on, else the whole recording; every sample counts (svcore/plotgrid.py). */
export default function ContourChart({ plot, onLoading, emptyText }: Props) {
  const theme = useApp((s) => s.theme);
  const lang = useApp((s) => s.lang);
  const runs = useApp((s) => s.runs);
  const cursor = useApp((s) => s.cursor);
  const dataVersion = useApp((s) => s.dataVersion);
  const [grid, setGrid] = useState<ContourGrid | null>(null);
  const [err, setErr] = useState("");
  const trio = plot.signals.slice(0, 3);
  const key = trio.map((s) => s.sig).join("|");
  const region = cursor.on && cursor.dual && cursor.t1 !== null && cursor.t2 !== null
    ? [Math.min(cursor.t1, cursor.t2), Math.max(cursor.t1, cursor.t2)] : null;
  const runsKey = runsDataKey(runs);
  useEffect(() => {
    if (trio.length < 3) { setGrid(null); setErr(""); return; }
    let off = false;
    const h = window.setTimeout(async () => {
      onLoading(true);
      try {
        const g = await latest(`contour:${plot.id}`, () => api.contour(trio[0].sig, trio[1].sig, trio[2].sig, region?.[0] ?? null, region?.[1] ?? null, plot.xyAlign ?? "linear"));
        if (!off) { setGrid(g); setErr(""); }
      } catch (e) {
        if (!off) { setGrid(null); setErr(String((e as Error).message)); }
      } finally { if (!off) onLoading(false); }
    }, region ? 200 : 60);
    return () => { off = true; window.clearTimeout(h); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, plot.xyAlign, region?.[0], region?.[1], dataVersion, runsKey]);
  if (trio.length < 3) return <div className="plot-empty">{emptyText}</div>;
  if (err) return <div className="plot-empty" role="alert">{err}</div>;
  if (!grid) return null;
  const name = (i: number) => trio[i].label || signalName(runs, trio[i].sig);
  return <ContourCanvas grid={grid} labels={[name(0), name(1), name(2)]} levels={plot.contourLevels ?? 10} theme={theme} lang={lang}
    className={region ? "contour-region" : undefined} />;
}
