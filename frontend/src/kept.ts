/* What was typed in a form of a side panel stays while another panel is looked at: the panels are taken off the screen, and a
   person sent by the form itself to the Data list came back to an empty form (2026-12-25). Until the page closes; a signal
   whose file was closed meanwhile is let go. */
import { useCallback, useState } from "react";
import { useApp } from "./store";

const kept = new Map<string, unknown>();

function alive<T>(v: T): T {
  const st = useApp.getState();
  const gone = (id: string) => /^[^/\s]+\/./.test(id) && !st.runs.some((r) => r.signals.some((s) => s.id === id));
  const walk = (x: unknown): unknown => (typeof x === "string" ? (gone(x) ? "" : x) : Array.isArray(x) ? x.map(walk) : x && typeof x === "object" ? Object.fromEntries(Object.entries(x).map(([k, y]) => [k, walk(y)])) : x);
  return walk(v) as T;
}

/** useState that remembers. `ids`: the value holds signal ids (checked when it comes back). */
export function useKept<T>(key: string, init: T, ids = false): [T, (v: T | ((was: T) => T)) => void] {
  const [v, set] = useState<T>(() => (kept.has(key) ? (ids ? alive(kept.get(key) as T) : kept.get(key) as T) : init));
  const put = useCallback((next: T | ((was: T) => T)) => set((was) => { const n = typeof next === "function" ? (next as (w: T) => T)(was) : next; kept.set(key, n); return n; }), [key]);
  return [v, put];
}
/** Written from outside a form that may not be on the screen (a question's "Compare" fills the form it opens). */
export const keep = (key: string, v: unknown) => { kept.set(key, v); };
