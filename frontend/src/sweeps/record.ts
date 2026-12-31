/* Rule T1: a chosen few combinations run again with a recording (backend app/routes/sweeps_record.py, svcore/recorded.py). What
   makes the program record is asked once and kept on the study (launcher.record); the recordings are the study's own list.
   Nothing opens by itself. */
import { marked } from "../i18n/drawn";
import { useEffect, useState } from "react";
import { create } from "zustand";
import { call } from "./stillOpen";
import { dictionaries, type TFn, type TKey } from "../i18n";
import { confirmAsk } from "../components/Overlays";
import { openRecordings } from "../folderSummary";
import type { SetValues } from "./conclusion";
import { setSaid } from "./conclusion";
import { val } from "./conclusion";
import { notify } from "./notify";
import { setScreen } from "./screen";
import type { Study } from "./state";
import { editStudy, isUnsaved, lookAtFile, useStudyPanel } from "./studyStore";
import type { Study as StudyFile } from "./studyTypes";

export interface RecordHow { name?: string; value?: string | number; file?: string; words?: string[]; folder?: string; pattern?: string }
export interface RecordedFile { path: string; size: number; kind: string; opens: boolean; gone?: boolean }
interface Why { code: string; text: string; args?: Record<string, unknown>; [k: string]: unknown }
export interface Recorded { id: string; run: number; folder?: string; values: SetValues; scenario: SetValues; before: Record<string, number | null>; result?: Record<string, number | null>;
  same_as_before?: boolean | null; state: "waiting" | "running" | "done" | "failed" | "stopped"; reason?: Why | null; files?: RecordedFile[]; when?: string }
export interface RecordNow { /** false: the runs of *Why are they different?*, no recordings */ record?: boolean; running: boolean; count: number; done: number; failed: number; waiting: number; stopped: number; going: number; runs: Recorded[]; error: string; folder: string }
interface Status { now: RecordNow | null; record: RecordHow | null; recordings: Recorded[] }
interface Plan { count: number; many: boolean; refused: Why | null; record: RecordHow | null }
type Which = "worst" | "all";

const reqOf = () => { const c = useStudyPanel.getState(); return { study_path: c.path }; };
export const recordApi = {
  plan: (sets: SetValues[], scenarios: Which) => call<Plan>("/api/sweeps/record/plan", { ...reqOf(), study: useStudyPanel.getState().study, sets, scenarios }),
  start: (sets: SetValues[], scenarios: Which, many: boolean) => call<RecordNow>("/api/sweeps/record/start", { ...reqOf(), sets, scenarios, many }),
  status: () => call<Status>("/api/sweeps/record/status", reqOf()),
  stop: () => call<{ stopped: boolean }>("/api/sweeps/record/stop", reqOf()),
  file: (id: string, file: string) => call<{ study: StudyFile; record: RecordHow; found: string[]; one_name: boolean }>("/api/sweeps/record/file", { ...reqOf(), study: useStudyPanel.getState().study, id, file }),
};

/** Why it cannot, or what went wrong, in the page's language. */
export function whyText(t: TFn, w: Why | null | undefined): string {
  if (!w) return "";
  const key = [`rec_${w.code}`, `hx_check_${w.code}`, w.code.startsWith("start_") ? `rxWhy_${w.code}` : ""].find((x) => x in dictionaries.en);
  if (!key) return String(w.said ?? "") || w.text;
  const a = { ...w, ...(w.args ?? {}) } as Record<string, unknown>;
  if (typeof a.path === "string") a.program ??= a.path.split(/[\\/]/).pop();
  return t(key as TKey, Object.fromEntries(Object.entries(a).filter(([, v]) => typeof v === "string" || typeof v === "number").map(([k, v]) => [k, typeof v === "number" ? val(v) : marked`\u2068${v}\u2069`])));
}

