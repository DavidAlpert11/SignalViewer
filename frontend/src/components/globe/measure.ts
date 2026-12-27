/* A distance measured on the ground */
import { useEffect, useMemo, useState } from "react";
import { api } from "../../api";
import { isCoarse } from "../globe3dParts";
import type { GlobeView } from "./view";

export function useMeasured({ cz, widgetRef, scene3 }: GlobeView, { measuring, setMeasuring, measurePts, setMeasurePts }: { measuring: boolean; setMeasuring: (v: boolean) => void; measurePts: import("cesium").Cartesian3[]; setMeasurePts: (v: import("cesium").Cartesian3[]) => void }) {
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
  }, [cz, measurePts, scene3, widgetRef]);
  useEffect(() => {
    if (!measuring) return;
    const k = (e: KeyboardEvent) => { if (e.key === "Escape") { setMeasurePts([]); setMeasuring(false); } };
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [measuring, setMeasurePts, setMeasuring]);
  return { measured, measureCoarse };
}
