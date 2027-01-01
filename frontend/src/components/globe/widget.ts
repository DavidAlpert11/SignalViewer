/* The 3D map's life: Cesium loaded, its view made (full or light), its clicks, and its graphics memory given back when it closes */
import { type MutableRefObject, type RefObject, useEffect, useState } from "react";
import { reportError } from "../../errorReport";
import { steady } from "../../steadyCamera";
import { hasWebGL } from "../../webgl";
import { cesiumLoaded, loadCesium, lowGround, releaseWidget, softwareWebGL, TERRAIN_SIZE, type C } from "../globe3dParts";
import { type GlobeParts, type Live, noParts } from "./view";

type Widget = import("cesium").CesiumWidget;
type Cart = import("cesium").Cartesian3;

/* 2026-11-16 (Out of Memory, "Fragment shader failed to compile" on the owner's PC): Cesium's render failed once
   in the full mode on this computer - every 3D view opened after it starts in the light mode (until a reload). */
let lightOnly = false;
export const onlyLight = () => { lightOnly = true; };

function makeWidget(Cz: C, host: HTMLElement, credits: HTMLElement | null, light: boolean, live: Live): Widget {
  // P5: the tiles' URL carries the terrain version - a tile asked after finer heights arrived (fetched
  // in the background) is not the browser's cached coarse one. The provider is never replaced: that
  // drops every tile on screen and the globe went black for a moment each time heights arrived while
  // moving (owner, 2026-11-16: "every ~10 s the map turns black")
  const terrain = new Cz.CustomHeightmapTerrainProvider({
    width: TERRAIN_SIZE, height: TERRAIN_SIZE, tilingScheme: new Cz.GeographicTilingScheme(),
    callback: (x: number, y: number, level: number) => fetch(`/api/terrain/${level}/${x}/${y}?v=${live.terrainV}`)
      .then((r) => (r.ok ? r.arrayBuffer() : null)).then((b) => (b ? new Float32Array(b) : new Float32Array(TERRAIN_SIZE * TERRAIN_SIZE))),
  });
  lowGround(terrain);
  const w = new Cz.CesiumWidget(host, {
    baseLayer: false, terrainProvider: terrain, skyBox: false, skyAtmosphere: false, scene3DOnly: true,
    requestRenderMode: true, maximumRenderTimeChange: Infinity, creditContainer: credits ?? undefined,
    useBrowserRecommendedResolution: true, shadows: false,
    contextOptions: { webgl: { alpha: true } },         // the sky lies under the canvas (sky.ts)
    // the faint whole track is the only see-through thing: no order-independent translucency
    // (its shader variants were rebuilt every frame while the shown part of a track changed)
    orderIndependentTranslucency: false,
    msaaSamples: light ? 1 : 4,
    showRenderLoopErrors: false,                     // not Cesium's dead dialog: the light mode, then the still picture
  });
  steady(w.camera);                                    // (steadyCamera.ts: a map at rest is not drawn again and again)
  if (light) w.scene.globe.maximumScreenSpaceError = 4;
  else {
    // P9: sky, sunlight and shadows. The viewer was made without the sky atmosphere (with the sun and the
    // moon, whose textures are not shipped, and to keep software rendering light); the atmosphere is a
    // shader - no files - so it is on outside the light mode, with lighting from the sun of the scene's
    // clock and soft shadows of the models on the ground
    w.scene.skyAtmosphere = new Cz.SkyAtmosphere();
    w.scene.globe.enableLighting = true;
    w.scene.globe.dynamicAtmosphereLighting = true;
    w.scene.shadowMap.enabled = false;              // on while the camera is near an object (update)
    w.scene.shadowMap.softShadows = true;
    w.scene.shadowMap.size = 2048;
    w.scene.shadowMap.maximumDistance = 20000;
    w.scene.globe.shadows = Cz.ShadowMode.RECEIVE_ONLY;
  }
  if (light) {                                      // a vehicle near the ground stands on it by its shadow (near only: update)
    w.scene.shadowMap.enabled = false;
    w.scene.shadowMap.softShadows = false;
    w.scene.shadowMap.darkness = 0.5;
    w.scene.shadowMap.size = 1024;
    w.scene.shadowMap.maximumDistance = 3000;
    w.scene.globe.shadows = Cz.ShadowMode.RECEIVE_ONLY;
  }
  if (w.scene.sun) w.scene.sun.show = false;          // (their textures are not shipped)
  if (w.scene.moon) w.scene.moon.show = false;
  w.scene.globe.depthTestAgainstTerrain = true;
  w.scene.globe.preloadAncestors = false;             // (tiles nobody sees yet are not drawn for)
  w.scene.globe.showGroundAtmosphere = !light;
  w.scene.fog.enabled = true;                         // the haze of distance - and what it hides is not loaded
  return w;
}

