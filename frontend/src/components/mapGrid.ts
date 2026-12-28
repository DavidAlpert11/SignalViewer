/* A recording in local metres whose place on the Earth nobody said: its track is drawn on a plain ground squared in metres - never on a
   country it was not in. It stands at latitude 0, longitude 0, where a degree is as many metres each way. */
import type { Track3 } from "./globe3dParts";

type C = typeof import("cesium");
const TILE = 256;

/** The side of a square (m): 1, 2 or 5 times a power of ten - about eight of them across the tracks. */
export function stepOf(tracks: Record<string, Pick<Track3, "lat" | "lon">>): number {
  let far = 0;
  for (const tr of Object.values(tracks)) {
    let a = Infinity, b = -Infinity, c = Infinity, d = -Infinity;
    for (let i = 0; i < tr.lat.length; i++) {
      const y = tr.lat[i], x = tr.lon[i];
      if (!Number.isFinite(y) || !Number.isFinite(x)) continue;
      a = Math.min(a, y); b = Math.max(b, y); c = Math.min(c, x); d = Math.max(d, x);
    }
    if (b >= a) far = Math.max(far, (b - a) * 111000, (d - c) * 111000);
  }
  const want = Math.max(far, 1) / 8, p = 10 ** Math.floor(Math.log10(want));
  return [1, 2, 5, 10].map((k) => k * p).reduce((x, y) => (Math.abs(Math.log(y / want)) < Math.abs(Math.log(x / want)) ? y : x));
}

const LON = (Math.PI * 6378137) / 180, LAT = (Math.PI * 6335439.327) / 180;       // metres of a degree at latitude 0, longitude 0
/** The squares as a map layer: a line every `step` metres, a stronger one every fifth; none where they would run into each other. In degrees, as
 *  the ground itself is laid: a layer that is laid anew (the web's projection) has its lines blurred. */
export function gridProvider(cz: C, step: number, dark: boolean): import("cesium").ImageryProvider {
  const tilingScheme = new cz.GeographicTilingScheme();
  const css = getComputedStyle(document.documentElement);
  const paper = css.getPropertyValue("--panel").trim(), ink = css.getPropertyValue("--muted").trim();
  const draw = (x: number, y: number, level: number) => {
    const el = document.createElement("canvas");
    el.width = el.height = TILE;
    const g = el.getContext("2d")!, deg = 180 / 2 ** level, west = -180 + x * deg, north = 90 - y * deg;
    g.fillStyle = paper;
    g.fillRect(0, 0, TILE, TILE);
    g.strokeStyle = ink;
    for (const [every, alpha] of [[step, dark ? 0.28 : 0.3], [step * 5, 0.6]] as const) {
      const dx = every / LON, dy = every / LAT, px = (dx / deg) * TILE;
      if (!(step > 0) || px < 8) continue;
      g.globalAlpha = alpha;
      g.lineWidth = 1;
      g.beginPath();
      for (let k = Math.ceil(west / dx); k * dx <= west + deg; k++) { const at = ((k * dx - west) / deg) * TILE; g.moveTo(at, 0); g.lineTo(at, TILE); }
      for (let k = Math.floor(north / dy); k * dy >= north - deg; k--) { const at = ((north - k * dy) / deg) * TILE; g.moveTo(0, at); g.lineTo(TILE, at); }
      g.stroke();
    }
    return el;
  };
  return { tilingScheme, rectangle: tilingScheme.rectangle, tileWidth: TILE, tileHeight: TILE, minimumLevel: 0, maximumLevel: 24, tileDiscardPolicy: undefined,
    errorEvent: new cz.Event(), credit: undefined, proxy: undefined, hasAlphaChannel: false, getTileCredits: () => [], pickFeatures: () => undefined,
    requestImage: (x: number, y: number, level: number) => Promise.resolve(draw(x, y, level)) } as unknown as import("cesium").ImageryProvider;
}
