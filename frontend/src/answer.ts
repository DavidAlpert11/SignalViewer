/* The answer drawn on the signal (LEAP C): which picture a plot shows, and opening it. One press opens the signal it is about - and the
   command it is judged against, quiet beside it - where it is seen; one Undo takes it back. The marks: answerPlaces.ts. */
import { api, type AnswerPage, type ChecksFile } from "./api";
import { plainWords } from "./i18n/drawn";
import { activeTab, tabHasContent, useApp } from "./store";
import { newPlotSignal } from "./store/selectors";
import { newTab, type Plot, type PlotSignal } from "./store/model";

const SAID = new Set(["head", "sub", "text", "tickText", "said"]);
/** The command under the answer: grey, so that one line is the subject. */
const QUIET = "#8B949E";

/** A recording judged by the checks file beside it; what came is kept for everyone who shows it. */
export async function judgeFile(runId: string, lang: string): Promise<ChecksFile> {
  const r = plainWords(await api.runChecksFile(runId, lang), SAID);
  if (useApp.getState().runs.some((x) => x.id === runId)) useApp.setState((s) => ({ checksOf: { ...s.checksOf, [runId]: { ...r, lang } } }));
  return r;
}

export interface Shown { runId: string; page: AnswerPage; at: number; of: number; signal: PlotSignal }
/** The picture a plot shows: that of its first key, while the signal it is about is on it. */
export function shownAnswer(plot: Pick<Plot, "answer" | "signals">, checksOf: Record<string, Pick<ChecksFile, "answers">>): Shown | null {
  if (!plot.answer?.length) return null;
  for (const s of plot.signals) {
    const runId = s.sig.slice(0, s.sig.indexOf("/")), pages = checksOf[runId]?.answers ?? [];
    const page = pages.find((p) => p.keys.includes(plot.answer![0])), like = pages.filter((p) => p.met === page?.met);
    if (page && `${runId}/${page.signal}` === s.sig) return { runId, page, at: like.indexOf(page), of: like.length, signal: s };
  }
  return null;
}
/** A value of the check as this plot shows it: the check's scale off, the plot's on. */
export const asPlotted = (page: AnswerPage, s: Pick<PlotSignal, "scale" | "offset">) => (v: number) => ((v - page.offset) / page.scale) * s.scale + s.offset;

/** Opens a picture: in place of the picture in front, on the empty tab in front, else on a tab of its own. */
export function openAnswer(runId: string, page: AnswerPage): void {
  const st = useApp.getState();
  const has = (name: string | null) => !!name && st.runs.some((r) => r.id === runId && r.signals.some((x) => x.id === `${runId}/${name}`));
  if (!has(page.signal)) return;
  st.commit((ws) => {
    const t = newTab(ws.tabs.length + 1), p = t.plots[0], now = ws.tabs.findIndex((x) => x.id === ws.activeTab);
    if (has(page.ref) && page.ref !== page.signal) p.signals.push({ ...newPlotSignal(`${runId}/${page.ref}`, ws), color: QUIET, colorSet: true, width: 1.5, lineStyle: "solid", state: undefined });
    p.signals.push({ ...newPlotSignal(`${runId}/${page.signal}`, ws), scale: page.scale, offset: page.offset, ...(page.unit ? { label: `${page.signal.replace(/\s*\[[^\]]*\]$/, "")} [${page.unit}]` } : {}), width: 2, state: undefined });
    p.xlim = page.view;
    p.answer = page.keys;
    t.name = page.signal;
    const here = ws.tabs[now];
    // a tab of its own id: the zoom that was in the one it stands for is there again after Undo
    if (here && (!tabHasContent(here) || here.plots.some((x) => x.answer))) ws.tabs[now] = t; else ws.tabs.push(t);
    ws.activeTab = t.id;
    return ws;
  });
}
/** The next picture of what was not met (of what was met, from one of those), or the one before. */
export function stepAnswer(by: 1 | -1): void {
  const st = useApp.getState(), s = activeTab(st.ws).plots.map((p) => shownAnswer(p, st.checksOf)).find(Boolean);
  if (s) openAnswer(s.runId, st.checksOf[s.runId].answers!.filter((p) => p.met === s.page.met)[(s.at + by + s.of) % s.of]);
}
/** The marks off, the plot stays. */
export function closeAnswer(): void {
  useApp.getState().commit((ws) => { activeTab(ws).plots.forEach((p) => { delete p.answer; }); return ws; });
}