/** a click on an object makes it the primary, with Shift the secondary (N7); while measuring, a point on the ground */
function takeClicks(Cz: C, w: Widget, live: Live, { setChosen, setMeasurePts }: Clicks) {
  const h = new Cz.ScreenSpaceEventHandler(w.scene.canvas);
  const pickAt = (e: { position: import("cesium").Cartesian2 }, second: boolean) => {
    const got = w.scene.pick(e.position) as { id?: unknown; primitive?: { id?: unknown } } | undefined;
    const id = typeof got?.id === "string" ? got.id : typeof got?.primitive?.id === "string" ? got.primitive.id : null;
    if (id) live.pick(id.startsWith("ring-") ? id.slice(5) : id, second); else if (!second) setChosen((c) => (c.length ? [] : c));
    live.focus();                              // its keys (Q / X) work after a click
  };
  h.setInputAction((e: { position: import("cesium").Cartesian2 }) => pickAt(e, true), Cz.ScreenSpaceEventType.LEFT_CLICK, Cz.KeyboardEventModifier.SHIFT);
  // a double-click on an object puts the camera on it (elsewhere the view's own double-click: Fit everything)
  h.setInputAction((e: { position: import("cesium").Cartesian2 }) => {
    const got = w.scene.pick(e.position) as { id?: unknown; primitive?: { id?: unknown } } | undefined;
    const id = typeof got?.id === "string" ? got.id : typeof got?.primitive?.id === "string" ? got.primitive.id : null;
    if (id) live.dblObj = id.startsWith("ring-") ? id.slice(5) : id;
  }, Cz.ScreenSpaceEventType.LEFT_DOUBLE_CLICK);
  h.setInputAction((e: { position: import("cesium").Cartesian2 }) => {
    if (!live.measuring) { pickAt(e, false); return; }
    const ray = w.camera.getPickRay(e.position);
    const p = (ray && w.scene.globe.pick(ray, w.scene)) || w.camera.pickEllipsoid(e.position);
    if (!p) return;
    setMeasurePts((cur) => (cur.length >= 2 ? [p] : [...cur, p]));
  }, Cz.ScreenSpaceEventType.LEFT_CLICK);
  return h;
}
interface Clicks { setChosen: (f: (c: string[]) => string[]) => void; setMeasurePts: (f: (c: Cart[]) => Cart[]) => void }

