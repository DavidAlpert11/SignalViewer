/* IMP-2 (owner, 2026-12-27): where each object would come down from the moment shown, by its motion up to it - the same for every object.
   The answers are the server's (svcore/motion_estimate.py); here they are drawn, a new one each moment as the time moves: the point if it
   goes on as now, its band, the area it can reach without a motor, and the cross - nothing carries it from now. Never drawn as sure:
   the point is an open mark with its band around it. */
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api, type Answers, type RunInfo } from "../../api";
import { comesDownChoices } from "../../fallPick";
import { translate, type TKey } from "../../i18n";
import { angleUnitOf, objectAt, visualOrder } from "../../mapObjects";
import { shownKind } from "../../movingParts";
import { useApp, type MapObject } from "../../store";
import { terrainAt, type C } from "../globe3dParts";
import type { GlobeView } from "./view";

export type Estimate = Answers["POST /api/objects/estimate"];
type Cart = import("cesium").Cartesian3;
type Line = import("cesium").Polyline;
type Label = import("cesium").Label;
const R = 6378137, RAD = Math.PI / 180, MOMENTS = 1500;

/** The answer that was known at a time: the last one before it (`at` null: the last of all); -1: none yet. */
export function answerAt(t: number[], at: number | null): number {
  if (at === null) return t.length - 1;
  let lo = -1, hi = t.length;
  while (hi - lo > 1) { const k = (lo + hi) >> 1; if (t[k] <= at + 1e-6) lo = k; else hi = k; }
  return lo;
}

/** The band as a ring on the ground, metres north and east of the vehicle: between two distances, to both sides of a bearing - all round: the
 *  outer circle alone (it may come down anywhere inside). */
export function bandRing(near: number, far: number, bearing: number, half: number): [number, number][] {
  const arc = (r: number, a: number, b: number, n: number) => Array.from({ length: n + 1 }, (_, i): [number, number] => { const q = (a + ((b - a) * i) / n) * RAD; return [r * Math.cos(q), r * Math.sin(q)]; });
  if (half >= 180) return arc(far, 0, 360, 72);
  const n = Math.max(4, Math.ceil(half / 3)), out = arc(far, bearing - half, bearing + half, n), back = arc(near, bearing + half, bearing - half, n);
  const between = (p: [number, number], q: [number, number]) => [0.25, 0.5, 0.75].map((f): [number, number] => [p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f]);
  return [...out, ...between(out[n], back[0]), ...back, ...between(back[n], out[0]), out[0]];
}
/** The area as a ring: how far, every so many degrees from north; between them a straight share of both. */
export function areaRing(reach: number[]): [number, number][] {
  const n = reach.length, m = 4 * n;
  return Array.from({ length: m + 1 }, (_, i): [number, number] => { const k = Math.floor(i / 4) % n, f = (i % 4) / 4, r = reach[k] + (reach[(k + 1) % n] - reach[k]) * f, q = (i / m) * 2 * Math.PI; return [r * Math.cos(q), r * Math.sin(q)]; });
}

/** How the point of a moment was worked out: its words, and the metres flown for each metre down where that is what they say. */
export function howSaid(e: Estimate, k: number): { key: TKey; glide: [number, number, number] | null } {
  const state = k < 0 ? "unknown" : e.state[k], how = k < 0 ? "none" : e.how[k];
  const g = k >= 0 && e.glide.mid[k] !== null ? ([e.glide.mid[k]!, e.glide.low[k]!, e.glide.high[k]!] as [number, number, number]) : null;
  if (state === "falls") return { key: how === "drag" ? "downFalls" : how === "pushed" ? "downPushed" : "downNoDrag", glide: null };
  if (state === "sinks") return { key: "downSinks", glide: g };
  if (state === "holds") return { key: how === "own" ? "downOwn" : "downTypical", glide: g };
  return { key: state === "ground" ? "downGround" : state === "hovered" ? "downHovered" : "downUnknown", glide: null };
}

/** the point: a broken ring round a dot - it is an estimate */
const pointSvg = (color: string) => `<svg xmlns="http://www.w3.org/2000/svg" width="44" height="44"><circle cx="22" cy="22" r="15" fill="#fff" fill-opacity=".25" stroke="#fff" stroke-width="7"/><circle cx="22" cy="22" r="15" fill="none" stroke="${color}" stroke-width="4" stroke-dasharray="8 3.8"/><circle cx="22" cy="22" r="5" fill="${color}" stroke="#fff" stroke-width="2"/></svg>`;

interface Item { o: MapObject; e: Estimate; k: number; point: import("cesium").Billboard; cross: Label; said: Label; crossSaid: Label; band: Line; area: Line; way: Line; fall: Line }
/** What is said of an object at the moment shown (the card): `k`, the answer drawn. */
export interface Shown { o: MapObject; e: Estimate; k: number }

