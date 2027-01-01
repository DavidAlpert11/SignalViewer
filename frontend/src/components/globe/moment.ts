/* Everything on the 3D map placed for one moment: the cursor's (or the view's own) time, the part of each track that is shown, each object's
   model, name and glow, the camera, the lines between objects. Called many times a second while playing - it makes nothing that can be kept. */
import type { MutableRefObject } from "react";
import type { TFn } from "../../i18n";
import { altAt, angleUnitOf, bearing, fmtDistance, groundDistance, objectAt, trackTime, visualOrder } from "../../mapObjects";
import { anglesAt, statedReach } from "../../movingParts";
import { pairOf, relation, type At } from "../../relation";
import { reachOf, standsStill } from "../../sceneSize";
import { smoothAt } from "../../smoothPath";
import { mapGhost, mapSpan, recordingExtent, useApp, withTailPreview, type MapObject } from "../../store";
import { sunInEast, sunMoment } from "../../sun";
import { indexSpan } from "../chartUtil";
import { heightAt, isCoarse, MODEL_PX, MODEL_PX_NEAR, ratesAt, turnParts, type C, type ObjState, type Readout, type Track3 } from "../globe3dParts";
import { hideNear, placeCamera } from "./follow";
import { showLost } from "./lost";
import { sizeRings } from "./sizes";
import type { Drawn, GlobeParts, GlobeView } from "./view";

type Widget = import("cesium").CesiumWidget;

export interface MomentView extends GlobeView { t: TFn; chosen: string[]; namesOn: boolean; level: boolean;
  placeOutcomes: (at: number | null) => void; placeDown: (at: number | null) => void; errPrim: MutableRefObject<import("cesium").Primitive | null>;
  setReadout: (r: Readout | null) => void; setEast: (v: boolean) => void; setWhere: (f: (p: { lat: number; lon: number } | null) => { lat: number; lon: number } | null) => void }

/** The moment, and what it is drawn in. */
interface Now { cz: C; w: Widget; S: GlobeParts; st: ReturnType<typeof useApp.getState>; /** its own time (detached from the timeline), else null */ own: number | null;
  cur: ReturnType<typeof useApp.getState>["cursor"]; tail: number; span: ReturnType<typeof mapSpan>; ghost: boolean; states: Map<string, ObjState> }
interface One { o: MapObject; tr: Track3; d: Drawn }

const amberOf = () => getComputedStyle(document.documentElement).getPropertyValue("--amber").trim() || "#d29922";

export function placeMoment(v: MomentView) {
  const { cz, live, plot, objects, tracks } = v, w = v.widgetRef.current, S = v.scene3.current;
  if (!cz || !w || w.isDestroyed() || !S.lines || !S.labels) return;
  const st = useApp.getState(), own = live.own;
  const cur = own !== null ? { ...st.cursor, on: true, t1: own } : st.cursor;
  if (cur.t1 !== live.shownT) { live.shownT = cur.t1; live.movedAt = performance.now(); }
  v.placeOutcomes(cur.on ? cur.t1 : null);
  const drawn = withTailPreview(plot, st.tailPreview);       // N5: the slider dragged
  const span = mapSpan(drawn, { playMode: st.playMode, windowSec: st.windowSec, cursor: cur, end: recordingExtent(st.runs)?.[1] ?? null });   // MT1: the view's own trail
  const ghost = mapGhost(drawn);
  const states = new Map<string, ObjState>();
  const now: Now = { cz, w, S, st, own, cur, tail: drawn.tail ?? 0, span, ghost, states };
  S.ghosts?.removeAll();
  for (const o of objects) {
    const tr = tracks[o.id], d = S.drawn.get(o.id);
    if (tr && tr.t.length && d) placeObject(v, now, { o, tr, d });
  }
  live.states = states;
  v.placeDown(cur.on ? cur.t1 : null);
  placeCamera(v, cz, w, states);
  hideNear(v, cz, w, states);
  placeSun(v, now);
  placeRelations(v, now);
  placeRings(v, now);
  sizeRings(v, w);
  w.scene.requestRender();
}

