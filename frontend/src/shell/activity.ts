/* SWP-1: whether somebody is at this page - a key or a pointer in the last hour. A page left open with nobody at it is not
   somebody: a round that waits for an answer (its first runs failed alike) is then stopped, not kept waiting for ever. */
export const HOUR_MS = 3600_000;
let last = Date.now();                                    // the page was just opened: somebody did that

export const touched = (now = Date.now()) => { last = now; };
export const someoneThere = (now = Date.now()) => now - last < HOUR_MS;

/** Listens for the keys and the pointer; returns how to stop. */
export function watchActivity(): () => void {
  const on = () => touched();
  const kinds = ["keydown", "pointerdown", "pointermove", "wheel"] as const;
  for (const k of kinds) window.addEventListener(k, on, { capture: true, passive: true });
  return () => { for (const k of kinds) window.removeEventListener(k, on, { capture: true }); };
}

/** The page is in sight: not minimised, not a tab behind another. (Tests have no page: it is.) */
export const inSight = (): boolean => typeof document === "undefined" || document.visibilityState !== "hidden";
