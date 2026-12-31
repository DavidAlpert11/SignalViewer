/* SWP-1: what runs in the background on this computer (backend svcore/launch/jobs.py) - asked for while the page is open,
   shown by the status bar's line (components/RunningInBackground) and the Runs page of the Sweeps area. The page only looks and says what the
   user wants; the rounds are processes of their own. */
import { create } from "zustand";
import { translate, type TKey } from "./i18n";
import { inSight } from "./shell/activity";
import { requestStudy } from "./sweeps/studyOpen";
import { showRunsPage, useRunsPage } from "./sweeps/runsPage";
import { notify } from "./sweeps/notify";
import { useApp } from "./store";
import type { FarView } from "./far";

export type Priority = "first" | "normal" | "free";
export interface Begins { at?: number; after?: string; name?: string }
export interface Job {
  id: string; study: string; name?: string; demo?: boolean; state?: "running" | "waiting" | "paused" | "stuck" | "begins";
  /** it waits: until a time, or for another study to end; `after`: it began when that one ended, and how */ begin?: Begins | null; after?: { name: string; how: string } | null;
  round?: number; sent?: number; done?: number; failed?: number; left?: number; running?: number; ends_at?: number | null;
  at_once?: number | null; cores_per_run?: number; priority?: Priority; paused?: boolean;
  may?: number | null; shared?: boolean; /** why it may have fewer than its number */ capped?: "shared" | "cores" | "most" | null; here?: boolean; began?: number; first_round?: number; limit?: { rounds?: number; runs?: number; hours?: number } | null;
  how?: string; /** it looked for a whole front */ front?: boolean; error?: string | null; ended_at?: number; unseen?: boolean; stopping?: boolean; action?: string;
  /** the system was asked to say its end, said it, or could not */ system?: "asked" | "shown" | "not";
  /** it waited, and its folder was moved or deleted */ gone?: boolean;
  /** the user's command at its end went wrong: it took too long, or how it ended */ command_said?: { late?: number; code?: number; text?: string; /** Windows: the path could not be given */ no_path?: boolean };
}
export interface Running { running: Job[]; ended: Job[]; computer: { cores: number; set: boolean; of: number; /** a notice of the system when a study ends with no page in sight */ tell: boolean; /** the user's own command then */ command: string }; used: number;
  /** the other computers of the list, and what was started on them from here (far.ts) */ computers?: FarView[] }

export interface RunLine { run_id: string; run_index: number; values: Record<string, unknown>; seconds: number | null; log: boolean; reason?: string }
export interface RunDetail { round: number; going: RunLine[]; failed: RunLine[] }

export const useRunning = create<{ data: Running | null }>(() => ({ data: null }));

const say = (key: TKey, vars?: Record<string, string | number>) => translate(useApp.getState().lang, key, vars);
export const nameOf = (j: Job): string => j.name || j.study.replace(/^.*[\\/]/, "").replace(/\.svstudy\.json$/i, "");
export const endedWhy = (j: Job): string => say(`rnwEnd_${j.how === "converged" && j.front ? "converged_front" : j.how || "done"}` as TKey);
/** Why fewer may go at once than the number typed, said beside it. "": nothing holds it, or it is not known. */
export const heldWords = (j: Job, cores: number): string => {
  if (!j.here || j.may == null || !j.capped) return "";
  const per = j.cores_per_run ?? 1;
  if (j.capped === "cores") return per > 1 ? say("rnwByCoresPer", { n: j.may, cores, per }) : say("rnwByCores", { n: j.may, cores });
  return say(j.capped === "shared" ? "rnwShared" : "rnwByMost", { n: j.may });
};
/** Why one that waited did not begin. */
export const notBegun = (j: Job): string => say(j.gone ? "rnwNotBegunGone" : "rnwNotBegunDied");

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
  try { data = await ask(`running?lang=${useApp.getState().lang}&visible=${inSight()}`); } catch { return; }          // (no server: the app says that itself)
  if (!told && inSight()) { told = true; stillRuns(data); }
  took(data);
}

let stillOf: string[] = [];                     // what the notice *Still running* is about
let looked: Running | null = null;              // the list as somebody saw it last: with what is still to be told in `running`
/** The list as it is now, and what ended since it was last in sight said - once, and in sight only. */
function took(data: Running): void {
  useRunning.setState({ data });
  // *Still running in the background* is said only while it is
  const st = useApp.getState();
  if (stillOf.length && stillOf.every((id) => !data.running.some((x) => x.id === id))) {
    stillOf = [];
    st.toasts.filter((x) => x.key === "running").forEach((x) => st.dismiss(x.id));
  }
  if (!inSight()) return;
  const first = !looked, ended = endedSince(looked, data);
  const later = ended.filter((x) => bySystem(x));
  looked = { ...data, running: [...data.running, ...later] };
  const news = ended.filter((x) => x.system !== "shown" && !later.includes(x));
  if (news.length) void sayEnded(news, first);
}
/** The system is saying it this moment: looked at again when it has answered (it has 20 s for it). */
export const bySystem = (j: Job, now = Date.now() / 1000): boolean => j.system === "asked" && now - (j.ended_at ?? 0) < 30;

