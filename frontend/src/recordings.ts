/* MR (docs/dev/contracts_up_mr.md §3): a RECORDING is one run as the user sees it - a data file, or files joined into one
   (RG: the backend lists the joined one as a run of format "group" with group.members; its files stay open too). */
import type { RunInfo } from "./api";
import { runLabels } from "./names";

export interface Recording { id: string; tag: string; color: string; label: string;
  runIds: string[];   // every run id whose signals belong to it: [id], or [groupId, ...members]
  members: string[];  // its files: [id], or the group's members
  joined: boolean }

export function listRecordings(runs: RunInfo[]): Recording[] {
  const inGroup = new Set(runs.flatMap((r) => (r.format === "group" ? r.group?.members ?? [] : [])));
  const labels = runLabels(runs);
  return runs.filter((r) => r.format !== "derived" && !inGroup.has(r.id)).map((r) => {
    const members = r.format === "group" ? r.group?.members ?? [] : [r.id];
    return { id: r.id, tag: r.tag ?? "", color: r.color ?? "", label: labels.get(r.id) ?? r.name,
      runIds: r.format === "group" ? [r.id, ...members] : [r.id], members, joined: r.format === "group" };
  });
}

/** The recording a run id or signal id ("<runId>/<name>") belongs to; null for derived signals and unknown runs. */
export function recordingOf(runs: RunInfo[], runOrSig: string): string | null {
  const rid = runOrSig.split("/")[0];
  const r = runs.find((x) => x.id === rid);
  if (!r || r.format === "derived") return null;
  return runs.find((x) => x.format === "group" && x.group?.members.includes(rid))?.id ?? rid;
}

/** The distinct recordings of these signal ids, in listRecordings' order. */
export function recordingsOf(runs: RunInfo[], sigs: string[]): string[] {
  const got = new Set(sigs.map((s) => recordingOf(runs, s)));
  return listRecordings(runs).map((r) => r.id).filter((id) => got.has(id));
}