/** The objects it is asked for: every one drawn that has a height, one for each vehicle (its truth, not also the solution and the receiver of it). */
function askable({ plot, objects, tracks, live }: GlobeView, runs: RunInfo[]): MapObject[] {
  if (!plot.comesDown || plot.clean) return [];
  const out: MapObject[] = [];
  for (const { o, reason } of comesDownChoices(objects, runs))
    if (!reason && tracks[o.id] && !out.some((q) => live.oneVehicle.has(`${q.id}|${o.id}`))) out.push(o);
  return out;
}

function make(cz: C, o: MapObject, e: Estimate, many: boolean, to: { lines: import("cesium").PolylineCollection; labels: import("cesium").LabelCollection; marks: import("cesium").BillboardCollection }): Item {
  const col = cz.Color.fromCssColorString(o.color), L = useApp.getState().lang, family = getComputedStyle(document.body).fontFamily, zero = [cz.Cartesian3.ZERO, cz.Cartesian3.UNIT_X];
  const line = (width: number, material: import("cesium").Material) => to.lines.add({ positions: zero, width, material, show: false });
  const dash = (alpha: number, dashLength: number) => cz.Material.fromType("PolylineDash", { color: col.withAlpha(alpha), dashLength });
  const label = (text: string, font: string, more: object) => to.labels.add({ position: cz.Cartesian3.ZERO, text: visualOrder(text), font, show: false, horizontalOrigin: cz.HorizontalOrigin.CENTER, verticalOrigin: cz.VerticalOrigin.CENTER,
    disableDepthTestDistance: Number.POSITIVE_INFINITY, ...more });
  const tag = { fillColor: cz.Color.WHITE, showBackground: true, backgroundColor: cz.Color.fromCssColorString("#0b1118").withAlpha(0.72), backgroundPadding: new cz.Cartesian2(5, 3) };
  const said = (key: "downPoint" | "downCross") => label(many ? `${o.name} · ${translate(L, key)}` : translate(L, key), `500 11px ${family}`, tag);
  return { o, e, k: -2, said: said("downPoint"), crossSaid: said("downCross"),
    cross: label("✕", `600 18px ${family}`, { fillColor: col, outlineColor: cz.Color.WHITE, outlineWidth: 4, style: cz.LabelStyle.FILL_AND_OUTLINE }),
    point: to.marks.add({ id: `down-${o.id}`, position: cz.Cartesian3.ZERO, image: `data:image/svg+xml;utf8,${encodeURIComponent(pointSvg(o.color))}`, width: 28, height: 28, show: false, disableDepthTestDistance: Number.POSITIVE_INFINITY }),
    band: line(2.5, cz.Material.fromType("Color", { color: col.withAlpha(0.95) })), area: line(1.5, dash(0.75, 12)), way: line(2, dash(0.9, 10)), fall: line(1, dash(0.6, 6)) };
}

/** One object's answer drawn where the ground is now. */
function draw(view: GlobeView, cz: C, w: import("cesium").CesiumWidget, it: Item) {
  const { e, k, o } = it, tr = view.tracks[o.id], on = k >= 0 && !!tr, flat = view.plot.ground === "grid";
  const from = on ? objectAt(tr, e.t[k], angleUnitOf(o, view.allObjs)) : null;
  const put = (lat: number, lon: number, alt: number | null): Cart => cz.Cartesian3.fromDegrees(lon, lat, (flat ? 0 : terrainAt(cz, w, lat, lon) ?? alt ?? 0) + 1);
  const place = (p: Estimate["point"]) => (on && from && p.lat[k] !== null && p.lon[k] !== null ? put(p.lat[k]!, p.lon[k]!, p.alt[k]) : null);
  const point = place(e.point), cross = place(e.cross), alt = (point ? e.point : e.cross).alt[k] ?? null;
  // (a little over the ground: its own triangles are coarser than its heights)
  const ring = (pts: [number, number][]) => pts.map(([n, east]) => { const lat = from!.lat + n / R / RAD, lon = from!.lon + east / (R * Math.cos(from!.lat * RAD)) / RAD;
    return cz.Cartesian3.fromDegrees(lon, lat, (flat ? 0 : terrainAt(cz, w, lat, lon) ?? alt ?? 0) + 6); });
  const lay = (l: Line, pts: Cart[] | null) => { l.show = !!pts; if (pts) l.positions = pts; };
  const b = e.band, a = on ? e.area[k] : null;
  lay(it.band, point && b.far[k] !== null ? ring(bandRing(b.near[k]!, b.far[k]!, b.bearing[k]!, b.half[k]!)) : null);
  lay(it.area, from && a ? ring(areaRing(a)) : null);
  // where it falls the two are one place: the cross alone, with its own words
  const own = point && e.state[k] !== "falls";
  it.point.show = it.said.show = !!own;
  if (own) it.point.position = it.said.position = point!;
  it.cross.show = it.crossSaid.show = !!cross;
  if (cross) it.cross.position = it.crossSaid.position = cross;
}

