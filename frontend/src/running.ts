/* SWP-1: what runs in the background on this computer (backend svcore/launch/jobs.py) - asked for while the page is open,
   shown by the status bar's line (components/RunningInBackground) and the Runs page of the Sweeps area. The page only looks and says what the
   user wants; the rounds are processes of their own. */
import { create } from "zustand";
import { translate, type TKey } from "./i18n";
import { requestStudy } from "./sweeps/studyOpen";
import { showRunsPage, useRunsPage } from "./sweeps/runsPage";
import { notify } from "./sweeps/notify";
import { useApp } from "./store";

export type Priority = "first" | "normal" | "free";
export interface Job {
  id: string; study: string; name?: string; demo?: boolean; state?: "running" | "waiting" | "paused" | "stuck";
  round?: number; sent?: number; done?: number; failed?: number; left?: number; running?: number; ends_at?: number | null;
  at_once?: number | null; cores_per_run?: number; priority?: Priority; paused?: boolean;
  may?: number; shared?: boolean; here?: boolean; began?: number; first_round?: number; limit?: { rounds?: number; runs?: number; hours?: number } | null;
  how?: string; error?: string | null; ended_at?: number; unseen?: boolean; stopping?: boolean;
}
export interface Running { running: Job[]; ended: Job[]; computer: { cores: number; set: boolean; of: number }; used: number }

export interface RunLine { run_id: string; run_index: number; values: Record<string, unknown>; seconds: number | null; log: boolean; reason?: string }
export interface RunDetail { round: number; going: RunLine[]; failed: RunLine[] }

export const useRunning = create<{ data: Running | null }>(() => ({ data: null }));

const say = (key: TKey, vars?: Record<string, string | number>) => translate(useApp.getState().lang, key, vars);
export const nameOf = (j: Job): string => j.name || j.study.replace(/^.*[\\/]/, "").replace(/\.svstudy\.json$/i, "");
export const endedWhy = (j: Job): string => say(`rnwEnd_${j.how || "done"}` as TKey);

/** The list asked for, or changed (`to`: the address under /api/sweeps/ and what is said): every answer is the list. */
async function ask(to = "running", body?: unknown): Promise<Running> {
  const r = await fetch(`/api/sweeps/${to}`, body === undefined ? undefined : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const got = await r.json();
  if (!r.ok) throw new Error(String(got.detail ?? r.status));
  return got as Running;
}

let told = false;                               // what there is when the page opens is said once
export async function refreshRunning(): Promise<void> {
  let data: Running;
  try { data = await ask(); } catch { return; }          // (no server: the app says that itself)
  useRunning.setState({ data });
  if (!told) { told = true; announce(data); }
}

function announce({ running, ended }: Running): void {
  const toast = useApp.getState().toast;
  if (running.length === 1) {
    const j = running[0];
    toast({ kind: "info", key: "running", ms: 30000, text: say("rnwStillOne", { name: nameOf(j) }),
      action: { label: say("rnwShow"), run: () => { void showStudy(j, "next"); } },
      action2: { label: say("rnwStopAfter"), run: () => { void stopRun(j, false); } },
      action3: { label: say("rnwStopNow"), run: () => { void stopRun(j, true); } } });
  } else if (running.length) {
    toast({ kind: "info", key: "running", ms: 30000, text: say("rnwStillMany", { n: running.length }),
      action: { label: say("rnwShow"), run: () => openRuns() } });
  }
  const news = ended.filter((x) => x.unseen).map((x) => x.id);
  if (news.length) void ask("running/seen", { ids: news, keep: true }).catch(() => null);          // said once, not at every load of the page
  // what ended while no page was open
  for (const j of ended.filter((x) => x.unseen)) {
    toast({ kind: j.how === "error" || j.how === "died" ? "error" : "info", ms: 30000, text: say("rnwEndedNote", { name: nameOf(j), why: endedWhy(j) }),
      action: { label: say("rnwShowResults"), run: () => { void showStudy(j, "results"); } } });
  }
}

let timer = 0;
/** Asked every 10 s, and every 1.5 s while the Runs page is shown. */
export function watchRunning(): void {
  if (timer) return;
  let last = 0;
  const tick = () => {
    const now = Date.now();
    if (now - last < (useRunsPage.getState().on ? 1400 : 9500)) return;
    last = now;
    void refreshRunning();
  };
  timer = window.setInterval(tick, 1000);
  tick();
}

export function openRuns(): void {
  showRunsPage(true);
  useApp.setState({ area: "sweeps" });
  void refreshRunning();
}

/** A line opened: what runs in it now. null: it could not be asked (it is asked again). */
export async function runDetail(id: string): Promise<RunDetail | null> {
  try { const r = await fetch(`/api/sweeps/running/detail?id=${encodeURIComponent(id)}`); return r.ok ? await r.json() as RunDetail : null; }
  catch { return null; }
}
export async function runLog(j: Job, run: string): Promise<string> {
  try {
    const r = await fetch(`/api/sweeps/launcher/log?study_path=${encodeURIComponent(j.study)}&run_id=${encodeURIComponent(run)}`);
    const got = await r.json();
    return String(r.ok ? got.text : got.detail);
  } catch (e) { return (e as Error).message; }
}

let before: Promise<unknown> = Promise.resolve();
/** One after the other: a number left by a press on *Pause* is two changes, and the answer of the first must not cover the second's. */
async function act(to: string, body: unknown): Promise<void> {
  const mine = before.then(() => ask(to, body));
  before = mine.catch(() => null);
  try {
    const got = await mine;
    if (to.startsWith("running")) useRunning.setState({ data: got });
    else await refreshRunning();
  } catch (e) { notify((e as Error).message, "error"); void refreshRunning(); }
}
export const changeRun = (j: Job, what: { at_once?: number | null; cores_per_run?: number; priority?: Priority; paused?: boolean }) => act("running/set", { id: j.id, what });
export const computerCores = (cores: number | null) => act("running/cores", { cores });
export const dismissRun = (j: Job) => act("running/seen", { ids: [j.id] });
export const clearEnded = (ended: Job[]) => act("running/seen", { ids: ended.map((j) => j.id) });
export const stopRun = (j: Job, now: boolean) => act("loop", { study_path: j.study, action: now ? "stop_now" : "stop" });
export const goOnAnyway = (j: Job) => act("loop", { study_path: j.study, action: "go_on" });

const same = (a: string, b: string) => a.replace(/\\/g, "/").toLowerCase() === b.replace(/\\/g, "/").toLowerCase();
/** The study of a run opened on Run, or on Results. */
export async function showStudy(j: Job, step: "next" | "results"): Promise<void> {
  showRunsPage(false);
  const [{ showStudyTab, useStudyPanel }, { goFlow }] = await Promise.all([import("./sweeps/studyStore"), import("./sweeps/goFlow")]);
  if (same(useStudyPanel.getState().path, j.study)) useApp.setState({ area: "sweeps" });
  else requestStudy(j.study, !!j.demo);
  for (let i = 0; i < 150; i++) {               // the area may have to be loaded, and the study read
    await new Promise((f) => window.setTimeout(f, 100));
    if (useRunsPage.getState().on || useApp.getState().area !== "sweeps") return;       // gone elsewhere meanwhile: a click is never undone
    const p = useStudyPanel.getState();
    if (same(p.path, j.study) && p.study && !p.busy) {
      if (!j.demo) { showStudyTab(); goFlow(step); }
      return;
    }
  }
}
