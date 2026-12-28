/* XY-1 (owner, 2026-12-27): positions in metres that nothing places on the Earth - a simulation's x / y, a local NED - on a plain ground squared
   in metres (components/mapGrid.ts), and all of them moved to the real map together once somebody says where that ground is. On the plain
   ground a position is measured from latitude 0, longitude 0, where the map's projection is true to the metre (`ref_lat` 0, `ref_lon` 0: what the
   server knows such a track by, app/scene3d.py nowhere). */
import { api, type SignalInfo } from "./api";
import { createFrameGroup, frameGroupName } from "./frames";
import { translate } from "./i18n";
import { putRuns } from "./madeTogether";
import { angleUnitOf, trackRequest } from "./mapObjects";
import { objectSources } from "./objectAdd";
import type { Candidate, PosKind, RolePick } from "./objectDetect";
import { useApp, type MapObject, type Plot } from "./store";

/** In metres from a start nobody said where it is. */
export const isUnplaced = (c: Pick<Candidate, "pos" | "origin" | "badUnit">) => (c.pos === "ned" || c.pos === "enu") && !c.origin && !c.badUnit;
/** Can a map show them on a plain ground: it is one, or it is empty (a thing with a place and a thing without one are on no map together). */
export const canBePlain = (plot: Pick<Plot, "ground" | "objects"> | undefined) => plot?.ground === "grid" || !plot?.objects?.length;
const HERE: [number, number, number] = [0, 0, 0];

const ZERO = "0 * v0";
/** The height of what has none: made once for each pair, as its position needs three. */
export async function noHeight(xId: string, name: string): Promise<string> {
  const made = useApp.getState().runs.find((r) => r.format === "derived")?.signals.find((s) => isNoHeight(s) && s.sources?.[0] === xId);
  if (made) return made.id;
  const r = await api.createDerived("expr", [xId], { expr: ZERO, text: "0 * x" }, `${name}.${translate(useApp.getState().lang, "flatHeight")}`.replace(/\//g, "∕"), "m");
  putRuns(r.runs);
  return r.id;
}
export const isNoHeight = (s: Pick<SignalInfo, "op" | "params"> | undefined) => s?.op === "expr" && s.params?.expr === ZERO;

/** A candidate as it stands on the plain ground. `turned`: its x is north and its y east (or, where the names said so, not). */
export async function onPlainGround(c: Candidate, turned: boolean): Promise<Candidate> {
  const pos: PosKind = turned ? (c.pos === "ned" ? "enu" : "ned") : c.pos;
  const pz: RolePick = c.picks.pz ?? { ...c.picks.px!, role: "pz", id: await noHeight(c.picks.px!.id, c.name) };
  return { ...c, pos, picks: { ...c.picks, pz }, origin: { at: HERE, via: "", rule: "site" } };
}

/** The plain ground's own coordinates of a place on it (m): to the right and up. */
export const plainXY = (lat: number, lon: number) => ({ x: (lon * Math.PI * 6378137) / 180, y: (lat * Math.PI * 6335439.327) / 180 });

/** An axis of a position turned with its ground: `north`: where the ground's up points, degrees clockwise from north. */
export function turnedAxes(pos: "ned" | "enu", north: number): [string, string] {
  const c = String(Math.cos((north * Math.PI) / 180)), s = String(Math.sin((north * Math.PI) / 180));
  return pos === "enu" ? [`v0 * (${c}) + v1 * (${s})`, `v1 * (${c}) - v0 * (${s})`] : [`v0 * (${c}) - v1 * (${s})`, `v0 * (${s}) + v1 * (${c})`];
}

/** Everything on a plain ground put on the real map: where its (0, 0) is, and where its up points. One step to undo. Returns the names of the
 *  objects whose own attitude could not be turned with it (a quaternion). */
export async function placePlain(plotId: string, at: [number, number, number], north: number): Promise<string[]> {
  const st = useApp.getState(), plot = st.ws.tabs.flatMap((t) => t.plots).find((p) => p.id === plotId);
  const derived = () => useApp.getState().runs.find((r) => r.format === "derived")?.signals ?? [];
  const next: MapObject[] = [], left: string[] = [];
  const make = async (sources: string[], params: Record<string, unknown>, name: string, unit = "") => { const r = await api.createDerived("expr", sources, params, name, unit); putRuns(r.runs); return r.id; };
  for (const o of plot?.objects ?? []) {
    const f = objectSources(o, derived()).frame;
    if (!f || f.params.ref !== "manual" || (f.src !== "ned" && f.src !== "enu")) { next.push(o); continue; }
    let src = f.sources.slice(0, 3), yaw = o.yaw;
    if (north) {
      const [a, b] = turnedAxes(f.src, north), to = f.src === "ned" ? ["north", "east"] : ["east", "north"];
      src = [await make([src[0], src[1]], { expr: a }, `${o.name}.${to[0]}`, "m"), await make([src[0], src[1]], { expr: b }, `${o.name}.${to[1]}`, "m"), src[2]];
      if (o.qw) left.push(o.name);
      else if (o.yaw) {
        const unit = angleUnitOf(o, plot!.objects ?? []), rad = unit === "rad" || (unit !== "deg" && (await api.objectTrack(trackRequest(o, plot!.objects ?? []))).units.yaw === "rad");
        yaw = await make([o.yaw], { expr: `v0 + (${rad ? (north * Math.PI) / 180 : north})` }, `${o.name}.heading`, rad ? "rad" : "deg");
      }
    }
    const [lat, lon, alt] = await createFrameGroup(src, { qty: "position", src: f.src, dst: "lla", ref: "manual", ref_lat: at[0], ref_lon: at[1], ref_alt: at[2] }, frameGroupName(f.src, "lla", "position"));
    next.push({ ...o, lat, lon, alt: o.alt ? alt : null, yaw });
  }
  useApp.getState().commit((ws) => { const p = ws.tabs.flatMap((t) => t.plots).find((q) => q.id === plotId); if (p) { p.objects = next; delete p.ground; } return ws; });
  return left;
}
