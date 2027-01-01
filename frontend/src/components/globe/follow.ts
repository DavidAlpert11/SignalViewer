/* The camera on an object: it stays on it as it moves, at the person's angle and distance; a drag moves it off; from near enough it sits on it */
import { type RefObject, useEffect, useRef, useState } from "react";
import { pairOf } from "../../relation";
import { FLY_MS, reducedMotion, SIT_M, type C, type ObjState } from "../globe3dParts";
import type { GlobeView, Live } from "./view";

type Widget = import("cesium").CesiumWidget;
type Cart = import("cesium").Cartesian3;

/** the camera sits on an object from here: at its body, 15 m at most - a drone of half a metre was gone at 4 m, before a detail of it was seen
 *  (owner, 2026-12-26); 1.15 m at least, where the wheel stops; nobody sits on a building */
export const sitAt = (live: Live, id: string) => live.still.has(id) ? 0 : Math.max(1.15, Math.min(SIT_M, 1.15 * (live.reaches.get(id) ?? SIT_M)));

// N6 (the flat map's, 2026-12-24): *Track up* - the heading points up, from straight above to begin with (tilted after, it stays
// behind the object); dragged off the object while on it - the camera keeps that far from it until *Back to following*
const trackUpOf = (v: GlobeView) => v.plot.mapUp === "track";
const aimPoint = (cz: C, live: Live, q: ObjState) => (live.offBy
  ? cz.Matrix4.multiplyByPoint(cz.Transforms.eastNorthUpToFixedFrame(q.drawn), new cz.Cartesian3(live.offBy.e, live.offBy.n, 0), new cz.Cartesian3()) : q.drawn);
/** How the camera looks at the object it is on, in the object's own axes. Its `heading` and `pitch` are in the axes of the place under the CAMERA:
 *  read there and put back at the object they were off by the curve of the Earth between the two - a few hundredths of a degree, at every picture: while
 *  playing, half a minute raised the camera from 35 to 70 degrees above a vehicle 3.8 km away. */
export function looksAt(p: { x: number; y: number; z: number }, up: { x: number; y: number }): { heading: number; pitch: number } {
  const far = Math.hypot(p.x, p.y, p.z), flat = Math.hypot(p.x, p.y);
  return { heading: flat > 2e-3 * far ? Math.atan2(-p.x, -p.y) : Math.atan2(up.x, up.y), pitch: Math.asin(Math.max(-1, Math.min(1, -p.z / far))) };
}
function turned(cz: C, live: Live, trackUp: boolean, q: ObjState, cam: import("cesium").Camera, range: number, onIt: boolean) {
  const now = onIt ? looksAt(cam.position, cam.up) : cam;
  const h = trackUp && q.hdg !== null ? cz.Math.toRadians(q.hdg) : now.heading,
    p = Math.max(-1.569, live.upFresh ? -1.569 : now.pitch);                   // (-89.9°: from exactly above, Cesium forgets the heading)
  live.upFresh = false;
  return new cz.HeadingPitchRange(h, p, range);
}

/** The camera where its mode puts it now, for the objects where they are. */
export function placeCamera(v: GlobeView, cz: C, w: Widget, states: Map<string, ObjState>) {
  const { live, plot } = v, follow = plot.followObject, trackUp = trackUpOf(v);
  // On the object (owner, 2026-11-16: free, or on the object - nearer / further / turn, every zoom towards the
  // object itself): the camera stays on it as it moves, at the user's angle and distance - the wheel goes in
  // down to a metre, sitting on it; a change of object flies there over a moment instead of jumping
  const fs = follow ? states.get(follow) : undefined;
  const cam = w.camera;
  const fly = live.fly;
  w.scene.screenSpaceCameraController.minimumZoomDistance = fs && sitAt(live, fs.id) ? 0 : 1;       // (Cesium's wheel stops a metre before it: into a small one's body too)
  // a drag turns the look by (its distance - 1 m): next to a drone it did not turn at all
  (w.scene.screenSpaceCameraController as unknown as { _minimumRotateRate: number })._minimumRotateRate = fs ? 1.2 : 1 / 5000;
  const from = fly ? { pos: cam.positionWC.clone(), dir: cam.directionWC.clone(), up: cam.upWC.clone() } : null;
  if (fs) {
    // the distance kept on the object is the camera's in the object's frame (a jump of the time moves the
    // frame with it); entering, the distance to it
    const onIt = !cz.Matrix4.equals(cam.transform, cz.Matrix4.IDENTITY);
    const range = Math.max(live.still.has(fs.id) ? 1.15 * (live.reaches.get(fs.id) ?? 1) : Math.min(1, sitAt(live, fs.id) / 2), onIt ? cz.Cartesian3.magnitude(cam.position) : cam.positionCartographic ? cz.Cartesian3.distance(cam.positionWC, fs.drawn) : 2000);
    cam.lookAt(aimPoint(cz, live, fs), turned(cz, live, trackUp, fs, cam, range, onIt));
  }
  if (!follow) {
    cam.lookAtTransform(cz.Matrix4.IDENTITY);
    // Track up with the camera free: the view from above turns with the reference's heading, about its middle
    const lead = trackUp && cam.pitch < -1.4 ? states.get(pairOf(plot).primary ?? "") ?? states.values().next().value : undefined;
    if (lead?.hdg != null) cam.setView({ orientation: { heading: cz.Math.toRadians(lead.hdg), pitch: cam.pitch, roll: 0 } });
  }
  if (fly && from) blend(v, cz, cam, fs, fly, from);
  const fr = cam.frustum as import("cesium").PerspectiveFrustum, fov = cz.Math.toRadians(60);
  if (fr.fov !== undefined && Math.abs(fr.fov - fov) > 1e-6) fr.fov = fov;
}