/** The part of its track that is shown, the rest faint behind it when asked. */
function showTrack({ cz, span, ghost }: Now, { o, tr, d }: One) {
  showLost(d, span);
  if (d.runs) {
    // a coloured track: each stretch cut to the part shown, its faint copy behind when asked
    let j0 = 0, j1 = d.idx.length;
    if (span) {
      const [a, b] = indexSpan(tr.t, span);
      while (j0 < d.idx.length && d.idx[j0] < a) j0++;
      while (j1 > j0 && d.idx[j1 - 1] >= b) j1--;
    }
    for (const r of d.runs) {
      r.faint.show = !!span && ghost;
      const lo = Math.max(r.a, j0), hi = Math.min(r.b, j1 + 1);
      r.line.show = hi - lo > 1;
      if (hi - lo > 1) r.line.positions = lo === r.a && hi === r.b ? r.faint.positions : d.pos.slice(lo, hi);
    }
  }
  if (d.full && d.part && d.fullMat) {
    // the timeline's mode: the whole track faint and the part shown in full colour - only the
    // part's points change (a slice of the precomputed ones)
    if (span) {
      const [a, b] = indexSpan(tr.t, span);
      let j0 = 0, j1 = d.idx.length;
      while (j0 < d.idx.length && d.idx[j0] < a) j0++;
      while (j1 > j0 && d.idx[j1 - 1] >= b) j1--;
      d.fullMat.uniforms.color = cz.Color.fromCssColorString(o.color).withAlpha(0.3);
      d.full.show = ghost;
      const part = d.pos.slice(j0, Math.min(d.pos.length, j1 + 1));
      d.part.show = part.length > 1;
      if (part.length > 1) d.part.positions = part;
    } else {
      d.fullMat.uniforms.color = cz.Color.fromCssColorString(o.color);
      d.full.show = true;
      d.part.show = false;
    }
  }
}

/** U6: where it was at the time under the pointer */
function showGhost({ allObjs, live }: GlobeView, { cz, S, own }: Now, { o, tr }: One, tNow: number) {
  const pt = live.pointerT;
  const gp = pt !== null && own === null && Math.abs(pt - tNow) > 1e-9 ? objectAt(tr, pt, angleUnitOf(o, allObjs)) : null;
  if (gp && S.ghosts) {
    let a = 0, z = tr.t.length - 1;
    while (z - a > 1) { const k = (a + z) >> 1; if (tr.t[k] <= pt!) a = k; else z = k; }
    const gh = heightAt(o, tr, tr.t[z] - pt! < pt! - tr.t[a] ? z : a);
    if (Number.isFinite(gh)) S.ghosts.add({ position: cz.Cartesian3.fromDegrees(gp.lon, gp.lat, gh), pixelSize: 13,
      color: cz.Color.fromCssColorString(o.color).withAlpha(0.45), outlineColor: cz.Color.WHITE.withAlpha(0.6), outlineWidth: 1.5,
      disableDepthTestDistance: Number.POSITIVE_INFINITY });
  }
}

function placeModel(v: MomentView, { cz, st }: Now, { o, tr }: One, m: import("cesium").Model, at: { pos: import("cesium").Cartesian3; hdg: number; pitch: number; roll: number; t: number }) {
  const { live, level } = v, follow = v.plot.followObject;
  // local frame: x north, y west, z up - the model's nose (+X) north at heading 0. Cesium's
  // heading turns about -z, i.e. clockwise from north as in navigation; pitch + = nose up,
  // roll + = right wing down (checked numerically: tests/e2e/test_globe3d.py)
  m.modelMatrix = cz.Transforms.headingPitchRollToFixedFrame(at.pos, new cz.HeadingPitchRoll(at.hdg, at.pitch, at.roll), cz.Ellipsoid.WGS84,
    cz.Transforms.localFrameToFixedFrameGenerator("north", "west"));
  const mv = live.moving.get(o.id);
  if (m.ready && !live.ownReach.has(m)) live.ownReach.set(m, m.boundingSphere.radius);     // (still at scale 1)
  const mine = live.ownReach.get(m), own = live.ownModels.has(m);
  if (own && standsStill(tr)) live.still.add(o.id); else live.still.delete(o.id);
  if (mine) {
    const reach = own ? mine : reachOf(mine, live.scene.size, statedReach(o, st.runs));
    live.reaches.set(o.id, reach);
    if (m.scale !== reach / mine) m.scale = reach / mine;
  }
  live.basePx.set(o.id, live.still.has(o.id) ? 0 : Math.round((o.size ?? 26) * (follow === o.id || level ? MODEL_PX_NEAR : MODEL_PX)));     // (sizeModels draws it so; from the side the wings are edge on: only a slim body is seen)
  if (mv && m.ready) turnParts(cz, m, anglesAt(mv, at.t));
  m.show = true;
}

