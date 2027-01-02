/* The camera of the 3D map moved by a press: to a place, over everything, by the keys; and what the rest of the app asks of it */
import { type MutableRefObject, useEffect, useRef } from "react";
import type { RunMark } from "../../api";
import { mapCameraNow, mapFly, mapLook, mapObjectAt, mapSeen, type FlyTarget } from "../../globeBridge";
import { keyIs } from "../../keymap";
import { keyOf, registerFit } from "../../keys";
import { objectAt } from "../../mapObjects";
import { placesBounds } from "../../places";
import { pairOf } from "../../relation";
import { depthOf, sideOf, sideRange } from "../../relief";
import { actions, useApp, type MapObject } from "../../store";
import { pathThin } from "../../thin";
import { fitRange, heightAt, reducedMotion, terrainAt, type C, type Track3 } from "../globe3dParts";
import { arrive, fly } from "./flight";
import { sitAt } from "./follow";
import type { Ranked } from "./names";
import { chipPlaces, panelBoxes, roomFit, type Seen3 } from "./room";
import type { ChipAt, GlobeView, Seen } from "./view";

type Cart = import("cesium").Cartesian3;

/** P7 (P9.3 makes every camera change fly): the one camera flight of this view - to a place, a saved view, a typed position. A flight
 *  leaves On the object for Free (the user then looks around). */
export function useFlights({ cz, widgetRef, live, plot }: GlobeView) {
  const flyTo = (to: FlyTarget) => {
    const w = widgetRef.current;
    if (!cz || !w) return;
    if (plot.followObject) {
      live.ownFlight = true;
      actions.setMapCamera(plot.id, null);
    }
    w.camera.lookAtTransform(cz.Matrix4.IDENTITY);
    const duration = reducedMotion() ? 0 : 1.2;
    const rad = cz.Math.toRadians;
    if (to.range === 0 && to.heading !== undefined) {
      // a saved view: the camera where it was, looking where it looked
      const destination = cz.Cartesian3.fromDegrees(to.lon, to.lat, to.alt ?? 1000), orientation = { heading: rad(to.heading), pitch: rad(to.pitch ?? -35), roll: 0 };
      fly(live, w.camera, duration, (f) => w.camera.flyTo({ ...f, destination, orientation }));
    } else {
      const h = to.alt ?? terrainAt(cz, w, to.lat, to.lon) ?? 0;
      const s = live.scene, around = s.size > 0 && s.near(to) ? Math.min(1500, Math.max(20, 1.2 * s.size)) : 1500;      // INS-L: a small site's place from near by
      const at = new cz.BoundingSphere(cz.Cartesian3.fromDegrees(to.lon, to.lat, h), 1);
      const offset = new cz.HeadingPitchRange(to.heading !== undefined ? rad(to.heading) : w.camera.heading, rad(to.pitch ?? -35), to.range ?? around);
      fly(live, w.camera, duration, (f) => w.camera.flyToBoundingSphere(at, { ...f, offset }));
    }
    (window as unknown as { __svFly?: FlyTarget }).__svFly = to;          // for tests
    w.scene.requestRender();
  };
  const flyRef2 = useRef(flyTo);
  flyRef2.current = flyTo;
  useEffect(() => {
    if (!cz) return;
    mapFly.set(plot.id, (to) => flyRef2.current(to));
    mapCameraNow.set(plot.id, () => {
      const w = widgetRef.current, c = w?.camera.positionCartographic;
      if (!w || !c) return null;
      return { lat: cz.Math.toDegrees(c.latitude), lon: cz.Math.toDegrees(c.longitude), alt: c.height, heading: cz.Math.toDegrees(w.camera.heading),
        pitch: cz.Math.toDegrees(w.camera.pitch), range: 0 };
    });
    mapLook.set(plot.id, () => {
      const w = widgetRef.current;
      if (!w) return null;
      const mid = new cz.Cartesian2(w.canvas.clientWidth / 2, w.canvas.clientHeight / 2), ray = w.camera.getPickRay(mid);
      const at = (ray && w.scene.globe.pick(ray, w.scene)) || w.camera.pickEllipsoid(mid), c = at && cz.Cartographic.fromCartesian(at);
      return c ? { lat: cz.Math.toDegrees(c.latitude), lon: cz.Math.toDegrees(c.longitude) } : null;
    });
    mapObjectAt.set(plot.id, (id) => { const q = live.states.get(id); return q ? { lat: q.lat, lon: q.lon, alt: Number.isFinite(q.alt) ? q.alt : null } : null; });
    return () => { mapFly.delete(plot.id); mapCameraNow.delete(plot.id); mapLook.delete(plot.id); mapObjectAt.delete(plot.id); };
  }, [cz, plot.id, live, widgetRef]);
  return flyTo;
}

