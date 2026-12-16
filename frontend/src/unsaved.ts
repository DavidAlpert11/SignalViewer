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
export function askBeforeEnding(): Promise<boolean> {
  if (!isDirty()) { allowClose = true; return Promise.resolve(true); }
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
  // run.py: true = close now; false = the page asks first (and closes the window itself)
  (window as unknown as { __svCloseRequest: () => boolean }).__svCloseRequest = () => {
    if (allowClose || !isDirty()) return true;
    setCloseAsk(true);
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
