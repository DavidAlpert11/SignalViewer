/* The ground of the 3D map: its tiles, the borders and names on it, the sky behind it, and the moment it is first shown */
import { type RefObject, useEffect, useMemo, useState } from "react";
import type { Answers } from "../../api";
import { useT } from "../../i18n";
import { whileMaking } from "../../madeTogether";
import { isOwnBase, isPhotoBase, tileSrc, useMapBase } from "../../mapBase";
import { isMyMap, layerMaxZoom, myMapAttribution, useLayerDown } from "../../mapLayers";
import { useMapPhoto } from "../../mapPhoto";
import { horizonOf } from "../../sky";
import { useApp } from "../../store";
import type { Country } from "../../worldCountries";
import { borderTileStats, loadCountries, loadPlaces, mapInk, type Place } from "../geoMap";
import type { C } from "../globe3dParts";
import { borderProvider, globeNames, mapWithBorders, type Rect } from "../globeBorders";
import { gridProvider, stepOf } from "../mapGrid";
import { crowded, writtenBoxes } from "./names";
import type { GlobeView } from "./view";

type Widget = import("cesium").CesiumWidget;

/** What the ground is made of: the background chosen, the light on it, a photo that is on this computer, the borders. */
export function useGroundLook(plain: boolean) {
  const base = useMapBase();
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
  // seen from near, the landscape's coarse tiles (far hills, and the first to come) have no border in them: one pixel of the line,
  // enlarged, painted whole hills yellow
  const [high, setHigh] = useState(false), linesFrom = base === "land" && !high ? 9 : 0;
  return { base, plain, setEast, setWhere, setHigh, linesFrom, landEast, landPhoto, drawnGround, ownBorders, onPhoto, bordersInMap, countries, mapPlaces, unnamed, setUnnamed };
}
export type GroundLook = ReturnType<typeof useGroundLook>;

/** The map's own layers, from below. */
function layTiles(cz: C, w: Widget, { base, linesFrom, landEast, landPhoto, bordersInMap, countries }: GroundLook, { dark, lightMode, t }: { dark: boolean; lightMode: boolean; t: ReturnType<typeof useT> }) {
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
  else own(off, isOwnBase(base) ? layerMaxZoom("offline") : 14, offCredit, "", false);      // (under an online map it only stands in)
  if (!isOwnBase(base))                                       // O1: an online layer chosen by hand; M4: My maps too ("my:<id>", their own last zoom and credit)
    add(new cz.UrlTemplateImageryProvider({ url: `/api/tiles/${encodeURIComponent(tileSrc(base, dark))}/{z}/{x}/{y}`,
      maximumLevel: layerMaxZoom(base), tilingScheme: merc, ...(isMyMap(base) ? { credit: myMapAttribution(base) } : {}) }));
  // a real photo of this place that is on this computer already lies over the drawn ground, by itself (app/photo.py)
  if (landPhoto) add(new cz.UrlTemplateImageryProvider({ url: `/api/tiles/photo/{z}/{x}/{y}?dark=${dark ? 1 : 0}`,
    minimumLevel: 0, maximumLevel: 19, tilingScheme: merc, credit: landPhoto.startsWith("my:") ? myMapAttribution(landPhoto) : "Tiles © Esri — Esri, Maxar, Earthstar Geographics, GIS User Community" }));
}

/** map tiles on the ground: the offline map always underneath (it fills in where online tiles fail) */
function useMapTiles({ cz, widgetRef, live, tracks, lightMode }: GlobeView, look: GroundLook): number {
  const t = useT(), theme = useApp((s) => s.theme), { base, plain, linesFrom, landEast, landPhoto, bordersInMap, countries } = look;
  const gridStep = useMemo(() => (plain && Object.keys(tracks).length ? stepOf(tracks) : 0), [plain, tracks]);
  useEffect(() => {
    const w = widgetRef.current;
    if (!cz || !w) return;
    const dark = theme === "dark";
    w.imageryLayers.removeAll();
    // the sky is under the canvas (sky.ts), or the atmosphere; the globe under the tiles a neutral land
    w.scene.backgroundColor = new cz.Color(0, 0, 0, 0);
    const land = getComputedStyle(document.documentElement).getPropertyValue("--map-land").trim();
    w.scene.globe.baseColor = cz.Color.fromCssColorString(base === "land" && !plain ? (dark ? "#1c2630" : "#8fa2a6") : land || (dark ? "#232c2b" : "#dfe4da"));     // (what is seen until the map's own tiles come)
    // (a drawing's lines are thin: sampled at their own size, with no graphics card too - a tile of it is drawn here, nothing is fetched for it)
    w.scene.globe.maximumScreenSpaceError = plain ? 1 : lightMode ? 4 : 2;
    if (plain) {
      w.imageryLayers.addImageryProvider(gridProvider(cz, gridStep, dark));
      live.mapIn = true;
      w.scene.requestRender();
      return;
    }
    layTiles(cz, w, look, { dark, lightMode, t });
    // while the first tiles come, the globe enlarges the whole world's: one pixel of a road or a border filled the screen in
    // orange or lilac. The map is shown once they are here (or when none came for 20 s; on a slow computer they come for longer - never past a minute)
    const show = () => { for (let i = 0; i < w.imageryLayers.length; i++) w.imageryLayers.get(i).alpha = 1; live.mapIn = true; w.scene.requestRender(); };
    let late = 0, off2 = () => {};
    if (base === "land") show();                            // (a coarse tile of the landscape is soft ground: it fills in as it comes)
    if (!live.mapIn) {
      for (let i = 0; i < w.imageryLayers.length; i++) w.imageryLayers.get(i).alpha = 0;
      const done = () => { off2(); window.clearTimeout(late); if (!w.isDestroyed()) show(); };
      const t0 = performance.now(), wait = () => { window.clearTimeout(late); late = window.setTimeout(done, Math.max(0, Math.min(20000, t0 + 60000 - performance.now()))); };
      off2 = w.scene.globe.tileLoadProgressEvent.addEventListener((left: number) => { if (left === 0 && live.framed) done(); else wait(); });
      wait();
    }
    w.scene.requestRender();
    return () => { off2(); window.clearTimeout(late); };
    // eslint-disable-next-line react-hooks/exhaustive-deps  (look: what of it is drawn here is named)
  }, [cz, base, theme, bordersInMap, countries, lightMode, t, landPhoto, landEast, linesFrom, plain, gridStep]);
  return gridStep;
}

