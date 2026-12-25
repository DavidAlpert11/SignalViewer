/* A recording's quaternion: found by what its four numbers are (backend/svcore/quats.py), asked about ONCE - which of the four is
   the scalar and which way it turns, with what in the recording shows it - and known everywhere after: the map's objects, the
   conversions' forms, the quick operations (all read Workspace.attDefs, as *Define a quaternion* writes it). */
import { api, type QuatFound, type RunInfo } from "./api";
import { useApp, type AttDef, type MapObject } from "./store";
import type { Candidate, DetRole } from "./objectDetect";
import { createVectorGroup } from "./frames";
import { hasOwnAttitude, recordingOf } from "./mapObjects";
import { defKey } from "./vectorSets";

const said = (names: string[]) => defKey(names);
/** The answer kept for these names holds for this file's quaternion: nothing in the file shows otherwise. */
const holds = (q: QuatFound, d: AttDef | undefined) => !!d && (q.by === null || (!!d.qlast === !!q.qlast && !!d.rev === !!q.rev));

/** The quaternions of these files that nobody defined yet and whose names do not say all: a question each (QuatAsk). */
export async function askQuaternions(runIds: string[]) {
  for (const id of runIds) {
    let got: QuatFound[];
    try { got = (await api.quaternions(id)).quaternions; } catch { continue; }
    if (!got.length || !useApp.getState().runs.some((r) => r.id === id)) continue;
    useApp.setState((s) => {
      // answered for these names in another file: asked again only where this one shows otherwise
      const open = got.filter((q) => !holds(q, s.ws.attDefs?.[said(q.names)]) && (q.scalarBy !== "names" || q.rev === true));
      return { quatFound: { ...s.quatFound, [id]: got }, quatAsk: [...s.quatAsk.filter((x) => x.runId !== id), ...open.map((q) => ({ runId: id, q }))] };
    });
  }
}

/** The recording's defined quaternion as w, x, y, z ids; `rev`: given reference -> body. Several: the one of `stem`, else none. */
export function definedQuat(run: Pick<RunInfo, "id" | "signals"> | undefined, stem?: string): { ids: string[]; rev: boolean; names: string[] } | null {
  const defs = useApp.getState().ws?.attDefs;
  if (!run || !defs) return null;
  const byName = new Map(run.signals.map((s) => [s.name.replace(/\s*\[(?!\d+\])[^\]]*\]\s*$/, "").trim(), s.id]));
  const all = Object.values(defs).filter((d) => d.kind === "quat" && d.order.length === 4 && d.order.every((n) => byName.has(n)));
  const first = (n: string) => n.split(/[._[]/)[0].toLowerCase();
  const d = all.length === 1 ? all[0] : all.find((x) => stem && first(x.order[0]) === first(stem));
  if (!d) return null;
  const ids = d.order.map((n) => byName.get(n)!);
  return { ids: d.qlast ? [ids[3], ids[0], ids[1], ids[2]] : ids, rev: !!d.rev, names: d.order };
}

/** Four signals w, x, y, z from body to reference: the recording's own, or - given the other way - made from them once. */
async function bodyToReference(q: { ids: string[]; rev: boolean; names: string[] }): Promise<string[]> {
  if (!q.rev) return q.ids;
  const made = useApp.getState().runs.find((r) => r.format === "derived")?.signals.filter((s) => s.op === "vector" && s.params?.fn === "attconv" && s.params?.rev === true && s.params?.out === "quat"
    && s.sources?.join() === q.ids.join()) ?? [];
  if (made.length >= 4) return [0, 1, 2, 3].map((k) => made.find((s) => s.params?.axis === k)!.id);
  return createVectorGroup(q.ids, { fn: "attconv", att: "quat", rev: true, out: "quat", unit: "deg" }, `${q.names[0].replace(/[_.[\s-]*\w\]?$/, "") || "q"}_b2r`, ["qw", "qx", "qy", "qz"]);
}

/** An object that has no angles of its own takes its recording's defined quaternion (the caller keeps what is given back). */
export async function withDefinedAttitude(o: MapObject, stem?: string): Promise<MapObject> {
  if (hasOwnAttitude(o) || o.aim) return o;
  const st = useApp.getState(), run = st.runs.find((r) => r.id === recordingOf(o.lat, st.runs)), q = definedQuat(run, stem ?? o.name);
  if (!q) return o;
  const [qw, qx, qy, qz] = await bodyToReference(q);
  const { attitudeSource: _was, ...rest } = o;
  return { ...rest, qw, qx, qy, qz };
}

/** A found object as the list shows it: with the quaternion defined for its recording when its own names give no attitude. */
export function candidateWithQuat(c: Candidate, runs: RunInfo[]): Candidate {
  if (c.attitude !== "none") return c;
  const q = definedQuat(runs.find((r) => r.id === c.runId), c.prefix || c.name);
  if (!q || q.rev) return c;                              // (given the other way: made when it is added)
  const picks = { ...c.picks };
  (["qw", "qx", "qy", "qz"] as DetRole[]).forEach((r, k) => { picks[r] = { id: q.ids[k], rule: "known", via: "" } as NonNullable<Candidate["picks"][DetRole]>; });
  return { ...c, picks, attitude: "quaternion", missing: c.missing.filter((m) => !["roll", "pitch", "yaw"].includes(m)) };
}

/** The answer: kept in the session for these names, and the recording's objects on every map turn by it - one Undo. */
export async function defineQuat(runId: string, names: string[], qlast: boolean, rev: boolean) {
  const st = useApp.getState();
  st.commit((ws) => { ws.attDefs = { ...(ws.attDefs ?? {}), [said(names)]: { kind: "quat", order: names, ...(qlast ? { qlast: true } : {}), ...(rev ? { rev: true } : {}) } }; return ws; });
  await answered(said(names), runId);
}
/** Every open file the answer holds for: asked no more, its objects turned by it (three runs of one simulation are one question). */
export async function answered(key: string, runId?: string) {
  const d = useApp.getState().ws.attDefs?.[key], mine = (id: string, q: QuatFound) => said(q.names) === key && (id === runId || holds(q, d));
  useApp.setState((s) => ({ quatAsk: s.quatAsk.filter((x) => !mine(x.runId, x.q)) }));
  for (const [id, qs] of Object.entries(useApp.getState().quatFound)) if (qs.some((q) => mine(id, q))) await applyDefined(id);
}
async function applyDefined(runId: string) {
  const st = useApp.getState(), now = new Map<string, MapObject>(), q = definedQuat(st.runs.find((r) => r.id === runId));
  if (!q) return;
  const mine = st.ws.tabs.flatMap((t) => t.plots).flatMap((p) => p.objects ?? []).filter((o) => !hasOwnAttitude(o) && !o.aim && recordingOf(o.lat, st.runs) === runId);
  // several objects of one recording: only the one the quaternion is named after - whose attitude it is else is not known
  const several = new Set(mine.map((o) => o.lat)).size > 1;
  for (const o of mine) if (!several || q.names[0].toLowerCase().startsWith(o.name.toLowerCase())) now.set(o.id, await withDefinedAttitude(o));
  if (!now.size) return;
  useApp.getState().commit((ws) => { for (const p of ws.tabs.flatMap((t) => t.plots)) if (p.objects) p.objects = p.objects.map((o) => now.get(o.id) ?? o); return ws; }, { join: true });
}
