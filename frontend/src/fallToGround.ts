/* N16b (owner, 2026-12-09: "the log was cut, say by a crash - complete the expected flight up to the crash, ballistic
   for example"; "and from a chosen time, even when the recording goes on"): a map object's track continued to the ground
   from the end of its recording, or from any moment (the cursor), as a body with no lift and no thrust - gravity, and
   drag when its ballistic coefficient is known (backend/svcore/ballistic.py, operation "ballistic"). Three derived
   signals (lat, lon, alt: made again with the file, kept in the session) and an object of their own on the map. */
import { api } from "./api";
import { actions, useApp, type MapObject } from "./store";
import { translate } from "./i18n";
import { freeGroup } from "./frames";
import { detectObjects } from "./objectDetect";

/** the recorded velocity of the object whose latitude this is (a candidate's vn / ve / vd), when it has one */
function velocityOf(latId: string): string[] | null {
  const run = useApp.getState().runs.find((r) => latId.startsWith(`${r.id}/`));
  if (!run) return null;
  const c = detectObjects(run).candidates.find((x) => x.picks.lat?.id === latId);
  const v = c && c.picks.vn && c.picks.ve && c.picks.vd ? [c.picks.vn.id, c.picks.ve.id, c.picks.vd.id] : null;
  return v;
}

/** the tracks of a vehicle on a map: an altitude, not a point aimed at (a target, a waypoint), not "other" (a target
 *  recorded as a track), not one of these predictions itself */
const flying = (objs: MapObject[]) => objs.filter((o) => o.alt && !o.aim && o.cls !== "other" && !o.id.includes("-fall-") && !o.id.includes("-shadow-"));

/** Which of the map's tracks (owner, 2026-12-09: "a recording with the physical model and the GPS on the map - sometimes
 *  all of them, sometimes only some"): one track is taken as it is; with several, a box per object (all ticked). */
async function pickTracks(objs: MapObject[], title: string): Promise<MapObject[] | null> {
  if (objs.length < 2) return objs;
  const L = useApp.getState().lang;
  const { chooseMany } = await import("./components/Overlays");
  const ids = await chooseMany(title, translate(L, "fallWhich"), objs.map((o) => ({ value: o.id, label: o.name })), objs.map((o) => o.id), translate(L, "fallWhichNote"));
  if (ids === null) return null;
  return objs.filter((o) => ids.includes(o.id));
}

