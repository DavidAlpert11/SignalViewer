/* The first of what stands out, on the map */
import { useEffect } from "react";
import { recordingOf } from "../../mapObjects";
import { useApp } from "../../store";
import { markHeight, terrainAt } from "../globe3dParts";
import type { GlobeView } from "./view";

export function useRunMark({ cz, widgetRef, objects, tracks, clean }: GlobeView) {
  /* the first of what stands out, where it was: the item the line over the map says, by its number and colour in the report's scene
     (backend/app/departure_marks.py) */
  const markSaid = useApp((s) => s.runMark), allRuns = useApp((s) => s.runs);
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
  return mark;
}