function placeObject(v: MomentView, now: Now, one: One) {
  const { allObjs, live, plot, clean, namesOn } = v, { cz, S, st, own, cur, tail, states } = now, { o, tr, d } = one;
  showTrack(now, one);
  const tNow = trackTime(tr, cur.on ? cur.t1 : null, st.streaming && own === null);
  showGhost(v, now, one, tNow);
  const p = objectAt(tr, tNow, angleUnitOf(o, allObjs));
  const m = S.models.get(o.id);
  // FI 17: no place at this time (before / after the track, a gap in it) - the glow of the last 10 s, the drop
  // line and its disc go too, or they stay where the last place drew them (pieces of trail left behind)
  const hideNow = () => { if (m) m.show = false; d.named = false; for (const x of [d.label, d.mark, d.recent, d.drop, d.disc]) if (x) x.show = false; };
  if (!p) { hideNow(); return; }
  // values at the time, by the nearest samples (altitude / attitude)
  let lo = 0, hi = tr.t.length - 1;
  while (hi - lo > 1) { const k = (lo + hi) >> 1; if (tr.t[k] <= tNow) lo = k; else hi = k; }
  const f = tr.t[hi] > tr.t[lo] ? (tNow - tr.t[lo]) / (tr.t[hi] - tr.t[lo]) : 0;
  const lerp = (a: number, b: number) => (Number.isFinite(a) && Number.isFinite(b) ? a + (b - a) * f : Number.isFinite(a) ? a : b);
  const passed = live.aimHeights.get(o.id), h = passed ? passed[f < 1 ? lo : hi] : lerp(heightAt(o, tr, lo), heightAt(o, tr, hi));
  if (!Number.isFinite(h)) { hideNow(); return; }
  if (d.mark) { d.mark.position = cz.Cartesian3.fromDegrees(p.lon, p.lat, h); d.mark.show = true; }      // N10: the point aimed at, where it is now
  const rad = (arr: Float32Array | null, key: string) => {
    if (!arr) return 0;
    const v = lerp(arr[lo], arr[hi]);
    const u = angleUnitOf(o, allObjs);
    const isRad = u === "rad" || ((u ?? "auto") === "auto" && tr.units[key] === "rad");
    return Number.isFinite(v) ? (isRad ? v : cz.Math.toRadians(v)) : 0;
  };
  const pitch = rad(tr.pitch, "pitch"), roll = rad(tr.roll, "roll");
  const pos = cz.Cartesian3.fromDegrees(p.lon, p.lat, h);
  // MAP-1: the picture between two samples - a point aimed at jumps from place to place, as it was given
  const curve = o.aim ? null : smoothAt(tr, (i) => heightAt(o, tr, i), lo, hi, tNow), drawn = curve ? cz.Cartesian3.fromDegrees(curve[1], curve[0], curve[2]) : pos;
  const hdg = cz.Math.toRadians(p.heading ?? 0);
  if (m) placeModel(v, now, one, m, { pos: drawn, hdg, pitch, roll, t: tNow });
  const g = tr.ground ? lerp(tr.ground[lo], tr.ground[hi]) : NaN;
  const agl = Number.isFinite(g) && plot.ground !== "grid" ? h - g : null;      // (no place: no ground is known)
  if (d.label) { d.label.position = drawn; d.named = namesOn; d.label.show = d.named && !d.joined; }
  const { gs, vs } = ratesAt(o, tr, tNow), rec = tr.alt ? lerp(tr.alt[lo], tr.alt[hi]) : NaN;
  states.set(o.id, { id: o.id, name: o.name, color: o.color, pos, drawn, lat: p.lat, lon: p.lon, alt: h, rec: Number.isFinite(rec) ? rec : null, ref: o.altRef ?? "msl", agl, coarse: isCoarse(tr.groundStep) ? tr.groundStep : null, hdg: p.heading,
    pitch: tr.pitch ? cz.Math.toDegrees(pitch) : null, roll: tr.roll ? cz.Math.toDegrees(roll) : null, gs, vs });
  // P9: the drop line to the ground and the disc under it; the last 10 s
  if (d.drop && d.disc) {
    const gp = cz.Cartesian3.fromDegrees(curve?.[1] ?? p.lon, curve?.[0] ?? p.lat, Number.isFinite(g) ? g : 0);
    const up = !clean && (agl === null || agl > 3);
    d.drop.positions = [drawn, gp]; d.drop.show = up; d.disc.position = gp; d.disc.show = up;
  }
  if (d.recent) {
    let a = 0, b = d.idx.length;
    while (a < b && tr.t[d.idx[a]] < tNow - 10) a++;
    while (b > a && tr.t[d.idx[b - 1]] > tNow) b--;
    for (let k = b - 1; k > a; k--) if (d.cuts.has(k - 1)) { a = k; break; }      // (since its last hole)
    const seg = [...d.pos.slice(a, b), drawn];
    d.recent.show = !clean && seg.length > 1 && !(tail < 0);      // N5: no trail - no glow behind it either
    if (seg.length > 1) d.recent.positions = seg;
  }
}

