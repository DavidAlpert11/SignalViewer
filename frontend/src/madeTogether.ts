/* Many made signals for one answer (Compare objects: 20 and more): each one put in the list by itself had every plot, every
   object's track and every small picture asked of the server again - the answer took a minute on a busy computer. Inside
   `together` the list waits, and everything is drawn once, when they are all there. */
import { api, type RunInfo } from "./api";
import { useApp } from "./store";

let deep = 0, held: RunInfo[] | null = null;
const told = new Set<(making: boolean) => void>();
/** Whoever draws all the time (a map on a computer with no graphics card) waits while they are made. */
export function whileMaking(f: (making: boolean) => void): () => void { told.add(f); return () => { told.delete(f); }; }
/** The open files with what was made, also what is not in the list yet. */
export const runsNow = (): RunInfo[] => held ?? useApp.getState().runs;
export const putRuns = (runs: RunInfo[]): void => { if (deep) held = runs; else useApp.setState({ runs }); };
export async function together<T>(f: () => Promise<T>): Promise<T> {
  const was = useApp.getState().runs;
  if (!deep++) told.forEach((f) => f(true));
  try { return await f(); } finally {
    if (!--deep) told.forEach((f) => f(false));
    if (!deep && held) {
      let runs: RunInfo[] = held;
      held = null;
      // (a file opened or closed meanwhile: the list as it is now)
      if (useApp.getState().runs !== was) runs = await api.listRuns().catch(() => runs);
      useApp.setState({ runs });
    }
  }
}