/** One object continued to the ground: its three signals, then the object beside it on the same map. */
export async function fallOf(plotId: string, o: MapObject, from: number | null, bc: number): Promise<string | null> {
  if (!o.alt) return null;
  const st = useApp.getState();
  const vel = o.vel && o.vel[2] ? [o.vel[0], o.vel[1], o.vel[2]] : velocityOf(o.lat);
  const src = [o.lat, o.lon, o.alt, ...(vel ?? [])];
  const grp = freeGroup(`${o.name} fall`.replace(/\//g, "∕"), st.runs, ["lat", "lon", "alt"]);
  const ids: string[] = [];
  for (const out of ["lat", "lon", "alt"]) {
    const r = await api.createDerived("ballistic", src, { out, ...(from != null ? { from } : {}), ...(bc > 0 ? { bc } : {}), group: grp }, `${grp}.${out}`);
    useApp.setState({ runs: r.runs });
    ids.push(r.id);
  }
  const L = useApp.getState().lang;
  actions.addObjects(plotId, [{ ...o, id: `${o.id}-fall-${Date.now().toString(36)}`, name: translate(L, "fallName", { name: o.name }), lat: ids[0], lon: ids[1], alt: ids[2],
    roll: null, pitch: null, yaw: null, qw: null, qx: null, qy: null, qz: null, trackColor: "object", colorSig: null, color: "#E03131" } as MapObject]);
  return ids[2];
}

/** The map's ⋯ ▸ *Continue to the ground…*: from the cursor (if on) or the recording's end, the tracks chosen (pickTracks). */
export async function continueToGround(plotId: string): Promise<void> {
  const st = useApp.getState();
  const L = st.lang;
  const plot = st.ws.tabs.flatMap((t) => t.plots).find((p) => p.id === plotId);
  const every = flying(plot?.objects ?? []);
  if (!plot || !every.length) { st.toast({ kind: "info", text: translate(L, "fallNoTrack") }); return; }
  const objs = await pickTracks(every, translate(L, "fallTitle"));
  if (!objs?.length) return;
  const { prompt } = await import("./components/Overlays");
  const at = st.cursor.on && st.cursor.t1 !== null ? st.cursor.t1 : null;
  const fromText = await prompt(translate(L, "fallTitle"), translate(L, "fallFrom"), at != null ? at.toPrecision(7) : "", false, translate(L, "fallNote"));
  if (fromText === null) return;
  const bcText = await prompt(translate(L, "fallTitle"), translate(L, "fallBc"), "", false, translate(L, "fallBcNote"));
  if (bcText === null) return;
  const from = fromText.trim() ? Number(fromText) : null;
  const bc = bcText.trim() ? Number(bcText) : 0;
  if ((from !== null && !Number.isFinite(from)) || !Number.isFinite(bc) || bc < 0) { st.toast({ kind: "error", text: translate(L, "fallBad") }); return; }
  try {
    for (const o of objs) await fallOf(plotId, o, from, bc);
    useApp.getState().toast({ kind: "info", text: translate(L, "fallDone", { n: objs.length }) });
  } catch (e) { useApp.getState().toast({ kind: "error", text: String((e as Error).message) }); }
}

/** N16b (owner, 2026-12-09: "a shadow track over the object's track that keeps saying what would happen if a ballistic
 *  flight began now"): for every moment of the recording, where the fall that began then would reach the ground - an
 *  impact point on the map that moves with the time (its trail: every such point so far), and the time it would take,
 *  in a plot of its own. Computed for every sample on the server (svcore/ballistic.impacts). */
export async function shadowImpact(plotId: string): Promise<void> {
  const st = useApp.getState();
  const L = st.lang;
  const plot = st.ws.tabs.flatMap((t) => t.plots).find((p) => p.id === plotId);
  const every = flying(plot?.objects ?? []);
  if (!plot || !every.length) { st.toast({ kind: "info", text: translate(L, "fallNoTrack") }); return; }
  const objs = await pickTracks(every, translate(L, "shadowTitle"));
  if (!objs?.length) return;
  const { prompt } = await import("./components/Overlays");
  const bcText = await prompt(translate(L, "shadowTitle"), translate(L, "fallBc"), "", false, translate(L, "shadowNote"));
  if (bcText === null) return;
  const bc = bcText.trim() ? Number(bcText) : 0;
  if (!Number.isFinite(bc) || bc < 0) { st.toast({ kind: "error", text: translate(L, "fallBad") }); return; }
  try {
    const falls: string[] = [];
    for (const o of objs) {
      const vel = o.vel && o.vel[2] ? [o.vel[0], o.vel[1], o.vel[2]] : velocityOf(o.lat);
      const src = [o.lat, o.lon, o.alt!, ...(vel ?? [])];
      const grp = freeGroup(`${o.name} if it fell`.replace(/\//g, "∕"), useApp.getState().runs, ["lat", "lon", "fall"]);
      const ids: string[] = [];
      for (const out of ["impact_lat", "impact_lon", "impact_fall"]) {
        const r = await api.createDerived("ballistic", src, { out, ...(bc > 0 ? { bc } : {}), group: grp }, `${grp}.${out.slice(7)}`);
        useApp.setState({ runs: r.runs });
        ids.push(r.id);
      }
      falls.push(ids[2]);
      actions.addObjects(plotId, [{ ...o, id: `${o.id}-shadow-${Date.now().toString(36)}`, name: translate(L, "shadowName", { name: o.name }), lat: ids[0], lon: ids[1], alt: null,
        roll: null, pitch: null, yaw: null, qw: null, qx: null, qy: null, qz: null, trackColor: "object", colorSig: null, color: "#E03131", aim: "impact" } as MapObject]);
    }
    actions.plotTabs([{ name: translate(L, "shadowTab"), plots: [{ title: translate(L, "shadowPlot"), ids: falls }] }]);
    useApp.getState().toast({ kind: "info", text: translate(L, "shadowDone", { n: objs.length }) });
  } catch (e) { useApp.getState().toast({ kind: "error", text: String((e as Error).message) }); }
}