/** fit the camera to the tracks the first time they arrive - and whenever `fitted` is taken back */
export function useFit(v: GlobeView, placesKey: string) {
  const { cz, widgetRef, scene3, live, plot, objects, tracks } = v;
  const fitView = useRef<import("cesium").Matrix4 | null>(null);
  const viewRef = useRef(v);
  viewRef.current = v;
  const settle = useRef<() => void>(() => {});          // ends the wait of the first fit
  useEffect(() => {
    const w = widgetRef.current;
    if (!cz || !w || scene3.current.fitted) return;
    const frame = (duration: number) => {
      const worth: number[] = [], pts = pointsToFit(viewRef.current, worth);
      if (!pts.length) return false;
      const bs = cz.BoundingSphere.fromPoints(pts);
      // the whole flight framed, from the south - FI 2: at the distance the narrower of the view's two angles needs (a
      // wide, short plot sees 33° up and down: 2.6 radii cut a drive's far end), and no farther than that - a 1.5 km
      // floor left a small flight a speck
      // WA-7: a run read in space is seen from its side, low - its heights and its curtain show; from the south otherwise
      // - and any track by the bar's Side view, nearly level: its heights are read as on paper
      const flat = live.seen === "side";
      const refTrack = plot.relief || flat ? tracks[pairOf(plot).primary ?? ""] ?? (flat ? Object.values(tracks)[0] : undefined) : undefined, side = refTrack ? sideOf(refTrack) : null;
      // the owner, 2026-12-24: every map can be seen from above (north up) - by the bar's camera, and so opens one saved flat
      // XY-1: on a plain ground it opens as a drawing on paper, close on the tracks (a run the app opened itself: from its side)
      const paper = plot.ground === "grid" && !plot.relief;
      if (paper && !live.fitFlies) live.seen = "above";
      const above = live.seen === "above";
      const heading = above ? 0 : side ?? 0, pitch = cz.Math.toRadians(above ? -90 : flat ? -8 : side === null ? -35 : -24);
      const range = above || side === null ? fitRange(bs.radius, w.canvas.clientWidth, w.canvas.clientHeight, paper ? 5 : undefined) : sideRange(bs.radius, w.canvas.clientWidth, w.canvas.clientHeight, depthOf(refTrack!, side));
      const room = roomFor(cz, w, pts, worth, bs.center, heading, pitch, range);
      if (room.chip !== undefined) live.onChip(room.chip);
      const offset = new cz.HeadingPitchRange(heading, pitch, room.range);
      const at = new cz.BoundingSphere(room.center, bs.radius);
      fly(live, w.camera, duration, (f) => w.camera.flyToBoundingSphere(at, { ...f, offset, complete: () => { fitView.current = cz.Matrix4.clone(w.camera.viewMatrix); f.complete?.(); } }));
      if (!duration) fitView.current = cz.Matrix4.clone(w.camera.viewMatrix);
      w.scene.requestRender();
      return true;
    };
    fitView.current = null;
    const first = !live.fitFlies;
    settle.current();
    if (!frame(live.fitFlies && !reducedMotion() ? 1.2 : 0)) { live.framed ||= live.tracksRead; return; }
    scene3.current.fitted = live.framed = true;
    live.fitFlies = true;                              // P9: every later Fit flies there
    // M5: the panels come after the first picture. Until it has settled the fit is made again for them; after that only Fit fits
    if (first) settle.current = untilSettled(cz, w, () => fitView.current, () => !viewRef.current.plot.followObject, () => { frame(0); });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cz, tracks, objects.length ? "" : placesKey]);

  /* the words keep off a panel that comes, goes or opens (names.ts): the map is drawn once for it */
  useEffect(() => {
    const w = widgetRef.current, root = w?.canvas.closest(".globe3d");
    if (!cz || !w || !root) return;
    let timer = 0, was = boxesKey(w);
    const look = () => { timer = 0; if (w.isDestroyed()) return; const now = boxesKey(w); if (now !== was) { was = now; w.scene.requestRender(); } };
    const later = () => { timer ||= window.setTimeout(look, 150); };
    const seen = new MutationObserver(later), sized = new ResizeObserver(later);
    seen.observe(root, { subtree: true, childList: true, attributes: true, attributeFilter: ["class", "style"] });
    sized.observe(root);
    return () => { window.clearTimeout(timer); seen.disconnect(); sized.disconnect(); settle.current(); };
  }, [cz, widgetRef]);
  return fitView;
}