/** where the mode puts the camera now, reached from where it was when the mode changed */
function blend({ live, updateRef }: GlobeView, cz: C, cam: import("cesium").Camera, fs: ObjState | undefined, fly: NonNullable<Live["fly"]>, from: { pos: Cart; dir: Cart; up: Cart }) {
  fly.fresh = false;
  const f = Math.min(1, (performance.now() - fly.t0) / FLY_MS), e = 1 - (1 - f) ** 3;
  if (fly.start === null) fly.start = from;
  if (f < 1 && fs) {
    const to = { pos: cam.positionWC.clone(), dir: cam.directionWC.clone(), up: cam.upWC.clone() };
    const s0 = fly.start;
    const mix = (a: Cart, b: Cart, norm: boolean) => {
      const v = cz.Cartesian3.lerp(a, b, e, new cz.Cartesian3());
      return norm ? cz.Cartesian3.normalize(v, v) : v;
    };
    cam.lookAtTransform(cz.Matrix4.IDENTITY);
    cam.setView({ destination: mix(s0.pos, to.pos, false), orientation: { direction: mix(s0.dir, to.dir, true), up: mix(s0.up, to.up, true) } });
    // back on the object for the next frame (its own transform: turning goes around it)
    const at = aimPoint(cz, live, fs), r = cz.Cartesian3.distance(cam.positionWC, at);
    cam.lookAt(at, new cz.HeadingPitchRange(cam.heading, Math.max(-1.569, cam.pitch), r));
    if (!fly.raf) fly.raf = requestAnimationFrame(() => { fly.raf = 0; updateRef.current(); });
  } else live.fly = null;
}

/** sitting on the object (the camera within 15 m; sitAt): its own model is hidden, and any within 20 m of it - a solution of the same
 *  vehicle would fill the view */
export function hideNear({ live, plot, scene3 }: GlobeView, cz: C, w: Widget, states: Map<string, ObjState>) {
  const S = scene3.current, cam = w.camera, fs = plot.followObject ? states.get(plot.followObject) : undefined;
  const ck = fs && cz.Cartesian3.distance(cam.positionWC, fs.drawn) < sitAt(live, fs.id) ? fs : null;
  for (const [id, q] of states) {
    const m = S.models.get(id);
    if (m && ck) m.show = !(id === ck.id || cz.Cartesian3.distance(q.drawn, ck.drawn) < sitAt(live, ck.id) * 4 / 3);
    const dr = S.drawn.get(id);
    if (dr?.label && ck && id === ck.id) dr.named = dr.label.show = false;
  }
  // P9: the models' shadows only while the camera is on an object: from far they are a pixel, and the shadow
  // pass is the effects' largest cost
  const nearCam = !!fs && !live.lighter;
  if (w.scene.shadowMap.enabled !== nearCam) w.scene.shadowMap.enabled = nearCam;
}

/** N6: another object: the camera flies there. None: it stays where it is, free at once (a flight that led nowhere took a person's next move back).
 *  Asked while rendering, so the first drawing after it already knows. */
