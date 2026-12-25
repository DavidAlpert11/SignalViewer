/* The workspace: everything the user arranges (tabs, plots, signal styling, notes). Every change goes
   through `commit`, which records it for Undo / Redo - the ONE way to change it (CLAUDE.md). */
import type { StoreApi } from "zustand";
import { clone, initialWorkspace, type Workspace } from "../model";
import type { Toast } from "../types";
import type { AppState } from "../state";

/** Toasts whose action undoes the LAST workspace change go away with the next change / undo / redo. */
const dropWsUndo = (ts: Toast[]) => (ts.some((t) => t.undoesWs) ? ts.filter((t) => !t.undoesWs) : ts);

/** UAT: the workspace a change left, and how to undo that change when bringing back the workspace before it is not
 *  enough (closing a file: Undo opens it again - files.ts closeRun). Undo runs it instead, whenever it gets back there. */
export const undoHooks = new WeakMap<Workspace, () => void>();

/* W10: every workspace a commit makes gets the next revision number; undo / redo bring back the revision
   of the workspace they restore. `savedRev` is the revision last saved to (or opened from) a session file:
   the work is unsaved while they differ - and saved again when Undo returns to that very workspace. */
let lastRev = 0;
/** NC2-B: told of each Undo / Redo - what a step changed on the server goes with it (madeHistory.ts) */
export const wsSteps: { moved?: (from: Workspace, to: Workspace, undo: boolean) => void } = {};
const revOf = new WeakMap<Workspace, number>();
const rev = (ws: Workspace) => revOf.get(ws) ?? 0;

export interface WorkspaceSlice {
  ws: Workspace;
  past: Workspace[];
  future: Workspace[];
  /** W10: the revision of `ws` and the one last saved / opened */
  wsRev: number;
  savedRev: number;
  /** join: part of the step just made (one Undo takes both back) - e.g. the condition a made signal brings along */
  commit: (fn: (ws: Workspace) => Workspace, opts?: { join?: boolean; /** a step also when the workspace is the same: something beside it changed (madeHistory.ts) */ force?: boolean }) => void;
  undo: () => void;
  redo: () => void;
  /** W10: the workspace as it is now is in a session file (saved, or just opened) */
  markSaved: () => void;
}

export const workspaceSlice = (set: StoreApi<AppState>["setState"], get: StoreApi<AppState>["getState"]): WorkspaceSlice => ({
  ws: initialWorkspace(),
  past: [],
  future: [],
  wsRev: 0,
  savedRev: 0,

  commit: (fn, opts) => {
    const prev = get().ws;
    const next = fn(clone(prev));
    if (!opts?.force && JSON.stringify(next) === JSON.stringify(prev)) return;
    revOf.set(prev, get().wsRev);
    revOf.set(next, ++lastRev);
    const past = opts?.join && get().past.length ? get().past : [...get().past.slice(-99), prev];
    set({ ws: next, wsRev: lastRev, past, future: [], toasts: dropWsUndo(get().toasts) });
  },
  undo: () => {
    const { past, ws, future } = get();
    // UAT: a change that a plain Undo cannot take back (a closed file - its data left the server): its own undo
    const own = undoHooks.get(ws);
    if (own) { undoHooks.delete(ws); set({ toasts: dropWsUndo(get().toasts) }); own(); return; }
    if (!past.length) return;
    revOf.set(ws, get().wsRev);
    const back = past[past.length - 1];
    set({ ws: back, wsRev: rev(back), past: past.slice(0, -1), future: [ws, ...future], toasts: dropWsUndo(get().toasts) });
    wsSteps.moved?.(ws, back, true);
  },
  redo: () => {
    const { past, ws, future } = get();
    if (!future.length) return;
    revOf.set(ws, get().wsRev);
    set({ ws: future[0], wsRev: rev(future[0]), future: future.slice(1), past: [...past, ws], toasts: dropWsUndo(get().toasts) });
    wsSteps.moved?.(ws, future[0], false);
  },
  markSaved: () => set({ savedRev: get().wsRev }),
});
