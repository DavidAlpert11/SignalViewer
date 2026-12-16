/* MR8 (docs/dev/contracts_up_mr.md §4): *On which recordings? / How?* - the one question every automation that binds
   a file asks when two or more recordings are open (templates, Quick look, the objects / spectrum / effort tabs, the
   commanded / measured pairs). One recording: no question. The dialog (components/WhichRecordingsDialog.tsx) answers
   through the module-level resolver below; the last answer is offered first for the rest of the app's session. */
import type { RunInfo } from "./api";
import { setpointPairs } from "./desired";
import { translate } from "./i18n";
import { listRecordings, recordingOf, type Recording } from "./recordings";
import { actions, activeTab, signalName, useApp } from "./store";

export interface RecordingChoice { recordings: string[]; layout: "tabs" | "together" }

let pending: ((c: RecordingChoice | null) => void) | null = null;

/** Ask on which recordings (ids of listRecordings) and how. `candidates` defaults to every open recording; with one or
 *  none it resolves at once, without a dialog. Cancel gives null. */
export function askRecordings(o: { preselect?: string; candidates?: string[] } = {}): Promise<RecordingChoice | null> {
  const candidates = o.candidates ?? listRecordings(useApp.getState().runs).map((r) => r.id);
  if (candidates.length <= 1) return Promise.resolve({ recordings: candidates, layout: "tabs" });
  pending?.(null);                       // a question still open (another automation asked meanwhile) is cancelled
  return new Promise((resolve) => {
    pending = resolve;
    useApp.setState({ whichRec: { ...(o.preselect ? { preselect: o.preselect } : {}), candidates } });
  });
}

/** The dialog's answer (null: cancelled); a real answer is remembered for the session. */
export function answerRecordings(c: RecordingChoice | null) {
  const p = pending;
  pending = null;
  useApp.setState({ whichRec: null, ...(c && c.recordings.length ? { whichRecLast: c } : {}) });
  p?.(c && c.recordings.length ? c : null);
}

/** How a recording is named in a tab ("Attitude · A"): its tag, else its label. */
export function recordingTag(rec: Pick<Recording, "tag" | "label"> | undefined): string {
  return rec ? rec.tag || rec.label : "";
}

/** "This one" when the question was not started from a recording: the preselected one, else the active tab's, else
 *  the first candidate. */
export function thisRecording(runs: RunInfo[], candidates: string[], preselect?: string): string {
  const pre = preselect ? recordingOf(runs, preselect) : null;
  if (pre && candidates.includes(pre)) return pre;
  const tab = activeTab(useApp.getState().ws);
  const shown = tab.plots.flatMap((p) => p.signals.map((s) => recordingOf(runs, s.sig))).find((r) => r && candidates.includes(r));
  return shown ?? candidates[0];
}

/** The dialog's first state: preselected (started from a recording's menu) - that one; else the last answer when its
 *  recordings are still candidates; else this one. The layout is the last answer's. */
export function initialChoice(runs: RunInfo[], candidates: string[], preselect: string | undefined, last: RecordingChoice | null):
  { mode: "this" | "chosen" | "all"; picked: string[]; layout: RecordingChoice["layout"] } {
  const layout = last?.layout ?? "tabs";
  const one = thisRecording(runs, candidates, preselect);
  if (preselect || !last) return { mode: "this", picked: [one], layout };
  const kept = last.recordings.filter((r) => candidates.includes(r));
  if (!kept.length) return { mode: "this", picked: [one], layout };
  if (kept.length === candidates.length && kept.length > 1) return { mode: "all", picked: kept, layout };
  return kept.length === 1 ? { mode: "this", picked: kept, layout } : { mode: "chosen", picked: kept, layout };
}

/** The recordings a dialog state stands for, in listRecordings' order. */
export function chosenOf(mode: "this" | "chosen" | "all", picked: string[], candidates: string[], one: string): string[] {
  if (mode === "all") return candidates;
  if (mode === "this") return [one];
  return candidates.filter((c) => picked.includes(c));
}

/* ------------------------------------------------------------------ the commanded / measured pairs */
/** The pairs of one recording (its own run: a joined recording's group run holds every part's signals). */
function pairsOfRec(runs: RunInfo[], id: string) {
  const run = runs.find((r) => r.id === id);
  return run ? setpointPairs(run.signals.filter((s) => !s.labels).map((s) => s.id)) : [];
}

/** P / MR8: the commanded / measured pairs (a file's *Found in this file ▸*, Ctrl+K) - on which recordings and how,
 *  when two or more have pairs: a tab for each (*Commanded / measured · A*) or one tab with every recording's lines
 *  in each pair's plot. One Undo. Started from a file: that recording is preselected. */
export async function plotPairsAsked(runId?: string): Promise<number> {
  const st = useApp.getState();
  const recs = listRecordings(st.runs);
  const cands = recs.filter((r) => pairsOfRec(st.runs, r.id).length).map((r) => r.id);
  if (cands.length < 2) return actions.plotSetpointPairs(cands[0] ?? runId);     // one (or none: it says so) - as before
  const ch = await askRecordings({ ...(runId ? { preselect: runId } : {}), candidates: cands });
  if (!ch) return 0;
  const runs = useApp.getState().runs;
  const L = useApp.getState().lang;
  const tabName = translate(L, "spPairsTab");
  const leaf = (id: string) => signalName(runs, id, false);
  if (ch.recordings.length === 1) return actions.plotSetpointPairs(ch.recordings[0]);
  if (ch.layout === "tabs") {
    const tabs = ch.recordings.map((id) => ({ name: `${tabName} · ${recordingTag(recs.find((r) => r.id === id))}`,
      plots: pairsOfRec(runs, id).map((p) => ({ title: leaf(p.measured), ids: [p.measured, p.setpoint] })) }));
    actions.plotTabs(tabs);
    return tabs.reduce((n, x) => n + x.plots.length, 0);
  }
  // together: one plot per pair (by name), each recording's measured value and its setpoint in it
  const plots: { title: string; ids: string[] }[] = [];
  for (const id of ch.recordings) {
    for (const p of pairsOfRec(runs, id)) {
      const title = leaf(p.measured);
      const into = plots.find((x) => x.title === title) ?? (plots.push({ title, ids: [] }), plots[plots.length - 1]);
      into.ids.push(p.measured, p.setpoint);
    }
  }
  actions.plotTabs([{ name: tabName, plots }]);
  return plots.length;
}
