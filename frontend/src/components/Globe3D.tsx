import { keyIs } from "../keymap";
import { whileMaking } from "../madeTogether";
import { steady } from "../steadyCamera";
import { joinNames, placeLabels, type PlacedLabel } from "../declutter";
import { useVectors } from "../mapVectors";
import { pathThin, trackPoints } from "../thin";
import { boundsOf, isMyMap, layerMaxZoom, myMapAttribution, useLayerDown } from "../mapLayers";
import { borderTileStats, loadCountries, loadPlaces, mapInk, nearestTown, type Place } from "./geoMap";
import { borderProvider, globeNames, mapWithBorders, type Rect } from "./globeBorders";
import type { Country } from "../worldCountries";
import MapLayers from "./MapLayers";
import HeightProfile from "./HeightProfile";
import { countRender } from "../perf";
import { runsDataKey } from "../values";
import { useEffect, useMemo, useRef, useState } from "react";
import "cesium/Build/Cesium/Widgets/CesiumWidget/CesiumWidget.css";
import { api, type MovingParts } from "../api";
import { cornerNormals, modelFields, requestMesh, useMeshVersion } from "../placeModel";
import { actions, activeTab, mapGhost, mapSpan, pickPath, recordingExtent, useApp, withTailPreview, type MapObject, type Plot } from "../store";
import { sunInEast, sunMoment } from "../sun";
import { horizonOf, withSky } from "../sky";
import { useMapPhoto } from "../mapPhoto";
import { isPhotoBase, useMapBase, isOwnBase, tileSrc } from "../mapBase";
import { globeImage, globeShot, mapSeen, mapCameraNow, mapFly, mapLook, mapObjectAt, type FlyTarget, mapTool } from "../globeBridge";
import { nearestPlace, placeIconSvg, placesBounds, shownPlaces } from "../places";
import { fmtAway, fmtCoord, fmtHud } from "../mapDefaults";
import { fmtNum, useT } from "../i18n";
import { indexSpan } from "./chartUtil";
import { keyOf, registerFit } from "../keys";
import { pairOf, relation, type At } from "../relation";
import { drawFall } from "../drawFall";
import RelationPanel, { PairIcon } from "./RelationPanel";
import MapScale from "./MapScale";
import MapBar from "./MapBar";
import { altAt, angleUnitOf, bearing, colorRuns, derivedAttitude, fmtDistance, groundDistance, objectAt, trackColors, trackKey, trackRequest, trackTime, visualOrder, type TrackColors, shownObjects, mapCamera, positionOpen, recordingOf, hasOwnAttitude, fallOffers, isFoldedFall, AIM_MARK } from "../mapObjects";
import { labelsOf, stateColor } from "../values";
import TrackKeys from "./TrackKeys";
import { DockCard } from "./MapDock";
import { useSmallPane } from "./useSmallPane";
import { hasWebGL } from "../webgl";
import { reportError } from "../errorReport";
import { markNoPosition } from "../noPosition";
import FlightDisplay from "./FlightDisplay";
import MiniMap from "./MiniMap";
import { errorAlong, errorColor } from "../relation";
import { loadRunModes } from "../runModes";
import { anglesAt, isTarget, movingRun, shownKind, statedReach } from "../movingParts";
import { ownGlb } from "../ownVehicle";
import { drawnPx, gapOf, isLarger, poleOf, reachOf, ringSize, sceneOf, standsStill } from "../sceneSize";
import { camHintSeen } from "../hints";
import { gridProvider, stepOf } from "./mapGrid";
import { depthOf, reliefLines, sideOf, sideRange } from "../relief";
import { bodyTint, cesiumLoaded, fitRange, FLY_MS, HALO, heightAt, isCoarse, loadCesium, lowGround, LOWEST_GROUND, markHeight, ratesAt, reducedMotion, releaseWidget, SIT_M, MODEL_PX, MODEL_PX_NEAR, passHeights, softwareWebGL, spanOf, stepWords, terrainAt, TERRAIN_SIZE, trackMaterial, turnParts, TRACK_POINTS, wholeTint, type C, type ObjState, type Readout, type Track3 } from "./globe3dParts";

/* The 3D view: the earth with the app's own terrain (bundled elevation) and map tiles (offline or
   online, as the map plot), the plot's objects as 3D models at the timeline's time - position,
   heading, pitch and roll - with their tracks and names, and a camera that can follow one.
   CesiumJS is loaded only when a 3D plot is shown, and nothing is fetched from the internet: no
   Cesium ion, its workers and data files come with the app (/cesium/). */

/* 2026-11-16 (Out of Memory, "Fragment shader failed to compile" on the owner's PC): Cesium's render failed once
   in the full mode on this computer - every 3D view opened after it starts in the light mode (until a reload). */
let lightOnly = false;

interface Props { plot: Plot; index: number; onLoading: (b: boolean) => void; emptyText: string; onFailed?: (reason: string) => void }

/** The 3D view, made again in the light mode when Cesium's render fails in the full mode (a shader the graphics
 *  driver cannot compile, a lost context); a failure in the light mode shows the still picture instead (onFailed). */
export default function Globe3D(props: Props) {
  const [gen, setGen] = useState(0);
  return <Globe3DView key={gen} {...props} onRenderFailed={() => { lightOnly = true; setGen((g) => g + 1); }} />;
}

