/* W10: ask before closing with unsaved changes. The work is unsaved while the workspace's revision differs
   from the one last saved to / opened from a session file (store/slices/workspace.ts). Autosave stays: this
   only asks whether to keep the work in a session file too.

   - In a browser tab: the browser's own "Leave site?" question (beforeunload - a page cannot word it).
   - In the app's window (pywebview): run.py asks the page before the window closes (`__svCloseRequest`); the
     page shows Save / Don't save / Cancel and closes the window itself through /api/window/close. */
import { useApp } from "./store";

/** COH-7: unsaved work outside the Recordings workspace (the Sweeps area's study file), registered by its area when it
 *  loads - the close prompt counts it without pulling the area into the main bundle. */
interface OtherWork { dirty: () => boolean; save: () => Promise<boolean>; /** what is unsaved, in a sentence (the close prompt) */ what: () => string }
const others = new Set<OtherWork>();
let pushDirty = () => {};
export function registerWork(w: OtherWork): () => void {
  others.add(w);
  pushDirty();
  return () => { others.delete(w); pushDirty(); };
}
/** an area's own unsaved state changed: the window's copy follows */
export const workChanged = () => pushDirty();

const wsDirty = (s = useApp.getState()) => s.wsRev !== s.savedRev;
export const isDirty = (s = useApp.getState()) => s.askBeforeClose && (wsDirty(s) || [...others].some((o) => o.dirty()));

/** What the close prompt says is unsaved: the workspace, and each area's own work in its words. */
export const unsavedParts = () => ({ ws: wsDirty(), others: [...others].filter((o) => o.dirty()).map((o) => o.what()) });

/** Save everything unsaved: the workspace (with `saveWs`, its session file) and each area's own work; false when one
 *  was not saved (cancelled or failed) - the window stays open. */
export async function saveAll(saveWs: () => Promise<boolean>): Promise<boolean> {
  if (wsDirty() && !(await saveWs())) return false;
  for (const o of others) if (o.dirty() && !(await o.save())) return false;
  return true;
}

let allowClose = false;

/** U2: a round of runs in this app, before it closes: it goes on without the window (`keep`), is ended and goes on later
 *  (`stop`), or nothing closes (null). `ending`: the app itself ends (an update) - there is no going on without it. */
export interface RoundRunning { study: string; name: string; round: number; sent: number; done: number; left: number; ends_at?: number | null;
  /** it only waits to begin: until when, or for whom */ begin?: { at?: number; after?: string; name?: string } | null }
export const roundsAsk = { rounds: [] as RoundRunning[], ending: false, answer: null as ((a: "keep" | "stop" | null) => void) | null, listeners: new Set<() => void>() };
async function askRounds(ending: boolean): Promise<boolean> {
  if (roundsAsk.answer) return false;                          // asked already
  let rounds: RoundRunning[] = [];
  try { rounds = ((await (await fetch("/api/sweeps/rounds-running")).json()) as { rounds?: RoundRunning[] }).rounds ?? []; } catch { /* no server: nothing runs */ }
  // (one that only waits begins without the app: no question - but an update replaces the program it would run)
  if (!rounds.some((r) => ending || !r.begin)) return true;
  const show = () => { for (const f of roundsAsk.listeners) f(); };
  const a = await new Promise<"keep" | "stop" | null>((done) => { Object.assign(roundsAsk, { rounds, ending, answer: done }); show(); });
  if (a === "stop") { try { await fetch(`/api/sweeps/rounds-stop?waiting=${ending}`, { method: "POST" }); } catch { /* it closes all the same */ } }
  roundsAsk.answer = null;
  show();
  return a !== null;
}
/** what the window's close asks for; set by the dialog */
export const closeAsk = { open: false, listeners: new Set<() => void>(),
  /** UP4: set while askBeforeEnding waits - the prompt's answer goes there instead of closing the window */
  then: null as ((ok: boolean) => void) | null };

export function setCloseAsk(open: boolean): void {
  closeAsk.open = open;
  for (const f of closeAsk.listeners) f();
}

/** Close the app's window (the user chose) - nothing asks again. */
export async function closeNow(): Promise<void> {
  allowClose = true;
  try { await fetch("/api/window/close", { method: "POST" }); } catch { /* the browser tab: nothing to close */ }
}

/** UP4: something else than the window's close is about to end the app (an update): the same Save / Don't save /
 *  Cancel prompt first when work is unsaved. Resolves true once the work was saved or let go (nothing asks again on
 *  the close that follows), false on Cancel. */
export async function askBeforeEnding(): Promise<boolean> {
  if (!(await askRounds(true))) return false;
  if (!isDirty()) { allowClose = true; return true; }
  return new Promise((done) => {
    closeAsk.then = (ok) => { closeAsk.then = null; if (ok) allowClose = true; done(ok); };
    setCloseAsk(true);
  });
}

/** The prompt's answer: Save (saved) or Don't save - go on with what asked (the window's close, or `askBeforeEnding`). */
export function closeAnswered(): void {
  setCloseAsk(false);
  if (closeAsk.then) closeAsk.then(true);
  else void closeNow();
}

/** The prompt's Cancel: nothing ends. */
export function closeCancelled(): void {
  setCloseAsk(false);
  closeAsk.then?.(false);
}

export function installClosePrompt(): void {
  window.addEventListener("beforeunload", (e) => {
    if (allowClose || !isDirty()) return;
    e.preventDefault();
    e.returnValue = "";                                       // the old browsers' way to ask
  });
  // run.py: true = close now; false = the page asks first (and closes the window itself). In a browser tab nothing asks about a
  // round: it goes on in the server, which ends when the round has ended
  (window as unknown as { __svCloseRequest: () => boolean }).__svCloseRequest = () => {
    if (allowClose) return true;
    void askRounds(false).then((ok) => {                        // a round that runs first, then what is unsaved
      if (!ok) return;
      if (isDirty()) setCloseAsk(true); else void closeNow();
    });
    return false;
  };
  // the window keeps its own copy, so a close needs no round trip to the page while nothing is unsaved
  let last: boolean | null = null;
  pushDirty = () => {
    const d = isDirty();
    if (d === last) return;
    last = d;
    fetch("/api/window/dirty", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ dirty: d }) }).catch(() => {});
  };
  useApp.subscribe(() => pushDirty());
}
