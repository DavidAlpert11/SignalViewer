/* The changes of a recording's mode, for the map (its Tools' Events): a flight log says its own; any other recording's are
   the stretches of its phase signal - the one the strip over the plots shows (/api/runs/<id>/overview). Asked once for each
   version of the recording. */
import { api, type RunOverview } from "./api";
import { useApp } from "./store";

export interface ModeAt { t: number; name: string }

/** The modes in their order, each where it began. */
export const modesOf = (o: Pick<RunOverview, "phases">): ModeAt[] => o.phases.filter((p, i, all) => i === 0 || p.label !== all[i - 1].label).slice(0, 200).map((p) => ({ t: p.a, name: p.label }));

const asked = new Set<string>();
export async function loadRunModes(runId: string, version: string): Promise<void> {
  const key = `${runId}|${version}`;
  if (asked.has(key) || useApp.getState().runModes[runId]?.version === version) return;
  asked.add(key);
  try {
    const at = modesOf(await api.overview(runId));
    useApp.setState((s) => ({ runModes: { ...s.runModes, [runId]: { version, at } } }));
  } catch { /* the map stands without them */ } finally { asked.delete(key); }
}