/** Draws them. `place` sets them to a moment (called with every move of the time); `shown`: what is drawn, for the words beside it. */
export function useComesDown(view: GlobeView): { place: (at: number | null) => void; shown: Shown[] } {
  const { cz, widgetRef, scene3, updateRef, live, tracks, allObjs, plot } = view;
  const runs = useApp((s) => s.runs), dataVersion = useApp((s) => s.dataVersion), lang = useApp((s) => s.lang);
  const ask = askable(view, runs), askKey = ask.map((o) => [o.id, o.lat, o.lon, o.alt, o.yaw, o.qw, o.vel, shownKind(o, runs), angleUnitOf(o, allObjs)].join()).join("|"), lookKey = ask.map((o) => `${o.color}${o.name}`).join("|");
  const [got, setGot] = useState<Record<string, Estimate>>({}), [ks, setKs] = useState<Record<string, number>>({});
  useEffect(() => {
    if (!askKey) { setGot((g) => (Object.keys(g).length ? {} : g)); return; }
    let alive = true;
    void Promise.all(ask.map(async (o) => { const unit = angleUnitOf(o, allObjs), v = o.vel;
      return [o.id, await api.estimate({ lat: o.lat, lon: o.lon, alt: o.alt!, yaw: o.yaw, qw: o.qw, qx: o.qx, qy: o.qy, qz: o.qz, velocity: v && v[2] ? [v[0], v[1], v[2]] : null,
        angleUnit: unit === "deg" || unit === "rad" ? unit : null, kind: shownKind(o, runs), points: MOMENTS }).catch((e) => { if (alive) useApp.getState().toast({ kind: "error", text: `${translate(useApp.getState().lang, "downTitle")} · ${o.name}: ${(e as Error).message}` }); return null; })] as const; }))
      .then((r) => { if (alive) setGot(Object.fromEntries(r.filter((x) => x[1])) as Record<string, Estimate>); });
    return () => { alive = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [askKey, dataVersion]);

  const items = useRef<Item[]>([]), last = useRef<number | null>(null), viewRef = useRef(view);
  viewRef.current = view;
  const place = useCallback((at: number | null) => {
    last.current = at;
    const w = widgetRef.current;
    if (!cz || !w || !items.current.length) return;
    let changed = false;
    for (const it of items.current) {
      const k = answerAt(it.e.t, at), now = live.states.get(it.o.id);
      if (k !== it.k) { it.k = k; changed = true; draw(viewRef.current, cz, w, it); }
      it.way.show = it.point.show && !!now; it.fall.show = it.cross.show && !!now;
      if (now && it.way.show) it.way.positions = [now.drawn, it.point.position];
      if (now && it.fall.show) it.fall.positions = [now.drawn, it.cross.position];
    }
    if (changed) live.down = items.current.flatMap((it) => [it.point.show && it.point.position, it.cross.show && it.cross.position].filter((p) => !!p));
    if (changed) setKs(Object.fromEntries(items.current.map((it) => [it.o.id, it.k])));
  }, [cz, live, widgetRef]);

  useEffect(() => {
    const w = widgetRef.current;
    if (!cz || !w || !ask.some((o) => got[o.id])) return;
    const P = w.scene.primitives, lines = P.add(new cz.PolylineCollection()), labels = P.add(new cz.LabelCollection()), marks = P.add(new cz.BillboardCollection());
    items.current = ask.filter((o) => got[o.id]).map((o) => make(cz, o, got[o.id], ask.length > 1, { lines, labels, marks }));
    const S = scene3.current;
    S.notes = items.current.flatMap((it) => [it.said, it.crossSaid]);
    (window as unknown as { __svComesDown?: unknown }).__svComesDown = items.current;      // for tests
    updateRef.current();
    // the ground drawn there got finer: they stand on what is seen
    const off = w.scene.globe.tileLoadProgressEvent.addEventListener((left: number) => { if (!left && items.current.length) { for (const it of items.current) draw(viewRef.current, cz, w, it); updateRef.current(); } });
    return () => {
      off();
      items.current = []; live.down = [];
      (window as unknown as { __svComesDown?: unknown }).__svComesDown = undefined;
      S.notes = [];
      if (!w.isDestroyed()) { for (const c of [lines, labels, marks]) P.remove(c); w.scene.requestRender(); }
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cz, got, tracks, askKey, lookKey, lang, place, plot.ground]);

  // eslint-disable-next-line react-hooks/exhaustive-deps
  const shown = useMemo(() => ask.filter((o) => got[o.id]).map((o) => ({ o, e: got[o.id], k: ks[o.id] ?? -1 })), [got, ks, askKey, lookKey]);
  return { place, shown };
}