function Globe3DView({ plot, onLoading, emptyText, onFailed, onRenderFailed }: Props & { onRenderFailed: () => void }) {
  countRender("Globe3D");
  const t = useT();
  const lang = useApp((s) => s.lang);
  const theme = useApp((s) => s.theme);
  const base = useMapBase();
  // a recording whose place is not known is on no map: a plain ground, squared in metres (mapGrid.ts)
  const plain = plot.ground === "grid";
  // FI 5b: borders and names over the offline map and the photos (the Borders switch of the background picker),
  // and whenever the offline map stands in for an online layer that does not answer
  const borders = useApp((s) => s.geoBorders);
  const photoOn = useApp((s) => s.geoPhoto), [where, setWhere] = useState<{ lat: number; lon: number } | null>(null), photoAt = useMapPhoto(photoOn && !plain ? where : null);
  const [east, setEast] = useState(false);                // the sun is in the east: the landscape is lit from there too
  const photo = photoOn && !plain ? photoAt : null;
  // (only the landscape has them: another ground is not laid again for a sunrise or a photo - it lost its borders)
  const landEast = base === "land" && east, landPhoto = base === "land" ? photo : null;
  const drawnGround = base === "land" && !plain;            // said on the picture itself, whatever else is taken off it
  const layerDown = useLayerDown(base, !isOwnBase(base));
  const ownBorders = !plain && (borders && (isOwnBase(base) || isPhotoBase(base))) || layerDown;
  const onPhoto = isPhotoBase(base) && !layerDown;
  const landLines = useApp((s) => s.geoLandLines);
  const bordersInMap = ownBorders && !onPhoto && (base !== "land" || landLines);              // drawn into the offline map's tiles (globeBorders.ts)
  const [countries, setCountries] = useState<Country[] | null>(null);
  const [unnamed, setUnnamed] = useState(false);          // no town in the picture
  const [mapPlaces, setMapPlaces] = useState<Place[] | null>(null);
  useEffect(() => {
    if (!ownBorders) return;                                  // (the data is loaded when first needed)
    let alive = true;
    void loadCountries().then((c) => { if (alive) setCountries(c); });
    void loadPlaces().then((p) => { if (alive) setMapPlaces(p); });
    return () => { alive = false; };
  }, [ownBorders]);
  // U6: the time under the pointer over a time plot of this tab - a faint point for each object there
  const pointerT = useApp((s) => (s.pointer && activeTab(s.ws).plots.some((p) => p.id === s.pointer!.plotId) ? s.pointer.t : null));
  const pointerRef = useRef<number | null>(null);
  pointerRef.current = pointerT;
  const playMode = useApp((s) => s.playMode);
  const windowSec = useApp((s) => s.windowSec);
  const dataVersion = useApp((s) => s.dataVersion);
  const logs = useApp((s) => s.logs);
  const runsKey = useApp((s) => runsDataKey(s.runs));
  const hostRef = useRef<HTMLDivElement>(null);
  const creditRef = useRef<HTMLDivElement>(null);
  const [cz, setCz] = useState<C | null>(null);
  const [failed, setFailed] = useState<string | null>(null);
  const [lightMode, setLightMode] = useState(false);
  const widgetRef = useRef<import("cesium").CesiumWidget | null>(null);
  const handlerRef = useRef<import("cesium").ScreenSpaceEventHandler | null>(null);
  const terrainV = useRef(0);                         // P5: the terrain version new tiles are asked with
  // P4: the mouse's position - lat / lon (decimals by the camera's height),
  // the ground there, and distance / bearing from the reference
  const refState = useRef<{ name: string; lat: number; lon: number } | null>(null);
  const [mouseAt, setMouseAt] = useState<{ lat: number; lon: number; prec: number; from: { name: string; d: number; brg: number } | null;
    place: { name: string; d: number } | null } | null>(null);
  /* the ground under the mouse, as the server reads it: the globe's own answer is its drawn triangles - from far (or before the finer
     ones came) they are chords hundreds of kilometres long, and it said "ground -2.65 km" */
  const [groundSeen, setGroundSeen] = useState<{ ground: number; step: number | null } | null>(null);
  const mouseLat = mouseAt?.lat, mouseLon = mouseAt?.lon;
  useEffect(() => {
    if (mouseLat === undefined || mouseLon === undefined) return;
    let live = true;
    const h = window.setTimeout(() => { void api.groundAt(mouseLat, mouseLon)
      .then((r) => { if (live) setGroundSeen(r.ground === null ? null : { ground: r.ground, step: r.step }); }).catch(() => { if (live) setGroundSeen(null); }); }, 120);
    return () => { live = false; window.clearTimeout(h); setGroundSeen(null); };
  }, [mouseLat, mouseLon]);
  const offline = useApp((s) => s.offlineOnly || s.offlineForced);   // no fetching: nothing finer can arrive
  // P6: `objects` are the ones drawn (and fitted); `allObjs` every one, for lookups (a borrowed attitude)
  const allObjs: MapObject[] = useMemo(() => plot.objects ?? [], [plot.objects]);
  const objects: MapObject[] = useMemo(() => shownObjects(plot), [plot.objects]);   // eslint-disable-line react-hooks/exhaustive-deps
  const objKey = objects.map((o) => trackKey(o, allObjs)).join("|");
  const tw = useApp((s) => s.mapPrefs.trackWidth);          // P8: the track's width
  const mapNames = useApp((s) => s.mapPrefs.names);
  const chainOf = useApp((s) => s.chainOf), falls = useMemo(() => fallOffers(allObjs, chainOf), [allObjs, chainOf]);
  useApp((s) => s.mapPrefs.coords);                         // the readout re-renders with it
  useApp((s) => s.mapPrefs.units);
  // P7: the places drawn on this Map (the session's and My places, shown ones)
  useApp((s) => s.ws.places);
  useApp((s) => s.myPlaces);
  const places = shownPlaces();
  const placesKey = JSON.stringify(places.map((p) => [p.id, p.kind, p.lat, p.lon, p.alt, p.top, p.icon, p.color, p.name, p.points, p.model]));
  const meshVer = useMeshVersion();                       // a model's triangles arrived (or failed): draw again
  const placesRef = useRef(places);
  placesRef.current = places;
  /* what the models, lines and labels are built from: they are rebuilt only when this changes - not
     for every change of the plot (time of its own, camera, primary object...), which gives a new
     objects array each time and made the models vanish while they loaded again */
  const kindKey = objects.map((o) => `${o.kind}${o.kindSet ? "!" : ""}`).join("|");
  const objLook = objects.map((o) => [o.id, o.kind, o.kindSet ? 1 : 0, o.color, o.name, o.size, o.trail, o.altRef, angleUnitOf(o, allObjs), o.track, derivedAttitude(o, allObjs), o.model ? JSON.stringify(modelFields(o.model)) : ""].join(":")).join("|");
  const [tracks, setTracks] = useState<Record<string, Track3>>({});
  const clean = !!plot.clean;                             // a picture for others: no names, rings, events, distances or boxes
  // the objects chosen by a press on the map (the compared one too, with Shift): only they and the followed one have a ring
  const [chosen, setChosen] = useState<string[]>([]);
  const moving = useRef<Map<string, MovingParts>>(new Map());
  // INS-L: how large the scene is - the poles and the models follow it (sceneSize.ts)
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const scene = useMemo(() => sceneOf(objects.flatMap((o) => (tracks[o.id] ? [tracks[o.id]] : [])), places), [tracks, objKey, placesKey]);
  const pole = poleOf(scene.size);
  const sceneRef = useRef(scene);
  sceneRef.current = scene;
  const ownModels = useRef(new WeakMap<object, string[]>());   // the models of a person's own file: the parts of it that can turn
  const ownReach = useRef(new WeakMap<object, number>());   // a model's half size as its file has it
  const reaches = useRef(new Map<string, number>());        // each object's half size as drawn (m)
  // a person's own file on a point that does not move (a building): its true size at every distance, and never hidden
  const still = useRef(new Set<string>());
  /** the camera sits on an object from here: at its body, 15 m at most - a drone of half a metre was gone at 4 m, before a detail of it was seen
   *  (owner, 2026-12-26); 1.15 m at least, where the wheel stops; nobody sits on a building */
  const sitAt = (id: string) => still.current.has(id) ? 0 : Math.max(1.15, Math.min(SIT_M, 1.15 * (reaches.current.get(id) ?? SIT_M)));
  /* per object, built once (when the objects or their data change) and only moved as time passes:
     rebuilding lines, colours (materials) and labels every frame held playback below 1 fps */
  interface Drawn { idx: number[]; /** after which of its points it has no place until the next one: no line there */ cuts: Set<number>; pos: import("cesium").Cartesian3[]; full: import("cesium").Polyline | null; part: import("cesium").Polyline | null;
    fullMat: import("cesium").Material | null; label: import("cesium").Label | null;
    /** its name is asked for now (one of a few at one place is written with the others: joinNames) */
    named?: boolean; name?: string; joined?: boolean; mark?: import("cesium").Label;
    recent?: import("cesium").Polyline | null; drop?: import("cesium").Polyline | null; disc?: import("cesium").PointPrimitive | null;
    /** a coloured track: one line per stretch of one colour (a, b: its points in pos), each with its faint whole copy */
    runs?: { a: number; b: number; line: import("cesium").Polyline; faint: import("cesium").Polyline }[] }
  // two line collections: the whole tracks (only rebuilt with the data) and the parts shown (change as time passes)
  const scene3 = useRef<{ models: Map<string, import("cesium").Model>; lines: import("cesium").PolylineCollection | null; parts: import("cesium").PolylineCollection | null;
    labels: import("cesium").LabelCollection | null; links: import("cesium").PolylineCollection | null; linkLabels: import("cesium").LabelCollection | null;
    events: import("cesium").PointPrimitiveCollection | null; eventLabels: import("cesium").LabelCollection | null;
    measure: import("cesium").PolylineCollection | null; measurePts: import("cesium").PointPrimitiveCollection | null;
    ghosts: import("cesium").PointPrimitiveCollection | null;      // U6: each object at the time under the pointer
    drops: import("cesium").PolylineCollection | null; discs: import("cesium").PointPrimitiveCollection | null; recent: import("cesium").PolylineCollection | null; relief: import("cesium").PolylineCollection | null;   // P9, WA-7
    rings: import("cesium").PointPrimitiveCollection | null;       // N7: the primary and the secondary marked
    drawn: Map<string, Drawn>; fitted: boolean }>({ models: new Map(), lines: null, parts: null, labels: null, links: null, linkLabels: null,
      events: null, eventLabels: null, measure: null, measurePts: null, ghosts: null, rings: null, drops: null, discs: null, recent: null, relief: null, drawn: new Map(), fitted: false });
  /* the dashed line material of each colour, made once (a new material per frame is costly) */
  const linkMats = useRef(new Map<string, import("cesium").Material>());
  const linkMat = (c: import("cesium").Color) => {
    const k = c.toCssColorString();
    let m = linkMats.current.get(k);
    if (!m && cz) { m = cz.Material.fromType("PolylineDash", { color: c, dashLength: 14 }); linkMats.current.set(k, m); }
    return m!;
  };
  const [readout, setReadout] = useState<Readout | null>(null);
  /* measuring a distance on the ground: on / off, and the points clicked */
  const [measuring, setMeasuring] = useState(false);
  const measuringRef = useRef(false);
  measuringRef.current = measuring;
  const [measurePts, setMeasurePts] = useState<import("cesium").Cartesian3[]>([]);
  /* its own time: shown and played here (every frame), written to the plot only when it settles
     (pause, end of a drag, detaching) - not into the undo history at 60 per second */
  const detached = plot.ownTime !== null && plot.ownTime !== undefined;
  const [ownT, setOwnT] = useState<number | null>(detached ? plot.ownTime! : null);
  const ownRef = useRef<number | null>(ownT);
  ownRef.current = detached ? ownT : null;
  const ownTRef = useRef(ownT);
  ownTRef.current = ownT;
  const [ownPlaying, setOwnPlaying] = useState(false);
  const [ownSpeed, setOwnSpeed] = useState(1);
  useEffect(() => { if (!detached) { setOwnT(null); setOwnPlaying(false); } else if (ownT === null) setOwnT(plot.ownTime!); },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [detached]);

  /* ------------------------------------------------------------- the globe */
  useEffect(() => {
    let alive = true;
    let late = 0;                                       // (the camera's wait for the ground, below - it holds the whole view)
    const mats = linkMats.current;                     // (the same map for the whole life of the view)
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
        // P5: the tiles' URL carries the terrain version - a tile asked after finer heights arrived (fetched
        // in the background) is not the browser's cached coarse one. The provider is never replaced: that
        // drops every tile on screen and the globe went black for a moment each time heights arrived while
        // moving (owner, 2026-11-16: "every ~10 s the map turns black")
        const terrain = new Cz.CustomHeightmapTerrainProvider({
          width: TERRAIN_SIZE, height: TERRAIN_SIZE, tilingScheme: new Cz.GeographicTilingScheme(),
          callback: (x: number, y: number, level: number) => fetch(`/api/terrain/${level}/${x}/${y}?v=${terrainV.current}`)
            .then((r) => (r.ok ? r.arrayBuffer() : null)).then((b) => (b ? new Float32Array(b) : new Float32Array(TERRAIN_SIZE * TERRAIN_SIZE))),
        });
        lowGround(terrain);
        const w = new Cz.CesiumWidget(hostRef.current, {
          baseLayer: false, terrainProvider: terrain, skyBox: false, skyAtmosphere: false, scene3DOnly: true,
          requestRenderMode: true, maximumRenderTimeChange: Infinity, creditContainer: creditRef.current ?? undefined,
          useBrowserRecommendedResolution: true, shadows: false,
          contextOptions: { webgl: { alpha: true } },         // the sky lies under the canvas (sky.ts)
          // the faint whole track is the only see-through thing: no order-independent translucency
          // (its shader variants were rebuilt every frame while the shown part of a track changed)
          orderIndependentTranslucency: false,
          msaaSamples: light ? 1 : 4,
          showRenderLoopErrors: false,                     // not Cesium's dead dialog: the light mode, then the still picture
        });
        steady(w.camera);                                    // (steadyCamera.ts: a map at rest is not drawn again and again)
        w.scene.renderError.addEventListener((_s: unknown, err: unknown) => {
          const msg = String((err as Error)?.message ?? err);
          reportError(`3D view: render failed in the ${light ? "light" : "full"} mode: ${msg}`, (err as Error)?.stack, "Globe3D");
          if (!alive) return;
          if (light) setFailed(msg); else onRenderFailed();
        });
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
        widgetRef.current = w;
        const S0 = scene3.current;
        S0.measure = w.scene.primitives.add(new Cz.PolylineCollection());
        S0.measurePts = w.scene.primitives.add(new Cz.PointPrimitiveCollection());
        // measuring: two clicks on the ground (a third starts again)
        const h = new Cz.ScreenSpaceEventHandler(w.scene.canvas);
        handlerRef.current = h;
        // N7: not measuring - a click on an object makes it the primary, with Shift the secondary
        const pickAt = (e: { position: import("cesium").Cartesian2 }, second: boolean) => {
          const got = w.scene.pick(e.position) as { id?: unknown; primitive?: { id?: unknown } } | undefined;
          const id = typeof got?.id === "string" ? got.id : typeof got?.primitive?.id === "string" ? got.primitive.id : null;
          if (id) pickRef.current(id.startsWith("ring-") ? id.slice(5) : id, second); else if (!second) setChosen((c) => (c.length ? [] : c));
          rootFocus.current();                              // its keys (Q / X) work after a click
        };
        h.setInputAction((e: { position: import("cesium").Cartesian2 }) => pickAt(e, true), Cz.ScreenSpaceEventType.LEFT_CLICK, Cz.KeyboardEventModifier.SHIFT);
        // a double-click on an object puts the camera on it (elsewhere the view's own double-click: Fit everything)
        h.setInputAction((e: { position: import("cesium").Cartesian2 }) => {
          const got = w.scene.pick(e.position) as { id?: unknown; primitive?: { id?: unknown } } | undefined;
          const id = typeof got?.id === "string" ? got.id : typeof got?.primitive?.id === "string" ? got.primitive.id : null;
          if (id) dblObj.current = id.startsWith("ring-") ? id.slice(5) : id;
        }, Cz.ScreenSpaceEventType.LEFT_DOUBLE_CLICK);
        h.setInputAction((e: { position: import("cesium").Cartesian2 }) => {
          if (!measuringRef.current) { pickAt(e, false); return; }
          const ray = w.camera.getPickRay(e.position);
          const p = (ray && w.scene.globe.pick(ray, w.scene)) || w.camera.pickEllipsoid(e.position);
          if (!p) return;
          setMeasurePts((cur) => (cur.length >= 2 ? [p] : [...cur, p]));
        }, Cz.ScreenSpaceEventType.LEFT_CLICK);
        // for the tests, next to window.__sv (the app's state)
        (window as unknown as { __svGlobe?: unknown }).__svGlobe = { widget: w, Cesium: Cz };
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
        setCz(Cz);
      } catch (e) {
        setFailed(String((e as Error).message || e));
      } finally { onLoading(false); }
    }).catch((e) => { if (alive) { setFailed(String((e as Error).message || e)); onLoading(false); } });
    return () => {
      alive = false;
      window.clearTimeout(late);                        // else a closed map - its scene, tiles and models - stayed in memory for 20 s more
      const w = widgetRef.current;
      widgetRef.current = null;
      if (handlerRef.current && !handlerRef.current.isDestroyed()) handlerRef.current.destroy();   // its listeners on the document
      handlerRef.current = null;
      const g = window as unknown as { __svGlobe?: { widget: unknown } };
      if (g.__svGlobe?.widget === w) g.__svGlobe = undefined;
      scene3.current = { models: new Map(), lines: null, parts: null, labels: null, links: null, linkLabels: null,
        events: null, eventLabels: null, measure: null, measurePts: null, ghosts: null, rings: null, drops: null, discs: null, recent: null, relief: null, drawn: new Map(), fitted: false };
      mats.clear();
      const Cz = cesiumLoaded();
      if (w && !w.isDestroyed() && Cz) releaseWidget(Cz, w);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // seen from near, the landscape's coarse tiles (far hills, and the first to come) have no border in them: one pixel of the line,
  // enlarged, painted whole hills yellow
  const [high, setHigh] = useState(false), linesFrom = base === "land" && !high ? 9 : 0;
  const gridStep = useMemo(() => (plain && Object.keys(tracks).length ? stepOf(tracks) : 0), [plain, tracks]);
  /* map tiles on the ground: the offline map always underneath (it fills in where online tiles fail) */
  useEffect(() => {
    const w = widgetRef.current;
    if (!cz || !w) return;
    const dark = theme === "dark";
    w.imageryLayers.removeAll();
    // the sky is under the canvas (sky.ts), or the atmosphere; the globe under the tiles a neutral land
    w.scene.backgroundColor = new cz.Color(0, 0, 0, 0);
    const land = getComputedStyle(document.documentElement).getPropertyValue("--map-land").trim();
    w.scene.globe.baseColor = cz.Color.fromCssColorString(base === "land" && !plain ? (dark ? "#1c2630" : "#8fa2a6") : land || (dark ? "#232c2b" : "#dfe4da"));     // (what is seen until the map's own tiles come)
    if (plain) {
      w.imageryLayers.addImageryProvider(gridProvider(cz, gridStep, dark));
      mapIn.current = true;
      w.scene.requestRender();
      return;
    }
    const merc = new cz.WebMercatorTilingScheme();
    const off = dark ? "offline_topo_dark" : "offline_topo";
    const offCredit = "Natural Earth · Terrain Tiles (Mapzen: SRTM, GMTED2010, ETOPO1) · © OpenStreetMap contributors";
    // FI 5b: with Borders on, the offline map's tiles carry the borders (drawn into them here - no layer more)
    // (hd: a tile twice as sharp, for no more tiles; the landscape covers it all - nothing under it)
    // with no graphics card the ground is sampled more simply: 60 % more frames a second, a little softer far away
    const add = (p: import("cesium").ImageryProvider) => w.imageryLayers.add(new cz.ImageryLayer(p, lightMode ? { maximumAnisotropy: 2 } : {}));
    const own = (src: string, last: number, credit: string, q: string, onDark: boolean) => add(bordersInMap && countries
      ? mapWithBorders(cz, (z, x, y) => `/api/tiles/${src}/${z}/${x}/${y}?hd=1${q}`, last, credit, countries, mapInk(onDark), lightMode ? 0.7 : 0.85, linesFrom)
      : new cz.UrlTemplateImageryProvider({ url: `/api/tiles/${src}/{z}/{x}/{y}?hd=1${q}`, maximumLevel: last, tilingScheme: merc, credit }));
    if (base === "land") own(tileSrc(base, dark), layerMaxZoom(base), t("mlLandCredit"), landEast ? "&sun=e" : "", true);
    else own(off, 14, offCredit, "", false);
    if (!isOwnBase(base))                                       // O1: an online layer chosen by hand; M4: My maps too ("my:<id>", their own last zoom and credit)
      add(new cz.UrlTemplateImageryProvider({ url: `/api/tiles/${encodeURIComponent(tileSrc(base, dark))}/{z}/{x}/{y}`,
        maximumLevel: layerMaxZoom(base), tilingScheme: merc, ...(isMyMap(base) ? { credit: myMapAttribution(base) } : {}) }));
    // a real photo of this place that is on this computer already lies over the drawn ground, by itself (app/photo.py)
    if (landPhoto) add(new cz.UrlTemplateImageryProvider({ url: `/api/tiles/photo/{z}/{x}/{y}?dark=${dark ? 1 : 0}`,
      minimumLevel: 0, maximumLevel: 19, tilingScheme: merc, credit: landPhoto.startsWith("my:") ? myMapAttribution(landPhoto) : "Tiles © Esri — Esri, Maxar, Earthstar Geographics, GIS User Community" }));
    // while the first tiles come, the globe enlarges the whole world's: one pixel of a road or a border filled the screen in
    // orange or lilac. The map is shown once they are here (or when none came for 20 s; on a slow computer they come for longer - never past a minute)
    const show = () => { for (let i = 0; i < w.imageryLayers.length; i++) w.imageryLayers.get(i).alpha = 1; mapIn.current = true; w.scene.requestRender(); };
    let late = 0, off2 = () => {};
    if (base === "land") show();                            // (a coarse tile of the landscape is soft ground: it fills in as it comes)
    if (!mapIn.current) {
      for (let i = 0; i < w.imageryLayers.length; i++) w.imageryLayers.get(i).alpha = 0;
      const done = () => { off2(); window.clearTimeout(late); if (!w.isDestroyed()) show(); };
      const t0 = performance.now(), wait = () => { window.clearTimeout(late); late = window.setTimeout(done, Math.max(0, Math.min(20000, t0 + 60000 - performance.now()))); };
      off2 = w.scene.globe.tileLoadProgressEvent.addEventListener((left: number) => { if (left === 0 && framed.current) done(); else wait(); });
      wait();
    }
    w.scene.requestRender();
    return () => { off2(); window.clearTimeout(late); };
  }, [cz, base, theme, bordersInMap, countries, lightMode, t, landPhoto, landEast, linesFrom, plain, gridStep]);
  const mapIn = useRef(false);                          // the map's own tiles have been here once
  const tracksRead = useRef(false), framed = useRef(false);  // the tracks were read; the camera stands where it begins (on them, or there is nothing to fit)
  /* until then the camera saw the whole earth from far: a white pane with the names of countries on nothing. The canvas is
     seen from the first frame that has ground in it (or after 20 s, whatever has come) */
  const [arrived, setArrived] = useState(false);
  // the sky under the canvas follows the horizon (sky.ts); with a graphics card the atmosphere is drawn over it
  useEffect(() => {
    const w = widgetRef.current, host = hostRef.current;
    if (!cz || !w || !host) return;
    let last = NaN;
    return w.scene.preRender.addEventListener(() => {
      const y = Math.round(Math.max(-600, Math.min(4000, horizonOf(w.camera, host.clientHeight))));
      if (framed.current) { const up = w.camera.positionCartographic.height; setHigh((was) => up > (was ? 1e5 : 1.5e5)); }
      if (y !== last) { last = y; host.style.setProperty("--horizon", `${y}px`); }
    });
  }, [cz]);
  // the map waits while many signals are made (madeTogether.ts): drawn by software it took the page's time from them
  useEffect(() => {
    const w = widgetRef.current;
    if (!cz || !w) return;
    return whileMaking((on) => { if (!w.isDestroyed()) w.useDefaultRenderLoop = !on; });
  }, [cz]);
  useEffect(() => {
    const w = widgetRef.current;
    if (!cz || !w || arrived) return;
    const look = () => {
      if (!framed.current) return;
      const ray = w.camera.getPickRay(new cz.Cartesian2(w.canvas.clientWidth / 2, w.canvas.clientHeight / 2));
      if (ray && w.scene.globe.pick(ray, w.scene)) setArrived(true);
    };
    const off = w.scene.postRender.addEventListener(look);
    const late = window.setTimeout(() => setArrived(true), 20000);
    return () => { off(); window.clearTimeout(late); };
  }, [cz, arrived]);

  /* FI 5b: the names (labels) and, over a photo, the borders as a layer of their own on top of it - added and
     taken away by themselves */
  useEffect(() => {
    const w = widgetRef.current;
    const hook = window as unknown as { __svGlobeBorders?: { layer: boolean; how: string; names: string[]; zoom: number; passMs: number; tiles: typeof borderTileStats } };
    hook.__svGlobeBorders = { layer: false, how: "", names: [], zoom: NaN, passMs: 0, tiles: borderTileStats };      // for tests
    if (!cz || !w || !ownBorders || !countries) return;
    const ink = mapInk(onPhoto || base === "land");
    const layer = onPhoto ? w.imageryLayers.addImageryProvider(borderProvider(cz, countries, ink, lightMode ? 0.7 : 0.85)) : null;
    hook.__svGlobeBorders.layer = true;
    hook.__svGlobeBorders.how = layer ? "over" : "in the map";
    // the names keep off what the Map itself writes: the objects' names (and the objects), the events, the places
    const taken = (): Rect[] => {
      const out: Rect[] = [];
      const add = (l: import("cesium").Label, body = false) => {
        if (!l.show) return;
        const p = cz.SceneTransforms.worldToWindowCoordinates(w.scene, l.position);
        if (!p) return;
        out.push({ x: p.x + l.pixelOffset.x - 4, y: p.y + l.pixelOffset.y - 9, w: l.text.length * 6.6 + 12, h: 18 });
        if (body) out.push({ x: p.x - 16, y: p.y - 16, w: 32, h: 32 });
      };
      for (const d of scene3.current.drawn.values()) if (d.label) add(d.label, true);
      for (const c of [scene3.current.eventLabels, placeGfx.current.labels]) if (c) for (let i = 0; i < c.length; i++) add(c.get(i));
      return out;
    };
    const stop = globeNames(cz, w, { countries, places: mapPlaces ?? [], lang, ink, family: getComputedStyle(document.body).fontFamily, max: lightMode ? 60 : 90, taken, ready: () => mapIn.current,
      onShown: (names, zoom, ms, towns) => { setUnnamed(zoom >= 9 && !towns); const h = hook.__svGlobeBorders; if (h) { h.names = names; h.zoom = zoom; h.passMs = Math.max(h.passMs, ms); } } });
    w.scene.requestRender();
    return () => {
      stop();
      if (layer && !w.isDestroyed() && w.imageryLayers.contains(layer)) { w.imageryLayers.remove(layer); w.scene.requestRender(); }
    };
  }, [cz, base, theme, ownBorders, onPhoto, countries, mapPlaces, lang, lightMode]);

  /* P5: finer ground arrived (terrarium fetched in the background): the tiles asked from now on carry the new
     version (those on screen keep theirs until the view asks them again - no reload of the whole globe) */
  useEffect(() => {
    if (!cz || offline) return;
    const h = window.setInterval(() => {
      void fetch("/api/terrain/version").then((r) => (r.ok ? r.json() : null)).then((d: { version: number } | null) => {
        if (d) terrainV.current = d.version;
      }).catch(() => {});
    }, 4000);
    return () => window.clearInterval(h);
  }, [cz, offline]);

  /* ------------------------------------------------------------- objects */
  useEffect(() => {
    if (failed) return;                                 // (the still picture is made by the server)
    let cancelled = false;
    (async () => {
      const out: Record<string, Track3> = {};
      const empty: string[] = [];
      const open = useApp.getState().runs;
      for (const o of shownObjects(plot)) {
        if (!positionOpen(o, open)) continue;                         // its file closed: nothing to ask for
        try {
          const r = await api.objectTrack(trackRequest(o, plot.objects ?? []));
          if (r.valid === 0) { empty.push(o.id); continue; }           // P2: no position - drawn as nothing, not in Fit
          out[o.id] = { t: r.t, lat: r.lat, lon: r.lon, yaw: r.yaw, course: r.course, units: r.units, alt: r.alt, pitch: r.pitch, roll: r.roll, ground: r.ground, groundStep: r.groundStep, color: r.color };
        } catch { /* a signal no longer open */ }
      }
      // WA-14: the recording's own surfaces, rotors and wheels; none found - the model stands as it is
      const parts = new Map<string, MovingParts>(), asked = new Map<string, Promise<MovingParts | null>>();
      for (const o of shownObjects(plot)) {
        const run = out[o.id] && !plot.partsStill ? movingRun(o, plot.objects ?? [], open) : null, kind = shownKind(o, open), key = `${run}|${kind}`;
        if (!run) continue;
        if (!asked.has(key)) asked.set(key, api.moving(run, kind).catch(() => null));
        const got = await asked.get(key)!;
        if (got?.parts.length) parts.set(o.id, got);
      }
      if (!cancelled) { moving.current = parts; tracksRead.current = true; setTracks(out); markNoPosition(shownObjects(plot).map((o) => o.id), empty); }
    })();
    return () => { cancelled = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [objKey, dataVersion, runsKey, failed, plot.partsStill, kindKey]);

  /* a track coloured by a mode or a value (as on the map) */
  const allRuns = useApp((s) => s.runs);
  /** the pairs that are one vehicle: under 20 m apart most of the time; a truth and what measures it, of one recording, also when
   *  the one is late or far off (100 m) */
  const oneVehicle = useMemo(() => {
    const out = new Set<string>(), list = objects.filter((o) => !o.aim && tracks[o.id]);
    const own = (o: MapObject) => (["truth", "navigation", "receiver"].includes(o.cls ?? "") ? recordingOf(o.lat, allRuns) : null);
    list.forEach((a, i) => list.slice(i + 1).forEach((b) => {
      const ta = tracks[a.id], tb = tracks[b.id];
      const e = errorAlong(ta, (k) => heightAt(a, ta, k), tb, (k) => heightAt(b, tb, k));
      if (e && (e.same || (e.median < 100 && own(a) && own(a) === own(b)))) { out.add(`${a.id}|${b.id}`); out.add(`${b.id}|${a.id}`); }
    }));
    return out;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tracks, objKey]);
  /** a "target" that goes where the vehicle goes is where it was told to be: the vehicle's own shape - a ball there would cover it */
  const setpoints = objects.filter((o) => !o.kindSet && isTarget(o.name) && objects.some((q) => oneVehicle.has(`${o.id}|${q.id}`))).map((o) => o.id).join("|");
  const kindOf = (o: MapObject) => shownKind(setpoints.split("|").includes(o.id) ? { ...o, name: undefined } : o, allRuns);
  const objColors = useMemo(() => {
    const out: Record<string, TrackColors> = {};
    for (const o of objects) {
      const tr = tracks[o.id];
      if (!tr?.color || !o.trackColor || o.trackColor === "object" || !o.colorSig) continue;
      const c = trackColors(o.trackColor, tr.color, labelsOf(allRuns, o.colorSig) ?? null, (x) => fmtNum(x, lang, 4), (x) => stateColor(x, theme));
      if (c) out[o.id] = c;
    }
    // P9: the pair is one vehicle - without a graphics card the error surface is not drawn: the compared track is coloured
    // by its distance from the reference instead
    const pr = pairOf(plot), P = pr.primary ? tracks[pr.primary] : undefined, Q = pr.secondary ? tracks[pr.secondary] : undefined;
    if (lightMode && P && Q && pr.secondary && !plot.relHidden && !plot.relPlace && plot.errorSurface !== false && !out[pr.secondary]) {
      const alt = (tr: Track3) => (i: number) => (tr.alt ? tr.alt[i] : NaN);
      const e = errorAlong(Q, alt(Q), P, alt(P), Q.t.length);
      if (e?.same) {
        const at: (string | null)[] = new Array(Q.t.length).fill(null);
        for (const r of e.rows) at[r.i] = errorColor(e.p95 > 0 ? r.d / e.p95 : 0);
        out[pr.secondary] = { at, key: [], ramp: { lo: 0, hi: e.p95, colors: [errorColor(0), errorColor(0.5), errorColor(1)] } };
      }
    }
    return out;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [objects, tracks, allRuns, lang, theme, lightMode, plot.primaryObject, plot.relatedObjects, plot.relHidden, plot.relPlace, plot.errorSurface]);

  /* F6: the objects' arrows along their tracks, at the object's own height (heightAt at the arrow's moment);
     the longest a twentieth of the arrows' extent */
  const vecs = useVectors(objects);
  const vecColl = useRef<import("cesium").PolylineCollection | null>(null);
  useEffect(() => {
    const w = widgetRef.current;
    if (!cz || !w) return;
    if (vecColl.current) { w.scene.primitives.remove(vecColl.current); vecColl.current = null; }
    const coll = new cz.PolylineCollection();
    let n = 0;
    for (const o of objects) {
      const v = vecs[o.id], tr = tracks[o.id];
      if (!v || !tr || !(v.max > 0) || !tr.t.length) continue;
      const la0 = Math.min(...v.lat), la1 = Math.max(...v.lat), lo0 = Math.min(...v.lon), lo1 = Math.max(...v.lon);
      const cosl = Math.cos(((la0 + la1) / 2) * Math.PI / 180);
      const span = Math.hypot((la1 - la0) * 111320, (lo1 - lo0) * 111320 * cosl);
      const L = Math.max(30, span / 20);
      const mat = cz.Material.fromType("PolylineArrow", { color: cz.Color.fromCssColorString(o.color) });
      for (let i = 0; i < v.t.length; i++) {
        const spd = Math.hypot(v.vn[i], v.ve[i]);
        if (!(spd > 0)) continue;
        let k = tr.t.findIndex((x) => x >= v.t[i]);
        if (k < 0) k = tr.t.length - 1;
        const h = heightAt(o, tr, k);
        if (!Number.isFinite(h)) continue;
        const len = (spd / v.max) * L;
        const dLat = (v.vn[i] / spd) * len / 111320, dLon = (v.ve[i] / spd) * len / (111320 * cosl);
        coll.add({ positions: [cz.Cartesian3.fromDegrees(v.lon[i], v.lat[i], h), cz.Cartesian3.fromDegrees(v.lon[i] + dLon, v.lat[i] + dLat, h)],
          width: 8, material: mat });
        n++;
      }
    }
    if (n) vecColl.current = w.scene.primitives.add(coll);
    (window as unknown as { __svGlobeVectors?: number }).__svGlobeVectors = n;   // for tests
    w.scene.requestRender();
    return () => { if (vecColl.current && !w.isDestroyed()) { w.scene.primitives.remove(vecColl.current); vecColl.current = null; } };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cz, vecs, tracks, objects]);

  /* models (one per object; rebuilt when the objects change) */
  useEffect(() => {
    const w = widgetRef.current;
    if (!cz || !w) return;
    const S = scene3.current;
    for (const m of S.models.values()) w.scene.primitives.remove(m);
    S.models.clear();
    if (S.lines) w.scene.primitives.remove(S.lines);
    if (S.parts) w.scene.primitives.remove(S.parts);
    if (S.labels) w.scene.primitives.remove(S.labels);
    S.lines = w.scene.primitives.add(new cz.PolylineCollection());
    S.parts = w.scene.primitives.add(new cz.PolylineCollection());
    if (S.links) w.scene.primitives.remove(S.links);
    if (S.linkLabels) w.scene.primitives.remove(S.linkLabels);
    S.links = w.scene.primitives.add(new cz.PolylineCollection());
    S.linkLabels = w.scene.primitives.add(new cz.LabelCollection());
    S.labels = w.scene.primitives.add(new cz.LabelCollection());
    // W9: the log's event labels yield where they would overlap - an object's name first, then a mode, then the
    // events (declutter.ts), checked a few times a second after a frame, not every frame
    let lastDeclutter = 0, again = 0;
    const offDeclutter = w.scene.postRender.addEventListener(() => {     // removed with the models (one per view)
      const now = performance.now();
      const G = scene3.current;
      // (the view is drawn on request: a frame too soon asks for one more, or the names would stay as they were)
      if (now - lastDeclutter < 150) { if (!again) again = window.setTimeout(() => { again = 0; if (!w.isDestroyed()) w.scene.requestRender(); }, 160); return; }
      lastDeclutter = now;
      // R48-E2: two objects at one point (a comparison's two flights at take-off) print their names over each other:
      // a name that would touch an earlier one moves down a line (screen space, so it follows the camera)
      // - and objects at one place are named together, in one label
      let moved = false;
      const placed: { x: number; y: number; w: number; h: number }[] = [], points: { x: number; y: number }[] = [], named: { d: Drawn; p: { x: number; y: number } }[] = [];
      for (const d of G.drawn.values()) {
        const p = d.label && d.named ? cz.SceneTransforms.worldToWindowCoordinates(w.scene, d.label.position) : undefined;
        if (p) { named.push({ d, p }); points.push(p); }
      }
      const said = joinNames(named.map(({ d, p }) => ({ ...p, name: d.name ?? "" })));
      named.forEach(({ d }, i) => {
        const l = d.label!, text = said[i];
        d.joined = text === null;
        if (l.show !== !d.joined) { l.show = !d.joined; moved = true; }
        if (text !== null && l.text !== text) { l.text = text; moved = true; }
      });
      if (sizeRings.current(w)) moved = true;
      for (const { d, p } of named) {
        const l = d.label!;
        if (d.joined) continue;
        const wpx = l.text.length * 6.4 + 8, hpx = 15;
        let dy = -22;
        const rect = () => ({ x: p.x + 22, y: p.y + dy - hpx / 2, w: wpx, h: hpx });
        let r = rect();
        for (let k = 0; k < 8 && placed.some((b) => r.x < b.x + b.w && b.x < r.x + r.w && r.y < b.y + b.h && b.y < r.y + r.h); k++) { dy += hpx; r = rect(); }
        placed.push(r);
        if (l.pixelOffset.y !== dy) { l.pixelOffset = new cz.Cartesian2(22, dy); moved = true; }
      }
      // a distance on a line gives way to the names (two objects at one point: the relation box says it)
      for (let k = 0; G.linkLabels && k < G.linkLabels.length; k++) {
        const l = G.linkLabels.get(k), p = String(l.id ?? "").startsWith("distance ") ? cz.SceneTransforms.worldToWindowCoordinates(w.scene, l.position) : undefined;
        if (!p) continue;
        const wpx = l.text.length * 6.4, x0 = p.x - wpx / 2, free = !points.some((q) => Math.hypot(q.x - p.x, q.y - p.y) < 20)
          && !placed.some((b) => x0 < b.x + b.w && b.x < x0 + wpx && p.y - 12 < b.y + b.h && b.y < p.y + 4);
        if (free) placed.push({ x: x0, y: p.y - 12, w: wpx, h: 16 });            // (the modes' names keep off it)
        if (free) crowded.current.delete(String(l.id)); else crowded.current.add(String(l.id));
        if (l.show !== free) { l.show = free; moved = true; }
      }
      if (moved) w.scene.requestRender();
      if (!G.eventLabels || !G.eventLabels.length) return;
      // OR-D1: a mode's or an event's name takes the first free place around its point - right or left of it, below or
      // above - clear of the objects' markers and names (the name "Copter" sat on its own model, "STABILIZE" on the
      // vehicle); with no place free it is hidden (its dot stays, hover names it)
      const obstacles = placed.map((r) => ({ ...r }));
      for (const p of points) obstacles.push({ x: p.x - 20, y: p.y - 20, w: 40, h: 40 });          // the model, at its least size
      const labels: import("cesium").Label[] = [];
      const want: PlacedLabel[] = [];
      for (let i = 0; i < G.eventLabels.length; i++) {
        const l = G.eventLabels.get(i);
        const p = cz.SceneTransforms.worldToWindowCoordinates(w.scene, l.position);
        const wpx = l.text.length * 6.4 + 8, hpx = 15;
        labels.push(l);
        want.push({ x: p ? p.x : NaN, y: p ? p.y : NaN, w: wpx, h: hpx, prio: (l as unknown as { svPrio?: number }).svPrio ?? 2,
          places: [[8, 3], [8, -hpx - 3], [-wpx - 8, 3], [-wpx - 8, -hpx - 3]] });
      }
      const at = placeLabels(want, obstacles);
      let changed = false;
      labels.forEach((l, i) => {
        const k = at[i], v = k >= 0;
        if (l.show !== v) { l.show = v; changed = true; }
        if (v) {
          const [dx, dy] = want[i].places[k];
          const off = new cz.Cartesian2(dx, dy + want[i].h / 2);       // the label is centred on its box (CENTER)
          if (!cz.Cartesian2.equals(l.pixelOffset, off)) { l.pixelOffset = off; changed = true; }
        }
      });
      if (changed) w.scene.requestRender();
    });
    if (S.ghosts) w.scene.primitives.remove(S.ghosts);
    S.ghosts = w.scene.primitives.add(new cz.PointPrimitiveCollection());
    if (S.rings) w.scene.primitives.remove(S.rings);
    S.rings = w.scene.primitives.add(new cz.PointPrimitiveCollection());
    // P9: each object reads in space - a drop line to the ground, a soft dark disc under it, its last 10 s
    for (const c of [S.drops, S.discs, S.recent]) if (c) w.scene.primitives.remove(c);
    S.drops = w.scene.primitives.add(new cz.PolylineCollection());
    S.discs = w.scene.primitives.add(new cz.PointPrimitiveCollection());
    S.recent = w.scene.primitives.add(new cz.PolylineCollection());
    let alive = true;
    (async () => {
      for (const o of objects) {
        if (o.aim) continue;                              // N10: a point aimed at has no model - a mark (update)
        let ownUrl = "";                                   // given back when the model is read, or when it will not be
        try {
          const own = o.model ? await ownGlb(o) : null;      // a person's own file; it cannot be read: said once, the kind's model
          ownUrl = own?.url ?? "";
          if (!alive || w.isDestroyed()) return;
          const m = await cz.Model.fromGltfAsync({
            id: o.id,                                       // N7: a click on it picks it (scene.pick)
            url: own?.url ?? `/models/${kindOf(o)}.glb`, minimumPixelSize: Math.round((o.size ?? 26) * MODEL_PX), maximumScale: 50000,
            forwardAxis: cz.Axis.X,
            shadows: cz.ShadowMode.ENABLED,                 // P9
            // N5: an attitude not its own (from motion, borrowed) - see-through
            // (a car or a ship goes where it points: its course is its heading, nothing to doubt)
            ...(derivedAttitude(o, allObjs) && !["vehicle", "ship"].includes(kindOf(o))
              ? { color: cz.Color.fromCssColorString(o.color).withAlpha(0.5), colorBlendMode: cz.ColorBlendMode.MIX, colorBlendAmount: 0.75, silhouetteColor: cz.Color.WHITE.withAlpha(0.85), silhouetteSize: HALO }
              : { customShader: bodyTint(cz, o.color),
                // a light edge, as the track's; not on a solution that flies inside the truth: two edges there were one white blot
                ...(o.track === "dash" ? {} : { silhouetteColor: cz.Color.fromCssColorString(o.color), silhouetteSize: HALO }) }),
          });
          if (!alive || w.isDestroyed()) return;
          m.show = false;
          m.readyEvent.addEventListener(() => updateRef.current());       // its own size is known only now
          if (own) { ownModels.current.set(m, own.parts); ownUrl = ""; m.readyEvent.addEventListener(() => URL.revokeObjectURL(own.url)); }
          w.scene.primitives.add(m);
          S.models.set(o.id, m);
        } catch { /* model file missing: the object shows as its track and name */ } finally { if (ownUrl) URL.revokeObjectURL(ownUrl); }
      }
      if (alive) update();
    })();
    return () => { alive = false; if (!w.isDestroyed()) offDeclutter(); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cz, objKey, objLook, setpoints]);

  /* tracks (precomputed positions, two lines: whole / the part shown) and labels, once per data */
  useEffect(() => {
    const S = scene3.current;
    const w = widgetRef.current;
    if (!cz || !w || !S.lines || !S.parts || !S.labels) return;
    S.lines.removeAll();
    S.parts.removeAll();
    S.labels.removeAll();
    S.drawn.clear();
    const font = `600 13px ${getComputedStyle(document.body).fontFamily}`;
    for (const o of objects) {
      const tr = tracks[o.id];
      if (!tr || !tr.t.length) continue;
      const col = cz.Color.fromCssColorString(o.color);
      // every jump of the position or height kept (CLAUDE.md: no point left out of a picture)
      const hs = Float64Array.from({ length: tr.t.length }, (_, i) => heightAt(o, tr, i));
      // a point aimed at with no height of its own: at the height the vehicle passed it - on the ground far below, every one looked missed
      const ref = o.aim && !o.alt ? objects.find((x) => x.id === refId) : undefined, rt = ref && tracks[ref.id];
      if (ref && rt) passHeights(ref, rt, tr, hs);
      aimHeights.current.set(o.id, ref && rt ? hs : null);
      const idx: number[] = [], pos: import("cesium").Cartesian3[] = [];
      const { keep, cuts } = trackPoints([tr.lat, tr.lon, hs], tr.t.length, TRACK_POINTS);
      for (const i of keep) { idx.push(i); pos.push(cz.Cartesian3.fromDegrees(tr.lon[i], tr.lat[i], hs[i])); }
      const d: Drawn = { idx, cuts, pos, full: null, part: null, fullMat: null, label: null };
      const cols = objColors[o.id];
      // N5: a navigation solution dashed, a receiver as points (short dashes: one per fix at most zooms)
      const wd = o.track === "points" ? tw * 1.6 : tw;
      const solid = objects.some((x) => x !== o && !x.aim && !x.track && x.trail !== false && tracks[x.id]);
      const mat = (c = col) => trackMaterial(cz, c, wd, o.track === "dash" ? [10, 18] : o.track === "points" ? [4, 10] : undefined, solid);
      if (o.trail !== false && pos.length > 1 && (cols || cuts.size)) {
        // coloured: a line per stretch of one colour; the trail / the timeline's mode cut them in update (owner,
        // 2026-12-08: the trail holds with the track coloured by the modes too), a faint copy of each for the rest
        // (one colour with holes in it: a line per stretch it has a place in, by its own look)
        const at = idx.map((i) => (cols ? cols.at[i] : o.color)), w0 = cols ? tw + 0.5 : wd;
        const look = (c: import("cesium").Color) => (cols ? trackMaterial(cz, c, w0) : mat(c));
        d.runs = [];
        for (const r of colorRuns(at, 0, at.length, cuts)) if (r.b - r.a > 0) {
          const end = cuts.has(r.b - 1) ? r.b : Math.min(pos.length, r.b + 1);
          if (end - r.a < 2) continue;                     // (one place between two holes has no line)
          const c = cz.Color.fromCssColorString(r.color), seg = pos.slice(r.a, end);
          d.runs.push({ a: r.a, b: end,
            faint: S.lines.add({ positions: seg, width: w0 + 2 * HALO, show: false, material: look(c.withAlpha(0.3)) }),
            line: S.parts.add({ positions: seg, width: w0 + 2 * HALO, material: look(c) }) });
        }
      } else if (o.trail !== false && pos.length > 1) {
        d.fullMat = mat();
        d.full = S.lines.add({ positions: pos, width: wd + 2 * HALO, material: d.fullMat });
        d.part = S.parts.add({ positions: pos, width: wd + 2 * HALO, material: mat(), show: false });
      }
      // a place alone between two holes has no line: a dot (no point is left out of a picture)
      if (o.trail !== false && !o.aim && cuts.size) pos.forEach((p, i) => { if ((cuts.has(i) || i === pos.length - 1) && (cuts.has(i - 1) || !i))
        S.labels!.add({ position: p, text: "●", font: `600 ${Math.round(tw * 2 + 6)}px ${getComputedStyle(document.body).fontFamily}`, fillColor: cols?.at[idx[i]] ? cz.Color.fromCssColorString(cols.at[idx[i]]!) : col,
          horizontalOrigin: cz.HorizontalOrigin.CENTER, verticalOrigin: cz.VerticalOrigin.CENTER, disableDepthTestDistance: Number.POSITIVE_INFINITY }); });
      if (!lightMode && S.recent && S.drops && S.discs && pos.length > 1) {
        // P9: the last 10 s brighter and wider over the whole track (a glow that fades to its sides), the drop
        // line and the disc - moved as the time passes (update)
        d.recent = S.recent.add({ positions: pos.slice(0, 2), width: tw + 5, show: false,
          material: cz.Material.fromType("PolylineGlow", { color: col.brighten(0.35, new cz.Color()), glowPower: 0.22, taperPower: 1 }) });
        d.drop = S.drops.add({ positions: pos.slice(0, 2), width: 1.2, show: false, material: cz.Material.fromType("PolylineDash", { color: col.withAlpha(0.8), dashLength: 8 }) });
        d.disc = S.discs.add({ position: pos[0], pixelSize: 18, color: cz.Color.BLACK.withAlpha(0.3), show: false });
      }
      // a lon / lat line has no object to say where it began and ended: a green and a red dot, as the lines of a map always had
      if (o.id.startsWith("line-") && pos.length > 1) for (const [p, c] of [[pos[0], "#2da44e"], [pos[pos.length - 1], "#e5484d"]] as const)
        S.labels.add({ position: p, text: "●", font: `600 18px ${getComputedStyle(document.body).fontFamily}`, fillColor: cz.Color.fromCssColorString(c), outlineColor: cz.Color.WHITE,
          outlineWidth: 4, style: cz.LabelStyle.FILL_AND_OUTLINE, horizontalOrigin: cz.HorizontalOrigin.CENTER, verticalOrigin: cz.VerticalOrigin.CENTER, disableDepthTestDistance: Number.POSITIVE_INFINITY });
      if (o.aim === "waypoint" || o.aim === "target") {      // N10: the points it held, numbered in their order (a path with hundreds is no list)
        const held = pos.filter((p, i) => !i || !cz.Cartesian3.equalsEpsilon(p, pos[i - 1], 0, 0.01));
        if (held.length <= 60) for (const p of held) {      // a thin line down to the ground: over which point it is
          const c = cz.Cartographic.fromCartesian(p), low = (plot.ground === "grid" ? 0 : terrainAt(cz, w, cz.Math.toDegrees(c.latitude), cz.Math.toDegrees(c.longitude))) ?? tr.ground?.[0] ?? 0;
          if (c.height - low > 2) S.lines.add({ positions: [p, cz.Cartesian3.fromRadians(c.longitude, c.latitude, low)], width: 1, material: cz.Material.fromType("Color", { color: col.withAlpha(0.55) }) });
        }
        if (held.length > 1 && held.length <= 60) held.forEach((p, i) => S.labels!.add({ position: p, text: String(i + 1), font: `600 12px ${getComputedStyle(document.body).fontFamily}`,
          fillColor: cz.Color.WHITE, showBackground: true, backgroundColor: col.withAlpha(0.95), backgroundPadding: new cz.Cartesian2(4, 2),
          pixelOffset: new cz.Cartesian2(0, 14), horizontalOrigin: cz.HorizontalOrigin.CENTER, verticalOrigin: cz.VerticalOrigin.CENTER, disableDepthTestDistance: Number.POSITIVE_INFINITY }));
      }
      // by its shape, as in the report (mapimage.AIM_MARK): a ring is what is chosen, nothing else
      if (o.aim) d.mark = S.labels.add({ position: pos[0] ?? cz.Cartesian3.ZERO, text: AIM_MARK[o.aim], show: false,
        font: `600 20px ${getComputedStyle(document.body).fontFamily}`, fillColor: col, outlineColor: cz.Color.WHITE, outlineWidth: 4, style: cz.LabelStyle.FILL_AND_OUTLINE,
        horizontalOrigin: cz.HorizontalOrigin.CENTER, verticalOrigin: cz.VerticalOrigin.CENTER, disableDepthTestDistance: Number.POSITIVE_INFINITY });
      d.label = S.labels.add({ position: pos[0] ?? cz.Cartesian3.ZERO, text: visualOrder(o.name) || " ", font, fillColor: cz.Color.WHITE, show: false,
        outlineColor: cz.Color.fromCssColorString("#0b1118"), outlineWidth: 3, style: cz.LabelStyle.FILL_AND_OUTLINE,
        pixelOffset: new cz.Cartesian2(22, -22), disableDepthTestDistance: Number.POSITIVE_INFINITY });
      d.name = visualOrder(o.name);
      S.drawn.set(o.id, d);
    }
    updateRef.current();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cz, tracks, objKey, objLook, objColors, tw, lightMode]);

  const aimHeights = useRef(new Map<string, Float64Array | null>());
  const [level, setLevel] = useState(false);              // ... or level, from the side
  /* WA-7: the reference's track in space: the curtain to the ground - on by itself only from the side, where the height is the
     question - and its attitude along the way, when asked; each a choice in Tools. A clean picture has neither */
  const curtain = !clean && (plot.curtain ?? level), along = !clean && !!plot.attitudeTrack;
  // (compared with a receiver, which has no attitude: the solution beside it is drawn)
  const flown = pairOf(plot), held = (id: string | null | undefined) => !!objects.find((x) => x.id === id && (x.roll || x.pitch || x.qw));
  const refId = !held(flown.primary) && held(flown.secondary) ? flown.secondary : flown.primary;
  // only an attitude that was recorded: not one worked out from the way it went, nor another object's
  const refObj = objects.find((x) => x.id === refId) ?? objects.find((x) => !x.aim), canAlong = !!refObj && !refObj.aim && hasOwnAttitude(refObj);
  useEffect(() => {
    const w = widgetRef.current;
    const S = scene3.current;
    if (!cz || !w) return;
    if (S.relief) w.scene.primitives.remove(S.relief);
    S.relief = null;
    const o = curtain || (along && canAlong) ? refObj : undefined, tr = o && tracks[o.id];
    if (!o || !tr) { w.scene.requestRender(); return; }
    const feet: { line: import("cesium").Polyline; at: import("cesium").Cartographic; low: number; tall: number }[] = [], under: import("cesium").Polyline[] = [];
    const lines = S.relief = w.scene.primitives.add(new cz.PolylineCollection()) as import("cesium").PolylineCollection;
    (lines as unknown as { svRelief: boolean }).svRelief = true;                                   // (for tests)
    const col = cz.Color.fromCssColorString(o.color);
    for (const line of reliefLines(o, tr, angleUnitOf(o, allObjs))) {
      if (!(line.kind === "craft" ? along && canAlong : curtain)) continue;
      const drawn = lines.add({ positions: line.points.map((p) => cz.Cartesian3.fromDegrees(p[0], p[1], p[2])), width: line.kind === "craft" ? 1.5 : line.kind === "ground" ? 2 : 1,
        material: cz.Material.fromType("Color", { color: col.withAlpha(line.kind === "craft" ? 0.85 : line.kind === "ground" ? 0.55 : 0.35) }),
        // the outlines are for the whole way seen at once: near one, it would hide the model itself (WA-14)
        ...(line.kind === "craft" ? { distanceDisplayCondition: new cz.DistanceDisplayCondition(18 * spanOf(line.points), Number.MAX_VALUE) } : {}) });
      const [top, foot] = line.points;
      if (line.kind === "drop") feet.push({ line: drawn, at: cz.Cartographic.fromDegrees(foot[0], foot[1]), low: foot[2], tall: top[2] - foot[2] });
      else if (line.kind === "ground") under.push(drawn);
    }
    /* A line of the curtain stands on the ground DRAWN there, or it is not drawn: while the map arrives (and from very far) the
       ground is the world's coarse one, tens of metres off, and the lines ended in mid-air - a false height */
    const stand = () => {
      let off = 0, changed = false;
      for (const f of feet) {
        const g = w.scene.globe.getHeight(f.at), ok = g === undefined || Math.abs(g - f.low) <= Math.max(5, 0.05 * f.tall);
        if (!ok) off++;
        if (f.line.show !== ok) { f.line.show = ok; changed = true; }
      }
      for (const l of under) { const ok = off <= feet.length / 4; if (l.show !== ok) { l.show = ok; changed = true; } }
      if (changed) w.scene.requestRender();
    };
    let seenAt = 0;
    const offStand = feet.length ? w.scene.postRender.addEventListener(() => { const now = performance.now(); if (now - seenAt > 200 || w.scene.globe.tilesLoaded) { seenAt = now; stand(); } }) : () => {};
    stand();
    w.scene.requestRender();
    return () => { if (!w.isDestroyed()) offStand(); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cz, tracks, objKey, objLook, curtain, along, canAlong, refId]);
  // WA-7: a recording that is no flight log has its modes from the run's check (chain_answer.py `modes`)
  const refRun = recordingOf(objects.find((x) => x.id === refId)?.lat, useApp.getState().runs) ?? "";
  const chainModes = useApp((s) => (plot.relief ? s.chainOf[refRun]?.res.answer?.modes : undefined));
  // ... and on a map a person made, once its Events are asked for, from its phase signal (runModes.ts)
  const ownModes = useApp((s) => s.runModes[refRun]), refInfo = useApp((s) => s.runs.find((r) => r.id === refRun));
  const askedEvents = plot.showEvents === true || plot.showEvents === "dots";
  const wantModes = askedEvents && !logs[refRun] && !!refInfo, refVersion = refInfo?.version ?? "";
  useEffect(() => { if (wantModes) void loadRunModes(refRun, refVersion); }, [wantModes, refRun, refVersion]);
  const checkModes = chainModes?.length ? chainModes : wantModes && ownModes?.version === refVersion ? ownModes.at : undefined;

  const eventsAt = useRef<{ pos: import("cesium").Cartesian3; text: string }[]>([]);
  const [eventTip, setEventTip] = useState<{ text: string; x: number; y: number } | null>(null);
  /* the log's events on the tracks: a mark where the object was at each event (errors red, warnings
     amber, mode changes blue), with its text */
  useEffect(() => {
    const w = widgetRef.current;
    const S = scene3.current;
    if (!cz || !w) return;
    if (S.events) w.scene.primitives.remove(S.events);
    if (S.eventLabels) w.scene.primitives.remove(S.eventLabels);
    const pts = new cz.PointPrimitiveCollection(), labs = new cz.LabelCollection();
    S.events = w.scene.primitives.add(pts);
    S.eventLabels = w.scene.primitives.add(labs);
    eventsAt.current = [];
    if (plot.showEvents === false || clean) { w.scene.requestRender(); return; }
    const font = `500 11px ${getComputedStyle(document.body).fontFamily}`;
    const col = { error: "#e5534b", warning: "#f2a93b", mode: "#4f8cff" } as Record<string, string>;
    for (const o of objects) {
      const tr = tracks[o.id];
      const L = logs[o.lat.slice(0, o.lat.indexOf("/"))];
      const modes = !L && o.id === refId ? checkModes?.map((m) => ({ kind: "mode", level: undefined, t: m.t, text: m.name })) : undefined;
      if (!tr || (!L && !modes)) continue;
      for (const ev of modes ?? L.events) {
        const kind = ev.kind === "mode" ? "mode" : ev.level === "error" ? "error" : ev.level === "warning" ? "warning" : null;
        if (!kind) continue;
        const te = ev.t + (L?.timeOffset || 0);
        const p = objectAt(tr, te, angleUnitOf(o, allObjs));
        if (!p) continue;
        let i = 0;
        while (i < tr.t.length - 1 && tr.t[i + 1] <= te) i++;
        const hh = heightAt(o, tr, i);
        if (!Number.isFinite(hh)) continue;
        const pos = cz.Cartesian3.fromDegrees(p.lon, p.lat, hh);
        eventsAt.current.push({ pos, text: ev.text });
        pts.add({ id: `event-${eventsAt.current.length - 1}`, position: pos, pixelSize: 9, color: cz.Color.fromCssColorString(col[kind]), outlineColor: cz.Color.WHITE, outlineWidth: 1.5,
          disableDepthTestDistance: Number.POSITIVE_INFINITY });
        // the modes' names are on the strip over the map: here their dots, the name on a hover (Events: Names writes them)
        if (plot.showEvents === "dots" || (kind === "mode" && plot.showEvents !== true)) continue;
        const lab = labs.add({ position: pos, text: visualOrder(ev.text.length > 40 ? ev.text.slice(0, 39) + "…" : ev.text), font, fillColor: cz.Color.WHITE,
          outlineColor: cz.Color.fromCssColorString("#0b1118"), outlineWidth: 3, style: cz.LabelStyle.FILL_AND_OUTLINE, pixelOffset: new cz.Cartesian2(8, 10),
          verticalOrigin: cz.VerticalOrigin.CENTER, showBackground: true, backgroundColor: cz.Color.fromCssColorString("#0b1118").withAlpha(0.45),
          disableDepthTestDistance: Number.POSITIVE_INFINITY, ...(plot.relief ? {} : { translucencyByDistance: new cz.NearFarScalar(2e3, 1, 6e4, 0) }) });
        (lab as unknown as { svPrio: number }).svPrio = kind === "mode" ? 1 : 2;      // W9: declutter by priority
      }
    }
    w.scene.requestRender();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cz, tracks, objKey, objLook, logs, plot.showEvents, checkModes, refId, clean]);
  const hasEvents = objects.some((o) => (logs[o.lat.slice(0, o.lat.indexOf("/"))]?.events.length ?? 0) > 0);
  const eventsShown = plot.showEvents === false ? "off" : plot.showEvents === true ? "names" : plot.showEvents === "dots" || hasEvents || !!chainModes?.length ? "dots" : "off";
  const canEvents = hasEvents || !!chainModes?.length || !!refInfo?.signals.some((s) => s.labels);      // (a state with names: its changes)

  /* P7: the places - a point is its icon on a thin pole from the ground, with its name; a line / an area is
     draped on the ground (ground primitives; in the light mode, for the frame rate, plain lines 2 m over the
     ground the terrain has under each vertex) */
  const placeGfx = useRef<{ bills: import("cesium").BillboardCollection | null; labels: import("cesium").LabelCollection | null;
    poles: import("cesium").PolylineCollection | null; ground: (import("cesium").Primitive | import("cesium").GroundPrimitive | import("cesium").GroundPolylinePrimitive)[] }>({ bills: null, labels: null, poles: null, ground: [] });
  useEffect(() => {
    const w = widgetRef.current;
    if (!cz || !w) return;
    const G = placeGfx.current;
    for (const c of [G.bills, G.labels, G.poles]) if (c) w.scene.primitives.remove(c);
    for (const g of G.ground) w.scene.primitives.remove(g);
    G.ground = [];
    G.bills = w.scene.primitives.add(new cz.BillboardCollection());
    G.labels = w.scene.primitives.add(new cz.LabelCollection());
    G.poles = w.scene.primitives.add(new cz.PolylineCollection());
    const font = `600 12px ${getComputedStyle(document.body).fontFamily}`;
    const ground = (lat: number, lon: number) => terrainAt(cz, w, lat, lon) ?? 0;
    const bodies: string[] = [];
    const models: string[] = [];
    for (const p of placesRef.current) {
      const col = cz.Color.fromCssColorString(p.color || "#d29922");
      if (p.kind === "point") {
        const h = p.alt ?? ground(p.lat, p.lon);
        const ms = requestMesh(p);
        if (ms?.status === "ready") {
          // a 3D model: one primitive, vertices in local east-north-up metres about the origin (both faces drawn -
          // CAD normals are unreliable; the normals are computed here, faced to the camera for the light)
          try {
            const { mesh } = ms;
            const pos = new Float64Array(mesh.vertices);
            const sphere = cz.BoundingSphere.fromVertices(mesh.vertices);
            // IN6: a model with colours (its materials) - a geometry instance per colour; else one in the place's colour
            const parts = mesh.parts?.length ? mesh.parts : [{ color: "", start: 0, count: mesh.indices.length }];
            const corners = (pt: (typeof parts)[number]) => {
              const c = cornerNormals(mesh, pt.start, pt.count);
              return c && new cz.Geometry({ attributes: { position: new cz.GeometryAttribute({ componentDatatype: cz.ComponentDatatype.DOUBLE, componentsPerAttribute: 3, values: c.positions }),
                normal: new cz.GeometryAttribute({ componentDatatype: cz.ComponentDatatype.FLOAT, componentsPerAttribute: 3, values: c.normals }) } as unknown as import("cesium").GeometryAttributes,
                indices: Uint32Array.from({ length: pt.count }, (_, i) => i), primitiveType: cz.PrimitiveType.TRIANGLES, boundingSphere: sphere });
            };
            const instances = parts.map((pt) => new cz.GeometryInstance({
              geometry: corners(pt) ?? cz.GeometryPipeline.computeNormal(new cz.Geometry({
                attributes: { position: new cz.GeometryAttribute({ componentDatatype: cz.ComponentDatatype.DOUBLE, componentsPerAttribute: 3, values: pos }) } as unknown as import("cesium").GeometryAttributes,
                indices: new Uint32Array(mesh.indices.slice(pt.start, pt.start + pt.count)), primitiveType: cz.PrimitiveType.TRIANGLES, boundingSphere: sphere })),
              attributes: { color: cz.ColorGeometryInstanceAttribute.fromColor(pt.color ? cz.Color.fromCssColorString(pt.color) : col) } }));
            G.ground.push(w.scene.primitives.add(new cz.Primitive({
              geometryInstances: instances,
              appearance: new cz.PerInstanceColorAppearance({ translucent: false, closed: false, faceForward: true }),
              modelMatrix: cz.Transforms.eastNorthUpToFixedFrame(cz.Cartesian3.fromDegrees(p.lon, p.lat, h)),
              asynchronous: false, compressVertices: false })));
            models.push(p.name);
            ((window as unknown as { __svModelParts?: Record<string, number> }).__svModelParts ??= {})[p.name] = instances.length;   // for tests
            G.labels!.add({ position: cz.Cartesian3.fromDegrees(p.lon, p.lat, h + mesh.bounds.max[2] + 2), text: visualOrder(p.name), font, fillColor: cz.Color.WHITE,
              outlineColor: cz.Color.fromCssColorString("#0b1118"), outlineWidth: 3, style: cz.LabelStyle.FILL_AND_OUTLINE, verticalOrigin: cz.VerticalOrigin.BOTTOM,
              disableDepthTestDistance: Number.POSITIVE_INFINITY, translucencyByDistance: new cz.NearFarScalar(5e4, 1, 4e5, 0) });
            continue;
          } catch { /* a mesh the GPU cannot take: the pin below */ }
        }
        const base = cz.Cartesian3.fromDegrees(p.lon, p.lat, h), top = cz.Cartesian3.fromDegrees(p.lon, p.lat, h + (scene.near(p) ? pole : poleOf(0)));     // the icon stands this high over its point
        G.poles!.add({ positions: [base, top], width: 1.5, material: cz.Material.fromType("Color", { color: col.withAlpha(0.85) }) });
        G.bills!.add({ id: `place-${p.id}`, position: top, image: placeIconSvg(p.icon, p.color, 48), width: 26, height: 26,
          verticalOrigin: cz.VerticalOrigin.BOTTOM, disableDepthTestDistance: Number.POSITIVE_INFINITY });
        G.labels!.add({ position: top, text: visualOrder(p.name), font, fillColor: cz.Color.WHITE, outlineColor: cz.Color.fromCssColorString("#0b1118"),
          outlineWidth: 3, style: cz.LabelStyle.FILL_AND_OUTLINE, pixelOffset: new cz.Cartesian2(16, -14), verticalOrigin: cz.VerticalOrigin.CENTER,
          disableDepthTestDistance: Number.POSITIVE_INFINITY, translucencyByDistance: new cz.NearFarScalar(5e4, 1, 4e5, 0) });
      } else if (p.points && p.points.length > 1) {
        const area = p.kind === "area";
        const deg = p.points.flatMap(([a, b]) => [b, a]);
        let labelH: number | null = null;
        if (area && p.top !== undefined && p.points.length > 2) {
          // IN2: a body - an extruded footprint from its base (or the ground) up to its top, with its outline
          const base = p.alt ?? ground(p.points[0][0], p.points[0][1]);
          const hier = new cz.PolygonHierarchy(cz.Cartesian3.fromDegreesArray(deg));
          const heights = { polygonHierarchy: hier, height: base, extrudedHeight: p.top, perPositionHeight: false };
          try {
            G.ground.push(w.scene.primitives.add(new cz.Primitive({
              geometryInstances: new cz.GeometryInstance({ geometry: new cz.PolygonGeometry(heights),
                attributes: { color: cz.ColorGeometryInstanceAttribute.fromColor(col.withAlpha(0.55)) } }),
              appearance: new cz.PerInstanceColorAppearance({ translucent: true, closed: true }), asynchronous: false })));
            G.ground.push(w.scene.primitives.add(new cz.Primitive({
              geometryInstances: new cz.GeometryInstance({ geometry: new cz.PolygonOutlineGeometry(heights),
                attributes: { color: cz.ColorGeometryInstanceAttribute.fromColor(col) } }),
              appearance: new cz.PerInstanceColorAppearance({ flat: true }), asynchronous: false })));
            bodies.push(p.name);
            labelH = p.top + 2;
          } catch { /* a degenerate shape: left out */ }
        }
        if (labelH !== null) { /* drawn as a body above */ }
        else if (lightMode) {
          const pos = p.points.map(([a, b]) => cz.Cartesian3.fromDegrees(b, a, ground(a, b) + 2));
          G.poles!.add({ positions: area ? [...pos, pos[0]] : pos, width: 2.5, material: cz.Material.fromType("Color", { color: col }) });
        } else {
          try {
            G.ground.push(w.scene.primitives.add(new cz.GroundPolylinePrimitive({
              geometryInstances: new cz.GeometryInstance({ geometry: new cz.GroundPolylineGeometry({ positions: cz.Cartesian3.fromDegreesArray(deg), width: 3, loop: area }),
                attributes: { color: cz.ColorGeometryInstanceAttribute.fromColor(col) } }),
              appearance: new cz.PolylineColorAppearance() })));
            if (area) G.ground.push(w.scene.primitives.add(new cz.GroundPrimitive({
              geometryInstances: new cz.GeometryInstance({ geometry: new cz.PolygonGeometry({ polygonHierarchy: new cz.PolygonHierarchy(cz.Cartesian3.fromDegreesArray(deg)) }),
                attributes: { color: cz.ColorGeometryInstanceAttribute.fromColor(col.withAlpha(0.2)) } }),
              appearance: new cz.PerInstanceColorAppearance({ flat: true, translucent: true }) })));
          } catch { /* a degenerate shape: left out */ }
        }
        const mid = p.points[Math.floor(p.points.length / 2)];
        G.labels!.add({ position: cz.Cartesian3.fromDegrees(mid[1], mid[0], labelH ?? ground(mid[0], mid[1]) + 5), text: visualOrder(p.name), font, fillColor: cz.Color.WHITE,
          outlineColor: cz.Color.fromCssColorString("#0b1118"), outlineWidth: 3, style: cz.LabelStyle.FILL_AND_OUTLINE,
          disableDepthTestDistance: Number.POSITIVE_INFINITY, translucencyByDistance: new cz.NearFarScalar(5e4, 1, 4e5, 0) });
      }
    }
    G.labels!.show = !clean;
    (window as unknown as { __svBodiesDrawn?: string[] }).__svBodiesDrawn = bodies;   // for tests
    (window as unknown as { __svModelsDrawn?: string[] }).__svModelsDrawn = models;     // for tests: the 3D models whose mesh is in the scene
    (window as unknown as { __svPlacesDrawn?: string[] }).__svPlacesDrawn = placesRef.current.map((p) => p.name);   // for tests
    w.scene.requestRender();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cz, placesKey, lightMode, meshVer, pole, clean]);

  /* the first of what stands out, where it was: the item the line over the map says, by its number and colour in the report's scene
     (backend/app/departure_marks.py) */
  const markSaid = useApp((s) => s.runMark);
  const mark = markSaid && !clean && objects.some((o) => recordingOf(o.lat, allRuns) === markSaid.run) ? markSaid.mark : null;
  const markAlt = mark ? markHeight(mark.alt, mark.t, objects.filter((o) => recordingOf(o.lat, allRuns) === markSaid!.run), tracks, !!mark.aim) : null;
  useEffect(() => {
    const w = widgetRef.current;
    if (!cz || !w || !mark) return;
    const own = w.scene.primitives.add(new cz.BillboardCollection()) as import("cesium").BillboardCollection;
    const low = terrainAt(cz, w, mark.lat, mark.lon) ?? 0, h = markAlt ?? low;
    // (a line down to the ground: over which point it is)
    const pole = w.scene.primitives.add(new cz.PolylineCollection()) as import("cesium").PolylineCollection;
    pole.add({ positions: cz.Cartesian3.fromDegreesArrayHeights([mark.lon, mark.lat, low, mark.lon, mark.lat, h]), width: 1.5, show: h - low > 1, material: cz.Material.fromType("Color", { color: cz.Color.fromCssColorString(mark.color) }) });
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="44" height="44"><circle cx="22" cy="22" r="19" fill="${mark.color}" stroke="#fff" stroke-width="3"/><text x="22" y="30" text-anchor="middle" font-family="system-ui,sans-serif" font-size="23" font-weight="700" fill="#fff">${mark.n}</text></svg>`;
    own.add({ id: `run-mark-${mark.n}`, position: cz.Cartesian3.fromDegrees(mark.lon, mark.lat, h), image: `data:image/svg+xml;utf8,${encodeURIComponent(svg)}`, width: 22, height: 22, disableDepthTestDistance: Number.POSITIVE_INFINITY,
      pixelOffset: new cz.Cartesian2(0, mark.aim ? 0 : -24) });          // (above the vehicle, which stands there at that moment)
    w.scene.requestRender();
    return () => { if (!w.isDestroyed()) { w.scene.primitives.remove(own); w.scene.primitives.remove(pole); w.scene.requestRender(); } };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cz, mark, markAlt === null ? null : Math.round(markAlt)]);

  /* P7 (P9.3 makes every camera change fly): the one camera flight of this view - to a place, a saved view,
     a typed position. A flight leaves On the object for Free (the user then looks around). */
  const flyTo = (to: FlyTarget) => {
    const w = widgetRef.current;
    if (!cz || !w) return;
    if (plot.followObject) {
      ownFlight.current = true;
      actions.setMapCamera(plot.id, null);
    }
    w.camera.lookAtTransform(cz.Matrix4.IDENTITY);
    const duration = reducedMotion() ? 0 : 1.2;
    const rad = cz.Math.toRadians;
    if (to.range === 0 && to.heading !== undefined) {
      // a saved view: the camera where it was, looking where it looked
      w.camera.flyTo({ destination: cz.Cartesian3.fromDegrees(to.lon, to.lat, to.alt ?? 1000), orientation: { heading: rad(to.heading), pitch: rad(to.pitch ?? -35), roll: 0 }, duration });
    } else {
      const h = to.alt ?? terrainAt(cz, w, to.lat, to.lon) ?? 0;
      const s = sceneRef.current, around = s.size > 0 && s.near(to) ? Math.min(1500, Math.max(20, 1.2 * s.size)) : 1500;      // INS-L: a small site's place from near by
      w.camera.flyToBoundingSphere(new cz.BoundingSphere(cz.Cartesian3.fromDegrees(to.lon, to.lat, h), 1), { duration,
        offset: new cz.HeadingPitchRange(to.heading !== undefined ? rad(to.heading) : w.camera.heading, rad(to.pitch ?? -35), to.range ?? around) });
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
    mapObjectAt.set(plot.id, (id) => { const q = lastStates.current.get(id); return q ? { lat: q.lat, lon: q.lon, alt: Number.isFinite(q.alt) ? q.alt : null } : null; });
    return () => { mapFly.delete(plot.id); mapCameraNow.delete(plot.id); mapLook.delete(plot.id); mapObjectAt.delete(plot.id); };
  }, [cz, plot.id]);

  /* the measured points: a line and the distances */
  const measured = useMemo(() => {
    if (!cz || measurePts.length < 2) return null;
    const [a, b] = measurePts;
    const ca = cz.Cartographic.fromCartesian(a), cb = cz.Cartographic.fromCartesian(b);
    return { ground: new cz.EllipsoidGeodesic(ca, cb).surfaceDistance, straight: cz.Cartesian3.distance(a, b), dh: cb.height - ca.height };
  }, [cz, measurePts]);
  // points measured on ground whose heights are kilometres apart: the difference in height says so
  const [measureCoarse, setMeasureCoarse] = useState<number | null>(null);
  useEffect(() => {
    if (!cz || measurePts.length < 2) return;
    let live = true;
    const deg = cz.Math.toDegrees;
    void Promise.all(measurePts.map((p) => { const c = cz.Cartographic.fromCartesian(p); return api.groundAt(deg(c.latitude), deg(c.longitude)); }))
      .then((r) => { const far = Math.max(...r.map((x) => x.step ?? 0)); if (live) setMeasureCoarse(isCoarse(far) ? far : null); }).catch(() => { /* no elevation here */ });
    return () => { live = false; };
  }, [cz, measurePts]);
  useEffect(() => {
    const w = widgetRef.current;
    const S = scene3.current;
    if (!cz || !w || !S.measure || !S.measurePts) return;
    S.measure.removeAll();
    S.measurePts.removeAll();
    for (const p of measurePts) S.measurePts.add({ position: p, pixelSize: 10, color: cz.Color.YELLOW, outlineColor: cz.Color.BLACK, outlineWidth: 2,
      disableDepthTestDistance: Number.POSITIVE_INFINITY });
    if (measurePts.length === 2) S.measure.add({ positions: measurePts, width: 3, material: cz.Material.fromType("Color", { color: cz.Color.YELLOW }) });
    w.scene.requestRender();
  }, [cz, measurePts]);
  useEffect(() => {
    if (!measuring) return;
    const k = (e: KeyboardEvent) => { if (e.key === "Escape") { setMeasurePts([]); setMeasuring(false); } };
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [measuring]);

  const [notToScale, setNotToScale] = useState(false);
  const near = useMemo(() => {
    const tr = plain || !unnamed || !mapPlaces ? undefined : objects.map((o) => tracks[o.id]).find((x) => x?.t.length);
    const i = tr ? tr.t.length >> 1 : 0, got = tr && Number.isFinite(tr.lat[i]) ? nearestTown(mapPlaces!, tr.lat[i], tr.lon[i]) : null;
    return got ? t("nearTown", { town: lang === "he" && got.place.h ? got.place.h : got.place.n, d: fmtAway(got.m, lang) }) : "";
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tracks, unnamed, mapPlaces, lang, plain]);
  const note = [near, drawnGround ? t("drawnGround") : "", notToScale ? t("notToScale") : ""].filter(Boolean).join(" · ");       // what must be said on the picture itself
  /* the view as a picture (drawn here and read back at once - the drawing buffer is not kept) */
  const shot = () => {
    const w = widgetRef.current;
    if (!w || w.isDestroyed()) return null;
    w.scene.requestRender();
    w.render();
    return withSky(w.scene.canvas, horizonOf(w.camera, w.scene.canvas.clientHeight), theme === "dark", note);
  };
  // scale 2: drawn at twice the pixels for a report, then back to the screen's
  const saveImage = async (scale = 1) => {
    const w = widgetRef.current;
    if (!w) return;
    const path = await pickPath({ mode: "save", title: t("saveImage"), exts: [".png"], defaultName: scale > 1 ? "3d-view_hires.png" : "3d-view.png" });
    if (!path) return;
    const was = w.resolutionScale;
    if (scale > 1) { w.resolutionScale = was * scale; w.resize(); }
    const url = shot()!.toDataURL("image/png");
    if (scale > 1) { w.resolutionScale = was; w.resize(); w.scene.requestRender(); }
    try {
      const r = await api.saveImage(path, url);
      useApp.getState().toast({ kind: "info", text: t("savedTo", { path: r.path }) });
    } catch (e) { useApp.getState().toast({ kind: "error", text: String((e as Error).message) }); }
  };
  // 26.U3: the picture and removing the view are in the plot's ⋯ menu (PlotView), not two more buttons here
  useEffect(() => {
    globeImage.set(plot.id, (scale) => { void saveImage(scale); });
    globeShot.set(plot.id, shot);
    return () => { globeImage.delete(plot.id); globeShot.delete(plot.id); };
  });

  /* P9: the error, drawn - when the relation box is shown and its pair is one vehicle (median distance under
     20 m: truth and a navigation solution), a see-through surface between the two tracks coloured by the
     distance (green, amber, red at its 95th percentile); off in the light mode */
  const pairNow = pairOf(plot);
  const errKey = `${pairNow.primary}|${pairNow.secondary}|${plot.relHidden ? 1 : 0}|${plot.errorSurface === false ? 0 : 1}|${plot.relPlace ?? ""}`;
  const errPrim = useRef<import("cesium").Primitive | null>(null);
  const [errInfo, setErrInfo] = useState<{ p95: number; shown: boolean } | null>(null);
  useEffect(() => {
    const w = widgetRef.current;
    if (!cz || !w) return;
    if (errPrim.current) { w.scene.primitives.remove(errPrim.current); errPrim.current = null; }
    const P = objects.find((o) => o.id === pairNow.primary), Q = objects.find((o) => o.id === pairNow.secondary);
    const tp = P && tracks[P.id], tq = Q && tracks[Q.id];
    if (!P || !Q || !tp || !tq || plot.relPlace) { setErrInfo(null); w.scene.requestRender(); return; }
    const e = errorAlong(tp, (i) => heightAt(P, tp, i), tq, (j) => heightAt(Q, tq, j));
    if (!e || !e.same) { setErrInfo(null); w.scene.requestRender(); return; }
    const on = !plot.relHidden && plot.errorSurface !== false && !lightMode;
    setErrInfo({ p95: e.p95, shown: on });
    if (on) {
      const inst: import("cesium").GeometryInstance[] = [];
      for (let k = 1; k < e.rows.length; k++) {
        const a = e.rows[k - 1], b = e.rows[k];
        if (a.part !== b.part) continue;                 // a hole in either track between them: no surface over it
        const pa = cz.Cartesian3.fromDegrees(tp.lon[a.i], tp.lat[a.i], heightAt(P, tp, a.i)), pb = cz.Cartesian3.fromDegrees(tp.lon[b.i], tp.lat[b.i], heightAt(P, tp, b.i));
        const qa = cz.Cartesian3.fromDegrees(a.lon, a.lat, Number.isFinite(a.h) ? a.h : heightAt(P, tp, a.i)), qb = cz.Cartesian3.fromDegrees(b.lon, b.lat, Number.isFinite(b.h) ? b.h : heightAt(P, tp, b.i));
        if (![pa, pb, qa, qb].every((v) => Number.isFinite(v.x))) continue;
        const pos = new Float64Array([pa.x, pa.y, pa.z, qa.x, qa.y, qa.z, pb.x, pb.y, pb.z, qb.x, qb.y, qb.z]);
        inst.push(new cz.GeometryInstance({
          geometry: new cz.Geometry({ attributes: { position: new cz.GeometryAttribute({ componentDatatype: cz.ComponentDatatype.DOUBLE, componentsPerAttribute: 3, values: pos }) } as never,
            indices: new Uint16Array([0, 1, 2, 1, 3, 2]), primitiveType: cz.PrimitiveType.TRIANGLES, boundingSphere: cz.BoundingSphere.fromPoints([pa, pb, qa, qb]) }),
          attributes: { color: cz.ColorGeometryInstanceAttribute.fromColor(cz.Color.fromCssColorString(errorColor(e.p95 > 0 ? (a.d + b.d) / 2 / e.p95 : 0)).withAlpha(0.45)) },
        }));
      }
      try {
        if (inst.length) errPrim.current = w.scene.primitives.add(new cz.Primitive({ geometryInstances: inst, asynchronous: false,
          appearance: new cz.PerInstanceColorAppearance({ flat: true, translucent: true, closed: false }) }));
      } catch { /* a degenerate track: no surface */ }
    }
    updateRef.current();                                  // shown or not by the camera's distance
    w.scene.requestRender();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cz, tracks, errKey, lightMode]);

  const viewRef = useRef<"angle" | "above" | "side">(plot.mode === "geo" ? "above" : "angle");      // how the next Fit looks at the tracks
  const [above, setAbove] = useState(false);              // the camera looks straight down now (MapScale)
  // a track is never cut by the ground it lies on: from above nothing is behind the terrain, and a track with no height of its
  // own is drawn on it (2 m over heights finer than the ground's own triangles: pieces of it went under)
  const onGround = objects.length > 0 && !objects.some((o) => o.alt);
  useEffect(() => {
    const w = widgetRef.current;
    if (cz && w) { w.scene.globe.depthTestAgainstTerrain = !above && !onGround; w.scene.requestRender(); }
  }, [cz, above, onGround]);
  /* fit the camera to the tracks the first time they arrive */
  useEffect(() => {
    const w = widgetRef.current;
    if (!cz || !w || scene3.current.fitted) return;
    const pts: import("cesium").Cartesian3[] = [];
    for (const o of objects) {
      const tr = tracks[o.id];
      if (!tr) continue;
      for (const i of pathThin([tr.lat, tr.lon], tr.t.length, 400)) {       // the extremes in view
        const h = heightAt(o, tr, i);
        if (Number.isFinite(tr.lat[i]) && Number.isFinite(tr.lon[i]) && Number.isFinite(h)) pts.push(cz.Cartesian3.fromDegrees(tr.lon[i], tr.lat[i], h));
      }
    }
    if (!pts.length && !objects.length) {
      // P7: places take part in Fit only when the Map has no objects
      const b = placesBounds(placesRef.current);
      if (b) for (const [la, lo] of [[b[0], b[1]], [b[2], b[3]], [b[0], b[3]], [b[2], b[1]]]) pts.push(cz.Cartesian3.fromDegrees(lo, la, 0));
    }
    if (!pts.length) { framed.current ||= tracksRead.current; return; }
    const bs = cz.BoundingSphere.fromPoints(pts);
    // the whole flight framed, from the south - FI 2: at the distance the narrower of the view's two angles needs (a
    // wide, short plot sees 33° up and down: 2.6 radii cut a drive's far end), and no farther than that - a 1.5 km
    // floor left a small flight a speck
    // WA-7: a run read in space is seen from its side, low - its heights and its curtain show; from the south otherwise
    // - and any track by the bar's Side view, nearly level: its heights are read as on paper
    const flat = viewRef.current === "side";
    const refTrack = plot.relief || flat ? tracks[pairOf(plot).primary ?? ""] ?? (flat ? Object.values(tracks)[0] : undefined) : undefined, side = refTrack ? sideOf(refTrack) : null;
    // the owner, 2026-12-24: every map can be seen from above (north up) - by the bar's camera, and so opens one saved flat
    const above = viewRef.current === "above";
    w.camera.flyToBoundingSphere(bs, { duration: fitFlies.current && !reducedMotion() ? 1.2 : 0,
      offset: new cz.HeadingPitchRange(above ? 0 : side ?? 0, cz.Math.toRadians(above ? -90 : flat ? -8 : side === null ? -35 : -24),
        above || side === null ? fitRange(bs.radius, w.canvas.clientWidth, w.canvas.clientHeight) : sideRange(bs.radius, w.canvas.clientWidth, w.canvas.clientHeight, depthOf(refTrack!, side))) });
    scene3.current.fitted = framed.current = true;
    fitView.current = cz.Matrix4.clone(w.camera.viewMatrix);
    fitFlies.current = true;                              // P9: every later Fit flies there
    w.scene.requestRender();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cz, tracks, objects.length ? "" : placesKey]);

  /* a run whose answer is how it met its target opens on that moment: the two where they were nearest, large enough to see what is between
     them - the whole track is one press on Fit away. Once, and only while nobody moved the camera or the time. */
  const met = useRef(false), fitView = useRef<import("cesium").Matrix4 | null>(null);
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
      const p = objectAt(tr, mark.t!, "deg"), h = (o.aim && !o.alt ? aimHeights.current.get(o.id)?.[i] : undefined) ?? heightAt(o, tr, i);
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

  /* the time (the cursor), the timeline's mode, following: place everything */
  const update = () => {
    const w = widgetRef.current;
    const S = scene3.current;
    if (!cz || !w || w.isDestroyed() || !S.lines || !S.labels) return;
    const st = useApp.getState();
    // its own time (detached from the timeline) or the shared one
    const own = ownRef.current;
    const cur = own !== null ? { ...st.cursor, on: true, t1: own } : st.cursor;
    const drawn = withTailPreview(plot, st.tailPreview);       // N5: the slider dragged
    const span = mapSpan(drawn, { playMode: st.playMode, windowSec: st.windowSec, cursor: cur, end: recordingExtent(st.runs)?.[1] ?? null });   // MT1: the view's own trail
    const ghost = mapGhost(drawn);
    const states = new Map<string, ObjState>();
    const follow = plot.followObject;
    S.ghosts?.removeAll();
    const pt = pointerRef.current;
    for (const o of objects) {
      const tr = tracks[o.id];
      const d = S.drawn.get(o.id);
      if (!tr || !tr.t.length || !d) continue;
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
      const tNow = trackTime(tr, cur.on ? cur.t1 : null, st.streaming && own === null);
      const gp = pt !== null && own === null && Math.abs(pt - tNow) > 1e-9 ? objectAt(tr, pt, angleUnitOf(o, allObjs)) : null;
      if (gp && S.ghosts) {
        let a = 0, z = tr.t.length - 1;
        while (z - a > 1) { const k = (a + z) >> 1; if (tr.t[k] <= pt!) a = k; else z = k; }
        const gh = heightAt(o, tr, tr.t[z] - pt! < pt! - tr.t[a] ? z : a);
        if (Number.isFinite(gh)) S.ghosts.add({ position: cz.Cartesian3.fromDegrees(gp.lon, gp.lat, gh), pixelSize: 13,
          color: cz.Color.fromCssColorString(o.color).withAlpha(0.45), outlineColor: cz.Color.WHITE.withAlpha(0.6), outlineWidth: 1.5,
          disableDepthTestDistance: Number.POSITIVE_INFINITY });
      }
      const p = objectAt(tr, tNow, angleUnitOf(o, allObjs));
      const m = S.models.get(o.id);
      // FI 17: no place at this time (before / after the track, a gap in it) - the glow of the last 10 s, the drop
      // line and its disc go too, or they stay where the last place drew them (pieces of trail left behind)
      const hideNow = () => { if (m) m.show = false; d.named = false; for (const x of [d.label, d.mark, d.recent, d.drop, d.disc]) if (x) x.show = false; };
      if (!p) { hideNow(); continue; }
      // values at the time, by the nearest samples (altitude / attitude)
      let lo = 0, hi = tr.t.length - 1;
      while (hi - lo > 1) { const k = (lo + hi) >> 1; if (tr.t[k] <= tNow) lo = k; else hi = k; }
      const f = tr.t[hi] > tr.t[lo] ? (tNow - tr.t[lo]) / (tr.t[hi] - tr.t[lo]) : 0;
      const lerp = (a: number, b: number) => (Number.isFinite(a) && Number.isFinite(b) ? a + (b - a) * f : Number.isFinite(a) ? a : b);
      const passed = aimHeights.current.get(o.id), h = passed ? passed[f < 1 ? lo : hi] : lerp(heightAt(o, tr, lo), heightAt(o, tr, hi));
      if (!Number.isFinite(h)) { hideNow(); continue; }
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
      const hdg = cz.Math.toRadians(p.heading ?? 0);
      if (m) {
        // local frame: x north, y west, z up - the model's nose (+X) north at heading 0. Cesium's
        // heading turns about -z, i.e. clockwise from north as in navigation; pitch + = nose up,
        // roll + = right wing down (checked numerically: tests/e2e/test_globe3d.py)
        m.modelMatrix = cz.Transforms.headingPitchRollToFixedFrame(pos, new cz.HeadingPitchRoll(hdg, pitch, roll), cz.Ellipsoid.WGS84,
          cz.Transforms.localFrameToFixedFrameGenerator("north", "west"));
        const mv = moving.current.get(o.id);
        if (m.ready && !ownReach.current.has(m)) ownReach.current.set(m, m.boundingSphere.radius);     // (still at scale 1)
        const mine = ownReach.current.get(m), own = ownModels.current.has(m);
        if (own && standsStill(tr)) still.current.add(o.id); else still.current.delete(o.id);
        if (mine) {
          const reach = own ? mine : reachOf(mine, sceneRef.current.size, statedReach(o, st.runs));
          reaches.current.set(o.id, reach);
          if (m.scale !== reach / mine) m.scale = reach / mine;
        }
        basePx.current.set(o.id, still.current.has(o.id) ? 0 : Math.round((o.size ?? 26) * (follow === o.id || level ? MODEL_PX_NEAR : MODEL_PX)));     // (sizeModels draws it so; from the side the wings are edge on: only a slim body is seen)
        if (mv && m.ready) turnParts(cz, m, anglesAt(mv, tNow));
        m.show = true;
      }
      const g = tr.ground ? lerp(tr.ground[lo], tr.ground[hi]) : NaN;
      const agl = Number.isFinite(g) && plot.ground !== "grid" ? h - g : null;      // (no place: no ground is known)
      if (d.label) { d.label.position = pos; d.named = namesOn; d.label.show = d.named && !d.joined; }
      const { gs, vs } = ratesAt(o, tr, tNow);
      states.set(o.id, { id: o.id, name: o.name, color: o.color, pos, lat: p.lat, lon: p.lon, alt: h, agl, coarse: isCoarse(tr.groundStep) ? tr.groundStep : null, hdg: p.heading,
        pitch: tr.pitch ? cz.Math.toDegrees(pitch) : null, roll: tr.roll ? cz.Math.toDegrees(roll) : null, gs, vs });
      // P9: the drop line to the ground and the disc under it; the last 10 s
      if (d.drop && d.disc) {
        const gp = cz.Cartesian3.fromDegrees(p.lon, p.lat, Number.isFinite(g) ? g : 0);
        const up = !clean && (agl === null || agl > 3);
        d.drop.positions = [pos, gp]; d.drop.show = up; d.disc.position = gp; d.disc.show = up;
      }
      if (d.recent) {
        let a = 0, b = d.idx.length;
        while (a < b && tr.t[d.idx[a]] < tNow - 10) a++;
        while (b > a && tr.t[d.idx[b - 1]] > tNow) b--;
        for (let k = b - 1; k > a; k--) if (d.cuts.has(k - 1)) { a = k; break; }      // (since its last hole)
        const seg = [...d.pos.slice(a, b), pos];
        d.recent.show = !clean && seg.length > 1 && !((drawn.tail ?? 0) < 0);      // N5: no trail - no glow behind it either
        if (seg.length > 1) d.recent.positions = seg;
      }
    }
    lastStates.current = states;
    // On the object (owner, 2026-11-16: free, or on the object - nearer / further / turn, every zoom towards the
    // object itself): the camera stays on it as it moves, at the user's angle and distance - the wheel goes in
    // down to a metre, sitting on it; a change of object flies there over a moment instead of jumping
    const fs = follow ? states.get(follow) : undefined;
    const cam = w.camera;
    const fly = flyRef.current;
    w.scene.screenSpaceCameraController.minimumZoomDistance = fs && sitAt(fs.id) ? 0 : 1;       // (Cesium's wheel stops a metre before it: into a small one's body too)
    // a drag turns the look by (its distance - 1 m): next to a drone it did not turn at all
    (w.scene.screenSpaceCameraController as unknown as { _minimumRotateRate: number })._minimumRotateRate = fs ? 1.2 : 1 / 5000;
    const from = fly ? { pos: cam.positionWC.clone(), dir: cam.directionWC.clone(), up: cam.upWC.clone() } : null;
    if (fs) {
      // the distance kept on the object is the camera's in the object's frame (a jump of the time moves the
      // frame with it); entering, the distance to it
      const onIt = !cz.Matrix4.equals(cam.transform, cz.Matrix4.IDENTITY);
      const range = Math.max(still.current.has(fs.id) ? 1.15 * (reaches.current.get(fs.id) ?? 1) : Math.min(1, sitAt(fs.id) / 2), onIt ? cz.Cartesian3.magnitude(cam.position) : cam.positionCartographic ? cz.Cartesian3.distance(cam.positionWC, fs.pos) : 2000);
      cam.lookAt(aimPoint(fs), turned(fs, cam, range));
    }
    if (!follow) {
      cam.lookAtTransform(cz.Matrix4.IDENTITY);
      // Track up with the camera free: the view from above turns with the reference's heading, about its middle
      const lead = trackUp && cam.pitch < -1.4 ? states.get(pairOf(plot).primary ?? "") ?? states.values().next().value : undefined;
      if (lead?.hdg != null) cam.setView({ orientation: { heading: cz.Math.toRadians(lead.hdg), pitch: cam.pitch, roll: 0 } });
    }
    if (fly && from) {
      // where the mode puts the camera now, reached from where it was when the mode changed
      fly.fresh = false;
      const f = Math.min(1, (performance.now() - fly.t0) / FLY_MS), e = 1 - (1 - f) ** 3;
      if (fly.start === null) fly.start = from;
      if (f < 1 && (fs || !follow)) {
        const to = { pos: cam.positionWC.clone(), dir: cam.directionWC.clone(), up: cam.upWC.clone() };
        const s0 = fly.start;
        const mix = (a: import("cesium").Cartesian3, b: import("cesium").Cartesian3, norm: boolean) => {
          const v = cz.Cartesian3.lerp(a, b, e, new cz.Cartesian3());
          return norm ? cz.Cartesian3.normalize(v, v) : v;
        };
        cam.lookAtTransform(cz.Matrix4.IDENTITY);
        cam.setView({ destination: mix(s0.pos, to.pos, false), orientation: { direction: mix(s0.dir, to.dir, true), up: mix(s0.up, to.up, true) } });
        if (fs) {
          // back on the object for the next frame (its own transform: turning goes around it)
          const r = cz.Cartesian3.distance(cam.positionWC, aimPoint(fs));
          cam.lookAt(aimPoint(fs), new cz.HeadingPitchRange(cam.heading, Math.max(-1.569, cam.pitch), r));
        }
        if (!fly.raf) fly.raf = requestAnimationFrame(() => { fly.raf = 0; updateRef.current(); });
      } else flyRef.current = null;
    }
    // sitting on the object (the camera within 15 m; sitAt): its own model is hidden, and any within 20 m of it - a
    // solution of the same vehicle would fill the view
    const ck = fs && cz.Cartesian3.distance(cam.positionWC, fs.pos) < sitAt(fs.id) ? fs : null;
    for (const [id, q] of states) {
      const m = S.models.get(id);
      if (m && ck) m.show = !(id === ck.id || cz.Cartesian3.distance(q.pos, ck.pos) < sitAt(ck.id) * 4 / 3);
      const dr = S.drawn.get(id);
      if (dr?.label && ck && id === ck.id) dr.named = dr.label.show = false;
    }
    // P9: the models' shadows only while the camera is on an object: from far they are a pixel, and the shadow
    // pass is the effects' largest cost
    const nearCam = !!fs;
    if (w.scene.shadowMap.enabled !== nearCam) w.scene.shadowMap.enabled = nearCam;
    const fr = cam.frustum as import("cesium").PerspectiveFrustum;
    const fov = cz.Math.toRadians(60);
    if (fr.fov !== undefined && Math.abs(fr.fov - fov) > 1e-6) fr.fov = fov;
    // P9: the sun where it was, else a mid-morning one (sun.ts) - in the light mode too: a sun never set is the
    // computer's own clock's, and every model went dark in the evening
    {
      const any = states.values().next().value as ObjState | undefined;
      const tr0 = Object.values(tracks)[0];
      if (any && tr0) {
        const tt = trackTime(tr0, cur.on ? cur.t1 : null, st.streaming && own === null);
        const ms = sunMoment(tt, any.lat, any.lon);
        if (!(Math.abs(ms - sunMs.current) <= 20_000)) { sunMs.current = ms; w.clock.currentTime = cz.JulianDate.fromDate(new Date(ms)); setEast(sunInEast(ms, any.lon)); }
        setWhere((p) => (p && Math.abs(p.lat - any.lat) < 0.05 && Math.abs(p.lon - any.lon) < 0.05 ? p : { lat: any.lat, lon: any.lon }));
      }
    }
    // the primary object, and the related ones: a dashed line from it to each, with the distance on it
    const pair = pairOf(plot);                              // N7: the plot's choice, else by class
    const primary = states.get(pair.primary ?? "") ?? null;
    refState.current = primary ? { name: primary.name, lat: primary.lat, lon: primary.lon } : null;   // P4: the readout's "from"
    const rel: Readout["rel"] = [];
    const related = (plot.relatedObjects?.length ? plot.relatedObjects : pair.secondary ? [pair.secondary] : []).filter((id) => id !== primary?.id).slice(0, 2);
    // the relation box's Lines: the pair (and a third object), the reference to every object, or none
    const lined = plot.relLines === "off" || clean ? [] : plot.relLines === "all" ? [...states.keys()].filter((id) => id !== primary?.id && !objects.find((o) => o.id === id)?.aim) : related;
    S.links?.removeAll();
    S.linkLabels?.removeAll();
    if (primary) {
      for (const id of related) {
        const q = states.get(id);
        if (!q) continue;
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
        const p0 = at(primary.id, 0), q0 = at(id, 0), p1 = at(primary.id, 0.5), q1 = at(id, 0.5);
        const rr = p0 && q0 ? relation(p0, q0, p1 ?? undefined, q1 ?? undefined, p1 && q1 ? 0.5 : 0) : null;
        rel.push({ name: q.name, color: q.color, horiz, dz: q.alt - primary.alt, slant, brg: bearing(primary.lat, primary.lon, q.lat, q.lon),
          closure: rr?.closure ?? null, aspect: rr?.aspect ?? null, side: rr?.aspectSide ?? null });
      }
    }
    const link = (a: ObjState, b: ObjState, color: string, text: string) => {
      S.links?.add({ positions: [a.pos, b.pos], width: 2, material: linkMat(cz.Color.fromCssColorString(color)) });
      S.linkLabels?.add({ id: `distance ${a.id} ${b.id}`, show: !crowded.current.has(`distance ${a.id} ${b.id}`), position: cz.Cartesian3.midpoint(a.pos, b.pos, new cz.Cartesian3()), text, horizontalOrigin: cz.HorizontalOrigin.CENTER,
        font: `600 12px ${getComputedStyle(document.body).fontFamily}`, fillColor: cz.Color.WHITE, outlineColor: cz.Color.fromCssColorString("#0b1118"),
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
      if (Number.isFinite(h)) S.linkLabels?.add({ position: cz.Cartesian3.fromDegrees(p.lon, p.lat, h), text: "2", font: `700 12px ${getComputedStyle(document.body).fontFamily}`,
        fillColor: cz.Color.fromCssColorString("#0b1118"), showBackground: true, backgroundColor: cz.Color.fromCssColorString(getComputedStyle(document.documentElement).getPropertyValue("--amber").trim() || "#d29922"),
        backgroundPadding: new cz.Cartesian2(6, 3), horizontalOrigin: cz.HorizontalOrigin.CENTER, verticalOrigin: cz.VerticalOrigin.CENTER, disableDepthTestDistance: Number.POSITIVE_INFINITY });
    }
    // P9: the error surface is metres wide - drawn while the camera is within 3 km of the reference (from
    // further it is under a pixel, and a see-through surface is not free on a slow graphics card)
    if (errPrim.current) errPrim.current.show = !clean && !!primary && cz.Cartesian3.distance(cam.positionWC, primary.pos) < 3000;
    setReadout(primary ? { primary, rel } : null);
    // a thin ring around the object chosen on the map and the one the camera is on, and only that is a ring - none at rest:
    // around every first object it covered the vehicle a person came to look at
    S.rings?.removeAll();
    const amber = cz.Color.fromCssColorString(getComputedStyle(document.documentElement).getPropertyValue("--amber").trim() || "#d29922");
    for (const id of clean || plot.showRings === false ? [] : new Set([follow, ...chosen])) {
      const q = id ? states.get(id) : undefined;
      if (q) S.rings?.add({ id: `ring-${id}`, position: q.pos, show: false, color: cz.Color.TRANSPARENT, outlineColor: amber, outlineWidth: 1.5,
        disableDepthTestDistance: Number.POSITIVE_INFINITY });
    }
    sizeRings.current(w);
    w.scene.requestRender();
  };
  // N6 (the flat map's, 2026-12-24): *Track up* - the heading points up, from straight above to begin with (tilted after, it stays
  // behind the object); dragged off the object while on it - the camera keeps that far from it until *Back to following*
  const trackUp = plot.mapUp === "track";
  const upFresh = useRef(false);
  const crowded = useRef(new Set<string>());             // the distances that would lie on a name (hidden from the start of the next draw)
  const offBy = useRef<{ e: number; n: number } | null>(null);
  const [dragged, setDragged] = useState(false);
  const aimPoint = (q: ObjState) => (offBy.current
    ? cz!.Matrix4.multiplyByPoint(cz!.Transforms.eastNorthUpToFixedFrame(q.pos), new cz!.Cartesian3(offBy.current.e, offBy.current.n, 0), new cz!.Cartesian3()) : q.pos);
  const turned = (q: ObjState, cam: import("cesium").Camera, range: number) => {
    const h = trackUp && q.hdg !== null ? cz!.Math.toRadians(q.hdg) : cam.heading, 
      p = Math.max(-1.569, upFresh.current ? -1.569 : cam.pitch);                   // (-89.9°: from exactly above, Cesium forgets the heading)
    upFresh.current = false;
    return new cz!.HeadingPitchRange(h, p, range);
  };
  /** WP: a model is drawn large to be seen - and small again where something else comes closer to it than that: three giants on one spot hid
   *  the miss a person came to see. One vehicle by two sources (its truth and a solution) is not "something else". */
  const basePx = useRef(new Map<string, number>());
  const sizeModels = useRef<(w: import("cesium").CesiumWidget) => boolean>(() => false);
  sizeModels.current = (w) => {
    if (!cz) return false;
    const c = w.camera, H = w.canvas.clientHeight, tan = Math.tan(((c.frustum as import("cesium").PerspectiveFrustum).fovy ?? 0.7) / 2);
    const at = new Map<string, import("cesium").Cartesian2>();
    for (const [id, q] of lastStates.current) { const s = cz.SceneTransforms.worldToWindowCoordinates(w.scene, q.pos); if (s) at.set(id, s); }
    let changed = false, larger = false;
    for (const [id, m] of scene3.current.models) {
      const base = basePx.current.get(id), q = lastStates.current.get(id), seen = at.has(id);
      if (base === undefined || !q || !seen || !m.show) continue;
      const real = 2 * (reaches.current.get(id) ?? 0) * (H / Math.max(1e-6, 2 * cz.Cartesian3.distance(c.positionWC, q.pos) * tan));
      const px = base ? Math.round(drawnPx(base, real, gapOf(id, at, oneVehicle))) : 0;
      if (Math.abs(m.minimumPixelSize - px) >= 1) { m.minimumPixelSize = px; changed = true; }
      larger ||= isLarger(px, real);
    }
    if (larger !== saidLarger.current) { saidLarger.current = larger; setNotToScale(larger); }
    return changed;
  };
  const saidLarger = useRef(false);
  /** the rings stand clear of the models as they are drawn now (the camera moves without an update); true: one changed */
  const sizeRings = useRef<(w: import("cesium").CesiumWidget) => boolean>(() => false);
  sizeRings.current = (w) => {
    const rings = scene3.current.rings, c = w.camera, tan = Math.tan(((c.frustum as import("cesium").PerspectiveFrustum).fovy ?? 0.7) / 2), H = w.canvas.clientHeight, side = Math.min(H, w.canvas.clientWidth);
    let changed = sizeModels.current(w);
    for (const [id, m] of scene3.current.models) {
      if (!cz || !m.ready || !m.show || !m.customShader) continue;
      const px = 2 * m.boundingSphere.radius * (H / Math.max(1e-6, 2 * cz.Cartesian3.distance(c.positionWC, m.boundingSphere.center) * tan)), k = wholeTint(still.current.has(id) ? px : Math.max(px, m.minimumPixelSize));
      const now = m.customShader.uniforms.u_all.value as number;
      if (Math.abs(now - k) > 0.01 || (k !== now && (k === 0 || k === 1))) { m.customShader.setUniform("u_all", k); changed = true; }
    }
    for (let i = 0; cz && rings && i < rings.length; i++) {
      const r = rings.get(i), id = String(r.id).slice(5), m = scene3.current.models.get(id);
      const px = ringSize(m ? reaches.current.get(id) ?? 0 : 0, m?.minimumPixelSize ?? 0, H / Math.max(1e-6, 2 * cz.Cartesian3.distance(c.positionWC, r.position) * tan), side);
      if (r.show !== (px !== null) || (px !== null && Math.abs(r.pixelSize - px) > 1)) { r.show = px !== null; if (px !== null) r.pixelSize = px; changed = true; }
    }
    return changed;
  };
  const namesOn = !clean && (plot.showNames ?? mapNames !== "hidden");      // this map's Tools, else Settings (P8)
  const updateRef = useRef(update);
  updateRef.current = update;
  const lastStates = useRef<Map<string, ObjState>>(new Map());
  const fitFlies = useRef(false);
  const sunMs = useRef(NaN);
  /** N7: an object made the primary (or the secondary) - shared with the tab's map. */
  const pick = (id: string, second: boolean) => {
    if (!objects.some((o) => o.id === id)) return;
    const cur = pairOf(plot);
    setChosen(second && cur.primary ? [cur.primary, id] : [id]);
    if (second) { if (id !== cur.primary) actions.setObjectPair(plot.id, cur.primary, id); }
    else if (id !== cur.primary) actions.setObjectPair(plot.id, id, id === cur.secondary ? cur.primary : cur.secondary);
  };
  const pickRef = useRef(pick);
  pickRef.current = pick;
  const dblObj = useRef<string | null>(null);          // the object a double-click was on (Cesium's handler runs first)
  /** The view's keys while it has the focus: arrows - On the object: look around
   *  it (← left, ↑ up), Free: move over the ground; + / − zoom; F the camera on the object / Free; 0 Fit
   *  everything, T the same from above; Q / Shift+Q the next / previous primary, X swaps them. Shift+arrows still step the cursor. */
  // the app's Space / R reach this view's own "fit everything" when it is the active plot (keys.ts)
  const fitRef = useRef<() => void>(() => {});
  useEffect(() => registerFit(plot.id, () => fitRef.current()), [plot.id]);
  const onKey = (e: React.KeyboardEvent) => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    const w = widgetRef.current, k = keyOf(e), kl = k, cur = pairOf(plot);          // KB-1: the same keys on a Hebrew layout
    const arrow = !e.shiftKey && (k === "ArrowLeft" || k === "ArrowRight" || k === "ArrowUp" || k === "ArrowDown");
    if (arrow && w && cz) {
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
  const [ringTip, setRingTip] = useState<{ kind: "primary" | "secondary" | "None"; name: string; aimed?: string; x: number; y: number } | null>(null);
  const ringRef = useRef<(q: ObjState | null, x: number, y: number) => void>(() => {});
  ringRef.current = (q, x, y) => {
    if (!q || objects.length < 2) { if (ringTip) setRingTip(null); return; }
    const pr = pairOf(plot), kind = q.id === pr.primary ? "primary" : q.id === pr.secondary ? "secondary" : "None";
    const o = objects.find((k) => k.id === q.id), aimed = o?.aim && kind === "None" ? objects.find((k) => k.id === (o.aimFrom ?? pr.primary))?.name : undefined;
    if (ringTip?.name !== q.name || ringTip.kind !== kind) setRingTip({ kind, name: q.name, aimed, x, y });
  };
  const rootRef = useRef<HTMLDivElement>(null);
  const small = useSmallPane(rootRef);
  const [dockOpen, setDockOpen] = useState<string | null>(null);   // R48-E1: the one card open on a small pane
  const rootFocus = useRef(() => rootRef.current?.focus({ preventScroll: true }));
  // N6: a change of camera mode or of the object it is on flies there (FLY_MS) instead of jumping
  const flyRef = useRef<{ t0: number; fresh: boolean; raf: number; start: { pos: import("cesium").Cartesian3; dir: import("cesium").Cartesian3; up: import("cesium").Cartesian3 } | null } | null>(null);
  const camKey = plot.followObject ?? "";
  const camKeyRef = useRef(camKey);
  const ownFlight = useRef(false);          // P7: flyTo set the camera free itself - no blend from the old mode
  if (camKeyRef.current !== camKey) {
    camKeyRef.current = camKey;
    if (ownFlight.current) { ownFlight.current = false; flyRef.current = null; }
    else if (!reducedMotion()) { if (flyRef.current?.raf) cancelAnimationFrame(flyRef.current.raf); flyRef.current = { t0: performance.now(), fresh: true, raf: 0, start: null }; }
  }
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
      for (const q of lastStates.current.values()) { const s = cz.SceneTransforms.worldToWindowCoordinates(w.scene, q.pos), d = s ? Math.hypot(s.x - last.x, s.y - last.y) : Infinity; if (d < dmin) { dmin = d; near = q; } }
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
      const r = refState.current;
      let from = null;
      if (r) {
        const g1 = cz.Cartographic.fromDegrees(r.lon, r.lat), g2 = cz.Cartographic.fromDegrees(lon, lat);
        const geo = new cz.EllipsoidGeodesic(g1, g2);
        from = { name: r.name, d: geo.surfaceDistance, brg: (cz.Math.toDegrees(geo.startHeading) + 360) % 360 };
      }
      const np = nearestPlace(lat, lon, placesRef.current);         // P7: "1.24 km from Runway 27"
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
  }, [cz]);
  useEffect(() => { offBy.current = null; setDragged(false); }, [plot.followObject]);
  useEffect(() => { upFresh.current = trackUp && !!plot.followObject; if (cz) updateRef.current(); }, [cz, trackUp, plot.followObject, above]);
  const backToFollow = () => { offBy.current = null; setDragged(false); updateRef.current(); };
  /* on the object: a drag from above, or with Shift at any angle, moves the map off it (else a drag turns around it); with Ctrl it
     tilts and turns at any angle - from above there was no way down (Cesium tilts only a free camera) */
  useEffect(() => {
    const w = widgetRef.current, host = hostRef.current;
    if (!cz || !w || !host || !plot.followObject) return;
    let stop = () => {};
    const down = (e: PointerEvent) => {
      const c = w.camera, cc = w.scene.screenSpaceCameraController;
      const tilt = e.ctrlKey || e.metaKey;
      if (e.button !== 0 || measuringRef.current || !(tilt || e.shiftKey || c.pitch < -1.4)) return;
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
        const r = (x - m.clientX) * px, f = ((m.clientY - y) * px) / Math.max(0.2, Math.sin(-c.pitch)), sn = Math.sin(c.heading), cs = Math.cos(c.heading), was = offBy.current ?? { e: 0, n: 0 };
        offBy.current = { e: was.e + r * cs + f * sn, n: was.n - r * sn + f * cs };
        x = m.clientX; y = m.clientY;
        if (!on) { on = true; setDragged(true); }
        updateRef.current();
      };
      stop = () => { window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", stop); if (!w.isDestroyed()) cc.enableInputs = true; };
      window.addEventListener("pointermove", move); window.addEventListener("pointerup", stop);
    };
    host.addEventListener("pointerdown", down, true);
    return () => { stop(); host.removeEventListener("pointerdown", down, true); };
  }, [cz, plot.followObject]);
  // On the object: a zoom in to sitting on it (or out again) hides / shows its model - checked after each frame
  // drawn (the camera's moveEnd needs frames the request-render mode does not draw), the scene updated only
  // when the camera crosses the line
  const [sitting, setSitting] = useState(false);      // the flight display's default: shown while sitting on it
  useEffect(() => {
    const w = widgetRef.current, id = plot.followObject;
    if (!w || !cz || !id) return;
    let was: boolean | null = null;
    const off = w.scene.postRender.addEventListener(() => {
      const fs = lastStates.current.get(id);
      if (!fs) return;
      const near = cz.Cartesian3.distance(w.camera.positionWC, fs.pos) < sitAt(id);
      if (near !== was) { const first = was === null; was = near; setSitting(near); if (!first) updateRef.current(); }
    });
    return () => { off(); setSitting(false); };
  }, [cz, plot.followObject]);
  // N6: the time moves the scene without a React render (playback re-rendered this 2-3 times a frame)
  useEffect(() => useApp.subscribe((s, p) => { if (s.cursor !== p.cursor || s.tailPreview !== p.tailPreview) updateRef.current(); }), []);
  useEffect(() => { updateRef.current(); }, [cz, tracks, playMode, windowSec, plot.tail, plot.tailGhost, plot.followObject, plot.primaryObject, plot.relatedObjects, objects, lang, ownT, pointerT, namesOn, clean, chosen, plot.showRings, level]);

  /* the span of the objects' own tracks (the independent time runs over that) */
  const ownExt = useMemo((): [number, number] | null => {
    let lo = Infinity, hi = -Infinity;
    for (const tr of Object.values(tracks)) if (tr.t.length) { lo = Math.min(lo, tr.t[0]); hi = Math.max(hi, tr.t[tr.t.length - 1]); }
    return hi > lo ? [lo, hi] : null;
  }, [tracks]);
  useEffect(() => {
    if (!ownPlaying || !ownExt) return;
    let raf = 0, last = performance.now();
    let v = ownTRef.current ?? ownExt[0];
    const step = (now: number) => {
      const dt = (now - last) / 1000; last = now;
      v = Math.min(ownExt[1], v + dt * ownSpeed);
      setOwnT(v);
      if (v >= ownExt[1]) { setOwnPlaying(false); actions.updatePlot(plot.id, { ownTime: v }); return; }   // at the end: stop, keep it
      raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ownPlaying, ownSpeed, ownExt]);
  const detach = () => {
    const c = useApp.getState().cursor;
    const t0 = c.on && c.t1 !== null ? c.t1 : ownExt?.[0] ?? 0;
    setOwnT(t0);
    actions.updatePlot(plot.id, { ownTime: t0 });
  };
  const attach = () => { setOwnPlaying(false); actions.updatePlot(plot.id, { ownTime: null }); };
  // what lives in this view alone, for Ctrl+K
  useEffect(() => { mapTool.set(plot.id, { ownTime: () => (detached ? attach() : detach()), measure: () => { setMeasuring(!measuring); setMeasurePts([]); } }); return () => { mapTool.delete(plot.id); }; });
  const keepOwn = (v: number) => actions.updatePlot(plot.id, { ownTime: v });

  const primaryId = pairOf(plot).primary ?? "";
  // LM-1: Cesium writes its credit link in English ("Data attribution") - in the UI's language, on one line
  useEffect(() => { const a = creditRef.current?.querySelector(".cesium-credit-expand-link"); if (a && a.textContent !== t("mapCreditLink")) a.textContent = t("mapCreditLink"); });
  // P9: the camera's object - its flight display (a toggle; by default shown while sitting on the object) and the mini-map
  const close = mapCamera(plot) === "object";
  const dispOn = close && (plot.display ?? sitting);
  const dispSrc = plot.followObject ? lastStates.current.get(plot.followObject) : undefined;
  const dispState = dispOn && dispSrc ? { name: dispSrc.name, roll: dispSrc.roll, pitch: dispSrc.pitch, hdg: dispSrc.hdg, gs: dispSrc.gs, alt: dispSrc.alt, agl: dispSrc.coarse === null ? dispSrc.agl : null } : null;
  const miniTracks = useMemo(() => objects.filter((o) => tracks[o.id]).map((o) => ({ color: o.color, lat: tracks[o.id].lat, lon: tracks[o.id].lon })), [objects, tracks]);
  const wc = widgetRef.current && !widgetRef.current.isDestroyed() ? widgetRef.current : null, cc = wc ? wc.camera.positionCartographic : null;
  const fovNow = wc ? ((wc.camera.frustum as import("cesium").PerspectiveFrustum).fov ?? 1) : 1;
  const camNow = cz && wc && cc ? { lat: cz.Math.toDegrees(cc.latitude), lon: cz.Math.toDegrees(cc.longitude), heading: wc.camera.heading,
    fov: fovNow * Math.max(1, wc.canvas.clientWidth / Math.max(1, wc.canvas.clientHeight)) } : null;
  // for tests: what the wow shows (P9) - every GPU effect is off in the light mode
  const wowAll = (window as unknown as { __svWow?: Record<string, unknown> });
  wowAll.__svWow = { ...wowAll.__svWow, [plot.id]: {
    light: lightMode, sky: !!wc?.scene.skyAtmosphere && !lightMode, lighting: !!wc?.scene.globe.enableLighting, shadows: !!wc?.scene.shadowMap?.enabled,
    sunMs: Number.isFinite(sunMs.current) ? sunMs.current : null, drop: [...scene3.current.drawn.values()].some((d) => d.drop?.show),
    recent: [...scene3.current.drawn.values()].some((d) => d.recent?.show), fov: (fovNow * 180) / Math.PI,
    display: !!dispState, mini: close && miniTracks.length > 0, errorSurface: errInfo } };
  const centred = !!plot.followObject;
  const showBox = plot.showReadout !== false;
  const secondaryName = plot.relHidden ? null : objects.find((o) => o.id === pairOf(plot).secondary)?.name;
  const reFit = () => { scene3.current.fitted = false; setTracks((x) => ({ ...x })); };
  /** Fit everything (the bar's button, a double-click): the camera Free again, every track in view */
  const fitFree = (view: "angle" | "above" | "side" = above ? "above" : level ? "side" : "angle") => { viewRef.current = view; if (plot.followObject) actions.setMapCamera(plot.id, null); reFit(); };
  fitRef.current = () => fitFree();
  useEffect(() => { mapSeen.set(plot.id, fitFree); return () => { mapSeen.delete(plot.id); }; });
  /** + / − of the map bar: towards / away from what the camera is on (the followed object, else the ground) */
  const zoom3d = (dir: 1 | -1) => {
    const w = widgetRef.current, cz0 = cz;
    if (!w || !cz0) return;
    const fs = plot.followObject ? scene3.current.drawn.get(plot.followObject) : undefined;
    const c = w.camera, h = c.positionCartographic?.height ?? 1000;
    const d = fs && fs.label ? cz0.Cartesian3.distance(c.positionWC, fs.label.position) : h;
    // on the object: towards it, down to its middle - never past it (the wheel stops at its surface)
    c.zoomIn(fs ? (dir > 0 ? Math.max(0, Math.min(d * 0.35, d - Math.min(1.5, sitAt(plot.followObject!) / 2))) : -d * 0.35) : dir * Math.max(5, d * 0.35));
    updateRef.current();
  };

  // P4: 3D cannot draw here (no WebGL, the context lost): the plot shows the still picture (MapStill)
  useEffect(() => { if (failed) onFailed?.(failed); }, [failed]);   // eslint-disable-line react-hooks/exhaustive-deps
  if (failed) return null;
  return (
    <div ref={rootRef} className={`globe3d${detached ? " own-time" : ""}${lightMode ? " light-mode" : ""}`} onDoubleClick={() => { const id = dblObj.current; dblObj.current = null;
        if (id && objects.some((o) => o.id === id)) actions.setMapCamera(plot.id, id); else fitFree(); }} tabIndex={-1} onKeyDown={onKey}
      onPointerDownCapture={(e) => { if (!(e.target as HTMLElement).closest("button, select, input, a")) rootRef.current?.focus({ preventScroll: true }); }}>
      <div ref={hostRef} className={`globe3d-host${arrived ? "" : " arriving"}`} />
      <div ref={creditRef} className="globe3d-credits" />
      {!cz && <div className="plot-empty">{t("globeLoading")}</div>}
      {cz && !objects.length && !places.length && <div className="plot-empty">{emptyText}</div>}
      {/* the camera, the primary object and the related ones, the data box */}
      {cz && objects.length > 0 && (
        <MapBar plot={plot} objects={objects} small={small} className="globe3d-bar" objectHint="g3CamObjectHint" onZoom={zoom3d}
          onFit={() => fitFree()} seen={above ? "above" : level ? "side" : "angle"} onView={fitFree}
          now={<>
            {(trackUp || centred || above) && <button className={`g3-toggle geo-up${trackUp ? " on" : ""}`} aria-pressed={trackUp} title={t(trackUp ? "mapTrackUpOnHint" : "mapTrackUpHint")}
              aria-label={t("mapTrackUp")} onClick={() => actions.updatePlot(plot.id, { mapUp: trackUp ? undefined : "track" })}>↑<span className="cam-txt"> {t("mapTrackUp")}</span></button>}
            {clean && <button className="g3-toggle map-clean on" aria-pressed title={t("mapCleanOffHint")} onClick={() => actions.updatePlot(plot.id, { clean: undefined })}>{t("mapClean")} ×</button>}
            {along && canAlong && <button className="g3-toggle map-along on" aria-pressed title={t("mapAlongHint")} onClick={() => actions.updatePlot(plot.id, { attitudeTrack: undefined })}>{t("mapAlong")} ×</button>}
            {curtain && !level && <button className="g3-toggle map-curtain on" aria-pressed title={t("mapCurtainHint")} onClick={() => actions.updatePlot(plot.id, { curtain: undefined })}>{t("mapCurtain")} ×</button>}
            {measuring && <button className="g3-toggle map-measure on" aria-pressed title={t("g3MeasureHint")} onClick={() => { setMeasuring(false); setMeasurePts([]); }}>{t("g3Measure")} ×</button>}
            {dragged && centred && <button className="g3-toggle geo-back" onClick={backToFollow}>{t("mapBackToFollow")}</button>}
          </>}
          extras={<>
          {!clean && <button className="g3-toggle map-clean" aria-pressed={false} title={t("mapCleanHint")} onClick={() => actions.updatePlot(plot.id, { clean: true })}>{t("mapClean")}</button>}
          <button className={`g3-toggle map-names${namesOn ? " on" : ""}`} aria-pressed={namesOn} disabled={clean} title={t("mapNamesHint")} onClick={() => actions.updatePlot(plot.id, { showNames: !namesOn })}>{t("mapNames")}</button>
          <button className={`g3-toggle map-rings${!clean && plot.showRings !== false ? " on" : ""}`} aria-pressed={!clean && plot.showRings !== false} disabled={clean} title={t("mapRingsHint")}
            onClick={() => actions.updatePlot(plot.id, { showRings: plot.showRings === false ? undefined : false })}>{t("mapRings")}</button>
          <button className={`g3-toggle map-along${along && canAlong ? " on" : ""}`} aria-pressed={along && canAlong} disabled={clean || !canAlong} title={t(canAlong ? "mapAlongHint" : "mapAlongNone")} onClick={() => actions.updatePlot(plot.id, { attitudeTrack: along ? undefined : true })}>{t("mapAlong")}</button>
          <button className={`g3-toggle map-curtain${curtain ? " on" : ""}`} aria-pressed={curtain} disabled={clean} title={t("mapCurtainHint")} onClick={() => actions.updatePlot(plot.id, { curtain: !curtain === level ? undefined : !curtain })}>{t("mapCurtain")}</button>
          {([...moving.current].some(([id, mv]) => { const m = scene3.current.models.get(id), has = m && ownModels.current.get(m); return !has || mv.parts.some((q) => has.includes(q.node)); }) || plot.partsStill) && <button className={`g3-toggle map-parts${plot.partsStill ? "" : " on"}`} aria-pressed={!plot.partsStill} title={t("mapPartsHint")}
            onClick={() => actions.updatePlot(plot.id, { partsStill: plot.partsStill ? undefined : true })}>{t("mapParts")}</button>}
          {objects.filter((o) => !o.aim).length > 2 && (() => {
            // a third object: a second dashed line from the reference (the compared one is chosen in the picker)
            const sec = pairOf(plot).secondary;
            return (
              <label title={t("g3ThirdHint")}><span>{t("g3Third")}</span>
                <select value={(plot.relatedObjects ?? [])[1] ?? ""} aria-label={t("g3Third")}
                  onChange={(e) => actions.updatePlot(plot.id, { relatedObjects: [sec, e.target.value].filter((x, n, a): x is string => !!x && x !== primaryId && a.indexOf(x) === n) })}>
                  <option value="">—</option>
                  {objects.filter((o) => o.id !== primaryId && o.id !== sec).map((o) => <option key={o.id} value={o.id}>{o.name}</option>)}
                </select></label>
            );
          })()}
          <button className={`g3-toggle${showBox ? " on" : ""}`} aria-pressed={showBox} title={t("g3DataHint")} onClick={() => actions.updatePlot(plot.id, { showReadout: !showBox })}>{t("g3Data")}</button>
          {/* P9: the flight display of the object the camera is on */}
          {centred && <button className={`g3-toggle g3-display${dispOn ? " on" : ""}`} aria-pressed={dispOn} title={t("g3DisplayHint")}
            onClick={() => actions.updatePlot(plot.id, { display: !dispOn })}>{t("g3Display")}</button>}
          {canEvents && <label title={t("g3EventsHint")}><span>{t("g3Events")}</span>
            <select className="g3-events" value={clean ? "off" : eventsShown} disabled={clean} aria-label={t("g3Events")}
              onChange={(e) => actions.updatePlot(plot.id, { showEvents: e.target.value === "names" ? true : e.target.value === "dots" ? "dots" : false })}>
              <option value="off">{t("g3EventsOff")}</option><option value="dots">{t("g3EventsDots")}</option><option value="names">{t("g3EventsNames")}</option>
            </select></label>}
          <button className={`g3-toggle${measuring ? " on" : ""}`} aria-pressed={measuring} title={t("g3MeasureHint")}
            onClick={() => { setMeasuring(!measuring); setMeasurePts([]); }}>{t("g3Measure")}</button>
          <button className={`g3-toggle map-owntime${detached ? " on" : ""}`} aria-pressed={detached} title={t(detached ? "g3TimeSharedHint" : "g3TimeOwnHint")} onClick={() => (detached ? attach() : detach())}>{t("g3TimeOwn")}</button>
          {/* the fall a check worked out waits here, off the map's row of objects, until it is asked for */}
          {(plot.objects ?? []).filter(isFoldedFall).map((o) => <button key={o.id} className="g3-toggle map-fall" aria-pressed={false} title={t("fallTip")} onClick={() => actions.toggleObjectHidden(plot.id, o.id, false)}>{t("mapFall", { name: o.name })}</button>)}
          {falls.map((x) => <button key={x.o.id} className="g3-toggle map-fall" aria-pressed={false} title={t("fallTip")} onClick={() => { void drawFall(plot.id, x); }}>{t("mapFall", { name: t("fallName", { name: x.o.name }) })}</button>)}
          </>} />
      )}
      {cz && objects.length > 0 && !measuring && !detached && !clean && (
        (() => {   /* keyed by its text: a camera change shows it again (it fades after a few seconds - map.css) */
          const hint = t(centred ? (above ? "g3HintObjectAbove" : "g3HintObject") : "g3HintFree");      // (what a drag does as the camera is now)
          return <div key={hint} className={`g3-cam-hint${camHintSeen(hint) ? " seen" : ""}`} role="note">{hint}</div>;
        })()
      )}
      {measuring && (
        <div className="g3-measure" dir={lang === "he" ? "rtl" : "ltr"} role="status">
          {!measured ? t(measurePts.length ? "g3MeasureSecond" : "g3MeasureFirst") : <>
            {t("g3MeasureGround")} <bdi dir="ltr">{fmtDistance(measured.ground, lang)}</bdi> · {t("g3Slant")} <bdi dir="ltr">{fmtDistance(measured.straight, lang)}</bdi>
            {" "}· Δh {measureCoarse !== null && "≈ "}<bdi dir="ltr">{fmtDistance(measured.dh, lang, true)}</bdi>
            {measureCoarse !== null && <> ({t("terrainCoarse", { d: stepWords(measureCoarse, lang) })})</>}</>}
        </div>
      )}
      {detached && ownExt && (
        <div className="g3-own" role="group" aria-label={t("g3TimeOwn")} onDoubleClick={(e) => e.stopPropagation()}>
          <span className="g3-own-badge">{t("g3TimeOwn")}</span>
          <button className="iconbtn" aria-label={ownPlaying ? t("pause") : t("play")} onClick={() => {
            if (ownPlaying) { setOwnPlaying(false); if (ownT !== null) keepOwn(ownT); }
            else { if ((ownT ?? ownExt[0]) >= ownExt[1]) setOwnT(ownExt[0]); setOwnPlaying(true); }
          }}>{ownPlaying ? "❚❚" : "▶"}</button>
          <input type="range" dir="ltr" aria-label={t("g3TimeOwn")} min={ownExt[0]} max={ownExt[1]} step={(ownExt[1] - ownExt[0]) / 2000}
            value={ownT ?? ownExt[0]} onChange={(e) => { setOwnPlaying(false); setOwnT(Number(e.target.value)); }}
            onPointerUp={(e) => keepOwn(Number((e.target as HTMLInputElement).value))} onKeyUp={(e) => keepOwn(Number((e.target as HTMLInputElement).value))} />
          <bdi dir="ltr" className="g3-own-clock">{fmtNum((ownT ?? ownExt[0]) - ownExt[0], lang, 6)} s</bdi>
          <select value={ownSpeed} dir="ltr" aria-label={t("tlSpeed")} onChange={(e) => setOwnSpeed(Number(e.target.value))}>
            {[0.25, 0.5, 1, 2, 5, 10, 30, 60].map((v) => <option key={v} value={v}>×{v}</option>)}
          </select>
        </div>
      )}
      {note && <div className="ground-note" role="note">{note}</div>}
      {eventTip && <div className="ring-tip ev-tip" role="tooltip" style={{ left: eventTip.x + 14, top: eventTip.y + 14 }}><b>{eventTip.text}</b></div>}
      {ringTip && !clean && <div className="ring-tip" role="tooltip" style={{ left: ringTip.x + 14, top: ringTip.y + 14 }}>
        {ringTip.kind !== "None" && <PairIcon kind={ringTip.kind} />}<b>{ringTip.name}</b><span>{ringTip.aimed ? t("aimTip", { name: ringTip.name, from: ringTip.aimed }) : t(ringTip.kind === "None" ? "relRingTipNone" : `relRingTip_${ringTip.kind}`)}</span></div>}
      {close && !clean && miniTracks.length > 0 && <div className="g3-mini"><MiniMap tracks={miniTracks} camera={camNow}
        focus={dispSrc ? { lat: dispSrc.lat, lon: dispSrc.lon, hdg: dispSrc.hdg, color: dispSrc.color } : null}
        onPick={(lat, lon) => flyTo({ lat, lon, range: 1500, pitch: -40 })} /></div>}
      {cz && (
        // M1: the map's background - one place, top-end
        <MapLayers plain={plain} where={() => {
          const w = widgetRef.current, c = w?.camera.positionCartographic;
          if (!cz || !c) return null;
          return { lat: cz.Math.toDegrees(c.latitude), lon: cz.Math.toDegrees(c.longitude), z: Math.log2(4e7 / Math.max(50, c.height)) };
        }} areaOf={(k) => {
          if (k === "tracks") return boundsOf(Object.values(tracks));
          const r = widgetRef.current?.camera.computeViewRectangle();
          if (!cz || !r) return null;
          const d = (v: number) => cz.Math.toDegrees(v);
          return [Math.max(-85, d(r.south)), d(r.west), Math.min(85, d(r.north)), d(r.east)];
        }} />
      )}
      {plot.showProfile && objects.length > 0 && (() => { const o = objects.find((x) => x.id === primaryId) ?? objects[0];
        return <HeightProfile key={o.id} obj={o} plain={plain} />; })()}
      {/* B6: the corners - the data box and the track keys bottom-start (an instrument: muted labels, mono values),
          the relation box and the attitude indicator bottom-end; each dock stacks what it holds, so nothing overlaps */}
      <div className={`map-dock map-dock-start${small ? " small" : ""}`}>
        {!clean && objects.some((o) => objColors[o.id]) && <DockCard id="keys" label={t("mapKeysCard")} small={small} openId={dockOpen} setOpenId={setDockOpen}><TrackKeys objects={objects} colors={objColors} /></DockCard>}
        {/* in the UI's direction; every number set left-to-right on its own (Hebrew names around them) */}
        {readout && showBox && !clean && (<DockCard id="data" label={readout.primary.name} small={small} openId={dockOpen} setOpenId={setDockOpen}>
          <div className="globe3d-readout" dir={lang === "he" ? "rtl" : "ltr"} aria-live="off">
            <b><i className="hud-dot" style={{ background: readout.primary.color }} />{readout.primary.name}</b>
            <span><bdi dir="ltr" className="num">{fmtNum(readout.primary.lat, lang, 7)}°, {fmtNum(readout.primary.lon, lang, 7)}°</bdi></span>
            <span><span className="mi-k">{t("globeAlt")}</span> <bdi dir="ltr" className="num">{fmtHud(readout.primary.alt, "height", lang)}</bdi>
              {readout.primary.agl !== null && <> · {readout.primary.coarse === null ? <span className="mi-k">{t("globeAgl")}</span> : "≈"} <bdi dir="ltr" className="num">{fmtHud(readout.primary.agl, "height", lang)}</bdi>
                {readout.primary.coarse !== null && <> <span className="mi-k">{t("terrainOver", { d: stepWords(readout.primary.coarse, lang) })}</span></>}</>}</span>
            {/* with no angles of its own the heading and the pitch are the way's, not measured: said where they are read */}
            {readout.primary.hdg !== null && <span>{(() => { const o = objects.find((x) => x.id === readout.primary.id); return o && derivedAttitude(o, allObjs) ? <span className="mi-k hud-motion" title={t("objAttFromMotion")}>{t("g3FromMotion")} </span> : null; })()}<span className="mi-k">{t("g3Hdg")}</span> <bdi dir="ltr" className="num">{fmtHud((readout.primary.hdg + 360) % 360, "angle", lang)}</bdi>
              {readout.primary.pitch !== null && <> · <span className="mi-k">{t("g3Pitch")}</span> <bdi dir="ltr" className="num">{fmtHud(readout.primary.pitch, "angle", lang)}</bdi></>}
              {readout.primary.roll !== null && <> · <span className="mi-k">{t("g3Roll")}</span> <bdi dir="ltr" className="num">{fmtHud(readout.primary.roll, "angle", lang)}</bdi></>}</span>}
            {(readout.primary.gs !== null || readout.primary.vs !== null) && <span>
              {readout.primary.gs !== null && <><span className="mi-k">{t("g3Gs")}</span> <bdi dir="ltr" className="num">{fmtHud(readout.primary.gs, "speed", lang)}</bdi></>}
              {readout.primary.vs !== null && <> · <span className="mi-k">{t("g3Vs")}</span> <bdi dir="ltr" className="num">{fmtHud(readout.primary.vs, "speed", lang)}</bdi></>}</span>}
            {/* 1.26: the compared object is in the relation box; a third one stays here */}
            {readout.rel.filter((r) => r.name !== secondaryName).map((r) => (
              <span key={r.name} className="g3-rel">
                <i style={{ background: r.color }} />{r.name}: <bdi dir="ltr" className="num">{fmtDistance(r.horiz, lang)}</bdi>
                {" "}· Δh <bdi dir="ltr" className="num">{fmtDistance(r.dz, lang, true)}</bdi>
                {" "}· <span className="mi-k">{t("g3Slant")}</span> <bdi dir="ltr" className="num">{fmtDistance(r.slant, lang)}</bdi> · <bdi dir="ltr" className="num">{fmtNum(r.brg, lang, 4)}°</bdi>
                {r.closure !== null && <>{" "}· <span className="mi-k">{t("relClosure")}</span> <bdi dir="ltr" className="num">{fmtNum(r.closure, lang, 4)} m/s</bdi></>}
                {r.aspect !== null && <>{" "}· <span className="mi-k">{t("relAspect")}</span> <bdi dir="ltr" className="num">{fmtNum(r.aspect, lang, 4)}°{r.side ? ` ${r.side}` : ""}</bdi></>}
              </span>
            ))}
          </div>
        </DockCard>)}
        {cz && arrived && widgetRef.current && <MapScale cz={cz} widget={widgetRef.current} onAbove={(down, flat) => { setAbove(down); setLevel(flat); }} />}
      </div>
      <div className={`map-dock map-dock-end${small ? " small" : ""}`}>
        {plain && gridStep > 0 && !clean && <div className="geo-readout grid-note" role="note">{t("mapPlain", { d: fmtDistance(gridStep, lang) })}</div>}
        {mouseAt && !clean && !plain && (
          <div className="geo-readout g3-readout" role="status">
            <bdi dir="ltr">{fmtCoord(mouseAt.lat, mouseAt.lon, mouseAt.prec)}</bdi>
            {groundSeen && <> · {t("mapReadoutGround")} {isCoarse(groundSeen.step) ? `≈ ${fmtDistance(groundSeen.ground, lang)} (${t("terrainCoarse", { d: stepWords(groundSeen.step, lang) })})` : fmtDistance(groundSeen.ground, lang)}</>}
            {mouseAt.from && <> · {t("mapReadoutFrom", { name: mouseAt.from.name })} {fmtDistance(mouseAt.from.d, lang)} <bdi dir="ltr">{Math.round(mouseAt.from.brg)}°</bdi></>}
            {mouseAt.place && <> · {t("plFrom", { d: fmtDistance(mouseAt.place.d, lang), name: mouseAt.place.name })}</>}
          </div>
        )}
        {dispState && !clean && <DockCard id="fd" label={t("g3Display")} small={small} openId={dockOpen} setOpenId={setDockOpen}><div className="g3-fd"><FlightDisplay s={dispState} /></div></DockCard>}
        {!clean && (allObjs.length > 1 || (allObjs.length > 0 && places.length > 0)) && <DockCard id="rel" label={t("relPanel")} small={small} openId={dockOpen} setOpenId={setDockOpen}><RelationPanel plot={plot} objects={allObjs} tracks={tracks} /></DockCard>}
      </div>
    </div>
  );
}
