/* ANC C4 / C5: what two chosen signals offer beside the arithmetic of quickOps.ts - how much one follows the
 * other (cross-correlation, svcore/firstchange.lag) and the frequency response from one to the other
 * (svcore/chain_freq.frequency_response). The span: between the cursors, else what the plot shows, else all. */
import { api } from "./api";
import { momentText } from "./moment";
import { copyText } from "./errorReport";
import { fmtNum, translate } from "./i18n";
import { actions, activeTab, signalName, useApp, type MenuItem } from "./store";
import { exportRange, pageLabel } from "./plotSpec";
import { addTextToReport, metaOf } from "./reportDoc";
import { editInPlace } from "./transforms";
import { quickLabels } from "./quickLabels";

type Key = Parameters<typeof translate>[1];

/** The span the two are judged over: the cursors, else the plot's view (plotId, else the active plot); null = all. */
export function pairSpan(plotId?: string): [number, number] | null {
  const st = useApp.getState();
  const tab = activeTab(st.ws);
  const plot = (plotId && st.ws.tabs.flatMap((t) => t.plots).find((p) => p.id === plotId)) || tab.plots[tab.active] || tab.plots[0];
  const owner = st.ws.tabs.find((t) => t.plots.some((p) => p.id === plot?.id)) ?? tab;
  return plot ? exportRange(owner, plot) : null;
}

/** C4: "B follows A by 0.18 s (r = 0.93)" in a toast, with Shift B by it (B's change gets dt = -lag; its Undo in the
 *  toast that follows) and Copy. */
export async function delayAndCorrelation(a: string, b: string, plotId?: string) {
  const st = useApp.getState();
  const L = st.lang;
  const tr = (k: Key, p?: Record<string, string | number>) => translate(L, k, p);
  const span = pairSpan(plotId);
  const r = await api.lag(a, b, span?.[0] ?? -1e12, span?.[1] ?? 1e12);
  const na = signalName(st.runs, a, false), nb = signalName(st.runs, b, false);
  if (r.status !== "ok" || r.lag === undefined || r.r === undefined) {
    st.toast({ kind: "error", text: tr(r.status === "flat" ? "ancLagFlat" : r.status === "short" ? "ancLagShort" : "ancLagNoOverlap", { a: na, b: nb }) });
    return r;
  }
  const lag = r.lag;
  const s = fmtNum(Math.abs(lag), L, 3);
  const rr = fmtNum(r.r, L, 2);
  let text = Math.abs(lag) < (r.resolution ?? 0) / 2 || lag === 0 ? tr("ancLagSame", { a: na, b: nb, r: rr })
    : tr(lag > 0 ? "ancLagFollows" : "ancLagLeads", { a: na, b: nb, s, r: rr });
  if (r.weak) text += ` · ${tr("ancLagWeak")}`;
  if (r.ambiguous) text += ` · ${tr("ancLagAmbiguous")}`;
  const canShift = lag !== 0 && !b.startsWith("derived/");
  st.toast({ kind: "info", text, ms: 12000,
    ...(canShift ? { action: { label: tr("ancLagShift", { b: nb }), run: () => { editInPlace([b], { dt: -lag }).catch(fail); } } } : {}),
    action2: { label: tr("ancLagCopy"), run: () => { void copyText(text); } },
    action3: { label: tr("rdAddResult"), run: () => addTextToReport(delaySentence(a, b, r, span)) } });
  return r;
}

/** RP (1.58): the delay said in the report's language, the lines named as its legends name them (the recording's tag
 *  and name with two or more open) and the span it was judged over - a sentence of the report's text. */
export function delaySentence(a: string, b: string, r: { lag?: number; r?: number; resolution?: number; weak?: boolean; ambiguous?: boolean },
  span: [number, number] | null): string {
  const st = useApp.getState();
  const L = metaOf(st.ws, st.lang).lang;
  const tr = (k: Key, p?: Record<string, string | number>) => translate(L, k, p);
  const na = pageLabel(st.runs, a), nb = pageLabel(st.runs, b), lag = r.lag ?? 0, rr = fmtNum(r.r ?? 0, L, 2);
  let text = Math.abs(lag) < (r.resolution ?? 0) / 2 || lag === 0 ? tr("ancLagSame", { a: na, b: nb, r: rr })
    : tr(lag > 0 ? "ancLagFollows" : "ancLagLeads", { a: na, b: nb, s: fmtNum(Math.abs(lag), L, 3), r: rr });
  if (span) text += ` - ${tr("rdDelaySpan", { a: momentText(span[0], L, 4), b: momentText(span[1], L, 4) })}`;
  if (r.weak) text += ` · ${tr("ancLagWeak")}`;
  if (r.ambiguous) text += ` · ${tr("ancLagAmbiguous")}`;
  return `${text}.`;
}

/** C5: a new tab with the frequency response A -> B: gain (dB), phase (deg) and coherence against log frequency -
 *  three spectrum plots of B that carry `frf` (FrfChart draws them; pages and pictures too, app/report.py). */
export function frequencyResponse(a: string, b: string, plotId?: string) {
  const st = useApp.getState();
  const tr = (k: Key, p?: Record<string, string | number>) => translate(st.lang, k, p);
  const span = pairSpan(plotId);
  const lab = quickLabels([a, b], st.runs), na = lab.get(a)!, nb = lab.get(b)!;   // WC: "Roll·A", as the quick operations name them
  const frf = (part: "gain" | "phase" | "coh") => ({ frf: { a, part, ...(span ? { t0: span[0], t1: span[1] } : {}) } });
  actions.addTabOfPlots(tr("ancFrfTab", { a: na, b: nb }), [
    { ids: [b], mode: "fft", title: tr("ancFrfGainTitle", { a: na, b: nb }), patch: frf("gain") },
    { ids: [b], mode: "fft", title: tr("ancFrfPhaseTitle", { a: na, b: nb }), patch: frf("phase") },
    { ids: [b], mode: "fft", title: tr("ancFrfCohTitle", { a: na, b: nb }), patch: frf("coh") },
  ]);
}

const fail = (e: unknown) => useApp.getState().toast({ kind: "error", text: String((e as Error).message) });

/** The two items for two chosen signals (A = the first chosen, B = the second). */
export function pairOpItems(a: string, b: string, plotId?: string): MenuItem[] {
  const st = useApp.getState();
  const tr = (k: Key, p?: Record<string, string | number>) => translate(st.lang, k, p);
  const lab = quickLabels([a, b], st.runs), na = lab.get(a)!, nb = lab.get(b)!;   // WC: "Roll·A", as the quick operations name them
  return [
    { cmd: "sel-delay", label: tr("ancLagItem"), title: tr("ancLagItemHint", { a: na, b: nb }), run: () => { delayAndCorrelation(a, b, plotId).catch(fail); } },
    { cmd: "sel-frf", label: tr("ancFrfItem", { a: na, b: nb }), title: tr("ancFrfItemHint"), run: () => frequencyResponse(a, b, plotId) },
  ];
}
