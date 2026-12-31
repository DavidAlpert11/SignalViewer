/* CC4: what to do with the span between the two cursors - a note, What changed?, Where else - in one place:
   the plot's ⋯ menu and its right-click menu (the same lines). It was a bar of its own in the plot's head. */
import { unfold } from "./fewer";
import { actions, activeTab, onTimeAxis, rangeKey, useApp, type MenuItem, type Range } from "./store";
import { translate } from "./i18n";
import { momentText } from "./moment";
import { openWhatChanged } from "./investigation";
import { listRecordings } from "./recordings";
import { askWhereElse } from "./whereElse";

/** The span between the two cursors, ordered; null with fewer than two cursors or none between them. */
export function cursorSpan(): { a: number; b: number } | null {
  const c = useApp.getState().cursor;
  if (!c.on || !c.dual || c.t1 === null || c.t2 === null || c.t1 === c.t2) return null;
  return { a: Math.min(c.t1, c.t2), b: Math.max(c.t1, c.t2) };
}

/** ANB F8: the plot's lines (not states), and the two of them picked (Ctrl+clicked chips; else the plot's own two). */
function plotLines(plotId: string): { lines: string[]; two: string[] | null; one: string | null } {
  const st = useApp.getState();
  const plot = st.ws.tabs.flatMap((t) => t.plots).find((p) => p.id === plotId);
  const lines = plot ? plot.signals.filter((s) => !s.state).map((s) => s.sig) : [];
  const picked = Array.from(new Set(st.multi.filter((m) => m.plotId === plotId).map((m) => m.sig))).filter((x) => lines.includes(x));
  const pair = picked.length ? picked : lines;
  const one = st.selected?.plotId === plotId && lines.includes(st.selected.sig) ? st.selected.sig : lines[0] ?? null;
  return { lines, two: pair.length === 2 ? pair : null, one };
}

/** ANB F8: every time plot of the active tab shows the span itself (one zoom step each - Backspace goes back). */
export function zoomToSpan(a: number, b: number) {
  const tb = activeTab(useApp.getState().ws);
  const keys = new Set(tb.plots.filter((p) => onTimeAxis(p)).map((p) => rangeKey(tb, p)));
  const r: Range = [a, b];
  keys.forEach((k) => actions.setRange(k, r));
}

/** ANB F8: the line's step numbers (stepinfo) in the Inspector, unfolded, over the span. */
export function stepNumbers(plotId: string, sig: string) {
  unfold("step");
  useApp.setState({ selected: { plotId, sig }, multi: [], inspectorOpen: true, stepInfoFor: sig });
}

/** ANB F8 / F9: what the app already has, over the span (FFT and histogram read the span between the cursors
 *  themselves) - *Analyse the span ▸* of the menus, and the registry's span-* commands. */
export function spanAnalyseItems(plotId: string): MenuItem[] {
  const span = cursorSpan();
  if (!span) return [];
  const lang = useApp.getState().lang;
  const tr = (k: Parameters<typeof translate>[1]) => translate(lang, k);
  const { lines, two, one } = plotLines(plotId);
  const recs = listRecordings(useApp.getState().runs).length;
  return [
    { cmd: "span-fft", label: tr("anbSpanFft"), run: () => actions.addSignalsToOneNewPlot(lines, "fft"), disabled: !lines.length },
    { cmd: "span-hist", label: tr("anbSpanHist"), run: () => actions.addSignalsToOneNewPlot(lines, "hist"), disabled: !lines.length },
    { cmd: "span-xy", label: tr("anbSpanXy"), run: () => { if (two) actions.addSignalsToOneNewPlot(two, "xy"); }, disabled: !two, why: two ? undefined : tr("mnSpanXyWhy") },
    { cmd: "span-step", label: tr("anbSpanStep"), run: () => { if (one) stepNumbers(plotId, one); }, disabled: !one },
    { label: "", run: () => {}, sep: true },
    { cmd: "span-zoom", label: tr("anbSpanZoom"), run: () => zoomToSpan(span.a, span.b) },
    // ANB F9: Compare over the same span of every recording
    { cmd: "span-compare", label: tr("anbSpanCompare"), run: () => useApp.setState({ panel: "compare", compareOverSpan: true }), disabled: recs < 2,
      why: recs < 2 ? tr("need_twofiles") : undefined },
  ];
}

/** The span's lines, first in a time plot's menus - under a title with the span; without a span one greyed row says how
 *  to get one (DS2: a greyed item teaches). */
export function spanMenuItems(plotId: string, under?: string): MenuItem[] {
  const span = cursorSpan();
  const lang = useApp.getState().lang;
  const tr = (k: Parameters<typeof translate>[1], p?: Record<string, string | number>) => translate(lang, k, p);
  if (!span) return [{ cmd: "dual", label: tr("mnSpanTeach"), why: tr("mnSpanTeachWhy"), disabled: true, run: () => {} }, { label: "", run: () => {}, sep: true }];
  const n = (v: number) => momentText(v, lang);
  return [
    { label: tr("mnSpanHead", { a: n(span.a), b: n(span.b) }), run: () => {}, heading: true },
    { cmd: "span-note", label: `✎ ${tr("selNote")}`, run: () => actions.addNoteOnSpan() },
    { cmd: "span-changed", label: `? ${tr("selWhatChanged")}`, run: () => openWhatChanged(span) },
    { cmd: "span-similar", label: `⌕ ${tr("weAsk")}`, run: () => { askWhereElse(plotId, under); } },
    { cmd: "span-more", label: tr("mnSpanMore"), run: () => {}, items: spanAnalyseItems(plotId) },
    { label: "", run: () => {}, sep: true },
  ];
}
