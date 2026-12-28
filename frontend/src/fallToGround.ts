/* N16b (owner, 2026-12-09: "the log was cut, say by a crash - complete the expected flight up to the crash, ballistic
   for example"; "and from a chosen time, even when the recording goes on"): a map object's track continued to the ground
   from the end of its recording, or from any moment, as a body with no lift and no thrust - gravity, and
   drag by its ballistic coefficient - given, or estimated from the track's own loss of energy - in the standard
   atmosphere (backend/svcore/ballistic.py, operation "ballistic"). Three derived
   signals (lat, lon, alt: made again with the file, kept in the session) and an object of their own on the map.
   And the command *Where it would come down* (toggleComesDown), from any moment by the motion so far. */
import { api } from "./api";
import { actions, useApp, type MapObject } from "./store";
import { translate } from "./i18n";
import { unheld } from "./i18n/held";
import { freeGroup } from "./frames";
import { detectObjects } from "./objectDetect";
import { comesDownChoices } from "./fallPick";

/** the recorded velocity of the object whose latitude this is (a candidate's vn / ve / vd), when it has one */
function velocityOf(latId: string): string[] | null {
  const run = useApp.getState().runs.find((r) => latId.startsWith(`${r.id}/`));
  if (!run) return null;
  const c = detectObjects(run).candidates.find((x) => x.picks.lat?.id === latId);
  const v = c && c.picks.vn && c.picks.ve && c.picks.vd ? [c.picks.vn.id, c.picks.ve.id, c.picks.vd.id] : null;
  return v;
}

/** A prediction looks like one: dashed, in the colour of the object it belongs to (with several objects all of them were red). */
const LOOK = { track: "dash" as const };

/** One object continued to the ground: its three signals, then the object beside it on the same map. */
export async function fallOf(plotId: string, o: MapObject, from: number | null, bc: number): Promise<string | null> {
  if (!o.alt) return null;
  const st = useApp.getState();
  const vel = o.vel && o.vel[2] ? [o.vel[0], o.vel[1], o.vel[2]] : velocityOf(o.lat);
  const src = [o.lat, o.lon, o.alt, ...(vel ?? [])];
  const grp = freeGroup(unheld(translate(st.lang, "fallGroup", { name: o.name })).replace(/\//g, "∕"), st.runs, ["lat", "lon", "alt"]);
  const ids: string[] = [];
  for (const out of ["lat", "lon", "alt"]) {
    const r = await api.createDerived("ballistic", src, { out, ...(from != null ? { from } : {}), ...(bc > 0 ? { bc } : {}), group: grp }, `${grp}.${out}`);
    useApp.setState({ runs: r.runs });
    ids.push(r.id);
  }
  const L = useApp.getState().lang;
  actions.addObjects(plotId, [{ ...o, id: `${o.id}-fall-${Date.now().toString(36)}`, name: translate(L, "fallName", { name: o.name }), lat: ids[0], lon: ids[1], alt: ids[2],
    roll: null, pitch: null, yaw: null, qw: null, qx: null, qy: null, qz: null, trackColor: "object", colorSig: null, ...LOOK } as MapObject]);
  return ids[2];
}

const WHY = { aim: "fallWhyAim", noAlt: "fallWhyNoAlt", prediction: "fallWhyPrediction", missing: "fallWhyMissing", ground: "fallWhyGround" } as const;

/** *Where it would come down* (IMP-2; until 1.64: *Where it would land if it fell now*, which made two signals and an object for each track - those
 *  of saved sessions stay as they are): drawn on the map, or taken off it, for every object that has a height and moves (globe/comesDown.ts).
 *  None that can: the message says why for each. */
export function toggleComesDown(plotId: string): void {
  const st = useApp.getState(), L = st.lang, plot = st.ws.tabs.flatMap((t) => t.plots).find((p) => p.id === plotId);
  if (!plot) return;
  const list = comesDownChoices(plot.objects ?? [], st.runs);
  if (!plot.comesDown && !list.some((c) => !c.reason)) {
    st.toast({ kind: "info", text: [translate(L, "fallNoTrack"), ...list.map((c) => `${c.label}: ${translate(L, WHY[c.reason!])}`)].join("\n") });
    return;
  }
  actions.updatePlot(plotId, { comesDown: plot.comesDown ? undefined : true, ...(plot.comesDown ? {} : { clean: undefined }) });
}