/** how long the panels stay as they are before the first picture is settled, and the longest it is waited for */
const QUIET = 2000, LATEST = 8000, NO_GROUND = 30_000;

/** The first fit made again for the panels that arrive, until the picture has settled: QUIET ms with the ground there and no panel changing, at
 *  most LATEST after the ground came. Whatever a person does on the map - the pointer over it, a press, the wheel, a key, the focus - ends it at
 *  once, and so does anything else that moved the camera or the time. The returned function ends it. */
function untilSettled(cz: C, w: import("cesium").CesiumWidget, fitted: () => import("cesium").Matrix4 | null, free: () => boolean, again: () => void): () => void {
  const root = w.canvas.closest(".globe3d"), time = timeKey(), from = performance.now();
  let panels = boxesKey(w), quiet = from, ground = 0, timer = 0;
  root?.setAttribute("data-settling", "");             // (for the tests: the fit may still be made again)
  const end = () => { root?.removeAttribute("data-settling"); window.clearInterval(timer); for (const e of THEIRS) root?.removeEventListener(e, end, { capture: true }); };
  for (const e of THEIRS) root?.addEventListener(e, end, { capture: true, passive: true });
  timer = window.setInterval(() => {
    const at = fitted(), now = performance.now();
    if (w.isDestroyed() || !free() || time !== timeKey() || (at && !cz.Matrix4.equalsEpsilon(w.camera.viewMatrix, at, 1e-3))) { end(); return; }
    ground ||= w.scene.globe.tilesLoaded ? now : 0;
    const key = boxesKey(w);
    if (key !== panels) { panels = key; quiet = now; w.scene.requestRender(); again(); }
    else if (ground ? now - Math.max(quiet, ground) > QUIET || now - ground > LATEST : now - from > NO_GROUND) end();
  }, 250);
  return end;
}
const THEIRS = ["pointermove", "pointerdown", "wheel", "keydown", "focusin"];

const boxesKey = (w: import("cesium").CesiumWidget) => [w.canvas.clientWidth, w.canvas.clientHeight, ...panelBoxes(w.canvas).flatMap((b) => [b.x, b.y, b.w, b.h])].map((x) => Math.round(x / 8)).join();
const timeKey = () => { const c = useApp.getState().cursor; return `${c.on} ${c.t1}`; };