/** P9: the sun where it was, else a mid-morning one (sun.ts) - in the light mode too: a sun never set is the computer's own clock's,
 *  and every model went dark in the evening */
function placeSun({ live, tracks, setEast, setWhere }: MomentView, { w, cz, cur, st, own, states }: Now) {
  const any = states.values().next().value as ObjState | undefined;
  const tr0 = Object.values(tracks)[0];
  if (any && tr0) {
    const tt = trackTime(tr0, cur.on ? cur.t1 : null, st.streaming && own === null);
    const ms = sunMoment(tt, any.lat, any.lon);
    if (!(Math.abs(ms - live.sunMs) <= 20_000)) { live.sunMs = ms; w.clock.currentTime = cz.JulianDate.fromDate(new Date(ms)); setEast(sunInEast(ms, any.lon)); }
    setWhere((p) => (p && Math.abs(p.lat - any.lat) < 0.05 && Math.abs(p.lon - any.lon) < 0.05 ? p : { lat: any.lat, lon: any.lon }));
  }
}

/** the primary object, and the related ones: a dashed line from it to each, with the distance on it */
function placeRelations(v: MomentView, now: Now) {
  const { live, plot, objects, clean, errPrim } = v, { cz, w, S, cur, states } = now;
  const pair = pairOf(plot);                              // N7: the plot's choice, else by class
  const primary = states.get(pair.primary ?? "") ?? null;
  live.from = primary ? { name: primary.name, lat: primary.lat, lon: primary.lon } : null;   // P4: the readout's "from"
  const rel: Readout["rel"] = [];
  const related = (plot.relatedObjects?.length ? plot.relatedObjects : pair.secondary ? [pair.secondary] : []).filter((id) => id !== primary?.id).slice(0, 2);
  // the relation box's Lines: the pair (and a third object), the reference to every object, or none
  const lined = plot.relLines === "off" || clean ? [] : plot.relLines === "all" ? [...states.keys()].filter((id) => id !== primary?.id && !objects.find((o) => o.id === id)?.aim) : related;
  S.links?.removeAll();
  S.linkLabels?.removeAll();
  if (primary) for (const id of related) { const q = states.get(id); if (q) rel.push(relationTo(v, now, primary, q)); }
  drawLinks(v, now, primary, related, lined);
  // P9: the error surface is metres wide - drawn while the camera is within 3 km of the reference (from
  // further it is under a pixel, and a see-through surface is not free on a slow graphics card)
  if (errPrim.current) errPrim.current.show = !clean && !!primary && cz.Cartesian3.distance(w.camera.positionWC, primary.drawn) < 3000;
  v.setReadout(primary ? { primary, rel, second: states.get(pair.secondary ?? "") ?? null, at: cur.on ? cur.t1 : null } : null);
}

function relationTo({ objects, allObjs, tracks }: GlobeView, { cz, cur, st, own }: Now, primary: ObjState, q: ObjState): Readout["rel"][number] {
  // on the WGS84 ellipsoid, like the slant range (a sphere was ~0.2 % off from it)
  const horiz = new cz.EllipsoidGeodesic(cz.Cartographic.fromDegrees(primary.lon, primary.lat), cz.Cartographic.fromDegrees(q.lon, q.lat)).surfaceDistance;
  const slant = cz.Cartesian3.distance(primary.pos, q.pos);
  // N7: closure and aspect as on the map (relation.ts - one set of maths), over the next half second
  const at = (oid: string, dt: number): At | null => {
    const tr = tracks[oid], o = objects.find((x) => x.id === oid);
    if (!tr || !o) return null;
    const tt = trackTime(tr, cur.on ? cur.t1 : null, st.streaming && own === null) + dt;
    const p = objectAt(tr, tt, angleUnitOf(o, allObjs));
    return p ? { lat: p.lat, lon: p.lon, alt: o.alt ? altAt(tr, tt) : null, hdg: p.heading } : null;
  };
  const p0 = at(primary.id, 0), q0 = at(q.id, 0), p1 = at(primary.id, 0.5), q1 = at(q.id, 0.5);
  const rr = p0 && q0 ? relation(p0, q0, p1 ?? undefined, q1 ?? undefined, p1 && q1 ? 0.5 : 0) : null;
  return { name: q.name, color: q.color, horiz, dz: q.alt - primary.alt, slant, brg: bearing(primary.lat, primary.lon, q.lat, q.lon),
    closure: rr?.closure ?? null, aspect: rr?.aspect ?? null, side: rr?.aspectSide ?? null };
}