/** FI 5b: the names (labels) and, over a photo, the borders as a layer of their own on top of it - added and taken away by themselves */
function useNamesOver({ cz, widgetRef, scene3, live, lightMode }: GlobeView, { base, ownBorders, onPhoto, countries, mapPlaces, setUnnamed }: GroundLook) {
  const theme = useApp((s) => s.theme), lang = useApp((s) => s.lang);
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
        if (!l.show || crowded(l)) return;
        const p = cz.SceneTransforms.worldToWindowCoordinates(w.scene, l.position);
        if (!p) return;
        out.push({ x: p.x + l.pixelOffset.x - 4, y: p.y + l.pixelOffset.y - 9, w: l.text.length * 6.6 + 12, h: 18 });
        if (body) out.push({ x: p.x - 16, y: p.y - 16, w: 32, h: 32 });
      };
      for (const d of scene3.current.drawn.values()) if (d.label) add(d.label, true);
      for (const c of [scene3.current.eventLabels, scene3.current.placeLabels]) if (c) for (let i = 0; i < c.length; i++) add(c.get(i));
      // ... and the heights and what became of each point, wherever they were moved to (names.ts)
      out.push(...writtenBoxes(cz, w, [...scene3.current.heights, ...scene3.current.ends, ...scene3.current.tags]));
      return out;
    };
    const stop = globeNames(cz, w, { countries, places: mapPlaces ?? [], lang, ink, family: getComputedStyle(document.body).fontFamily, max: lightMode ? 60 : 90, taken, ready: () => live.mapIn,
      onShown: (names, zoom, ms, towns) => { setUnnamed(zoom >= 9 && !towns); const h = hook.__svGlobeBorders; if (h) { h.names = names; h.zoom = zoom; h.passMs = Math.max(h.passMs, ms); } } });
    w.scene.requestRender();
    return () => {
      stop();
      if (layer && !w.isDestroyed() && w.imageryLayers.contains(layer)) { w.imageryLayers.remove(layer); w.scene.requestRender(); }
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cz, base, theme, ownBorders, onPhoto, countries, mapPlaces, lang, lightMode]);
}

/** The ground drawn. `arrived`: it is there to be seen; `gridStep`: a square of the plain ground (m). */
export function useGround(view: GlobeView, look: GroundLook, hostRef: RefObject<HTMLDivElement | null>) {
  const { cz, widgetRef, live } = view, { setHigh } = look;
  const offline = useApp((s) => s.offlineOnly || s.offlineForced);   // no fetching: nothing finer can arrive
  const gridStep = useMapTiles(view, look);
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
      if (live.framed) { const up = w.camera.positionCartographic.height; setHigh((was) => up > (was ? 1e5 : 1.5e5)); }
      if (y !== last) { last = y; host.style.setProperty("--horizon", `${y}px`); }
    });
  }, [cz, hostRef, live, setHigh, widgetRef]);
  // the map waits while many signals are made (madeTogether.ts): drawn by software it took the page's time from them
  useEffect(() => {
    const w = widgetRef.current;
    if (!cz || !w) return;
    return whileMaking((on) => { if (!w.isDestroyed()) w.useDefaultRenderLoop = !on; });
  }, [cz, widgetRef]);
  useEffect(() => {
    const w = widgetRef.current;
    if (!cz || !w || arrived) return;
    const look = () => {
      if (!live.framed) return;
      const ray = w.camera.getPickRay(new cz.Cartesian2(w.canvas.clientWidth / 2, w.canvas.clientHeight / 2));
      if (ray && w.scene.globe.pick(ray, w.scene)) setArrived(true);
    };
    const off = w.scene.postRender.addEventListener(look);
    const late = window.setTimeout(() => setArrived(true), 20000);
    return () => { off(); window.clearTimeout(late); };
  }, [cz, arrived, live, widgetRef]);
  useNamesOver(view, look);
  /* P5: finer ground arrived (terrarium fetched in the background): the tiles asked from now on carry the new
     version (those on screen keep theirs until the view asks them again - no reload of the whole globe) */
  useEffect(() => {
    if (!cz || offline) return;
    const h = window.setInterval(() => {
      void fetch("/api/terrain/version").then((r) => (r.ok ? r.json() : null)).then((d: Answers["GET /api/terrain/version"] | null) => {
        if (d) live.terrainV = d.version;
      }).catch(() => {});
    }, 4000);
    return () => window.clearInterval(h);
  }, [cz, offline, live]);
  return { arrived, gridStep };
}
