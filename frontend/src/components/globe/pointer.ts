/* The pointer over the 3D map: the position under it and the ground there, what the ring or the event it is on means */
import { type MutableRefObject, type RefObject, useEffect, useRef, useState } from "react";
import { api } from "../../api";
import { nearestPlace } from "../../places";
import { pairOf } from "../../relation";
import { LOWEST_GROUND, type ObjState } from "../globe3dParts";
import type { GlobeView } from "./view";

export interface MouseAt { lat: number; lon: number; prec: number; from: { name: string; d: number; brg: number } | null; place: { name: string; d: number } | null }
export interface RingTip { kind: "primary" | "secondary" | "None"; name: string; aimed?: string; x: number; y: number }

/** the ground under the mouse, as the server reads it: the globe's own answer is its drawn triangles - from far (or before the finer
 *  ones came) they are chords hundreds of kilometres long, and it said "ground -2.65 km" */
function useGroundSeen(mouseAt: MouseAt | null) {
  const [groundSeen, setGroundSeen] = useState<{ ground: number; step: number | null } | null>(null);
  const mouseLat = mouseAt?.lat, mouseLon = mouseAt?.lon;
  useEffect(() => {
    if (mouseLat === undefined || mouseLon === undefined) return;
    let live = true;
    const h = window.setTimeout(() => { void api.groundAt(mouseLat, mouseLon)
      .then((r) => { if (live) setGroundSeen(r.ground === null ? null : { ground: r.ground, step: r.step }); }).catch(() => { if (live) setGroundSeen(null); }); }, 120);
    return () => { live = false; window.clearTimeout(h); setGroundSeen(null); };
  }, [mouseLat, mouseLon]);
  return groundSeen;
}

export function usePointer({ cz, widgetRef, live, plot, objects }: GlobeView, { hostRef, eventsAt }: { hostRef: RefObject<HTMLDivElement | null>;
  eventsAt: MutableRefObject<{ pos: import("cesium").Cartesian3; text: string }[]> }) {
  // P4: the mouse's position - lat / lon (decimals by the camera's height), and distance / bearing from the reference
  const [mouseAt, setMouseAt] = useState<MouseAt | null>(null), groundSeen = useGroundSeen(mouseAt);
  const [eventTip, setEventTip] = useState<{ text: string; x: number; y: number } | null>(null);
  const [ringTip, setRingTip] = useState<RingTip | null>(null);
  const ringRef = useRef<(q: ObjState | null, x: number, y: number) => void>(() => {});
  ringRef.current = (q, x, y) => {
    if (!q || objects.length < 2) { if (ringTip) setRingTip(null); return; }
    const pr = pairOf(plot), kind = q.id === pr.primary ? "primary" : q.id === pr.secondary ? "secondary" : "None";
    const o = objects.find((k) => k.id === q.id), aimed = o?.aim && kind === "None" ? objects.find((k) => k.id === (o.aimFrom ?? pr.primary))?.name : undefined;
    if (ringTip?.name !== q.name || ringTip.kind !== kind) setRingTip({ kind, name: q.name, aimed, x, y });
  };
  useEffect(() => {
    const w = widgetRef.current, host = hostRef.current;
    if (!w || !host || !cz) return;
    let raf = 0, last: { x: number; y: number } | null = null;
    // where a pixel is on the ground: on the terrain drawn; while the whole world's one tile stands in for it (its flat faces
    // cut kilometres under the sea level), or none is drawn, on the ellipsoid
    const under = (xy: import("cesium").Cartesian2) => {
      const ray = w.camera.getPickRay(xy), p = ray ? w.scene.globe.pick(ray, w.scene) : undefined, c = p && cz.Cartographic.fromCartesian(p);
      if (c && c.height > LOWEST_GROUND) return c;
      const e = w.camera.pickEllipsoid(xy);
      return e ? cz.Cartographic.fromCartesian(e) : null;
    };
    const pick = () => {
      raf = 0;
      if (!last || w.isDestroyed()) return;
      // L7: what the ring of the object under the pointer means
      let near: ObjState | null = null, dmin = 26;
      for (const q of live.states.values()) { const s = cz.SceneTransforms.worldToWindowCoordinates(w.scene, q.drawn), d = s ? Math.hypot(s.x - last.x, s.y - last.y) : Infinity; if (d < dmin) { dmin = d; near = q; } }
      let ev: string | null = null, emin = 11;
      for (const e of eventsAt.current) { const s = cz.SceneTransforms.worldToWindowCoordinates(w.scene, e.pos), d = s ? Math.hypot(s.x - last.x, s.y - last.y) : Infinity; if (d < emin) { emin = d; ev = e.text; } }
      const at = last;
      setEventTip((was) => (ev === null ? null : was?.text === ev ? was : { text: ev, x: at.x, y: at.y }));
      ringRef.current(ev === null ? near : null, last.x, last.y);
      const c = under(new cz.Cartesian2(last.x, last.y));
      if (!c) { setMouseAt(null); return; }
      const lat = cz.Math.toDegrees(c.latitude), lon = cz.Math.toDegrees(c.longitude);
      const h = w.camera.positionCartographic?.height ?? 1000;
      const prec = Math.max(1, Math.min(8, Math.ceil(-Math.log10(Math.max(h, 1) / 1000 / 111_000))));
      const r = live.from;
      let from = null;
      if (r) {
        const g1 = cz.Cartographic.fromDegrees(r.lon, r.lat), g2 = cz.Cartographic.fromDegrees(lon, lat);
        const geo = new cz.EllipsoidGeodesic(g1, g2);
        from = { name: r.name, d: geo.surfaceDistance, brg: (cz.Math.toDegrees(geo.startHeading) + 360) % 360 };
      }
      const np = nearestPlace(lat, lon, live.places);         // P7: "1.24 km from Runway 27"
      setMouseAt({ lat, lon, prec, from, place: np ? { name: np.place.name, d: np.d } : null });
      (window as unknown as { __svReadout?: object }).__svReadout = { lat, lon };   // for tests
    };
    const move = (e: PointerEvent) => {
      const b = host.getBoundingClientRect();
      last = { x: e.clientX - b.left, y: e.clientY - b.top };
      if (!raf) raf = requestAnimationFrame(pick);                       // one update a frame
    };
    const leave = () => { last = null; setMouseAt(null); setEventTip(null); ringRef.current(null, 0, 0); };
    // P7: a right-click on the ground: its position rides on the event to the plot's menu (Add a place here…)
    const ctx = (e: MouseEvent) => {
      const b = host.getBoundingClientRect(), xy = new cz.Cartesian2(e.clientX - b.left, e.clientY - b.top);
      const c = under(xy);
      if (!c) return;
      (e as MouseEvent & { svGeo?: unknown }).svGeo = { lat: cz.Math.toDegrees(c.latitude), lon: cz.Math.toDegrees(c.longitude) };
    };
    host.addEventListener("contextmenu", ctx);
    host.addEventListener("pointermove", move);
    host.addEventListener("pointerleave", leave);
    return () => { host.removeEventListener("pointermove", move); host.removeEventListener("pointerleave", leave); host.removeEventListener("contextmenu", ctx); if (raf) cancelAnimationFrame(raf); };
  }, [cz, eventsAt, hostRef, live, widgetRef]);
  return { mouseAt, groundSeen, eventTip, ringTip };
}