function drawLinks({ live, plot, objects, allObjs, tracks, clean, t }: MomentView, { cz, S, st, cur, own, states }: Now, primary: ObjState | null, related: string[], lined: string[]) {
  const family = getComputedStyle(document.body).fontFamily;
  const linkMat = (c: import("cesium").Color) => {
    const k = c.toCssColorString();
    let m = live.linkMats.get(k);
    if (!m) { m = cz.Material.fromType("PolylineDash", { color: c, dashLength: 14 }); live.linkMats.set(k, m); }
    return m;
  };
  const link = (a: ObjState, b: ObjState, color: string, text: string) => {
    const id = `distance ${a.id} ${b.id}`, at = live.distanceAt.get(id);
    S.links?.add({ positions: [a.drawn, b.drawn], width: 2, material: linkMat(cz.Color.fromCssColorString(color)) });
    S.linkLabels?.add({ id, show: at !== null, pixelOffset: new cz.Cartesian2(at?.dx ?? 0, at?.dy ?? 0), position: cz.Cartesian3.midpoint(a.drawn, b.drawn, new cz.Cartesian3()), text, horizontalOrigin: cz.HorizontalOrigin.CENTER,
      font: `600 12px ${family}`, fillColor: cz.Color.WHITE, outlineColor: cz.Color.fromCssColorString("#0b1118"),
      outlineWidth: 3, style: cz.LabelStyle.FILL_AND_OUTLINE, disableDepthTestDistance: Number.POSITIVE_INFINITY });
  };
  for (const id of primary ? lined : []) {
    const q = states.get(id);
    if (q) link(primary!, q, q.color, visualOrder(fmtDistance(cz.Cartesian3.distance(primary!.pos, q.pos), st.lang)));
  }
  // N10: from the object it is aimed from (else the primary) to each point aimed at, with the distance over the ground
  for (const o of plot.relLines === "off" || clean ? [] : objects) {
    const q = o.aim ? states.get(o.id) : undefined, from = q && (states.get(o.aimFrom ?? "") ?? primary);
    if (!q || !from || from.id === q.id || related.includes(q.id)) continue;
    link(from, q, q.color, visualOrder(t("aimDist", { d: fmtDistance(groundDistance(from.lat, from.lon, q.lat, q.lon), st.lang), name: q.name })));
  }
  // the second cursor: where each object was at it, marked 2 (the object itself stands at the first)
  if (cur.on && cur.dual && cur.t2 !== null && own === null && !clean) for (const o of objects) {
    const tr = tracks[o.id], tt = tr && !o.aim ? trackTime(tr, cur.t2, false) : NaN, p = tr && Number.isFinite(tt) ? objectAt(tr, tt, angleUnitOf(o, allObjs)) : null;
    if (!p) continue;
    let i = 0;
    while (i < tr.t.length - 1 && tr.t[i + 1] <= tt) i++;
    const h = heightAt(o, tr, i);
    if (Number.isFinite(h)) S.linkLabels?.add({ position: cz.Cartesian3.fromDegrees(p.lon, p.lat, h), text: "2", font: `700 12px ${family}`,
      fillColor: cz.Color.fromCssColorString("#0b1118"), showBackground: true, backgroundColor: cz.Color.fromCssColorString(amberOf()),
      backgroundPadding: new cz.Cartesian2(6, 3), horizontalOrigin: cz.HorizontalOrigin.CENTER, verticalOrigin: cz.VerticalOrigin.CENTER, disableDepthTestDistance: Number.POSITIVE_INFINITY });
  }
}

/** a thin ring around the object chosen on the map and the one the camera is on, and only that is a ring - none at rest: around every
 *  first object it covered the vehicle a person came to look at */
function placeRings({ plot, clean, chosen }: MomentView, { cz, S, states }: Now) {
  S.rings?.removeAll();
  const amber = cz.Color.fromCssColorString(amberOf());
  for (const id of clean || plot.showRings === false ? [] : new Set([plot.followObject, ...chosen])) {
    const q = id ? states.get(id) : undefined;
    if (q) S.rings?.add({ id: `ring-${id}`, position: q.drawn, show: false, color: cz.Color.TRANSPARENT, outlineColor: amber, outlineWidth: 1.5,
      disableDepthTestDistance: Number.POSITIVE_INFINITY });
  }
}
