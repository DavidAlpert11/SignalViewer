/* CC4: what to do with the span between the two cursors - a note, Find similar, What changed? - in one place:
   the plot's ⋯ menu and its right-click menu (the same lines). It was a bar of its own in the plot's head. */
import { api } from "./api";
import { actions, activeTab, onTimeAxis, rangeKey, useApp, type MenuItem, type Range } from "./store";
import { translate } from "./i18n";
import { openWhatChanged } from "./investigation";
import { listRecordings } from "./recordings";

/** Each time plot's own guess from its drawn lines (TimeChart registers it), for when the server has no answer. */
export const spanFallback = new Map<string, (a: number, b: number) => void>();

/** The span between the two cursors, ordered; null with fewer than two cursors or none between them. */
function cursorSpan(): { a: number; b: number } | null {
  const c = useApp.getState().cursor;
  if (!c.on || !c.dual || c.t1 === null || c.t2 === null || c.t1 === c.t2) return null;
  return { a: Math.min(c.t1, c.t2), b: Math.max(c.t1, c.t2) };
}

/** "Find similar": a condition from the span. Of the signals on this tab's time plots, the one most unusual inside
 *  the span (the server reads each one's usual level before it) - not just this plot's first line, which is often
 *  not what the user marked. Without an answer: the plot's own guess (spanFallback). */
async function findSimilar(plotId: string): Promise<void> {
  const span = cursorSpan();
  if (!span) return;
  const tb = activeTab(useApp.getState().ws);
  const sigs = [...new Set(tb.plots.filter((p) => (p.mode ?? "time") === "time")
    .flatMap((p) => p.signals.filter((s) => !s.state).map((s) => s.sig)))];
  try {
    const s = await api.suggestCondition(span.a, span.b, sigs);
    if (s.id && s.text && s.name) {
      useApp.setState({ panel: "investigate", condEdit: { id: "new", draft: { name: `${s.name} ${s.up ? "↑" : "↓"}`, text: s.text } } });
      return;
    }
  } catch { /* the plot's own guess, below */ }
  const own = spanFallback.get(plotId);
  if (own) own(span.a, span.b);
  else useApp.setState({ panel: "investigate", condEdit: { id: "new", draft: {} } });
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
function stepNumbers(plotId: string, sig: string) {
  useApp.setState({ selected: { plotId, sig }, multi: [], inspectorOpen: true, stepInfoFor: sig });
}

/** The span's lines, first in a time plot's menus (none without a span). */
export function spanMenuItems(plotId: string): MenuItem[] {
  const span = cursorSpan();
  if (!span) return [];
  const lang = useApp.getState().lang;
  const tr = (k: Parameters<typeof translate>[1]) => translate(lang, k);
  const { lines, two, one } = plotLines(plotId);
  const recs = listRecordings(useApp.getState().runs).length;
  return [
    { label: `✎ ${tr("selNote")}`, run: () => actions.addNoteAtCursor() },
    { label: `⌕ ${tr("selFindSimilar")}`, run: () => { void findSimilar(plotId); } },
    { label: `? ${tr("selWhatChanged")}`, run: () => openWhatChanged(span) },
    // ANB F8: what the app already has, over the span (FFT and histogram read the span between the cursors themselves)
    { label: tr("anbSpanFft"), run: () => actions.addSignalsToOneNewPlot(lines, "fft"), disabled: !lines.length },
    { label: tr("anbSpanHist"), run: () => actions.addSignalsToOneNewPlot(lines, "hist"), disabled: !lines.length },
    { label: tr("anbSpanXy"), run: () => { if (two) actions.addSignalsToOneNewPlot(two, "xy"); }, disabled: !two },
    { label: tr("anbSpanStep"), run: () => { if (one) stepNumbers(plotId, one); }, disabled: !one },
    { label: tr("anbSpanZoom"), run: () => zoomToSpan(span.a, span.b) },
    // ANB F9: Compare over the same span of every recording
    ...(recs >= 2 ? [{ label: tr("anbSpanCompare"), run: () => useApp.setState({ panel: "compare", compareOverSpan: true }) }] : []),
    { label: "", run: () => {}, sep: true },
  ];
}
