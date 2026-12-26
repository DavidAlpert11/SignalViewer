/* Whose is what stands on the screen. A person with two files open read one file's sentence under the other one's name
   (2026-12-25): the line, the strip, the tabs of a check, *Next* and the findings are of ONE recording - the one the tab in front is
   of - and say whose they are when more than one is open. */
import { recordingOf } from "./mapObjects";
import type { RunInfo } from "./api";
import type { CheckStep, Tab } from "./store/model";

/** The recording a tab is of: its first line's or object's own; what the app made is of the recording it was made from. */
export function tabRun(tab: Pick<Tab, "plots">, runs: RunInfo[]): string | null {
  const ids = tab.plots.flatMap((p) => [...(p.objects ?? []).map((o) => o.lat), ...p.signals.map((s) => s.sig)]).filter((x): x is string => !!x);
  for (const id of [...ids.filter((x) => !x.startsWith("derived/")), ...ids]) {
    const r = recordingOf(id, runs);
    if (r && r !== "derived" && runs.some((x) => x.id === r)) return r;
  }
  return null;
}
/** The tabs of one recording's check, by step (the first of each). */
export function stepsOf(tabs: Tab[], runs: RunInfo[], runId: string): Map<CheckStep, Tab> {
  const out = new Map<CheckStep, Tab>();
  for (const x of tabs) if (x.check && !out.has(x.check) && tabRun(x, runs) === runId) out.set(x.check, x);
  return out;
}
/** Recordings that are open (a joined one instead of its members). */
export const openRecordings = (runs: RunInfo[]): RunInfo[] => {
  const joined = new Set(runs.flatMap((r) => (r.format === "group" ? r.group?.members ?? [] : [])));
  return runs.filter((r) => r.format !== "derived" && !joined.has(r.id));
};
/** Whose a check's tab is, said on it when more than one recording is open; null: nothing to tell apart. */
export function tabOwner(tab: Tab, runs: RunInfo[]): RunInfo | null {
  if (!tab.check || openRecordings(runs).length < 2) return null;
  const id = tabRun(tab, runs);
  return runs.find((r) => r.id === id) ?? null;
}
