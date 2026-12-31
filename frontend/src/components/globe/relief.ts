/* WA-7: the reference's track in space - the curtain to the ground, and its attitude along the way */
import { useEffect } from "react";
import { angleUnitOf } from "../../mapObjects";
import { reliefLines } from "../../relief";
import { useApp, type MapObject } from "../../store";
import { spanOf } from "../globe3dParts";
import type { GlobeView } from "./view";

export function useRelief({ cz, widgetRef, scene3, allObjs, objKey, objLook, tracks }: GlobeView, { curtain, along, canAlong, refObj }: { curtain: boolean; along: boolean; canAlong: boolean; refObj: MapObject | undefined }) {
  const dark = useApp((s) => s.theme) === "dark";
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
    const col = cz.Color.fromCssColorString(o.color), cloth: import("cesium").GeometryInstance[] = [];
    for (const line of reliefLines(o, tr, angleUnitOf(o, allObjs))) {
      if (!(line.kind === "craft" ? along && canAlong : curtain)) continue;
      const drawn = lines.add({ positions: line.points.map((p) => cz.Cartesian3.fromDegrees(p[0], p[1], p[2])), width: line.kind === "craft" ? 1.5 : line.kind === "ground" ? 2 : 1,
        material: cz.Material.fromType("Color", { color: col.withAlpha(line.kind === "craft" ? 0.85 : line.kind === "ground" ? 0.55 : 0.35) }),
        // the outlines are for the whole way seen at once: near one, it would hide the model itself (WA-14)
        ...(line.kind === "craft" ? { distanceDisplayCondition: new cz.DistanceDisplayCondition(18 * spanOf(line.points), Number.MAX_VALUE) } : {}) });
      const [top, foot] = line.points;
      if (line.kind === "drop") feet.push({ line: drawn, at: cz.Cartographic.fromDegrees(foot[0], foot[1]), low: foot[2], tall: top[2] - foot[2] });
      else if (line.kind === "ground") under.push(drawn);
      // the cloth between the lines, thin enough to see the ground through: a height is read by it from far, where a line is a hair
      if (line.kind === "ground" && line.top) cloth.push(new cz.GeometryInstance({ geometry: new cz.WallGeometry({ positions: line.points.map((p) => cz.Cartesian3.fromDegrees(p[0], p[1], p[2])),
        maximumHeights: line.top, minimumHeights: line.points.map((p) => p[2]), vertexFormat: cz.PerInstanceColorAppearance.FLAT_VERTEX_FORMAT }), attributes: { color: cz.ColorGeometryInstanceAttribute.fromColor(col.withAlpha(dark ? 0.24 : 0.13)) } }));
    }
    const hung = cloth.length ? w.scene.primitives.add(new cz.Primitive({ geometryInstances: cloth, appearance: new cz.PerInstanceColorAppearance({ flat: true, translucent: true, closed: false }), asynchronous: false, allowPicking: false, show: false })) as import("cesium").Primitive : null;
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
      const all = off <= feet.length / 4;
      if (hung && hung.show !== all) { hung.show = all; changed = true; }
      if (changed) w.scene.requestRender();
    };
    let seenAt = 0;
    const offStand = feet.length ? w.scene.postRender.addEventListener(() => { const now = performance.now(); if (now - seenAt > 200 || w.scene.globe.tilesLoaded) { seenAt = now; stand(); } }) : () => {};
    stand();
    w.scene.requestRender();
    return () => { if (!w.isDestroyed()) { offStand(); if (hung) w.scene.primitives.remove(hung); } };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cz, tracks, objKey, objLook, curtain, along, canAlong, refObj?.id, dark]);
}