/** The camera kept above the ground, once it can be; the returned function stops the wait. */
function meetGround(w: Widget, scene3: MutableRefObject<GlobeParts>): () => void {
  let late = 0;
  // WA-11: the first terrain to arrive is coarse - a hill averaged over the valley lifted the camera off the track it had
  // just been fitted to, and it stayed there. It meets the ground only once the ground has come (or after 20 s) - and,
  // INS-L, a ground that is under it: beside a small site the camera is lower than the coarse hill, and was lifted 200 m
  const cc = w.scene.screenSpaceCameraController;
  cc.enableCollisionDetection = false;
  const solid = () => {
    if (w.isDestroyed() || cc.enableCollisionDetection) return;
    window.clearTimeout(late);
    const at = w.camera.positionCartographic, g = w.scene.globe.getHeight(at);
    if (scene3.current.fitted && g !== undefined && at.height > g + 2) { settled(); cc.enableCollisionDetection = true; } else late = window.setTimeout(solid, 2000);
  };
  late = window.setTimeout(solid, 20000);
  const settled = w.scene.globe.tileLoadProgressEvent.addEventListener((left: number) => {      // (the queue is empty for a moment between one level and the next)
    if (!w.isDestroyed()) { window.clearTimeout(late); late = window.setTimeout(solid, left === 0 && scene3.current.fitted ? 1500 : 20000); }
  });
  return () => window.clearTimeout(late);
}

export function useGlobeWidget({ hostRef, creditRef, widgetRef, scene3, live, onLoading, onRenderFailed, clicks }: { hostRef: RefObject<HTMLDivElement | null>; creditRef: RefObject<HTMLDivElement | null>;
  widgetRef: MutableRefObject<Widget | null>; scene3: MutableRefObject<GlobeParts>; live: Live; onLoading: (b: boolean) => void; onRenderFailed: () => void; clicks: Clicks }) {
  const [cz, setCz] = useState<C | null>(null);
  const [failed, setFailed] = useState<string | null>(null);
  const [lightMode, setLightMode] = useState(false);
  useEffect(() => {
    let alive = true;
    let stopWait = () => {};                            // (the camera's wait for the ground - it holds the whole view)
    let handler: import("cesium").ScreenSpaceEventHandler | null = null;
    if (!hasWebGL()) {                                  // no point loading CesiumJS: the still picture instead
      setFailed("WebGL is not available in this browser.");
      return () => { alive = false; };
    }
    onLoading(true);
    loadCesium().then((Cz) => {
      if (!alive || !hostRef.current) return;
      const light = lightOnly || softwareWebGL();
      setLightMode(light);
      try {
        const w = makeWidget(Cz, hostRef.current, creditRef.current, light, live);
        w.scene.renderError.addEventListener((_s: unknown, err: unknown) => {
          const msg = String((err as Error)?.message ?? err);
          reportError(`3D view: render failed in the ${light ? "light" : "full"} mode: ${msg}`, (err as Error)?.stack, "Globe3D");
          if (!alive) return;
          if (light) setFailed(msg); else onRenderFailed();
        });
        widgetRef.current = w;
        const S0 = scene3.current;
        S0.measure = w.scene.primitives.add(new Cz.PolylineCollection());
        S0.measurePts = w.scene.primitives.add(new Cz.PointPrimitiveCollection());
        handler = takeClicks(Cz, w, live, clicks);
        // for the tests, next to window.__sv (the app's state)
        (window as unknown as { __svGlobe?: unknown }).__svGlobe = { widget: w, Cesium: Cz };
        stopWait = meetGround(w, scene3);
        setCz(Cz);
      } catch (e) {
        setFailed(String((e as Error).message || e));
      } finally { onLoading(false); }
    }).catch((e) => { if (alive) { setFailed(String((e as Error).message || e)); onLoading(false); } });
    return () => {
      alive = false;
      stopWait();                                       // else a closed map - its scene, tiles and models - stayed in memory for 20 s more
      const w = widgetRef.current;
      widgetRef.current = null;
      if (handler && !handler.isDestroyed()) handler.destroy();   // its listeners on the document
      const g = window as unknown as { __svGlobe?: { widget: unknown } };
      if (g.__svGlobe?.widget === w) g.__svGlobe = undefined;
      scene3.current.under?.destroy();                  // (of no scene: nobody else does)
      scene3.current = noParts();
      live.linkMats.clear();
      const Cz = cesiumLoaded();
      if (w && !w.isDestroyed() && Cz) releaseWidget(Cz, w);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  return { cz, failed, lightMode };
}