export const recordHow = (s: StudyFile | null): RecordHow | null => {
  const r = s?.launcher?.record as RecordHow | undefined;
  return r && (r.name || r.words?.length) ? r : null;
};
export const setRecordHow = (r: RecordHow): void => editStudy((s) => { s.launcher = { ...(s.launcher ?? {}), record: r } as StudyFile["launcher"]; return s; });
const NO_RECORDINGS: Recorded[] = [];                       // one and the same: a store selector returns it
/** Every run made again with a recording, the failed ones too. */
export const triedOf = (s: StudyFile | null): Recorded[] => (Array.isArray(s?.recordings) ? (s.recordings as Recorded[]) : NO_RECORDINGS);
/** V3: a run that failed or was stopped is no recording. */
export const isRecording = (r: Recorded): boolean => r.state === "done";
let last: [Recorded[], Recorded[]] = [NO_RECORDINGS, NO_RECORDINGS];      // (a selector gives the same list for the same study)
export const recordingsOf = (s: StudyFile | null): Recorded[] => {
  const all = triedOf(s);
  if (last[0] !== all) last = [all, all.filter(isRecording)];
  return last[1];
};
const sameRun = (a: Recorded, b: Recorded) => setSaid(a.values) === setSaid(b.values) && setSaid(a.scenario ?? {}) === setSaid(b.scenario ?? {});
/** The list's rows: a run that failed stays in sight with its reason until the same one was recorded. */
export const listed = (rs: Recorded[]): Recorded[] => rs.filter((r) => (r.state !== "failed" && r.state !== "stopped") || !rs.some((x) => x.run > r.run && isRecording(x) && sameRun(x, r)));
const useStarted = create(() => ({ n: 0 }));               // V3: runs started while the list is on screen are followed too

/** The study's recordings as the disk has them, followed while some are being made. `on`: someone looks at them. */
export function useRecordings(on: boolean, again: number): Status | null {
  const path = useStudyPanel((s) => (s.open && !s.demo ? s.path : ""));
  const [got, setGot] = useState<Status | null>(null);
  const started = useStarted((s) => s.n), inFile = useStudyPanel((s) => triedOf(s.study).map((r) => r.id + r.state).join());
  useEffect(() => {
    if (!on || !path) return;
    let live = true, timer = 0, was = false;
    const ask = () => {
      recordApi.status().then((r) => {
        if (!live) return;
        setGot(r);
        if (r.now?.running) { was = true; timer = window.setTimeout(ask, 800); } else if (was) { was = false; void lookAtFile(); }
      }).catch(() => { if (live) timer = window.setTimeout(ask, 3000); });
    };
    ask();
    return () => { live = false; window.clearTimeout(timer); };
  }, [on, path, again, started, inFile]);
  return got;
}

/** Run these again with a recording: what makes the program record is asked first if it was not said, the study saved. */
export async function recordRuns(t: TFn, study: Study, sets: SetValues[], many: Which, saveFirst: () => Promise<boolean>): Promise<void> {
  if (!sets.length) return;
  if (!recordHow(useStudyPanel.getState().study)) { setScreen(study.tableId, { panel: "record", record: { sets, many } }); return; }
  if ((isUnsaved() || !useStudyPanel.getState().path) && !(await saveFirst())) return;
  const p = await recordApi.plan(sets, many);
  if (p.refused) { notify(whyText(t, p.refused), "error"); if (["no_record", "is_input", "not_sent"].includes(p.refused.code)) setScreen(study.tableId, { panel: "record", record: { sets, many } }); return; }
  if (p.many && !(await confirmAsk(t("rvRecordAgain"), t("rdMany_ask", { n: p.count }), t("rdMany_ok", { n: p.count })))) return;
  await recordApi.start(sets, many, p.many);
  useStarted.setState((s) => ({ n: s.n + 1 }));
  setScreen(study.tableId, { panel: "recordings", record: null });
}

/** A recording's file as a full path: kept relative to the study. */
export function fullPath(p: string): string {
  if (/^([a-z]:[\\/]|[\\/])/i.test(p)) return p;
  const at = useStudyPanel.getState().path, cut = Math.max(at.lastIndexOf("/"), at.lastIndexOf("\\"));
  return cut < 0 ? p : at.slice(0, cut + 1) + p;
}
export const fileOf = (r: Recorded): RecordedFile | null => r.files?.find((f) => f.opens && !f.gone) ?? null;
/** A recording's name in Recordings: its combination and the scenario it is of (V11). */
export const nameOf = (...parts: Record<string, unknown>[]): string => setSaid(Object.assign({}, ...parts));
/** Opened in Recordings, together; *Back to the study* waits there. */
export const openRecorded = (rs: Recorded[]): void => {
  const there = rs.filter(fileOf);
  void openRecordings(there.map((r) => fullPath(fileOf(r)!.path)), there.map((r) => nameOf(r.values, r.scenario ?? {})));
};
export const sizeText = (b: number): string => (b >= 1e6 ? `${(b / 1e6).toPrecision(3)} MB` : `${Math.max(1, Math.round(b / 1e3))} kB`);
