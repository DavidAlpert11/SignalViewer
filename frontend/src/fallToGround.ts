/* N16b (owner, 2026-12-09: "the log was cut, say by a crash - complete the expected flight up to the crash, ballistic
   for example"; "and from a chosen time, even when the recording goes on"): a map object's track continued to the ground
   from the end of its recording, or from any moment, as a body with no lift and no thrust - gravity, and
   drag by its ballistic coefficient - given, or estimated from the track's own loss of energy - in the standard
   atmosphere (backend/svcore/ballistic.py, operation "ballistic"). Three derived
   signals (lat, lon, alt: made again with the file, kept in the session) and an object of their own on the map. */
import { api } from "./api";
import { actions, useApp, type MapObject } from "./store";
import { translate } from "./i18n";
import { unheld } from "./i18n/held";
import { freeGroup } from "./frames";
import { detectObjects } from "./objectDetect";
import { fallChoices } from "./fallPick";
import { deleteMadeSignals } from "./derivedOps";

/** the recorded velocity of the object whose latitude this is (a candidate's vn / ve / vd), when it has one */
function velocityOf(latId: string): string[] | null {
  const run = useApp.getState().runs.find((r) => latId.startsWith(`${r.id}/`));
  if (!run) return null;
  const c = detectObjects(run).candidates.find((x) => x.picks.lat?.id === latId);
  const v = c && c.picks.vn && c.picks.ve && c.picks.vd ? [c.picks.vn.id, c.picks.ve.id, c.picks.vd.id] : null;
  return v;
}

const WHY = { aim: "fallWhyAim", noAlt: "fallWhyNoAlt", prediction: "fallWhyPrediction", missing: "fallWhyMissing" } as const;

/** Which of the map's objects (owner, 2026-12-09: "a recording with the physical model and the GPS on the map - sometimes
 *  all of them, sometimes only some"; FI 5c, 2026-12-10: every object of the map listed, every file's, one that cannot
 *  continue greyed with its reason): one track that can, and nothing else on the map, is taken as it is; otherwise a box
 *  per object, those that can ticked. None that can: the message says why for each. */
async function pickTracks(all: MapObject[], title: string): Promise<MapObject[] | null> {
  const st = useApp.getState();
  const L = st.lang;
  const list = fallChoices(all, st.runs);
  const can = list.filter((c) => !c.reason);
  if (!can.length) {
    st.toast({ kind: "info", text: [translate(L, "fallNoTrack"), ...list.map((c) => `${c.label}: ${translate(L, WHY[c.reason!])}`)].join("\n") });
    return null;
  }
  if (list.length === 1) return [list[0].o];
  const { chooseMany } = await import("./components/Overlays");
  const ids = await chooseMany(title, translate(L, "fallWhich"),
    list.map((c) => ({ value: c.o.id, label: c.label, ...(c.reason ? { off: translate(L, WHY[c.reason]) } : {}) })),
    can.map((c) => c.o.id), translate(L, "fallWhichNote"));
  if (ids === null) return null;
  return can.filter((c) => ids.includes(c.o.id)).map((c) => c.o);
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

/** N16b (owner, 2026-12-09: "a shadow track over the object's track that keeps saying what would happen if a ballistic
 *  flight began now"): for every moment of the recording, where the fall that began then would reach the ground - an
 *  impact point on the map that moves with the time (its trail: every such point so far). Computed for every sample on
 *  the server (svcore/ballistic.impacts). The map's one command of this kind (owner, 2026-12-09: "Continue to the
 *  ground is almost the same - keep only this one, with the choice of the objects; no extra plot, only on the map"):
 *  at the recording's end the point is where the cut flight came down. */
export async function shadowImpact(plotId: string): Promise<void> {
  const st = useApp.getState();
  const L = st.lang;
  const plot = st.ws.tabs.flatMap((t) => t.plots).find((p) => p.id === plotId);
  if (!plot?.objects?.length) { st.toast({ kind: "info", text: translate(L, "fallNoTrack") }); return; }
  const objs = await pickTracks(plot.objects, translate(L, "shadowTitle"));
  if (!objs?.length) return;
  const { prompt } = await import("./components/Overlays");
  const bcText = await prompt(translate(L, "shadowTitle"), translate(L, "fallBc"), "", false, translate(L, "shadowNote"));
  if (bcText === null) return;
  // empty: the drag each track itself shows (its loss of energy, in the standard atmosphere - /api/objects/drag); 0: none
  const given = bcText.trim() ? Number(bcText) : null;
  if (given !== null && (!Number.isFinite(given) || given < 0)) { st.toast({ kind: "error", text: translate(L, "fallBad") }); return; }
  const made: string[] = [], adds: MapObject[] = [];
  try {
    const used: string[] = [];
    for (const o of objs) {
      const vel = o.vel && o.vel[2] ? [o.vel[0], o.vel[1], o.vel[2]] : velocityOf(o.lat);
      const src = [o.lat, o.lon, o.alt!, ...(vel ?? [])];
      let bc = given ?? 0;
      if (given === null) {
        const est = await api.objectDrag(src).catch(() => null);
        bc = est?.found ? Number(est.bc.toPrecision(3)) : 0;
        used.push(translate(L, bc > 0 ? "shadowDragFound" : "shadowDragNone", { name: o.name, bc: String(bc) }));
      }
      const grp = freeGroup(unheld(translate(useApp.getState().lang, "shadowGroup", { name: o.name })).replace(/\//g, "∕"), useApp.getState().runs, ["lat", "lon"]);
      const ids: string[] = [];
      for (const out of ["impact_lat", "impact_lon"]) {
        const r = await api.createDerived("ballistic", src, { out, ...(bc > 0 ? { bc } : {}), group: grp }, `${grp}.${out.slice(7)}`);
        useApp.setState({ runs: r.runs });
        ids.push(r.id);
        made.push(r.id);
      }
      adds.push({ ...o, id: `${o.id}-shadow-${Date.now().toString(36)}${adds.length}`, name: translate(L, "shadowName", { name: o.name }), lat: ids[0], lon: ids[1], alt: null,
        roll: null, pitch: null, yaw: null, qw: null, qx: null, qy: null, qz: null, trackColor: "object", colorSig: null, ...LOOK, aim: "impact", aimFrom: o.id } as MapObject);
    }
    actions.addObjects(plotId, adds);            // FI 5c: every object's point in one commit - one Undo
    // the message's Undo takes the made signals away too, and their points with them (they live on the server: the
    // workspace undo alone, Ctrl+Z, takes the points off the map in one step and leaves the signals listed)
    useApp.getState().toast({ kind: "info", ms: 12000, text: [translate(L, "shadowDone", { n: objs.length }), ...used].join("\n"),
      action: { label: translate(L, "undo"), run: () => { void deleteMadeSignals(made); } } });
  } catch (e) {
    if (adds.length) actions.addObjects(plotId, adds);   // what was made before the failure stays, in one step
    useApp.getState().toast({ kind: "error", text: String((e as Error).message) });
  }
}