export function useChangeOfCamera(live: Live, followObject: string | null | undefined) {
  const camKey = followObject ?? "", was = useRef(camKey);
  if (was.current === camKey) return;
  was.current = camKey;
  if (live.ownFlight) { live.ownFlight = false; live.fly = null; }
  else {
    live.flight?.stop();          // (one flight at a time: Fit everything may be on its way still)
    if (live.fly?.raf) cancelAnimationFrame(live.fly.raf);
    live.fly = followObject && !reducedMotion() ? { t0: performance.now(), fresh: true, raf: 0, start: null } : null;
  }
}

export function useFollow(v: GlobeView, { hostRef, above }: { hostRef: RefObject<HTMLDivElement | null>; above: boolean }) {
  const { cz, widgetRef, updateRef, live, plot } = v, trackUp = trackUpOf(v);
  const [dragged, setDragged] = useState(false);
  useEffect(() => { live.offBy = null; setDragged(false); }, [live, plot.followObject]);
  useEffect(() => { live.upFresh = trackUp && !!plot.followObject; if (cz) updateRef.current(); }, [cz, live, updateRef, trackUp, plot.followObject, above]);
  const backToFollow = () => { live.offBy = null; setDragged(false); updateRef.current(); };
  /* on the object: a drag from above, or with Shift at any angle, moves the map off it (else a drag turns around it); with Ctrl it
     tilts and turns at any angle - from above there was no way down (Cesium tilts only a free camera) */
  useEffect(() => {
    const w = widgetRef.current, host = hostRef.current;
    if (!cz || !w || !host || !plot.followObject) return;
    let stop = () => {};
    const down = (e: PointerEvent) => {
      const c = w.camera, cc = w.scene.screenSpaceCameraController;
      const tilt = e.ctrlKey || e.metaKey;
      if (e.button !== 0 || live.measuring || !(tilt || e.shiftKey || c.pitch < -1.4)) return;
      let x = e.clientX, y = e.clientY, on = false;
      cc.enableInputs = false;
      const move = (m: PointerEvent) => {
        if (!on && Math.hypot(m.clientX - x, m.clientY - y) < 4) return;         // (a click picks the object)
        if (tilt) {
          const k = Math.PI / Math.max(200, w.canvas.clientHeight);
          c.rotateLeft((m.clientX - x) * k); c.rotateUp((y - m.clientY) * k);
          x = m.clientX; y = m.clientY; on = true;
          updateRef.current();
          return;
        }
        const px = (2 * cz.Cartesian3.magnitude(c.position) * Math.tan(((c.frustum as import("cesium").PerspectiveFrustum).fovy ?? 0.7) / 2)) / w.canvas.clientHeight;
        const r = (x - m.clientX) * px, f = ((m.clientY - y) * px) / Math.max(0.2, Math.sin(-c.pitch)), sn = Math.sin(c.heading), cs = Math.cos(c.heading), was = live.offBy ?? { e: 0, n: 0 };
        live.offBy = { e: was.e + r * cs + f * sn, n: was.n - r * sn + f * cs };
        x = m.clientX; y = m.clientY;
        if (!on) { on = true; setDragged(true); }
        updateRef.current();
      };
      stop = () => { window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", stop); if (!w.isDestroyed()) cc.enableInputs = true; };
      window.addEventListener("pointermove", move); window.addEventListener("pointerup", stop);
    };
    host.addEventListener("pointerdown", down, true);
    return () => { stop(); host.removeEventListener("pointerdown", down, true); };
  }, [cz, plot.followObject, hostRef, live, updateRef, widgetRef]);
  // On the object: a zoom in to sitting on it (or out again) hides / shows its model - checked after each frame
  // drawn (the camera's moveEnd needs frames the request-render mode does not draw), the scene updated only
  // when the camera crosses the line
  const [sitting, setSitting] = useState(false);      // the flight display's default: shown while sitting on it
  useEffect(() => {
    const w = widgetRef.current, id = plot.followObject;
    if (!w || !cz || !id) return;
    let was: boolean | null = null;
    const off = w.scene.postRender.addEventListener(() => {
      const fs = live.states.get(id);
      if (!fs) return;
      const near = cz.Cartesian3.distance(w.camera.positionWC, fs.drawn) < sitAt(live, id);
      if (near !== was) { const first = was === null; was = near; setSitting(near); if (!first) updateRef.current(); }
    });
    return () => { off(); setSitting(false); };
  }, [cz, plot.followObject, live, updateRef, widgetRef]);
  return { trackUp, dragged, backToFollow, sitting };
}
