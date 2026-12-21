/* The Charts of All runs on every run (1.29, FT6). When the page has only some of the runs - above *most lines to
   draw*, a sample or a density picture - a chart's numbers (histogram counts, box statistics, correlations) and a
   scatter of every run (counted per cell, the sparse cells' runs one by one) come from the server
   (/api/sweep/run-charts); with every run on the page the charts work them out themselves, as before. */
import { useEffect, useRef, useState } from "react";
import { heavy } from "./api";
import { wireQuestion, type Study } from "./state";
import { colourSpec, describeStudy, type RunSelection } from "./selection";
import { maskOfKey } from "./groups";
import { scopeMask } from "./view";

/** TB4: a grid of z over x and y (z: base64 float32) */
interface WireGrid { x0: number; x1: number; y0: number; y1: number; nx: number; ny: number; z: string; zlo: number; zhi: number; points: number; cells: number; method: string }
interface BoxNumbers { q1: number; med: number; q3: number; lo: number; hi: number; n: number; out: number[] }
interface CellCounts { x: number[]; y: number[]; s: number[]; n: number[] }
interface RunCharts {
  kept: number; total: number; series: number;
  hist?: { lo: number; hi: number; bins: number; counts: number[][] };
  /** TB4: z over x and y on a grid of every kept run (z: base64 float32), or why not */
  contour?: (WireGrid & { edge?: WireGrid }) | { error: string };
  box?: (BoxNumbers | null)[]; boxRange?: [number, number];
  corr?: { columns: string[]; coef: (number | null)[][]; hists: number[][]; ranges: [number, number][];
    cells: ((CellCounts & { k: number; px: number[]; py: number[]; ps: number[] }) | null)[][] };
  history?: { n: number; x: number[]; y: number[]; bx?: number[]; by?: number[] };
  scatter?: CellCounts & { cells: [number, number]; cx: number[]; cy: number[];
    points: { x: number[]; y: number[]; s: number[]; size: (number | null)[] | null; c: (number | null)[] | null } };
}

/** Whether a chart of this study must ask the server: All runs, and not every run is on the page. */
const chartsPartial = (s: Study) => s.view.mode === "runs" && !!(s.answer?.runs?.sampled || s.answer?.runs?.density);

/** The brush and the sets a chart of a pane shows (the keep / exclude steps and hidden groups, its group). */
function chartSelection(s: Study, group?: string): RunSelection {
  const a = s.answer!, n = a.sets[0]?.values.length ?? 0;
  const scope = scopeMask(s), g = group && group !== "all" ? maskOfKey(a, s.view.groups ?? [], group, s.view.rerun) : null;
  let shown: Uint8Array | null = null;
  if (scope || g) {
    shown = new Uint8Array(n);
    for (let i = 0; i < n; i++) shown[i] = (!scope || scope[i]) && (!g || g[i]) ? 1 : 0;
  }
  return describeStudy(s, shown);
}

/** A pane's numbers from the server (null when the chart works them out itself, or while they are on their way -
 *  the previous answer is kept meanwhile, `fresh` false). */
export function useRunCharts(s: Study, group: string | undefined, ask: Record<string, unknown>): { data: RunCharts | null; fresh: boolean; partial: boolean } {
  const partial = chartsPartial(s);
  const body = partial ? { id: s.tableId, question: wireQuestion(s), ...chartSelection(s, group), colour: colourSpec(s), ...ask } : null;
  const key = body ? JSON.stringify(body) : "";
  const [got, setGot] = useState<{ key: string; data: RunCharts } | null>(null);
  const seq = useRef(0);
  useEffect(() => {
    if (!body || got?.key === key) return;
    const my = ++seq.current;
    const h = window.setTimeout(() => {
      heavy<RunCharts>("run-charts", body).then((d) => { if (my === seq.current) setGot({ key, data: d }); }).catch(() => { /* asked again on the next change */ });
    }, 150);
    return () => window.clearTimeout(h);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  return { data: partial ? got?.data ?? null : null, fresh: !!got && got.key === key, partial };
}