/** What ended and was not told yet: while no page was open (the first look), or since the last look. */
export function endedSince(was: Running | null, now: Running): Job[] {
  if (!was) return now.ended.filter((x) => x.unseen);
  const ran = new Set([...was.running, ...runsOf(was)].map((x) => x.id));
  return [...now.ended, ...(now.computers ?? []).flatMap((c) => c.ended as Job[])].filter((x) => ran.has(x.id) || newer(was, x));
}
/** A short round begins and ends between two looks: nobody saw it run. */
const newer = (was: Running, x: Job): boolean => !!x.unseen && !was.ended.some((y) => y.id === x.id && y.ended_at === x.ended_at);
/** What runs on the other computers. */
export const runsOf = (d: Running): Job[] => (d.computers ?? []).flatMap((c) => c.running as Job[]);

function stillRuns({ running: all }: Running): void {
  const running = all.filter((x) => !x.begin);              // (one that waits to begin: the status line says it)
  const toast = useApp.getState().toast;
  stillOf = running.map((x) => x.id);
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
}

async function sayEnded(news: Job[], first: boolean): Promise<void> {
  const toast = useApp.getState().toast;
  const unseen = news.filter((x) => x.unseen).map((x) => x.id);
  if (unseen.length) void ask("running/seen", { ids: unseen, keep: true }).catch(() => null);          // said once, not at every load of the page
  // seen to end: the study in hand says it itself while it is on the screen, and who pressed Stop knows
  const hand = first || useApp.getState().area !== "sweeps" ? "" : (await import("./sweeps/studyStore")).useStudyPanel.getState().path;
  for (const j of news.filter((x) => first || (x.how !== "stopped" && !same(x.study, hand)))) {
    toast({ kind: j.how === "error" || j.how === "died" || j.how === "not_begun" ? "error" : "info", ms: 30000, text: j.how === "not_begun" ? `\u2068${nameOf(j)}\u2069: ${notBegun(j)}` : say("rnwEndedNote", { name: nameOf(j), why: endedWhy(j) }),
      action: j.how === "not_begun" ? { label: say("rnwOpen"), run: openRuns } : { label: say("rnwShowResults"), run: () => { void showStudy(j, "results"); } } });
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
  document.addEventListener("visibilitychange", () => { if (inSight()) { last = 0; tick(); } });          // back in sight: at once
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
/** What ran in the last 30 days, the newest first; null: it could not be asked. */
export interface Ran { id: string; study: string; name?: string; began?: number; ended_at: number; how?: string; error?: string; action?: string; runs?: number; failed_runs?: number; rounds?: number; best?: string; /** no combination met the limits */ none_met?: boolean; front?: boolean }
export async function whatRan(): Promise<Ran[] | null> {
  try { const r = await fetch("/api/sweeps/running/history"); return r.ok ? ((await r.json()) as { history: Ran[] }).history : null; } catch { return null; }
}
/** Those with every word in their name or folder. */
export function ranWith(ran: Ran[], words: string): Ran[] {
  const ask = words.toLowerCase().split(/\s+/).filter(Boolean);
  return ran.filter((x) => { const text = `${x.name ?? ""} ${x.study}`.toLowerCase(); return ask.every((w) => text.includes(w)); });
}
/** Opened, when its file is still there; else said. */
export async function openRan(x: Ran): Promise<void> {
  let there = true;
  try { there = ((await (await fetch(`/api/sweeps/running/there?id=${encodeURIComponent(x.id)}`)).json()) as { there: boolean }).there; } catch { /* opening it says it */ }
  if (there) await showStudy(x, "results");
  else notify(say("rnwRanGone", { path: `\u2066${x.study}\u2069` }), "error");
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
    if (to.startsWith("running")) took(got);
    else await refreshRunning();
  } catch (e) { notify((e as Error).message, "error"); void refreshRunning(); }
}
export const changeRun = (j: Job, what: { at_once?: number | null; cores_per_run?: number; priority?: Priority; paused?: boolean }) => act("running/set", { id: j.id, what });
export const computerCores = (cores: number | null) => act("running/cores", { cores });
export const whenEnds = (what: { tell?: boolean; command?: string }) => act("running/told", what);
export const dismissRun = (j: Job) => act("running/seen", { ids: [j.id] });
export const clearEnded = (ended: Job[]) => act("running/seen", { ids: ended.map((j) => j.id) });
export const stopRun = (j: Job, now: boolean) => act("loop", { study_path: j.study, action: now ? "stop_now" : "stop" });
/** One that waits to begin: now, or not at all. */
export const beginNow = (j: Job) => act("running/set", { id: j.id, what: { begin: "now" } });
export const takeBack = (j: Job) => act("running/set", { id: j.id, what: { begin: "never" } });
/** One that waited and did not begin: pressed again, now. */
export const startAgain = (j: Job) => act("loop", { study_path: j.study, action: j.action === "run" ? "run" : "next" });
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
