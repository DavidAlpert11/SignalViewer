/* A recording's own answer on the screen: its check's first tab, or the view a first file opens with. */
import { marked } from "./i18n/drawn";
import { api } from "./api";
import { translate } from "./i18n";
import { offerStart, openView } from "./smartStart";
import { actions, activeTab, fileLabel, tabHasContent, useApp } from "./store";
import { stepsOf } from "./tabRun";

const opening = new Set<string>();
/** Shows it: true when there is a view of it to show. */
export async function showRecording(runId: string): Promise<boolean> {
  const st = useApp.getState();
  const mine = stepsOf(st.ws.tabs, st.runs, runId);
  const first = mine.get("map") ?? [...mine.values()][0];
  if (first) { actions.switchTab(first.id); return true; }
  if (openView() !== "drawn" || opening.has(runId)) return false;
  opening.add(runId);
  try { await offerStart(runId, 1, true, true); } finally { opening.delete(runId); }
  return true;
}

/** A file opened beside others: over the views the app itself opened it brings its own answer; beside plots a person is building it
 *  only says it, and *Show it* brings it. */
export async function bringAnswer(runId: string): Promise<void> {
  if (openView() !== "drawn") return;
  const st = useApp.getState();
  const tab = activeTab(st.ws);
  if (tab.check || !tabHasContent(tab)) {
    // a long one is worked out first: said, or the screen goes on speaking of the other file and nothing seems to have opened
    const wait = window.setTimeout(() => { const s = useApp.getState(); if (s.runs.some((r) => r.id === runId)) s.toast({ kind: "info", key: `answer|${runId}`, ms: 8000, text: translate(s.lang, "raComing", { file: fileLabel(s.runs, runId) }) }); }, 1200);
    try { await showRecording(runId); } finally { window.clearTimeout(wait); }
    return;
  }
  const line = await api.runLine(runId, st.lang).catch(() => null);
  const now = useApp.getState();
  if (!line || !now.runs.some((r) => r.id === runId)) return;
  now.toast({ kind: "info", key: `answer|${runId}`, ms: 20000, text: marked`\u2068${fileLabel(now.runs, runId)}\u2069: ${line.short || line.head}`,
    action: { label: translate(now.lang, "raShow"), run: () => { void showRecording(runId); } } });
}
