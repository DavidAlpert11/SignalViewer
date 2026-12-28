import type { RunInfo } from "./api";
import { signalName } from "./pairs";
import { homeRecording, listRecordings, shortMade } from "./recordings";

/** A signal's name; a made signal's without the files its stored name holds (IV3: "x (run_b.csv)" is the same signal as
 *  "x" of file A - they pair across recordings by name). */
export const madeName = (runs: RunInfo[]) => {
  const nm = signalName(runs), made = new Map(runs.find((r) => r.format === "derived")?.signals.map((s) => [s.id, s]));
  return (id: string) => { const s = made.get(id); return s ? shortMade(runs, s) : nm(id); };
};

/** What each signal is called in the items and the results: its name without the unit, with its recording's tag when
 *  the selection spans two or more recordings ("Roll·A"). A dot would read as a group: shown as "·". */
export function quickLabels(ids: string[], runs: RunInfo[]): Map<string, string> {
  const nameOf = madeName(runs);
  const recs = new Map(listRecordings(runs).map((r) => [r.id, r]));
  const recOf = new Map(ids.map((id) => [id, homeRecording(runs, id)]));     // IV1: a made signal's too
  const tagged = new Set(recOf.values()).size > 1;
  return new Map(ids.map((id) => {
    const bare = nameOf(id).replace(/\s*\[[^\]]*\]$/, "").trim();
    const tag = tagged ? recs.get(recOf.get(id) ?? "")?.tag : "";
    return [id, tag ? `${bare}·${tag}` : bare];
  }));
}
