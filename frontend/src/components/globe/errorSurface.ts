/* P9: the surface between a solution and its truth, coloured by the error */
import { useEffect, useRef, useState } from "react";
import { errorAlong, errorColor, pairOf } from "../../relation";
import { heightAt } from "../globe3dParts";
import { mayBeOne } from "./tracks";
import type { GlobeView } from "./view";

export function useErrorSurface({ cz, widgetRef, updateRef, plot, objects, tracks, lightMode }: GlobeView) {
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
    if (!e || !e.same || !mayBeOne(plot, P, Q)) { setErrInfo(null); w.scene.requestRender(); return; }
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
  return { errPrim, errInfo };
}