/** Where the fit's camera looks and from how far, so that as little of the tracks as can be is under a panel (room.ts): the sphere's middle and
 *  `range` where none is anyway; `chip`: where the folded relation chip is to stand (null: its own corner; not said: opened, it stays). */
function roomFor(cz: C, w: import("cesium").CesiumWidget, pts: Cart[], worth: number[], middle: Cart, heading: number, pitch: number, range: number): { center: Cart; range: number; chip?: ChipAt | null } {
  const enu = cz.Transforms.eastNorthUpToFixedFrame(middle), inv = cz.Matrix4.inverseTransformation(enu, new cz.Matrix4()), q = new cz.Cartesian3();
  const sh = Math.sin(heading), ch = Math.cos(heading), sp = Math.sin(pitch), cp = Math.cos(pitch);
  const right = [ch, -sh, 0], up = [-sh * sp, -ch * sp, cp], on = [sh * cp, ch * cp, sp];
  const along = (a: number[]) => a[0] * q.x + a[1] * q.y + a[2] * q.z;
  const seen = pts.map((p, i): Seen3 => { cz.Matrix4.multiplyByPoint(inv, p, q); return [along(right), along(up), along(on), worth[i]]; });
  const W = w.canvas.clientWidth, H = w.canvas.clientHeight, root = w.canvas.closest(".globe3d");
  // the folded chip alone can stand elsewhere: one a person opened stays where it is
  const chip = root?.querySelector(".dock-chip[data-card=rel]:not(.on)"), panels = panelBoxes(w.canvas, chip);
  const box = chip?.getBoundingClientRect(), chips = box ? chipPlaces(W, H, { w: box.width, h: box.height }, panels, getComputedStyle(root!).direction === "rtl") : [];
  // (Cesium's angle of 60° is the wider side's)
  const open = !!root?.querySelector(".dock-chip[data-card=rel].on");
  const got = roomFit(seen, { w: W, h: H, f: Math.max(W, H) / 2 / Math.tan(cz.Math.toRadians(30)), range }, panels, chips);
  if (!got) return { center: middle, range, chip: open ? undefined : null };
  const move = new cz.Cartesian3(got.a * right[0] + got.b * up[0], got.a * right[1] + got.b * up[1], got.a * right[2] + got.b * up[2]);
  const at = got.chip ? chips[got.chip] : null;
  return { center: cz.Matrix4.multiplyByPoint(enu, move, new cz.Cartesian3()), range: got.range,
    chip: open ? undefined : at && { ...(at.x < W / 2 ? { left: at.x } : { right: W - at.x - at.w }), ...(at.y < H / 2 ? { top: at.y } : { bottom: H - at.y - at.h }) } };
}

/** an end of a track, and what was found on it, count for so many places of its middle where not all can be clear */
const END = 60, FOUND = 20, AT_END = 5;

/** `worth`: filled beside the points, one each. */
function pointsToFit({ objects, tracks, live, ...v }: GlobeView, worth: number[] = []): Cart[] {
  const cz = v.cz!;
  const pts: Cart[] = [];
  for (const o of objects) {
    const tr = tracks[o.id];
    if (!tr) continue;
    const keep = pathThin([tr.lat, tr.lon], tr.t.length, 400);          // the extremes in view
    keep.forEach((i, k) => {
      const h = heightAt(o, tr, i);
      if (Number.isFinite(tr.lat[i]) && Number.isFinite(tr.lon[i]) && Number.isFinite(h)) {
        pts.push(cz.Cartesian3.fromDegrees(tr.lon[i], tr.lat[i], h));
        worth.push(k < AT_END || k >= keep.length - AT_END ? END : 1);
      }
    });
  }
  const missed = v.scene3.current.tags.filter((l) => (l as Ranked).svPrio === 1).map((l) => l.position);
  if (pts.length) for (const p of [...live.down, ...missed]) { pts.push(p); worth.push(FOUND); }
  if (!pts.length && !objects.length) {
    // P7: places take part in Fit only when the Map has no objects
    const b = placesBounds(live.places);
    if (b) for (const [la, lo] of [[b[0], b[1]], [b[2], b[3]], [b[0], b[3]], [b[2], b[1]]]) pts.push(cz.Cartesian3.fromDegrees(lo, la, 0));
  }
  return pts;
}

/* a run whose answer is how it met its target opens on that moment: the two where they were nearest, large enough to see what is between
   them - the whole track is one press on Fit away. Once, and only while nobody moved the camera or the time. */
export function useMeeting({ cz, widgetRef, scene3, live, plot, objects, tracks }: GlobeView, { mark, refId, kindOf, fitView }: { mark: RunMark | null; refId: string | null | undefined;
  kindOf: (o: MapObject) => string; fitView: MutableRefObject<import("cesium").Matrix4 | null> }) {
  const met = useRef(false);
  useEffect(() => {
    const w = widgetRef.current;
    if (!cz || !w || met.current || !plot.relief || !mark?.target || mark.t === null || !scene3.current.fitted || !fitView.current) return;
    const P = objects.find((o) => o.id === refId), T = objects.find((o) => o.id !== refId && (o.aim === "target" || kindOf(o) === "target"));
    const tp = P && tracks[P.id], tt = T && tracks[T.id];
    if (!P || !T || !tp || !tt) return;
    met.current = true;
    if (useApp.getState().cursor.on || !cz.Matrix4.equalsEpsilon(w.camera.viewMatrix, fitView.current, 1e-6)) return;
    const place = (o: MapObject, tr: Track3) => {
      let i = 0;
      while (i < tr.t.length - 1 && tr.t[i + 1] <= mark.t!) i++;
      const p = objectAt(tr, mark.t!, "deg"), h = (o.aim && !o.alt ? live.aimHeights.get(o.id)?.[i] : undefined) ?? heightAt(o, tr, i);
      return p && Number.isFinite(h) ? cz.Cartesian3.fromDegrees(p.lon, p.lat, h) : null;
    };
    const a = place(P, tp), b = place(T, tt);
    if (!a || !b) return;
    useApp.setState({ cursor: { ...useApp.getState().cursor, on: true, t1: mark.t, active: 1 } });
    const d = cz.Cartesian3.distance(a, b), side = sideOf(tp);
    w.camera.flyToBoundingSphere(new cz.BoundingSphere(cz.Cartesian3.midpoint(a, b, new cz.Cartesian3()), Math.max(1.6 * d, 30)), { duration: 0,
      offset: new cz.HeadingPitchRange(side ?? 0, cz.Math.toRadians(-14), fitRange(Math.max(1.6 * d, 30), w.canvas.clientWidth, w.canvas.clientHeight)) });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cz, tracks, mark, refId]);
}

/** Fit, zoom and the view's keys. */
export function useCameraKeys(v: GlobeView, { above, level, refit, setChosen }: { above: boolean; level: boolean; refit: () => void; setChosen: (c: string[]) => void }) {
  const { cz, widgetRef, scene3, updateRef, live, plot, objects } = v;
  /** Fit everything (the bar's button, a double-click): the camera Free again, every track in view */
  const fitFree = (view: Seen = above ? "above" : level ? "side" : "angle") => { live.seen = view; if (plot.followObject) actions.setMapCamera(plot.id, null); refit(); };
  // the app's Space / R reach this view's own "fit everything" when it is the active plot (keys.ts)
  const fitRef = useRef<() => void>(() => {});
  fitRef.current = () => fitFree();
  useEffect(() => registerFit(plot.id, () => fitRef.current()), [plot.id]);
  useEffect(() => { mapSeen.set(plot.id, fitFree); return () => { mapSeen.delete(plot.id); }; });
  /** + / − of the map bar: towards / away from what the camera is on (the followed object, else the ground) */
  const zoom3d = (dir: 1 | -1) => {
    const w = widgetRef.current, cz0 = cz;
    if (!w || !cz0) return;
    arrive(v);
    const fs = plot.followObject ? scene3.current.drawn.get(plot.followObject) : undefined;
    const c = w.camera, h = c.positionCartographic?.height ?? 1000;
    const d = fs && fs.label ? cz0.Cartesian3.distance(c.positionWC, fs.label.position) : h;
    // on the object: towards it, down to its middle - never past it (the wheel stops at its surface)
    c.zoomIn(fs ? (dir > 0 ? Math.max(0, Math.min(d * 0.35, d - Math.min(1.5, sitAt(live, plot.followObject!) / 2))) : -d * 0.35) : dir * Math.max(5, d * 0.35));
    updateRef.current();
  };
  /** The view's keys while it has the focus: arrows - On the object: look around
   *  it (← left, ↑ up), Free: move over the ground; + / − zoom; F the camera on the object / Free; 0 Fit
   *  everything, T the same from above; Q / Shift+Q the next / previous primary, X swaps them. Shift+arrows still step the cursor. */
  const onKey = (e: React.KeyboardEvent) => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    const w = widgetRef.current, k = keyOf(e), kl = k, cur = pairOf(plot);          // KB-1: the same keys on a Hebrew layout
    const arrow = !e.shiftKey && (k === "ArrowLeft" || k === "ArrowRight" || k === "ArrowUp" || k === "ArrowDown");
    if (arrow && w && cz) {
      arrive(v);
      const c = w.camera;
      if (plot.followObject) {
        // orbiting the object: the camera going right turns the look left; going down turns it up
        const a = cz.Math.toRadians(k === "ArrowLeft" || k === "ArrowRight" ? 10 : 5);
        if (k === "ArrowLeft") c.rotateRight(a); else if (k === "ArrowRight") c.rotateLeft(a);
        else if (k === "ArrowUp") c.rotateDown(a); else c.rotateUp(a);
      } else {
        // over the ground, along the camera's heading, a sixth of its height a step
        const hd = c.heading, f = k === "ArrowUp" ? 1 : k === "ArrowDown" ? -1 : 0, r = k === "ArrowRight" ? 1 : k === "ArrowLeft" ? -1 : 0;
        const local = new cz.Cartesian3(f * Math.sin(hd) + r * Math.cos(hd), f * Math.cos(hd) - r * Math.sin(hd), 0);
        const dir = cz.Matrix4.multiplyByPointAsVector(cz.Transforms.eastNorthUpToFixedFrame(c.positionWC), local, new cz.Cartesian3());
        c.move(cz.Cartesian3.normalize(dir, dir), Math.max(20, (c.positionCartographic?.height ?? 1000) / 6));
      }
      w.scene.requestRender();
      updateRef.current();
    } else if (k === "+" || k === "=") zoom3d(1);
    else if (k === "-" || k === "_") zoom3d(-1);
    else if (k === "0" || (k === " " && keyIs("fitView", "Space"))) fitFree();          // Space fits, as on a time plot
    else if (kl === "t" && objects.length) fitFree(above ? "angle" : "above");
    else if (kl === "f" && objects.length) actions.setMapCamera(plot.id, plot.followObject ? null : (objects.some((o) => o.id === cur.primary) ? cur.primary : objects[0].id));
    else if (kl === "q" && objects.length > 1) {
      const i = objects.findIndex((o) => o.id === cur.primary);
      const next = objects[(i + (e.shiftKey ? -1 : 1) + objects.length) % objects.length].id;
      actions.setObjectPair(plot.id, next, next === cur.secondary ? cur.primary : cur.secondary);
      setChosen([next]);
    } else if (kl === "x" && objects.length > 1 && cur.secondary) actions.setObjectPair(plot.id, cur.secondary, cur.primary);
    else return;
    e.preventDefault(); e.stopPropagation();
  };
  return { fitFree, zoom3d, onKey };
}
